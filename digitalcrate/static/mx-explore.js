// Explore, for every pattern kind: up to three other ideas for a track's pattern (mx-ideas.js, pure), heard in the mix beside yours.
// An idea is never put in the mixer. It is a view of the track (view()): the track itself, live, with the idea's own steps,
// strengths and length laid over it, and only the clock looks through it (heard(), asked for each step by osTick, rackTick,
// skipTick and vcTick). So a save, a snapshot, an export, a bounce, undo, the history and the ratings see yours until Keep this.
//
// Switching while it plays: every pattern counts its steps from the mix's own bar 1, whatever its length, so an idea of four bars in
// place of a loop of two is at the bar it would be at had it played from the start, as it will be once kept. A switch is written down for the
// next bar line that nothing has been scheduled past yet (cue()). A held sound is handed over there: the old one is let go and
// the new pattern's note that would be sounding comes in (turn(), in osTick). A slicer whose layers are made a pass at a time
// (sung, or with varied chops) switches where its next pass starts.
//
// On a vocal one-shot the panel has a second side, Shorter cuts (mx-cuts.js): the same names, More and Keep, over the sample's words. A one-shot's
// ideas hear of the voices around it (mx-behind.js) when those have been listened to; nothing waits for them.
//
// A Vocal Chopper's ideas are for whole words (mx-words.js) and against what the other tracks hold: asked for as its panel opens.
//
// KINDS: the kinds with an Explore button.
(window.MASHUP=window.MASHUP||{}).explore=function({cuts,behind,words,chops,shotAudio,refreshShot,MX,AC,role,isRk,isSk,has,barLen,slotNow,ideas,hpush,save,markSave,draw,refits,play,apply,rkChanged,skChanged,skSel,skOrder,skEmpty,perPass,checkpoint,shut,label}){
 const skRes=b=>isSk(b)?b.res||16:16;  // (steps a bar)
 const KINDS=new Set(['shot','rack','slice','chop','schop']),LOUD=5;  // LOUD: dB that Turn it up adds
 const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b),copy=x=>x===undefined?x:JSON.parse(JSON.stringify(x)),turned=(x,n)=>(x%n+n)%n;
 const kindOf=p=>!has(p)?null:isRk(p)?'rack':isSk(p)?(p.from==='vocals'?'chop':'slice'):Array.isArray(p.lines)?'schop':p.sample?'shot':null;
 const saved=id=>copy(slotNow(id,MX.slots[id]));  // the track as a save has it: what an idea is made from
 // what an idea is made from and may change: when any of it changes under an open panel, the ideas are of another pattern
 const PART=['sample','track','trim','warp','off','hold','lock','n','every','loopA','steps','vel','handVel','gate','shotCond','pr','from','seq','res','acc','cond','nst','pitch','chops','words','wnote','wvel','cmode','tune','lead','taps','lines','song','braces','cutby','bar8','lay','way','sbpm','trans','ct','coff','pm','fill','vary','drift','shotSwing','shotTime','shotDynamics'],PAD=['sample','kind','mute','steps','vel','flam','pins','cond'];
 const only=(o,l)=>Object.fromEntries(l.filter(k=>o[k]!==undefined).map(k=>[k,o[k]]));
 const partOf=s=>[only(s,PART),s.pads&&s.pads.map(x=>only(x,PAD)),s.loops&&s.loops.map(l=>[l.track,l.bar0,l.bounce,l.order])];
 const keyOf=(id,s=saved(id))=>JSON.stringify([MX.bpm,MX.key,MX.snapSel,role(id),partOf(s)]);

 // ---------- an idea laid over the track
 const CACHE=new Set(['_vv','_rv','_fr','_vp','_vml','_lp']);  // (what a pattern's passes are worked out into: its own, not the track's)
 const over=(o,put)=>new Proxy(o,{get:(t,k)=>k in put?put[k]:t[k],has:(t,k)=>k in put?put[k]!==undefined:k in t,set:(t,k,v)=>{(k in put||CACHE.has(k)?put:t)[k]=v;return true}});
 const diff=(a,b,skip)=>[...new Set([...Object.keys(a),...Object.keys(b)])].filter(k=>k!==skip&&!same(a[k],b[k]));
 // what of the saved track a becomes b: {top: {field: value}, pads: [{field: value}, ...]}, the pads that change nothing null
 function change(a,b){const top={},pads=a.pads&&a.pads.map((x,j)=>{const y=b.pads[j],l=diff(x,y);return l.length?Object.fromEntries(l.map(k=>[k,copy(y[k])])):null});diff(a,b,'pads').forEach(k=>top[k]=copy(b[k]));return {top,pads:pads&&pads.some(Boolean)?pads:null}}
 // extra: renders of its own that the change needs (a cut of a warped sound)
 function view(p,c,extra){const put={...copy(c.top),...extra};CACHE.forEach(k=>put[k]=null);Object.entries(c.top).forEach(([k,v])=>{if(v===undefined)put[k]=undefined});if(c.pads)put.pads=p.pads.map((x,j)=>{const y=c.pads[j];return y?over(x,{...y}):x});return over(p,put)}
 function write(p,c){const set=(o,l)=>Object.entries(l).forEach(([k,v])=>{if(v===undefined)delete o[k];else o[k]=copy(v)});set(p,c.top);if(c.pads)c.pads.forEach((y,j)=>{if(y)set(p.pads[j],y)})}

 // the track with nothing to play: its sound rings out, its settings stay
 const silent=b=>Array.isArray(b.lines)?{top:{taps:[]},pads:null}:b.pads?{top:{},pads:b.pads.map(()=>({steps:[]}))}:{top:b.loops?{seq:(b.seq||[]).map(()=>-1)}:{steps:[]},pads:null};

 // ---------- the clock: RUN {id: {p: the track, t0, cues: [{bar, view}]}}, from which bar on what is heard. view null: yours
 const RUN=new Map();
 // that of a track, or null when it plays its own. Another start of the clock: what was asked for last, from the top
 function run(id,p){const R=RUN.get(id);if(!R)return null;if(R.p!==p||MX.slots[id]!==p){RUN.delete(id);return null}
  if(R.t0!==MX.t0){R.t0=MX.t0;R.cues=[{bar:-1e9,view:R.cues[R.cues.length-1].view}]}
  return R}
 const at=(R,bar)=>{let c=R.cues[0];for(const x of R.cues)if(x.bar<=bar)c=x;return c.view};
 // the pattern that track plays at step k (res of them a bar)
 function heard(id,p,k,res=16){if(!RUN.size)return p;const R=run(id,p);return R&&at(R,Math.floor(k/res))||p}
 const now=()=>Math.floor((AC.currentTime-MX.t0)/barLen());
 function cue(id,p,v){let R=run(id,p);if(!R){if(!v)return;RUN.set(id,R={p,t0:MX.t0,cues:[{bar:-1e9,view:null}]})}
  if(!MX.on){if(v)R.cues=[{bar:-1e9,view:v}];else RUN.delete(id);return}
  const bar=barLen(),res=isSk(p)?p.res||16:16;let n=Math.ceil((AC.currentTime+(p.words?.5:.3)+bar/res-MX.t0)/bar);if(isSk(p)&&p.from!=='vocals'&&perPass(p))n=Math.ceil(n/(p.n||1))*(p.n||1);
  const t=now();R.cues=R.cues.filter((c,i)=>c.bar<n&&!(R.cues[i+1]&&R.cues[i+1].bar<=t));if(at(R,n)!==v)R.cues.push({bar:n,view:v})}
 // what a track just put in the mixer plays from its first bar on (c: a change to it, null: as it is)
 function lay(id,c,extra){const p=MX.slots[id];if(p&&c)RUN.set(id,{p,t0:MX.t0,cues:[{bar:-1e9,view:view(p,c,extra)}]});else RUN.delete(id)}
 // each tick of the clock: what is over is let go, the names follow
 function tick(){RUN.forEach((R,id)=>{if(!run(id,R.p))return;const t=now();if(R.cues.every(c=>!c.view||c.bar<t&&R.cues.some(x=>x.bar>c.bar&&x.bar<t)))RUN.delete(id)});lit()}
 // a held sound at step k, a line where the pattern changes: the sound of the old one stops, and the note of the new one that would be
 // sounding by now comes in. sounds(q, pass, s): whether q plays its step s in that pass; end: osHoldEnd. -> {s, left: steps left of it}, or null
 const HELD=new WeakMap();
 function held(p,v){const l=(HELD.get(p._c)||[]).slice(-40);l.push(v);HELD.set(p._c,l);return v}
 function turn(id,p,k,when,sounds,end){if(k%16||!RUN.size)return null;const R=run(id,p),bar=k/16;if(!R||!R.cues.some(c=>c.bar===bar))return null;
  (HELD.get(p._c)||[]).forEach(v=>{try{v.release(when)}catch(e){}});HELD.delete(p._c);
  const q=at(R,bar)||p,cyc=16*(q.n||1);if(q.steps.includes(turned(k,cyc))&&sounds(q,Math.floor(k/cyc),turned(k,cyc)))return null;
  for(let j=k-1;j>=Math.max(0,k-2*cyc);j--){const pass=Math.floor(j/cyc),s=j%cyc;if(!q.steps.includes(s)||!sounds(q,pass,s))continue;const left=pass*cyc+(end(q,pass,s,cyc)??cyc)-k;return left>0?{s,left}:null}
  return null}
 // a track turned up while it is compared (apply())
 const lift=(id,p)=>T&&T.loud&&T.id===id&&T.p===p?over(p,{db:(p.db||0)+LOUD}):p;

 // ---------- the panel. T {id, p, kind, base: the track as saved, key, pins, bar: -1 or the one bar that may change, pages:
 // [{seed, ideas, why}], side: 'pattern' or 'cuts' (other: the side not shown), at: the page, sel: 0 yours, else its idea, started: it started the mix, loud, end: no more ideas and why}
 let T=null;
 const page=()=>T.pages[T.at],idea=()=>T.sel?page().ideas[T.sel-1]:null,viewOf=x=>x?x.view||(x.view=view(T.p,x.change||(x.change=change(T.base,x.part)),x.extra)):null;
 // how much the others sing or play at each step of 16 bars (0 to 1): an answer goes where they leave room
 const LOUDS=new WeakMap();
 function levels(b,n){let l=LOUDS.get(b);if(l&&l.length===n)return l;const d=b.getChannelData(0),w=d.length/n;l=Array.from({length:n},(_,i)=>{let s=0,c=0;for(let k=Math.floor(i*w);k<(i+1)*w;k+=16){s+=d[k]*d[k];c++}return Math.sqrt(s/Math.max(1,c))});const m=Math.max(...l,1e-6);l=l.map(x=>x/m);LOUDS.set(b,l);return l}
 function busy(id){const out=new Array(256).fill(0),solo=MX.order.some(s=>MX.slots[s]&&MX.slots[s].solo);
  MX.order.forEach(o=>{const p=MX.slots[o],r=role(o);if(o===id||!has(p)||p.mute||solo&&!p.solo||isRk(p)||isSk(p)||['drums','tops','bass'].includes(r))return;
   if(p.sample){const n=16*(p.n||1);out.forEach((x,k)=>{if((p.steps||[]).some(s=>k%n===s||k%n===s+1))out[k]=1})}
   else if(p.buf){const n=Math.max(1,Math.round(p.buf.duration/barLen()*16)),l=levels(p.buf,n);out.forEach((x,k)=>out[k]=Math.max(x,l[k%n]))}});return out}
 function sounds(p){return !isSk(p)?undefined:p.loops.map(l=>{const e=skEmpty(p,l),o=skOrder(p,l);return e&&e.map((_,s)=>!e[o?o[s]:s])})}
 // the ideas for a track saved as b. o: the panel's own limits (range, pins)
 function find(id,b,seed,avoid,o){try{return {seed,...ideas(b,{seed,bpm:MX.bpm,avoid,busy:busy(id),sounds:sounds(MX.slots[id]),muted:false,...voices(id,b),...(kindOf(b)==='chop'&&words?words.ideas(id,MX.slots[id]):{}),...(kindOf(b)==='schop'&&chops?{chops:chops.known(MX.slots[id])}:{}),...o})}}catch(e){console.error('Explore',e);return {seed,ideas:[],why:'Something went wrong while looking for ideas.'}}}
 // a one-shot's: the voices it could answer, as far as they have been listened to
 const answers=(id,b)=>kindOf(b)==='shot'&&!b.hold&&['oneshot','vox'].includes(role(id)),voices=(id,b)=>answers(id,b)?{voices:behind.now(id),...behind.sound(MX.slots[id])}:{};
 // whether a track has words to cut: a vocal of the library's on a one-shot
 const sings=(id,b)=>kindOf(b)==='shot'&&!String(b.sample).startsWith('stem:')&&(role(id)==='vox'||b.cat==='Vocals');
 const look=(seed,avoid)=>T.side==='cuts'?{seed,...(cuts.known(T.base.sample)?cuts.of(T.base,cuts.known(T.base.sample),{seed,avoid}):{ideas:[],why:'Looking for its words…'})}:find(T.id,T.base,seed,avoid,{range:T.bar<0?undefined:[T.bar*skRes(T.base),(T.bar+1)*skRes(T.base)],pins:[...T.pins]});
 const shown=n=>T.pages.slice(0,n).flatMap(x=>x.ideas.map(i=>i.part));
 const can=(id,p=MX.slots[id])=>KINDS.has(kindOf(p));
 function open(id){if(T){const was=T.id;close();if(was===id)return}
  const p=MX.slots[id];if(!can(id,p))return;shut(id);const base=saved(id);T={id,p,kind:kindOf(p),base,key:keyOf(id,base),pins:new Set([...skSel(id)].map(String)),bar:-1,side:'pattern',other:null,pages:[],at:0,sel:0,started:false,loud:false,end:''};T.pages=[look(1,[])];draw();lit();focus();
  const t=T,late=answers(id,base)&&behind.ask(id);if(late)late.then(v=>{if(T===t&&v.length)joined()});
  if(T.kind==='chop'&&base.words&&words&&!words.known(id))words.ask(id).then(()=>{if(T===t&&!T.at&&!T.sel&&T.pages.length===1){T.pages=[look(1,[])];draw();lit()}})}
 // the voices are known now: an idea that answers them takes the last name's place, unless you are past choosing among these
 function joined(){if(T.side!=='pattern'||T.at||T.sel||T.pages.length>1)return;const was=T.pages[0].ideas,now=look(1,[]),id=x=>x.id,has_=l=>new Set(l.map(id)),a=has_(now.ideas),b=has_(was);
  T.pages=[{...now,ideas:[...was.filter(x=>a.has(x.id)),...now.ideas.filter(x=>!b.has(x.id))]}];draw();lit()}
 // the other side: the pattern's ideas, or shorter cuts of the sample
 function flip(){const {pages,at,end}=T,o=T.other;T.side=T.side==='cuts'?'pattern':'cuts';T.other={pages,at,end};Object.assign(T,o||{pages:[],at:0,end:''});T.sel=0;if(!T.pages.length)T.pages=[look(1,[])];sound();
  const t=T,s=T.base.sample;if(T.side==='cuts'&&!cuts.known(s))cuts.words(s).then(()=>{if(T===t&&T.side==='cuts'){T.pages=[look(1,[])];draw();lit()}},e=>{if(T===t&&T.side==='cuts'){T.pages=[{seed:1,ideas:[],why:`Its words could not be looked for: ${e.message}`}];draw()}})}
 // what is chosen is heard, from the next bar on; a cut that needs a render of its own when that has come
 function sound(){const t=T,x=idea();if(x&&x.move==='cut'&&x.extra===undefined){if(!x.wait)x.wait=prepare(x.part,t.p).then(e=>{x.extra=e||null},e=>{toast(`This cut could not be made ready: ${e.message}`);if(T===t&&idea()===x)T.sel=0}).then(()=>{x.wait=null;if(T===t&&(!T.sel||idea()===x))sound()});if(!plain(x.part)){draw();lit();return}x.extra=null}
  if(x&&T.kind==='schop')chops.ready(T.id,x.part.taps);
  cue(T.id,T.p,viewOf(x));draw();lit()}
 const plain=b=>!b.warp&&!(b.pr||[]).length,prepare=(b,p)=>plain(b)?Promise.resolve(null):shotAudio(b,p.buf);
 // the pattern under the panel changed (an edit, undo, another snapshot, tempo or key, the track gone): its ideas are of another one
 function check(){if(!T)return true;if(MX.slots[T.id]===T.p&&T.key===keyOf(T.id))return true;const t=T;T=null;if(MX.slots[t.id]===t.p){cue(t.id,t.p,null);if(t.loud)apply(t.id)}else RUN.delete(t.id);toast('The pattern changed, so its ideas were closed.');return false}
 function close(){const t=T;if(!t)return;T=null;if(t.started&&MX.on)play(false);cue(t.id,t.p,null);if(t.loud)apply(t.id);draw()}
 // one of the names: 0 yours, 1 to 3 the ideas. start: from silence too
 function choose(n,start){if(!check()){draw();return}if(n<0||n>page().ideas.length)return;if(start&&!MX.on&&T.kind==='shot'&&!T.p.buf){toast('Wait for the sample to load before comparing.');return}
  T.sel=n;sound();if(start&&!MX.on){T.started=true;play(true);draw();lit()}}
 // other ideas in the panel's place: where one was chosen, the first of them
 function turnTo(n,stay){const was=T.sel;T.at=n;T.sel=was?Math.min(stay?was:1,page().ideas.length):0;sound()}
 function more(){if(!check()){draw();return}if(T.at<T.pages.length-1){turnTo(T.at+1);return}
  const p=look(page().seed+1,shown(T.pages.length));if(!p.ideas.length){T.end=p.why||'That is all that sounds different enough here.';draw();return}T.pages.push(p);turnTo(T.at+1)}
 // pins, or which bars: the same page again within them
 function again(){if(!check()){draw();return}T.pages.length=T.at+1;T.end='';T.pages[T.at]=look(page().seed,shown(T.at));turnTo(T.at,true)}
 function keep(){if(!check()){draw();return}const x=idea();if(!x)return;const {id,p,base,loud}=T,v=viewOf(x),c=x.change,R=run(id,p),back=change(x.part,base);T=null;
  // what is heard goes on to the next bar line, and from there the track's own, which is the idea now
  if(MX.on&&!(R&&at(R,now())===v&&at(R,1e9)===v)){const yours=view(p,back),was=R?R.cues.map(q=>({bar:q.bar,view:q.view||yours})):[{bar:-1e9,view:yours}],end=was.filter(q=>q.bar<=now());RUN.set(id,{p,t0:MX.t0,cues:end.length?end:was.slice(0,1)});cue(id,p,null)}else RUN.delete(id);
  checkpoint();settle(id,c);checkpoint();if(loud)apply(id)}
 // a change written into the track in the mixer, as an edit of its kind is
 function settle(id,c){const p=MX.slots[id],kind=kindOf(p);if(kind==='shot')hpush(id);write(p,c);if(MX.skSel&&MX.skSel.id===id)MX.skSel=null;if(MX.pr&&MX.pr.id===id)MX.pr=null;
  if(kind==='rack')rkChanged(id);else if(kind==='shot'){hpush(id);save();markSave();draw();if('trim' in c.top)refreshShot(id);refits()}else if(kind==='schop'){chops.done(id);draw()}else skChanged(id)}

 // ---------- drawn in the track's row, under its own pattern (which is always yours); its button is beside the track's editors
 const button=id=>can(id)?`<button type="button" class="tbtn${T&&T.id===id?' on':''}" data-xopen="${id}" aria-expanded="${!!T&&T.id===id}" title="hear other ideas for this pattern beside yours; nothing changes until you keep one">Explore</button>`:'';
 // one part's lit steps by lane: Map 'lane:s' -> how it plays, as text
 function cells(k,b){const m=new Map(),v=(o,s)=>String((o.vel||{})[s]??1);if(k==='shot')(b.steps||[]).forEach(s=>m.set('0:'+s,v(b,s)+'/'+((b.gate||{})[s]||1)));else if(k==='rack')b.pads.forEach((x,j)=>(x.steps||[]).forEach(s=>m.set(j+':'+s,v(x,s))));
  else if(k==='schop'){const end=16*(b.n||2),T=(b.taps||[]).filter(t=>t.s<end).sort((x,y)=>x.s-y.s);T.forEach((t,i)=>{for(let s=t.s;s<Math.min(t.s+t.len,i+1<T.length?T[i+1].s:end);s++)m.set(t.j+':'+s,s===t.s?['n',t.d||'',t.v||''].join():'')})}
  else (b.seq||[]).forEach((j,s)=>{if(j>=0)m.set(j+':'+s,k==='chop'&&(s===0||b.seq[s-1]!==j||(b.nst||[])[s])?['n',(b.wnote||[])[s]??'',(b.wvel||[])[s]??''].join():'')});return m}
 function lanes(k,b){return k==='shot'?['']:k==='rack'?b.pads.map((x,j)=>x.label||x.kind||'Pad '+(j+1)):k==='chop'?(b.chops||[]).map((_,j)=>'Chop '+(j+1)):k==='schop'?[...'1234QWERASDFZXCV'].map(x=>'Chop '+x):b.loops.map(l=>l.title||'Layer')}
 // the sample's words along it, the piece that is heard lit
 function wordsHTML(){const W=cuts.known(T.base.sample);if(!W||!W.words.length)return'';const x=idea(),[a,b]=T.base.trim||[0,1],[c,d]=x?x.part.trim:[a,b],pc=v=>(100*v).toFixed(2)+'%';
  return `<div class="mxx-words"><u style="left:${pc(c)};width:${pc(d-c)}"></u>${W.words.map((w,i)=>{const m=(w.a+w.b)/2,to=Math.min(w.tail,(W.words[i+1]||{a:1}).a);return `<i class="${m>=c&&m<=d?'on':''}${w.held>=cuts.HELD?' held':''}" style="left:${pc(w.a)};width:${pc(Math.max(.004,to-w.a))}">${esc(w.text||'')}</i>`}).join('')}</div>`}
 function gridHTML(){if(T.side==='cuts')return wordsHTML();const {base:b,kind:k}=T,x=idea(),to=x?x.part:b,res=skRes(b),n0=b.n||1,n=to.n||1,cyc=n0*res,was=cells(k,b),is=cells(k,to),names=lanes(k,b),wrap=k==='shot'?4:16,rows=[];
  const some=names.map((_,j)=>j).filter(j=>k==='shot'||[...was.keys(),...is.keys()].some(q=>q.startsWith(j+':')));
  for(let from=0;from<n;from+=wrap){const to_=Math.min(n,from+wrap);
   rows.push(`<div class="mxx-bars">${k==='shot'?'':'<b></b>'}${Array.from({length:to_-from},(_,i)=>`<span>${from+i+1}</span>`).join('')}</div>`);
   some.forEach(j=>{let h='';for(let s=from*res;s<to_*res;s++){const s0=s%cyc,a=was.get(j+':'+s0),c=is.get(j+':'+s),pin=T.pins.has(String(s0))&&k!=='rack'||T.pins.has(j+':'+s0),bar=Math.floor(s/res),off=T.bar>=0&&Math.floor(s0/res)!==T.bar;
     const how=!x||a===c?(c==null?'':'on'):a==null?'on in':c==null?'out':'on lev',say={'':'rest','on':'plays','on in':'new','out':'left out','on lev':'plays, changed'}[how],soft=c&&parseFloat(c)<.75;
     h+=`<i class="${how}${soft?' soft':''}${pin?' pin':''}${off?' off':''}${s%res===0?' bar':s%(res/4)===0?' beat':''}" data-xs="${k==='rack'?j+':'+s0:s0}" data-xat="${j}:${s}" title="bar ${bar+1}, step ${s%res+1}: ${say}${pin?' · stays as it is (click to let it change)':' · click: it stays as it is'}"></i>`}
    rows.push(`<div class="mxx-row">${k==='shot'?'':`<b title="${esc(names[j])}">${esc(names[j])}</b>`}<div>${h}</div></div>`)})}
  return `<div class="mxx-grid${n*res>64?' thin':''}" style="--per:${Math.min(n,wrap)*res};--last:${n>wrap&&n%wrap?n%wrap:Math.min(n,wrap)}">${rows.join('')}</div>`}
 const PANELS=[];  // (another panel drawn in the same place: mx-vary.js)
 const html=id=>panel(id)+PANELS.map(f=>f(id)).join('');
 function panel(id){if(!T||T.id!==id)return'';const P=page(),x=idea(),n=T.base.n||1,b=(k,l,o='')=>`<button type="button" data-x="${k}" data-xk="${id}:${k}" ${o}>${l}</button>`,none=!P.ideas.length;
  const say=none?P.why:x?x.say+(x.hand?` It is ${x.hand}.`:''):`This is yours, as it is. Click a name to hear ${T.side==='cuts'?'a piece of it':'an idea'} in its place.`,tail=T.end||(!none&&P.ideas.length<3?P.why:'');
  return `<section class="mxx" data-mxx="${id}" data-xk="${id}:panel" tabindex="-1" aria-label="Explore ${esc(label(id))}">
   <div class="mxx-top"><div class="mxx-names" role="group" aria-label="Yours and the ideas">${['Yours',...P.ideas.map(i=>i.name)].map((m,i)=>b('n'+i,`<i></i>${esc(m)}`,`class="mxx-name" aria-pressed="${T.sel===i}"`)).join('')}</div><span class="mxx-sp"></span>${b('keep','Keep this',`class="mxx-keep" ${x?'':'disabled'} title="it becomes the track’s pattern, one step to undo (Return)"`)}${b('close','×','class="mxx-close" aria-label="Close" title="close, and change nothing (Escape)"')}</div>
   <p aria-live="polite">${esc(say||'')}</p>${gridHTML()}
   <div class="mxx-end">${b('more','More ideas',T.end&&T.at===T.pages.length-1||none&&!T.at?'disabled':'').replace('More ideas',T.side==='cuts'?'More cuts':'More ideas')}${T.at?b('back',T.side==='cuts'?'Earlier cuts':'Earlier ideas'):''}${sings(id,T.base)?b('side',T.side==='cuts'?'Ideas for the pattern':'Shorter cuts',`title="${T.side==='cuts'?'other patterns for the whole sample':'pieces of the same phrase, one to four words, in the same pattern'}"`):''}${n>1&&T.side!=='cuts'?`<select data-x="bar" data-xk="${id}:bar" aria-label="Which bars may change"><option value="-1">All bars</option>${Array.from({length:n},(_,i)=>`<option value="${i}" ${T.bar===i?'selected':''}>Bar ${i+1}</option>`).join('')}</select>`:''}<span class="sub">${esc(tail)}</span><span class="mxx-sp"></span>${b('loud','Turn it up',`aria-pressed="${T.loud}" title="this track ${LOUD} dB louder while you compare, yours and the ideas alike; never kept"`)}</div></section>`}
 // which name is heard, and which waits for its bar line; the line over the grid
 const el=()=>T&&document.querySelector(`[data-mxx="${CSS.escape(T.id)}"]`);
 const nameOf=v=>v?page().ideas.findIndex(i=>i.view===v)+1||-1:0;
 function lit(){const e=el();if(!e)return;const R=MX.on&&run(T.id,T.p),h=!MX.on?-1:R?nameOf(at(R,now())):0,w=!MX.on?-1:idea()&&idea().wait?T.sel:R?nameOf(at(R,1e9)):0;
  e.querySelectorAll('.mxx-name').forEach((b,i)=>{b.classList.toggle('heard',i===h);b.classList.toggle('next',i===w&&w!==h)})}
 let lamp=[];
 function frame(){const e=el();if(!e)return;const x=idea(),q=x?x.part:T.base,res=skRes(q),k=MX.on?Math.floor((AC.currentTime-MX.t0)/barLen()*res):-1,s=k<0?-1:turned(k,(q.n||1)*res);if(e._s===s)return;e._s=s;lamp.forEach(i=>i.classList.remove('now'));lamp=s<0?[]:[...e.querySelectorAll(`[data-xat$=":${s}"]`)];lamp.forEach(i=>i.classList.add('now'))}
 function focus(){const e=el();if(e)e.focus({preventScroll:true})}
 const DO={keep,close,more,side:flip,back:()=>{T.end='';turnTo(T.at-1)},loud:()=>{T.loud=!T.loud;apply(T.id);draw()}};
 document.addEventListener('click',e=>{if(!e.target.closest)return;const o=e.target.closest('[data-xopen]');if(o){open(o.dataset.xopen);return}
  if(!T||!e.target.closest('.mxx'))return;const c=e.target.closest('[data-xs]'),b=e.target.closest('button[data-x]');
  if(c){const s=c.dataset.xs;T.pins.has(s)?T.pins.delete(s):T.pins.add(s);again()}
  else if(b){const k=b.dataset.x;if(k[0]==='n'&&k.length===2)choose(+k[1],true);else DO[k]()}
  if(e.detail&&!e.target.closest('select'))focus()});  // (the keys are the panel's after a click; a button reached by Tab keeps them)
 document.addEventListener('change',e=>{if(T&&e.target.dataset&&e.target.dataset.x==='bar'&&e.target.closest('.mxx')){T.bar=+e.target.value;again()}});
 // only while the focus is in the panel. Space is the mix's own, as everywhere in Mashup
 document.addEventListener('keydown',e=>{if(!T||!e.target.closest||!e.target.closest('.mxx')||e.metaKey||e.ctrlKey||e.altKey)return;const k=e.key,box=e.target.tagName==='SELECT',btn=e.target.tagName==='BUTTON';
  if(k==='Escape')close();else if(box)return;else if(k==='ArrowLeft')choose(T.sel-1);else if(k==='ArrowRight')choose(T.sel+1);else if(k==='Enter'&&!btn)keep();else return;
  e.preventDefault();e.stopImmediatePropagation()},true);
 return {heard,turn,held,ringing:p=>HELD.get(p._c)||[],lift,tick,frame,check,button,html,open,close,choose,keep,KINDS,kindOf,saved,partOf,change,write,silent,lay,cue:(id,c,extra)=>cue(id,MX.slots[id],c?view(MX.slots[id],c,extra):null),find,settle,prepare,sings,PANELS,drop:()=>{T=null;RUN.clear()},get now(){return T},get run(){return RUN},clock:()=>({t:AC.currentTime,t0:MX.t0,bar:barLen(),now:now()})};
};
