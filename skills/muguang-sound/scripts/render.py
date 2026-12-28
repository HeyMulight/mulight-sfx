"""Single render transaction for MuLight, cut sheet, preview, and native media."""
from picture import *
from draft import Jianying
import csv, io, uuid, html

def safe(txt):
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',txt)[:38].strip('. ') or '音效'
def sec(frame,fps):return round(frame*SR/fps)
def validate(st,p):
    data=st['data'];v=st['video'];n=v['n']
    if len(data['tracks'])!=3: raise ValueError('需要三组音频')
    if not all(isinstance(x,dict) and isinstance(x['mute'],bool) and isinstance(x['solo'],bool) and -48<=x['db']<=12 for x in data['tracks']): raise ValueError('音轨参数错误')
    lens=[]
    for fn in st['sources']:
        if not re.fullmatch('[a-f0-9]{24}[.]wav',fn):raise ValueError('音源名错误')
        with wave.open(str(p/'media'/fn),'rb') as f:lens.append(f.getnframes())
    ids=set()
    for c in data['clips']:
        if not all(type(c[k]) is int for k in ['s','e','id','buf','tr','of','mark','fi','fo']): raise ValueError('时间和编号请使用整数')
        if not (0<c['id']<=10**7 and c['id'] not in ids and 0<=c['buf']<len(lens) and c['tr']==v.get('groups',{}).get(str(c['buf']),min(c['buf'],2))): raise ValueError('片段编号或来源错误')
        length=c['e']-c['s']
        if not (0<=c['s']<c['e']<=n and 0<=c['of']<=lens[c['buf']]-length and 0<=c['fi']<=n and 0<=c['fo']<=n and -36<=c['db']<=12 and isinstance(c['mute'],bool)): raise ValueError('片段时间或音量越界 #'+str(c['id']))
        if not all(isinstance(c[k],str) and len(c[k])<=300 for k in ['name','lab']):raise ValueError('无效名称')
        ids.add(c['id'])
def cell(t):
    s=str(t)
    return "'"+s if s.lstrip().startswith(('=','+','-','@')) else s

def lanes(clips,v):
    fps=v['fps']
    for c in clips:
        c['_start']=min(v['frames']-1,max(0,math.floor(c['s']*fps/SR+1e-8)))
        c['_stop']=min(v['frames'],max(c['_start']+1,math.ceil(c['e']*fps/SR-1e-8)))
        while c['_start']>0 and sec(c['_start'],fps)>c['s']:c['_start']-=1
        while c['_stop']<v['frames'] and sec(c['_stop'],fps)<c['e']:c['_stop']+=1
    out=[]
    roles=[None]
    if v.get('semantic_lanes'):
        present={c.get('role','其他音效') for c in clips if c['tr']==2}
        pref=['原片现场声','冲击重音','转场动势','界面与提示','动作拟音','环境氛围']
        roles=[r for r in pref if r in present]+sorted(present.difference(pref))
    for tr,role in [(0,None),(1,None)]+[(2,r) for r in roles]:
        rows=[]
        for c in sorted([k for k in clips if k['tr']==tr and (role is None or k.get('role','其他音效')==role)],key=lambda k:(k['_start'],k['id'])):
            avail=[i for i,row in enumerate(rows) if not row or row[-1]['_stop']<=c['_start']]
            preferred=0 if role is not None else v.get('lanes',{}).get(str(c['id']),0)
            if preferred>0 and preferred<32 and preferred>=len(rows):
                rows.extend([[] for _ in range(preferred+1-len(rows))])
                avail=[i for i,row in enumerate(rows) if not row or row[-1]['_stop']<=c['_start']]
            if preferred in avail:i=preferred
            elif preferred==len(rows) and preferred>0:i=preferred;rows.append([])
            elif avail:i=avail[0]
            else:i=len(rows);rows.append([])
            rows[i].append(c)
        out.extend((tr,row) for row in rows if row)
    return out

def summix(p,st,rows):
    total=st['video']['n']
    tracks=st['data']['tracks']
    mix=np.zeros((total,2),dtype=np.float32)
    solo=any(t['solo'] for t in tracks)
    mx=0.
    for tr,row in rows:
        t=tracks[tr]
        for c in row:
            a,b=c['s'],c['e']
            x=pcm(p/'media'/st['sources'][c['buf']])[c['of']:c['of']+b-a]
            if c['fi'] or c['fo']:
                idx=np.arange(len(x))
                g=np.minimum(np.minimum(1,idx/c['fi']) if c['fi'] else 1,(len(x)-idx-1)/c['fo'] if c['fo'] else 1)
                x=np.rint(x*g[:,None]).astype('<i2')
            c['_pcm']=x
            c['_gain']=0.0 if c['mute'] or t['mute'] or (solo and not t['solo']) else 10**((c['db']+t['db'])/20)
            if c['_gain']:
                mix[a:b]+=x*c['_gain']
                mx=max(mx,max(abs(int(x.min())),abs(int(x.max())))*c['_gain'])
    limit=min(1.,29200/max(1.,float(np.abs(mix).max()),mx))
    mix*=limit
    return np.rint(mix).astype('<i2'),limit

