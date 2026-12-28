"""Create and revise local MuLight projects. Run with -B on Windows."""
import argparse, sys
from contextlib import contextmanager
from render import *
import bridge

def home():
    if os.getenv('MULIGHT_DRAFT_DIR'):return Path(os.environ['MULIGHT_DRAFT_DIR']).resolve()
    return Path(os.environ['LOCALAPPDATA'])/'JianyingPro'/'User Data'/'Projects'/'com.lveditor.draft'
def version(i):return f'v{i:03d}'
@contextmanager
def staging(parent):
    # Inherit normal project-directory access on Windows for the files we move out.
    parent=parent.resolve()
    temp=parent/('.mulight-'+uuid.uuid4().hex)
    temp.mkdir(mode=0o755)
    try:
        yield temp
    finally:
        if temp.resolve().parent==parent and not temp.is_symlink() and temp.is_dir():
            shutil.rmtree(temp)
def read(p):
    st=read_json(p/'工程.json')
    if st['format']!='MU2' or not re.fullmatch('[a-f0-9]{32}',st['id']):raise ValueError('请选择沐光工程文件夹')
    return st
@contextmanager
def locked(p):
    marker=p/'.sync.lock'
    with marker.open('x',encoding='ascii') as f:f.write(str(os.getpid()))
    try:yield
    finally:marker.unlink(missing_ok=True)

def source(p,st,params):
    if params.get('type')=='ML-GROK-40-v1' and st['video'].get('legacy') and st['rev']<=1:pass
    elif not (params.get('type')=='MU2' and params.get('project')==st['id'] and params.get('rev')==st['rev']):
        raise ValueError('工程或版本不一致，保留两份修改，先合并再同步')
    data=params['data']
    if not isinstance(data['clips'],list):raise ValueError('片段格式错误')
    before={c['id']:c for c in st['data']['clips']}
    # Only editing metadata, never accept external paths, library roots or source buffers.
    for c in data['clips']:
        ref=before.get(c['id'],{})
        if not ref and not any(q['buf']==c.get('buf') for q in before.values()):raise ValueError('未登记的音源')
        if 'role' in ref:c['role']=ref['role']
        elif 'role' in c and c['role'] not in ('原片现场声','冲击重音','转场动势','界面与提示','环境氛围','动作拟音','其他音效'):raise ValueError('未登记的轨道')
        if 'lane' in c:c.pop('lane')
        if 'lane' in before.get(c['id'],{}):c['lane']=before[c['id']]['lane']
    st['data']=data
def update(p,st,patch):
    if patch.get('rev')!=st['rev']:raise ValueError('请先读取最新版工程编号，再合并变更')
    if set(patch)-{'rev','set','tracks','remove','add','replace'}:raise ValueError('不支持的修改字段')
    clips=st['data']['clips'];byid={c['id']:c for c in clips}
    for change in patch.get('tracks',[]):
        if set(change)-{'tr','db','mute','solo'} or change['tr'] not in [0,1,2]:raise ValueError(change)
        st['data']['tracks'][change['tr']].update({k:v for k,v in change.items() if k!='tr'})
    for item in patch.get('set',[]):
        c=byid[item['id']]
        if set(item)-{'id','db','mute','start','at','length','trim','fade_in','fade_out','name'}:raise ValueError(item)
        if 'trim' in item:
            cut=round(item['trim']*SR)
            c['of']+=cut;c['s']+=cut;c['mark']-=cut
        if 'at' in item or 'start' in item:
            pos=round(item['at']*SR)-c['mark'] if 'at' in item else round(item['start']*SR)
            c['e']+=pos-c['s'];c['s']=pos
        if 'length' in item:c['e']=c['s']+round(item['length']*SR)
        for field,key in [('fade_in','fi'),('fade_out','fo')]:
            if field in item:c[key]=round(item[field]*SR)
        for k in ('db','mute','name'):
            if k in item:c[k]=item[k]
    for rec in patch.get('replace',[]):
        old=byid[rec['id']]
        if old['tr']!=2 or old.get('lab')=='NAT':raise ValueError('只对音效使用 replace')
        ev={'at':(old['s']+old['mark'])/SR,**rec}
        del ev['id']
        design(p,st,[ev]);new=clips.pop()
        new.update(id=old['id'],db=old['db'],mute=old['mute'])
        old.clear();old.update(new)
    design(p,st,patch.get('add',[]))
    for cid in patch.get('remove',[]):clips.remove(byid[cid])

