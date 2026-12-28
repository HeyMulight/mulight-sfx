"""Local picture analysis and source extraction. All times in the editor are integer 48 kHz samples."""
import base64, json, re, shutil, subprocess, os, math, wave
from pathlib import Path
from fractions import Fraction
from PIL import Image,ImageDraw
import numpy as np
from draft import read_json,write_json,TEMPLATES
SR=48000
BANK= TEMPLATES/'sounds'
sounds={s['id']:s for s in read_json(BANK/'index.json')}

def ff(*args):
    app=shutil.which('ffmpeg') or 'C:/Program Files/ffmpeg/bin/ffmpeg.exe'
    return [app,'-nostdin','-hide_banner','-protocol_whitelist','file,pipe',*map(str,args)]

def run(*args):
    r=subprocess.run(ff('-v','error','-y',*args),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if r.returncode: raise RuntimeError(r.stderr.decode('utf8','replace')[-720:])
    return r.stdout

def info(file):
    log=subprocess.run(ff('-i',file),capture_output=True).stderr.decode('utf8','replace')
    line=next((s for s in log.splitlines() if 'Video:' in s and 'attached pic' not in s),'')
    dims=re.search(r'\b(\d{2,6})x(\d{2,6})\b',line)
    if not dims: raise ValueError('无法读取画面 '+log[-360:])
    rate=re.search(r'([\d.]+) fps',line) or re.search(r'([\d.]+) tbr',line)
    fps=float(rate[1]) if rate else 30
    if fps<1 or fps>120: fps=30.
    for n in (24,30,60,120):
        if abs(fps-n*1000/1001)<.006: fps=n*1000/1001
    return dict(width=int(dims[1]),height=int(dims[2]),fps=fps,audio='Audio:' in log,
                rotate=bool(re.search(r'rotate\s*:\s*-?(90|180|270)|rotation of -?[1-9]',log)),avc='h264' in line)

def picture(file,p,copy=False):
    m=info(file)
    out=p/'media'/'picture.mp4'
    if copy and m['avc'] and not m['rotate']:
        run('-i',file,'-map','0:V:0','-an','-c:v','copy','-movflags','+faststart',out)
    else:
        fps=str(Fraction(m['fps']).limit_denominator(100000))
        run('-i',file,'-map','0:V:0','-an','-vf',f'fps={fps},scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1','-c:v','libx264','-threads',6,'-preset','veryfast','-crf',16,'-pix_fmt','yuv420p','-movflags','+faststart',out)
    meta=info(out)
    assert not meta['audio']
    meta['has_source']=m['audio']
    return meta

def pcm(path):
    with wave.open(str(path),'rb') as f:
        if f.getsampwidth()!=2 or f.getframerate()!=SR or f.getnchannels()!=2: raise ValueError(str(path))
        return np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2)
def savepcm(path,x):
    with wave.open(str(path),'wb') as f:
        f.setparams((2,2,SR,0,'NONE',''))
        f.writeframes(x.astype('<i2',copy=False).tobytes())
def extract(file,total):
    a=run('-i',file,'-map','0:a:0','-vn','-af','aresample=async=1:first_pts=0','-ar',SR,'-ac',2,'-t',total/SR,'-f','s16le','pipe:1')
    x=np.frombuffer(a,'<i2').reshape(-1,2)[:total]
    return np.pad(x,((0,max(0,total-len(x))),(0,0)))

