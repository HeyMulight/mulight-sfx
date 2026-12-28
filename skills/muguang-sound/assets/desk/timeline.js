const toX=t=>(t-offset)*zoom*w/N,fromX=x=>Math.round(cap(x*N/zoom/w+offset,0,N));
let layers=[];
function box(x,y,width,height,rad,fill,stroke){
 if(width<=0||height<=0)return;
 ctx.beginPath();ctx.roundRect(x,y,width,height,rad);if(fill){ctx.fillStyle=fill;ctx.fill()}
 if(stroke){ctx.strokeStyle=stroke;ctx.stroke()}
}
function txt(s,x,y,f,size=11,font='Consolas',bold=500){
 ctx.font=bold+' '+size+'px '+font;ctx.textBaseline='middle';ctx.fillStyle=f;ctx.fillText(s,x,y)
}
function drawWave(c,x,y,width,height,col){
 let src=sources[c.buf],r=src.x,per=(c.e-c.s)/width,amp=db(c.db)*[1.34,4.5,4.1][c.tr],mid=y+height*.5;
 ctx.fillStyle=col;ctx.globalAlpha*=.92;
 const a=Math.max(0,-Math.floor(x)),z=Math.min(Math.ceil(width),Math.ceil(w-x));
 ctx.beginPath();
 for(let p=a;p<z;p++){
    let m=0,start=c.of+Math.floor(per*p),end=Math.min(c.of+c.e-c.s,start+Math.ceil(per));
    if(per>=256){for(let j=start>>6,k=Math.ceil(end/64);j<k;j++)m=Math.max(m,src.max[j]||0)}
    else{for(let j=start*src.ch,k=end*src.ch;j<k;j++)m=Math.max(m,Math.abs(r[j]))}
    let v=Math.max(.46,Math.min(1,Math.pow(Math.min(1,m/32768*amp*weight(c,Math.min(c.e-c.s-1,Math.round(per*p)))),.77))*height*.46);
    ctx.rect(Math.round(x+p),mid-v,.99,v*2)
 }
 ctx.fill()
}
function drawObject(c,y,ht){
 const x=toX(c.s),end=toX(c.e),len=end-x,j=c.tr,selected=c.id===sel,isfx=j===2;
 if(end<0||x>w)return;
 drawn.push({x,y,w:len,h:ht,c});let W=Math.max(2,len-1.7);
 ctx.save();ctx.globalAlpha=active(j)&&!c.mute?1:.34;
 box(x+.8,y,W,ht,Math.min(5,W/2),selected?kcol[j]:fills[j],selected?colors[j]:kcol[j]);
 ctx.clip();
 let top=ht>40?19:0;
 if(top){
  let label=c.name;
  if(len<280&&label.length>5){ctx.font='600 11px "Microsoft YaHei"';while(label.length>1&&ctx.measureText(label+'…').width>len-14)label=label.slice(0,-1);if(label!==c.name)label+='…'}
  txt(label,x+7,y+10,colors[j],11,'Microsoft YaHei',600)
 }
 drawWave(c,x,y+top,len,ht-top,colors[j]);
 if(isfx&&c.mark>0&&c.mark<c.e-c.s){
    let mk=toX(c.s+c.mark);ctx.fillStyle=colors[j];ctx.beginPath();ctx.moveTo(mk-3,y);ctx.lineTo(mk+3,y);ctx.lineTo(mk,y+4);ctx.fill()
 }
 if(c.fi||c.fo){
  ctx.strokeStyle='white';ctx.lineWidth=1.1;ctx.beginPath();ctx.moveTo(x,y+ht);ctx.lineTo(toX(c.s+c.fi),y+2);ctx.lineTo(toX(c.e-c.fo),y+2);ctx.lineTo(end,y+ht);ctx.stroke()
 }
 if(c.mute){ctx.fillStyle='#0009';ctx.fillRect(x,y,W,ht);txt('M',x+3,y+ht*.5,'#fff',12)}
 ctx.restore();
 if(selected){
    ctx.lineWidth=1.75;box(x+1,y+1,W-1,ht-2,Math.min(4,W/2),null,'#f8fffa');ctx.lineWidth=1;
    if(W>22)for(let endX of [x+2,x+W-4])box(endX,y+ht*.32,3,ht*.36,1,'#fff')
 }
}
function paint(){
 if(!ready||w<2||h<5)return;
 ctx.clearRect(0,0,w,h);drawn=[];ctx.fillStyle='#14171a';ctx.fillRect(0,0,w,34);
 let step=[.01,.05,.1,.2,.5,1,2,5,10,20,30,60,120,300,600].find(k=>k*w*zoom/duration>=54)||10;
 for(let i=0;i<=duration/step+.001;i+=.2){
   let s=step*i,x=toX(s*hz),major=Math.abs(i-Math.round(i))<.0001;
   if(x<-70||x>w)continue;
   ctx.fillStyle=major?'#50575e':'#363d44';ctx.fillRect(Math.round(x),major?22:27,1,major?12:7);
   if(major){
     let label=clockStr(s,step>=1?0:step>=.1?1:2);
     txt(label,x+4,12,'#9aa8b4',11);ctx.fillStyle='#232930';ctx.fillRect(Math.round(x),34,1,h-34)
   }
 }
 const rh=h-34,yy=[34,34+rh*.17,34+rh*.4,34+rh*.61,h];
 ctx.fillStyle='#2c3137';for(let y of yy)ctx.fillRect(0,y,w,1);
 const ht=yy[1]-yy[0]-12,thumbW=Math.max(ht*seed.video.tw/seed.video.th,12),tile=duration*thumbW/w/zoom;
 ctx.save();box(1,40,w-2,ht,5,'#1b232a');ctx.clip();
 if(thumb.complete&&thumb.naturalWidth){
 for(let i=Math.floor(offset/hz/tile);i*tile<duration&&i*tile<(offset+N/zoom)/hz+.05;i++){
    let x=toX(i*tile*hz),f=cap(Math.floor(seed.video.thumbs/duration*tile*(i+.5)),0,seed.video.thumbs-1);ctx.drawImage(thumb,seed.video.tw*f,0,seed.video.tw,seed.video.th,Math.floor(x),40,Math.ceil(thumbW),ht);
    ctx.fillStyle='#04050790';ctx.fillRect(Math.floor(x),40,1,ht)
 }}
 ctx.restore();
 let last;
 for(let j=0;j<3;j++){
   let same=model.clips.filter(c=>c.tr===j).sort((a,b)=>a.s-b.s||a.id-b.id);
   let ends=[],rows=new Map();
   for(let c of same){let n=ends.findIndex(e=>e<=c.s);if(n<0)n=ends.length;ends[n]=c.e;rows.set(c,n)}
   const nRows=Math.max(1,ends.length),height=(yy[j+2]-yy[j+1]-9)/nRows;
   for(let c of same){let a=[c,yy[j+1]+6+rows.get(c)*height,Math.max(5,height-3.3)];if(c.id===sel)last=a;else drawObject(...a)}
 }
 if(last)drawObject(...last);
 one('#nav div').style.width=100/zoom+'%';one('#nav div').style.left=100*offset/N+'%';
 if(drag&&drag.mode!=='seek'&&drag.moved){ctx.fillStyle='#ffedd9aa';ctx.fillRect(toX(drag.mode==='right'?drag.c.e:drag.c.s),0,1,h)}
}
function resize(){
 w=S.clientWidth;h=S.clientHeight;dpr=Math.min(2,Math.max(1,window.devicePixelRatio));cnv.width=Math.round(w*dpr);cnv.height=Math.round(h*dpr);
 ctx.setTransform(dpr,0,0,dpr,0,0);paint();mark(false)
}
function mag(next,x=cap(toX(cur),0,w)){
 let t=fromX(x);zoom=cap(next,1,32);offset=cap(t-x*N/w/zoom,0,N-N/zoom);tint($('zoom'),Math.log2(zoom));$('ztext').textContent=(+zoom.toFixed(1))+'×';paint();mark(false)
}
$('plus').onclick=()=>mag(zoom*1.6);$('minus').onclick=()=>mag(zoom/1.6);$('fit').onclick=()=>mag(1);$('zoom').oninput=e=>mag(2**(+e.target.value));
function goNav(e){
 let r=$('nav').getBoundingClientRect();offset=cap((e.clientX-r.left)/r.width*N-N/zoom/2,0,N-N/zoom);paint();mark(false)
}
$('nav').onpointerdown=e=>{$('nav').setPointerCapture(e.pointerId);goNav(e)};$('nav').onpointermove=e=>{if(e.buttons)goNav(e)};
cnv.addEventListener('wheel',e=>{if(e.ctrlKey||e.metaKey){e.preventDefault();mag(zoom*Math.exp(-e.deltaY*.0045),e.offsetX)}
 else if(zoom>1){e.preventDefault();offset=cap(offset+(e.deltaX||e.deltaY)*N/w/zoom,0,N-N/zoom);paint();mark(false)}},{passive:false});
