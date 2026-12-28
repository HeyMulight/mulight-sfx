"""Build a MuLight production from a timed narration, picture, or both."""
import argparse, math, re
from pathlib import Path
import numpy as np
import muguang as m
from picture import SR, run, pcm, savepcm, extract, info, sounds

def audio(src):
    raw=run('-i',src,'-map','0:a:0','-vn','-ar',SR,'-ac',2,'-f','s16le','pipe:1')
    a=np.frombuffer(raw,'<i2').reshape(-1,2)
    if not len(a) or np.max(abs(a.astype('i4')))<32:
        raise ValueError('音源为空或几乎无声 '+str(src))
    return a

def script_lines(file):
    if not file:return []
    raw=file.read_text(encoding='utf-8-sig').strip()
    lines=[r.strip() for r in raw.splitlines() if r.strip()]
    if len(lines)==1:lines=[r.strip() for r in re.split(r'(?<=[。！？!?])',raw) if r.strip()]
    if not lines or any(len(s)>200 for s in lines):raise ValueError('文案请按意群换行，每行 1 到 200 字')
    return lines

def borders(lines,x,nframes,fps,starts):
    if not lines:return [0,nframes]
    if starts is not None:
        marks=[round(float(t)*fps) for t in starts]+[nframes]
        if len(marks)!=len(lines)+1 or marks[0]!=0 or any(b<=a for a,b in zip(marks,marks[1:])):
            raise ValueError('每句需要一个递增的起始秒，第一句从 0 开始，末句在画面结束前开始')
        return marks
    weights=[max(2,len(re.sub(r'\s','',s))) for s in lines]
    target=np.cumsum(weights)[:-1]/sum(weights)*min(nframes,len(x)*fps/SR)
    v=m.envelope(x)
    cuts=[0]
    for i,t in enumerate(target):
        radius=round(fps*.45)
        a=max(round(t)-radius,cuts[-1]+1)
        b=min(round(t)+radius,nframes-(len(lines)-i-1))
        if a>b:raise ValueError('句数过密，请重排文案')
        def cost(k):
            idx=min(len(v)-1,round(k*100/fps))
            return v[idx]+.3*abs(k-t)/fps
        cuts.append(min(range(a,b+1),key=cost))
    return cuts+[nframes]

def srt(p,lines,marks,fps):
    def fmt(f):
        s,ms=divmod(round(f*1000/fps),1000)
        mins,s=divmod(s,60)
        return f'{mins//60:02}:{mins%60:02}:{s:02},{ms:03}'
    if lines:
        (p/'字幕.srt').write_text(''.join(f'{i+1}\n{fmt(marks[i])} --> {fmt(marks[i+1])}\n{s}\n\n' for i,s in enumerate(lines)),encoding='utf-8-sig')

def cut(src,out,cuts):
    has=info(src)['audio']
    parts=[];terms=[];ends=[]
    for i,(a,b) in enumerate(cuts):
        a,b=float(a),float(b)
        if not (0<=a<b<86400):raise ValueError('剪辑区间错误')
        parts.append(f'[0:V:0]trim=start={a}:end={b},setpts=PTS-STARTPTS[v{i}]')
        terms.append(f'[v{i}]')
        if has:
            parts.append(f'[0:a:0]atrim=start={a}:end={b},asetpts=PTS-STARTPTS[a{i}]')
            terms.append(f'[a{i}]')
        ends.append((ends[-1] if ends else 0)+b-a)
    if not ends:raise ValueError('剪辑区间为空')
    parts.append(''.join(terms)+f'concat=n={len(cuts)}:v=1:a={int(has)}[out]'+('[snd]' if has else ''))
    run('-i',src,'-filter_complex',';'.join(parts),'-map','[out]',*(['-map','[snd]','-c:a','aac','-b:a','256k'] if has else []),
        '-c:v','libx264','-crf',15,'-preset','veryfast','-pix_fmt','yuv420p',out)
    return ends

