// The Mixtape's pictures (mixtape.js has the rest of it): how two songs meet, large; the whole Mixtape as one strip; a
// song's small waveform. They are given what to show and draw it; the colors are mixtape.css's (--mta…, --mtb…).
(function(){
const SH=window.SHELL;if(!SH)return;const {mk}=SH;
const ink=()=>{const c=getComputedStyle(document.body),v=n=>c.getPropertyValue(n).trim()||'#888';return {a:[v('--mta1'),v('--mta2'),v('--mta3')],b:[v('--mtb1'),v('--mtb2'),v('--mtb3')],text:v('--ink2'),mute:v('--mute'),win:v('--win'),voice:v('--mtvox'),
 amb:v('--amb'),lit:v('--lit'),grey:v('--bars'),card:v('--card'),font:c.fontFamily}};
const dec=x=>String(Math.round(x*10)/10);
// points [[t, value], …], straight lines between, asked for with t only growing
const walker=(p,none=1)=>{let i=0;return t=>{if(!p||!p.length)return none;while(i<p.length-1&&p[i+1][0]<=t)i++;const [t0,v0]=p[i];if(t<=t0||i===p.length-1)return v0;const [t1,v1]=p[i+1];return v0+(v1-v0)*(t-t0)/(t1-t0)}};
const valueAt=(p,t)=>walker(p)(t);
// bar lines [[t, number], …]: the time of a bar's number, and the number at a time (3.5: halfway through bar 3), past both ends too
const len=b=>b.length>1?(b[b.length-1][0]-b[0][0])/(b.length-1):2;
const barTime=(b,n)=>{const i=n-b[0][1],k=Math.max(0,Math.min(b.length-1,Math.floor(i))),l=b[k+1]?b[k+1][0]-b[k][0]:len(b);return b[k][0]+(i-k)*l};
const barAt=(b,t)=>{let k=0;while(k<b.length-1&&b[k+1][0]<=t)k++;const l=b[k+1]?b[k+1][0]-b[k][0]:len(b);return b[k][1]+(t-b[k][0])/l};
// the same place of the music in another view of the same join: by the bars of the song that leads there
function across(u,v,t){if(!u||!v||u===v)return t;const k=t<(u.b.from+u.a.to)/2?'a':'b',p=u[k].bars,q=v[k].bars;return p.length>1&&q.length>1?barTime(q,barAt(p,t)):t}

// ================= a join =================
// Two waveforms on one clock, back to back: the old song stands on the center line, the new one hangs from it, so hits that fall
// together make one column. It is drawn once into tiles; playing only moves them, and the line over them.
// hand: what can be taken hold of, and who is told. can() -> {move, end, slide, swap: true}, to(kind, bars, one: by single
// bars), drop(keep) -> true if it changed something. While something is held the old song stays where it is under the hand (pin).
const HOLD={move:['Where the join starts','Drag to start the join earlier or later, four bars at a time (with Option, one). Left and Right do the same'],
 end:['How long both are heard','Drag to make the join longer or shorter. Shift with Left and Right does the same'],
 slide:['Where the new song comes in','Drag to slide the new song against the old one, bar by bar'],swap:['Where the bass changes hands','Drag to have the bass change hands earlier or later']};
const TILE=1024,TEMPO=34,EDGE=32;
// how tall each band stands: the lows are the outline, the mids and highs stand inside it, so a kick is never behind a hat
const TALL=[1,.7,.42];
function joinPic(box,seek,changed,hand){
 const layer=mk('<div class="mt-layer"></div>'),now=mk('<i class="mt-now" hidden></i>');box.append(layer,now);
 const grips={},ghost=mk('<i class="mt-gh" hidden><b></b></i>');Object.entries(HOLD).forEach(([k,[name,tip]])=>{grips[k]=mk(`<span class="mt-h mt-h${k}" role="slider" tabindex="0" data-h="${k}" aria-label="${name}" title="${tip}"></span>`);box.append(grips[k])});box.append(ghost);
 const tiles=new Map();let D=null,W=0,H=0,P=1,T0=0,near=false,held=false,head=null,raf=0,said=new Set(),pin=null;
 const fit=()=>W/D.secs,span=()=>W/P,most=()=>Math.max(fit(),W/1.2),clamp=()=>{P=Math.max(fit(),Math.min(most(),P));T0=Math.max(0,Math.min(D.secs-span(),T0))};
 const bar=()=>{const b=(D.view.a.bars.length>2?D.view.a:D.view.b).bars;return b.length>2?(b[b.length-1][0]-b[0][0])/(b.length-1):2};
 function tile(i){const dpr=Math.max(1,devicePixelRatio||1),cv=document.createElement('canvas');cv.width=Math.round(TILE*dpr);cv.height=Math.round(H*dpr);cv.style.cssText=`left:${i*TILE}px;width:${TILE}px;height:${H}px`;
  const g=cv.getContext('2d');g.scale(dpr,dpr);g.translate(-i*TILE,0);paint(g,i*TILE,(i+1)*TILE,1/dpr);return cv}
 // everything between two places on the layer (x = seconds * P); words are drawn a little past both ends, so that none is cut by a tile's edge
 function paint(g,x0,x1,px){const {view:V,over,secs}=D,c=ink(),top=TEMPO+EDGE,mid=Math.round(top+(H-EDGE-top)/2),end=Math.min(x1,secs*P),X=t=>t*P,snap=x=>Math.round(x/px)*px;
  const word=(t,x,y,o={})=>{g.font=`${o.w||500} ${o.s||11}px ${c.font}`;g.fillStyle=o.c||c.mute;g.textAlign=o.al||'left';g.textBaseline='alphabetic';g.fillText(t,x,y);said.add(t)};
  const hatch=(a,b)=>{g.save();g.beginPath();g.rect(a,top,b-a,H-EDGE-top);g.clip();g.strokeStyle='rgba(255,255,255,.17)';g.lineWidth=1;g.beginPath();const h=H-EDGE-top;for(let x=Math.floor((a-h)/9)*9;x<b;x+=9){g.moveTo(x,H-EDGE);g.lineTo(x+h,top)}g.stroke();g.restore()};
  // where both are heard
  const o0=X(over[0]),o1=X(over[1]);if(over[1]>over[0]){g.fillStyle='rgba(255,255,255,.04)';g.fillRect(o0,TEMPO,o1-o0,H-TEMPO)}
  [['a',-1],['b',1]].forEach(([k,dir])=>{const s=V[k],h=(dir<0?mid-top:H-EDGE-mid)-4,n=s.peaks.length,r=V.rate,w=P/r,step=Math.max(1,Math.floor(px/w)),wide=w/px>=4;
   const i0=Math.max(0,Math.floor(Math.max(x0/P,s.from)*r/step)*step),i1=Math.min(n,Math.ceil(Math.min(end/P,s.to)*r)),lv=walker(s.level),bs=walker(s.bass),faint=[new Path2D,new Path2D,new Path2D],full=[new Path2D,new Path2D,new Path2D];
   for(let i=i0;i<i1;i+=step){let m=[0,0,0];for(let q=i;q<Math.min(n,i+step);q++){const p=s.peaks[q];if(p[0]>m[0])m[0]=p[0];if(p[1]>m[1])m[1]=p[1];if(p[2]>m[2])m[2]=p[2]}
    const x=snap(i*w),ww=Math.max(px,snap((i+step)*w)-x-(wide?px:0)),l=lv(i/r),b=bs(i/r);
    for(let z=0;z<3;z++){const y=m[z]/255*h*TALL[z],yy=y*l*(z?1:b);if(y>.4&&yy<y*.97)faint[z].rect(x,dir<0?mid-y:mid,ww,y);if(yy>.4)full[z].rect(x,dir<0?mid-yy:mid,ww,yy)}}
   // (of what is taken away only the outline of all three: one faint shape, not three)
   g.globalAlpha=.2;g.fillStyle=c[k][1];faint.slice(0,2).forEach(p=>g.fill(p));g.globalAlpha=1;full.forEach((p,z)=>{g.fillStyle=c[k][z];g.fill(p)})});
  // bar lines: a song's own through its own half, and through both where it is alone. In step they are one line
  [['a','b'],['b','a']].forEach(([k,o])=>{const s=V[k],z=V[o],up=k==='a',b=s.bars,pb=bar()*P,gap=[1,2,4,8,16,32].find(q=>q*pb>=34)||64;
   if(s.beats&&s.beats.length>1&&(s.beats[1]-s.beats[0])*P>=16){g.fillStyle='rgba(255,255,255,.09)';s.beats.forEach(t=>{const x=X(t);if(t>=s.from&&t<=s.to&&x>=x0-1&&x<=x1)g.fillRect(snap(x),up?top:mid,px,up?mid-top:H-EDGE-mid)})}
   b.forEach(([t,n])=>{const x=X(t);if(t<s.from-.01||t>s.to+.01||x<x0-40||x>x1+2)return;const m=((n-1)%8+8)%8,strong=m===0?.42:m===4?.24:.12;if(pb<9&&m%4)return;const alone=t<z.from-.05||t>z.to+.05;
    g.fillStyle=`rgba(255,255,255,${strong})`;g.fillRect(snap(x),up||alone?top:mid,px,alone?H-EDGE-top:up?mid-top:H-EDGE-mid);
    if(((n-1)%gap+gap)%gap===0&&x<X(secs)-22){g.fillRect(snap(x),up?top-5:H-EDGE,px,5);word(String(n),x+(up?4:4),up?top-4:H-EDGE+12,{s:10.5})}});
   // parts of the song, further out than the numbers; somebody singing: a line at the wave's far edge
   (s.parts||[]).forEach(p=>{const a=Math.max(p.from,s.from),x=X(a),wd=X(Math.min(p.to,s.to))-x;if(x>x1||x+wd<x0)return;g.font=`600 11px ${c.font}`;if(g.measureText(p.name).width+10<wd)word(p.name,x+4,up?TEMPO+13:H-7,{w:600,c:c[k][1]});g.fillStyle=c[k][1];g.globalAlpha=.5;if(p.from>s.from+.05)g.fillRect(snap(x),up?TEMPO+4:H-16,px,10);g.globalAlpha=1});
   (s.voice||[]).forEach(([p,q])=>{p=Math.max(p,s.from);q=Math.min(q,s.to);if(q>p){g.fillStyle=c.voice;g.fillRect(X(p),up?top:H-EDGE-2,X(q)-X(p),2)}})});
  g.fillStyle=c.win;g.fillRect(0,mid-px/2,X(secs),px);
  if(over[1]>over[0]){g.fillStyle='rgba(255,255,255,.3)';[o0,o1].forEach(x=>g.fillRect(snap(x),TEMPO,px,H-TEMPO))}
  // where the bass changes hands
  if(V.swap){const m=X((V.swap[0]+V.swap[1])/2),t='Bass changes hands';g.strokeStyle='rgba(255,255,255,.75)';g.lineWidth=1;g.setLineDash([3,3]);g.beginPath();g.moveTo(snap(m)+px/2,top+20);g.lineTo(snap(m)+px/2,H-EDGE);g.stroke();g.setLineDash([]);
   g.font=`600 11px ${c.font}`;const w=g.measureText(t).width+14;g.fillStyle=c.win;g.globalAlpha=.86;g.beginPath();g.roundRect(m-w/2,top+5,w,17,8);g.fill();g.globalAlpha=1;word(t,m,top+17,{w:600,c:c.text,al:'center'})}
  // where the chords of both clash (bars of the overlap). Two voices have their lines over the waves, and are not marked twice
  if(D.clutter&&D.clutter.what!=='voices'&&D.bars){const l=(over[1]-over[0])/D.bars,a=X(over[0]+D.clutter.from*l),b=X(over[0]+D.clutter.to*l),m=(a+b)/2,t='Chords clash';hatch(a,b);g.font=`600 11px ${c.font}`;const w=g.measureText(t).width+14;g.fillStyle=c.win;g.globalAlpha=.86;g.beginPath();g.roundRect(m-w/2,H-EDGE-23,w,17,8);g.fill();g.globalAlpha=1;word(t,m,H-EDGE-11,{w:600,c:c.text,al:'center'})}
  // the tempo: one line, and what it says before, where they meet, and after
  const T=V.tempo||[];if(T.length){const vs=T.map(p=>p[1]),lo=Math.min(...vs),hi=Math.max(...vs),R=Math.max(hi-lo,1.5),y=v=>28-10*(v-(hi+lo)/2+R/2)/R,pts=[[0,valueAt(T,0)],...T.filter(p=>p[0]>0&&p[0]<secs),[secs,valueAt(T,secs)]];
   g.strokeStyle=c.mute;g.lineWidth=1.25;g.lineJoin='round';g.beginPath();pts.forEach(([t,v],i)=>i?g.lineTo(X(t),y(v)):g.moveTo(X(t),y(v)));g.stroke();
   const m=(over[0]+over[1])/2,a=pts[0][1],b=pts[pts.length-1][1],f={s:11.5,w:600,c:c.text};word(dec(a),4,11,f);word(dec(b),X(secs)-4,11,{...f,al:'right'});
   if(D.meet)word(`meets at ${dec(D.meet)}`,X(m),11,{...f,al:'center'})}}
 function lay(){raf=0;if(!D||!W)return;if(pin)T0=barTime(D.view.a.bars,pin.n)-pin.x/P;else clamp();const r=Math.max(1,devicePixelRatio||1),x=Math.round(T0*P*r)/r,i0=Math.floor(x/TILE),i1=Math.floor((x+W-1)/TILE);layer.style.transform=`translate3d(${-x}px,0,0)`;
  for(let i=i0;i<=i1;i++)if(!tiles.has(i)){const t=tile(i);tiles.set(i,t);layer.append(t)}
  tiles.forEach((t,i)=>{if(i<i0-1||i>i1+1){t.remove();tiles.delete(i)}});
  now.hidden=head==null;if(head!=null)now.style.transform=`translate3d(${(head-T0)*P}px,0,0)`;grip()}
 // the things to take hold of, each where it is: seen under the pointer or by keyboard, and nowhere else
 const midY=()=>Math.round(TEMPO+EDGE+(H-2*EDGE-TEMPO)/2),spot=()=>({a:(D.over[0]-T0)*P,b:(D.over[1]-T0)*P,s:D.view.swap?((D.view.swap[0]+D.view.swap[1])/2-T0)*P:null,n:(D.view.b.from-T0)*P,e:(D.view.b.to-T0)*P});
 function grip(){const c=D?hand.can():{},p=D&&spot(),put=(k,x,w)=>{const e=grips[k],on=!!c[k]&&x+w>0&&x<W;e.hidden=!on;if(on){const l=Math.max(0,x);e.style.left=l+'px';e.style.width=Math.min(W,x+w)-l+'px'}};
  if(!D){Object.values(grips).forEach(e=>e.hidden=true);return}put('move',p.a,p.b-p.a);put('end',p.b-5,10);put('slide',p.n,p.e-p.n);put('swap',(p.s??-99)-5,10)}
 const zone=e=>{if(!D||!W)return '';const r=box.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,c=hand.can(),p=spot(),top=TEMPO+EDGE;if(y<TEMPO)return '';
  if(c.end&&Math.abs(x-p.b)<=7)return 'end';if(c.swap&&p.s!=null&&(Math.abs(x-p.s)<=6&&y>top&&y<H-EDGE||Math.abs(x-p.s)<=62&&y>top+3&&y<top+24))return 'swap';
  if(c.move&&(Math.abs(x-p.a)<=7||x>p.a&&x<p.b&&y<(near?top:midY())))return 'move';if(c.slide&&x>=p.n&&x<=p.e&&y>(near?H-EDGE:midY()))return 'slide';return ''};  // (close up the waves are for moving the picture: only the edges and the lanes along them are held)
 const point=z=>{if(box.dataset.z===z)return;box.dataset.z=z;box.title=z?HOLD[z][1]:''};
 // let go: the picture eases back to where it belongs
 function release(){if(!pin)return;const was=T0,w=P;pin=null;ghost.hidden=true;if(!D||!W)return;if(!near&&P!==fit()){P=fit();wipe()}lay();const dx=(T0-was)*w;if(Math.abs(dx)>1&&layer.animate)layer.animate([{transform:`translate3d(${dx}px,0,0)`},{transform:'none'}],{duration:240,easing:'ease-out',composite:'add'})}
 const soon=()=>{if(!raf)raf=requestAnimationFrame(lay)};
 const wipe=()=>{tiles.forEach(t=>t.remove());tiles.clear();said.clear()};
 function size(){const w=box.clientWidth,h=box.clientHeight;if(!w||w===W&&h===H)return;const was=W;W=w;H=h;if(!D)return;if(near&&!was){closer(true);return}if(!near)P=fit();else P*=W/was;wipe();lay()}
 function zoom(p,x){const t=T0+x/P;P=p;clamp();T0=t-x/P;clamp();near=P>fit()*1.02;if(!near)P=fit();held=true;wipe();soon();changed()}
 // closer: four bars over the whole width where both songs sound: from what is playing when that is in the overlap (and along
 // with it), else from a bar line before its middle
 function closer(on){near=on;held=false;if(D){P=on?W/(bar()*4.25):fit();const along=head!=null&&head>=D.over[0]&&head<=D.over[1]-bar(),t=along?head:(D.over[0]+D.over[1])/2;if(on&&head!=null&&!along)held=true;const b=[...D.view.a.bars,...D.view.b.bars].map(x=>x[0]).filter(x=>x<=t+.01);T0=on?(b.length?Math.max(...b):t)-bar()*(along?.6:2.1):0;wipe();lay()}changed()}
 new ResizeObserver(size).observe(box);
 let g0=null;
 box.addEventListener('pointerdown',e=>{if(e.button||!D)return;g0={x:e.clientX,t:T0,on:false,z:zone(e)};box.setPointerCapture(e.pointerId)});
 box.addEventListener('pointermove',e=>{if(!g0){point(zone(e));return}const d=e.clientX-g0.x;if(!g0.on&&Math.abs(d)<4)return;
  if(g0.z){if(!g0.on){g0.on=true;const p=spot(),n=Math.round(barAt(D.view.a.bars,D.over[0]));g0.u=len(D.view.a.bars)*P;g0.p=p;pin={n,x:(barTime(D.view.a.bars,n)-T0)*P};box.classList.add('mt-hold')}hold(hand.to(g0.z,d/g0.u,e.altKey));return}if(!near)return;g0.on=held=true;box.classList.add('mt-pan');T0=g0.t-d/P;soon()});
 box.addEventListener('pointerup',e=>{const g=g0,d=g?Math.abs(e.clientX-g.x):0;g0=null;box.classList.remove('mt-pan','mt-hold');if(g&&g.z&&g.on){if(hand.drop(true)||d>12)return}else if(g&&g.on)return;if(g&&D)seek(Math.max(0,Math.min(D.secs-.05,T0+(e.clientX-box.getBoundingClientRect().left)/P)))});
 const cancel=()=>{const g=g0;g0=null;box.classList.remove('mt-pan','mt-hold');if(g&&g.z&&g.on)hand.drop(false)};box.addEventListener('pointercancel',cancel);box.addEventListener('pointerleave',()=>{if(!g0)point('')});
 // what it would be now, over the picture until the picture itself is there. s: {start, end: bars it moved by, swap, say}
 function hold(s){const {p,u}=g0,x=p.a+(s.start||0)*u,w=p.b-p.a+((s.end||0)-(s.start||0))*u;ghost.hidden=false;ghost.dataset.k=g0.z;ghost.classList.toggle('mt-ghs',s.swap!=null);ghost.style.left=(s.swap!=null?p.a+s.swap*u:x)+'px';ghost.style.width=(s.swap!=null?0:w)+'px';ghost.firstChild.textContent=s.say}
 box.addEventListener('wheel',e=>{if(!D)return;if(e.metaKey||e.ctrlKey){e.preventDefault();zoom(P*Math.exp(-e.deltaY*(e.ctrlKey?.012:.004)),e.clientX-box.getBoundingClientRect().left)}
  else if(near&&Math.abs(e.deltaX)>Math.abs(e.deltaY)){e.preventDefault();held=true;T0+=e.deltaX/P;soon()}},{passive:false});
 {let p=1;box.addEventListener('gesturestart',e=>{e.preventDefault();p=P});box.addEventListener('gesturechange',e=>{e.preventDefault();if(D)zoom(p*e.scale,e.clientX-box.getBoundingClientRect().left)})}  // (Safari's pinch)
 return {closer,release,cancel,grips,get held(){return !!pin},zone:(x,y)=>zone({clientX:x,clientY:y}),get near(){return near},get data(){return D},get said(){return [...said]},get tiles(){return tiles.size},get left(){return T0},get scale(){return P},
  // d: {view, secs, over, key, meet, bars, clutter}, or null for none. The same one again is left as it is
  set(d){const sig=d=>d&&[d.k,d.key,d.meet,d.bars,JSON.stringify(d.clutter||0)].join();if(d&&sig(d)===sig(D)){grip();return}const same=d&&D&&d.k===D.k;D=d;wipe();layer.classList.toggle('mt-fresh',!same);if(!d){now.hidden=true;grip();return}if(!W)size();if(!W)return;if(pin)lay();else if(near&&!same){held=false;closer(true)}else{if(!near)P=fit();lay()}},
  // where it has got to. Close up, the picture goes along, unless it was moved by hand
  at(t){head=t;if(!D)return;if(t==null){held=false;now.hidden=true;return}if(near&&!held){const x=(t-T0)*P;if(x>W*.4||x<0)T0=t-W*.4/P}lay()}}}

// ================= the whole Mixtape =================
// d: {secs, songs [{id, title, from, to (in it), a, b (in the song), shape, hue: 'a', 'b' or ''}], joins [{k, from, to, word, cur}], tempo [[t, bpm]]}
const ROW=17,FOOT=22;
function tapePic(box,pick){const cv=document.createElement('canvas'),now=mk('<i class="mt-now" hidden></i>');box.append(cv,now);let D=null,W=0,H=0,head=null;
 function paint(){if(!D||!W)return;const dpr=Math.max(1,devicePixelRatio||1),c=ink(),g=cv.getContext('2d'),X=t=>t/D.secs*W,y0=ROW,y1=H-FOOT,h=y1-y0;cv.width=Math.round(W*dpr);cv.height=Math.round(H*dpr);g.scale(dpr,dpr);
  const word=(t,x,y,col,al='left',w=500)=>{g.font=`${w} 10.5px ${c.font}`;g.fillStyle=col;g.textAlign=al;g.fillText(t,x,y)};
  D.songs.forEach((s,i)=>{const x=X(s.from),x1=X(s.to),pre=D.joins.find(j=>j.b===s.id),post=D.joins.find(j=>j.a===s.id);g.save();
   // where two overlap each is cut along the diagonal, as a crossfade is drawn
   g.beginPath();if(pre){g.moveTo(X(pre.from),y1);g.lineTo(X(pre.to),y0)}else{g.moveTo(x,y1);g.lineTo(x,y0)}
   if(post){g.lineTo(X(post.from),y0);g.lineTo(X(post.to),y1)}else{g.lineTo(x1,y0);g.lineTo(x1,y1)}g.closePath();g.fillStyle=i%2?'rgba(255,255,255,.055)':'rgba(255,255,255,.085)';g.fill();g.clip();
   const p=s.shape,col=s.hue?c[s.hue][1]:c.grey;if(p&&p.bands.length){const n=p.bands.length,len=s.b-s.a||1,px=Math.max(1,1/dpr*2);let q=0;g.fillStyle=col;g.globalAlpha=s.hue?.95:.62;g.beginPath();
    for(let v=x;v<x1;v+=px*1.5){const t=s.a+(v-x)/(x1-x)*len;while(q<n-1&&p.at[q+1]<=t)q++;const e=Math.max(...p.bands[q])/255*(h-6);g.rect(v,y0+(h-e)/2,px,Math.max(.75,e))}g.fill();g.globalAlpha=1}
   else if(!p){g.fillStyle='rgba(255,255,255,.12)';g.fillRect(x,y0+h/2-.5,x1-x,1)}
   g.restore();
   const wd=(post?X(post.from):x1)-(pre?X(pre.to):x)-12;g.font=`600 10.5px ${c.font}`;let tt=W/D.songs.length<70?'':s.title;if(g.measureText(tt).width>wd){while(tt&&g.measureText(tt+'…').width>wd)tt=tt.slice(0,-1);tt=tt.length>6?tt.trim()+'…':''}const tw=g.measureText(tt).width;if(tt){const tx=(pre?X(pre.to):x)+6;g.fillStyle=c.card;g.globalAlpha=.8;g.beginPath();g.roundRect(tx-3,y0+3,tw+6,14,4);g.fill();g.globalAlpha=1;word(tt,tx,y0+13.5,c.text,'left',600)}});
  // the joins: their word is in the color and in the mark under it (Works a dot, Rough a triangle, Off the beat two bars; Easy none)
  const wc=w=>({Works:c.lit,Rough:c.amb,'Off the beat':c.text}[w]||c.mute);
  D.joins.forEach(j=>{const x=X(j.from),w=Math.max(2,X(j.to)-x),m=x+w/2,y=y1+6;if(j.cur){g.fillStyle='rgba(255,255,255,.16)';g.beginPath();g.roundRect(x-3,y0-2,w+6,h+4,4);g.fill();g.strokeStyle='rgba(255,255,255,.75)';g.lineWidth=1;g.stroke()}
   g.fillStyle=wc(j.word);if(j.word!=='Easy'){g.fillRect(x,y0-2,w,2);g.beginPath();if(j.word==='Works')g.arc(m,y,2,0,7);else if(j.word==='Rough'){g.moveTo(m,y-4);g.lineTo(m+4,y+3);g.lineTo(m-4,y+3)}else{g.rect(m-3,y-3,2,6);g.rect(m+1,y-3,2,6)}g.fill()}});
  // the tempo above, a figure where it is another
  const T=D.tempo;if(T.length>1){const vs=T.map(p=>p[1]),lo=Math.min(...vs),hi=Math.max(...vs),R=Math.max(hi-lo,2),y=v=>ROW-5-7*(v-(hi+lo)/2+R/2)/R;let last=-99,was=null;const figs=D.songs.filter(s=>s.bpm).map(s=>[X((s.from+s.to)/2),s.bpm]).filter(([x,v],i,l)=>{if(x-last<(D.songs.length>20?84:54)||was!=null&&Math.abs(v-was)<.5||x<14||x>W-14)return false;last=x;was=v;return true});
   g.strokeStyle=c.mute;g.globalAlpha=.8;g.lineWidth=1.25;g.lineJoin='round';g.beginPath();let pen=false;T.forEach(([t,v])=>{if(v==null){pen=false;return}pen?g.lineTo(X(t),y(v)):g.moveTo(X(t),y(v));pen=true});g.stroke();g.globalAlpha=1;
   figs.forEach(([x,v])=>{g.font=`600 10.5px ${c.font}`;const w=g.measureText(dec(v)).width+8;g.fillStyle=c.card;g.fillRect(x-w/2,0,w,ROW-3);word(dec(v),x,10,c.text,'center',600)})}
  // the time
  const step=[60,120,300,600,900,1800,3600].find(s=>X(s)>=96)||7200;for(let t=step;X(t)<W-24;t+=step){const x=X(t);word(t>=3600?`${Math.floor(t/3600)}:${String(t%3600/60).padStart(2,'0')}:00`:`${t/60}:00`,x,H-2,c.mute,'center')}}
 const near=e=>{if(!D||!D.joins.length)return null;const t=(e.clientX-box.getBoundingClientRect().left)/W*D.secs;return D.joins.reduce((a,j)=>{const d=j=>Math.max(0,j.from-t,t-j.to);return d(j)<d(a)?j:a})};
 new ResizeObserver(()=>{const w=box.clientWidth,h=box.clientHeight;if(!w||w===W&&h===H)return;W=w;H=h;paint()}).observe(box);
 box.addEventListener('click',e=>{const j=near(e);if(j)pick(j.k)});box.addEventListener('mousemove',e=>{const j=near(e);box.title=j?`${j.say}: click to look at it`:''});
 const put=()=>{now.hidden=head==null||!D;if(!now.hidden)now.style.transform=`translate3d(${head/D.secs*W}px,0,0)`};
 return {set(d){D=d;if(!W){W=box.clientWidth;H=box.clientHeight}paint();put()},at(t){head=t;put()},get data(){return D}}}

// ================= one song, small =================
// the part that will be heard (from, to: seconds of the song) stands out from what is skipped
const N=56;
function small(p,from,to){const n=p.bands.length;if(!n)return '';const d=['',''];for(let i=0;i<N;i++){const t=(i+.5)/N*p.secs;let q=0,z=n-1;while(q<z){const m=q+z+1>>1;p.at[m]<=t?q=m:z=m-1}
  const h=Math.max(1,Math.max(...p.bands[q])/255*22);d[t>=from&&t<=to?0:1]+=`M${i*2} ${((24-h)/2).toFixed(1)}h1.3v${h.toFixed(1)}h-1.3z`}
 return `<svg class="mt-sm" viewBox="0 0 ${N*2} 24" preserveAspectRatio="none" aria-hidden="true"><path class="mt-skip" d="${d[1]}"/><path d="${d[0]}"/></svg>`}
SH.mixPics={joinPic,tapePic,small,across};
})();