def analyze(p,cfg,style):
    path=p/'media'/'picture.mp4'
    # Process every displayed frame, retaining only statistics, thumbnails and salient stills.
    fps=cfg['fps']
    portrait=cfg['width']<cfg['height']
    w,h=(72,128) if portrait else (128,72)
    if .9<cfg['width']/cfg['height']<1.1: w,h=96,96
    prev=None; history=[]; thumbs=[]
    with subprocess.Popen(ff('-v','error','-i',path,'-an','-vf',f'scale={w}:{h}:flags=area','-vsync',0,'-pix_fmt','rgb24','-f','rawvideo','pipe:1'),stdout=subprocess.PIPE) as proc:
        while True:
            raw=proc.stdout.read(w*h*3)
            if not raw: break
            fr=np.frombuffer(raw,np.uint8).reshape(h,w,3)
            gray=fr.mean(axis=2,dtype=np.float32)
            if prev is None: prev=gray
            delta=np.abs(gray-prev)
            heat=delta.mean(axis=0)
            x=float((heat@np.linspace(-1,1,w))/(heat.sum()+.001))
            history.append((float(delta.mean()),float((delta>28).mean()),float(gray.mean()-prev.mean()),x))
            if len(thumbs)==0 or len(history)-1>=len(thumbs)*fps*.5: thumbs.append(fr)
            prev=gray
        if proc.wait() or not history: raise ValueError('画面解码失败')
    cfg['frames']=len(history)
    cfg['n']=round(len(history)/fps*SR)
    dur=cfg['n']/SR
    a=np.asarray(history)
    interval={'quiet':2.0,'normal':1.12,'impact':.62}[style]
    win=max(2,round(.42*fps))
    proposals=[]
    for i,(mean,area,flash,x) in enumerate(a):
        if not i or i/fps>dur-.08:continue
        near=a[max(0,i-win):min(len(a),i+win+1),0]
        floor=float(np.median(near))
        jump=mean/max(.8,floor)
        if area>.31 and mean>20 and jump>1.8: kind='切镜' if abs(flash)<55 else '亮暗突变'
        elif mean>6 and area>.07 and jump>1.45:kind='运动加速'
        elif area>.007 and jump>2.0 and mean>1.1:kind='局部弹出'
        elif mean<2 and i>2 and a[i-1,0]>max(5.,mean*3):kind='动作落稳'
        else: continue
        dt=max(1,round(fps*.09))
        if kind!='动作落稳' and mean<np.max(a[max(0,i-dt):i+dt+1,0]): continue
        score=min(mean,70)+min(jump*1.9,24)+area*22+(10 if kind=='动作落稳' else 0)
        proposals.append((score,i,kind,round(x*.55,3)))
    chosen=[]
    for q in sorted(proposals,reverse=True):
        if all(abs(q[1]-v[1])>interval*fps for v in chosen):chosen.append(q)
        if len(chosen)>=max(1,math.ceil(dur/(interval*1.6))):break
    rules={'切镜':([11,12,18],-17),'亮暗突变':([14,20,7],-16),'运动加速':([11,46,8],-20),'局部弹出':([21,23,62,49],-20),'动作落稳':([2,3,53,10],-19)}
    plan=[];counts={}
    for score,i,k,pan in sorted(chosen,key=lambda v:v[1]):
        ids,db=rules[k];count=counts.get(k,0);counts[k]=count+1
        plan.append(dict(at=round(i/fps,6),sfx=ids[count%len(ids)],db=db+{'quiet':-4,'impact':2}.get(style,0),pan=pan,why=k,frame=i))
        if style=='impact' and k in ['切镜','亮暗突变'] and score>65 and i/fps+.05<dur:
            plan.append(dict(at=round(i/fps+.028,6),sfx=2 if k=='亮暗突变' else 14,db=-19,why='转场后重音'))
    write_json(p/'检测建议.json',plan)
    count=min(140,len(thumbs))
    cfg['thumbs']=count
    idx=np.linspace(0,len(thumbs)-1,count).round().astype(int)
    Image.fromarray(np.concatenate([thumbs[i] for i in idx],axis=1)).save(p/'media'/'strip.jpg',quality=84)
    cfg.update(tw=w,th=h)
    fields=sorted(set([min(len(thumbs)-1,round(v['at']*2)) for v in plan]+list(np.linspace(0,len(thumbs)-1,10).round().astype(int))))
    fields=[fields[k] for k in np.linspace(0,len(fields)-1,min(32,len(fields))).round().astype(int)]
    ww=170 if portrait else 260;hh=round(ww*h/w);cols=6 if portrait else 4
    grid=Image.new('RGB',(cols*(ww+4),math.ceil(len(fields)/cols)*(hh+25)),(23,25,30))
    d=ImageDraw.Draw(grid)
    for j,i in enumerate(fields):
        xx,yy=(j%cols)*(ww+4),(j//cols)*(hh+25)
        grid.paste(Image.fromarray(thumbs[i]).resize((ww,hh)),(xx,yy))
        d.text((xx+4,yy+hh+4),'%.2f s'%(math.ceil(i*.5*fps)/fps),fill='white')
    grid.save(p/'画面索引.jpg',quality=92)
    cover=min(range(len(thumbs)),key=lambda i:abs(i-min(4,len(thumbs)//2))*.5-float(thumbs[i].std())*.05)
    run('-ss',str(cover/2),'-i',path,'-frames:v',1,'-vf','scale=480:-2','-q:v',3,p/'media'/'cover.jpg')
    if not (p/'media'/'cover.jpg').exists():Image.fromarray(thumbs[cover]).save(p/'media'/'cover.jpg')
    return plan

def envelope(voice):
    block=480
    x=voice.astype('f4')/32768
    y=np.pad(x,((0,(-len(x))%block),(0,0))).reshape(-1,block*2)
    rms=np.sqrt(np.mean(y*y,axis=1))
    env=np.clip((20*np.log10(rms+1e-6)+46)/24,0,1)
    env=np.lib.stride_tricks.sliding_window_view(np.pad(env,(14,4)),19).max(1)
    return np.convolve(np.pad(env,(4,4)),np.ones(9)/9,'valid')

def sound_role(idx):
    if idx in (4,6,14,20):return '冲击重音'
    if 11<=idx<=19:return '转场动势'
    if 21<=idx<=30 or idx in (51,52,53,54,55,62):return '界面与提示'
    if 31<=idx<=40:return '环境氛围'
    return '动作拟音'

def clip(cid,tr,s,end,buf,name,lab,mark=0,of=0,**kw):
    return dict(id=cid,tr=tr,s=s,e=end,buf=buf,name=name,lab=lab,mark=mark,of=of,fi=0,fo=0,db=0,mute=False,**kw)
def addsrc(p,state,x):
    # Immutable content-addressed source audio keeps old revisions usable.
    import hashlib
    a=np.ascontiguousarray(x,dtype='<i2')
    name=hashlib.sha256(a.tobytes()).hexdigest()[:24]+'.wav'
    dst=p/'media'/name
    if not dst.exists():savepcm(dst,a)
    state['sources'].append(name)
    return len(state['sources'])-1
def bases(p,state,file,voice,bgm):
    cfg=state['video'];n=cfg['n']
    for tr,src,name in [(0,voice or (file if cfg['has_source'] else None),'独立人声' if voice else '视频原声'),(1,bgm,'配乐')]:
        x=extract(src,n) if src else np.zeros((n,2),'<i2')
        if not tr:
            detector=envelope(x);np.save(p/'media'/'level.npy',detector,allow_pickle=False)
        if tr==1 and src:
            # Ride the track conservatively beneath the supplied dialogue or existing original.
            ref=max(1.,np.max(abs(x.astype(float))))
            gain=min(1.,32768*.28/ref)*10**(-8*detector/20)
            x=np.rint(x*np.repeat(gain,480)[:n,None]).astype('<i2')
        buf=addsrc(p,state,x)
        if src:state['data']['clips'].append(clip(tr+1,tr,0,n,buf,name,['A1','BGM'][tr]))
    cfg['labels']=['独立人声' if voice else '视频原声','配乐','音效']
    if voice:cfg['replaced_source']=True

def design(p,state,plan):
    detector=np.load(p/'media'/'level.npy',allow_pickle=False)
    n=state['video']['n'];clips=state['data']['clips']
    cid=max([2]+[c['id'] for c in clips])
    for event in plan:
        idx=event['sfx']
        if type(idx) is not int:raise ValueError('音效编号必须是整数')
        if idx in sounds:
            spec=sounds[idx]
            src=BANK/f'{idx:02d}.wav'
        elif 101<=idx<=999:
            src=p/'补充音效'/f'{idx}.wav'
            if not src.is_file() or not src.resolve().is_relative_to(p.resolve()) or 'anchor' not in event:
                raise ValueError('补充音效需要项目内 WAV 及 anchor')
            spec={'name':str(event.get('name',f'补充音效{idx}'))[:48],'anchor':event['anchor']}
        else:raise ValueError('未知音效编号 '+str(idx))
        hit=round(float(event['at'])*SR);speed=float(event.get('speed',1))
        pan=float(event.get('pan',0));peak=float(event.get('db',-17))
        if not (0<=hit<n and .35<=speed<=3 and -1<=pan<=1 and -60<=peak<=0):raise ValueError(event)
        raw=pcm(src)
        at=round(float(event.get('anchor',spec['anchor']))*SR)
        if not 0<=at<len(raw):raise ValueError('素材锚点越界')
        before=round(float(event.get('before',.45))*SR)
        after=round(float(event.get('after',.82))*SR)
        left=max(0,hit-before,hit-int(at/speed))
        right=min(n,hit+after,hit+math.ceil((len(raw)-at)/speed))
        if right-left<480 or not left<=hit<right:raise ValueError('音效裁剪范围不正确')
        ix=np.arange(left,right)
        coords=(ix-hit)*speed+at
        x=np.stack([np.interp(coords,np.arange(len(raw)),raw[:,ch]) for ch in [0,1]],axis=1)
        x*=10**(peak/20)*32767/max(1,np.max(abs(x)))
        fade=np.clip(np.minimum((ix-left)/min(240,max(1,hit-left)),(right-1-ix)/min(2400,max(1,right-hit-1))),0,1)
        if hit==left:fade[0]=1.
        x*=((fade*10**(-5.5*detector[ix//480]/20))[:,None]*np.sqrt([1-pan,1+pan]))
        x*=min(1.,31000/max(1.,np.max(abs(x))))
        buf=addsrc(p,state,np.rint(x))
        cid+=1
        clips.append(clip(cid,2,left,right,buf,spec['name'],f'SFX {idx:02d}',hit-left,why=str(event.get('why','手动指定')),design=event,role=sound_role(idx)))

def legacy(p,state,html):
    text=Path(html).read_text(encoding='utf8')
    seed=json.JSONDecoder().raw_decode(text.split('const seed=',1)[1])[0]
    raw=base64.b64decode(text.split("const raw=bytes('",1)[1].split("'",1)[0],validate=True)
    for offset,size,ch in seed['src']:
        if ch not in (1,2) or not 0<=offset<offset+size<=len(raw): raise ValueError('音源越界')
        x=np.frombuffer(raw[offset:offset+size],'<i2').reshape(-1,ch)
        addsrc(p,state,x if ch==2 else np.repeat(x,2,axis=1))
        if not offset:np.save(p/'media'/'level.npy',envelope(x if ch==2 else np.repeat(x,2,axis=1)))
    state['data']['clips']=seed['clips']
    # Contiguous phrases share one underlying VO. Snap both sides of each cut
    # to the same frame and keep the source offsets in exact alignment.
    fps=state['video']['fps']
    for c in seed['clips']:
        if c['tr']==0 and c['s']==c['of']:
            c['s']=c['of']=round(round(c['s']*fps/SR)*SR/fps)
            c['e']=round(round(c['e']*fps/SR)*SR/fps)
    state['video'].update(labels=['普通话男声','电子配乐','音效'],legacy=True)
    if state['video']['n']!=40*SR:raise ValueError('旧版沐光时间线需要原 40 秒画面')

