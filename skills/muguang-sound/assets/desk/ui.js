'use strict';
const $=id=>document.getElementById(id),one=q=>document.querySelector(q),all=q=>Array.from(document.querySelectorAll(q));
const paths={brand:'M2 10v4 M7 5v14 M12 2v20 M17 6v12 M22 9v6',play:'M6 3.5 21 12 6 20.5Z',pause:'M6 4h4v16H6Z M14 4h4v16h-4Z',prev:'M19 5 9 12l10 7ZM5 5v14',next:'M5 5l10 7-10 7ZM19 5v14',first:'M4 5v14M20 5l-8 7 8 7ZM12 5l-8 7 8 7Z',loop:'M19 8l3-3-3-3M22 5H8a5 5 0 00-5 5v2m2 4-3 3 3 3M2 19h14a5 5 0 005-5v-2',shield:'M12 2 3.5 5v6Q4 18 12 22q8-4 8.5-11V5ZM8 12l3 3 5-6',mix:'M4 8v8M8 4v16m4-18v20m4-16v12m4-9v6',end:'M5 5v14h14V5Z',folder:'M2 7V4h8l2 3h10v12H2ZM2 10h19',save:'M3 3h14l4 4v14H3ZM8 3v7h8V3M7 21v-7h10v7',export:'M12 15V3m-5 5 5-5 5 5M4 13v7h16v-7',down:'M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5',cut:'M8 7a3 3 0 11-6 0 3 3 0 116 0ZM8 17a3 3 0 11-6 0 3 3 0 116 0ZM8 8.5l13 11M8 15.5l13-11',undo:'M8 4 3 9l5 5M3 9h12a6 6 0 110 12h-3',redo:'m16 4 5 5-5 5m5-5H9a6 6 0 100 12h3',trash:'M3 6h18M9 6V3h6v3M5 6l1.5 15h11L19 6m-9 4v7m4-7v7',reset:'M3 3v6h6M3 9A9 9 0 1112 21a9 9 0 01-8.5-6',snap:'M4 3h5v9a3 3 0 106 0V3h5v9a8 8 0 11-16 0ZM4 7h5m6 0h5',minus:'M5 12h14',plus:'M5 12h14M12 5v14',full:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',fit:'M3 5v14M21 5v14M7 12h10M10 9l-3 3 3 3m4-6 3 3-3 3',speaker:'M3 9h4l5-5v16l-5-5H3ZM16 8q4 4 0 8m3-11q7 7 0 14',mute:'M3 9h4l5-5v16l-5-5H3ZM16 9l6 6m0-6-6 6',film:'M2 4h20v16H2ZM2 9h20M8 4 5 9m9-5-3 5m9-5-3 5',mic:'M8 6a4 4 0 018 0v5a4 4 0 01-8 0ZM5 10v1a7 7 0 0014 0v-1m-7 8v4m-4 0h8',music:'M9 18V5l12-3v13M9 17a3.5 3 0 11-7 1 3.5 3 0 117-1Zm12-3a3.5 3 0 11-7 1 3.5 3 0 117-1Z',lock:'M5 10h14v11H5ZM8 10V7a4 4 0 018 0v3m-4 5v2',move:'M3 12h18m-4-4 4 4-4 4M7 8l-4 4 4 4',help:'M22 12a10 10 0 11-20 0 10 10 0 1120 0ZM9 9a3 3 0 116 0c0 2-3 2-3 5m0 3v.2',layers:'M2 7l10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5',x:'M6 6l12 12M6 18 18 6'};
const icon=n=>'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[n]+'"/></svg>';
all('[data-i]').forEach(n=>{n.innerHTML=icon(n.dataset.i);if(n.title)n.setAttribute('aria-label',n.title)});
const seed=/*SEED*/,hz=48000,N=seed.video.n,duration=N/hz,frame=hz/seed.video.fps,cap=(x,a,b)=>Math.max(a,Math.min(b,x)),fmt=n=>(n/hz).toFixed(3),db=d=>Math.pow(10,d/20),dbs=d=>(d>0?'+':'')+Number(d.toFixed(1))+' dB',T=seed.video.labels,Short=[T[0].includes('原声')?'原声':'人声','配乐','音效'],colors=['#70e8cd','#b39afc','#ffb560'],fills=['#143e39','#312a4b','#49351f'],kcol=['#236c60','#4d3e74','#78512b'],type=['mic','music','mix'];
const S=$('screen'),cnv=$('canvas'),ctx=cnv.getContext('2d'),v=$('vid'),thumb=new Image();
const bytes=txt=>{const a=new Uint8Array(txt.length*3/4-(txt.endsWith('==')?2:txt.endsWith('=')?1:0));for(let off=0;off<txt.length;off+=524288){let sub=atob(txt.slice(off,off+524288));for(let j=0,k=off*3/4;j<sub.length;j++)a[k+j]=sub.charCodeAt(j)}return a};
const base=()=>structuredClone(seed.data);
let model=base(),sel=seed.data.clips[0]?.id||0,ready=false,sources=[],movHeader,videoData,cur=0,zoom=1,offset=0,w=1,h=1,dpr=1,drawn=[],drag=null,magnetic=true,repeat=false,level=-100,tts,stack=[],future=[],saved='',loopEnd=N,loopStart=0,single=0,serial=0,dirty=false,barrier=0;
const get=()=>model.clips.find(c=>c.id===sel);
const srclen=c=>sources[c.buf].n;
const toast=txt=>{$('toast').textContent=txt;$('toast').classList.add('visible');clearTimeout(tts);tts=setTimeout(()=>$('toast').classList.remove('visible'),2450)};
function tint(el,vx){if(vx!==undefined)el.value=vx;el.style.setProperty('--val',(el.value-el.min)/(el.max-el.min)*100+'%')}
const on=(el,k)=>{el.classList.toggle('on',k);el.setAttribute('aria-pressed',String(!!k))};
const active=i=>!model.tracks[i].mute&&(!model.tracks.some(t=>t.solo)||model.tracks[i].solo);
const weight=(c,i)=>Math.min(1,c.fi?i/c.fi:1,c.fo?(c.e-c.s-i-1)/c.fo:1);
function mixed(tr=-1,only=null,monitor=false){
 const len=only?only.e-only.s:N,L=new Float32Array(len),R=new Float32Array(len);
 for(const c of only?[only]:model.clips){
   if(!only&&(c.mute||tr>=0&&c.tr!==tr||tr<0&&!active(c.tr)))continue;
   const s=sources[c.buf],vol=db(c.db+(only||monitor?0:model.tracks[c.tr].db))*(only?1:seed.report.gain),arr=s.x;
   for(let i=0,j=c.of*s.ch,k=only?0:c.s;i<c.e-c.s;i++,j+=s.ch,k++){
     let g=vol/32768*weight(c,i);L[k]+=arr[j]*g;R[k]+=arr[j+s.ch-1]*g;
   }
 }
 return [L,R]
}
const buses=[null,null,null],buffers=[null,null,null];
let ac=null,an=null,meter=new Float32Array(1024),nodes=[],going=false,epoch=0,token=0,hold=null;
function prepare(){
 if(!ac){ac=new AudioContext({sampleRate:48000,latencyHint:'interactive'});an=ac.createAnalyser();an.fftSize=1024;an.connect(ac.destination);
 for(let i=0;i<3;i++){buses[i]=ac.createGain();buses[i].connect(an)}}
 if(ac.state!=='running')ac.resume()
}
function changeVolumes(){
 if(!ac)return;
 buses.forEach((bus,i)=>{bus.gain.cancelScheduledValues(ac.currentTime);bus.gain.setTargetAtTime(active(i)?db(model.tracks[i].db):0,ac.currentTime,.005)})
}
function pcmBuffer(planes){
 let a=ac.createBuffer(2,planes[0].length,hz);a.copyToChannel(planes[0],0);a.copyToChannel(planes[1],1);return a
}
function cutAudio(){nodes.forEach(n=>{try{n.stop();n.disconnect()}catch{}});nodes=[]}
function cue(){
 cutAudio();if(!going)return;
 const clip=single&&get();
 const isolated=clip?pcmBuffer(mixed(-1,clip)):null;
 epoch=ac.currentTime+.018-cur/hz;
 let n=clip?1:3;
 for(let i=0;i<n;i++){
  let src=ac.createBufferSource();src.buffer=clip?isolated:(buffers[i]??=pcmBuffer(mixed(i,null,true)));
  src.connect(clip?an:buses[i]);src.start(epoch+cur/hz,(cur-(clip?clip.s:0))/hz,Math.max(.001,(loopEnd-cur)/hz));nodes.push(src)
 }
}
function plbtn(){$('play').innerHTML=icon(going||hold?'pause':'play');$('listen').classList.toggle('on',!!single)}
function pause(){
 token++;if(going)cur=cap(Math.round((ac.currentTime-epoch)*hz),loopStart,loopEnd);going=false;hold=null;single=0;cutAudio();v.pause();v.playbackRate=1;plbtn();mark();level=-100;
}
async function play(isolate=false){
 if(!ready)return;
 if(going||hold)pause();
 const c=get(),special=c&&(isolate||repeat);
 loopStart=special?c.s:0;loopEnd=special?c.e:N;single=isolate&&c?c.id:0;
 if(isolate||cur<loopStart||cur>=loopEnd-20)cur=loopStart;
 const local=++token;hold=true;plbtn();prepare();changeVolumes();
 if(!single)for(let i=0;i<3;i++)if(!buffers[i])buffers[i]=pcmBuffer(mixed(i,null,true));
 v.muted=true;v.currentTime=cur/hz;
 try{await v.play();if(local!==token)return;going=true;hold=null;cue();plbtn()}
 catch(e){if(local===token){pause();toast('无法播放，请用桌面 Chrome 或 Edge 打开')}}}
const toggle=()=>going||hold?pause():play();
function jump(x,follow=true){
 if(!ready)return;if(going||hold)pause();cur=Math.round(cap(x,0,N));v.currentTime=cur/hz;mark(follow)
}
function mark(follow=true){
 if(!ready)return;
 if(follow&&(cur<offset||cur>offset+N/zoom)){offset=cap(cur-N/zoom*.12,0,N-N/zoom);paint()}
 const px=toX(cur);$('pin').style.left=cap(px,0,w-2)+'px';$('pin').hidden=px<-.1||px>w+.1;
 $('tcur').textContent=clockStr(cur/hz);tint($('seek'),cur/hz);
 let c=get();$('split').disabled=!c||cur<=c.s+479||cur>=c.e-479;
}
function tick(){
 if(going){
   cur=cap(Math.round((ac.currentTime-epoch)*hz),loopStart,loopEnd);
   if(cur>=loopEnd-1){let solo=!!single,from=loopStart;pause();if(repeat){cur=from;play(solo)}}
   else{
    let d=v.currentTime-cur/hz;
    if(v.readyState>=2&&!v.seeking&&Math.abs(d)>.108){v.currentTime=cur/hz;if(v.paused)v.play().catch(()=>{})}
    else if(!v.paused)v.playbackRate=Math.abs(d)<.021?1:cap(1-d*.55,.956,1.044);
    mark();an.getFloatTimeDomainData(meter);let peak=0;for(let x of meter)peak=Math.max(peak,Math.abs(x));
    level=Math.max(level-1.35,20*Math.log10(peak+1e-6));
   }
 }
 let dbtxt=level<-65?'−∞ dB':level.toFixed(1)+' dB';if($('db').textContent!==dbtxt){$('db').textContent=dbtxt;$('db').style.color=level>0?'var(--pin)':'';$('meter').style.clipPath='inset(0 '+cap(-level/54*100,0,100)+'% 0 0)'}
 requestAnimationFrame(tick)
}
function stash(){stack.push([structuredClone(model),sel]);if(stack.length>80)stack.shift();future=[];updated()}
function updated(){
 dirty=JSON.stringify(model)!==saved;$('status').textContent=JSON.stringify(model)!==JSON.stringify(seed.data)?'已修改 · 尚未同步':(seed.linked?'剪映草稿 · ':'本地草稿 · ')+seed.report.draft;
 $('undo').disabled=!stack.length;$('redo').disabled=!future.length
}
function invalidate(i=-1){if(i<0)buffers.fill(null);else buffers[i]=null}
function finish(i=-1){invalidate(i);updated();drawStrip();inspect();paint();mark(false)}
function historyStep(undo){
 let src=undo?stack:future,dst=undo?future:stack;if(!src.length)return;
 pause();dst.push([model,sel]);[model,sel]=src.pop();finish()
}
function updateClip(fn){const c=get();if(!c)return;pause();stash();fn(c);finish(c.tr)}
function selectClip(id){sel=id;drawStrip();inspect();paint();mark(false)}
function splitAt(){
 const c=get();if(!c)return;pause();
 if(cur<c.s+480||cur>c.e-480){toast('请把播放头放在选中片段内部');return}
 stash();let right={...c,id:++serial,s:cur,of:c.of+cur-c.s,fi:0,mark:c.mark-(cur-c.s)};right.fo=Math.min(right.fo,right.e-right.s);c.e=cur;c.fo=0;c.fi=Math.min(c.fi,c.e-c.s);model.clips.push(right);sel=right.id;finish(c.tr)
}
function drop(){const c=get();if(!c)return;pause();stash();model.clips=model.clips.filter(k=>k.id!==sel);sel=0;finish(c.tr)}
T.forEach((name,i)=>{
 let a=document.createElement('div');a.className='strip';a.style.setProperty('--accent',colors[i]);a.id='track'+i;
 a.innerHTML='<div class="between"><div class="name row"><span>A'+(i+1)+'</span>'+icon(type[i])+Short[i]+'</div><div class="tog"><button class="mute" title="静音'+name+'" aria-label="静音'+name+'">M</button><button class="solo" title="独听'+name+'" aria-label="独听'+name+'">S</button></div></div><div class="between"><input type="range" aria-label="'+name+'音量" min="-48" max="12" value="0" step=".5"><output class="readout"></output></div>';
 $('tracks').appendChild(a);
 for(let key of ['mute','solo'])a.querySelector('.'+key).onclick=()=>{stash();model.tracks[i][key]=!model.tracks[i][key];updated();drawStrip();changeVolumes();paint()};
 const f=a.querySelector('input');f.onpointerdown=()=>{stash()};f.onkeydown=ev=>{if(!ev.repeat&&ev.key.startsWith('Arrow'))stash()};
 f.oninput=()=>{model.tracks[i].db=+f.value;changeVolumes();drawStrip();updated()};
 f.ondblclick=()=>{stash();f.value=0;f.oninput()};a.querySelector('.name').onclick=()=>{let c=model.clips.find(c=>c.tr===i&&c.s<=cur&&c.e>cur)||model.clips.find(c=>c.tr===i);if(c)selectClip(c.id)};
});
function drawStrip(){
 model.tracks.forEach((m,i)=>{
  const a=$('track'+i);a.classList.toggle('off',!active(i));a.classList.toggle('hot',get()?.tr===i);
  on(a.querySelector('.mute'),m.mute);on(a.querySelector('.solo'),m.solo);tint(a.querySelector('input'),m.db);
  a.querySelector('output').innerHTML=dbs(m.db).replace(' dB','<span>&nbsp;dB</span>')
 });$('count').textContent=model.clips.length+' 个音频片段'
}
function inspect(){
 const c=get();$('del').disabled=!c;$('blank').hidden=!!c;$('selected').hidden=!c;$('clipnote').textContent='';
 if(!c)return;
 $('name').textContent=c.name;$('name').title=c.name;$('kind').textContent='#'+c.id+' · '+c.lab;$('editor').style.setProperty('--accent',colors[c.tr]);
 $('start').value=fmt(c.s);$('len').value=fmt(c.e-c.s);$('fi').value=fmt(c.fi);$('fo').value=fmt(c.fo);
 tint($('cvol'),c.db);$('cdb').textContent=dbs(c.db);on($('cmute'),c.mute);
 let marker=c.tr===2&&c.mark>=0&&c.mark<c.e-c.s?'  ·  落点 '+fmt(c.s+c.mark)+' s':'';
 $('clipnote').textContent=(seed.report.lanes[c.id]||T[c.tr])+'  ·  '+fmt(c.s)+' – '+fmt(c.e)+' s'+marker
}
for (const id of ['start','len','fi','fo'])$(id).onchange=()=>{
 if(!Number.isFinite($(id).valueAsNumber)){inspect();return}
 let t=Math.round($(id).valueAsNumber*hz);
 updateClip(c=>{let l=c.e-c.s;if(id==='start'){c.s=cap(t,0,N-l);c.e=c.s+l}
 else if(id==='len'){c.e=c.s+cap(t,480,Math.min(N-c.s,srclen(c)-c.of));c.fo=Math.min(c.fo,c.e-c.s);c.fi=Math.min(c.fi,c.e-c.s)}
 else c[id]=cap(t,0,l)})
};
$('cvol').onpointerdown=()=>{pause();stash()};$('cvol').onkeydown=e=>{if(!e.repeat){pause();stash()}};
$('cvol').oninput=()=>{const c=get();if(!c)return;c.db=+$('cvol').value;tint($('cvol'));$('cdb').textContent=dbs(c.db);invalidate(c.tr);updated();paint()};
$('cvol').ondblclick=()=>updateClip(c=>c.db=0);
$('cmute').onclick=()=>updateClip(c=>c.mute=!c.mute);
$('listen').onclick=()=>going&&single?pause():play(true);
$('undo').onclick=()=>historyStep(true);$('redo').onclick=()=>historyStep(false);
$('split').onclick=splitAt;$('del').onclick=drop;
$('snap').onclick=()=>{magnetic=!magnetic;$('snap').classList.toggle('active',magnetic);toast(magnetic?'已开启吸附':'已关闭吸附')};
$('reset').onclick=()=>{pause();stash();model=base();sel=model.clips[0]?.id||0;finish();jump(0);mag(1);toast('已还原原始混音，可撤销')};
$('home').onclick=()=>jump(0);$('prev').onclick=()=>jump(Math.round(cur/frame-1)*frame);$('next').onclick=()=>jump(Math.round(cur/frame+1)*frame);$('play').onclick=toggle;$('preview').onclick=toggle;$('seek').oninput=e=>jump(Number(e.target.value)*hz);
$('loop').onclick=()=>{if(going||hold)pause();repeat=!repeat;$('loop').classList.toggle('active',repeat);toast(repeat?(get()?'循环选中片段':'循环整条视频'):'已关闭循环')};
$('big').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await $('preview').requestFullscreen()}catch{toast('当前浏览器不支持全屏')}};
$('help').onclick=()=>$('guide').showModal();
all('.close').forEach(n=>n.onclick=()=>n.closest('dialog').close());