def commit(p,st,force=False):
    single=(p/bridge.BIND).exists()
    validate(st,p)
    if (p/'工程.json').exists():
        prev=read(p)
        if st['id']!=prev['id'] or prev['rev']!=st['rev']:raise ValueError('已有更新版本')
        if prev==st and not force and st['rev']>0:
            vr=version(st['rev'])
            old=read_json(p/'revisions'/vr/'校验.json')
            if single or not st['linked'] or (home()/old['draft']/'draft_meta_info.json').is_file():
                print('时间线未变，沿用 '+vr)
                return old
    st['rev']+=1
    rev=version(st['rev'])
    dst=p/'revisions'/rev
    if dst.exists():raise FileExistsError('已存在 '+str(dst))
    title=f"沐光 {safe(st['title'])[:22]} {rev} {st['id'][:5]}"
    if single:
        title=read_json(p/bridge.BIND)['title']
        bridge.resolve(p,read_json(p/bridge.BIND),home())
    publish=st['linked'] and not single
    root=home() if publish else dst
    if publish and not root.is_dir():raise FileNotFoundError('未找到本机剪映草稿目录，使用 --local 可输出独立工程')
    if (root/title).exists():raise FileExistsError('同名工程已存在，请勿覆盖')
    with staging(p) as folder:
        scratch=Path(folder);tmp=scratch/'revision';tmp.mkdir()
        report=native(p,tmp,st,root,title)
        if single:
            # This is a scratch render, not a second draft. Keep audio deltas and
            # the preview for the history; only the original draft is addressable.
            cache=tmp/'声音缓存'
            cache.mkdir()
            (tmp/title/'draft_content.json').rename(cache/'片段.json')
            (tmp/title/'Media'/'V1.mp4').rename(scratch/'picture.mp4')
            (tmp/title/'Media').rename(cache/'Media')
            (tmp/title).rename(scratch/'scratch-draft')
        write_json(tmp/'工程.json',st)
        desk(p,st,report,scratch/'沐光剪辑台.html')
        (scratch/'latest.js').write_text('window.MULIGHT_REV='+json.dumps({'id':st['id'],'rev':st['rev']})+';',encoding='utf8')
        shutil.copyfile(tmp/'工程.json',scratch/'工程.json')
        if publish:
            # Stage beside the library, then publish as a fresh draft; never touch a JY-owned file.
            with staging(root.parent) as ext:
                partial=Path(ext)/title
                shutil.copytree(tmp/title,partial)
                for f in (tmp/title).rglob('*'):
                    if f.is_file() and (partial/f.relative_to(tmp/title)).stat().st_size!=f.stat().st_size:raise IOError(f.name)
                if (root/title).exists():raise FileExistsError(title)
                partial.rename(root/title)
        dst.parent.mkdir(exist_ok=True);tmp.rename(dst)
        for f in ('沐光剪辑台.html','工程.json','latest.js'):
            os.replace(scratch/f,p/f)
        shortcut=p/'启动沐光联动.cmd'
        if os.name=='nt' and not shortcut.exists():
            shutil.copyfile(TEMPLATES/'launch.cmd',shortcut)
    if publish:
        bridge.initial(p,st,title,home())
        with staging(p) as ui:
            desk(p,st,report,ui/'desk.html')
            os.replace(ui/'desk.html',p/'沐光剪辑台.html')
    print(json.dumps({k:v for k,v in report.items() if k!='lanes'},ensure_ascii=False))
    return report

def apply(p,params,mode='edit',link=None,force=False):
    with locked(p):
        single=(p/bridge.BIND).exists()
        if single:
            if link is False:raise ValueError('此项目已固定草稿，不可用 --local 改变目标')
            try:bridge.reconcile(p,home(),commit,push=False)
            except Exception as exc:
                bridge.status(p,'blocked','联动暂停 · '+str(exc)[:145]);raise
        st=read(p)
        if link is not None:st['linked']=link
        if mode=='edit':update(p,st,params)
        elif mode=='apply':source(p,st,params)
        elif mode=='restore':
            other=read_json(p/'revisions'/version(int(params))/'工程.json')
            if other['id']!=st['id']:raise ValueError('工程不匹配')
            st['sources']=other['sources'];st['data']=other['data'];st['video']=other['video']
        elif mode=='plan':
            st['video']['lanes']={}
            st['data']['clips']=[c for c in st['data']['clips'] if c['tr']!=2 or c.get('lab')=='NAT']
            kept=max([1]+[c['buf'] for c in st['data']['clips']])+1
            st['video']['groups']={k:v for k,v in st['video'].get('groups',{}).items() if int(k)<kept}
            st['sources']=st['sources'][:kept]
            design(p,st,params)
        report=commit(p,st,force)
        if single:
            try:bridge.reconcile(p,home(),commit)
            except Exception as exc:
                bridge.status(p,'blocked','沐光已保存，待写回 · '+str(exc)[:145]);raise
        return report
