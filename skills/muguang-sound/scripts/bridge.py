"""Cooperative, same-draft sync. Only normal JSON timelines, only bound audio clips.
Never writes an open Jianying project or changes the app's registry/lock files.
"""
import copy,hashlib,json,math,os,re,shutil,subprocess,time,uuid
from pathlib import Path
from picture import SR,pcm,addsrc
from draft import read_json,write_json
BIND='联动.json'
STATUS='联动状态.json'
def require(ok,why):
    if not ok:raise ValueError(why)
def digest(data):return hashlib.sha256(data).hexdigest()
def dump(obj):
    return json.dumps(obj,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf8')
def atomic(f,raw):
    temp=f.with_name('.mu-'+uuid.uuid4().hex+'.tmp')
    with temp.open('xb') as out:
        out.write(raw);out.flush();os.fsync(out.fileno())
    os.replace(temp,f)
def put(f,val):atomic(f,dump(val))
def status(p,code,msg):
    j={'code':code,'message':msg}
    path=p/STATUS
    if not path.exists() or read_json(path)!=j:
        put(path,j)
        print(msg,flush=True)
    return j
def app_running():
    if os.name!='nt':return True
    task=Path(os.environ['SystemRoot'])/'System32'/'tasklist.exe'
    r=subprocess.run([str(task),'/FI','IMAGENAME eq JianyingPro.exe','/FO','CSV','/NH'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=10)
    require(not r.returncode and r.stdout.strip(),'无法确认剪映是否已退出，暂缓写回')
    return b'jianyingpro.exe' in r.stdout.lower()
def path_under(root,relative):
    path=root/relative
    require(path.resolve().is_relative_to(root.resolve()) and not path.is_symlink(),'路径已重定向，已暂停')
    return path
def resolve(p,b,home):
    require(b['ml']==read_json(p/'工程.json')['id'] and b['title'].startswith('沐光 ') and Path(b['title']).name==b['title'],'绑定不匹配')
    root=path_under(home,b['title'])
    require(root.resolve().parent==home.resolve(),'草稿目录不匹配')
    return root
def plain(f):
    raw=f.read_bytes()
    require(raw[:256].decode('utf-8-sig',errors='replace').lstrip().startswith('{'),'剪映草稿格式已变化，无法直接同步。可用「剪映修改单」')
    return raw,json.loads(raw.decode('utf-8-sig'))
def documents(root,b):
    raw,main=plain(path_under(root,'draft_content.json'))
    require(main['id']==b['timeline'],'剪映工程标识已变，停止同步')
    meta=read_json(path_under(root,'draft_meta_info.json'))
    require(meta.get('draft_id')==b.get('app_id') or not b.get('app_id') or b.get('app_id')==b['timeline'],'剪映已替换本草稿，停止同步')
    docs={'draft_content.json':(raw,main)}
    layout=path_under(root,'timeline_layout.json')
    if layout.is_file():
        current=read_json(layout)['activeTimeline']
        require(current==b['timeline'],'当前打开了其他时间线，已暂停')
    project=path_under(root,'Timelines/project.json')
    if project.is_file():
        entry=read_json(project)
        require(entry.get('main_timeline_id')==b['timeline'] and len(entry.get('timelines',[]))==1,'多时间线工程待确认')
        rel='Timelines/'+b['timeline']+'/draft_content.json'
        raw,main=plain(path_under(root,rel))
        require(main['id']==b['timeline'],'主时间线不匹配')
        docs[rel]=(raw,main)
    return docs,main,meta
def clockval(x):return round(x*SR/1e6)
def segments(d):
    return [(t,s) for t in d['tracks'] if t['type']=='audio' for s in t['segments']]
def snapshot(d,st):
    require(abs(d['duration']-st['video']['n']*1e6/SR)<2000 and abs(d.get('fps',30)-st['video']['fps'])<.01,'时长或帧率改变，请先重对画面')
    video=[s for t in d['tracks'] if t['type']=='video' for s in t['segments']]
    v=st['video']
    bounds=[round(f*1e6/v['fps']) for f in [0,*v.get('shots',[]),v['frames']]]
    require(len(video)==len(bounds)-1,'镜头数已改变，请先核对画面')
    pictures={m['id']:Path(m['path']).name for m in d['materials']['videos']}
    for s,a,b in zip(video,bounds,bounds[1:]):
        require(pictures.get(s['material_id'])=='V1.mp4' and s.get('speed',1)==1 and not s.get('reverse'),'主视频已变化')
        for fld in ['target_timerange','source_timerange']:
            r=s[fld]
            require(abs(r.get('start',0)-a)<2000 and abs(r['duration']-(b-a))<2000,'画面剪辑发生变化，暂只支持音频联动')
    mats={m['id']:m for m in d['materials']['audios']}
    rows={}
    for t,s in segments(d):
        key=s['id'];m=mats[s['material_id']]
        require(key not in rows and s.get('speed',1)==1 and not s.get('reverse') and not s.get('common_keyframes') and not s.get('keyframe_refs'),'存在变速、倒放或关键帧，暂停自动回写')
        require(t.get('attribute',0)==0,'剪映音轨锁定或整轨状态改变，暂停同步')
        tt=s['target_timerange'];src=s['source_timerange']
        require(abs(tt['duration']-src['duration'])<=2,'不支持的变速裁切')
        rows[key]=dict(file=Path(m['path'].replace('\\','/')).name,
            start=tt.get('start',0),length=tt['duration'],offset=src.get('start',0),
            volume=round(float(s.get('volume',1)),7),visible=s.get('visible',True),track=t['id'])
    return rows
def signature(st):
    data=st['data'];out={}
    for c in data['clips']:
        t=data['tracks'][c['tr']]
        muted=t['mute'] or c['mute'] or (any(t0['solo'] for t0 in data['tracks']) and not t['solo'])
        out[str(c['id'])]=[c['s'],c['e'],c['of'],st['sources'][c['buf']],c['fi'],c['fo'],c['db'],t['db'],muted,c['mark']]
    return out
def diff(a,b):return {k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}
def revpath(p,i):return p/'revisions'/f'v{i:03d}'
def initial(p,st,title,home):
    rev=revpath(p,st['rev'])
    doc=read_json(rev/title/'draft_content.json')
    require(re.fullmatch('[a-fA-F0-9-]{36}',doc['id']),'时间线 ID 无效')
    rows=snapshot(doc,st)
    ids={key:str(int(v['file'].split('-',1)[0])) for key,v in rows.items()}
    require(set(ids.values())==set(signature(st)) and len(ids)==len(st['data']['clips']),'草稿与工程不对应')
    b=dict(ml=st['id'],title=title,timeline=doc['id'],ids=ids,rows=rows,local=signature(st),base=st['rev'])
    root=resolve(p,b,home)
    docs,d,meta=documents(root,b)
    b['app_id']=meta['draft_id']
    put(p/BIND,b)
    status(p,'ok' if snapshot(d,st)==rows else 'pending','已绑定同一剪映草稿 · '+title)
    return b
def attach(p,home):
    st=read_json(p/'工程.json')
    require(st['linked'] and st['rev']>0,'请先生成并关联剪映草稿')
    if (p/BIND).exists():return read_json(p/BIND)
    return initial(p,st,read_json(revpath(p,st['rev'])/'校验.json')['draft'],home)
def gain_db(x):return 20*math.log10(max(x,1e-9))
def accept(p,root,b,st,current,commit):
    """Pull external edits, including ordinary trims and splits of known sounds."""
    old=b['rows'];change=diff(old,current)
    ids=dict(b['ids']);local=signature(st);pending=diff(b['local'],local)
    touched={ids[k] for k in change if k in ids}
    if touched & pending:
        raise ValueError('两边都改了片段 #'+', #'.join(sorted(touched & pending))+'，保留两边并暂停写回')
    now={str(c['id']):c for c in st['data']['clips']}
    oldstate=read_json(revpath(p,b['base'])/'工程.json')
    original={str(c['id']):c for c in oldstate['data']['clips']}
    saved=read_json(revpath(p,b['base'])/'校验.json')
    maxid=max([2]+[int(i) for i in set(original)|set(now)])
    result=dict(now)
    for key in sorted(change):
        if key not in current:
            result.pop(ids[key],None)
            continue
        row=current[key]
        if key in old:
            src=key
        else:
            choices=[k for k in old if old[k]['file']==row['file']]
            require(len(choices)>0,'剪映加入了未登记的音频，保留现场，暂停自动写回')
            src=min(choices,key=lambda k:abs(old[k]['offset']-row['offset']))
            require(ids[src] not in pending,'分割与待写回修改冲突，暂停写回')
            maxid+=1;ids[key]=str(maxid)
        before=old[src];cid=ids[key];prior=ids[src]
        require(row['file']==before['file'],'素材被外部替换，需重新关联')
        c=copy.deepcopy(original[prior]);c['id']=int(cid)
        start=clockval(row['start']);end=clockval(row['start']+row['length'])
        delta=start-clockval(before['start'])
        if row['length']!=before['length'] or row['offset']!=before['offset'] or src!=key:
            f=path_under(root,'Media/'+row['file'])
            require(f.is_file() and f.suffix.lower()=='.wav','找不到绑定的 WAV')
            wav=pcm(f);off=clockval(row['offset']);length=min(len(wav)-off,end-start)
            require(0<=off<len(wav) and length>0,'裁剪超出音源')
            c['mark']+=c['s']-clockval(before['start'])+clockval(before['offset'])-off
            c.update(buf=addsrc(p,st,wav[off:off+length]),s=start,e=start+length,of=0,fi=0,fo=0)
            st['video'].setdefault('groups',{})[str(c['buf'])]=c['tr']
        else:
            c['s']+=delta;c['e']+=delta
        if row['volume']!=before['volume'] or row['visible']!=before['visible']:
            track=st['data']['tracks'][c['tr']]
            require(not track['mute'] and not any(t['solo'] for t in st['data']['tracks']),'请先结束分组静音或独听，再同步增益')
            c['mute']=not row['visible'] or row['volume']<=0
            if not c['mute']:
                value=gain_db(row['volume']/saved['gain'])-track['db']
                require(-36.001<=value<=12.001,'音量超出沐光可调整范围')
                c['db']=round(min(12.,max(-36.,value)),4)
        result[cid]=c
    st['data']['clips']=list(result.values())
    b['ids']={k:v for k,v in ids.items() if k in current}
    b['rows']=current
    pulled=signature(st)
    # Differences in other clips from an outstanding local edit remain pending.
    left={k:v for k,v in b['local'].items() if k in pending}
    b['local']={**left,**{k:v for k,v in pulled.items() if k not in pending}}
    return pending

def native_patch(root,b,docs,st,p):
    """Patch only the requested clip fields. Preserve foreign fields and segment IDs."""
    rev=revpath(p,st['rev'])
    incoming=rev/'声音缓存'
    proposed=read_json(incoming/'片段.json')
    media={m['id']:m for m in proposed['materials']['audios']}
    incoming_by_id={}
    for t,s in segments(proposed):
        item=media[s['material_id']]
        incoming_by_id[str(int(Path(item['path']).name.split('-')[0]))]=t,s,item
    ids=dict(b['ids']);reverse={v:k for k,v in ids.items()}
    local=signature(st);changed=diff(local,b['local'])
    base=read_json(revpath(p,b['base'])/'校验.json')
    if abs(read_json(rev/'校验.json')['gain']-base['gain'])>.000001:changed|=local.keys()
    if not changed:return
    backups=rev/'写回前'
    records={};copies={};allocated={}
    master={s['id']:copy.deepcopy(s) for _,s in segments(docs[next(reversed(docs))][1])}
    for rel,(raw,doc) in reversed(list(docs.items())):
        existing={s['id']:(t,s) for t,s in segments(doc)}
        bymat={m['id']:m for m in doc['materials']['audios']}
        # A root-level compatibility file may lag the active timeline. Never inject
        # a stale copy back into the active one or resurrect a removed segment.
        primary=rel==next(reversed(docs))
        for cid in sorted(changed,key=int):
            key=reverse.get(cid)
            if key is not None and key not in existing:
                if primary:raise ValueError('剪映片段已改变')
                continue
            if key is not None:
                track,s=existing[key]
                if cid not in local:
                    track['segments'].remove(s)
                    ids.pop(key,None)
                    continue
            elif cid not in local:continue
            newtrack,fresh,item=incoming_by_id[cid]
            if key is None:
                ident=allocated.setdefault(cid,str(uuid.uuid4()).upper())
                ids[ident]=cid
                track=next((t for t in doc['tracks'] if t['type']=='audio' and t.get('name')==newtrack.get('name')),None)
                if track is None:
                    track=copy.deepcopy(newtrack);track['segments']=[]
                    doc['tracks'].append(track)
                s=copy.deepcopy(fresh);s['id']=ident
                track['segments'].append(s)
                speed=next(x for x in proposed['materials']['speeds'] if x['id']==s['extra_material_refs'][0])
                doc['materials'].setdefault('speeds',[]).append(speed)
            if key is not None:
                prev=b['local'][cid]
                gain_only=prev[:6]==local[cid][:6]
                if gain_only and not primary and key in master:
                    for field in ('source_timerange','target_timerange'):
                        s[field]=copy.deepcopy(master[key][field])
            else:gain_only=False
            if not gain_only:
                s['target_timerange']=copy.deepcopy(fresh['target_timerange'])
                old=byFile=None
                if key is not None:
                    old=bymat[s['material_id']]
                    byFile=path_under(root,'Media/'+Path(old['path'].replace('\\','/')).name)
                src=incoming/'Media'/Path(item['path']).name
                same=False
                if byFile and byFile.is_file() and old['id'] in bymat:
                    off=clockval(s['source_timerange'].get('start',0))
                    size=clockval(s['source_timerange']['duration'])
                    import numpy as np
                    same=np.array_equal(pcm(byFile)[off:off+size],pcm(src))
                if not same:
                    material=copy.deepcopy(item)
                    filename=f"MU-{st['rev']:04d}-"+Path(item['path']).name
                    destination=path_under(root,'Media/'+filename)
                    copies[destination]=src
                    prefix=(old or next(iter(bymat.values()),{})).get('path','').replace('\\','/').rsplit('/',1)[0]
                    if '##_' not in prefix:prefix=(root/'Media').as_posix()
                    material.update(path=prefix+'/'+filename,name=filename)
                    doc['materials']['audios'].append(material)
                    s['material_id']=material['id']
                    s['source_timerange']=copy.deepcopy(fresh['source_timerange'])
                else:s['source_timerange']['duration']=fresh['source_timerange']['duration']
            s['volume']=fresh['volume']
            s['last_nonzero_volume']=fresh['last_nonzero_volume']
            if fresh['volume']>0 and s.get('visible') is False:s['visible']=True
        # Re-home an overlapping changed clip only; never disturb the others.
        moving_ids={k for k,cid in ids.items() if cid in changed}
        for t in list(doc['tracks']):
            if t['type']!='audio':continue
            keep=[s for s in t['segments'] if s['id'] not in moving_ids]
            for seg in [s for s in t['segments'] if s['id'] in moving_ids]:
                def span(x):
                    tt=x['target_timerange'];a=tt.get('start',0);return a,a+tt['duration']
                a,z=span(seg)
                if any(span(s)[0]<z-1 and span(s)[1]>a+1 for s in keep):
                    lane=copy.deepcopy(t)
                    lane.update(id=seg['id'][:24]+'-'+str(uuid.uuid5(uuid.NAMESPACE_DNS,seg['id']))[-12:],name='沐光叠音',segments=[seg])
                    doc['tracks'].append(lane)
                else:keep.append(seg)
            t['segments']=sorted(keep,key=lambda s:s['target_timerange'].get('start',0))
        final=snapshot(doc,st)
        if primary:
            require(set(final)==set(ids),'片段标识冲突')
            updated=final
        records[rel]=(raw,dump(doc))
    require(not app_running(),'剪映正在运行，修改留在队列中')
    for dst,src in copies.items():
        if dst.exists():require(digest(dst.read_bytes())==digest(src.read_bytes()),'已有同名音源，暂停写回')
        else:
            with dst.open('xb') as f:f.write(src.read_bytes())
    for rel,(raw,data) in records.items():
        dest=backups/rel
        dest.parent.mkdir(exist_ok=True,parents=True)
        if not dest.exists():dest.write_bytes(raw)
        require(dest.read_bytes()==raw,'写回前备份与当前草稿不一致')
    verify,_,_=documents(root,b)
    require(set(verify)==set(records) and all(verify[k][0]==records[k][0] for k in records),'剪映刚刚保存了新内容，稍后重新合并')
    applied=[]
    try:
        for rel,(raw,data) in sorted(records.items(),key=lambda kv:kv[0]!='draft_content.json'):
            f=path_under(root,rel)
            require(not app_running() and f.read_bytes()==raw,'剪映正在使用草稿，暂停写回')
            atomic(f,data);applied.append((f,raw,data))
        after,latest,_=documents(root,b)
        require(snapshot(latest,st)==updated,'写回验证失败')
        b.update(ids=ids,rows=updated,local=local,base=st['rev'])
        put(p/BIND,b)
    except Exception:
        for f,raw,data in reversed(applied):
            if not app_running() and f.read_bytes()==data:atomic(f,raw)
        raise

def reconcile(p,home,commit,push=True):
    b=read_json(p/BIND);st=read_json(p/'工程.json')
    root=resolve(p,b,home)
    docs,d,meta=documents(root,b)
    current=snapshot(d,st)
    pulled=False
    if current!=b['rows']:
        time.sleep(.26)
        check,d2,_=documents(root,b)
        require({k:d[0] for k,d in check.items()}=={k:d[0] for k,d in docs.items()},'剪映仍在保存，等下一次检测')
        pending=accept(p,root,b,st,current,commit)
        if not pending and any(abs(c['db'])>36 for c in st['data']['clips']):raise ValueError('音量超出编辑范围')
        commit(p,st)
        b['base']=st['rev']
        b['app_id']=meta['draft_id']
        put(p/BIND,b);pulled=True
    if diff(b['local'],signature(st)):
        if not push or app_running():return status(p,'queue','待写回 · 完全退出剪映后自动提交')
        native_patch(root,b,docs,st,p)
        return status(p,'ok','已写回同一剪映草稿 · R'+str(st['rev']))
    return status(p,'ok','已读回剪映 · R'+str(st['rev']) if pulled else '联动正常 · '+b['title'])

def poll(p,home,locked,commit):
    if not (p/BIND).exists():return
    if (p/'.sync.lock').exists():return
    try:
        with locked(p):reconcile(p,home,commit)
    except FileExistsError:pass
    except Exception as exc:status(p,'blocked','联动暂停 · '+str(exc)[:145])

