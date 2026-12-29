// DigitalCrate — the Mashup's one pattern model: every pattern kind's steps as one list of hits, and the grid's edits.
// A part of the Mashup in a file of its own (docs/plans/component-library.md, phase 4 step 1): studio.js calls
// MASHUP.pattern(hooks) beside the slicer's grid and gets back PAT. It needs no page: a part in, a part's fields out.
//
// A pattern, as PAT.of(p) reads it from a part's own fields (reading never writes them):
//   {kind: 'shot' (a one-shot, vox or pad) | 'rack' | 'slice' (a Step Slicer) | 'chop' (a Vocal Chopper) |
//    'schop' (Sample Chops' lane: its taps),
//    cyc: steps a cycle, steps: the steps the grid edits (a slicer's sequence as stored, else the cycle), res: steps a
//    bar, rows: lanes, mono: one hit a step at most (a hit put on a step takes it from any other lane),
//    hits: [hit…], keep: {place: {field: value}}}
//   a hit: {s: its step, len: its steps (a chopper's note; 1 elsewhere), lane: 0 (a one-shot), the pad, the layer or the
//    chop, v: its velocity (a pad's or a one-shot's strength; 1 elsewhere), and what the kind keeps on a hit: cond (its
//    rule, the Variations), chop (a slicer layer's chop there, its order), flam and pin (a rack pad's), gate (a
//    one-shot's), conds (a chopper note's rules, one a step, when any is set); tie (given to PAT.set only: the hit
//    goes on with a note of its lane that ends right before it, as a note cut by another does)}
//   keep: what waits at a place with no hit (a step's rule waits for its note to come back; a layer's order; a pad's
//    strength), by place: 's' for what a step holds on a mono grid, 'lane:s' for what a lane holds there
// PAT.set(p, pat) writes back into the kind's own fields, place by place, only what differs, each the way the kind's own
// edits wrote it (so PAT.set(p, PAT.of(p)) changes nothing, whatever shape the fields are in). A field left out of a hit
// or of keep is left as it is. The kind's tidy (skChanged, rkChanged) runs after, as it did after the edits.
// The edits (remove, move, duplicate, copy, paste, add, resize) take a pattern and the places they act on (a mono grid's
// steps, or 'lane:s') and give back {pat, sel} (the pattern to set, the steps or places to select), or null for none.
(window.MASHUP=window.MASHUP||{}).pattern=function({isSk,isRk,skIsVC,vcChops,vcStartsOf,vcNst,skIsOrder,skFixOrder,skPutCond,skPutChop}){
 const KIND=p=>!p||typeof p!=='object'?null:isRk(p)?'rack':isSk(p)?(skIsVC(p)?'chop':'slice'):Array.isArray(p.lines)?'schop':p.sample!=null?'shot':null;
 const clone=x=>x==null?x:JSON.parse(JSON.stringify(x)),same=(a,b)=>a===b||JSON.stringify(a??null)===JSON.stringify(b??null);
 // a cell is one lit step of one lane: {s, lane, start (a note begins there: a chopper's), and the kind's fields}
 // step fields: one a step on a mono grid (a slicer's or chopper's rule, a one-shot's gate and strength: p.vel, as a rack
 // pad's, only under 1); place fields: one a lane a step
 const STEP={shot:['gate','v','cond','manual'],rack:[],slice:['cond'],chop:['cond','wnote','wvel'],schop:['cond','d','vel']},PLACE={shot:[],rack:['v','flam','pin','cond'],slice:['chop'],chop:[],schop:[]};
 // what the kind's own removal of a hit leaves at its place (the rest it takes out with it)
 const WAIT={shot:[],rack:['cond'],slice:['cond','chop'],chop:['cond'],schop:[]};
 const WORD=['wnote','wvel'];   // (what a chopper of whole words keeps where a word starts: its note, how hard it is sung)
 // the kinds whose hits are notes of several steps, and what those keep where they start (Sample Chops': its semitones from its chop, its strength, 1 to 126, its rule)
 const HEAD={chop:WORD,schop:['d','vel','cond']},RUNS=k=>!!HEAD[k];
 const DEF={wnote:null,wvel:null,d:null,vel:null,v:1,flam:0,pin:0,cond:null,gate:null,manual:null};
 const MONO=k=>k!=='rack',key=(P,lane,s)=>P.mono?String(s):lane+':'+s;
 // a slicer layer's order as it plays (skOrder's repair, made here without writing it back): null when it has none
 const orderOf=(l,cyc)=>!l||!Array.isArray(l.order)?null:skIsOrder(l.order,cyc)?l.order:skFixOrder(l.order,cyc);
 // Sample Chops' lane: its bars, and its notes that play, in order (the later of two on a step, as it is played)
 const laneBars=p=>[1,2,4,8].includes(p.n)?p.n:2;
 const tapsIn=(p,cyc=16*laneBars(p))=>{const m=new Map();(Array.isArray(p.taps)?p.taps:[]).forEach(t=>{if(t&&Number.isInteger(t.s)&&t.s>=0&&t.s<cyc&&t.j>=0&&t.j<16)m.set(t.s,t)});return [...m.values()].sort((a,b)=>a.s-b.s)};
 // the part's pattern as cells (lit steps) and keep (what waits elsewhere), from its own fields
 function read(p){const kind=KIND(p);if(!kind)return null;const mono=MONO(kind),cells=new Map(),keep={},put=(k,f,v)=>{(keep[k]||(keep[k]={}))[f]=clone(v)};let P;
  if(kind==='shot'){const cyc=16*(p.n||1),steps=Array.isArray(p.steps)?p.steps:[],g=p.gate&&typeof p.gate==='object'?p.gate:{},vel=p.vel&&typeof p.vel==='object'?p.vel:{};P={kind,cyc,steps:cyc,res:16,rows:1,mono};
   steps.forEach(s=>{if(!cells.has(String(s)))cells.set(String(s),{s:+s,lane:0,start:true,gate:g[s]??null,v:vel[s]??1,manual:p.handVel?.[s]??null,cond:clone(p.shotCond?.[s]||null)})});
   Object.keys(g).forEach(k=>{if(!cells.has(k)&&g[k]!=null)put(k,'gate',g[k])});Object.keys(vel).forEach(k=>{if(!cells.has(k)&&vel[k]!=null)put(k,'v',vel[k])})}
  else if(kind==='rack'){const cyc=16*(p.n||1),pads=Array.isArray(p.pads)?p.pads:[];P={kind,cyc,steps:cyc,res:16,rows:pads.length,mono};
   pads.forEach((x,j)=>{const vel=x&&x.vel||{},fl=new Set(x&&x.flam||[]),pins=x&&x.pins||{},cond=Array.isArray(x&&x.cond)?x.cond:[],lit=new Set();
    ((x&&x.steps)||[]).forEach(s=>{const k=j+':'+s;lit.add(+s);if(!cells.has(k))cells.set(k,{s:+s,lane:j,start:true,v:vel[s]??1,flam:fl.has(s)?1:0,pin:pins[s]||0,cond:clone(cond[s]||null)})});
    Object.keys(vel).forEach(s=>{if(!lit.has(+s))put(j+':'+s,'v',vel[s])});fl.forEach(s=>{if(!lit.has(+s))put(j+':'+s,'flam',1)});
    Object.keys(pins).forEach(s=>{if(!lit.has(+s)&&pins[s])put(j+':'+s,'pin',pins[s])});cond.forEach((c,s)=>{if(c&&!lit.has(s))put(j+':'+s,'cond',c)})})}
  else if(kind==='schop'){const cyc=16*laneBars(p);P={kind,cyc,steps:cyc,res:16,rows:16,mono};
   const T=tapsIn(p,cyc);T.forEach((t,i)=>{const to=Math.min(t.s+Math.max(1,t.len|0),i+1<T.length?T[i+1].s:cyc);for(let s=t.s;s<to;s++)cells.set(String(s),{s,lane:t.j,start:s===t.s,...(s===t.s?{d:t.d||null,vel:t.v||null,cond:clone(t.c||null)}:{})})})}
  else{const cyc=(p.n||1)*(p.res||16),seq=Array.isArray(p.seq)?p.seq:[],cond=Array.isArray(p.cond)?p.cond:[],L=p.loops||[];
   P={kind,cyc,steps:seq.length,res:p.res||16,rows:kind==='chop'?vcChops(p).length:L.length,mono};
   const st=kind==='chop'?vcStartsOf(p):null,O=kind==='slice'?L.map(l=>orderOf(l,cyc)):[];
   seq.forEach((j,s)=>{if(!(j>=0))return;const c={s,lane:j,start:st?!!st[s]:true,cond:clone(cond[s]||null)};if(kind==='slice')c.chop=O[j]?O[j][s]:s;else if(p.words)WORD.forEach(f=>{const v=Array.isArray(p[f])?p[f][s]:null;if(v!=null)c[f]=v});cells.set(String(s),c)});
   cond.forEach((c,s)=>{if(c&&!cells.has(String(s)))put(String(s),'cond',c)});
   O.forEach((o,j)=>{if(o)o.forEach((c,s)=>{if(c!==s&&seq[s]!==j)put(j+':'+s,'chop',c)})})}
  return {P,cells,keep}}
 // the cells as hits (a chopper's notes joined: a cell that begins none goes on with the one before)
 function hitsOf(P,cells){const out=[],fields=[...STEP[P.kind],...PLACE[P.kind]];
  if(RUNS(P.kind)){const cs=[...cells.values()].sort((a,b)=>a.s-b.s);let h=null;
   cs.forEach(c=>{if(h&&!c.start&&h.lane===c.lane&&h.s+h.len===c.s){h.len++;h.conds.push(c.cond||null);return}h={s:c.s,len:1,lane:c.lane,v:1,conds:[c.cond||null]};HEAD[P.kind].forEach(f=>{if(c[f]!=null)h[f]=c[f]});out.push(h)});
   out.forEach(h=>{if(h.conds.some(Boolean))h.conds=clone(h.conds);else delete h.conds});return out}
  cells.forEach(c=>{const h={s:c.s,len:1,lane:c.lane,v:c.v??1};fields.forEach(f=>{const v=c[f];if(f==='v')return;if(f==='chop'){if(v!==undefined)h.chop=v}else if(v!=null&&v!==0)h[f]=clone(v)});out.push(h)});return out}
 // a pattern's hits as cells (each hit's steps; a later hit on a mono step takes it)
 function cellsOf(pat){const P=pat,cells=new Map(),fields=[...STEP[P.kind],...PLACE[P.kind]];
  (pat.hits||[]).forEach(h=>{for(let i=0;i<(h.len||1);i++){const s=h.s+i,c={s,lane:h.lane,start:i===0&&!h.tie};
   if(RUNS(P.kind)){c.cond=clone((h.conds||[])[i]||(i===0&&h.cond)||null);if(!i)HEAD[P.kind].forEach(f=>{if(h[f]!=null)c[f]=h[f]})}
   else fields.forEach(f=>{c[f]=f==='v'?h.v??1:f==='chop'?h.chop:clone(h[f]??DEF[f])});
   if(P.mono)cells.delete(String(s));cells.set(key(P,h.lane,s),c)}});return cells}
 const meta=P=>({kind:P.kind,cyc:P.cyc,steps:P.steps,res:P.res,rows:P.rows,mono:P.mono});
 function of(p){const r=read(p);return r?{...meta(r.P),hits:hitsOf(r.P,r.cells),keep:r.keep}:null}
 // what a place holds: its cell's fields, else what waits there (a field nothing says: undefined)
 function stepVal(cells,keep,s,f){const c=cells.get(String(s));return c?c[f]:(keep[String(s)]||{})[f]}
 function placeVal(P,cells,keep,lane,s,f){const c=cells.get(key(P,lane,s));return c&&c.lane===lane?c[f]:(keep[lane+':'+s]||{})[f]}
 // a chopper's notes as starts a step: a lit step begins one when it says so or the step before is not its chop's
 const startsOf=(cells,n)=>Array.from({length:n},(_,s)=>{const c=cells.get(String(s));if(!c)return false;const b=cells.get(String(s-1));return c.start||!b||b.lane!==c.lane});
 // ---- writing back, the kind's own way
 function set(p,pat){const r=read(p);if(!r||!pat||pat.kind!==r.P.kind)return false;const P=r.P,K=P.kind,A=r.cells,B=cellsOf({...pat,mono:P.mono,kind:K}),KA=r.keep,KB=pat.keep||{};let n=0;
  // (Sample Chops: a note that is as it was stays the tap it was; those past the lane's end wait there)
  if(K==='schop'){const was=tapsIn(p,P.cyc),at=new Map(was.map(t=>[t.s,t])),eff=new Map(hitsOf(P,A).map(h=>[h.s,h])),alike=(a,b)=>!!a&&a.lane===b.lane&&a.len===b.len&&(a.d||0)===(b.d||0)&&(a.vel||0)===(b.vel||0)&&same(a.cond,b.cond);let kept=0;
   const now=hitsOf(P,B).map(h=>{if(alike(eff.get(h.s),h)){kept++;return at.get(h.s)}return {s:h.s,j:h.lane,len:h.len,...(h.d?{d:h.d}:{}),...(h.vel?{v:h.vel}:{}),...(h.cond?{c:clone(h.cond)}:{})}});
   if(kept===was.length&&now.length===kept)return false;p.taps=[...now,...(p.taps||[]).filter(t=>t&&t.s>=P.cyc)];return true}
  const cyc=P.cyc,ln=new Set(),steps=new Set();[A,B].forEach(M=>M.forEach(c=>{steps.add(c.s);ln.add(c.lane)}));[KA,KB].forEach(k=>Object.keys(k).forEach(x=>{const [a,b]=x.split(':');if(b==null)steps.add(+a);else{ln.add(+a);steps.add(+b)}}));
  if(P.mono){const S=[...steps].sort((a,b)=>a-b),on=s=>{const c=A.get(String(s));return c?c.lane:-1},to=s=>{const c=B.get(String(s));return c?c.lane:-1};
   const moved=S.filter(s=>on(s)!==to(s));
   if(K==='chop'){const N=Math.max(P.steps,...S.map(s=>s+1)),a=startsOf(A,N),b=startsOf(B,N);if(moved.length||S.some(s=>a[s]!==b[s])){if(!Array.isArray(p.seq))p.seq=[];vcNst(p);moved.forEach(s=>{p.seq[s]=to(s);WORD.forEach(f=>{if(Array.isArray(p[f]))p[f][s]=null})});B.forEach(c=>{if(c.s<p.nst.length)p.nst[c.s]=b[c.s]?1:0});n++}}
   else if(K==='slice'){if(moved.length&&!Array.isArray(p.seq))p.seq=[];moved.forEach(s=>{p.seq[s]=to(s)});n+=moved.length}
   else if(moved.length){const st=new Set(p.steps||[]);moved.forEach(s=>{if(to(s)>=0)st.add(s);else{st.delete(s);if(p.gate)delete p.gate[s];if(p.vel)delete p.vel[s];if(p.handVel)delete p.handVel[s];if(p.shotCond)p.shotCond[s]=null}});p.steps=[...st].sort((a,b)=>a-b);n++}
   // a field: what the step held after the move (taken out: what the kind's removal leaves), what it holds now
   const after=(s,f)=>{const c=A.get(String(s));if(c&&to(s)!==c.lane&&!WAIT[K].includes(f))return DEF[f];return stepVal(A,KA,s,f)};
   STEP[K].forEach(f=>S.forEach(s=>{const v=stepVal(B,KB,s,f);if(v===undefined||same(after(s,f)??DEF[f],v))return;n++;
    if(f==='manual'){
     if(v==null){if(p.handVel)delete p.handVel[s]}else (p.handVel||(p.handVel={}))[s]=v;
    }else if(f==='cond'&&K==='shot'){
     if(!p.shotCond)p.shotCond=Array(cyc).fill(null);
     p.shotCond[s]=clone(v);
    }else if(WORD.includes(f)){if(!Array.isArray(p[f]))p[f]=new Array(P.steps).fill(null);p[f][s]=v}else if(f==='cond')skPutCond(p,s,v);else if(f==='gate'){const g=p.gate||(p.gate={});if(v==null)delete g[s];else g[s]=v}
    else if(f==='v'){if(v>=1){if(p.vel)delete p.vel[s]}else (p.vel||(p.vel={}))[s]=v}}));
   if(K==='slice')ln.forEach(j=>S.forEach(s=>{const v=placeVal(P,B,KB,j,s,'chop');if(v===undefined)return;const o=orderOf(p.loops[j],cyc),w=o?o[s]:s;if(v!==w){skPutChop(p,j,s,v);n++}}))}
  else{const pads=p.pads||[];
   const keys=new Set([...A.keys(),...B.keys(),...Object.keys(KA),...Object.keys(KB)]);
   keys.forEach(k=>{const [j,s]=k.split(':').map(Number),x=pads[j];if(!x)return;const a=A.get(k),b=B.get(k);
    if(!!a!==!!b){n++;if(b){if(!(x.steps||[]).includes(s))x.steps=[...(x.steps||[]),s].sort((u,v)=>u-v)}else{x.steps=(x.steps||[]).filter(q=>q!==s);if(x.vel)delete x.vel[s];if(x.flam)x.flam=x.flam.filter(q=>q!==s);if(x.pins)delete x.pins[s]}}
    PLACE.rack.forEach(f=>{const v=b?b[f]:(KB[k]||{})[f];if(v===undefined)return;const was=a&&!b&&!WAIT.rack.includes(f)?DEF[f]:a?a[f]:(KA[k]||{})[f]??DEF[f];if(same(was,v))return;n++;
     if(f==='v'){x.vel=x.vel||{};if(v>=1)delete x.vel[s];else x.vel[s]=v}
     else if(f==='flam'){const F=new Set(x.flam||[]);if(v)F.add(s);else F.delete(s);x.flam=[...F].sort((u,w)=>u-w)}
     else if(f==='pin'){x.pins=x.pins||{};if(v)x.pins[s]=v;else delete x.pins[s]}
     else if(f==='cond'){if(!v&&!Array.isArray(x.cond))return;if(!Array.isArray(x.cond))x.cond=new Array(cyc).fill(null);while(x.cond.length<cyc)x.cond.push(null);x.cond[s]=clone(v)}})})}
  if(K==='shot'&&p.handVel&&!Object.keys(p.handVel).length)delete p.handVel;
  if(K==='shot'&&p.shotCond&&!p.shotCond.some(Boolean))delete p.shotCond;
  return n>0}
 // ---- the edits (each as the slicer and chopper grid did it, on cells; a mono grid's hit takes its step from the others)
 function work(pat){return {P:meta(pat),cells:cellsOf(pat),keep:clone(pat.keep||{})}}
 // the pattern after an edit: what waits at a place a cell now holds goes (the cell's own fields are the place's)
 function done(w,sel){const {P,cells,keep}=w;Object.keys(keep).forEach(k=>{const [a,b]=k.split(':');const c=b==null?cells.get(a):P.mono?cells.get(b):cells.get(k);if(c&&(b==null||c.lane===+a))delete keep[k]});
  return {pat:{...P,hits:hitsOf(P,cells),keep},sel}}
 const cellAt=(w,lane,s)=>{const c=w.cells.get(key(w.P,lane,s));return c&&(w.P.mono||c.lane===lane)?c:null};
 const pick=(w,places)=>[...places].map(x=>typeof x==='string'&&x.includes(':')?w.cells.get(w.P.mono?x.split(':')[1]:x):w.cells.get(String(x))).filter(Boolean);
 // a cell taken out: what its kind leaves waiting at its place
 function leave(w,c){const {P}=w;WAIT[P.kind].forEach(f=>{const v=c[f];if(v==null||v===0||(f==='chop'&&v===c.s))return;const k=STEP[P.kind].includes(f)?key(P,c.lane,c.s):c.lane+':'+c.s;(w.keep[k]||(w.keep[k]={}))[f]=clone(v)});w.cells.delete(key(P,c.lane,c.s))}
 // a cell put down: on a mono grid whatever held its step gives way (its lane's chop there stays as it was)
 function put(w,c){const {P}=w,o=w.cells.get(key(P,c.lane,c.s));if(o&&P.kind==='slice'&&o.lane!==c.lane&&o.chop!==o.s&&o.chop!==undefined)(w.keep[o.lane+':'+o.s]||(w.keep[o.lane+':'+o.s]={})).chop=o.chop;w.cells.set(key(P,c.lane,c.s),c)}
 // what a step or a lane's place holds for a new cell there (a step's rule waiting for its note; a layer's chop)
 const waiting=(w,lane,s)=>{const o={},{P}=w;STEP[P.kind].forEach(f=>{const v=stepVal(w.cells,w.keep,s,f);o[f]=v===undefined?DEF[f]:clone(v)});
  PLACE[P.kind].forEach(f=>{const v=placeVal(P,w.cells,w.keep,lane,s,f);o[f]=v===undefined?(f==='chop'?s:DEF[f]):clone(v)});return o};
 // the selected steps taken out (each lit one; a step's rule stays for its note to come back)
 function remove(pat,places){const w=work(pat),src=pick(w,places);if(!src.length)return null;src.forEach(c=>leave(w,c));return done(w,[])}
 // how far the cells src can move: every one stays in the lane
 function delta(P,src,dRow,dStep){if(!src.length)return [0,0];const js=src.map(c=>c.lane),ss=src.map(c=>c.s);
  return [Math.max(-Math.min(...js),Math.min(P.rows-1-Math.max(...js),dRow)),Math.max(-Math.min(...ss),Math.min(P.steps-1-Math.max(...ss),dStep))]}
 // the selected steps moved by dRow lanes and dStep steps (copy: the originals stay); what they land on gives way. Each
 // takes its rule along, and its chop on its own row (on another layer's row it plays that layer's own chop there); a
 // note's piece begins a note where the selection begins one
 function move(pat,places,dRow,dStep,copy){const w=work(pat),src=pick(w,places);if(!src.length)return null;[dRow,dStep]=delta(w.P,src,dRow,dStep);if(!dRow&&!dStep)return null;
  const inS=new Set(src.map(c=>key(w.P,c.lane,c.s))),moved=src.map(c=>({...clone(c),s:c.s+dStep,lane:c.lane+dRow,start:c.start||!inS.has(key(w.P,c.lane,c.s-1)),...(w.P.kind==='slice'?{chop:dRow?c.s+dStep:c.chop}:{}),...(dRow&&c.wnote!=null?{wnote:null}:{})}));   // (another word: its own note)
  if(!copy)src.forEach(c=>{w.cells.delete(key(w.P,c.lane,c.s));STEP[w.P.kind].includes('cond')?(w.keep[String(c.s)]=Object.assign(w.keep[String(c.s)]||{},{cond:null})):PLACE[w.P.kind].includes('cond')&&(w.keep[c.lane+':'+c.s]=Object.assign(w.keep[c.lane+':'+c.s]||{},{cond:null}))});
  moved.forEach(c=>put(w,c));return done(w,moved.map(c=>w.P.mono?c.s:c.lane+':'+c.s))}
 // ⌘D: the selection copied right after its own span, each with its chop and rule; what they land on gives way
 function duplicate(pat,places){const w=work(pat),src=pick(w,places).sort((a,b)=>a.s-b.s);if(!src.length)return null;
  const inS=new Set(src.map(c=>key(w.P,c.lane,c.s))),span=src[src.length-1].s-src[0].s+1,cp=src.map(c=>({...clone(c),s:c.s+span,start:c.start||!inS.has(key(w.P,c.lane,c.s-1))})).filter(c=>c.s<w.P.steps);if(!cp.length)return null;
  cp.forEach(c=>put(w,c));return done(w,cp.map(c=>w.P.mono?c.s:c.lane+':'+c.s))}
 // ⌘C: the selection as a clip ({n: its span, hits: [{o: steps from its first, lane, start, and what each holds but a
 // slicer's chop}]})
 function copy(pat,places){const w=work(pat),src=pick(w,places).sort((a,b)=>a.s-b.s),F=[...STEP[w.P.kind],...PLACE[w.P.kind]].filter(f=>f!=='chop');const inS=new Set(src.map(c=>key(w.P,c.lane,c.s)));
  return {n:src.length?src[src.length-1].s-src[0].s+1:0,hits:src.map(c=>{const h={o:c.s-src[0].s,lane:c.lane,start:c.start||!inS.has(key(w.P,c.lane,c.s-1))};F.forEach(f=>{h[f]=clone(c[f]??DEF[f])});return h})}}
 // ⌘V: a clip put down from step at (what is past the cycle's end or the last lane is left out); a layer plays its own chop there
 function paste(pat,clip,at){const w=work(pat),sel=[],F=[...STEP[w.P.kind],...PLACE[w.P.kind]].filter(f=>f!=='chop');(clip&&clip.hits||[]).forEach(h=>{const t=at+h.o;if(t>=w.P.steps||h.lane>=w.P.rows)return;
   const c={...waiting(w,h.lane,t),s:t,lane:h.lane,start:h.start!==false};F.forEach(f=>{if(h[f]!==undefined)c[f]=clone(h[f])});put(w,c);sel.push(w.P.mono?t:h.lane+':'+t)});return sel.length?done(w,sel):null}
 // a hit put on lane at step s (a click on an empty cell): it takes what waits there; a note of its lane right after stays its own
 function add(pat,lane,s){const w=work(pat),nx=cellAt(w,lane,s+1);if(nx&&nx.lane===lane)nx.start=true;put(w,{...waiting(w,lane,s),s,lane,start:true});return done(w,[w.P.mono?s:lane+':'+s])}
 // the note at step k of a chopper: [first step, last step, chop] (from its start to the next start)
 function run(pat,k){const P=pat.cells?pat.P:pat,cells=pat.cells||cellsOf(pat),c=cells.get(String(k));if(!c||!RUNS(P.kind))return null;
  const st=startsOf(cells,Math.max(P.steps,k+2)),at=s=>{const x=cells.get(String(s));return x?x.lane:-1};let a=k,b=k;
  while(a>0&&at(a-1)===c.lane&&!st[a])a--;while(b<P.steps-1&&at(b+1)===c.lane&&!st[b+1])b++;return [a,b,c.lane]}
 // a note's length dragged by d steps (every selected note's; else the note at k0): a tail never runs into the next note,
 // it stops at its start; the steps it gives up are empty
 function resize(pat,places,k0,d){if(!RUNS(pat.kind)||!d)return null;const w=work(pat),cyc=w.P.steps,runs=[],seen=new Set(),R=k=>run(w,k);
  [...places].forEach(x=>{const r=R(+String(x).split(':').pop());if(r&&!seen.has(r[0])){seen.add(r[0]);runs.push(r)}});if(!runs.length){const r=R(k0);if(r)runs.push(r)}
  const sel=[];runs.sort((x,y)=>y[0]-x[0]).forEach(([a,b,j])=>{let e=Math.max(a,Math.min(cyc-1,b+d));if(e>b){let t=b+1;while(t<=e&&!w.cells.has(String(t)))t++;e=t-1}
   for(let s=a+1;s<=Math.max(b,e);s++){if(s<=e){const o=w.cells.get(String(s));w.cells.set(String(s),{s,lane:j,start:false,cond:o&&o.lane===j?o.cond:null})}else{w.cells.delete(String(s));w.keep[String(s)]=Object.assign(w.keep[String(s)]||{},{cond:null})}}
   const c=w.cells.get(String(a));if(c)c.start=true;for(let s=a;s<=e;s++)sel.push(s)});
  return runs.length?done(w,sel):null}
 // the lane each step of a mono grid has (-1: none); how far the steps at places can move and stay in the lane
 const lanes=pat=>{const a=new Array(pat.steps).fill(-1);(pat.hits||[]).forEach(h=>{for(let i=0;i<(h.len||1);i++)a[h.s+i]=h.lane});return a};
 const shift=(pat,places,dRow,dStep)=>{const w=work(pat);return delta(w.P,pick(w,places),dRow,dStep)};
 const PAT={laneBars,tapsIn,kind:KIND,of,set,remove,move,duplicate,copy,paste,add,resize,run,lanes,shift,cells:cellsOf};
 return {PAT};
};
