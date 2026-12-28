function download(file,blob){
 const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=file;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),120000)
}
function getpeak(a){let peak=0;for(const chan of a)for(let i=0;i<chan.length;i++)if(Math.abs(chan[i])>peak)peak=Math.abs(chan[i]);return peak}
function interleave(a,g){
 const n=a[0].length,pcm=new Int16Array(n*2);
 for(let k=0;k<n;k++){pcm[k*2]=cap(Math.round(a[0][k]*32768*g),-32768,32767);pcm[2*k+1]=cap(Math.round(a[1][k]*32768*g),-32768,32767)}
 return new Uint8Array(pcm.buffer)
}
function wav(p){
 const b=new Uint8Array(44+p.length),q=new DataView(b.buffer),s=(p,x)=>[...x].forEach((ch,i)=>b[p+i]=ch.charCodeAt(0));
 s(0,'RIFF');q.setUint32(4,p.length+36,true);s(8,'WAVEfmt ');q.setUint32(16,16,true);q.setUint16(20,1,true);q.setUint16(22,2,true);q.setUint32(24,hz,true);q.setUint32(28,hz*4,true);q.setUint16(32,4,true);q.setUint16(34,16,true);s(36,'data');q.setUint32(40,p.length,true);b.set(p,44);return b
}
const crcTab=Uint32Array.from({length:256},(_,i)=>{for(let j=0;j<8;j++)i=(i&1)?(i>>>1)^0xedb88320:i>>>1;return i>>>0});
function crc(a){let v=-1;for(let i=0;i<a.length;i++)v=(v>>>8)^crcTab[(v^a[i])&255];return(v^-1)>>>0}
function zip(list){
 let payload=[],dir=[],off=0,size=0;
 for(let [fn,data] of list){
  let name=new TextEncoder().encode(fn),local=new Uint8Array(30+name.length),d=new DataView(local.buffer);
  d.setUint32(0,0x04034b50,true);d.setUint16(4,20,true);d.setUint16(6,2048,true);d.setUint16(12,0x5d98,true);
  d.setUint32(14,crc(data),true);d.setUint32(18,data.length,true);d.setUint32(22,data.length,true);d.setUint16(26,name.length,true);local.set(name,30);
  let ent=new Uint8Array(46+name.length),q=new DataView(ent.buffer);q.setUint32(0,0x02014b50,true);q.setUint16(4,20,true);ent.set(local.subarray(4,30),6);q.setUint32(42,off,true);ent.set(name,46);
  payload.push(local,data);dir.push(ent);off+=local.length+data.length;size+=ent.length
 }
 let e=new Uint8Array(22),p=new DataView(e.buffer);p.setUint32(0,0x06054b50,true);p.setUint16(8,list.length,true);p.setUint16(10,list.length,true);p.setUint32(12,size,true);p.setUint32(16,off,true);
 return new Blob([...payload,...dir,e],{type:'application/zip'})
}
const names=T.map((t,i)=>'A'+(i+1)+'-'+t);
async function saveAudio(mode,input){
 if(!ready||barrier)return;barrier=1;pause();
 const msg=t=>{$('exportstate').textContent=t;if(!$('exporter').open)toast(t)};
 msg('正在本地合成…');await new Promise(r=>setTimeout(r,32));
 try{
 let filename,blob,adjust=1;
 if(mode==='stems'){
  let planes=[0,1,2].map(i=>mixed(i));let peak=Math.max(...planes.map(getpeak));
  adjust=peak>1?.985/peak:1;
  filename=seed.title+'-分轨.zip';blob=zip(planes.map((a,i)=>[names[i]+'.wav',wav(interleave(a,adjust))]))
 }else{
  const plane=mode==='clip'?mixed(-1,get()):mixed(mode==='track'?input:-1);
  let peak=getpeak(plane);adjust=peak>1?.985/peak:1;
  const bytes=interleave(plane,adjust);
  {
   filename=(mode==='track'?names[input]:mode==='clip'?get().lab+'-'+get().name.replace(/[\\/:*?"<>|]/g,'').slice(0,16):seed.title+'-混音')+'.wav';
   blob=new Blob([wav(bytes)],{type:'audio/wav'})
  }
 }
 download(filename,blob);msg('已生成 '+filename+' · '+(blob.size/1e6).toFixed(1)+' MB'+(adjust===1?'':' · 保护峰值调低 '+(-20*Math.log10(adjust)).toFixed(1)+' dB'))
 }catch(e){msg('导出失败，请检查浏览器可用内存。'+e.message)}
 finally{barrier=0}
}
$('export').onclick=()=>{pause();$('exportstate').textContent='';$('exporter').showModal()};$('outmov').onclick=()=>{if(JSON.stringify(model)!==JSON.stringify(seed.data))return toast('请先同步编辑，再下载预览片');const a=document.createElement('a');a.href='revisions/'+ver+'/预览.mp4';a.download=seed.title+'-'+ver+'.mp4';a.click()};$('outmix').onclick=()=>saveAudio('mix');$('outzip').onclick=()=>saveAudio('stems');$('downloadone').onclick=()=>saveAudio('clip');
names.forEach((s,i)=>{let btn=document.createElement('button');btn.innerHTML=icon(type[i])+Short[i];btn.style.color=colors[i];btn.id='out'+i;btn.onclick=()=>saveAudio('track',i);$('exportone').append(btn)});
$('save').onclick=()=>{
 if(!ready)return;
 saved=JSON.stringify(model);updated();download(seed.title+'-剪辑工程.json',new Blob([JSON.stringify(envelope(),null,1)],{type:'application/json'}));toast('剪辑参数已导出，用文件夹按钮重新打开')
};
$('load').onclick=()=>$('picker').click();
$('picker').onchange=async e=>{
 const f=e.target.files[0];e.target.value='';if(!f||!ready)return;
 try{
 if(f.size>3000000)throw 0;
 const p=JSON.parse(await f.text()),d=p.data,check=(v,min,max)=>Number.isFinite(v)&&v>=min&&v<=max;
 if(!(p.type==='MU2'&&p.project===seed.project&&p.rev===seed.rev||seed.video.legacy&&p.type==='ML-GROK-40-v1')||d.tracks.length!==3||!Array.isArray(d.clips)||d.clips.length>2000)throw 0;
 if(p.type==='ML-GROK-40-v1'){
  if(seed.rev!==1)throw 0;
  for(const c of d.clips){
    const orig=seed.data.clips.find(o=>o.id===c.id);
    if(!orig||orig.tr!==0||c.tr!==0)continue;
    for(const field of ['s','e','of'])if(c[field]-orig[field]===320)c[field]=orig[field];
  }
 }
 for(let m of d.tracks)if(!check(m.db,-48,12)||typeof m.mute!=='boolean'||typeof m.solo!=='boolean')throw 0;
 let ids=new Set();
 for(let c of d.clips){
  if(![c.id,c.tr,c.buf,c.s,c.e,c.of,c.fi,c.fo,c.mark].every(Number.isSafeInteger)||!check(c.id,1,1e7)||ids.has(c.id)||!check(c.s,0,N)||!check(c.e,c.s+1,N)||!check(c.tr,0,2)||c.tr!==(seed.video.groups?.[c.buf]??Math.min(c.buf,2))||!check(c.of,0,srclen(c)-(c.e-c.s))||!check(c.fi,0,N)||!check(c.fo,0,N)||typeof c.mute!=='boolean'||typeof c.name!=='string'||typeof c.lab!=='string'||!check(c.db,-36,12))throw 0;
  ids.add(c.id)
 }
 pause();stash();model=d;serial=Math.max(2,...ids, ...seed.data.clips.map(c=>c.id));sel=d.clips[0]?.id||0;saved=JSON.stringify(model);finish();mag(1);jump(0);toast('已载入保存的剪辑')
 }catch{toast('请用本工程同一版本的参数文件')}
};
async function boot(){
 $('play').disabled=true;
 try{
 v.poster='media/cover.jpg';thumb.src='media/strip.jpg';
 v.src='media/picture.mp4';v.muted=true;
 const raw=bytes('/*PCM*/');
 sources=seed.src.map(a=>{
    let x=new Int16Array(raw.buffer,a[0],a[1]/2),n=x.length/a[2],max=new Uint16Array(Math.ceil(n/64));
    for(let j=0;j<x.length;j++){let k=(j/a[2])>>6;if(Math.abs(x[j])>max[k])max[k]=Math.abs(x[j])}
    return {x,n,max,ch:a[2]}
 });
 await thumb.decode();serial=Math.max(2,...model.clips.map(c=>c.id));saved=JSON.stringify(model);ready=true;$('play').disabled=false;drawStrip();resize();inspect();updated();tick()
 }catch(e){$('status').textContent='载入失败，请用电脑浏览器打开完整文件';console.error(e)}
}


function clockStr(t,places=3){
 let units=Math.round(t*10**places)/10**places;
 return String(Math.floor(units/60)).padStart(2,'0')+':'+(units%60).toFixed(places).padStart(places?3+places:2,'0')
}
const ver='v'+String(seed.rev).padStart(3,'0');
function envelope(){return {type:'MU2',project:seed.project,rev:seed.rev,data:model}}
const local=location.protocol==='http:'&&location.hostname==='127.0.0.1'&&location.pathname.startsWith('/studio/');
let newer=false;
document.title='沐光剪辑台 · '+seed.title+' · '+ver;
one('.pname').textContent=seed.title;one('.tag').textContent='R'+seed.rev+' · '+seed.report.effects+' 条音效';
$('fmt').textContent=seed.video.width+' × '+seed.video.height;
one('footer .mono').textContent=Number(seed.video.fps.toFixed(3))+' FPS';
$('tend').textContent=clockStr(duration);
['seek','start','len','fi','fo'].forEach(n=>$(n).max=String(duration));
$('sync').textContent=local?(seed.linked?'提交修改':'生成本地稿'):'联动说明';
$('sync').title=local?'提交沐光修改，检查剪映写回状态':'如何让 Codex 同步到剪映';
$('sync').onclick=async()=>{
 if(!local){
  $('guide').showModal();
  return
 }
 if(!ready||barrier)return;
 if(newer)return toast('已有新版，请保存你的参数后先合并修改');
 pause();
 if(model.tracks.some(t=>t.solo)&&!confirm('当前开启了独听，其他轨道同步后将静音。确认继续？'))return;
 if(JSON.stringify(model)===JSON.stringify(seed.data))return toast('当前已是同步版本');
 barrier=1;const btn=$('sync');btn.disabled=true;btn.textContent='同步中…';
 one('.app').inert=true;
 try{
   const res=await fetch('commit',{method:'POST',headers:{'Content-Type':'application/json','X-ML-Project':seed.project},body:JSON.stringify(envelope())});
   const ans=await res.json();
   if(!res.ok)throw Error(ans.error);
   dirty=false;location.reload()
 }catch(e){toast(e.message||'连接失败，请保存参数后再试')}
 finally{one('.app').inert=false;barrier=0;btn.disabled=false;btn.textContent=seed.linked?'提交修改':'生成本地稿'}
};
function checkLatest(){
 if(!ready||barrier||newer||document.hidden)return;
 const s=document.createElement('script');s.src='latest.js?r='+Date.now();
 s.onload=()=>{
   s.remove();const r=window.MULIGHT_REV;
   if(r&&r.id===seed.project&&r.rev>seed.rev){
     if(!going&&!drag&&!one('dialog[open]')&&JSON.stringify(model)===JSON.stringify(seed.data)){location.reload();return}
     if(JSON.stringify(model)===JSON.stringify(seed.data))return;
     newer=true;one('.tag').textContent='已有 v'+r.rev+' · 请先保存当前参数';toast('Codex 已提交新版，当前编辑已保留，保存后再刷新')
   }
 };
 s.onerror=()=>s.remove();document.head.append(s)
}
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=''}});
async function showSync(){
 if(!local||!seed.linked||document.hidden||barrier)return;
 try{
 const state=await (await fetch('state',{cache:'no-store'})).json();
 const unsupported=state.code==='blocked'&&state.message.includes('剪映草稿格式已变化');
 $('sync').hidden=unsupported;
 $('sync').style.display=unsupported?'none':'';
 const e=$('status');
 e.style.color=state.code==='ok'?'var(--mint)':'#ffc384';
 e.textContent=(JSON.stringify(model)!==JSON.stringify(seed.data)?'未提交 · ':'')+state.message;
 e.title=state.message
 }catch{ $('status').textContent='联动已断开 · 请先保存参数' }
}
boot();setInterval(checkLatest,local?1600:4500);
if(local){showSync();setInterval(showSync,1650)}

