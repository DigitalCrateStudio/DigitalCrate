// The Mashup's numbers under the hand: every value of a track that is not a switch (TR.P names them), as it is drawn, dragged, typed and
// stepped. In the editors (Shape, Pitch, FX, Variations) it is a slider as wide as its place; in a track's header, and where there is no
// room, a number. studio.js calls MASHUP.slider(TR, hooks, list) when the tracks' controls are set up (TR.init).
//
// A slider: press it anywhere and its fill comes to the pointer and stays under it, however fast; its number is clicked to type a value.
// A number: press and drag, and a slider opens over it (pull) with its fill under the pointer. Both: only sideways counts, Shift is five
// times finer, Esc puts back what was there, a double-click resets, the arrow keys step.
//
// Heard as it moves, whatever the field's `after` (when TR.set, a value typed or stepped, takes effect):
//   apply    the chain's own setting            skip   a pattern's (the field's put does it)           fade   the loop shaped again
//   release  another room for the reverb, made off the page's thread (mx-rooms.js)
//   sync     the part rendered again: until that is back a stand-in is heard (mx-live.js), and what has none says it is working
// Each no oftener than a quarter of the time it takes (pace), so a heavy one never holds up the hand. While a drag lasts nothing is
// stored, no undo step made and the tracks are drawn again only when the hand rests (hooks.hold); let go, it is one step.
(window.MASHUP=window.MASHUP||{}).slider=function(TR,H,list){
 const clamp=(v,a,b)=>Math.max(a,Math.min(b,v)),PULL=[200,320];  // how wide an opened slider is, at least and at most (px)
 const signed=v=>(v>0?'+':'')+v,notes=['1/4','1/8','3/16','1/16'],numberLabel={st:'semitones',ct:'cents'};
 TR.fmt=(key,v)=>{const P=TR.P[key];if(P.fmt)return P.fmt(v);   // (a field that names its own values: an index, a note)
  switch(P.unit){
   case 'hz':return Math.round(v)+' Hz';
   case 's':return v.toFixed(1)+' s';
   case 'ms':return Math.round(v)+' ms';
   case 'hc':return v>=BLEND.REV_HC?'off':(v/1000).toFixed(1)+' kHz';   // (a track's reverb high cut)
   case 'st':return signed(v)+' st';
   case 'ct':return signed(v)+' ct';
   case 'db':return (v>0?'+':'')+v.toFixed(1)+' dB';
   case 'cut':return v.toFixed(1)+' dB';
   case 'pct':return v+' %';
   case 'wall':return v?BREATH.say('wall',v/100):'off';   // (Breath's wall: where its low-pass is)
   case 'x':return BREATH.TIMES[v]+'×';   // (a Spatial FX track's speed or priority: one of the times offered)
   case 'note':return notes[v];
   case 'bars':{const b=BLEND.WOB.lens[v];return b<1?`1/${1/b} bar`:`${b} bar${b>1?'s':''}`}   // (Warble's length)
   case 'env':return v>=100?'off':String(v);   // (Transients: 100 leaves the loop as it is)
   default:return String(v)}};
 const atRest=text=>/^(0|off)(\s|$)/.test(text);   // a number showing 0 or off changes nothing
 // where a value lies along its slider, 0 to 1, and back: evenly, or by octaves (spec.log: a frequency, a Q)
 // or one of a list's values after another (spec.marks: times, close together where they are short; any other can be typed)
 const place=(m,v)=>{const j=m.findIndex(x=>x>=v);return j<0?1:!j?0:(j-1+(v-m[j-1])/(m[j]-m[j-1]))/(m.length-1)};
 const pos=(s,v)=>s.marks?place(s.marks,v):clamp(s.log?Math.log(Math.max(s.min,v)/s.min)/Math.log(s.max/s.min):(v-s.min)/(s.max-s.min),0,1),val=(s,f)=>s.marks?s.marks[Math.round(f*(s.marks.length-1))]:s.log?s.min*Math.pow(s.max/s.min,f):s.min+f*(s.max-s.min);
 // fine: typed, or moved with Shift held: to spec.fine, where a field has one
 const stepped=(s,v,fine)=>fine&&s.fine?clamp(+(Math.round(v/s.fine)*s.fine).toFixed(4),s.min,s.max):clamp(Math.round(v/s.step)*s.step,s.min,s.max);
 // the fill: from the left, or from the middle of one that goes both ways. --a, --w: its start and width; --e: the end that moves; --z: that middle
 const level=(key,v)=>{const s=TR.P[key],f=pos(s,v)*100,z=s.min<0?pos(s,0)*100:0;return `--a:${Math.min(z,f).toFixed(1)}%;--w:${Math.abs(f-z).toFixed(1)}%;--e:${f.toFixed(2)}%${s.min<0?`;--z:${z.toFixed(1)}%`:''}`};
 const say=(id,key,v)=>TR.P[key].mixed?.(H.part(id),id)?'mixed':TR.fmt(key,v);   // (mixed: what it edits differs; an edit sets them all)
 // (the text node's own text: a node put in its place has every :has() rule of the page looked at again)
 const write=(out,text)=>{const t=out.firstChild;if(!t||t.nodeType!==3)out.textContent=text;else if(t.data!==text)t.data=text};
 // at: where the hand has it, between two steps
 function paint(el,key,v,set,at=v){const [id]=el.dataset.v.split(':'),text=set?TR.fmt(key,v):say(id,key,v),out=el.querySelector('output');write(out,text);const l=level(key,at);if(el._l!==l){el._l=l;el.style.cssText=l}
  if(el.getAttribute('aria-valuenow')!==String(v)){el.setAttribute('aria-valuenow',v);el.setAttribute('aria-valuetext',text)}el.classList.toggle('set',!atRest(text));
  if(key==='harm')el.closest('.trdev').classList.toggle('mxoff',H.MX.fx===false||v===0);
  if(key.startsWith('br'))el.closest('.trdev')?.classList.toggle('mxoff',v===TR.P[key].def);
  if(key==='tenv')el.closest('.trdev')?.classList.toggle('mxoff',v>=100)}
 TR.num=(id,key,label)=>{const p=H.part(id),s=TR.P[key],v=s.get(p,id),text=say(id,key,v),name=numberLabel[key]||label;
  return `<span class="trnum${atRest(text)?'':' set'}${s.min<0?' both':''}" tabindex="0" role="spinbutton" aria-label="${name}" aria-valuemin="${s.min}" aria-valuemax="${s.max}" aria-valuenow="${v}" aria-valuetext="${text}" data-v="${id}:${key}" style="${level(key,v)}" title="${name}${s.tip?` · ${s.tip}`:''} · drag sideways (hold ⇧ for fine) · click the number to type a value · ↑ ↓ step · double-click to reset">${label?`<span>${label}</span>`:''}<output>${text}</output></span>`};
 TR.refresh=(root=document)=>root.querySelectorAll('[data-v]').forEach(el=>{const [id,key]=el.dataset.v.split(':'),p=H.part(id);if(p&&TR.P[key]&&!(drag&&drag.id===id&&drag.key===key))paint(el,key,TR.P[key].get(p,id))});
 const find=(id,key)=>list.querySelector(`[data-v="${CSS.escape(id+':'+key)}"]`);

 // ---------- a value that is typed, stepped or reset. again: the click before it belongs to it (a double-click)
 TR.set=(id,key,value,again)=>{const p=H.part(id),s=TR.P[key];if(!p||!s||!Number.isFinite(value))return;const v=stepped(s,value,true);if(s.after!=='apply'&&v===s.get(p,id)&&!s.mixed?.(p,id))return;s.put(p,id,v);return take(id,key,again)};
 // the value put in the part takes effect, and is kept: one step to undo
 function take(id,key,again){const p=H.part(id),s=TR.P[key];let pending;
  if(s.after==='sync'){H.pitch(id);if(!H.isOS(id)||p.warp){p._loading=true;pending=H.sync()}else pending=H.refreshShot(id)}
  else if(s.after==='fade')H.fade(id);else{s.done?.(id);H.apply(id)}   // (done: what the field's own part does once its value is kept)
 
  if(key.startsWith('eq8')&&!again)H.checkpoint();H.save();H.mark();TR.refresh();TR.eqPaint?.();return pending}

 // ---------- heard as it moves
 // fn no oftener than it can be: once a frame, or four times as seldom as it takes; the last asked for always comes
 function pace(fn){let due=0,t=0,off=false;const go=()=>{t=0;if(off)return;const a=performance.now();fn();const cost=performance.now()-a;due=performance.now()+Math.min(400,cost>4?cost*4:0)};
  return {ask(){if(t||off)return;const w=due-performance.now();t=w>17?-setTimeout(()=>{t=requestAnimationFrame(go)},w):requestAnimationFrame(go)},stop(){off=true;if(t<0)clearTimeout(-t);else cancelAnimationFrame(t);t=0}}}
 const isVC=p=>Array.isArray(p.loops)&&p.from==='vocals';
 // what a drag does with each new value: {move(v), end(kept)}
 function hearing(d){const {id,key,spec:s,p}=d,mine=()=>H.part(id)===p;let last=d.start;
  const put=v=>{if(mine()&&v!==last){s.put(p,id,v);last=v;return true}return false};
  if(s.after==='apply'){const go=pace(()=>{if(put(d.v))H.apply(id);if(key.startsWith('eq8'))TR.eqPaint(id)});return {move:go.ask,end:kept=>{go.stop();if(put(kept?d.v:d.start))H.apply(id)}}}
  if(s.after==='skip'){const go=pace(()=>put(d.v));return {move:go.ask,end:kept=>{go.stop();put(kept?d.v:d.start)}}}
  if(s.after==='fade'){if(isVC(p))return {move(){},end:kept=>{if(kept)put(d.v)}};const go=pace(()=>{if(put(d.v))(H.fadeLive||H.fade)(id)});return {move:go.ask,end:kept=>{go.stop();if(put(kept?d.v:d.start)&&!kept)(H.fadeLive||H.fade)(id)}}}
  if(s.after==='release')return H.room({id,p,busy:on=>busy(d,on),put:v=>{if(put(v))H.apply(id)},value:()=>d.v,start:d.start,res:v=>s.room(p,v)});
  return H.live({id,key,p,busy:on=>busy(d,on),put,value:()=>d.v,start:d.start})}
 function busy(d,on){const el=find(d.id,d.key);[el,d.over&&PULLED].forEach(e=>e&&e.classList.toggle('busy',on))}

 // all that a drag may change, as it was: what was not set is not set again after Esc
 const RAW=/^(_|w?buf|[aw]bufs$|loops$|pads$|since$)/,clone=x=>x===undefined?x:JSON.parse(JSON.stringify(x)),raw=p=>Object.fromEntries(Object.entries(p).filter(([k])=>!RAW.test(k)).map(([k,v])=>[k,clone(v)]));
 const keep=d=>({p:raw(d.p),duck:clone(H.MX.duck),breath:clone(H.MX.breath)});
 function putBack(d){const now=raw(d.p),k=d.was;for(const f of new Set([...Object.keys(now),...Object.keys(k.p)]))if(JSON.stringify(now[f])!==JSON.stringify(k.p[f])){if(k.p[f]===undefined)delete d.p[f];else d.p[f]=k.p[f]}
  for(const f of ['duck','breath'])if(JSON.stringify(H.MX[f])!==JSON.stringify(k[f]))H.MX[f]=k[f];H.apply(d.id);if(d.spec.after==='skip')H.draw()}

 // ---------- the hand
 // drag {id, key, spec, p, el, start: the value before, v, f: where along the slider, left, wide: the slider under the hand, x, open: it moves,
 //   over: the opened slider is used, ear: hearing()}
 let drag=null,PULLED=null,SHIELD=null,typeT=0,was={el:'',t:0,x:0};
 function begin(d){d.open=true;d.was=keep(d);H.hold(true);d.ear=hearing(d);
  if(!SHIELD){SHIELD=document.createElement('div');SHIELD.className='trshield'}document.body.append(SHIELD)}   // (over the page while it lasts: nothing under it lights up, one pointer)
 function show(d){const s=d.spec;d.v=stepped(s,val(s,d.f),d.fine);const el=d.el.isConnected?d.el:d.el=find(d.id,d.key)||d.el;
  // (the fill is where the hand is, the number the step it stands for)
  const at=val(s,d.f);paint(el,d.key,d.v,true,at);if(d.over){PULLED.style.cssText=d.at+level(d.key,at);write(PULLED.lastChild,TR.fmt(d.key,d.v))}d.ear.move(d.v)}
 // the slider a number opens: over it, its fill's edge under the pointer
 function pull(d){const s=d.spec,wide=clamp(Math.round((s.log?40:(s.max-s.min)/s.step)*6),...PULL),r=d.el.getBoundingClientRect();d.wide=wide;d.left=d.x-pos(s,d.start)*wide;
  if(!PULLED){PULLED=document.createElement('span');PULLED.setAttribute('aria-hidden','true')}PULLED.className='trnum trpull'+(s.min<0?' both':'');PULLED.innerHTML=`<span>${d.el.getAttribute('aria-label')}</span><output></output>`;document.body.append(PULLED);
  d.over=true;d.at=`left:${d.left}px;top:${r.top+r.height/2-15}px;width:${wide}px;--trcol:${getComputedStyle(d.el).getPropertyValue('--trcol')||'var(--acc)'};`}
 function finish(kept){const d=drag;drag=null;if(PULLED)PULLED.remove();if(SHIELD)SHIELD.remove();if(!d.open)return;
  const here=H.part(d.id)===d.p,moved=kept&&here&&d.v!==d.start;d.ear.end(moved);H.hold(false);
  if(moved)take(d.id,d.key);else if(here)putBack(d);
  TR.refresh();TR.eqPaint?.()}
 list.addEventListener('pointerdown',e=>{const el=e.target.closest('[data-v]');if(!el||e.button!==0||e.target.closest('input'))return;const [id,key]=el.dataset.v.split(':'),s=TR.P[key],p=H.part(id);if(!p||!s)return;
  e.preventDefault();clearTimeout(typeT);el.focus({preventScroll:true});const now=performance.now(),twice=was.el===el.dataset.v&&now-was.t<400&&Math.abs(e.clientX-was.x)<6;was={el:el.dataset.v,t:twice?0:now,x:e.clientX};
  if(twice){reset(id,key,true);return}
  const v=s.get(p,id),r=el.getBoundingClientRect(),bar=!!el.closest('.trdock,.scbox')&&!el.closest('.skfx');   // (an effect row's small numbers are numbers)
  
  drag={id,key,spec:s,p,el,start:v,v,f:pos(s,v),x:e.clientX,x0:e.clientX,left:r.left,wide:r.width,bar,ptr:e.pointerId,num:!!e.target.closest('output'),open:false,over:false};
  if(bar&&!drag.num){begin(drag);drag.f=clamp((e.clientX-r.left)/r.width,0,1);show(drag)}});
 window.addEventListener('pointermove',e=>{const d=drag;if(!d||e.pointerId!==d.ptr)return;const dx=e.clientX-d.x;if(!d.open){if(Math.abs(e.clientX-d.x0)<3)return;if(!d.bar)pull(d);begin(d)}else H.hold(true);
  d.x=e.clientX;d.fine=e.shiftKey;if(e.shiftKey)d.left+=dx*.8;  // (a fifth of the way: the slider goes along with the hand for the rest)
  const f=clamp((e.clientX-d.left)/d.wide,0,1);if(f!==d.f){d.f=f;show(d)}});
 const typeable=s=>!['note','x','bars'].includes(s.unit)&&!s.fmt;   // (not a number that names its values: a note, a choice of times, Warble's lengths)
 window.addEventListener('pointerup',e=>{const d=drag;if(!d||e.pointerId!==d.ptr)return;const click=!d.open;finish(true);if(click&&typeable(d.spec))typeT=setTimeout(()=>type(d.id,d.key),280)});   // (a moment later, so a double-click still resets)
 window.addEventListener('pointercancel',e=>{if(drag&&e.pointerId===drag.ptr)finish(false)});
 window.addEventListener('keydown',e=>{if(e.key!=='Escape'||!drag)return;clearTimeout(typeT);finish(false);e.preventDefault();e.stopImmediatePropagation()},true);
 function reset(id,key,again){clearTimeout(typeT);const s=TR.P[key],p=H.part(id);if(!p)return;if(s.reset){s.reset(p,id);H.apply(id);if(!again)H.checkpoint();H.save();H.mark();TR.refresh();return}TR.set(id,key,s.def,again)}
 list.addEventListener('keydown',e=>{const el=e.target.closest('[data-v]'),by={ArrowUp:1,ArrowRight:1,ArrowDown:-1,ArrowLeft:-1}[e.key];if(!el||!by||e.metaKey||e.ctrlKey||e.altKey||e.target.closest('input'))return;e.preventDefault();e.stopPropagation();
  const [id,key]=el.dataset.v.split(':'),s=TR.P[key],p=H.part(id);if(!p||!s)return;const v=s.get(p,id),m=s.marks;TR.set(id,key,m?(by>0?m.find(x=>x>v):m.findLast(x=>x<v))??v:v+s.step*by)});
 // type a value into a number: Enter or leaving the field sets it, Esc leaves it as it was
 function type(id,key){const el=find(id,key),p=H.part(id),s=TR.P[key];if(!el||!p||el.querySelector('input'))return;was.t=0;
  TR.typeBox(el,String(s.get(p,id)),'decimal',(text,commit)=>{const v=parseFloat(text.replace(',','.').replace(/[^0-9.+-]/g,''));if(commit&&Number.isFinite(v)&&H.part(id)===p)TR.set(id,key,v)})}
 // the box a number is typed into, in place of its output: Enter or leaving it closes it, done(text, true); Esc, done(text, false)
 TR.typeBox=(el,value,mode,done)=>{const out=el.querySelector('output'),box=document.createElement('input');box.type='text';box.inputMode=mode;box.className='trtype';box.value=value;box.setAttribute('aria-label',el.getAttribute('aria-label'));out.hidden=true;el.appendChild(box);box.focus();box.select();
  let closed=false;const close=commit=>{if(closed)return;closed=true;const text=box.value;box.remove();out.hidden=false;done(text,commit)};
  box.addEventListener('keydown',e=>{e.stopPropagation();if(e.key==='Enter')close(true);else if(e.key==='Escape')close(false)});box.addEventListener('blur',()=>close(true))};
 return pace;
};
