// DigitalCrate — the Mashup's Variations editor (TR mode 'vary'): its card, its numbers and its edits.
// A part of the Mashup in a file of its own (docs/plans/component-library.md, phase 3): studio.js calls
// MASHUP.variations(hooks) where this code stood, with what it needs of the Mashup by name, and gets back what it calls.
(window.MASHUP=window.MASHUP||{}).variations=function({TR,isSk,isRk,MX,UN,save,markSave,refits,draw,L,osPassOn,osStepOn,osPeriod,
  rkCondOf,rkChanged,rkVar,rkPassOf,rkPasses,skCond,skTrack,skSel,skSetSel,skVarNow,skPassOf,skOrder,vcConds,vcPassOf,
  skIsVC,vcChops,vcKeyName,lane,isSc,PAT,mdHTML,skChanged,skPutCond,skCondTidy,skPaintSel}){
 // ---------- the Variations editor (TR mode 'vary', the tab after FX): how a pattern changes from loop to loop. One editor
 // for every pattern kind, its cards in one order: the hits it edits (the grid's selection, else all of them) with their
 // rule (Plays on, Chance) and their effects; Movement (what the whole track does, Fill, the die: a new draw); Feel; and
 // Loops, where those hits really play, read from the passes the kind plays.
 // What a kind's editor holds is its entry in VK (the card, the numbers and the edits below read it, and ask nothing else
 // about the kind):
 //  word: what a lit place is called ('hit', 'step')
 //  lit(p): its lit places, in order (a one-shot's, slicer's or chopper's steps; a rack's pad * 1024 + step); place(x): a
 //   place as the grid's selection names it, when that differs
 //  picks(p): what the card's title offers beside all of them: [{v: the option's value, label, at: its places}]
 //  plays: the loops "Plays on" offers ([a, b]: loop a of b), as many as the kind's rules can say (null: SLICETUNE.PLAYS)
 //  levels: a slicer's and a chopper's: the rule for every step is the track's own (p.acond), a chop's (p.ccond) goes over
 //   it and a step's (p.cond) over both; without it, "all" is each lit place's own rule
 //  fx: its effect rows (SK_FXDEF), none for a one-shot; move: Movement's numbers before Fill ([[TR.P key, label]])
 //  fill: the field Fill is kept in; draw(id): a new draw; feel: it has the Feel card (shotSwing, shotTime, shotDynamics)
 //  loops(p): how many loops until it comes round, {n, more: the draws go on past them}; pass(p,k): what loop k plays, a
 //   function of a place -> {on: 'on' as placed, 'alt' something else in its stead (alt: what), '' nothing; fx: an effect
 //   comes on it}: always the kind's own pass logic, the one its player reads
 const VY_AB=B=>B.flatMap(b=>Array.from({length:b},(_,a)=>[a+1,b])),VY_ON={on:'on'},VY_ALT={on:'alt'},VY_OFF={on:''};
 const vyStep=(p,s)=>`${(p.n||1)>1?`Bar ${1+Math.floor(s/(p.res||16))} · `:''}step ${s%(p.res||16)+1}`,vyCap=x=>x[0].toUpperCase()+x.slice(1);
 const vyPad=(p,j)=>{const nm=x=>x.label||x.kind||'perc',a=nm(p.pads[j]),same=p.pads.filter(x=>nm(x)===a);return same.length>1?`${a} ${same.indexOf(p.pads[j])+1}`:a};   // (a pad as the lane names it; two of a name numbered)
 const vyLit=p=>Array.from({length:(p.n||1)*(p.res||16)},(_,s)=>s).filter(s=>(p.seq||[])[s]>=0);
 // a slicer's or chopper's loops: until its rules come round; with a chance, a drift or a change of chops 8 of them, more after
 const vyGcd=(a,b)=>b?vyGcd(b,a%b):a,vyPart=w=>w>0&&w<1;
 const vyRandom=(p,C)=>{const t=skTrack(p);return !!(t.vary||t.drift)||C.some(c=>c&&(vyPart(c.w)||vyPart(c.sw)||(window.SLICETUNE?SLICETUNE.fxList(c):[]).some(e=>vyPart(e.fw))))};
 const vyConds=p=>{const C=vcConds(p)||[];return vyLit(p).map(s=>C[s]).filter(Boolean)};   // (the lit steps': a rule waiting for its note is not heard)
 function vyLoopsOf(p,C=vyConds(p)){const T=window.SLICETUNE,F=skTrack(p).fill||1,more=vyRandom(p,C);let n=more?8:1;
  const with_=ab=>{const b=Array.isArray(ab)?ab[1]:ab?F:1;n=n*b/vyGcd(n,b)};C.forEach(c=>{with_(c.ab);if(c.sw)with_(c.sab);(T?T.fxList(c):[]).forEach(e=>{if(e.fw!==0)with_(e.ab)})});return {n:Math.min(24,n),more:more||n>24}}
 // whether step s of a pass (r: {seq, fx}, its repeats laid out; seq0: as placed) has an effect: one of its own, or its repeat
 // on the rest after it (held: a chopper's note, after its run)
 function vyFxAt(r,seq0,s,held){const T=window.SLICETUNE,f=r.fx&&r.fx[s];if(f&&f.fx!=='again')return true;let t=s+1;while(held&&r.seq[t]===r.seq[s]&&!r.fx[t])t++;return !!T&&t<r.seq.length&&!(seq0[t]>=0)&&!!T.fxOf(r.fx[t],'again')}
 // (a pass read for the card, kept on what it was resolved from: the player's own cache holds 24)
 const vyMemo=(o,k,f)=>{const M=o._pv||(o._pv=new Map());if(!M.has(k))M.set(k,f());return M.get(k)};
 const VK={
  shot:{word:'hit',lit:p=>(p.steps||[]).filter(s=>s>=0&&s<16*(p.n||1)).sort((a,b)=>a-b),picks:p=>VK.shot.lit(p).map(s=>({v:String(s),label:vyCap(vyStep(p,s)),at:[s]})),
   plays:VY_AB([2,3,4,8]),fx:[],move:[],fill:'shotFill',feel:1,draw:id=>{const p=MX.slots[id];p.shotSeed=(p.shotSeed||1)%2147483647+1;osDone()},
   random:p=>VK.shot.lit(p).some(s=>vyPart(p.shotCond?.[s]?.w)),loops:p=>({n:osPeriod(p)}),pass:(p,k)=>{const on=osPassOn(p,k);return s=>on&&osStepOn(p,k,s)?VY_ON:VY_OFF}},
  rack:{word:'hit',lit:p=>{const cyc=16*(p.n||1);return p.pads.flatMap((x,j)=>(x.steps||[]).filter(s=>s>=0&&s<cyc).map(s=>j*1024+s)).sort((a,b)=>a-b)},place:x=>(x>>10)+':'+(x&1023),
   picks:p=>p.pads.map((x,j)=>({v:'r:'+j,label:vyPad(p,j),at:VK.rack.lit(p).filter(k=>k>>10===j)})).filter(x=>x.at.length),
   plays:null,fx:['stutter'],move:[['skvary','Change pads'],['skdrift','Density drift']],fill:'fill',draw:id=>skSetTrackVar(id,'pseed','new'),alt:'another pad',
   random:p=>vyRandom(p,p.pads.flatMap(x=>rkCondOf(x,16*(p.n||1))||[])),loops:p=>{const n=(p.every||1)*(rkVar(p)?rkPasses(p):1);return {n:Math.min(24,n),more:n>24}},
   pass:(p,k)=>{const V=rkVar(p),ev=p.every||1,ps=Math.floor(k/ev)%rkPasses(p),R=V&&!(k%ev)?vyMemo(V,ps,()=>rkPassOf(V,ps)):null;return x=>{const j=x>>10,q=p.pads[j];if(k%ev||!q||q.mute||!q.sample)return VY_OFF;if(!R)return VY_ON;const h=R[x&1023].find(h=>h.from===j);return h?{on:h.j===j?'on':'alt',fx:!!h.fx}:VY_OFF}}},   // (as rkPlan plays it)
  slice:{word:'step',lit:vyLit,picks:p=>(p.loops||[]).map((l,j)=>({v:'r:'+j,label:`Layer ${j+1}${l.artist||l.title?' · '+(l.artist||l.title):''}`,at:vyLit(p).filter(s=>p.seq[s]===j)})).filter(x=>x.at.length),
   plays:null,levels:1,fx:['repeat','reverse','stutter'],move:[['skvary','Change chops'],['skdrift','Density drift']],fill:'fill',feel:1,draw:id=>skSetTrackVar(id,'pseed','new'),alt:'another layer or chop',loops:vyLoopsOf,
   pass:(p,k)=>{const VV=skVarNow(p);if(!VV)return ()=>VY_ON;const r=vyMemo(VV,k,()=>skPassOf(VV,k));return s=>{const j=r.seq[s];if(j<0)return VY_OFF;if(j!==p.seq[s])return VY_ALT;const o=skOrder(p,p.loops[j]),c=o?o[s]:s,q=r.orders&&r.orders[j];return {on:!q||q[s]===c?'on':'alt',fx:vyFxAt(r,p.seq,s)}}}},
  chop:{word:'step',lit:vyLit,picks:null,   // (its chops, by its keys: skVaryHTML)
   plays:null,levels:1,fx:['repeat','reverse','glideup','glidedown','pitch'],move:[['skvary','Change chops'],['skdrift','Density drift']],fill:'fill',feel:1,draw:id=>skSetTrackVar(id,'pseed','new'),alt:'another chop',loops:vyLoopsOf,
   pass:(p,k)=>{vcPassOf(p,0);const r=vyMemo(p._vp,k,()=>vcPassOf(p,k));return s=>{const j=r.seq[s];return j<0?VY_OFF:{on:j===p.seq[s]?'on':'alt',fx:vyFxAt(r,p.seq,s,true)}}}}};
 // Sample Chops: a place is a note, by the step it starts on (cells: all its steps, as the lane's selection has them); its rule is on the note
 const scNotes=p=>PAT.of(p).hits,SC_KEY='1234QWERASDFZXCV';
 VK.schop={word:'note',lit:p=>scNotes(p).map(h=>h.s),cells:(p,s)=>{const h=scNotes(p).find(h=>h.s===s);return h?Array.from({length:h.len},(_,i)=>s+i):[s]},
  picks:p=>[...SC_KEY].map((k,j)=>({v:'r:'+j,label:'Chop '+k,at:scNotes(p).filter(h=>h.lane===j).map(h=>h.s)})).filter(x=>x.at.length),
  plays:null,fx:[],move:[['skvary','Change chops'],['skdrift','Density drift']],fill:'fill',feel:1,groove:1,draw:id=>skSetTrackVar(id,'pseed','new'),alt:'another chop',
  random:p=>vyRandom(p,scNotes(p).map(h=>h.cond)),loops:p=>vyLoopsOf(p,scNotes(p).map(h=>h.cond).filter(Boolean)),
  pass:(p,k)=>{const m=new Map(lane.pass(p,k).map(n=>[n.t.s,n]));return s=>{const n=m.get(s);return !n?VY_OFF:n.j===n.t.j&&(n.d||0)===(n.t.d||0)?VY_ON:VY_ALT}}};
 const vkOf=p=>!p?null:isSc(p)?VK.schop:isRk(p)?VK.rack:isSk(p)?skIsVC(p)?VK.chop:VK.slice:p.sample?VK.shot:null;
 // the places the card edits: the grid's selected lit ones, else (a chopper) every hit of the selected chop, else every lit one
 function skScope(id){const p=MX.slots[id],o=vkOf(p);if(!o)return [];const lit=o.lit(p),S=skSel(id),sel=S.size?lit.filter(x=>o.cells?o.cells(p,x).some(s=>S.has(s)):S.has(o.place?o.place(x):x)):[];if(sel.length)return sel;
  const s=MX.vcSel;if(o===VK.chop&&s&&s.id===id&&!s.all&&vcChops(p)[s.j]){const a=lit.filter(k=>p.seq[k]===s.j);a.chop=s.j;return a}   // (a chop selected: its condition, every hit of it)
  lit.all=true;return lit}   // (nothing selected: the track's own, every hit of it)
 // a field of the Steps card's steps: the first's (the card shows one value; an edit sets them all)
 function skCondAt(p,key){if(isSc(p)){const h=scNotes(p).find(h=>h.s===key);return h&&h.cond||null}return isRk(p)?((p.pads[key>>10]||{}).cond||[])[key&1023]||null:((p&&(isSk(p)?p.cond:p.shotCond))||[])[key]||null}
 function skScopeCond(id){const p=MX.slots[id],at=skScope(id),lv=vkOf(p)?.levels;if(at.all&&lv)return {at,c:p.acond||{}};if(at.chop!=null)return {at,c:(p.ccond||[])[at.chop]||{}};return {at,c:at.map(s=>skCondAt(p,s)).find(Boolean)||{}}}
 // the rule each lit place plays by (a slicer's and a chopper's: the track's, a chop's and its own, merged as they play)
 const vyRuleOf=p=>{const C=vkOf(p)?.levels?vcConds(p)||[]:null;return x=>(C?C[x]:skCondAt(p,x))||{}};
 // the card's hits' rules: {ab: the Plays on they have, w: their chances}, more than one of either: mixed
 function vyRules(id){const p=MX.slots[id],at=skScope(id),R=vyRuleOf(p),C=at.length||!vkOf(p)?.levels?at.map(R):[{...(p.acond||{}),...(at.chop!=null?(p.ccond||[])[at.chop]:{})}];
  return {ab:new Set(C.map(c=>Array.isArray(c.ab)?c.ab.join(':'):c.ab||'every')),w:new Set(C.map(c=>c.w??1))}}
 // the lit places Fill moves: played only in fills or outside them, or with an effect that is
 const vyFilled=p=>{const R=vyRuleOf(p),f=x=>x==='fill'||x==='nofill';return vkOf(p).lit(p).filter(x=>{const c=R(x);return f(c.ab)||f(c.sab)||(window.SLICETUNE?SLICETUNE.fxList(c):[]).some(e=>f(e.ab))})};
 // Loops: where the card's hits play, loop by loop: {n, more, total, loops: [{on, alt, fx: how many}], silent: lit places
 // that never do}
 function vyLoops(id){const p=MX.slots[id],o=vkOf(p),at=skScope(id),lit=o.lit(p),{n,more}=o.loops(p),heard=new Set();
  const loops=Array.from({length:n},(_,k)=>{const P=o.pass(p,k),x={on:0,alt:0,fx:0};lit.forEach(s=>{if(P(s).on)heard.add(s)});at.forEach(s=>{const h=P(s);if(h.on)x[h.on]++;if(h.fx)x.fx++});return x});
  return {n,more:!!more,total:at.length,loops,silent:more?[]:lit.filter(s=>!heard.has(s)&&!(o===VK.rack&&(p.pads[s>>10].mute||!p.pads[s>>10].sample)))}}
 function skVaryHTML(id){const p=MX.slots[id],o=vkOf(p);if(!o)return'';const T=window.SLICETUNE,{at,c}=skScopeCond(id),vc=o===VK.chop,W=n=>`${n} ${o.word}${n===1?'':'s'}`,R=vyRules(id);
  const device=TR.card,num=(key,label)=>TR.num(id,key,label);
  const chooser=(key,label,tip,opts,cur)=>`<label class="rvtype" title="${esc(tip)}">${label}<select data-${key}="${id}" aria-label="${label}">${opts.map(([v,l])=>`<option value="${v}"${String(v)===String(cur)?' selected':''}>${l}</option>`).join('')}</select></label>`;   // (words: a menu; numbers are drag numbers)
  const mixed=R.ab.size>1,abv=mixed?'':[...R.ab][0]||'every',off=at.length||o.levels?'':' disabled';   // (a chop or a track without a hit yet can still have its rule)
  const plays=chooser('skvab','Plays on',`which loops these ${o.word}s play on: loop a of every b, only the fill (Movement), or all but it. On the others ${o.levels?`${vc?'another chop':'another layer that sounds there'} plays instead`:'a hit rests'}`,[...(mixed?[['','Mixed']]:[]),['every','Every loop'],...(o.plays||(T?T.PLAYS:[])).map(([a,b])=>[a+':'+b,`Loop ${a} of ${b}`]),['fill','Only in fills'],['nofill','Outside fills']],abv).replace('<select',`<select${off}`).replace('value=""','value="" disabled');
  const swap=o.levels&&c.sw>0,rows=[...o.fx,...(swap?['swap']:[])],RN={repeat:'Repeat',reverse:'Reverse',glideup:'Glide up',glidedown:'Glide down',stutter:'Stutter',pitch:'Pitch',swap:'Swap chop'};   // (Swap chop: only where a mix has it)
  const on=k=>{if(k==='swap')return true;const e=skFxRow(id,k);return !!e&&e.fw!==0},inh=k=>k!=='swap'&&o.levels&&!at.all&&!skFxOwn(id,k)&&!!skFxInh(id,k);
  const effect=!rows.length?''
   :`<div class="skfx">${rows.map(k=>`<div class="skfxrow${on(k)?'':' off'}${inh(k)?' inh':''}" data-skfxk="${k}" title="${inh(k)?'as every hit has it (the track\'s): change it here for this one alone; double-click its chance to take this one\'s own off':''}"><b>${RN[k]}</b>${num('skvc_'+k,'')}<span class="skfxloop">loop ${num('skva_'+k,'')} of ${num('skvb_'+k,'')}</span><span class="skfxamt">${k.startsWith('glide')?num('skvgd_'+k,''):k==='stutter'?num('skvn',''):k==='pitch'?num('skvps',''):''}</span></div>`).join('')}</div>`;   // (one grid: name, chance, its loops, its amount)   // (every effect, its own row: a chance (0: off), its own loops, its amount)
  const hasFx=c=>!!(c&&(c.fx||c.sw||c.ab||c.w!=null)),opt=(v,l,dot,s)=>`<option value="${v}"${s?' selected':''}>${esc(l)}${dot?' •':''}</option>`,list=o.picks?o.picks(p):[];   // (the title picks what the card edits: every hit, one, a pad, a layer or a chop, the selected ones; a dot: rules on it)
  const same=!at.all&&at.chop==null&&list.find(x=>x.at.length===at.length&&x.at.every((s,i)=>s===at[i])),picked=!at.all&&at.chop==null&&!same;
  const pick=`<select class="skvtgt" data-skvtgt="${id}" aria-label="What these rules are for">${picked?opt('sel',`${at.length} selected ${o.word}${at.length===1?'':'s'}`,0,1):''}${opt('all',`All ${o.word}s`,o.levels?hasFx(p.acond):0,at.all)}${vc?vcChops(p).map((x,j)=>opt('c:'+j,'Chop '+vcKeyName(j),hasFx((p.ccond||[])[j]),at.chop===j)).join(''):list.map(x=>opt(x.v,x.label,x.at.some(s=>hasFx(skCondAt(p,s))),x===same)).join('')}</select>`;
  const steps=device('steps',`<b class="trfxlabel" title="the ${o.word}s selected in the grid, else ${vc?'the selected chop (every hit of it), else ':''}all of them">${pick}</b><div class="skcols"><div class="skrule">${plays}${num('skvw','Chance')}</div>${effect}</div>`,at.length>0||at.chop!=null);
  // Fill never stands alone: with nothing playing by it, what it is for is a button right under it (one undo step)
  const F=+p[o.fill]||0,by=vyFilled(p),whose=at.chop!=null?`chop ${vcKeyName(at.chop)}`:at.all?at.length===1?`the ${o.word}`:`the last ${o.word}`:same?same.label.replace(/^B/,'b'):`${at.length} selected`;
  const need=!at.length?'':!by.length?`<button type="button" class="tbtn skvfix${F?' idle':''}" data-skvfix="${id}:rule" title="no ${o.word} plays by the fill yet: this has ${esc(whose)} play only in fills${F?'':', every 4 loops'}. To choose others, select them in the grid first, or set their Plays on">Play ${esc(whose)} only in fills</button>`
   :!F?`<button type="button" class="tbtn skvfix need" data-skvfix="${id}:on" title="${W(by.length)} ${by.length===1?'plays':'play'} by the fill, and there is none while it is off">Fill is off: set every 4 loops</button>`:'';
  const chancy=o.random?o.random(p):vyRandom(p,vyConds(p))||(p.pitch||[]).some(x=>x&&(vyPart(x.w)||x.alts&&x.alts.length));   // (a melody's notes are drawn by it too)
  const move=device('move',`<b class="trfxlabel">Movement <button type="button" class="tbtn trdie" data-skvdie="${id}" aria-label="New draw" ${chancy?'':'disabled '}title="${chancy?'a new draw of everything left to chance, for the whole track (what is placed stays)':'a new draw: nothing here is left to chance yet (a Chance under 100 % is)'}">${TR.DIE}</button></b>${o.move.map(([k,l])=>num(k,l)).join('')}${num('skfill','Fill')}${need}`,!!(o.move.some(([k])=>TR.P[k].get(p,id))||F&&by.length||chancy));
  const Lp=vyLoops(id),says=!Lp.total&&!at.chop&&at.all?`Add a ${o.word} in the grid to set its rule.`:Lp.silent.length?`Silent steps ${Lp.silent.slice(0,6).map(s=>o===VK.rack?`${vyPad(p,s>>10)} ${(s&1023)+1}`:s+1).join(', ')}${Lp.silent.length>6?'…':''} · check loop rules, fills and chance.`:'';
  const cell=(x,k)=>`<span class="${x.on?'on':x.alt?'alt':''}${x.on&&x.on<Lp.total?' part':''}${x.fx?' fx':''}" title="Loop ${k+1} · ${x.on} of ${W(Lp.total)}${x.alt?` · ${o.alt} on ${x.alt}`:''}${x.fx?` · an effect on ${x.fx}`:''}">${Lp.n===1?x.on?'every loop':'never':k+1}</span>`;
  const key=(cls,l)=>Lp.loops.some(x=>cls==='alt'?x.alt&&!x.on:x[cls])?`<span class="skkey"><i class="${cls}"></i>${l}</span>`:'';
  const loops=device('loops',`<b class="trfxlabel" title="where these ${o.word}s play, loop by loop, as the mixer plays them. A loop is ${p.n||1} bar${(p.n||1)===1?'':'s'}; silent ones count too">Loops</b><div class="skloops">${Lp.total?Lp.loops.map(cell).join('')+(Lp.more?'<i title="drawn again each loop after these too">…</i>':''):''}</div>${key('alt',o.alt)}${key('fx','with an effect')}<span class="skvsay" role="status">${says}</span>`,Lp.total>0);
  return `<div class="trfxrail skvrail">${steps}${move}${o.feel?vyFeelHTML(id,p):''}${loops}</div>`}
 // the docks' numbers (TR.num), each edit kept as one (skSetCond, skSetTrackVar, mdEdited: saved, ↶ ↷, drawn)
 // (a number's run of changes is one undo step, another control's its own)
 let vyLast={k:'',t:0};const vyLive=(k,f)=>{const t=performance.now();if(vyLast.k!==k||t-vyLast.t>600)UN.t=0;vyLast={k,t};return f()},vyOnce=f=>{vyLast.k='';UN.t=0;const r=f();UN.t=0;return r};
 TR.P.skvw={min:0,max:100,step:1,def:100,unit:'pct',after:'skip',tip:'how often these play, of the loops they are on (100: always)',mixed:(p,id)=>vyRules(id).w.size>1,get:(p,id)=>Math.round(([...vyRules(id).w][0]??1)*100),put:(p,id,v)=>vyLive(id+':w',()=>vyRule(id,'w',v>=100?null:v/100))};
 // each effect's row in the card: its chance (skvc_<row>, 0: off), its loops (Loop skva_ of skvb_: 1 of 1 every loop), a
 // glide's semitones (skvgd_<row>, 1..12) and a stutter's repeats (skvn)
 var SK_FXDEF={repeat:{fx:'repeat'},reverse:{fx:'reverse'},glideup:{fx:'glide',gd:7},glidedown:{fx:'glide',gd:-7},stutter:{fx:'stutter',fxn:4},pitch:{fx:'pitch',ps:12}};
 // an effect's row on the card's target: its own, else (a chop, the selected steps) the track's it plays with (inherited)
 const skFxOwn=(id,k)=>(window.SLICETUNE?SLICETUNE.fxList(skScopeCond(id).c):[]).find(e=>SLICETUNE.fxKey(e)===k);
 const skFxInh=(id,k)=>{const p=MX.slots[id],at=skScope(id);return at.all||!p?null:(window.SLICETUNE?SLICETUNE.fxList(p.acond):[]).find(e=>SLICETUNE.fxKey(e)===k)||null};
 const skFxRow=(id,k)=>skFxOwn(id,k)||skFxInh(id,k);
 const skFxPut=(id,k,f)=>{const sc=skScope(id),own=skFxOwn(id,k),inh=!own&&skFxInh(id,k);   // (a chop's or the steps' own row starts as the one it inherits; 0 there: off for it, kept)
  const r=skSetCond(id,sc,{_fx:{put:[k,inh?Object.assign({},inh,f):f],keep:!!vkOf(MX.slots[id])?.levels&&!sc.all}}),e=skFxRow(id,k),on=!!e&&e.fw!==0;
  document.querySelectorAll(`#treditor .skfxrow[data-skfxk="${k}"]`).forEach(el=>{el.classList.toggle('off',!on);el.classList.toggle('inh',!sc.all&&!skFxOwn(id,k)&&!!skFxInh(id,k))});return r};   // (a row on while its chance is over 0)
 // Swap chop: on its loops (sab), at its chance (sw), another chop plays the step; a chance saved before (w: its own
 // sound's) reads as 1 - w until it is changed
 TR.P.skvc_swap={min:0,max:100,step:5,def:0,unit:'pct',after:'skip',tip:'how often another chop plays these steps instead of their own, on the loops it may (0: never)',get:(p,id)=>{const c=skScopeCond(id).c;return Math.round((c.sw!=null?c.sw:c.w!==undefined?1-c.w:0)*100)},put:(p,id,v)=>skSetCond(id,skScope(id),{sw:v>0?v/100:null,w:null})};
 TR.P.skva_swap={min:1,max:8,step:1,def:1,unit:'',after:'skip',tip:'the loop of every few it swaps on',get:(p,id)=>{const c=skScopeCond(id).c;return Array.isArray(c.sab)?c.sab[0]:1},put:(p,id,v)=>{const c=skScopeCond(id).c,b=Array.isArray(c.sab)?c.sab[1]:1,B=Math.max(b,v),sw=c.sw!=null?c.sw:c.w!==undefined?1-c.w:null;skSetCond(id,skScope(id),{sw,w:null,sab:B>=2?[Math.min(v,B),B]:null})}};
 TR.P.skvb_swap={min:1,max:8,step:1,def:1,unit:'',after:'skip',tip:'every how many loops (1: every loop)',get:(p,id)=>{const c=skScopeCond(id).c;return Array.isArray(c.sab)?c.sab[1]:1},put:(p,id,v)=>{const c=skScopeCond(id).c,a=Array.isArray(c.sab)?c.sab[0]:1,sw=c.sw!=null?c.sw:c.w!==undefined?1-c.w:null;skSetCond(id,skScope(id),{sw,w:null,sab:v>=2?[Math.min(a,v),v]:null})}};
 ['repeat','reverse','glideup','glidedown','stutter','pitch'].forEach(k=>{
  TR.P['skvc_'+k]={reset:(p,id)=>{const sc=skScope(id);if(sc.all)skFxPut(id,k,{fw:0});else skSetCond(id,sc,{_fx:{drop:k}});skDockPaint(id)},min:0,max:100,step:5,def:0,unit:'pct',after:'skip',tip:'how often this effect comes on the passes it may (0: off)',get:(p,id)=>{const e=skFxRow(id,k);return e?Math.round((e.fw==null?1:e.fw)*100):0},put:(p,id,v)=>skFxPut(id,k,{fw:v>=100?null:v/100})};
  TR.P['skva_'+k]={min:1,max:8,step:1,def:1,unit:'',after:'skip',tip:'the loop of every few it comes on',get:(p,id)=>{const e=skFxRow(id,k);return e&&Array.isArray(e.ab)?e.ab[0]:1},put:(p,id,v)=>{const e=skFxRow(id,k),b=e&&Array.isArray(e.ab)?e.ab[1]:1;const B=Math.max(b,v);skFxPut(id,k,{fw:e?e.fw:null,ab:B>=2?[Math.min(v,B),B]:null})}};
  TR.P['skvb_'+k]={min:1,max:8,step:1,def:1,unit:'',after:'skip',tip:'every how many loops (1: every loop)',get:(p,id)=>{const e=skFxRow(id,k);return e&&Array.isArray(e.ab)?e.ab[1]:1},put:(p,id,v)=>{const e=skFxRow(id,k),a=e&&Array.isArray(e.ab)?e.ab[0]:1;skFxPut(id,k,{fw:e?e.fw:null,ab:v>=2?[Math.min(a,v),v]:null})}};
  if(k.startsWith('glide'))TR.P['skvgd_'+k]={min:1,max:12,step:1,def:7,unit:'st',after:'skip',fmt:v=>`${v} st`,tip:`how far it glides ${k==='glideup'?'up':'down'} over the hit, a step at a time, on the key's notes while Tune is on`,get:(p,id)=>{const e=skFxRow(id,k);return e?Math.abs(e.gd||7):7},put:(p,id,v)=>{const e=skFxRow(id,k);skFxPut(id,k,{fw:e?e.fw:null,gd:(k==='glideup'?1:-1)*v})}}});
 TR.P.skvps={min:-12,max:12,step:1,def:12,unit:'st',after:'skip',fmt:v=>`${v>0?'+':'−'}${Math.abs(v)} st`,tip:'how far the hit is moved, up or down (in the key while Tune is on)',get:(p,id)=>{const e=skFxRow(id,'pitch');return e&&e.ps?e.ps:12},put:(p,id,v)=>{const e=skFxRow(id,'pitch'),was=e&&e.ps?e.ps:12;if(!v)v=was>0?-1:1;skFxPut(id,'pitch',{fw:e?e.fw:null,ps:v})}};   // (never 0: through it, the other way)
 TR.P.skvn={min:2,max:4,step:1,def:4,unit:'',after:'skip',fmt:v=>`×${v}`,tip:'how many times the stutter plays the chop\'s start',get:(p,id)=>{const e=skFxRow(id,'stutter');return e&&e.fxn||4},put:(p,id,v)=>{const e=skFxRow(id,'stutter');skFxPut(id,'stutter',{fw:e?e.fw:null,fxn:v})}};
 TR.P.skvary={min:-100,max:100,step:1,def:0,unit:'',after:'skip',tip:'0: the chops as placed · turn left: each loop a few steps take another chop and keep it (slow change) · turn right: they jump around for that loop only (100: a new order every loop)',get:p=>skTrack(p).vary,put:(p,id,v)=>skSetTrackVar(id,'vary',v)};
 TR.P.skdrift={min:0,max:50,step:1,def:0,unit:'pct',after:'skip',tip:'each loop the density moves up to this far either way: the strongest steps always play, the weakest come and go',get:p=>skTrack(p).drift,put:(p,id,v)=>skSetTrackVar(id,'drift',v)};
 const SK_FILLS=[0,2,4,8];
 TR.P.skfill={min:0,max:3,step:1,def:0,unit:'',after:'skip',fmt:v=>SK_FILLS[v]?`every ${SK_FILLS[v]} loops`:'off',tip:'the last of every so many loops is the fill: what plays only in fills, or outside them, follows it',get:p=>Math.max(0,SK_FILLS.indexOf(+p[vkOf(p)?.fill]||0)),put:(p,id,v)=>vyLive(id+':fill',()=>vyFill(id,SK_FILLS[v]||0))};
 // Esc, not typing: a chop's target let go, the card back on every hit
 document.addEventListener('keydown',e=>{if(e.key!=='Escape'||!MX.vcSel)return;const t=e.target;if(t&&(t.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName||'')))return;const id=MX.vcSel.id;MX.vcSel=null;document.querySelectorAll(`[data-vcsec^="${CSS.escape(id)}:"].sel,[data-vcrow^="${CSS.escape(id)}:"].sel`).forEach(el=>el.classList.remove('sel'));skDockPaint(id)},true);
 // the open Variations or Pitch dock drawn again when the lane's selection changes (skPaintSel)
 function skDockPaint(id){if(TR.selected!==id||!TR.editorOpen||!(TR.mode==='vary'||TR.mode==='pitch'&&MX.pr&&MX.pr.melody&&MX.pr.id===id))return;const d=document.getElementById('treditor');if(!d)return;const back=TR.retainFocus(d),x=d.querySelector('.trfxrail')?.scrollLeft||0;d.innerHTML=TR.mode==='vary'?skVaryHTML(id):mdHTML(id);TR.refresh(d);back();if(x)d.querySelector('.trfxrail').scrollLeft=x}
 // ---- the Variations' edits, for whichever editor calls them (the dock below; CRATE.skSetCond, CRATE.skSetTrackVar).
 // skSetCond (any kind): each of steps (lit ones of the cycle) gets patch on its condition (a field null: it goes, {w, ab, fx, fw,
 // fxn}; patch null: the condition goes); skSetTrackVar: fill (0, 2, 4, 8), vary (-100..100), drift (0..50) or pseed
 // ('new': a new draw). Each kept as one edit (skChanged); -> whether anything changed
 // a condition patched: each field of patch (null: it goes), or patch._fx an effect added ({add: {fx, ...}}), taken out
 // ({rm: kind}) or one of its fields set ({set: [kind, field, value or null]}); -> it cleaned (cleanCond), or null
 function skCondPatch(c0,patch){const T=window.SLICETUNE;if(patch===null)return null;let c=Object.assign({},c0||{});
  if(patch&&patch._fx){const op=patch._fx;let L=(T?T.fxList(c):[]).map(e=>Object.assign({},e));if(op.add&&!L.some(e=>e.fx===op.add.fx))L.push(Object.assign({},op.add));if(op.rm)L=L.filter(e=>e.fx!==op.rm);
   if(op.set){const e=L.find(e=>e.fx===op.set[0]);if(e){if(op.set[2]==null)delete e[op.set[1]];else e[op.set[1]]=op.set[2]}}
   if(op.put){const [k,f]=op.put,i=L.findIndex(e=>T.fxKey(e)===k);let e=i>=0?L[i]:Object.assign({},SK_FXDEF[k]||{fx:k});   // (a row: its numbers; its chance 0, it is off)
    for(const [x,v] of Object.entries(f)){if(v==null)delete e[x];else e[x]=v}if(e.fw===0&&!op.keep){if(i>=0)L.splice(i,1)}else if(i<0)L.push(e)}
   if(op.drop)L=L.filter(e=>T.fxKey(e)!==op.drop);   // (a row of its own taken off: it inherits again)
   delete c.fw;delete c.fxn;delete c.gd;if(L.length)c.fx=L;else delete c.fx}
  else{for(const [k,v] of Object.entries(patch||{})){if(v===null||v===undefined)delete c[k];else c[k]=v}if(!Array.isArray(c.fx)){if(c.fx!=='glide')delete c.gd;if(!c.fx){delete c.fw;delete c.fxn}else if(c.fx!=='stutter')delete c.fxn}}
  return T?T.cleanCond(c):c}
 // THE RULE (Colin): "user can manually disable effects and that's it, never reset". Only the user editing a value
 // (here, or ⌘Z / ⌘⇧Z of such an edit) changes, zeroes or clears a Variations value: the track's (p.acond), a chop's
 // (p.ccond, kept on its key), a step's (p.cond, kept while its note comes and goes) or Movement's. Not a deal, Generate,
 // density, Find or Clear chops, a chop's own edit, a waveform made again, a saved default, a migration or a reload.
 function skSetCond(id,steps,patch){const p=MX.slots[id];if(isRk(p))return rkSetCond(id,steps,patch);if(vkOf(p)===VK.shot)return osSetCond(id,steps,patch);if(isSc(p))return scSetCond(id,steps,patch);if(!isSk(p))return false;const cyc=(p.n||1)*(p.res||16);
  if(steps&&steps.all){const was=JSON.stringify(p.acond||null),c=skCondPatch(p.acond,patch);if(c)p.acond=c;else delete p.acond;if(JSON.stringify(p.acond||null)===was)return false;skChanged(id);return true}   // (the track's own)
  if(steps&&steps.chop!=null&&skIsVC(p)){const j=steps.chop,n=vcChops(p).length;if(!(j>=0&&j<n))return false;const was=JSON.stringify(p.ccond||null),cc=Array.from({length:Math.max(n,(p.ccond||[]).length)},(_,i)=>(p.ccond||[])[i]||null);   // (a chop's condition: every hit of it)
   cc[j]=skCondPatch(cc[j],patch);while(cc.length&&!cc[cc.length-1])cc.pop();if(cc.length)p.ccond=cc;else delete p.ccond;   // (on its key, no empties after the last)
  if(JSON.stringify(p.ccond||null)===was)return false;skChanged(id);return true}
  const at=[...steps].map(Number).filter(s=>s>=0&&s<cyc&&p.seq[s]>=0);if(!at.length)return false;
  const was=JSON.stringify(skCond(p)||null);
  at.forEach(s=>skPutCond(p,s,skCondPatch((p.cond||[])[s],patch)));
  skCondTidy(p);if(JSON.stringify(skCond(p)||null)===was)return false;skChanged(id);return true}
 // Sample Chops': each of the notes that start on steps its rule patched so ({ab, w}: no effects)
 function scSetCond(id,steps,patch){const p=MX.slots[id],at=new Set([...steps].map(Number)),was=JSON.stringify(p.taps);PAT.tapsIn(p).forEach(n=>{if(!at.has(n.s))return;const c=skCondPatch(n.c,patch),k=c&&lane.rule({c});if(k)n.c=k;else delete n.c});
  if(JSON.stringify(p.taps)===was)return false;lane.done(id);return true}
 // a rack's: each of keys (pad * 1024 + step, a lit hit) its pad's condition there patched as skSetCond does
 function rkSetCond(id,keys,patch){const p=MX.slots[id];if(!isRk(p))return false;const cyc=16*(p.n||1),T=window.SLICETUNE,was=JSON.stringify(p.pads.map(x=>rkCondOf(x,cyc)||null));
  [...keys].map(Number).forEach(key=>{const x=p.pads[key>>10],st=key&1023;if(!x||!(x.steps||[]).includes(st)||st>=cyc)return;let c=null;
   if(patch!==null)c=skCondPatch((x.cond||[])[st],patch);
   if(!c&&!Array.isArray(x.cond))return;if(!Array.isArray(x.cond))x.cond=new Array(cyc).fill(null);while(x.cond.length<cyc)x.cond.push(null);x.cond[st]=c;
   const k2=rkCondOf(x,cyc);if(k2)x.cond=k2;else delete x.cond});
  if(JSON.stringify(p.pads.map(x=>rkCondOf(x,cyc)||null))===was)return false;MX._pgKeep=id;rkChanged(id);return true}   // (no hit moved: the grid's selection stays)
 function skSetTrackVar(id,key,value){const p=MX.slots[id];if(!isSk(p)&&!isRk(p)&&!isSc(p))return false;const was=JSON.stringify(skTrack(p));
  if(key==='fill'){const v=+value;if([2,4,8].includes(v))p.fill=v;else delete p.fill}
  else if(key==='vary'){const v=Math.max(-100,Math.min(100,Math.round(+value)||0));if(v)p.vary=v;else delete p.vary}
  else if(key==='drift'){const v=Math.max(0,Math.min(50,Math.round(+value)||0));if(v)p.drift=v;else delete p.drift}
  else if(key==='pseed'){const v=value==='new'?1+Math.floor(Math.random()*2147483646):Math.round(+value);if(v>1)p.pseed=v;else delete p.pseed}
  else return false;
  if(JSON.stringify(skTrack(p))===was)return false;if(isSc(p))lane.done(id);else if(isRk(p)){MX._pgKeep=id;rkChanged(id)}else skChanged(id);return true}
 // a one-shot's: each of steps (lit ones) its rule in p.shotCond ({ab, w}) patched so
 const osDone=()=>{save();markSave();draw();refits()};
 function osSetCond(id,steps,patch){const p=MX.slots[id],was=JSON.stringify(p.shotCond||null),C=Array.from({length:16*(p.n||1)},(_,s)=>p.shotCond?.[s]||null);
  [...steps].map(Number).forEach(s=>{if(!(p.steps||[]).includes(s))return;const c={...C[s]};['ab','w'].forEach(k=>{if(patch&&!(k in patch))return;const v=patch&&patch[k];if(v==null||k==='w'&&v>=1)delete c[k];else c[k]=v});C[s]=Object.keys(c).length?c:null});
  if(C.some(Boolean))p.shotCond=C;else delete p.shotCond;if(JSON.stringify(p.shotCond||null)===was)return false;osDone();return true}
 // the card's Plays on (key ab) or Chance (w) for what it edits, v null: every loop, always. On a slicer or a chopper it is
 // kept where the card stands (the track's own rule, the chop's, the steps'), and nothing under it says otherwise after; a
 // looser rule than the one over it cannot be said there, so then that one is given to each of the other steps instead: they
 // play as they did
 function vyRule(id,key,v){const p=MX.slots[id],o=vkOf(p),at=skScope(id);if(!o)return false;if(!o.levels)return skSetCond(id,at,{[key]:v});
  const T=window.SLICETUNE,was=JSON.stringify([p.acond||null,p.ccond||null,p.cond||null]),put=(c,x)=>{const q={...(c||{})};if(x==null)delete q[key];else q[key]=x;return T?T.cleanCond(q):q};
  const own=(s,x)=>skPutCond(p,s,put((p.cond||[])[s],x)),track=x=>{const c=put(p.acond,x);if(c)p.acond=c;else delete p.acond},chop=(j,x)=>{const C=Array.from({length:Math.max(j+1,(p.ccond||[]).length)},(_,i)=>(p.ccond||[])[i]||null);C[j]=put(C[j],x);while(C.length&&!C[C.length-1])C.pop();if(C.length)p.ccond=C;else delete p.ccond};
  const over=!at.all&&v==null&&((p.acond||{})[key]!=null||at.chop==null&&at.some(s=>((p.ccond||[])[p.seq[s]]||{})[key]!=null));
  if(over){const R=vyRuleOf(p),In=new Set(at),rest=o.lit(p).filter(s=>!In.has(s)).map(s=>[s,R(s)[key]]);rest.forEach(([s,x])=>own(s,x))}
  if(at.all||over){track(at.all?v:null);(p.ccond||[]).slice().forEach((c,j)=>{if(c)chop(j,null)})}
  if(at.all)(p.cond||[]).forEach((c,s)=>{if(c)own(s,null)});else{if(at.chop!=null)chop(at.chop,v);at.forEach(s=>own(s,at.chop!=null?null:v))}
  skCondTidy(p);if(JSON.stringify([p.acond||null,p.ccond||null,p.cond||null])===was)return false;skChanged(id);return true}
 // Plays on, from the card: a fill rule brings Fill with it (every 4 loops) when it is off
 function vyPlays(id,ab){const p=MX.slots[id],f=vkOf(p).fill;if((ab==='fill'||ab==='nofill')&&!p[f])p[f]=4;return vyRule(id,'ab',ab)}
 // with nothing selected and more than one hit, what the button under Fill takes: the end of the pattern, as the grid's
 // selection (a rack's: every pad there; a chopper's: the whole note); null: what the card edits
 function vyEnd(id){const p=MX.slots[id],o=vkOf(p),at=skScope(id);if(!at.all||at.length<2)return null;const st=x=>o===VK.rack?x&1023:x;let s=Math.max(...at.map(st)),a=at.filter(x=>st(x)===s);
  if(o===VK.chop)while(s>0&&p.seq[s-1]===p.seq[s]&&!(p.nst||[])[s])a.push(--s);if(o.cells)return new Set(a.flatMap(x=>o.cells(p,x)));return new Set(a.map(x=>o.place?o.place(x):x))}
 // Fill every n loops (0: off). While nothing plays by it, the button under it (vyEnd) says what it is for and does it (a
 // one-shot keeps no Fill until a hit plays by it)
 function vyFill(id,n){const p=MX.slots[id];if(vkOf(p)!==VK.shot)return skSetTrackVar(id,'fill',n);if(n)p.shotFill=n;else delete p.shotFill;osDone();return true}
 // the Human touch button's amounts (Timing, Velocity): the one place that has them
 const TOUCH={shotTime:.35,shotDynamics:.6};
 // ---- Feel: swing, and timing and velocity varied by a seed of their own (p.shotSwing, shotTime, shotDynamics, feelSeed)
 function vyFeelHTML(id,p){
  const feel=BLEND.shotFeel(p);
  const slider=(key,label,max,tip)=>{
   const v=Math.round((feel[key]||0)*100);
   return `<label class="osfeel" title="${tip}">${label}
    <input type="range" min="0" max="${max}" step="1" value="${v}" data-osfeel="${id}" data-feelkey="${key}" aria-label="${label}">
    <output>${v}%</output></label>`;
  };
  return TR.card('feel',`<b class="trfxlabel">Feel <button class="tbtn trdie" type="button" data-osnewfeel="${id}" aria-label="New feel" title="Change timing and velocity variation. Hit chances stay the same." ${feel.shotTime||feel.shotDynamics?'':'disabled'}>${TR.DIE}</button></b>
   ${slider('shotSwing','Swing',40,'Delay every second grid step by this fraction of a step.')}
   ${slider('shotTime','Timing',100,'Vary timing by up to 12 ms. Each hit keeps its offset each time around.')}
   ${slider('shotDynamics','Velocity',100,'Vary levels by up to 15% around the strengths in the grid.')}
   <div class="ostouch"><button type="button" class="tbtn" data-ostouch="${id}" ${Object.keys(TOUCH).every(k=>feel[k]===TOUCH[k])?'disabled':''} title="As a hand plays it: Timing ${Math.round(TOUCH.shotTime*100)}% and Velocity ${Math.round(TOUCH.shotDynamics*100)}%, drawn anew. The swing stays.">Human touch</button>${vkOf(p)?.groove?`<label title="Its notes follow the Master Groove, where the mix has one-shots, pads and notes follow it (beside Master Groove)."><input type="checkbox" data-scgh="${id}" ${p.gh?'checked':''}> Master Groove</label>`:''}</div>`,!!Object.keys(feel).length);
 }
 function vyFeelSave(id){
  const p=MX.slots[id],entry=MX.hist[id]?.[MX.hpos[id]];
  if(isSc(p)){lane.keep(id);markSave();return}
  if(entry&&(isSk(entry)||entry.sample)){
   const feel=BLEND.shotFeel(p);
   for(const k of ['shotSwing','shotTime','shotDynamics','feelSeed']){
    if(k in feel)entry[k]=feel[k];else delete entry[k];
   }
  }
  save();markSave()
 }
 function vyFeelSet(t){
  const {osfeel:id,feelkey:key}=t.dataset,p=MX.slots[id];
  if(!p||!['shotSwing','shotTime','shotDynamics'].includes(key))return;
  if(+t.value)p[key]=+t.value/100;else delete p[key];
  t.nextElementSibling.textContent=t.value+'%';
  t.closest('.trdev').querySelector('[data-osnewfeel]').disabled=!(p.shotTime||p.shotDynamics);
 }
 {L.addEventListener('change',e=>{if(st.tab!=='M')return;const t=e.target,ds=t.dataset||{};
   if(ds.skvtgt){const id=ds.skvtgt,v=t.value;if(v==='all'){MX.vcSel=null;MX.skSel=null}else if(v.startsWith('c:')){MX.skSel=null;MX.vcSel={id,j:+v.slice(2)}}else{const o=vkOf(MX.slots[id]),x=o?.picks&&o.picks(MX.slots[id]).find(x=>x.v===v);if(x)skSetSel(id,new Set(x.at.flatMap(s=>o.cells?o.cells(MX.slots[id],s):[o.place?o.place(s):s])))}skPaintSel(id);skDockPaint(id);draw();return}   // (the card's target, from its title)
   if(ds.skvab){const v=t.value;if(v)vyOnce(()=>vyPlays(ds.skvab,v==='every'?null:v==='fill'||v==='nofill'?v:v.split(':').map(Number)));return}
   if(ds.scgh){const p=MX.slots[ds.scgh];if(t.checked)p.gh=1;else delete p.gh;vyOnce(()=>vyFeelSave(ds.scgh));return}
   if(ds.osfeel){vyFeelSet(t);const p=MX.slots[ds.osfeel];if(!p.shotTime&&!p.shotDynamics)delete p.feelSeed;vyFeelSave(ds.osfeel)}});
  L.addEventListener('input',e=>{if(st.tab==='M'&&e.target.dataset?.osfeel)vyFeelSet(e.target)});
  L.addEventListener('click',e=>{if(st.tab!=='M'||!e.target.closest)return;const b=e.target.closest('[data-skvdie],[data-skvfix],[data-osnewfeel],[data-ostouch]');if(!b)return;const ds=b.dataset;
   if(ds.skvdie)vyOnce(()=>vkOf(MX.slots[ds.skvdie]).draw(ds.skvdie));
   else if(ds.ostouch){const p=MX.slots[ds.ostouch];Object.assign(p,TOUCH,{feelSeed:2+Math.floor(Math.random()*2147483645)});vyOnce(()=>vyFeelSave(ds.ostouch));skDockPaint(ds.ostouch)}
   else if(ds.osnewfeel){const p=MX.slots[ds.osnewfeel];p.feelSeed=(p.feelSeed||1)%2147483647+1;vyOnce(()=>vyFeelSave(ds.osnewfeel));skDockPaint(ds.osnewfeel)}
   else{const [id,what]=ds.skvfix.split(':');vyOnce(()=>{if(what==='on')return vyFill(id,4);const at=vyEnd(id);if(at)skSetSel(id,at);vyPlays(id,'fill')})}});
  // scroll over a lit step (or over the selection): its chance (the selection's) 10% up or down; the cell's dimming shows it
  let acc=0;
  L.addEventListener('wheel',e=>{if(st.tab!=='M'||!e.target.closest)return;const c=e.target.closest('[data-skcell]');if(!c)return;const [id,j,k]=c.dataset.skcell.split(':'),p=MX.slots[id];if(!isSk(p)||p.seq[+k]!==+j)return;e.preventDefault();
   acc+=e.deltaY;if(Math.abs(acc)<20)return;const d=acc<0?0.1:-0.1;acc=0;const sel=skSel(id),at=sel.has(+k)?[...sel]:[+k];
   at.filter(s=>p.seq[s]>=0).forEach(s=>{const c0=(p.cond||[])[s]||{},w=Math.round(Math.max(0,Math.min(1,(c0.w===undefined?1:c0.w)+d))*10)/10;skPutCond(p,s,window.SLICETUNE?window.SLICETUNE.cleanCond(Object.assign({},c0,{w})):Object.assign({},c0,{w}))});
   skCondTidy(p);skChanged(id)},{passive:false});
 }
 return {skVaryHTML,skDockPaint,skSetCond,rkSetCond,skSetTrackVar,vyLoops};
};
