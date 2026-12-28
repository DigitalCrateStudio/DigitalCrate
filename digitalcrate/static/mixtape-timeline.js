// The Mixtape as a timeline (mixtape.js has the rest of it): the whole mix from start to end, large, each song a block with its waveform, on two rows
// in turn, over minutes and bars. A click anywhere plays from there; a drag changes something only where a handle is: the bar under a transition (it
// moves), its two ends (its length), the lines where the bass or a part changes hands, and the name of a song (another place in the order). It only shows
// what it is given and says what was asked for:
//
//   mixLine(box, hooks) -> {set(data), at(t), state(s), key(e, own), shown, ...}
//   data    {key, length, songs [{id, title, by, facts, from, to, map [[second, second of the song], …], shape, loud: 0..1, hue: 'a', 'b' or ''}],
//            joins [{k, from, to, word, bars, say, name, cur, parts: made of the songs' parts, at {voice, music, swap, drums}: the bar each changes on}], bars [second, …], n: how many songs}
//   hooks   hold(k) -> what of it can be moved, to(kind, bars, one) -> what that makes of it, drop(keep); put(song, before which) in the order; view(k): its picture,
//           says(part), part(part, button): whose it is; play(t), stop(), near(t): the pointer rests there, loop([from, to] or null), select(k), open(k): in Transitions, walk(d), waves(ids, [from, to] of the song or nothing) -> Map
//
// Light on purpose (sound comes first): one canvas as large as the window, drawn when something changes and only what is in view; the line that
// moves is an element of its own, and following turns a page at a time.
(function(){
const SH=window.SHELL;if(!SH||!SH.mixPics)return;const {mk,at:clock}=SH;
const PARTS=['voice','music','bass','drums'],ROWS={voice:'Voice',music:'Music',bass:'Bass',drums:'Drums'},LINE={voice:'voice',music:'music',bass:'swap',drums:'drums'},WIDE=170;   // LINE: a part's line, as the join calls it; WIDE: px from which a transition made of parts has a row for each
const RULER=38,MARKS=26,GAP=8,NEAR=2.2,FINE=130,TEN=10;   // px: the ruler, the lane of the transitions, between the rows; px a second from which the songs' own waveforms are asked for, and from which in full detail, TEN seconds at a time
const many=(n,w)=>`${n.toLocaleString()} ${w}${n===1?'':'s'}`,clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),after=(l,t)=>{let a=0,b=l.length;while(a<b){const m=a+b>>1;l[m]<t?a=m+1:b=m}return a};   // after: the first of a sorted list at t or later
SH.mixLine=function(box,hooks){
 box.innerHTML=`<div class="mt-lbar"><button class="mt-play mt-big" data-l="play" title="Play from the line, or stop (Space)" aria-label="Play from the line, or stop">${SH.I.play}${SH.I.stop}<i class="mt-spin"></i></button><b class="mt-lat">0:00</b><span class="mt-lbn"></span>
  <span class="sh-sp"></span>
  <span class="mt-lzoom" role="group" aria-label="Zoom"><button data-l="out" class="mt-ic" title="Further away (−)" aria-label="Further away"><svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true"><path d="M2 6h8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg></button><button data-l="fit" class="mt-txt" title="All of it (0)">Whole mix</button><button data-l="in" class="mt-ic" title="Closer (+)" aria-label="Closer"><svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true"><path d="M2 6h8M6 2v8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg></button></span></div>
 <div class="mt-lsel"><span class="mt-lname"></span><span class="mt-lslot" data-slot="ways"></span><span class="mt-lslot" data-slot="fix"></span><span class="mt-lslot" data-slot="say"></span><button data-l="open" class="mt-btn" title="The same transition large, with all there is to it">Open in Transitions</button></div>
 <div class="mt-lpic"><canvas></canvas><div class="mt-lgh" hidden><b></b></div><i class="mt-lput" hidden></i>${[['move','Where the transition starts'],['start','Where the new song comes in'],['end','Where the old song is gone'],['swap','Where the bass changes hands'],['voice','Where the voice changes hands'],['music','Where the music changes hands'],['bass','Where the bass changes hands'],['drums','Where the drums change hands']].map(([h,t])=>`<span class="mt-lh mt-lh-${h}" data-g="${h}" data-lh="${h==='bass'?'swap':h}" role="slider" tabindex="0" aria-label="${t}" hidden>${{move:'<em></em>',start:'<em>Drag to start earlier</em>',end:'<em>Drag to end later</em>',swap:'<em>Bass changes here</em>'}[h]||''}</span>`).join('')}${['voice','music','bass','drums'].map(p=>`<button class="mt-lrow" data-part="${p}" aria-haspopup="menu" title="Whose ${p==='drums'?'drums are':p+' is'} heard while both songs play" hidden></button>`).join('')}<div class="mt-lloop" hidden><b></b><button data-l="unloop" title="Stop repeating (Esc)" aria-label="Stop repeating">${SH.I.x}</button></div><i class="mt-lhov" hidden></i><i class="mt-now" hidden></i><b class="mt-does" hidden></b><b class="mt-lwait" hidden><i class="mt-spin"></i>Getting it ready</b><button data-l="back" class="mt-btn mt-lback" hidden>Back to the line</button><p class="mt-lnone" hidden></p></div>
 <div class="mt-lscroll" role="scrollbar" aria-orientation="horizontal" aria-label="Where in the mix"><i></i></div><div class="mt-lslot" data-slot="deck"></div>`;
 const q=s=>box.querySelector(s),$pic=q('.mt-lpic'),cv=q('canvas'),$now=q('.mt-now'),$hov=q('.mt-lhov'),$does=q('.mt-does'),$wait=q('.mt-lwait'),$loop=q('.mt-lloop'),$back=q('.mt-lback'),$bar=q('.mt-lscroll'),$thumb=$bar.firstElementChild,$none=q('.mt-lnone'),$gh=q('.mt-lgh'),$put=q('.mt-lput'),GRIP=Object.fromEntries([...box.querySelectorAll('.mt-lh')].map(e=>[e.dataset.g,e])),ROWN=[...box.querySelectorAll('.mt-lrow')],btn=k=>q(`[data-l=${k}]`),put=(e,t)=>{if(e.textContent!==t)e.textContent=t};
 let D=null,W=0,H=0,P=0,T0=0,head=0,state='',LOOP=null,follow=true,raf=0,ptr=null,rest=0,wide=true;   // P: px a second; T0: the second at the left; head: the line; wide: all of it is in view, whatever its length
 const WAVES=new Map(),CLOSE=new Map(),ASKED=new Set();let paints=0,took=0,closeT=0,PILLS=[],ghostT=0;   // PILLS: where the songs' names are, to be held
 const X=t=>(t-T0)*P,S=x=>T0+x/P,fit=()=>D&&D.length?W/D.length:1,most=()=>Math.max(fit(),W/4),span=()=>W/P;
 const bound=()=>{P=clamp(P,fit(),most());wide=P<=fit()*1.001;if(wide)P=fit();T0=clamp(T0,0,Math.max(0,D.length-span()))};
 const soon=()=>{if(!raf)raf=requestAnimationFrame(()=>{raf=0;paint()})};
 // the row of a song and where the rows are
 const parted=j=>!!j&&j.parts&&X(j.to)-X(j.from)>=WIDE;
 const row=i=>{const h=(H-RULER-MARKS-GAP-6)/2;return {y:RULER+4+(i%2)*(h+GAP),h}};
 // second of the song at second t of the Mixtape, asked for with t only growing
 const walker=m=>{let i=0;return t=>{while(i<m.length-2&&m[i+1][0]<=t)i++;const [a,b]=m[i],[c,d]=m[i+1]||[a+1,b+1];return b+(t-a)*(d-b)/(c-a||1)}};
 // what a transition makes of the loudness: the old song goes as the new one comes (its exact lines are in Transitions)
 const level=(pre,post)=>t=>(pre&&t<pre.to?Math.sin(clamp((t-pre.from)/(pre.to-pre.from||1),0,1)*Math.PI/2):1)*(post&&t>post.from?Math.cos(clamp((t-post.from)/(post.to-post.from||1),0,1)*Math.PI/2):1);

 function paint(){if(!D||!W||box.hidden)return;paints++;const began=performance.now();const dpr=Math.max(1,devicePixelRatio||1),c=SH.mixPics.ink(),g=cv.getContext('2d'),t0=T0,t1=S(W),px=1/dpr,snap=x=>Math.round(x*dpr)/dpr;
  if(cv.width!==Math.round(W*dpr)||cv.height!==Math.round(H*dpr)){cv.width=Math.round(W*dpr);cv.height=Math.round(H*dpr)}g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,W,H);
  const word=(t,x,y,col,al='left',w=500,s=11)=>{g.font=`${w} ${s}px ${c.font}`;g.fillStyle=col;g.textAlign=al;g.textBaseline='alphabetic';g.fillText(t,x,y)};
  const y1=H-MARKS,tone=h=>h?c[h]:['#5d6679','#8a93a6','#c5cad6'];
  // bars, and the minutes over them
  const B=D.bars;if(B.length>1){const i0=after(B,t0),i1=after(B,t1),one=(B[Math.min(B.length-1,i1+1)]-B[Math.max(0,i0-1)])/Math.max(1,Math.min(B.length-1,i1+1)-Math.max(0,i0-1))*P,gap=[1,2,4,8,16,32,64,128,256].find(n=>n*one>=58)||512,fine=one>=26?1:one*4>=20?4:one*8>=20?8:gap;
   for(let i=Math.ceil(i0/fine)*fine;i<i1;i+=fine){const x=snap(X(B[i])),big=i%gap===0;g.fillStyle=`rgba(255,255,255,${big?.13:.055})`;g.fillRect(x,RULER,px,y1-RULER);if(big){g.fillStyle='rgba(255,255,255,.3)';g.fillRect(x,RULER-13,px,13);word(String(i+1),x+4,RULER-4,c.mute,'left',500,10.5)}}}
  const step=[1,2,5,10,15,30,60,120,300,600,900,1800,3600].find(n=>n*P>=84)||7200;for(let t=Math.ceil(t0/step)*step;t<=t1;t+=step){const x=X(t);g.fillStyle='rgba(255,255,255,.3)';g.fillRect(snap(x),0,px,6);if(x<W-34)word(clock(t),x+5,13,c.text,'left',600,11.5)}
  // the songs in view (not where a transition has its parts in rows)
  PILLS=[];D.songs.forEach((s,i)=>{const pre=D.joins.find(j=>j.b===s.id),post=D.joins.find(j=>j.a===s.id),s0=parted(pre)?pre.to:s.from,s1=parted(post)?post.from:s.to;if(s1<=s0||s1<t0||s0>t1)return;const {y,h}=row(i),a=Math.max(-20,X(s0)),b=Math.min(W+20,X(s1)),col=tone(s.hue),lv=level(pre,post),mid=y+h/2+7,tall=h/2-13;
   g.save();g.beginPath();g.roundRect(a,y,Math.max(3,b-a),h,7);g.fillStyle=s.hue?`color-mix(in srgb,${col[1]} 13%,#1d222b)`:'#262c37';g.fill();g.clip();
   const w=P>=NEAR&&WAVES.get(s.id),x0=Math.max(0,a),x1=Math.min(W,b),song=walker(s.map);
   if(w){const loud=s.loud??1,st=Math.max(px,Math.min(1,P/w.rate)),full=[new Path2D,new Path2D,new Path2D],faint=new Path2D,fine=P>=FINE,step=fine?1:Math.max(st,P/w.rate);let u=song(S(x0));
    for(let x=x0;x<x1;x+=step){const t=S(x),e=song(S(x+step)),l=lv(t),f=fine&&CLOSE.get(s.id+':'+Math.floor(u/TEN)),b=f||w,q=Math.max(0,Math.floor((u-(b.from||0))*b.rate)),q1=Math.max(q+1,Math.floor((e-(b.from||0))*b.rate)),n=Math.min(b.bands[0].length,q1>q+4000?q+1:q1);
    for(let z=0;z<3;z++){let m=0;for(let k=q;k<n;k++)if(b.bands[z][k]>m)m=b.bands[z][k];const v=m/255*tall*loud*[1,.7,.42][z];if(!z&&l<.97&&v>.5)faint.rect(x,mid-v,step,2*v);if(v*l>.4)full[z].rect(x,mid-v*l,step,2*v*l)}u=e}
    g.fillStyle=col[1];g.globalAlpha=.16;g.fill(faint);g.globalAlpha=1;full.forEach((p,z)=>{g.fillStyle=col[z];g.fill(p)})}
   else if(s.shape&&s.shape.bands.length){const p=s.shape,n=p.bands.length;let q=0;while(q<n-1&&p.at[q+1]<=song(S(x0)))q++;const song2=walker(s.map),wd=1.5;g.fillStyle=col[1];g.beginPath();for(let x=x0;x<x1;x+=wd){const t=S(x),u=song2(t);while(q<n-1&&p.at[q+1]<=u)q++;const v=Math.max(...p.bands[q])/255*tall*(s.loud??1)*lv(t);g.rect(x,mid-v,1,Math.max(.75,2*v))}g.globalAlpha=.85;g.fill();g.globalAlpha=1}
   else{g.fillStyle='rgba(255,255,255,.14)';g.fillRect(x0,mid,x1-x0,1)}
   // its name, always in view while the song is
   const tx=Math.max(8,X(s0)+9)+(hooks.put?11:0),room=Math.min(W,b)-tx-8;g.font=`650 12.5px ${c.font}`;let tt=s.title;if(g.measureText(tt).width>room){while(tt&&g.measureText(tt+'…').width>room)tt=tt.slice(0,-1);tt=tt.length>2?tt.trim()+'…':''}
   if(tt){const tw=g.measureText(tt).width;g.font=`500 11.5px ${c.font}`;const more=[s.facts,s.by].filter(Boolean).join('  ·  '),mw=g.measureText(more).width,both=tw+12+mw<=room;const gx=hooks.put?11:0,pw=tw+(both?12+mw:0)+10+gx;g.fillStyle='#1a1e26';g.globalAlpha=.78;g.beginPath();g.roundRect(tx-5-gx,y+4,pw,18,6);g.fill();g.globalAlpha=1;if(gx){g.fillStyle='rgba(255,255,255,.6)';for(let k=0;k<6;k++)g.fillRect(tx-10+k%2*4,y+9+(k>>1)*4,1.6,1.6);PILLS.push({id:s.id,title:s.title,x:tx-5-gx,y:y+4,w:pw,h:18})}
    word(tt,tx,y+17,c.text==='#fff'?'#fff':'#eef0f5','left',650,12.5);if(both)word(more,tx+tw+12,y+17,c.text,'left',500,11.5)}
   g.restore()});
  // where two overlap, and under it the transition's own mark. Its word is in the color and in the sign (Works a dot, Rough a triangle, Off the beat two bars; Easy none)
  const can=hooks.hold?hooks.can():{},wc=w=>({Works:c.lit,Rough:c.amb,'Off the beat':c.text}[w]||'#8a93a6');
  D.joins.forEach(j=>{if(j.to<t0-9||j.from>t1+9)return;const a=X(j.from),b=X(j.to);if(parted(j))inParts(g,c,j,px,snap,word);g.fillStyle=j.cur?'rgba(255,255,255,.1)':'rgba(255,255,255,.045)';g.fillRect(a,RULER,Math.max(1,b-a),y1-RULER);g.fillStyle=j.cur?'rgba(255,255,255,.75)':'rgba(255,255,255,.22)';g.fillRect(snap(a),RULER,px,y1-RULER);g.fillRect(snap(b),RULER,px,y1-RULER);
   const [x,w]=mark(j),y=y1+5,h=15;g.fillStyle=j.cur?'#fff':wc(j.word);g.globalAlpha=j.cur?1:.85;g.beginPath();g.roundRect(x,y,w,h,5);g.fill();g.globalAlpha=1;const ink='#171a21',m=x+w/2,say=j.bars?`${j.word} · ${many(j.bars,'bar')}`:j.word;if(j.cur&&b-a>=84&&can.move)return;g.font=`650 11px ${c.font}`;const lo=Math.max(4,x),hi=Math.min(W-4,x+w);
   if(g.measureText(say).width+12<hi-lo)word(say,(lo+hi)/2,y+11,ink,'center',650,11);else if(j.word!=='Easy'){g.fillStyle=ink;g.beginPath();const v=y+h/2;if(j.word==='Works')g.arc(m,v,2,0,7);else if(j.word==='Rough'){g.moveTo(m,v-3.5);g.lineTo(m+4,v+3);g.lineTo(m-4,v+3)}else{g.rect(m-3.5,v-3,2.5,6);g.rect(m+1,v-3,2.5,6)}g.fill()}});
  if(LOOP){const a=X(LOOP[0]),b=X(LOOP[1]);g.fillStyle='rgba(10,12,17,.42)';if(a>0)g.fillRect(0,RULER,a,y1-RULER);if(b<W)g.fillRect(Math.max(0,b),RULER,W,y1-RULER);g.fillStyle=c.lit;[a,b].forEach(x=>g.fillRect(snap(x)-.5,RULER,1.5,y1-RULER))}
  took=performance.now()-began;place();ask()}
 // a transition made of the songs' parts: a row for each, the old song standing on the row's line and the new one hanging from it, each as loud as it is
 // made: as its picture has it, or from the bars of the two songs until that is there
 function inParts(g,c,j,px,snap,word){const a=D.songs.find(s=>s.id===j.a),b=D.songs.find(s=>s.id===j.b),y0=RULER+4,h=(H-RULER-MARKS-6)/4,x0=X(j.from),x1=X(j.to),lo=Math.max(0,x0),hi=Math.min(W,x1),v=hooks.view(j.k),V=v&&v.view.lanes?v:null,hue=j.cur?[c.a[1],c.b[1]]:['#8a93a6','#b4bccb'];g.save();g.beginPath();g.rect(lo,y0,hi-lo,4*h);g.clip();
  PARTS.forEach((p,n)=>{const y=y0+n*h,m=Math.round(y+h/2),tall=h/2-4,line=lineAt(j,p),L=V&&V.view.lanes.find(l=>l.part===p);g.fillStyle=n%2?'#222834':'#262c37';g.fillRect(lo,y,hi-lo,h);
   [[a,'a',-1],[b,'b',1]].forEach(([s,k,dir],q)=>{const full=new Path2D,faint=new Path2D,put=(x,w,y,l)=>{if(y*l>.4)full.rect(x,dir<0?m-y*l:m,w,y*l);if(l<.97&&y>.5)faint.rect(x,dir<0?m-y:m,w,y)};
    if(L){const P0=L[k].peaks,R=V.view.rate,lv=walk(L[k].level),st=Math.max(1,P/R);for(let x=lo;x<hi;x+=st){const t=V.over[0]+S(x)-j.from,i=Math.floor(t*R),z=Math.max(i+1,Math.floor((t+st/P)*R));let y=0;for(let k=Math.max(0,i);k<z&&k<P0.length;k++)if(P0[k]>y)y=P0[k];put(x,st>4?st-px:st,y/255*tall,lv(t))}}
    else if(s&&s.shape&&s.shape.rows&&s.shape.rows[p]){const r=s.shape.rows[p],at=s.shape.at,song=walker(s.map);let i=0;for(let x=lo;x<hi;x+=1.5){const t=S(x),u=song(t);while(i<r.length-1&&at[i+1]<=u)i++;put(x,1,(r[i]||0)/99*tall,line==null?1:(q?t>=line:t<line)?1:0)}}
    g.fillStyle=hue[q];g.globalAlpha=.2;g.fill(faint);g.globalAlpha=1;g.fill(full)});
   g.fillStyle='rgba(0,0,0,.35)';g.fillRect(lo,m-px/2,hi-lo,px);if(line!=null){const x=snap(X(line))+px/2;g.strokeStyle='rgba(255,255,255,.8)';g.lineWidth=1;g.setLineDash([3,3]);g.beginPath();g.moveTo(x,y+3);g.lineTo(x,y+h-3);g.stroke();g.setLineDash([])}
   if(!j.cur)word(ROWS[p],lo+8,y+14,c.text,'left',600,11)});g.restore()}
 const walk=p=>{let i=0;return t=>{if(!p||!p.length)return 1;while(i<p.length-1&&p[i+1][0]<=t)i++;const [a,v]=p[i],n=p[i+1];return t<=a||!n?v:v+(n[1]-v)*(t-a)/(n[0]-a||1)}};
 // the second a part of a transition changes hands at, or null
 const lineAt=(j,p)=>{const b=j.at&&j.at[LINE[p]];return b==null||!j.bars?null:j.from+(j.to-j.from)*b/j.bars};
 const mark=j=>{const a=X(j.from),w=Math.max(20,X(j.to)-a);return [clamp((a+X(j.to))/2-w/2,Math.min(0,X(j.to)-w),Math.max(W-w,a)),w]};
 const markAt=(x,y)=>{if(!D||y<H-MARKS+2)return null;let best=null;D.joins.forEach(j=>{const [a,w]=mark(j),d=Math.max(0,a-x,x-a-w);if(d<=4&&(!best||d<best.d))best={j,d}});return best&&best.j};

 // the songs' own waveforms, for those in view and only close up; a few kept
 async function ask(){if(!D||P<NEAR||!hooks.waves)return;const t0=T0,t1=S(W),on=D.songs.filter(s=>s.to>t0&&s.from<t1).map(s=>s.id);on.forEach(i=>{const w=WAVES.get(i);if(w){WAVES.delete(i);WAVES.set(i,w)}});while(WAVES.size>Math.max(24,on.length))WAVES.delete(WAVES.keys().next().value);
  // (in full detail only the seconds in view, once the picture rests)
  clearTimeout(closeT);if(P>=FINE)closeT=setTimeout(closely,120);
  const l=on.filter(i=>!WAVES.has(i)&&!ASKED.has(i)).slice(0,12);if(!l.length)return;l.forEach(i=>ASKED.add(i));try{const got=await hooks.waves(l);got.forEach((w,i)=>{WAVES.set(i,w);ASKED.delete(i)});if(got.size)soon()}catch(e){}}   // (one that does not come is not asked for again)

 // one stretch of one song at a time, each time what is in view then
 let closing=false;async function closely(){if(closing)return;closing=true;try{for(let n=0;n<40&&D&&P>=FINE&&!box.hidden;n++){let next=null;for(const s of D.songs){if(s.to<=T0||s.from>=S(W))continue;const a=walker(s.map)(Math.max(s.from,T0)),b=walker(s.map)(Math.min(s.to,S(W)));
   for(let k=Math.floor(Math.min(a,b)/TEN);k*TEN<Math.max(a,b)&&k*TEN<Math.min(a,b)+40;k++){const id=s.id+':'+k,had=CLOSE.get(id);if(had){CLOSE.delete(id);CLOSE.set(id,had)}else if(!next&&!ASKED.has(id))next=[s.id,k,id]}}
  if(!next)break;const [i,k,id]=next;ASKED.add(id);const got=(await hooks.waves([i],[k*TEN,k*TEN+TEN])).get(i);if(got&&got.rate>500){CLOSE.set(id,got);ASKED.delete(id);while(CLOSE.size>40)CLOSE.delete(CLOSE.keys().next().value);soon()}}}catch(e){}closing=false}

 // ---------- what lies over the canvas, moved without drawing
 function place(){if(!D)return;const x=X(head),on=D.n>1&&x>=-1&&x<=W+1;$now.hidden=!on;if(on)$now.style.transform=`translate3d(${x}px,0,0)`;$wait.hidden=state!=='wait'||!on;if(!$wait.hidden)$wait.style.transform=`translate3d(${Math.round(clamp(x+9,4,W-150))}px,0,0)`;
  $back.hidden=on||!state;if(!$back.hidden){$back.classList.toggle('mt-lleft',x<0);put($back,x<0?'← Back to the line':'Back to the line →')}
  $loop.hidden=!LOOP;if(LOOP){const a=Math.max(0,X(LOOP[0])),b=Math.min(W,X(LOOP[1]));$loop.style.left=a+'px';$loop.style.width=Math.max(0,b-a)+'px';$loop.classList.toggle('mt-tiny',b-a<104);const n=barsIn(LOOP);put($loop.firstChild,n?`Repeats ${many(n,'bar')}`:`Repeats ${clock(LOOP[1]-LOOP[0])}`);if(b<=a)$loop.hidden=true}
  grips();const w=Math.max(28,W*span()/D.length);$bar.classList.toggle('mt-lall',wide);$thumb.style.width=w+'px';$thumb.style.transform=`translateX(${(W-w)*(D.length>span()?T0/(D.length-span()):0)}px)`;
  put(q('.mt-lat'),clock(head));const k=D.bars.length&&after(D.bars,head+.02);put(q('.mt-lbn'),k?`bar ${k}`:'');btn('out').disabled=btn('fit').disabled=wide;btn('in').disabled=P>=most()*.999}
 // the handles of the selected transition, where they are: its bar, its end, the line of the bass or one in each part's row
 function grips(){const j=D.joins.find(j=>j.cur),can=j&&hooks.hold?hooks.can():{},a=j?X(j.from):0,b=j?X(j.to):0,rows=j&&parted(j),y0=RULER+4,h=(H-RULER-MARKS-6)/4,put=(k,on,x,w)=>{const e=GRIP[k];on=on&&x+w>0&&x<W;if(e.hidden===on)e.hidden=!on;if(on)e.style.left=x+'px'};
  const lo=Math.max(0,a),hi=Math.min(W,b);put('move',!!can.move,lo,hi-lo);if(!GRIP.move.hidden){GRIP.move.style.width=Math.max(14,hi-lo)+'px';GRIP.move.classList.toggle('mt-tiny',hi-lo<(j.bars?84:104));put2(GRIP.move.firstChild,j.bars?many(j.bars,'bar'):'Drag to move')}put('start',!!can.start&&b-a>=44,a-5,10);GRIP.start.classList.toggle('mt-tiny',a<136||b-a<90);put('end',!!can.end&&b-a>=28,b-5,10);GRIP.end.classList.toggle('mt-tiny',W-b<122||b-a<90);   // (from afar there is room for one)
  
  const s=j&&!j.parts&&can.swap&&b-a>=60?lineAt(j,'bass'):null;put('swap',s!=null,s==null?0:X(s)-5,10);GRIP.swap.classList.toggle('mt-tiny',b-a<190);
  PARTS.forEach((p,n)=>{const t=rows?lineAt(j,p):null;put(p,t!=null&&!!can[LINE[p]],t==null?0:X(t)-5,10);if(rows)GRIP[p].style.top=y0+n*h+h/2-13+'px';const e=ROWN[n];e.hidden=!rows||hi-lo<60;if(!e.hidden){e.style.top=y0+n*h+4+'px';e.style.left=lo+7+'px';const t=hooks.says(p);put2(e,t);e.classList.toggle('mt-less',t!==ROWS[p])}})}
 const put2=put;
 const barsIn=([a,b])=>{const x=after(D.bars,a-.03),y=after(D.bars,b-.03);return D.bars.length>1&&Math.abs((D.bars[x]??-9)-a)<.05?y-x:0};
 // where it has got to. Following, a page is turned when the line comes to the end of it
 function at(t){head=t;if(!D||box.hidden)return;if(follow&&state==='play'&&!wide&&!ptr){const x=X(t);if(x>W*.94||x<0){T0=t-W*.06/P;bound();soon();return}}place()}
 function zoom(p,x){if(!D)return;const t=S(x);P=clamp(p,fit(),most());T0=t-x/P;bound();const h=X(head);follow=wide||h>=0&&h<=W;soon()}   // (looking closely somewhere else: the line is not gone after)
 const pan=dx=>{if(!D||wide)return;T0+=dx/P;bound();const x=X(head);follow=x>=0&&x<=W;soon()};
 const closer=f=>{const x=X(head);zoom(P*f,x>=0&&x<=W?x:W/2)};
 function show(t0,t1){if(!D||wide||t0>=T0&&t1<=S(W))return;T0=(t0+t1)/2-span()/2;bound();const x=X(head);follow=x>=0&&x<=W;soon()}
 // a bar line near second t, if there is one near enough to be meant
 const snapped=t=>{const B=D.bars;if(B.length<2)return clamp(t,0,D.length);const i=clamp(after(B,t),1,B.length-1),v=t-B[i-1]<B[i]-t?B[i-1]:B[i],one=B[i]-B[i-1];return Math.abs(v-t)<=one?v:clamp(t,0,D.length)};
 function setLoop(l){LOOP=l;hooks.loop(l);soon()}

 // ---------- the pointer. A click plays from there, wherever it is; a drag along the ruler marks a stretch to repeat, one on a handle changes what it
 // holds, and any other moves the picture
 const spot=e=>{const r=$pic.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]};
 const DOES={move:'Drag to move',start:'Drag to start earlier or later',end:'Drag to end later or earlier',swap:'Drag: the bass changes here',voice:'Drag: the voice changes here',music:'Drag: the music changes here',bass:'Drag: the bass changes here',drums:'Drag: the drums change here'};
 // what is under the pointer: {g: the handle, kind: as the join calls it, j} or {song} or {j} or {}
 function under(e,x,y){const h=e.target.closest&&e.target.closest('.mt-lh');if(h)return {g:h.dataset.g,kind:h.dataset.lh,j:D.joins.find(j=>j.cur)};
  if(hooks.put){const s=PILLS.find(p=>x>=p.x&&x<=p.x+p.w&&y>=p.y-2&&y<=p.y+p.h+2);if(s)return {song:s}}
  const j=markAt(x,y);if(j){const [a,w]=mark(j);const g=w>=30&&x>a+w-7?'end':w>=44&&x<a+7?'start':'move';return hooks.hold?{g,kind:g,j}:{j}}return {}}
 function hover(e){if(!D||D.n<2||e.target.closest('button')){$does.hidden=$hov.hidden=true;clearTimeout(rest);return}const [x,y]=spot(e),u=under(e,x,y),t=clamp(S(x),0,D.length),low=y>H-MARKS;$pic.dataset.z=u.g||(u.song?'song':u.j?'mark':y<RULER?'ruler':'');$hov.hidden=low;if(!low)$hov.style.transform=`translate3d(${x}px,0,0)`;
  const say=u.song?'Drag to another place in the order · click to play':u.g?`${DOES[u.g]}${low?u.j.cur?' · twice to open it':` · click to select ${u.j.say}`:' · click to play'}`:u.j?`${u.j.say}. Click to select, twice to open it`:low?'':`${clock(t)} · ${y<RULER?'click to play from here, drag to repeat a stretch':'click to play from here'}`;
  $does.hidden=!say;if(say){put($does,say);$does.style.transform=`translate(${Math.round(clamp(x+13,4,Math.max(4,W-$does.offsetWidth-4)))}px,${Math.round(y>H-70?y-34:y+18)}px)`}
  clearTimeout(rest);if(!low)rest=setTimeout(()=>hooks.near(t),160)}
 $pic.addEventListener('pointerdown',e=>{if(e.button||!D||D.n<2||e.target.closest('button'))return;const [x,y]=spot(e);ptr={x,y,cx:x,t:S(x),t0:T0,u:y<RULER?{}:under(e,x,y),ruler:y<RULER,low:y>H-MARKS,on:false,was:LOOP};$pic.setPointerCapture(e.pointerId);clearTimeout(rest)});
 $pic.addEventListener('pointermove',e=>{const p=ptr;if(!p){hover(e);return}const [x]=spot(e),held=p.u.g||p.u.song;p.cx=x;p.far=Math.max(p.far||0,Math.abs(x-p.x));if(!p.on){if(Math.abs(x-p.x)<4||!held&&!p.ruler&&wide)return;p.on=true;$does.hidden=$hov.hidden=true;if(held&&!grab(p)){ptr=null;return}}
  if(p.ruler){const l=[snapped(p.t),snapped(S(x))].sort((a,b)=>a-b);LOOP=l[1]-l[0]>=.5?l:p.was;soon()}else if(p.u.song)carryOn(p);else if(p.u.g)pull(p,e.altKey);else{T0=p.t0+(p.x-x)/P;bound();$pic.classList.add('mt-pan');soon()}});
 // a handle is held: the transition it belongs to is the selected one, and what cannot be moved is let go of
 function grab(p){if(p.u.song){$gh.hidden=true;p.ghost=mk(`<div class="mt-ghost mt-lghost">${esc(p.u.song.title)}</div>`);document.body.append(p.ghost);box.classList.add('mt-dragging');drift(p);return true}
  const can=hooks.hold(p.u.j.k);if(!can[p.u.kind]){fail(p,'This one can’t be changed there');return false}const j=p.j=D.joins.find(j=>j.k===p.u.j.k);p.a=X(j.from);p.b=X(j.to);p.bar=(p.b-p.a)/(j.bars||1);p.n=PARTS.indexOf(p.u.g);clearTimeout(ghostT);$gh.classList.remove('mt-back');$pic.classList.add('mt-hold');return true}
 function fail(p,t){$does.hidden=false;put($does,t);setTimeout(()=>{if(!ptr)$does.hidden=true},1200)}
 // what it would be now, over the picture; the picture itself waits until it is let go
 function pull(p,one){const s=hooks.to(p.u.kind,(p.cx-p.x)/p.bar,one),line=s.swap!=null,x=line?p.a+s.swap*p.bar:p.a+(s.start||0)*p.bar,w=line?0:p.b-p.a+((s.end||0)-(s.start||0))*p.bar;$gh.hidden=false;$gh.classList.toggle('mt-ghs',line);$gh.style.left=x+'px';$gh.style.width=w+'px';const h=(H-RULER-MARKS-6)/4,r=p.n>=0&&line;$gh.style.top=(r?RULER+4+p.n*h:RULER)+'px';$gh.style.height=(r?h:H-RULER-(['move','start','end'].includes(p.u.g)?0:MARKS))+'px';put($gh.firstChild,s.say)}
 // a song is held: the line where it would come in, between which two. Near the ends of the window the picture goes along
 function carryOn(p){const others=D.songs.filter(s=>s.id!==p.u.song.id),i=D.songs.findIndex(s=>s.id===p.u.song.id),t=S(p.cx),k=others.filter(s=>(s.from+s.to)/2<t).length,a=others[k-1],b=others[k];p.k=k;p.stay=k===i;const own=D.songs[i],x=p.stay?null:!a?0:!b?D.length:(()=>{const j=D.joins.find(j=>j.a===a.id&&j.b===b.id);return j?(j.from+j.to)/2:a.id===(D.songs[i-1]||{}).id?own.from:(a.to+b.from)/2})();
  $put.hidden=x==null;if(x!=null)$put.style.transform=`translate3d(${X(x)}px,0,0)`;const r=$pic.getBoundingClientRect();p.ghost.style.transform=`translate(${Math.round(r.left+p.cx+12)}px,${Math.round(r.top+p.y-34)}px)`;put(p.ghost,`${p.u.song.title}: ${p.stay?'stays where it is':!a?'first':!b?'last':`between ${a.title} and ${b.title}`}`)}
 function drift(p){if(ptr!==p||!p.on)return;const d=p.cx<46?p.cx-46:p.cx>W-46?p.cx-W+46:0;if(d&&!wide){T0+=clamp(d,-46,46)/P*.35;bound();soon();carryOn(p)}requestAnimationFrame(()=>drift(p))}
 const let_go=keep=>{const p=ptr;ptr=null;$pic.classList.remove('mt-pan','mt-hold');if(!p||!p.on)return p;
  if(p.u.song){p.ghost.remove();$put.hidden=true;box.classList.remove('mt-dragging');if(keep&&!p.stay){const o=D.songs.filter(s=>s.id!==p.u.song.id);hooks.put(p.u.song.id,o[p.k]?o[p.k].id:null)}}
  else if(p.u.g){const on=hooks.drop(keep);clearTimeout(ghostT);if(on)ghostT=setTimeout(()=>{$gh.hidden=true},9000);   // (it stays until the picture is that of the change)
   else if(!$gh.hidden){const s=$gh.classList.contains('mt-ghs'),j=p.j,l=s&&lineAt(j,p.n>=0?PARTS[p.n]:'bass');$gh.classList.add('mt-back');$gh.style.left=(s?X(l):p.a)+'px';if(!s)$gh.style.width=p.b-p.a+'px';ghostT=setTimeout(()=>{$gh.hidden=true;$gh.classList.remove('mt-back')},220)}}
  else if(p.ruler&&!keep){LOOP=p.was;soon()}return p};
 $pic.addEventListener('pointerup',()=>{const p=let_go(true);if(!p)return;if(p.on){if(p.ruler){if(LOOP!==p.was){hooks.loop(LOOP);if(head<LOOP[0]-.05||head>=LOOP[1]-.05){if(state)hooks.play(LOOP[0]);else at(LOOP[0])}}}else if(!p.u.g&&!p.u.song){const x=X(head);follow=x>=0&&x<=W;place()}return}
  if(p.far>12)return;   // (a drag where nothing can be held is no click)
  if(p.low){if(p.u.j)hooks.select(p.u.j.k);return}follow=true;const t=clamp(p.t,0,D.length-.1);head=t;hooks.play(t);place()});
 const drop=()=>let_go(false);
 $pic.addEventListener('pointercancel',drop);$pic.addEventListener('pointerleave',()=>{if(!ptr){$does.hidden=$hov.hidden=true;clearTimeout(rest)}});
 ROWN.forEach(b=>b.addEventListener('click',()=>hooks.part(b.dataset.part,b)));
 $pic.addEventListener('dblclick',e=>{const [x,y]=spot(e),j=y>H-MARKS&&(markAt(x,y)||under(e,x,y).j);if(j)hooks.open(j.k)});
 $pic.addEventListener('wheel',e=>{if(!D)return;e.preventDefault();if(e.metaKey||e.ctrlKey)zoom(P*Math.exp(-e.deltaY*(e.ctrlKey?.012:.004)),spot(e)[0]);else pan((Math.abs(e.deltaX)>Math.abs(e.deltaY)?e.deltaX:e.deltaY)*(e.deltaMode?16:1));if(!ptr)$does.hidden=true},{passive:false});
 {let p=1;$pic.addEventListener('gesturestart',e=>{e.preventDefault();p=P});$pic.addEventListener('gesturechange',e=>{e.preventDefault();zoom(p*e.scale,spot(e)[0])})}   // (Safari's pinch)
 // the bar at the foot: all of the mix, and what of it is in view
 let hold=null;const slide=x=>{const w=$thumb.offsetWidth;T0=(D.length-span())*clamp((x-hold)/(W-w||1),0,1);bound();const h=X(head);follow=h>=0&&h<=W;soon()};
 $bar.addEventListener('pointerdown',e=>{if(e.button||!D||wide)return;const x=e.clientX-$bar.getBoundingClientRect().left,a=$thumb.getBoundingClientRect().left-$bar.getBoundingClientRect().left,w=$thumb.offsetWidth;hold=x>=a&&x<=a+w?x-a:w/2;$bar.setPointerCapture(e.pointerId);slide(x)});
 $bar.addEventListener('pointermove',e=>{if(hold!=null)slide(e.clientX-$bar.getBoundingClientRect().left)});['pointerup','pointercancel'].forEach(k=>$bar.addEventListener(k,()=>{hold=null}));
 const toHead=()=>{follow=true;T0=head-span()*.06;bound();soon()};
 const DO={play:()=>state?hooks.stop():hooks.play(head),open:()=>{const j=D&&D.joins.find(j=>j.cur);if(j)hooks.open(j.k)},in:()=>closer(2),out:()=>closer(.5),fit:()=>{P=0;follow=true;bound();soon()},unloop:()=>setLoop(null),back:toHead};
 box.addEventListener('click',e=>{const b=e.target.closest('[data-l]');if(b&&!b.disabled)DO[b.dataset.l]()});

 // ---------- keys, while it is in view. True when one was for it
 function key(e,own){if(!D||D.n<2)return false;const k=e.key;if(k==='Escape'){if(ptr){own();drop();return true}if(LOOP){own();setLoop(null);return true}return false}
  if(e.metaKey||e.ctrlKey||e.altKey)return false;
  if(k===' '){own();if(!e.repeat)DO.play();return true}
  if(k==='ArrowUp'||k==='ArrowDown'){own();hooks.walk(k==='ArrowUp'?-1:1);return true}
  if(k==='ArrowLeft'||k==='ArrowRight'){own();const B=D.bars,n=(k==='ArrowRight'?1:-1)*(e.shiftKey?8:1),i=after(B,head+.02)-1,t=B.length>1?B[clamp(n<0&&head-B[Math.max(0,i)]>.4?i+n+1:i+n,0,B.length-1)]:clamp(head+n*2,0,D.length);head=t;if(state)hooks.play(t);show(t,t);place();return true}
  if(k==='Enter'&&!e.target.closest('button')){own();DO.open();return true}
  if(k==='+'||k==='='||k==='-'||k==='0'){own();DO[k==='0'?'fit':k==='-'?'out':'in']();return true}
  if(/^[1-9]$/.test(k)){own();return true}return false}   // (the styles are chosen in Transitions)

 new ResizeObserver(()=>{const w=$pic.clientWidth,h=$pic.clientHeight;if(!w||w===W&&h===H)return;const was=W;W=w;H=h;if(!D)return;if(wide||!was)P=0;bound();soon()}).observe($pic);
 return {at,key,show,get shown(){return !box.hidden},get head(){return head},get loop(){return LOOP},get data(){return D},get following(){return follow},get left(){return T0},get scale(){return P},get paints(){return paints},get took(){return took},get waves(){return WAVES.size},
  spot:t=>X(t),markSpot:k=>{const [x,w]=mark(D.joins.find(j=>j.k===k));return [x+w/2,H-MARKS+12]},
  // moved: second of the picture before -> of this one, for the stretch that repeats; by: the same for the line (it stays with the music)
  set(d,moved,by){const was=D;D=d;if(was&&(!d||was.key!==d.key)&&!ptr){clearTimeout(ghostT);$gh.hidden=true}if(!d){$none.hidden=true;return}if(was&&was.key!==d.key&&moved){head=(by||moved)(head);if(LOOP){const l=LOOP.map(moved).map(snapped);LOOP=l[1]-l[0]>=.5?l:null;hooks.loop(LOOP)}}head=clamp(head,0,d.length);if(LOOP&&(LOOP[1]>d.length+.1||d.n<2)){LOOP=null;hooks.loop(null)}
   const none=d.n<2?d.n?'One song is no mix yet. Add another in Transitions.':'No songs in the order yet. Add some in Transitions.':d.length?'':'The songs show here as they are read.';$none.hidden=!none;put($none,none);if(none){$now.hidden=true;cv.getContext('2d').clearRect(0,0,cv.width,cv.height)}
   const j=d.joins.find(j=>j.cur);q('.mt-lsel').classList.toggle('mt-lno',!j);if(j){const h=`${d.joins.indexOf(j)+1} of ${d.joins.length}: ${j.name}`;put(q('.mt-lname'),h);q('.mt-lname').title=h}
   if(!d.length||none)return;if(!W){W=$pic.clientWidth;H=$pic.clientHeight}if(!W)return;if(wide)P=0;bound();soon()},
  // '' nothing sounds, 'wait' it is asked for, 'play'
  state(s){if(s===state)return;state=s;box.classList.toggle('mt-on',s==='play');box.classList.toggle('mt-wait',s==='wait');place()},
  opened(){if(!W||W!==$pic.clientWidth||H!==$pic.clientHeight){W=$pic.clientWidth;H=$pic.clientHeight}if(D&&W){if(wide)P=0;bound();soon()}},resetLoop(){LOOP=null;soon()}}};
})();