function hitAt(x,y){
 let c=[...drawn].reverse().find(o=>x>=o.x-.5&&x<=o.x+Math.max(o.w,2)&&y>=o.y&&y<=o.y+o.h);
 if(!c)return {mode:'seek'};
 let mode=c.w>23&&x<c.x+6?'left':c.w>23&&x>c.x+c.w-6?'right':'move';return {mode,c:c.c}
}
function adjust(c,n,d){
 let min=Math.min(480,n.e-n.s),s=n.s,e=n.e;
 let a=magnetic?Math.round(Math.round((d+(drag.mode==='right'?e:s))/frame)*frame)-(drag.mode==='right'?e:s):d;
 if(drag.mode==='move'){
   let p=s+a;let delta=magnetic?5*N/zoom/w:0;
   for(let nc of model.clips)if(nc.tr===c.tr&&nc.id!==c.id){
     if(Math.abs(nc.e-p)<delta){p=nc.e;break}
     if(Math.abs(nc.s-(p+e-s))<delta){p=nc.s-e+s;break}
   }
   c.s=Math.round(cap(p,0,N-(e-s)));c.e=c.s+(e-s)
 }else if(drag.mode==='left'){
    c.s=cap(s+a,Math.max(0,s-n.of),e-min);c.of=n.of+c.s-s;c.mark=n.mark-(c.s-s)
 }else if(drag.mode==='right'){c.e=cap(e+a,s+min,Math.min(N,s+srclen(c)-c.of))}
 c.fi=Math.min(n.fi,c.e-c.s);c.fo=Math.min(n.fo,c.e-c.s)
}
cnv.onpointerdown=e=>{
 if(!ready||e.button!==0)return;e.preventDefault();cnv.setPointerCapture(e.pointerId);
 let hit=hitAt(e.offsetX,e.offsetY);pause();
 if(hit.c)selectClip(hit.c.id);
 drag={...hit,x:e.offsetX,moved:false,orig:hit.c&&{...hit.c}};jump(fromX(e.offsetX),false)
};
cnv.onpointermove=e=>{
 if(!ready)return;let x=e.clientX-cnv.getBoundingClientRect().left;
 if(!drag){let ht=hitAt(x,e.offsetY);cnv.style.cursor=ht.mode==='seek'?'crosshair':ht.mode==='move'?'grab':'ew-resize';cnv.title=ht.c?ht.c.name+'  ·  '+fmt(ht.c.s)+' s':'';return}
 if(drag.mode==='seek'){jump(fromX(x),false);return}
 if(!drag.moved&&Math.abs(x-drag.x)<3)return;
 if(!drag.moved){stash();drag.moved=true}
 let c=drag.c;adjust(c,drag.orig,Math.round((x-drag.x)*N/zoom/w));cnv.style.cursor='grabbing';jump(drag.mode==='right'?c.e:c.s,false);paint();inspect()
};
function endDrag(){if(!drag)return;let p=drag;drag=null;if(p.moved)finish(p.c.tr);cnv.style.cursor='auto'}
cnv.onpointerup=endDrag;cnv.onpointercancel=endDrag;cnv.onlostpointercapture=endDrag;
cnv.ondblclick=e=>{if(!ready)return;let c=hitAt(e.offsetX,e.offsetY).c;if(c){selectClip(c.id);jump(c.s);mag(Math.min(28,Math.max(2,N/(c.e-c.s)*.44)),w*.13)}};
document.addEventListener('keydown',e=>{
 if(!ready||one('dialog[open]')||e.target.type==='number'||e.target.type==='file')return;
 const k=e.key.toLowerCase();let cmd=e.ctrlKey||e.metaKey;
 if(cmd&&k==='z'){e.preventDefault();historyStep(!e.shiftKey)}
 else if(cmd&&k==='y'){e.preventDefault();historyStep(false)}
 else if(cmd&&k==='s'){e.preventDefault();$('save').click()}
 else if(!cmd&&e.code==='Space'){e.preventDefault();toggle()}
 else if(!cmd&&k==='s'){e.preventDefault();splitAt()}
 else if(k==='delete'||k==='backspace'){e.preventDefault();drop()}
 else if(e.target.type!=='range'&&['arrowleft','arrowright'].includes(k)){e.preventDefault();jump(cur+(k==='arrowleft'?-1:1)*(e.shiftKey?hz:frame))}
 else if(k==='home'){jump(0)}
});
new ResizeObserver(resize).observe(S);