def init(args,p):
    if p.exists():raise FileExistsError('项目目录已存在。请用 edit 继续编辑或另选新目录')
    p.mkdir(parents=True)
    with locked(p):
        (p/'media').mkdir()
        file=Path(args.video).resolve(strict=True)
        cfg=picture(file,p,args.copy_video or bool(args.legacy))
        plan=analyze(p,cfg,args.style)
        st=dict(format='MU2',id=uuid.uuid4().hex,title=safe(args.title or file.stem),rev=0,video=cfg,linked=bool(args.link),sources=[],data=dict(tracks=[dict(db=0,mute=False,solo=False) for _ in range(3)],clips=[]))
        if args.legacy:
            legacy(p,st,args.legacy)
            if args.lanes:
                with Path(args.lanes).open(encoding='utf-8-sig') as f:
                    old=list(csv.DictReader(f))
                sounds_in_order=[c for c in st['data']['clips'] if c['tr']==2]
                for c,line in zip(sounds_in_order,old,strict=True):
                    if c['lab']!=line['库内编号']:raise ValueError('落点表与素材不一致')
                    cfg.setdefault('lanes',{})[str(c['id'])]=int(line['剪映音轨'].split()[0][1:])-3
        else:
            bases(p,st,file,args.voice,args.bgm)
            if args.plan:plan=read_json(Path(args.plan))
            if not args.prepare:design(p,st,plan)
        validate(st,p)
        if args.prepare:
            write_json(p/'工程.json',st)
            print('待复核',p/'画面索引.jpg',len(plan),'个声音建议')
        else:commit(p,st)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['new','edit','apply','plan','restore','sync','serve','status','bind','pull'])
    parser.add_argument('project',type=Path)
    parser.add_argument('input',nargs='?')
    parser.add_argument('--video');parser.add_argument('--voice');parser.add_argument('--bgm')
    parser.add_argument('--legacy');parser.add_argument('--prepare',action='store_true')
    parser.add_argument('--lanes')
    parser.add_argument('--plan');parser.add_argument('--title')
    parser.add_argument('--copy-video',action='store_true')
    parser.add_argument('--style',choices=['normal','quiet','impact'],default='normal')
    parser.add_argument('--force',action='store_true')
    parser.add_argument('--open',action='store_true')
    flags=parser.add_mutually_exclusive_group()
    flags.add_argument('--link',dest='link',action='store_true')
    flags.add_argument('--local',dest='link',action='store_false')
    parser.set_defaults(link=None)
    args=parser.parse_args()
    p=args.project.resolve()
    if args.command=='new':
        if not args.video:parser.error('缺少 --video')
        init(args,p)
    elif args.command in ('bind','pull'):
        with locked(p):
            if args.command=='bind':bridge.attach(p,home())
            bridge.reconcile(p,home(),commit,push=False)
            st=read(p)
            report=read_json(bridge.revpath(p,st['rev'])/'校验.json')
            with staging(p) as tmp:
                desk(p,st,report,tmp/'desk.html')
                os.replace(tmp/'desk.html',p/'沐光剪辑台.html')
    elif args.command=='status':
        st=read(p)
        if (p/bridge.STATUS).is_file():print(read_json(p/bridge.STATUS))
        print(st['title'],st['rev'],'linked',st['linked'])
        print('音轨',st['data']['tracks'])
        for c in st['data']['clips']:
            print(c['id'],c['lab'],c['name'],round(c['s']/SR,4),round((c['s']+c['mark'])/SR,4),c['db'],'M' if c['mute'] else '')
    elif args.command=='serve':
        from connect import serve
        serve(p,args.open)
    else:
        patch=read_json(Path(args.input)) if args.command in ['plan','apply','edit'] else args.input
        apply(p,patch,args.command,args.link,args.force)
if __name__=='__main__':main()

