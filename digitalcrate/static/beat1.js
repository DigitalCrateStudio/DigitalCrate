// The Beat 1 panel, one for Mixtape (mixtape.js) and Mashup (mx-beat1.js): where a song's bars start, settled by ear. A passage of
// the song with a click on every beat, the high one on the first; Earlier and Later move the one and the sound goes on from the
// same point. Its look is beat1.css.
//
// BEAT1.panel(h) makes a panel. What it needs of the place it is in, h:
//   into                 the element it is put in
//   song(id)             {title, beat1: {moved, by, sure}, of: beats in a bar}, or null: nothing to settle
//   listen(id, moved)    the passage: {url, secs, beats: [[second, count], ...]}, a promise
//   keep(id, moved, b)   keep it (0 up: moved on by so many beats; null: as it was found), a promise; the undo step is the place's own
//   at(b, w, h)          where a panel w by h goes: [left, top] on the screen, or null: what it belongs to is gone
//   hush()               stop everything else that sounds
//   mine(e)              true: a press there does not close it. closed(b, why): it was closed (why: 'kept', 'outside', '')
//   has(id)              still among the songs gone through
// b is what is open: {id, on: as open() was told, walk, was: its beat1 before, m: how many beats it is moved on now, going: to
// sound, a: what sounds, sounds: the m of it, at: where it stopped}
window.BEAT1=window.BEAT1||(()=>{
const css=document.createElement('link');css.rel='stylesheet';css.href=((document.currentScript&&document.currentScript.src)||'studio/beat1.js').replace(/beat1\.js.*$/,'beat1.css');document.head.append(css);
const pic=d=>`<svg class="b1-i" viewBox="0 0 14 14" width="14" height="14" aria-hidden="true">${d}</svg>`;
const PLAY=pic('<path d="M4.2 2.6v8.8L11.4 7z" fill="currentColor"/>'),STOP=pic('<rect x="3.6" y="3.6" width="6.8" height="6.8" rx=".6" fill="currentColor"/>'),
 CROSS=pic('<path d="M3.6 3.6l6.8 6.8M10.4 3.6l-6.8 6.8" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>');
const turned=(x,n)=>(x%n+n)%n,set=(e,t)=>{if(e.textContent!==t)e.textContent=t};
const typing=t=>!!t&&(t.isContentEditable||/^(TEXTAREA|SELECT)$/.test(t.tagName)||t.tagName==='INPUT'&&!['checkbox','radio','button','range'].includes(t.type));
function panel(h){
 let B=null,clicked=null,space=false;  // clicked: the button the mouse pressed last. It keeps the focus, but the keys are not for it (reached by Tab, they are)
 const t=document.createElement('template');
 t.innerHTML=`<section class="mt-beat" role="dialog" aria-label="Beat 1" tabindex="-1" hidden><div class="mt-bh"><b></b><span class="mt-bw"></span><button data-b1="close" class="mt-ic" title="Close, and change nothing (Escape)" aria-label="Close">${CROSS}</button></div>
 <div class="mt-br"><button data-b1="play" class="mt-play mt-big" title="Play or stop (Space)" aria-label="Play or stop">${PLAY}${STOP}<i class="mt-spin"></i></button><div class="mt-beats" aria-hidden="true"></div></div><div class="mt-bl"><p></p><button data-b1="found" class="mt-quiet">Back to what was found</button></div>
 <div class="mt-ba"><button data-b1="-1" class="mt-btn" title="Beat 1 is a beat earlier (Left)">Earlier</button><button data-b1="1" class="mt-btn" title="Beat 1 is a beat later (Right)">Later</button><span class="mt-sp"></span><button data-b1="skip" class="mt-quiet" title="Leave this one for now">Skip</button><button data-b1="right" class="sh-pri" title="Keep it like this (Return)">That’s right</button></div></section>`;
 const el=t.content.firstElementChild,q=s=>el.querySelector(s),b1=k=>q(`[data-b1="${k}"]`);h.into.append(el);
 // on: for the place's own use (what it was opened from). walk: {ids, i} through several songs
 function open(id,on='',walk=null){close('next');const s=h.song(id);if(!s||!s.beat1)return false;B={id,on,walk,title:s.title,was:s.beat1,m:s.beat1.moved||0,of:s.of||4,going:true,at:0,n:0,files:new Map(),lit:-1};
  el.hidden=false;draw();place();if(!B)return false;el.focus({preventScroll:true});h.hush();B.going=true;hear();return true}
 function close(why=''){const b=B;if(!b)return;quiet();B=null;el.hidden=true;b.files.forEach(p=>p.then(f=>URL.revokeObjectURL(f.u)).catch(()=>{}));if(h.closed)h.closed(b,why)}
 function place(){if(!B)return;const at=h.at(B,el.offsetWidth,el.offsetHeight);if(!at){close();return}el.style.left=at[0]+'px';el.style.top=at[1]+'px'}
 // the same passage with the clicks as they are for m; fetched once each while the panel is open
 function file(b,m){let p=b.files.get(m);if(p)return p;p=(async()=>{const r=await h.listen(b.id,m),f=await fetch(r.url).catch(()=>null);if(!f||!f.ok)throw new Error('The audio did not arrive.');return {m,u:URL.createObjectURL(await f.blob()),secs:r.secs,beats:r.beats}})();b.files.set(m,p);p.catch(()=>b.files.delete(m));return p}
 async function hear(){const b=B,n=++b.n;b.bad='';draw();
  try{const f=await file(b,b.m);if(!b.f)b.f=f;if(B!==b)return;draw();place();if(n!==b.n||!b.going)return;const a=new Audio(f.u);a.loop=true;await new Promise((ok,no)=>{a.onloadedmetadata=ok;a.onerror=()=>no(new Error('This audio could not be played.'))});if(n!==b.n||!b.going)return;
   a.currentTime=(b.a?b.a.currentTime:b.at)%f.secs;await a.play();if(n!==b.n||!b.going){a.pause();return}if(b.a){a.currentTime=b.a.currentTime%f.secs;b.a.pause()}b.a=a;b.sounds=b.m;draw();tick();
   for(let d=1;d<b.of;d++)if(B===b&&b.going)await file(b,turned(b.m+d,b.of)).catch(()=>{})}  // (the others too, so that moving it is heard at once)
  catch(e){if(B===b&&n===b.n){quiet();b.bad=e.name==='NotAllowedError'?'It is ready: press play.':e.message;draw()}}}
 function quiet(){const b=B;if(!b||!b.going&&!b.a)return;b.n++;b.going=false;if(b.a){b.at=b.a.currentTime;b.a.pause();b.a=null}draw()}
 function play(){if(B.going){quiet();return}h.hush();B.going=true;hear()}
 function move(d){B.m=turned(B.m+d,B.of);draw();if(B.going)hear()}
 const count=()=>{if(B)set(q('.mt-bw'),B.walk?`${B.walk.i+1} of ${B.walk.ids.length}`:'')};
 function draw(){const b=B;if(!b)return;set(q('.mt-bh b'),`Beat 1 of “${b.title}”`);count();set(q('p'),b.bad||'The high click should land on one.');
  el.classList.toggle('mt-err',!!b.bad);el.classList.toggle('mt-on',!!b.a);el.classList.toggle('mt-wait',b.going&&!b.a);b1('found').hidden=!(b.was.by==='you'&&b.was.moved);b1('skip').hidden=!b.walk;b1('right').disabled=!!b.busy;
  // (which beat is the one is known without asking: it only moves along)
  const x=b.f?b.f.beats.map(([,n])=>{const x=turned(n-1-(b.m-b.f.m),b.of)+1;return `<i class="${x===1?'mt-one':''}">${x===1?'1':''}</i>`}).join(''):'',box=q('.mt-beats');if(box.was!==x){box.was=x;box.innerHTML=x}b.lit=-1;light()}
 function light(){const b=B;if(!b||!b.f)return;const t=b.a?b.a.currentTime:-1;let k=-1;while(k<b.f.beats.length-1&&b.f.beats[k+1][0]<=t+.01)k++;if(k===b.lit)return;b.lit=k;[...q('.mt-beats').children].forEach((e,i)=>e.classList.toggle('mt-hit',i===k))}
 function tick(){const b=B;if(!b||!b.a)return;light();cancelAnimationFrame(b.raf);b.raf=requestAnimationFrame(tick)}
 async function keep(moved){const b=B,w=b.was;if(b.busy)return;if(moved!=null&&w.by==='you'&&w.moved===moved){next();return}b.busy=true;draw();
  try{await h.keep(b.id,moved,b);if(B===b)next()}
  catch(e){if(B===b){b.busy=false;b.bad=`Not kept. ${e.message}`;draw()}else toast(`Not kept. ${e.message}`)}}
 function next(){const w=B.walk;close('kept');if(!w)return;for(let i=w.i+1;i<w.ids.length;i++)if(h.has(w.ids[i])){open(w.ids[i],'',{ids:w.ids,i});return}}
 el.addEventListener('click',e=>{const b=e.target.closest('[data-b1]');if(!b||b.disabled||!B)return;const k=b.dataset.b1;if(k==='close')close();else if(k==='play')play();else if(k==='found')keep(null);else if(k==='skip')next();else if(k==='right')keep(B.m);else move(+k)});
 document.addEventListener('pointerdown',e=>{clicked=e.target.closest&&e.target.closest('button');if(B&&!el.contains(e.target)&&!(h.mine&&h.mine(e)))close('outside')},true);
 window.addEventListener('resize',place);
 // the panel has the keys while it is open. True: this one was for it (a button in it reached by Tab is pressed as any other)
 function key(e){if(!B||typing(e.target))return false;const k=e.key.toLowerCase(),t=e.target,tab=t.tagName==='BUTTON'&&el.contains(t)&&t!==clicked;if(e.metaKey||e.ctrlKey){close();return false}
  if(k==='tab'){clicked=null;return true}if(tab&&(k==='enter'||k===' '))return true;e.preventDefault();e.stopImmediatePropagation();if(k===' ')space=true;if(e.repeat)return true;
  ({' ':play,arrowleft:()=>move(-1),arrowright:()=>move(1),enter:()=>keep(B.m),escape:()=>close()}[k]||(()=>{}))();return true}
 window.addEventListener('keyup',e=>{if(e.key!==' '||!space)return;space=false;e.preventDefault();e.stopImmediatePropagation()},true);  // (a focused button would act on the release)
 return {open,close,place,quiet,key,count,get now(){return B}}}
return {panel};
})();