def native(p,tmp,st,root,name):
    stage=tmp/name
    media=stage/'Media';media.mkdir(parents=True)
    v=st['video'];fps=v['fps']
    shutil.copyfile(p/'media'/'picture.mp4',media/'V1.mp4')
    shutil.copyfile(p/'media'/'cover.jpg',stage/'draft_cover.jpg')
    jy=Jianying(root,stage,v,v['frames'])
    jy.track('V1 画面','video')
    boundaries=[0,*v.get('shots',[]),v['frames']]
    for start,end in zip(boundaries,boundaries[1:]):
        jy.clip('V1.mp4',start,end)
    rows=lanes([dict(c) for c in st['data']['clips']],v)
    master,limit=summix(p,st,rows)
    marks=[];mapids={}
    for no,(tr,row) in enumerate(rows,1):
        lane_id=sum(1 for tt,_ in rows[:no-1] if tt==tr)
        title=f'A{no} '+v['labels'][tr]
        if tr==2 and v.get('semantic_lanes'):
            title=f'A{no} '+row[0].get('role','其他音效')
        if tr==2 and v.get('legacy') and lane_id<5 and len([1 for k,_ in rows if k==2])==5:
            title=f'A{no} '+['冲击重音','转场动势','材质拟音','动作细节','提示与叠音'][lane_id]
        jy.track(title)
        for c in row:
            a,b=c['_start'],c['_stop']
            f=f"{c['id']:03d}-{safe(c['name'])}.wav"
            x=np.zeros((sec(b,fps)-sec(a,fps),2),'<i2')
            i=c['s']-sec(a,fps)
            x[i:i+len(c['_pcm'])]=c['_pcm']
            savepcm(media/f,x)
            jy.clip(f,a,b,c['_gain']*limit)
            mapids[c['id']]=title
            v.setdefault('lanes',{})[str(c['id'])]=lane_id
            marker=(c['s']+c['mark'])/SR if tr==2 and c.get('lab')!='NAT' and 0<=c['mark']<c['e']-c['s'] else None
            marks.append([c['id'],title,cell(c['lab']),f,round(a/fps,6),round(c['s']/SR,6),round(marker,6) if marker!=None else '',round(c['e']/SR,6),round(c['_gain']*limit,6),cell(c.get('why',''))])
    jy.save()
    # Reopen every actual WAV referenced by the draft. Sum at the native frame positions.
    parsed=read_json(stage/'draft_content.json')
    scenes=parsed['tracks'][0]['segments']
    assert len(scenes)==len(boundaries)-1
    for segment,a,b in zip(scenes,boundaries,boundaries[1:]):
        assert segment['target_timerange']==segment['source_timerange']==dict(start=jy.us(a),duration=jy.us(b)-jy.us(a))
    mats={m['id']:Path(m['path']) for m in parsed['materials']['audios']}
    recon=np.zeros(master.shape,dtype='f4');seen=set()
    for t in parsed['tracks'][1:]:
        last=0
        for seg in t['segments']:
            key=seg['material_id'];f=mats[key]
            assert key not in seen and f.parent==root/name/'Media'
            seen.add(key);buf=pcm(media/f.name)
            span=seg['target_timerange']
            assert last<=span['start']
            last=span['start']+span['duration']
            a=sec(round(span['start']*fps/1e6),fps)
            assert a+len(buf)==sec(round(last*fps/1e6),fps)
            recon[a:a+len(buf)]+=buf*seg['volume']
    diff=float(np.abs(recon-master).max())
    assert diff<=1.1 and len(seen)==len(marks)==len(st['data']['clips'])
    with (tmp/'落点表.csv').open('w',newline='',encoding='utf-8-sig') as fo:
        cw=csv.writer(fo)
        cw.writerow(['片段ID','剪映轨道','源编号','媒体文件','剪映片头秒','素材起点秒','动作落点秒','素材终点秒','最终增益倍数','用途'])
        cw.writerows(sorted(marks,key=lambda m:m[5]))
    savepcm(tmp/'混音.wav',master)
    run('-i',media/'V1.mp4','-i',tmp/'混音.wav','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','256k','-movflags','+faststart',tmp/'预览.mp4')
    assert info(tmp/'预览.mp4')['audio']
    report=dict(revision=st['rev'],draft=name,shots=len(scenes),tracks=len(rows),clips=len(seen),effects=sum(1 for tr,row in rows if tr==2 for c in row if c.get('lab')!='NAT'),rebuildMaxPCM=diff,
                peakDB=round(20*math.log10(max(1.,float(np.abs(recon).max()))/32768),3),gain=limit,lanes=mapids)
    write_json(tmp/'校验.json',report)
    return report

def desk(p,st,report,dst):
    a=TEMPLATES/'desk'
    v=st['video']
    src=[];raw=bytearray()
    for name in st['sources']:
        x=pcm(p/'media'/name).tobytes()
        src.append([len(raw),len(x),2]);raw.extend(x)
    meta=dict(video=v,project=st['id'],rev=st['rev'],title=st['title'],data=st['data'],src=src,report=report,linked=st['linked'])
    seed=json.dumps(meta,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
    template=(a/'desk.html').read_text('utf8')
    js='\n'.join((a/(f+'.js')).read_text('utf8') for f in ('ui','timeline','output'))
    if (p/'联动.json').is_file():
        binding=json.loads((p/'联动.json').read_text('utf8'))
        if binding['base']==st['rev'] and binding['ml']==st['id']:
            spec=dict(title=binding['title'],fps=v['fps'],items={cid:binding['rows'][i] for i,cid in binding['ids'].items()})
            js+='\n'+(a/'jy.js').read_text('utf8').replace('/*JY_BIND*/',json.dumps(spec,ensure_ascii=False).replace('<',r'\u003c'))
    template=template.replace('/*CODE*/',js)
    head,tail=template.split('/*PCM*/')
    with dst.open('wb') as fo:
        fo.write(head.replace('/*SEED*/',seed).encode('utf8'))
        fo.write(base64.b64encode(raw))
        fo.write(tail.encode('utf8'))