def join_takes(file,lines,target):
    items=m.read_json(file)
    if not isinstance(items,list) or not lines or len(items)!=len(lines):
        raise ValueError('请按文案顺序为每行提供一个本地音频文件')
    starts=[];blocks=[];count=0
    for name in items:
        src=file.parent/name
        samples=audio(src.resolve(strict=True)).copy()
        starts.append(count/SR)
        edge=min(192,len(samples)//4)
        if edge:
            ramp=np.linspace(0,1,edge)[:,None]
            samples[:edge]=np.rint(samples[:edge]*ramp)
            samples[-edge:]=np.rint(samples[-edge:]*ramp[::-1])
        pad=(-len(samples))%1600
        count+=len(samples)+pad
        blocks.extend([samples,np.zeros((pad,2),'<i2')])
    savepcm(target,np.concatenate(blocks))
    return starts

def assemble(a,p,tmp):
    lines=script_lines(a.script)
    starts=m.read_json(a.starts) if a.starts else None
    if a.takes:
        a.voice=tmp/'joined.wav'
        starts=join_takes(a.takes,lines,a.voice)
    x=audio(a.voice) if a.voice else None
    footage=a.video
    ends=[]
    if a.cuts:
        ends=cut(footage,tmp/'cut.mp4',m.read_json(a.cuts))
        footage=tmp/'cut.mp4'
    if not footage:
        from motion import render
        nframes=math.ceil(len(x)*30/SR)
        marks=borders(lines,x,nframes,30,starts)
        footage=tmp/'motion.mp4'
        headings=script_lines(a.headlines) if a.headlines else lines
        if len(headings)!=len(lines):raise ValueError('画面重点与文案行数应一致')
        render(headings,marks,footage)
    if a.original_dialogue and not info(footage)['audio']:raise ValueError('源片没有可用对白，请提供独立旁白')
    if a.bgm:
        music_len=len(audio(a.bgm))/SR
    args=argparse.Namespace(video=footage,voice=a.voice,bgm=a.bgm,title=a.title or (a.video or a.script).stem,
        copy_video=not a.video,legacy=None,style=a.style,prepare=True,plan=None,link=a.link)
    m.init(args,p)
    st=m.read(p); v=st['video']; fps=v['fps']; n=v['n']; nf=v['frames']
    if ends and abs(ends[-1]-n/SR)>max(.16,len(ends)/fps):
        raise ValueError('剪辑后时长异常，核对源片范围')
    if x is not None and len(x)>n+SR*.06 and np.max(abs(x[n:].astype('i4')))>128:
        raise ValueError('配音长于画面，请先调整句子或延长画面，避免截断')
    if x is None:
        x=pcm(p/'media'/st['sources'][0])
        if np.max(abs(x.astype('i4')))<32:raise ValueError('原片近乎无声，不能充当原声对白')
    marks=borders(lines,x,nf,fps,starts)
    if a.bgm:
        bg=pcm(p/'media'/st['sources'][1]).copy()
        stop=min(n,round(music_len*SR))
        if n-stop>SR*.5:print('注意：配乐早于画面结束',round((n-stop)/SR,2),'秒，检查是否为有意留白')
        size=min(stop,round(.38*SR))
        bg[stop-size:stop]=np.rint(bg[stop-size:stop]*np.linspace(1,0,size)[:,None])
        buf=m.addsrc(p,st,bg)
        st['sources'][1]=st['sources'].pop(buf)
    v['semantic_lanes']=True
    v['labels'][0]='旁白' if a.voice else '原片对白与原声'
    v['labels'][2]='音效与现场声' if a.voice and v['has_source'] else '音效'
    clips=st['data']['clips']
    if lines:
        clips[:]=[c for c in clips if c['tr']!=0]
        for i,(s,e) in enumerate(zip(marks,marks[1:])):
            t=m.sec(s,fps)
            clips.append(m.clip(1 if not i else i+3,0,t,m.sec(e,fps),0,lines[i],'A1',of=t))
    if a.voice and v['has_source']:
        nat=m.addsrc(p,st,extract(footage,n))
        c=m.clip(3,2,0,n,nat,'原片现场声','NAT',role='原片现场声')
        c.update(db=a.natural_db,mute=a.mute_source)
        clips.append(c)
        v['replaced_source']=False
    plan=m.read_json(p/'检测建议.json')
    cuts=([round(t*fps) for t in ends[:-1]] if ends else
          ([r['frame'] for r in plan if r['why']=='切镜'] if a.video else marks[1:-1]))
    if a.shots:cuts=[round(float(t)*fps) for t in m.read_json(a.shots)]
    if any(not 0<t<nf for t in cuts):raise ValueError('分镜点超出画面')
    v['shots']=sorted(set(cuts))
    if not a.video:
        plan=[]
        for i,(s,line) in enumerate(zip(marks,lines)):
            pos=round((s+min(3,(marks[i+1]-s)//3))/fps,6)
            hits=[k for k,item in sounds.items() if any(w in line for w in item.get('keywords',[]))]
            if not hits and i%2 and a.style=='quiet':continue
            if n/SR-pos<.08 or (plan and pos-plan[-1]['at']<.48):continue
            plan.append(dict(at=pos,sfx=hits[0] if hits else [2,11,23,3,18,7][i%6],db={'normal':-18,'impact':-15,'quiet':-23}[a.style],why='字卡入场'))
    if a.cues:plan=m.read_json(a.cues)
    if not isinstance(plan,list):raise ValueError('声音表应为数组')
    m.write_json(p/'拟音方案.json',plan)
    srt(p,lines,marks,fps)
    m.write_json(p/'分镜.json',dict(fps=fps,seconds=n/SR,shots=v['shots'],lines=lines,
        starts=[round(t/fps,6) for t in marks[:-1]] if lines else [],estimated=bool(lines and starts is None)))
    m.validate(st,p)
    m.write_json(p/'工程.json',st)
    if not a.prepare:m.apply(p,plan,'plan')
    else:print('已准备',len(plan),'个拟音落点；复核后用 muguang.py plan 提交')

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project',type=Path)
    for key in ('video','script','starts','shots','bgm','cuts','cues'):
        cli.add_argument('--'+key,type=Path)
    voice=cli.add_mutually_exclusive_group(required=True)
    voice.add_argument('--voice',type=Path)
    voice.add_argument('--takes',type=Path)
    cli.add_argument('--headlines',type=Path)
    voice.add_argument('--original-dialogue',action='store_true')
    cli.add_argument('--natural-db',type=float,default=-18)
    cli.add_argument('--mute-source',action='store_true')
    cli.add_argument('--prepare',action='store_true')
    cli.add_argument('--title')
    cli.add_argument('--style',choices=['normal','quiet','impact'],default='normal')
    link=cli.add_mutually_exclusive_group(required=True)
    link.add_argument('--link',action='store_true')
    link.add_argument('--local',action='store_true')
    a=cli.parse_args()
    if a.headlines and a.video:cli.error('重点字卡只用于文案动效入口')
    if a.takes and (a.starts or not a.script):cli.error('分句录音自动计算起点，请提供逐行文案并去掉 --starts')
    if not a.video and (not a.script or not (a.voice or a.takes) or a.cuts):cli.error('文案入口需要 --script 和 --voice，剪辑区间需配合 --video')
    if a.starts and not a.script:cli.error('--starts 请配合 --script')
    p=a.project.resolve()
    if p.exists():cli.error('项目已存在，请用 muguang.py 更新')
    p.parent.mkdir(exist_ok=True,parents=True)
    with m.staging(p.parent) as tmp:assemble(a,p,tmp)
if __name__=='__main__':main()

