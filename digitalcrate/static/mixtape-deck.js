// The controls of a transition, as on a mixer: the ones its kind has (desk.py), always there under the picture. The transition moves them by
// itself, and they are seen to move as it plays; at rest they stand where they are halfway through it. One that is automated so has a lit dot.
// Moved by hand it stays where it was put, and its dot is grey: its automation is off until it is let again (a double click, its menu, or
// Re-enable for all of them). Moved while Record is on, that becomes its automation. This draws them and says what is done to them; what that
// does to the transition is mixtape.js's. A knob or fader of a MIDI controller does the same as the mouse (midi). And what is played while Record
// is on is put together here (mixPass).
(function(){
const SH=window.SHELL;if(!SH)return;const {mk}=SH,clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const NAME={l:'Low',m:'Mid',h:'High',hp:'High-pass',lp:'Low-pass',x:'Crossfader',echo:'Echo',voice:'Voice',music:'Music',bass:'Bass',drums:'Drums'};
const PARTS=['voice','music','bass','drums'],fader=c=>c==='x'||PARTS.includes(c),what=c=>NAME[c]||NAME[c.slice(1)],side=c=>NAME[c]?'':c[0];
const FULL=130;   // px a knob is dragged from one end to the other
// box: the strip they are in, which has a place for them (.mt-dset). hooks: value(c): where it stands, 0..1; title(side): the name of that song; auto(c): on (it is automated), off (it is, but was moved by hand) or '';
// mine(c): is its automation yours; hold(c), to(c, value), drop(c, keep); restore(c): on again; erase(c): yours is taken away; menu(element, c); latch(): does
// a controller's knob keep it
SH.mixDeck=function(box,hooks){
 let made='',ALL=[],drag=null;const room=box.querySelector('.mt-dset');const held=new Map(),timers=new Map();   // held: {control: where the hand has it}; drag: the one the pointer has
 const one=c=>{const f=fader(c),s=side(c),own=c==='echo'?'':s==='a'?' mt-dka':s==='b'?' mt-dkb':'';return `<div class="${f?'mt-fd':'mt-kn'}${own}" data-dk="${c}" role="slider" tabindex="0" aria-valuemin="0" aria-valuemax="100"><i></i><span>${what(c)}</span></div>`};
 function set(list){const key=list.join();if(key===made)return;[...held.keys()].forEach(c=>let_(c,false));made=key;const at=f=>list.filter(f).map(one).join(''),x=at(fader),a=at(c=>c[0]==='a'||c==='echo'),b=at(c=>c[0]==='b'&&c!=='bass');
  box.hidden=!list.length;box.classList.toggle('mt-dparts',list.includes('voice'));room.innerHTML=`${a?`<div class="mt-dside">${a}</div>`:''}${x?`<div class="mt-dmid">${x}</div>`:''}${b?`<div class="mt-dside">${b}</div>`:''}`;ALL=[...box.querySelectorAll('[data-dk]')]}
 function paint(){if(box.hidden)return;for(const e of ALL){const c=e.dataset.dk,on=held.has(c),v=on?held.get(c):hooks.value(c),r=Math.round(v*1000)/1000,mine=hooks.mine(c),auto=hooks.auto(c),m=auto+mine;if(e.v===r&&e.m===m)continue;e.v=r;e.m=m;
   if(fader(c))e.style.setProperty('--x',r);else e.firstChild.style.setProperty('--r',`${-135+270*(c.endsWith('lp')?1-r:r)}deg`);e.setAttribute('aria-valuenow',Math.round(r*100));e.classList.toggle('mt-mine',mine);e.classList.toggle('mt-auto',auto==='on');e.classList.toggle('mt-over',auto==='off');
   const s=side(c),t=`${what(c)}${s?`, ${hooks.title(s)}`:fader(c)?`: ${hooks.title('a')} at the left, ${hooks.title('b')} at the right`:''}`;if(e.getAttribute('aria-label')!==t){e.setAttribute('aria-label',t)}
   const tip=`${t}. ${auto==='off'?'You moved it, so its automation is off. Double-click: on again':`${auto?mine?'It moves as you recorded it':'The transition moves it':'It stays where it is'}. Drag it ${fader(c)?'sideways':'up or down'} to take over`}`;if(e.title!==tip)e.title=tip}}
 const take=(c,v)=>{held.set(c,v);hooks.hold(c,v)},go=(c,v)=>{v=clamp(v,0,1);held.set(c,v);hooks.to(c,v);paint()};
 function let_(c,keep){if(!held.has(c))return;clearTimeout(timers.get(c));timers.delete(c);const v=held.get(c);held.delete(c);if(drag&&drag.c===c)drag=null;box.classList.toggle('mt-dheld',!!drag);hooks.drop(c,keep,v);paint()}
 box.addEventListener('pointerdown',e=>{const k=e.target.closest('[data-dk]');if(!k||e.button||e.ctrlKey)return;e.preventDefault();k.focus({preventScroll:true});k.setPointerCapture(e.pointerId);const c=k.dataset.dk;let_(c,true);const v=hooks.value(c);drag={c,from:v,x:e.clientX,y:e.clientY,e:k,moved:false};box.classList.add('mt-dheld');take(c,v)});
 box.addEventListener('pointermove',e=>{if(!drag)return;const h=drag,f=fader(h.c),d=f?(e.clientX-h.x)/(h.e.firstChild.clientWidth-22):(h.y-e.clientY)/FULL;if(!h.moved&&Math.abs(f?e.clientX-h.x:e.clientY-h.y)<3)return;h.moved=true;go(h.c,h.from+d*(e.shiftKey?.25:1)*(h.c.endsWith('lp')?-1:1))});
 box.addEventListener('pointerup',()=>{if(drag)let_(drag.c,drag.moved)});box.addEventListener('pointercancel',()=>{if(drag)let_(drag.c,false)});
 box.addEventListener('dblclick',e=>{const k=e.target.closest('[data-dk]');if(k)hooks.restore(k.dataset.dk)});
 box.addEventListener('contextmenu',e=>{const k=e.target.closest('[data-dk]');if(!k)return;e.preventDefault();hooks.menu(k,k.dataset.dk)});
 // a key on the one that has the focus -> was it for it?
 function key(e){const k=e.target.closest&&e.target.closest('[data-dk]');if(!k||!box.contains(k))return false;const c=k.dataset.dk,d={ArrowUp:1,ArrowRight:1,ArrowDown:-1,ArrowLeft:-1}[e.key];if(e.key==='Escape'&&drag){let_(drag.c,false);return true}if(e.key==='Backspace'||e.key==='Delete'){hooks.erase(c);return true}if(!d||e.metaKey||e.ctrlKey)return false;
  const v=held.has(c)?held.get(c):hooks.value(c);take(c,v);go(c,v+d*(e.altKey?.01:.05)*(c.endsWith('lp')?-1:1));let_(c,true);return true}
 // a knob of a controller says only where it is: it has the control in hand until it has said nothing for a moment, or while Record is on until that ends -> is there such a control?
 function midi(c,v){if(!made.split(',').includes(c))return false;if(drag&&drag.c===c)return true;if(!held.has(c))take(c,hooks.value(c));go(c,c.endsWith('lp')?1-v:v);clearTimeout(timers.get(c));if(!hooks.latch())timers.set(c,setTimeout(()=>let_(c,true),400));return true}
 const free=()=>[...held.keys()].forEach(c=>let_(c,true));
 return {set,paint,key,midi,free,held,what,side,fader}};

// What is played along a transition in one go. before: what was moved until then, as it is saved; own(c, u): where a control goes by itself at u, a share of
// the transition. A control goes with the hand from when it is taken hold of until it is let go; before, between and after it does what it did: what
// was played before, or its own. put(c, u, v, anew): v at u; deck(): all of it, as it is to be saved
const EDGE=.0008,NEAR=.008,MOST=1500,FINE=1024;   // EDGE: a step takes this much of it; NEAR: how far a point may be from the line that stands for it (a controller's steps are .008); MOST: points of one control the server takes; FINE: how closely its own way is followed
SH.mixPass=function(before,own){
 const got=new Map(),ways=new Map(),along=SH.mixAlong;
 // the fewest points whose straight lines stay near all of them
 function fewer(p,near){if(p.length<3)return p;const keep=new Set([0,p.length-1]),todo=[[0,p.length-1]];while(todo.length){const [i,j]=todo.pop(),a=p[i],b=p[j];let k=0,m=near;for(let x=i+1;x<j;x++){const y=b[0]>a[0]?a[1]+(b[1]-a[1])*(p[x][0]-a[0])/(b[0]-a[0]):a[1],d=Math.abs(p[x][1]-y);if(d>m){m=d;k=x}}if(k){keep.add(k);todo.push([i,k],[k,j])}}return p.filter((_,i)=>keep.has(i))}
 const way=c=>{if(!ways.has(c))ways.set(c,fewer(Array.from({length:FINE+1},(_,i)=>[i/FINE,own(c,i/FINE)]),.002));return ways.get(c)};
 function whole(c){let m,near=NEAR;do{m=written(c,near);near*=2}while(m.length>MOST&&near<4);return m}
 function written(c,near){const had=before[c],list=Array.isArray(had)?had:had&&had.auto||null,segs=got.get(c),out=[],from=list?list[0][0]-EDGE:2,to=list?list[list.length-1][0]+EDGE:2;
  const old=(p,a,b)=>{if(b-a<2*EDGE)return;out.push([a+EDGE,along(p,a+EDGE)],...p.filter(([u])=>u>a+EDGE&&u<b-EDGE),[b-EDGE,along(p,b-EDGE)])};
  // what it did from a to b; its own way only between two that were played: before the first and after the last it goes on by itself
  const did=(a,b,between)=>{if(between)old(way(c),a,Math.min(b,from));if(list)old(list,Math.max(a,from),Math.min(b,to));if(between&&list)old(way(c),Math.max(a,to),b)};
  did(-1,segs[0][0][0],false);segs.forEach((s,i)=>{const p=fewer(s,near);out.push(...p);const u=p[p.length-1][0],next=segs[i+1];did(u,next?next[0][0]:2,!!next)});
  let at=0;const r=(x,n)=>Math.round(x*n)/n,all=out.map(([u,v])=>[at=Math.max(at,r(clamp(u,0,1),1e5)),r(clamp(v,0,1),1e4)]);return all.length>1?all:[all[0],all[0]]}
 return {put(c,u,v,anew){let l=got.get(c);if(!l)got.set(c,l=[]);if(anew||!l.length){const s=l[l.length-1];if(!s||u>s[s.length-1][0]+EDGE)l.push([[u,v]]);else s.push([u,v]);return}const s=l[l.length-1],p=s[s.length-1];if(u-p[0]<1e-4)p[1]=v;else s.push([u,v])},
  has:c=>got.has(c),names:()=>[...got.keys()],deck(){const d={...before};got.forEach((_,c)=>{d[c]=whole(c)});return d}}};
})();
