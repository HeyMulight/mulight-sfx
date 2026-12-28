;(function jyPanel(){
const ref=/*JY_BIND*/, connected=location.protocol==='http:'&&location.hostname==='127.0.0.1'&&location.pathname.startsWith('/studio/')&&!!seed.project;
const origin=base(), button=document.createElement('button'), dialog=document.createElement('dialog');
button.id='jyList';button.textContent='剪映修改单';button.title='对照网页初始版本，核对改动后再交给剪映';
button.style.cssText='background:#243d37;color:#9df5db;border:1px solid #365a50;font-weight:600';
$('save').after(button);dialog.id='jyDialog';dialog.style.width='min(630px,94vw)';
dialog.innerHTML=`<div class="between"><h2>剪映修改单</h2><button class="ic" id="jyClose" aria-label="关闭">✕</button></div>
<div id="jyTitle" style="color:#81dfc6;font-size:13px;margin:12px 0"></div>
<p id="jyInfo" role="status" style="line-height:1.7"></p>
<textarea id="jyText" aria-label="修改内容" readonly spellcheck="false" style="display:block;width:100%;height:clamp(124px,26vh,300px);padding:14px;color:#e6eaed;background:#101316;border:1px solid #363d43;border-radius:9px;font:14px/1.85 system-ui;resize:vertical;box-sizing:border-box"></textarea>
<p id="jyNote" style="color:#ffca88;line-height:1.55"></p>
<p style="line-height:1.6">按沐光初始版本对比。剪映里手动改过的内容不会回传，请先核对原位置。复制后可粘贴到剪映左侧「剪辑助手」，执行可能消耗剪映积分。</p>
<div id="jyReview" hidden><label style="font-size:13px;display:flex;gap:8px;align-items:flex-start;line-height:1.6"><input type="checkbox" id="jyAccept" style="margin:4px 0">已核对当前工程及上方清单，同意将本次任务及必要的账号和设备信息交给剪映处理，允许使用剪映积分并修改原工程。</label></div>
<div style="display:flex;gap:9px;flex-wrap:wrap;margin-top:16px;justify-content:flex-end"><button id="jyCheck">检查剪映</button><button id="jyCopy" class="action">复制指令</button><button id="jySend" style="display:none">提交给剪映助手</button></div>`;
document.body.append(dialog);
let sending=false, ticket=0, report=null;
const sec=n=>Number(n).toFixed(3)+' 秒',gain=n=>Number(n.toFixed(3))+' dB',frameAt=c=>Math.floor(c.s*ref.fps/hz+1e-8);
function diffPlan(){
 const list=[],unknown=[], clips=new Map(model.clips.map(c=>[c.id,c]));
 if(model.tracks.some(t=>t.solo))unknown.push('请先退出独听');
 for(const b of origin.clips){
  const row=ref.items[b.id],c=clips.get(b.id);clips.delete(b.id);
  const name='「'+(row?.file||String(b.id))+'」';
  if(!c){unknown.push(name+'已删除');continue}
  const t=model.tracks[c.tr],u=origin.tracks[b.tr],parts=[];
  if(!row||c.buf!==b.buf||c.tr!==b.tr||c.e-c.s!==b.e-b.s||c.of!==b.of||c.fi!==b.fi||c.fo!==b.fo){unknown.push(name+'有裁剪、分割、换源或淡化改动');continue}
  if(c.s!==b.s){
   const frame=frameAt(c),old=Math.round(row.start*ref.fps/1e6);
   if(frame===old)unknown.push(name+'移动不足一帧');
   else parts.push('移至 '+sec(frame/ref.fps)+'（第 '+frame+' 帧，从 0 开始），保留原长度');
  }
  const newMute=c.mute||t.mute,oldMute=b.mute||u.mute;
  if(newMute!==oldMute)parts.push(newMute?'静音':'取消静音');
  if(!newMute&&(c.db+t.db!==b.db+u.db||oldMute)){
   let initial=row.volume>0?20*Math.log10(row.volume):b.db+u.db;
   let target=initial+(c.db+t.db)-(b.db+u.db);
   parts.push('片段音量设为 '+gain(target));
  }
  if(parts.length)list.push(name+'（原片头 '+sec(row.start/1e6)+'）'+parts.join('，'));
 }
 if(clips.size)unknown.push('有 '+clips.size+' 条新增片段');
 const text=list.length?'仅修改「'+ref.title+'」当前时间线。逐一按完整 WAV 文件名和原片头定位。如找不到或不匹配，请停止并说明。仅调整下列音频，保持画面、其他片段和总时长不变。\n'+list.map((x,i)=>(i+1)+'. '+x).join('。\n')+'。':'';
 if(text.length>=2950)unknown.push('修改过多，请分批处理');
 return {text,unknown,n:list.length};
}
async function api(action,extra={}){
 const r=await fetch('jianying',{method:'POST',headers:{'Content-Type':'application/json','X-ML-Project':seed.project},body:JSON.stringify({action,rev:seed.rev,...extra})});
 const d=await r.json();if(!r.ok)throw Error(d.error||'联动服务未响应');return d
}
function say(s){$('jyInfo').textContent=s}
function review(show){$('jyAccept').checked=false;$('jyReview').hidden=!show;$('jySend').style.display=show?'inline-flex':'none';$('jySend').disabled=true}
$('jyAccept').onchange=()=>$('jySend').disabled=!$('jyAccept').checked;
$('jyClose').onclick=()=>dialog.close();
dialog.addEventListener('close',()=>{ticket++});
async function progress(state){
 while(['accepted','pending','running','processing','in_progress','queued'].includes(state.status)){
   say('剪映正在处理。可在剪映内查看进度，请勿重复提交。');
   await new Promise(r=>setTimeout(r,Math.max(500,state.wait||5000)));
   state=await api('progress')
 }
 say((state.status==='completed'?'剪映助手已结束任务，请到原时间线逐条核对。':'请在剪映内核实处理结果，勿重复提交。')+' '+(state.note||''));
}
async function inspect(){
 if(sending)return;
 let id=++ticket;review(false);report=null;say('正在核对剪映里的工程和时间线…');
 try{
  let r=await api('inspect');if(ticket!==id)return;
  if(r.previous&&!['failed','cancelled','canceled','completed'].includes(r.previous)){
   if(r.previous==='unknown')return say('上次提交结果待核实，请在剪映中查看，勿重复发送。');
   sending=true;try{await progress(await api('progress'))}finally{sending=false}return
  }
  say('已核对当前工程 · '+(r.agent?'剪辑助手已就绪，尚未发送。':'剪辑助手尚未就绪。请确认已在剪映登录，再点「检查剪映」。')+(r.previous?' 此前已有任务，请复核初始位置。':''));
  let plan=diffPlan();report=r;review(r.agent&&plan.text.length>0&&!plan.unknown.length)
 }catch(e){say(e.message||'无法连接剪映，请先保存参数')}
}
$('jyCheck').onclick=inspect;
$('jyCopy').onclick=async()=>{
 try{await navigator.clipboard.writeText($('jyText').value);say('已复制，尚未执行。粘贴到剪映的剪辑助手后请核对。')}
 catch{$('jyText').focus();$('jyText').select();say('已选中文本，按 Ctrl+C 复制。')}
};
$('jySend').onclick=async()=>{
 const plan=diffPlan();
 if(sending||!report?.agent||!$('jyAccept').checked||!plan.n||plan.unknown.length||plan.text!==$('jyText').value)return;
 sending=true;review(false);say('正在与剪映核对当前草稿…');
 try{await progress(await api('send',{text:plan.text,consent:'reviewed-cost-and-scope',updated:report.updated}))}
 catch(e){say((e.message||'连接中断')+'。请先核对剪映内的执行情况。')}
 finally{sending=false}
};
button.onclick=()=>{
 if(!ready)return;pause();let q=diffPlan();
 $('jyTitle').textContent=ref.title+'  /  '+ref.fps+' FPS  /  '+q.n+' 条音频调整';
 $('jyText').value=q.text||'还没有可提交的移动、增益或静音调整。';
 $('jyNote').textContent=q.unknown.length?'未包含以下改动，已暂停整单提交。'+q.unknown.slice(0,4).join('，')+'。请保存工程参数。':'';
 $('jyCopy').disabled=!q.n||q.unknown.length>0;
 $('jyCheck').style.display=connected?'inline-flex':'none';review(false);dialog.showModal();
 if(sending)say('正在查询剪映任务，请勿重复发送。');
 else if(connected)inspect();
 else say('本地页面 · 未同步。要检查当前剪映工程，请保存参数，双击工程目录里的「启动沐光联动.cmd」，再用文件夹图标载入参数。');
};
let stamp='';
setInterval(()=>{
 if(document.hidden||!ready||drag)return;
 let m=JSON.stringify(model);if(m===stamp)return;stamp=m;
 const q=diffPlan();button.textContent='剪映修改单'+(q.n?' · '+q.n:q.unknown.length?' · 待核对':'');
},450);
})();
