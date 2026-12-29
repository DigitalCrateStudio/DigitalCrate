// Vary across snapshots: a part that is the same in several snapshots gets dull, so each of them is offered its own treatment: as it is,
// an idea from Explore (mx-ideas.js), a shorter cut of a vocal, or left out. A list under the track, one line a snapshot; each line can be
// heard in its snapshot, changed, or set back. Nothing changes until Keep, which is one undo step over all of them.
//
// plan() chooses, and is pure: how many lines, what there is to choose from, where the peak is, a seeded draw -> one choice a line.
//   The first line stays as it is; no two in a row are alike; left out once (twice from six lines on), never first, last or at the
//   peak; the peak plays as it is where that is no repeat; an idea is used once before any comes back.
//
// Hearing a line puts its snapshot in the mixer, with the treatment laid over the track as Explore lays an idea (explore.lay). While you
// go through them the mix from before is held (HELD): that is what a save, undo and a reload get, and Close puts it back. A press
// anywhere else ends that: you have then moved to the snapshot you hear, as a click on it in the strip does, its work kept the same way.
(window.MASHUP=window.MASHUP||{}).vary=function({cuts,MX,BL,explore,save,sig,markSave,apply,play,draw,liveQueue,label,checkpoint}){
 const copy=x=>JSON.parse(JSON.stringify(x));
 // -> [a choice's id, ...]. ids: what an idea or a cut is called by; cuts: those of them that are cuts (a new one comes late best)
 function plan(n,ids,{cuts=[],peak=-1,rnd=Math.random}={}){
  const out=[],used=new Map(),most=n>5?2:1;let gone=0;
  for(let i=0;i<n;i++){
   const prev=out[i-1],late=i/Math.max(1,n-1),of=[];
   if(!i){out.push('same');continue}
   if(prev!=='same')of.push(['same',(i===peak?6:1)+(i===n-1?.8:0)]);
   ids.forEach((x,k)=>{if(x!==prev)of.push([x,(used.has(x)?.4:3-.25*k)+(cuts.includes(x)?late*1.5-.5:0)])});
   if(gone<most&&i<n-1&&i!==peak&&prev!=='out')of.push(['out',n<3?0:1.5+(i+1===peak?1.5:0)+(ids.length?0:2)]);
   if(!of.length)of.push(['same',1]);
   const [best]=of.map(([x,w])=>[x,w+1.6*rnd()]).sort((a,b)=>b[1]-a[1])[0];
   out.push(best);used.set(best,1);if(best==='out')gone++}
  return out}

 // V {id, base: the track as saved, key, rows: [{k: snapshot, how: 'do' | 'mine' | 'muted' | 'none', pick}], of: [{id, name, say, c}], why, seed,
 //    at: the snapshot heard, wait, started: it started the mix, tok}. HOLD {live, sel, loose, text, sig}: the mix from before
 let V=null,HOLD=null,TOK=0;
 // the part, to tell whether two are the same: what is not set, or set to what it is anyway, is left out (an older snapshot has fewer fields)
 const PLAIN={n:1,every:1,res:16,loopA:1};
 const bare=x=>Array.isArray(x)?x.map(bare):x&&typeof x==='object'?Object.fromEntries(Object.entries(x).filter(([k,v])=>v&&v!==PLAIN[k]&&!(typeof v==='object'&&!Object.keys(v).length)).map(([k,v])=>[k,bare(v)])):x;
 const keyOf=s=>{const {lock,...x}=s;return JSON.stringify(bare(explore.partOf(x)))},rows=()=>V.rows.filter(r=>r.how==='do'),of=x=>V.of.find(o=>o.id===x);
 const hasPart=s=>BL.hasPart((s.slots||{})[V.id]),letter=k=>BL.LETTERS[k];
 function can(id){const p=MX.slots[id];return MX.snaps?.length>1&&!!explore.kindOf(p)&&explore.kindOf(p)!=='schop'&&MX.snaps.some((s,k)=>k!==MX.snapSel&&BL.hasPart((s.slots||{})[id]))}
 // which snapshots have the part as it is in the mixer now. The one you are on: what is in the mixer
 function sort(){const was=V.rows;V.list=MX.snaps.slice();V.rows=MX.snaps.map((s,k)=>{const q=k===MX.snapSel?V.base:(s.slots||{})[V.id];
   return {k,pick:was[k]?was[k].pick:'same',how:!BL.hasPart(q)?'none':keyOf(q)!==V.key?'mine':q.mute?'muted':'do'}})}
 // the strip changed under the list: one written again is looked at again; one added, moved or deleted ends it
 function fresh(){if(MX.snaps.length===V.list.length&&!V.list.some((s,k)=>s!==MX.snaps[k]&&MX.snaps.includes(s))){if(V.list.some((s,k)=>s!==MX.snaps[k]))sort();return true}V=null;TOK++;toast('The snapshots changed, so the list was closed.');return false}
 // the one snapshot with the most playing, or -1 when none stands out
 function peak(){const n=MX.snaps.map(s=>(s.order||[]).filter(id=>BL.audible(s.slots[id])).length),m=Math.max(...n);return n.filter(x=>x===m).length===1?rows().findIndex(r=>r.k===n.indexOf(m)):-1}
 function choose(){const b=V.base,a=explore.find(V.id,b,V.seed,[]),c=explore.find(V.id,b,V.seed+1,a.ideas.map(i=>i.part)),seen={};
  const ideas=[...a.ideas,...c.ideas].map((x,i)=>{const n=seen[x.name]=(seen[x.name]||0)+1;return {id:'i'+i,name:x.name+(n>1?' '+n:''),say:x.say,c:explore.change(b,x.part)}});
  const W=explore.sings(V.id,b)&&cuts.known(b.sample),k=W?cuts.of(b,W,{seed:V.seed}).ideas.map((x,i)=>({id:'c'+i,name:x.name,say:x.say,c:explore.change(b,x.part),cut:x.part})):[];
  V.of=[{id:'same',name:'As it is',say:'',c:null},...ideas,...k,{id:'out',name:'Left out',say:'It does not play here.',c:{top:{mute:true},pads:null},quiet:explore.silent(b)}];
  V.why=ideas.length||k.length?'':a.why||'';set()}
 function set(){const cuts=V.of.filter(o=>o.cut).map(o=>o.id),ids=V.of.filter(o=>o.id!=='same'&&o.id!=='out').map(o=>o.id),R=rows();
  plan(R.length,ids,{cuts,peak:peak(),rnd:window.STEPGEN?STEPGEN.rng(V.seed*7919+R.length):Math.random}).forEach((x,i)=>R[i].pick=x)}
 function open(id){if(V&&V.id===id){close();return}if(BL.pb&&BL.pb.on){toast('close the play strip first');return}
  leave();explore.close();if(!can(id))return;const base=explore.saved(id);V={id,base,key:keyOf(base),rows:[],of:[],why:'',seed:1,at:null,wait:false,started:false,touched:false,tok:0};sort();
  if(base.mute||rows().length<2){V=null;toast(base.mute?'This track is muted here: unmute it first.':'No other snapshot has this part as it is here.');return}
  choose();draw();focus();const v=V;  // (its words come a moment later: the cuts join, unless you have begun)
  if(explore.sings(id,base)&&!cuts.known(base.sample))cuts.words(base.sample).then(()=>{if(V===v&&!v.touched&&v.at==null){choose();draw()}},()=>{})}

 // ---------- hearing a line
 // a line's treatment as it is heard: [the change, the renders it needs]. A cut's are asked for once
 const treat=r=>{const o=of(r.pick);return [o.quiet||o.c,o.extra]},ready=async r=>{const o=of(r.pick);if(o.cut&&o.extra===undefined)try{o.extra=await explore.prepare(o.cut,MX.slots[V.id])||null}catch(e){r.pick='same';toast(`This cut could not be made ready: ${e.message}`)}};
 function hold(){if(!HOLD)HOLD={text:save(),sig:sig(),live:BL.snapNow(),sel:MX.snapSel,loose:MX.loose}}
 // a state into the mixer: at the next bar line while it plays (as BL.recall does). then: at once when it is in, before anything of it sounds
 async function put(st,sel,tok,then){let live=false;if(MX.on){const g=await liveQueue(st,sel);if(g===false||!V&&!HOLD||tok!==TOK)return false;live=g===true}
  const was=MX.on&&!live;if(was)play(false);const done=BL.put(st,sel,live);then();await done;if(was)play(true);return true}
 async function hear(k){const r=V&&V.rows.find(x=>x.k===k);if(!r||r.how!=='do')return;const v=V,tok=++TOK;
  if(v.at===k&&MX.on&&!v.wait){stop();return}  // (the line that is heard: it stops)
  hold();v.at=k;v.wait=true;draw();
  await ready(r);if(V!==v||tok!==TOK)return;
  if(k===MX.snapSel&&MX.snapNext==null)explore.cue(v.id,...treat(r));else if(!await put(k===HOLD.sel?HOLD.live:MX.snaps[k],k,tok,()=>explore.lay(v.id,...treat(r))))return;
  if(V!==v||tok!==TOK)return;v.wait=false;if(!MX.on){v.started=true;play(true)}draw()}
 function stop(){V.started=false;V.at=null;explore.cue(V.id,null);play(false)}
 // you went on from where you are listening: that is the snapshot you are on now, and what was changed before is kept in the one you left
 function release(){const H=HOLD;if(!H)return;HOLD=null;TOK++;if(V)V.wait=false;
  if(MX.snapSel!==H.sel){const s=H.sel!=null&&MX.snaps[H.sel],now=BL.snapSig(H.live);
   if(s&&BL.snapSig(s)!==now){MX.snaps[H.sel]={...H.live,...(s.name?{name:s.name}:{})};toast(`your changes are kept in snapshot ${BL.said(H.sel)}`)}
   else if(!s&&H.live.order.some(id=>BL.hasPart(H.live.slots[id]))&&!MX.snaps.some(x=>BL.snapSig(x)===now))MX.loose=H.live}
  save();markSave()}
 // the panel gone, where you are kept
 function leave(){const v=V;V=null;release();if(v){explore.cue(v.id,null)}}
 // closed: the mixer as it was
 async function close(){const v=V,H=HOLD;if(!v)return;V=null;const tok=++TOK;if(v.started&&MX.on)play(false);
  if(H&&(MX.snapSel!==H.sel||MX.snapNext!=null)){draw();if(!await put(H.live,H.sel,tok,()=>explore.lay(v.id,null)))return;MX.loose=H.loose}else explore.cue(v.id,null);
  if(HOLD===H){HOLD=null;save();markSave()}draw()}
 // each save: the track under the list changed by hand (or is gone): the list is of another part
 function check(){if(!V||HOLD&&V.wait)return;const p=MX.slots[V.id];if(p&&(HOLD||keyOf(explore.saved(V.id))===V.key))return;leave();toast('The part changed, so the list was closed.')}

 function keep(){const v=V;if(!v)return;const R=rows().filter(r=>of(r.pick).c);if(!R.length){close();return}
  const H=HOLD;HOLD=null;TOK++;V=null;if(H&&MX.snapSel!==H.sel){HOLD=H;release()}checkpoint();
  R.forEach(r=>{const c=v.of.find(o=>o.id===r.pick).c,q=(MX.snaps[r.k].slots||{})[v.id];if(q&&keyOf(q)===v.key)explore.write(q,c)});
  const here=R.find(r=>r.k===MX.snapSel);explore.lay(v.id,null);if(here){explore.settle(v.id,v.of.find(o=>o.id===here.pick).c);apply(v.id)}else{save();markSave();draw()}
  checkpoint();toast(`${R.length} snapshot${R.length===1?'':'s'} varied`)}

 // ---------- the list, in the track's row
 const SAYS={mine:'Changed there already, so left alone',muted:'Left out there already',none:'Not in this snapshot'};
 function html(id){if(!V||V.id!==id||!fresh())return'';const b=(k,l,o='')=>`<button type="button" data-v="${k}" data-xk="${id}:v:${k}" ${o}>${l}</button>`,n=rows().filter(r=>of(r.pick).c).length;
  const line=r=>{const s=MX.snaps[r.k],nm=BL.nameOf(s),name=`<b>${letter(r.k)}</b>${nm?`<span class="mxv-nm">${esc(nm)}</span>`:''}`;if(r.how!=='do')return `<div class="mxv-row off"><span class="mxv-hear"></span><span class="mxv-at">${name}</span><span class="mxv-no">${SAYS[r.how]}</span></div>`;
   const on=V.at===r.k,o=of(r.pick);return `<div class="mxv-row${on?V.wait?' wait':' on':''}" data-vrow="${r.k}">${b('hear:'+r.k,on&&!V.wait&&MX.on?'■':'▶',`class="mxv-hear" title="hear it in snapshot ${letter(r.k)}" aria-label="Hear snapshot ${letter(r.k)}"`)}<span class="mxv-at">${name}</span>
    <select data-vk="${r.k}" data-xk="${id}:v:pick${r.k}" aria-label="What it does in snapshot ${letter(r.k)}">${V.of.map(x=>`<option value="${x.id}" ${x.id===r.pick?'selected':''}>${esc(x.name)}</option>`).join('')}</select><span class="mxv-say">${esc(o.say)}</span></div>`};
  return `<section class="mxv" data-mxv="${id}" data-xk="${id}:v:panel" tabindex="-1" aria-label="Vary ${esc(label(id))} across snapshots">
   <div class="mxx-top"><b>Vary across snapshots</b><span class="mxx-sp"></span>${b('keep','Keep',`class="mxx-keep" ${n?'':'disabled'} title="write it into ${n===1?'that snapshot':'those '+n+' snapshots'}, one step to undo (Return)"`)}${b('close','×','class="mxx-close" aria-label="Close" title="close, and change nothing (Escape)"')}</div>
   <div class="mxv-rows">${V.rows.map(line).join('')}</div>
   <div class="mxx-end">${b('more','Another set')}<span class="sub">${esc(V.why)}</span></div></section>`}
 const panel=()=>V&&document.querySelector(`[data-mxv="${CSS.escape(V.id)}"]`),focus=()=>{const e=panel();if(e)e.focus({preventScroll:true})};
 // a line heard goes on with its new treatment at the next bar
 async function now(){const v=V,r=V.at!=null&&V.rows.find(x=>x.k===V.at);draw();if(!r||V.wait)return;await ready(r);if(V===v&&v.at===r.k&&!v.wait)explore.cue(V.id,...treat(r))}
 explore.PANELS.push(html);
 document.addEventListener('click',e=>{const m=e.target.closest&&e.target.closest('[data-mxvary]');if(m){open(m.dataset.mxvary);return}if(V&&e.target.closest&&e.target.closest('[data-xopen]')){leave();draw();return}const b=V&&e.target.closest&&e.target.closest('.mxv [data-v]');if(!b)return;
  const k=b.dataset.v;if(k==='keep')keep();else if(k==='close')close();else if(k==='more'){V.seed+=2;choose();now()}else hear(+k.slice(5));if(V&&e.detail)focus()});
 document.addEventListener('change',e=>{const k=V&&e.target.dataset&&e.target.dataset.vk;if(k==null||!V)return;V.touched=true;V.rows.find(r=>r.k===+k).pick=e.target.value;now()});
 const inside=t=>!!t.closest&&!!t.closest('.mxv,#mxplay,[data-mxvary]');
 document.addEventListener('pointerdown',e=>{if(HOLD&&!inside(e.target)&&e.target.closest&&e.target.closest('button,input,select,textarea,canvas,[tabindex],[draggable],[data-mxwave],[data-mxrow]'))release()},true);
 window.addEventListener('keydown',e=>{if(!V&&!HOLD)return;const t=e.target,k=e.key,mod=e.metaKey||e.ctrlKey;if(k===' '||['Shift','Meta','Control','Alt','Tab'].includes(k))return;
  if(!t.closest||!t.closest('.mxv')||mod){if(HOLD)release();return}
  if(k==='Escape')close();else if(k==='Enter'&&t.tagName!=='BUTTON'&&t.tagName!=='SELECT')keep();else return;e.preventDefault();e.stopImmediatePropagation()},true);
 return {can,open,close,hear,keep,leave,plan,held:()=>{check();return HOLD&&HOLD.text},sig:()=>HOLD&&HOLD.sig,drop:()=>{V=null;HOLD=null;TOK++},get now(){return V}};
};
