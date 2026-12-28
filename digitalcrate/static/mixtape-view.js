// The Mixtape's pictures (mixtape.js has the rest of it): how two songs meet, large; the whole Mixtape as one strip; a
// song's small waveform. They are given what to show and draw it; the colors are mixtape.css's (--mta…, --mtb…).
(function(){
const SH=window.SHELL;if(!SH)return;const {mk}=SH;
const ink=()=>{const c=getComputedStyle(document.body),v=n=>c.getPropertyValue(n).trim()||'#888';return {a:[v('--mta1'),v('--mta2'),v('--mta3')],b:[v('--mtb1'),v('--mtb2'),v('--mtb3')],text:v('--ink2'),mute:v('--mute'),win:v('--win'),voice:v('--mtvox'),weave:[1,2,3,4,5,6].map(n=>v('--mtw'+n)),
 amb:v('--amb'),lit:v('--lit'),grey:v('--bars'),card:v('--card'),font:c.fontFamily}};
const dec=x=>String(Math.round(x*10)/10),many=(n,w)=>`${n.toLocaleString()} ${w}${n===1?'':'s'}`;
// points [[t, value], …], straight lines between, asked for with t only growing
const walker=(p,none=1)=>{let i=0;return t=>{if(!p||!p.length)return none;while(i<p.length-1&&p[i+1][0]<=t)i++;const [t0,v0]=p[i];if(t<=t0||i===p.length-1)return v0;const [t1,v1]=p[i+1];return v0+(v1-v0)*(t-t0)/(t1-t0)}};
const valueAt=(p,t)=>walker(p)(t);
// bar lines [[t, number], …]: the time of a bar's number, and the number at a time (3.5: halfway through bar 3), past both ends too
const len=b=>b.length>1?(b[b.length-1][0]-b[0][0])/(b.length-1):2;
const barTime=(b,n)=>{const i=n-b[0][1],k=Math.max(0,Math.min(b.length-1,Math.floor(i))),l=b[k+1]?b[k+1][0]-b[k][0]:len(b);return b[k][0]+(i-k)*l};
const barAt=(b,t)=>{let k=0;while(k<b.length-1&&b[k+1][0]<=t)k++;const l=b[k+1]?b[k+1][0]-b[k][0]:len(b);return b[k][1]+(t-b[k][0])/l};
// the same place of the music in another view of the same join: by the bars of the song that leads there. Where the other view does not
// have that bar (its join is elsewhere in the songs), the same place of the join: as far into the overlap, or before or after it, and
// as far into a bar, so that the beat goes on. One with no overlap is come to a bar early, to be heard
function across(u,v,t){if(!u||!v||u===v)return t;const k=t<(u.b.from+u.a.to)/2?'a':'b',p=u[k].bars,q=v[k].bars;if(p.length<2||q.length<2)return t;
 const n=barAt(p,t),same=barTime(q,n),last=v.b.to-1;if(same>=0&&same<=last)return same;const a=u.b.from,z=u.a.to,a1=v.b.from,z1=v.a.to,f=n-Math.floor(n);
 const x=t<a?a1-(a-t):t>z?z1+t-z:z1-a1<1?a1-len(q):a1+(t-a)/(z-a||1)*(z1-a1);let m=Math.round(barAt(q,x)-f)+f;while(barTime(q,m)<0)m++;while(m>f&&barTime(q,m)>last)m--;return Math.max(0,barTime(q,m))}

// ================= a join =================
// Two waveforms on one clock, back to back: the old song stands on the center line, the new one hangs from it, so hits that fall
// together make one column. It is drawn once into tiles; playing only moves them, and the line over them.
// hand: what can be taken hold of, and who is told. can() -> {move, start, end, slide, swap: true}, to(kind, bars, one: by single
// bars), drop(keep) -> true if it changed something; turns() -> the tempo may be chosen, pace(button): a click on where they meet; says(part), part(part, button): the name of a part's row, and what a click on it does. While something is held the old song stays where it is under the hand (pin).
// each: what it is, all of what it does, and in a word at the pointer
const HOLD={move:['Where the join starts','Drag to start the join earlier or later, four bars at a time (with Option, one). Left and Right do the same','Drag to move'],
 start:['Where the new song comes in','Drag to bring the new song in earlier or later, four bars at a time (with Option, one). The end stays','Drag to start earlier'],
 end:['Where the old song is gone','Drag to keep the old song longer or shorter, four bars at a time (with Option, one). The start stays. Shift with Left and Right does the same','Drag to end later'],
 slide:['Where the new song comes in','Drag to slide the new song against the old one, bar by bar','Drag to slide this song'],swap:['Where the bass changes hands','Drag to have the bass change hands earlier or later','Drag: the bass changes here'],
 voice:['Where the voice changes hands','Drag to have the voice change hands earlier or later','Drag: the voice changes here'],music:['Where the music changes hands','Drag to have the music change hands earlier or later','Drag: the music changes here'],drums:['Where the drums change hands','Drag to have the drums change hands earlier or later','Drag: the drums change here']};
// a join made of the songs' parts (view.lanes): a row for each, the old song standing on the row's line and the new one hanging from it
const ROWS={voice:'Voice',music:'Music',bass:'Bass',drums:'Drums'},GRIP={voice:'voice',music:'music',bass:'swap',drums:'drums'};
// from the top: the tempo (TEMPO px), the lane of the handles (to OVER), the numbers of the bars (EDGE), the waves
const TILE=1024,TEMPO=34,OVER=56,EDGE=32;
// how tall each band stands: the lows are the outline, the mids and highs stand inside it, so a kick is never behind a hat
const TALL=[1,.7,.42];
function joinPic(box,seek,changed,hand){
 const layer=mk('<div class="mt-layer"></div>'),now=mk('<i class="mt-now" hidden></i>');box.append(layer,now);
 const grips={},ghost=mk('<i class="mt-gh" hidden><b></b></i>');Object.entries(HOLD).forEach(([k,[name,tip,does]])=>{grips[k]=mk(`<span class="mt-h mt-h${k}" role="slider" tabindex="0" data-h="${k}" aria-label="${name}" title="${tip}">${k==='move'||k==='start'||k==='end'?`<em>${does}</em>`:''}</span>`);box.append(grips[k])});const does=mk('<b class="mt-does" hidden></b>');box.append(ghost,does);
 const names=Object.entries(ROWS).map(([p,t])=>{const e=mk(`<button class="mt-row" aria-haspopup="menu" title="Whose ${t.toLowerCase()} ${p==='drums'?'are':'is'} heard while both songs play" hidden>${t}</button>`);e.addEventListener('pointerdown',x=>x.stopPropagation());e.addEventListener('click',x=>{x.stopPropagation();hand.part(p,e)});box.append(e);e.part=p;return e});
 const meets=mk('<button class="mt-meet" aria-haspopup="menu" title="Which song moves to the other’s tempo, and over how long" hidden></button>'),turns=()=>!!(hand.turns&&hand.turns());meets.addEventListener('pointerdown',x=>x.stopPropagation());meets.addEventListener('click',x=>{x.stopPropagation();hand.pace(meets)});box.append(meets);
 const tiles=new Map();let D=null,W=0,H=0,P=1,T0=0,near=false,held=false,head=null,raf=0,said=new Set(),pin=null;
 const fit=()=>W/D.secs,span=()=>W/P,most=()=>Math.max(fit(),W/1.2),clamp=()=>{P=Math.max(fit(),Math.min(most(),P));T0=Math.max(0,Math.min(D.secs-span(),T0))};
 const top=OVER+EDGE,tall=()=>(H-EDGE-top)/4,lanes=()=>D&&D.view.lanes,row=n=>top+n*tall(),rowOf=y=>Math.max(0,Math.min(3,Math.floor((y-top)/tall())));
 const bar=()=>{const b=(D.view.a.bars.length>2?D.view.a:D.view.b).bars;return b.length>2?(b[b.length-1][0]-b[0][0])/(b.length-1):2};
 function tile(i){const dpr=Math.max(1,devicePixelRatio||1),cv=document.createElement('canvas');cv.width=Math.round(TILE*dpr);cv.height=Math.round(H*dpr);cv.style.cssText=`left:${i*TILE}px;width:${TILE}px;height:${H}px`;
  const g=cv.getContext('2d');g.scale(dpr,dpr);g.translate(-i*TILE,0);paint(g,i*TILE,(i+1)*TILE,1/dpr);return cv}
 // everything between two places on the layer (x = seconds * P); words are drawn a little past both ends, so that none is cut by a tile's edge
 function paint(g,x0,x1,px){const {view:V,over,secs}=D,c=ink(),L=V.lanes,mid=Math.round(top+(H-EDGE-top)/2),end=Math.min(x1,secs*P),X=t=>t*P,snap=x=>Math.round(x/px)*px;
  const word=(t,x,y,o={})=>{g.font=`${o.w||500} ${o.s||11}px ${c.font}`;g.fillStyle=o.c||c.mute;g.textAlign=o.al||'left';g.textBaseline='alphabetic';g.fillText(t,x,y);said.add(t)};
  const hatch=(a,b)=>{g.save();g.beginPath();g.rect(a,top,b-a,H-EDGE-top);g.clip();g.strokeStyle='rgba(255,255,255,.17)';g.lineWidth=1;g.beginPath();const h=H-EDGE-top;for(let x=Math.floor((a-h)/9)*9;x<b;x+=9){g.moveTo(x,H-EDGE);g.lineTo(x+h,top)}g.stroke();g.restore()};
  // where both are heard
  const o0=X(over[0]),o1=X(over[1]);if(over[1]>over[0]){g.fillStyle='rgba(255,255,255,.04)';g.fillRect(o0,TEMPO,o1-o0,H-TEMPO)}
   if(L)L.forEach((l,z)=>{const m=Math.round(row(z)+tall()/2),h=tall()/2-3;if(z){g.fillStyle='rgba(255,255,255,.07)';g.fillRect(x0,Math.round(row(z)),end-x0,px)}
   [['a',-1],['b',1]].forEach(([k,dir])=>{const s=l[k],n=s.peaks.length,r=V.rate,w=P/r,step=Math.max(1,Math.floor(px/w)),wide=w/px>=4,lv=walker(s.level),faint=new Path2D,full=new Path2D;
    for(let i=Math.max(0,Math.floor(Math.max(x0/P,V[k].from)*r/step)*step),i1=Math.min(n,Math.ceil(Math.min(end/P,V[k].to)*r));i<i1;i+=step){let p=0;for(let q=i;q<Math.min(n,i+step);q++)if(s.peaks[q]>p)p=s.peaks[q];
     const x=snap(i*w),ww=Math.max(px,snap((i+step)*w)-x-(wide?px:0)),y=p/255*h,yy=y*lv(i/r);if(y>.4&&yy<y*.97)faint.rect(x,dir<0?m-y:m,ww,y);if(yy>.4)full.rect(x,dir<0?m-yy:m,ww,yy)}
    g.fillStyle=c[k][1];g.globalAlpha=.2;g.fill(faint);g.globalAlpha=1;g.fill(full)});
   g.fillStyle=c.win;g.fillRect(x0,m-px/2,end-x0,px)});
  else [['a',-1],['b',1]].forEach(([k,dir])=>{const s=V[k],h=(dir<0?mid-top:H-EDGE-mid)-4,n=s.peaks.length,r=V.rate,w=P/r,step=Math.max(1,Math.floor(px/w)),wide=w/px>=4;
   const i0=Math.max(0,Math.floor(Math.max(x0/P,s.from)*r/step)*step),i1=Math.min(n,Math.ceil(Math.min(end/P,s.to)*r)),lv=walker(s.level),bs=[walker(s.bass),walker(s.mid),walker(s.high)],faint=[new Path2D,new Path2D,new Path2D],full=[new Path2D,new Path2D,new Path2D];
   for(let i=i0;i<i1;i+=step){let m=[0,0,0];for(let q=i;q<Math.min(n,i+step);q++){const p=s.peaks[q];if(p[0]>m[0])m[0]=p[0];if(p[1]>m[1])m[1]=p[1];if(p[2]>m[2])m[2]=p[2]}
    const x=snap(i*w),ww=Math.max(px,snap((i+step)*w)-x-(wide?px:0)),l=lv(i/r),b=bs.map(f=>f(i/r));
    for(let z=0;z<3;z++){const y=m[z]/255*h*TALL[z],yy=y*l*b[z];if(y>.4&&yy<y*.97)faint[z].rect(x,dir<0?mid-y:mid,ww,y);if(yy>.4)full[z].rect(x,dir<0?mid-yy:mid,ww,yy)}}
   // (of what is taken away only the outline of all three: one faint shape, not three)
   g.globalAlpha=.2;g.fillStyle=c[k][1];faint.slice(0,2).forEach(p=>g.fill(p));g.globalAlpha=1;full.forEach((p,z)=>{g.fillStyle=c[k][z];g.fill(p)})});
  // bar lines: a song's own through its own half, and through both where it is alone. In step they are one line
  const rule=(x,up,both)=>{if(both)g.fillRect(snap(x),top,px,H-EDGE-top);else if(!L)g.fillRect(snap(x),up?top:mid,px,up?mid-top:H-EDGE-mid);else L.forEach((l,n)=>g.fillRect(snap(x),row(n)+(up?0:tall()/2),px,tall()/2))};
  [['a','b'],['b','a']].forEach(([k,o])=>{const s=V[k],z=V[o],up=k==='a',b=s.bars,pb=bar()*P,gap=[1,2,4,8,16,32].find(q=>q*pb>=34)||64;
   if(s.beats&&s.beats.length>1&&(s.beats[1]-s.beats[0])*P>=16){g.fillStyle='rgba(255,255,255,.09)';s.beats.forEach(t=>{const x=X(t);if(t>=s.from&&t<=s.to&&x>=x0-1&&x<=x1)rule(x,up)})}
   b.forEach(([t,n])=>{const x=X(t);if(t<s.from-.01||t>s.to+.01||x<x0-40||x>x1+2)return;const m=((n-1)%8+8)%8,strong=m===0?.42:m===4?.24:.12;if(pb<9&&m%4)return;const alone=t<z.from-.05||t>z.to+.05;
    g.fillStyle=`rgba(255,255,255,${strong})`;rule(x,up,alone);
    if(((n-1)%gap+gap)%gap===0&&x<X(secs)-22){g.fillRect(snap(x),up?top-5:H-EDGE,px,5);word(String(n),x+(up?4:4),up?top-4:H-EDGE+12,{s:10.5})}});
   // parts of the song, further out than the numbers; somebody singing: a line at the wave's far edge
   (s.parts||[]).forEach(p=>{const a=Math.max(p.from,s.from),x=X(a),wd=X(Math.min(p.to,s.to))-x;if(x>x1||x+wd<x0)return;g.font=`600 11px ${c.font}`;if(g.measureText(p.name).width+10<wd)word(p.name,x+4,up?OVER+13:H-7,{w:600,c:c[k][1]});g.fillStyle=c[k][1];g.globalAlpha=.5;if(p.from>s.from+.05)g.fillRect(snap(x),up?OVER+4:H-16,px,10);g.globalAlpha=1});
   if(!L)(s.voice||[]).forEach(([p,q])=>{p=Math.max(p,s.from);q=Math.min(q,s.to);if(q>p){g.fillStyle=c.voice;g.fillRect(X(p),up?top:H-EDGE-2,X(q)-X(p),2)}})});
  if(!L){g.fillStyle=c.win;g.fillRect(0,mid-px/2,X(secs),px)}
  if(over[1]>over[0]){g.fillStyle='rgba(255,255,255,.3)';[o0,o1].forEach(x=>g.fillRect(snap(x),TEMPO,px,H-TEMPO))}
  // where each part changes hands
  if(L){g.strokeStyle='rgba(255,255,255,.8)';g.lineWidth=1;g.setLineDash([3,3]);L.forEach((l,n)=>{const x=snap(X(l.at))+px/2;g.beginPath();g.moveTo(x,row(n)+3);g.lineTo(x,row(n)+tall()-3);g.stroke()});g.setLineDash([])}
  // where the bass changes hands
  else if(V.swap){const m=X((V.swap[0]+V.swap[1])/2),t='Bass changes here';g.strokeStyle='rgba(255,255,255,.75)';g.lineWidth=1;g.setLineDash([3,3]);g.beginPath();g.moveTo(snap(m)+px/2,top+20);g.lineTo(snap(m)+px/2,H-EDGE);g.stroke();g.setLineDash([]);
   g.font=`600 11px ${c.font}`;const w=g.measureText(t).width+14;g.fillStyle=c.win;g.globalAlpha=.86;g.beginPath();g.roundRect(m-w/2,top+5,w,17,8);g.fill();g.globalAlpha=1;word(t,m,top+17,{w:600,c:c.text,al:'center'});
   if(hand.can().swap){g.strokeStyle=c.text;g.lineWidth=1.5;[-1,1].forEach(d=>{const x=m+d*(w/2+5);g.beginPath();g.moveTo(x,top+10);g.lineTo(x+d*3.5,top+13.5);g.lineTo(x,top+17);g.stroke()})}}   // (two arrows: it can be dragged)
  // where the chords of both clash (bars of the overlap). Two voices have their lines over the waves, and are not marked twice
  if(D.clutter&&D.clutter.what!=='voices'&&D.bars){const l=(over[1]-over[0])/D.bars,a=X(over[0]+D.clutter.from*l),b=X(over[0]+D.clutter.to*l),m=(a+b)/2,t='Chords clash';hatch(a,b);g.font=`600 11px ${c.font}`;const w=g.measureText(t).width+14;g.fillStyle=c.win;g.globalAlpha=.86;g.beginPath();g.roundRect(m-w/2,H-EDGE-23,w,17,8);g.fill();g.globalAlpha=1;word(t,m,H-EDGE-11,{w:600,c:c.text,al:'center'})}
  // the tempo: one line, and what it says before, where they meet, and after
  const T=V.tempo||[];if(T.length){const vs=T.map(p=>p[1]),lo=Math.min(...vs),hi=Math.max(...vs),R=Math.max(hi-lo,1.5),y=v=>28-10*(v-(hi+lo)/2+R/2)/R,pts=[[0,valueAt(T,0)],...T.filter(p=>p[0]>0&&p[0]<secs),[secs,valueAt(T,secs)]];
   g.strokeStyle=c.mute;g.lineWidth=1.25;g.lineJoin='round';g.beginPath();pts.forEach(([t,v],i)=>i?g.lineTo(X(t),y(v)):g.moveTo(X(t),y(v)));g.stroke();
   const m=(over[0]+over[1])/2,a=pts[0][1],b=pts[pts.length-1][1],f={s:11.5,w:600,c:c.text};word(dec(a),4,11,f);word(dec(b),X(secs)-4,11,{...f,al:'right'});
   if(D.meet){const t=`meets at ${dec(D.meet)}`;if(turns())said.add(t);else word(t,X(m),11,{...f,al:'center'})}}}
 function lay(){raf=0;if(!D||!W)return;if(pin&&!pin.wide)T0=barTime(D.view.a.bars,pin.n)-pin.x/P;else clamp();const r=Math.max(1,devicePixelRatio||1),x=Math.round(T0*P*r)/r,i0=Math.floor(x/TILE),i1=Math.floor((x+W-1)/TILE);layer.style.transform=`translate3d(${-x}px,0,0)`;
  for(let i=i0;i<=i1;i++)if(!tiles.has(i)){const t=tile(i);tiles.set(i,t);layer.append(t)}
  tiles.forEach((t,i)=>{if(i<i0-1||i>i1+1){t.remove();tiles.delete(i)}});
  now.hidden=head==null;if(head!=null)now.style.transform=`translate3d(${(head-T0)*P}px,0,0)`;grip()}
 // the things to take hold of, each where it is, always in view: a bar over the overlap to move it (it says how long that is), a handle at either end, one on each line
 const midY=()=>Math.round(OVER+EDGE+(H-2*EDGE-OVER)/2),spot=()=>({a:(D.over[0]-T0)*P,b:(D.over[1]-T0)*P,s:D.view.swap&&!lanes()?((D.view.swap[0]+D.view.swap[1])/2-T0)*P:null,l:(lanes()||[]).map(l=>(l.at-T0)*P),n:(D.view.b.from-T0)*P,e:(D.view.b.to-T0)*P});
 function grip(){const on=D&&D.meet&&turns();meets.hidden=!on;if(on){const t=`meets at ${dec(D.meet)}`;if(meets.textContent!==t)meets.textContent=t;meets.style.left=Math.max(96,Math.min(W-96,((D.over[0]+D.over[1])/2-T0)*P))+'px'}  // (always in view, close up too)
  const c=D?hand.can():{},p=D&&spot(),put=(k,x,w)=>{const e=grips[k],on=!!c[k]&&x+w>0&&x<W;e.hidden=!on;if(on){const l=Math.max(0,x);e.style.left=l+'px';e.style.width=Math.min(W,x+w)-l+'px'}};names.forEach((e,n)=>{e.hidden=!lanes();if(lanes()){e.style.top=row(n)+2+'px';const t=hand.says(e.part);if(e.textContent!==t)e.textContent=t;e.classList.toggle('mt-less',t!==ROWS[e.part])}});
  if(!D){Object.values(grips).forEach(e=>e.hidden=true);return}put('move',p.a,p.b-p.a);grips.move.classList.toggle('mt-tiny',Math.min(W,p.b)-Math.max(0,p.a)<(D.bars?84:104));{const t=D.bars?many(D.bars,'bar'):HOLD.move[2],e=grips.move.firstChild;if(e.textContent!==t)e.textContent=t}put('start',p.a-5,10);grips.start.classList.toggle('mt-tiny',p.a<130);put('end',p.b-5,10);grips.end.classList.toggle('mt-tiny',W-p.b<118);put('slide',p.n,p.e-p.n);put('swap',(p.s??-99)-5,10);grips.swap.style.top='';Object.values(GRIP).forEach((k,n)=>{if(lanes()){put(k,p.l[n]-5,10);grips[k].style.top=row(n)+tall()/2-12+'px'}else if(k!=='swap')grips[k].hidden=true})}
 const zone=e=>{if(!D||!W)return '';const r=box.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,c=hand.can(),p=spot();if(y<TEMPO)return '';if(y<OVER)return c.end&&x>p.b-7&&x<p.b+(W-p.b<118?9:114)?'end':c.start&&x<p.a+7&&x>p.a-(p.a<130?9:126)?'start':c.move&&x>=p.a-5&&x<=p.b?'move':'';const n=rowOf(y),own=lanes()&&y>top&&y<H-EDGE?Object.values(GRIP)[n]:'',high=lanes()&&own?y<row(n)+tall()/2:y<midY();
  if(own&&c[own]&&Math.abs(x-p.l[n])<=6)return own;
  if(c.end&&Math.abs(x-p.b)<=7)return 'end';if(c.start&&Math.abs(x-p.a)<=7)return 'start';if(c.swap&&p.s!=null&&(Math.abs(x-p.s)<=6&&y>top&&y<H-EDGE||Math.abs(x-p.s)<=62&&y>top+3&&y<top+24))return 'swap';
  if(c.move&&(Math.abs(x-p.a)<=7||x>p.a&&x<p.b&&(near?y<top:high)))return 'move';if(c.slide&&x>=p.n&&x<=p.e&&(near?y>H-EDGE:!high))return 'slide';return ''};  // (close up the waves are for moving the picture: only the edges and the lanes along them are held)
 // at the pointer, at once: what a drag would do there, or a click
 const point=(z,e)=>{if(box.dataset.z!==z)box.dataset.z=z;const own=e&&D&&!e.target.closest('button');does.hidden=!own;if(!own)return;const r=box.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,t=z?HOLD[z][2]+(y<OVER?'':' · click to play'):'Click to play from here';if(does.textContent!==t){does.textContent=t;does.w=does.offsetWidth}
  does.style.transform=`translate(${Math.round(Math.max(4,Math.min(W-does.w-4,x+14)))}px,${Math.round(y>H-44?y-30:y+18)}px)`};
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
 box.addEventListener('pointermove',e=>{if(!g0){point(zone(e),e);return}const d=e.clientX-g0.x;if(!g0.on&&Math.abs(d)<4)return;
  if(g0.z){if(!g0.on){g0.on=true;does.hidden=true;const p=spot(),n=Math.round(barAt(D.view.a.bars,D.over[0]));g0.u=len(D.view.a.bars)*P;g0.p=p;pin={n,x:(barTime(D.view.a.bars,n)-T0)*P};box.classList.add('mt-hold')}hold(hand.to(g0.z,(g0.far==null?d:g0.far+(d-g0.far)*3)/g0.u,e.altKey),d);return}if(!near)return;g0.on=held=true;box.classList.add('mt-pan');T0=g0.t-d/P;soon()});
 box.addEventListener('pointerup',e=>{const g=g0,d=g?Math.abs(e.clientX-g.x):0;g0=null;box.classList.remove('mt-pan','mt-hold');if(g&&g.z&&g.on){if(hand.drop(true)||d>12)return}else if(g&&g.on)return;if(g&&D)seek(Math.max(0,Math.min(D.secs-.05,T0+(e.clientX-box.getBoundingClientRect().left)/P)))});
 const cancel=()=>{const g=g0;g0=null;box.classList.remove('mt-pan','mt-hold');if(g&&g.z&&g.on)hand.drop(false)};box.addEventListener('pointercancel',cancel);box.addEventListener('pointerleave',()=>{if(!g0)point('')});
 // what it would be now, over the picture until the picture itself is there. s: {start, end: bars it moved by, swap, say}. An end that is
 // drawn out of the picture has all of it in view from there on, as each one comes, and goes on faster
 const whole=()=>{const p=spot();ghost.style.left=p.a+'px';ghost.style.width=p.b-p.a+'px'};
 function hold(s,d){const {p,u}=g0;if(pin.wide){ghost.firstChild.textContent=s.say;return}if(!near&&(g0.z==='start'&&p.a+s.start*u<8||g0.z==='end'&&p.b+s.end*u>W-8)){pin.wide=true;g0.far=d;P=fit();wipe();lay();ghost.firstChild.textContent=s.say;whole();return}const x=p.a+(s.start||0)*u,w=p.b-p.a+((s.end||0)-(s.start||0))*u;ghost.hidden=false;ghost.dataset.k=g0.z;ghost.classList.toggle('mt-ghs',s.swap!=null);ghost.style.left=(s.swap!=null?p.a+s.swap*u:x)+'px';ghost.style.width=(s.swap!=null?0:w)+'px';ghost.firstChild.textContent=s.say;const n=lanes()?Object.values(GRIP).indexOf(g0.z):-1;ghost.classList.toggle('mt-ghr',n>=0);ghost.style.top=n<0?'':row(n)+'px';ghost.style.height=n<0?'':tall()+'px'}
 box.addEventListener('wheel',e=>{if(!D)return;if(e.metaKey||e.ctrlKey){e.preventDefault();zoom(P*Math.exp(-e.deltaY*(e.ctrlKey?.012:.004)),e.clientX-box.getBoundingClientRect().left)}
  else if(near&&Math.abs(e.deltaX)>Math.abs(e.deltaY)){e.preventDefault();held=true;T0+=e.deltaX/P;soon()}},{passive:false});
 {let p=1;box.addEventListener('gesturestart',e=>{e.preventDefault();p=P});box.addEventListener('gesturechange',e=>{e.preventDefault();if(D)zoom(p*e.scale,e.clientX-box.getBoundingClientRect().left)})}  // (Safari's pinch)
 // here is what can be changed: the handles light up for a moment, and the first has the focus (Left and Right move it)
 let asked=false;const show=()=>{asked=!D||!W;if(asked)return;box.classList.remove('mt-flash');void box.offsetWidth;box.classList.add('mt-flash');const e=Object.values(grips).find(e=>!e.hidden);if(e)e.focus({preventScroll:true})};box.addEventListener('animationend',e=>{if(e.animationName==='mt-lightup')box.classList.remove('mt-flash')});
 return {closer,release,cancel,show,grips,get held(){return !!pin},zone:(x,y)=>zone({clientX:x,clientY:y}),get near(){return near},get data(){return D},get said(){return [...said]},get tiles(){return tiles.size},get left(){return T0},get scale(){return P},
  // d: {view, secs, over, key, meet, bars, clutter}, or null for none. The same one again is left as it is
  set(d){const sig=d=>d&&[d.k,d.key,d.meet,d.bars,JSON.stringify(d.clutter||0)].join();if(d&&sig(d)===sig(D)){grip();return}const same=d&&D&&d.k===D.k;D=d;wipe();layer.classList.toggle('mt-fresh',!same);if(!d){now.hidden=true;grip();return}if(!W)size();if(!W)return;if(pin){if(pin.wide)P=fit();lay();if(pin.wide)whole()}else if(near&&!same){held=false;closer(true)}else{if(!near)P=fit();lay()}if(asked)show()},
  // where it has got to. Close up, the picture goes along, unless it was moved by hand
  at(t){head=t;if(!D)return;if(t==null){held=false;now.hidden=true;return}if(near&&!held){const x=(t-T0)*P;if(x>W*.4||x<0)T0=t-W*.4/P}lay()}}}

// ================= the whole Mixtape =================
// d: {secs, songs [{id, title, from, to (in it), a, b (in the song), shape, hue: 'a', 'b' or ''}], joins [{k, from, to, word, cur, hand, bars, at {voice, music, swap, drums}: the bars they change on}], tempo [[t, bpm]], woven: drawn by parts}
// hand: play(t), edit(join), hold(join) -> what can be moved, to(kind, bars, one), drop(keep)
const ROW=17,FOOT=28,GUT=46,GAP=3;
function tapePic(box,pick,hand={}){const cv=document.createElement('canvas'),now=mk('<i class="mt-now" hidden></i>');box.append(cv,now);let D=null,W=0,H=0,head=null,held=null;
 const G=()=>D&&D.woven?GUT:0,Xof=t=>G()+t/D.secs*(W-G()),secAt=x=>Math.max(0,Math.min(D.secs,(x-G())/(W-G())*D.secs));
 function paint(){if(!D||!W)return;const dpr=Math.max(1,devicePixelRatio||1),c=ink(),g=cv.getContext('2d'),X=Xof,y0=ROW,y1=H-FOOT,h=y1-y0;cv.width=Math.round(W*dpr);cv.height=Math.round(H*dpr);g.scale(dpr,dpr);
  const word=(t,x,y,col,al='left',w=500)=>{g.font=`${w} 10.5px ${c.font}`;g.fillStyle=col;g.textAlign=al;g.fillText(t,x,y)};
  if(D.woven)woven(g,c,X,word);else D.songs.forEach((s,i)=>{const x=X(s.from),x1=X(s.to),pre=D.joins.find(j=>j.b===s.id),post=D.joins.find(j=>j.a===s.id);g.save();
   // where two overlap each is cut along the diagonal, as a crossfade is drawn
   g.beginPath();if(pre){g.moveTo(X(pre.from),y1);g.lineTo(X(pre.to),y0)}else{g.moveTo(x,y1);g.lineTo(x,y0)}
   if(post){g.lineTo(X(post.from),y0);g.lineTo(X(post.to),y1)}else{g.lineTo(x1,y0);g.lineTo(x1,y1)}g.closePath();g.fillStyle=i%2?'rgba(255,255,255,.055)':'rgba(255,255,255,.085)';g.fill();g.clip();
   const p=s.shape,col=s.hue?c[s.hue][1]:c.grey;if(p&&p.bands.length){const n=p.bands.length,len=s.b-s.a||1,px=Math.max(1,1/dpr*2);let q=0;g.fillStyle=col;g.globalAlpha=s.hue?.95:.62;g.beginPath();
    for(let v=x;v<x1;v+=px*1.5){const t=s.a+(v-x)/(x1-x)*len;while(q<n-1&&p.at[q+1]<=t)q++;const e=Math.max(...p.bands[q])/255*(h-6);g.rect(v,y0+(h-e)/2,px,Math.max(.75,e))}g.fill();g.globalAlpha=1}
   else if(!p){g.fillStyle='rgba(255,255,255,.12)';g.fillRect(x,y0+h/2-.5,x1-x,1)}
   g.restore();
   const wd=(post?X(post.from):x1)-(pre?X(pre.to):x)-12;g.font=`600 10.5px ${c.font}`;let tt=W/D.songs.length<70?'':s.title;if(g.measureText(tt).width>wd){while(tt&&g.measureText(tt+'…').width>wd)tt=tt.slice(0,-1);tt=tt.length>6?tt.trim()+'…':''}const tw=g.measureText(tt).width;if(tt){const tx=(pre?X(pre.to):x)+6;g.fillStyle=c.card;g.globalAlpha=.8;g.beginPath();g.roundRect(tx-3,y0+3,tw+6,14,4);g.fill();g.globalAlpha=1;word(tt,tx,y0+13.5,c.text,'left',600)}});
  // the joins: under each its own mark, as long as the two overlap, to click. Its word is in the color and in the sign on it (Works a dot, Rough a triangle, Off the beat two bars; Easy none)
  const wc=w=>({Works:c.lit,Rough:c.amb,'Off the beat':c.text}[w]||c.mute);
  D.joins.forEach(j=>{const x=X(j.from),w=Math.max(2,X(j.to)-x),[mx,mw]=markOf(j),m=mx+mw/2,y=y1+MARKY+4;if(j.cur){g.fillStyle='rgba(255,255,255,.16)';g.beginPath();g.roundRect(x-3,y0-2,w+6,h+4,4);g.fill();g.strokeStyle='rgba(255,255,255,.75)';g.lineWidth=1;g.stroke()}
   g.fillStyle=wc(j.word);if(j.word!=='Easy')g.fillRect(x,y0-2,w,2);if(j.cur)g.fillStyle='#fff';g.globalAlpha=j.cur?1:.8;g.beginPath();g.roundRect(mx,y1+MARKY,mw,8,4);g.fill();g.globalAlpha=1;if(j.word!=='Easy'){g.fillStyle=c.win;g.beginPath();if(j.word==='Works')g.arc(m,y,2,0,7);else if(j.word==='Rough'){g.moveTo(m,y-3);g.lineTo(m+3.5,y+2.5);g.lineTo(m-3.5,y+2.5)}else{g.rect(m-3,y-3,2,6);g.rect(m+1,y-3,2,6)}g.fill()}});
  // the tempo above, a figure where it is another
  const T=D.tempo;if(T.length>1){const vs=T.map(p=>p[1]),lo=Math.min(...vs),hi=Math.max(...vs),R=Math.max(hi-lo,2),y=v=>ROW-5-7*(v-(hi+lo)/2+R/2)/R;let last=-99,was=null;const figs=D.songs.filter(s=>s.bpm).map(s=>[X((s.from+s.to)/2),s.bpm]).filter(([x,v],i,l)=>{if(x-last<(D.songs.length>20?84:54)||was!=null&&Math.abs(v-was)<.5||x<14||x>W-14)return false;last=x;was=v;return true});
   g.strokeStyle=c.mute;g.globalAlpha=.8;g.lineWidth=1.25;g.lineJoin='round';g.beginPath();let pen=false;T.forEach(([t,v])=>{if(v==null){pen=false;return}pen?g.lineTo(X(t),y(v)):g.moveTo(X(t),y(v));pen=true});g.stroke();g.globalAlpha=1;
   figs.forEach(([x,v])=>{g.font=`600 10.5px ${c.font}`;const w=g.measureText(dec(v)).width+8;g.fillStyle=c.card;g.fillRect(x-w/2,0,w,ROW-3);word(dec(v),x,10,c.text,'center',600)})}
  // the time
  const step=[60,120,300,600,900,1800,3600].find(s=>X(s)>=96)||7200;for(let t=step;X(t)<W-24;t+=step){const x=X(t);word(t>=3600?`${Math.floor(t/3600)}:${String(t%3600/60).padStart(2,'0')}:00`:`${t/60}:00`,x,H-2,c.mute,'center')}}
 // a join's mark, under it: where it lies ([left, width]), and the one the pointer is on
 const MARKY=4,markOf=j=>{const x=Xof(j.from),w=Math.max(18,Xof(j.to)-x),m=(x+Xof(j.to))/2;return [Math.max(G(),Math.min(W-w,m-w/2)),w]};
 const near=e=>{if(!D)return null;const b=box.getBoundingClientRect(),x=e.clientX-b.left,y=e.clientY-b.top-(H-FOOT);if(y<0||y>MARKY+13)return null;let best=null;D.joins.forEach(j=>{const [l,w]=markOf(j),d=Math.max(0,l-x,x-l-w);if(d<=5&&(!best||Math.abs(l+w/2-x)<best.d))best={j,d:Math.abs(l+w/2-x)}});return best&&best.j};
 new ResizeObserver(()=>{const w=box.clientWidth,h=box.clientHeight;if(!w||w===W&&h===H)return;W=w;H=h;paint()}).observe(box);
 // a woven one: a row for each part, a color for each song, and a line wherever a part changes hands, to be dragged. Heights: how much of the part there is in every bar
 function rows(){const u=(H-ROW-FOOT-3*GAP)/11;let y=ROW;return Object.entries({voice:3,music:4,bass:2,drums:2}).map(([part,n])=>{const r={part,y,h:u*n};y+=u*n+GAP;return r})}
 const turn=(j,part,k)=>j.hand&&j.hand.of?j.from+(j.to-j.from)*j.hand[part][k]/j.hand.of:k%2?j.to:j.from;
 function woven(g,c,X,word){const R=rows();R.forEach(({part,y,h})=>{word(ROWS[part],2,y+h/2+4,c.mute,'left',600);
   D.songs.forEach((s,i)=>{const pre=D.joins.find(j=>j.b===s.id),post=D.joins.find(j=>j.a===s.id),i0=pre?turn(pre,part,2):s.from,i1=pre?turn(pre,part,3):s.from,o0=post?turn(post,part,0):s.to,o1=post?turn(post,part,1):s.to;if(o1<=i0)return;
    const two=part==='music',hh=two?h/2-1:h,y0=two&&i%2?y+h/2+1:y,yb=y0+hh,col=c.weave[i%c.weave.length],lv=t=>Math.min(i1>i0?Math.sin(Math.max(0,Math.min(1,(t-i0)/(i1-i0)))*Math.PI/2):1,o1>o0?Math.cos(Math.max(0,Math.min(1,(t-o0)/(o1-o0)))*Math.PI/2):1);
    g.fillStyle=col;g.globalAlpha=.26;g.beginPath();g.moveTo(X(i0),yb);for(let k=0;k<=8;k++){const t=i0+(i1-i0)*k/8;g.lineTo(X(t),yb-hh*lv(t))}for(let k=0;k<=8;k++){const t=o0+(o1-o0)*k/8;g.lineTo(X(t),yb-hh*lv(t))}g.lineTo(X(o1),yb);g.closePath();g.fill();
    const p=s.shape,v=p&&p.rows&&p.rows[part];if(v){const f=(s.to-s.from)/(s.b-s.a||1);g.globalAlpha=1;g.beginPath();for(let b=0;b<v.length;b++){const t=s.from+(p.at[b]-s.a)*f,t1=s.from+((p.at[b+1]??p.secs)-s.a)*f;if(t1<=i0||t>=o1||v[b]<3)continue;const x=X(Math.max(t,i0)),w=X(Math.min(t1,o1))-x,e=v[b]/99*(hh-2)*.86*lv((Math.max(t,i0)+Math.min(t1,o1))/2);if(e>.4)g.rect(x,yb-e,Math.max(.6,w>2.5?w-1:w*.7),e)}g.fill()}g.globalAlpha=1;
    if(part==='voice'){let tt=s.title;const wd=X(o1)-X(i0)-12;g.font=`600 10.5px ${c.font}`;if(g.measureText(tt).width>wd){while(tt&&g.measureText(tt+'…').width>wd)tt=tt.slice(0,-1);tt=tt.length>4?tt.trim()+'…':''}if(tt){const w=g.measureText(tt).width;g.fillStyle=c.card;g.globalAlpha=.72;g.beginPath();g.roundRect(X(i0)+3,y+2,w+6,14,4);g.fill();g.globalAlpha=1;word(tt,X(i0)+6,y+12.5,c.text,'left',600)}}});
   D.joins.forEach(j=>{const at=changes(j,part);if(at==null)return;const x=Math.round(X(at)*2)/2,on=held&&held.j.k===j.k&&held.part===part;g.fillStyle=on?c.lit:'#fff';g.globalAlpha=on||j.cur?1:.62;g.fillRect(x-.75,y,1.5,h);g.globalAlpha=1})})}
 // the second a part of a join changes hands at (while it is held: where it would)
 const changes=(j,part)=>{if(!j.hand||!j.bars)return null;const b=held&&held.j.k===j.k&&held.part===part&&held.bar!=null?held.bar:j.at[GRIP[part]];return b==null?null:j.from+(j.to-j.from)*b/j.bars};
 const line=e=>{if(!D||!D.woven)return null;const b=box.getBoundingClientRect(),x=e.clientX-b.left,y=e.clientY-b.top,r=rows().find(r=>y>=r.y-GAP/2&&y<r.y+r.h+GAP/2);if(!r)return null;let best=null;D.joins.forEach(j=>{const at=changes(j,r.part),d=at==null?99:Math.abs(Xof(at)-x);if(d<=6&&(!best||d<best.d))best={j,part:r.part,d}});return best};
 let press=null;
 box.addEventListener('pointerdown',e=>{if(e.button||!hand.hold)return;const l=line(e);if(!l)return;press={...l,x:e.clientX,on:false};box.setPointerCapture(e.pointerId);e.preventDefault()});
 box.addEventListener('pointermove',e=>{if(!press){const l=line(e),j=near(e);box.classList.toggle('mt-ew',!!l);box.title=l?`${ROWS[l.part]}, ${l.j.say}: drag to change where it changes hands`:j?`${j.say}: click to change it`:'Click to play from here';return}
  if(!press.on){if(Math.abs(e.clientX-press.x)<3)return;const can=hand.hold(press.j.k);if(!can[GRIP[press.part]]){press=null;return}press.on=true;held={j:press.j,part:press.part,bar:null}}
  const u=(Xof(press.j.to)-Xof(press.j.from))/press.j.bars,s=hand.to(GRIP[press.part],(e.clientX-press.x)/u,e.altKey);held.bar=s.swap;box.title=s.say;paint()});
 let done=0;const let_go=keep=>{const p=press;press=null;if(p&&p.on){done=performance.now();held=null;hand.drop(keep);paint()}};
 box.addEventListener('pointerup',()=>let_go(true));box.addEventListener('pointercancel',()=>let_go(false));
 // (the second of two quick clicks is not another)
 box.addEventListener('click',e=>{if(!D||e.detail>1||performance.now()-done<60)return;const j=near(e);if(j)pick(j.k);else if(hand.play)hand.play(secAt(e.clientX-box.getBoundingClientRect().left))});
 const put=()=>{now.hidden=head==null||!D;if(!now.hidden)now.style.transform=`translate3d(${Xof(head)}px,0,0)`};
 return {set(d){D=d;if(!W){W=box.clientWidth;H=box.clientHeight}paint();put()},at(t){head=t;put()},cancel(){let_go(false)},get data(){return D},mark:k=>{const [x,w]=markOf(D.joins.find(j=>j.k===k));return [x+w/2,H-FOOT+MARKY+4]},spot:(k,part)=>{const j=D.joins.find(j=>j.k===k),r=rows().find(r=>r.part===part);return [Xof(changes(j,part)),r.y+r.h/2]},rows}}

// ================= one song, small =================
// the part that will be heard (from, to: seconds of the song) stands out from what is skipped
const N=56;
function small(p,from,to){const n=p.bands.length;if(!n)return '';const d=['',''];for(let i=0;i<N;i++){const t=(i+.5)/N*p.secs;let q=0,z=n-1;while(q<z){const m=q+z+1>>1;p.at[m]<=t?q=m:z=m-1}
  const h=Math.max(1,Math.max(...p.bands[q])/255*22);d[t>=from&&t<=to?0:1]+=`M${i*2} ${((24-h)/2).toFixed(1)}h1.3v${h.toFixed(1)}h-1.3z`}
 return `<svg class="mt-sm" viewBox="0 0 ${N*2} 24" preserveAspectRatio="none" aria-hidden="true"><path class="mt-skip" d="${d[1]}"/><path d="${d[0]}"/></svg>`}
SH.mixPics={valueAt,joinPic,tapePic,small,across,ink};
})();
