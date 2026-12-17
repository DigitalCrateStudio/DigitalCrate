// DigitalCrate — the Mashup's step grid: one model of a track's steps and one set of gestures on them for every kind that
// plays steps (a one-shot, a drum rack, a Step Slicer, a Vocal Chopper), and one Generate for all four
// (docs/plans/component-library.md, phase 4). A part of the Mashup in a file of its own: studio.js calls MASHUP.grid(hooks)
// before the chopper's and the slicer's parts (they generate through it), and gridListen() where the slicer's grid
// gestures were added, so each handler keeps its place in the order.
(window.MASHUP=window.MASHUP||{}).grid=function({MX,L,TR,isSk,isRk,isOS,skIsVC,skGrid,skSel,skSetSel,skPaintSel,skMove,
 skRemove,skDuplicate,skDelta,skEdited,skPutCond,skPutStart,skOk,skOnChops,skDens,skRun,skDensify,skipRandom,vcChops,
 vcOwnStep,vcRunAt,vcResize,vcNst,vcStartsOf,rkChanged,rkOnsets,barLenM,save,markSave,draw,refits}){
 // ---------------------------------------------------------------- the step model
 // gridOf(id): a track's steps as rows by steps, whatever its kind: a one-shot's one row, a rack's pads, a slicer's
 // layers, a chopper's chops. mono: a step plays one row at most (a slicer's or a chopper's line, p.seq); else a step
 // plays any of them (a rack's pads, each with its own steps). A hit is a cell, row j and step s; a selection of a rack's
 // or a one-shot's hits holds gK(j,s) (as a rack's conditions are keyed: rkSetCond), a slicer's or a chopper's its steps
 const gK=(j,s)=>j*1024+s,gJ=k=>Math.floor(k/1024),gS=k=>k%1024;
 function gridOf(id){const p=MX.slots[id];if(!p)return null;
  if(isSk(p)){const g=skGrid(id);return g&&{id,p,kind:skIsVC(p)?'vc':'sk',mono:true,rows:g.rows,arr:g.arr,cyc:g.arr.length,lit:(j,s)=>g.arr[s]===j}}
  const cyc=16*(p.n||1);
  if(isRk(p))return {id,p,kind:'rk',mono:false,rows:p.pads.length,cyc,lit:(j,s)=>!!p.pads[j]&&(p.pads[j].steps||[]).includes(s)};
  if(isOS(id)&&p.sample)return {id,p,kind:'os',mono:false,rows:1,cyc,lit:(j,s)=>j===0&&(p.steps||[]).includes(s)};
  return null}
 // a hit's own data, carried when it is moved or copied: a pad's strength, flam, take pin and condition; a one-shot's
 // gate (half or a quarter of the piece). A slicer's and a chopper's (its chop, condition and note start) are carried by
 // the slicer's own skMove, skDuplicate and paste. del(…,true): moved away, its condition goes with it; else taken out,
 // its condition kept for a hit put back there (as a slicer's step's is: skCondTidy)
 const HIT={
  rk:{get:(p,j,s)=>{const x=p.pads[j];return {vel:(x.vel||{})[s],flam:(x.flam||[]).includes(s),pin:(x.pins||{})[s],cond:Array.isArray(x.cond)&&x.cond[s]||null}},
   del:(p,j,s,moved)=>{const x=p.pads[j];x.steps=(x.steps||[]).filter(q=>q!==s);if(x.vel)delete x.vel[s];if(x.flam){x.flam=x.flam.filter(q=>q!==s);if(!x.flam.length)delete x.flam}if(x.pins)delete x.pins[s];if(moved&&Array.isArray(x.cond)&&x.cond[s])x.cond[s]=null},
   put:(p,j,s,d)=>{const x=p.pads[j];if(!x)return;if(!(x.steps||[]).includes(s))x.steps=[...(x.steps||[]),s].sort((u,v)=>u-v);
    if(d.vel!=null&&d.vel<1)(x.vel||(x.vel={}))[s]=d.vel;else if(x.vel)delete x.vel[s];
    const f=new Set(x.flam||[]);if(d.flam)f.add(s);else f.delete(s);if(f.size)x.flam=[...f].sort((u,v)=>u-v);else delete x.flam;
    const nt=1+(x.takes||[]).length;if(d.pin&&nt>1&&d.pin<=nt)(x.pins||(x.pins={}))[s]=d.pin;else if(x.pins)delete x.pins[s];   // (a pin only to a take this pad has)
    if(d.cond){if(!Array.isArray(x.cond))x.cond=[];while(x.cond.length<=s)x.cond.push(null);x.cond[s]=JSON.parse(JSON.stringify(d.cond))}}},
  os:{get:(p,j,s)=>({gate:(p.gate||{})[s]}),
   del:(p,j,s)=>{p.steps=(p.steps||[]).filter(q=>q!==s);if(p.gate)delete p.gate[s]},
   put:(p,j,s,d)=>{if(!(p.steps||[]).includes(s))p.steps=[...(p.steps||[]),s].sort((u,v)=>u-v);if(d.gate&&d.gate<1)(p.gate||(p.gate={}))[s]=d.gate;else if(p.gate)delete p.gate[s]}}};
 // a change to a track's steps kept and drawn, each kind as it always was (a slicer's: in its ↶ ↷ entry)
 function osCommit(){save();markSave();draw();refits()}
 function gCommit(g){if(g.mono){skEdited(g.id);return}if(g.kind==='rk'){rkChanged(g.id);return}osCommit()}
 // the selection: one track's at a time (MX.skSel)
 const gItem=(g,j,s)=>g.mono?s:gK(j,s);
 const gCellOf=(g,it)=>g.mono?[g.arr[it],it]:[gJ(it),gS(it)];
 const gLitItem=(g,it)=>{const [j,s]=gCellOf(g,it);return j>=0&&g.lit(j,s)};
 const gSelHas=(id,j,s)=>{const x=MX.skSel;return !!x&&x.id===id&&x.steps.has(gK(j,s))};   // (a rack's or a one-shot's hit: drawn selected)
 // its cells on the page: a slicer's and a chopper's (data-skcell), a rack's in its lane and in Edit (data-rkstep), a one-shot's (data-mxstep)
 const CELL='[data-skcell],[data-rkstep],[data-mxstep]';
 const cellData=c=>{const d=c.dataset;if(d.skcell!=null){const [id,j,k]=d.skcell.split(':');return {id,j:+j,k:+k}}if(d.rkstep!=null){const [id,j,k]=d.rkstep.split(':');return {id,j:+j,k:+k}}const [id,k]=d.mxstep.split(':');return {id,j:0,k:+k}};
 const cellsAt=(g,j,s)=>[...document.querySelectorAll(g.kind==='rk'?`[data-rkstep="${CSS.escape(g.id)}:${j}:${s}"]`:g.kind==='os'?`[data-mxstep="${CSS.escape(g.id)}:${s}"]`:`[data-skcell="${CSS.escape(g.id)}:${j}:${s}"]`)];
 const cellsOf=id=>[...document.querySelectorAll(`[data-rkstep^="${CSS.escape(id)}:"],[data-mxstep^="${CSS.escape(id)}:"]`)];
 function gPaint(id){const g=gridOf(id);if(!g)return;if(g.mono){skPaintSel(id);return}
  cellsOf(id).forEach(c=>c.classList.remove('sel'));skSel(id).forEach(k=>cellsAt(g,gJ(k),gS(k)).forEach(c=>c.classList.add('sel')))}
 // how far hits can move: every one stays in the grid
 function gDelta(g,items,dRow,dStep){if(g.mono)return skDelta(g,items,dRow,dStep);if(!items.length)return [0,0];const js=items.map(gJ),ss=items.map(gS);
  return [Math.max(-Math.min(...js),Math.min(g.rows-1-Math.max(...js),dRow)),Math.max(-Math.min(...ss),Math.min(g.cyc-1-Math.max(...ss),dStep))]}
 // move the selected hits by dRow rows and dStep steps (copy: the originals stay), each with its own data; what they land
 // on takes theirs. On a rack a hit moved to another row is that pad's
 function gMove(id,items,dRow,dStep,copy){const g=gridOf(id);if(!g)return false;if(g.mono)return skMove(id,items,dRow,dStep,copy);
  const src=[...items].filter(k=>g.lit(gJ(k),gS(k)));if(!src.length)return false;[dRow,dStep]=gDelta(g,src,dRow,dStep);if(!dRow&&!dStep)return false;
  const H=HIT[g.kind],moved=src.map(k=>[gJ(k)+dRow,gS(k)+dStep,H.get(g.p,gJ(k),gS(k))]);
  if(!copy)src.forEach(k=>H.del(g.p,gJ(k),gS(k),true));moved.forEach(([j,s,d])=>H.put(g.p,j,s,d));
  skSetSel(id,new Set(moved.map(([j,s])=>gK(j,s))));gCommit(g);return true}
 function gRemove(id,items){const g=gridOf(id);if(!g)return;if(g.mono){skRemove(id,items);return}let k=0;
  [...items].forEach(x=>{if(g.lit(gJ(x),gS(x))){HIT[g.kind].del(g.p,gJ(x),gS(x),false);k++}});MX.skSel=null;if(k)gCommit(g);else draw()}
 // ⌘D: the selected hits copied right after their own span, the copies selected
 function gDuplicate(id){const g=gridOf(id);if(!g)return;if(g.mono){skDuplicate(id);return}
  const src=[...skSel(id)].filter(k=>g.lit(gJ(k),gS(k)));if(!src.length)return;const ss=src.map(gS),span=Math.max(...ss)-Math.min(...ss)+1,H=HIT[g.kind];
  const cp=src.map(k=>[gJ(k),gS(k)+span,H.get(g.p,gJ(k),gS(k))]).filter(([,t])=>t<g.cyc);if(!cp.length)return;
  cp.forEach(([j,t,d])=>H.put(g.p,j,t,d));skSetSel(id,new Set(cp.map(([j,t])=>gK(j,t))));gCommit(g)}
 // the step the playhead is on while it plays (a paste goes there)
 const gNow=(cyc,res)=>((Math.floor((AC.currentTime-MX.t0)/(barLenM()/res))%cyc)+cyc)%cyc;
 // a rack's hit clicked with ⌥ (a flam: a soft grace hit 20 ms before) or ⌘ (pinned to the main take, the next, …, then
 // free again; a pad with takes), a one-shot's with ⌥ (half of the piece, a quarter, all): the hit put there if it wasn't
 function gClick(g,j,s,how){const p=g.p;
  if(g.kind==='rk'){const x=p.pads[j];if(!x)return false;const on=(x.steps||[]).includes(s),nt=1+(x.takes||[]).length,add=()=>{if(!x.steps.includes(s))x.steps=[...x.steps,s].sort((u,v)=>u-v)};
   if(how==='pin'){if(nt<2)return false;x.pins=x.pins||{};const c=((x.pins[s]||0)+1)%(nt+1);if(c)x.pins[s]=c;else delete x.pins[s];add();return true}
   if(how==='alt'){const f=new Set(x.flam||[]);if(on&&f.has(s))f.delete(s);else f.add(s);x.flam=[...f].sort((u,v)=>u-v);add();return true}return false}
  if(g.kind==='os'&&how==='alt'){const cur=(p.gate||{})[s]||1;HIT.os.put(p,0,s,{gate:cur===1?0.5:cur===0.5?0.25:1});return true}
  return false}
 // the gestures, one set for every grid (a step sequencer's, as Drum Sequencer's grid has them): click an empty cell to
 // put a hit there; click a hit to select it (⇧, or ⌘ off a rack: more of them); drag a hit (4 px) to move the selection
 // to the row and step under the pointer (shown as a ghost); drag from an empty cell to select the hits it crosses;
 // double-click a hit to take it out; Backspace or Delete takes the selection out; Esc drops it; arrows nudge it; ⌥ while
 // dropping copies; ⌘D duplicates it; ⌘C ⌘V copy and paste; ⌘A selects every hit. A slicer's step takes its chop along
 // (skMove). A chopper's notes, as a piano roll's (Live's gestures): a hit is its run of steps on one chop; a click selects
 // the whole note, its right edge drags its length (every selected note's), ⇧← ⇧→ nudge a bar. A rack's ⌥-click is a flam,
 // its ⌘-click a take pin, a scroll its strength (mx-rack.js); a one-shot's ⌥-click how much of the piece plays, its
 // ⇧-drag a pitch area (studio.js), so a ⇧-click there only adds to the selection
 const gridListen=()=>{
  {let sk=null;
   const laneOf=id=>document.querySelector(`[data-sklane="${CSS.escape(id)}"]`);
   const cellAt=(x,y)=>{const el=document.elementFromPoint(x,y),c=el&&el.closest&&el.closest(CELL);return c?cellData(c):null};
   const laneFor=d=>{const g=gridOf(d.id);return g&&g.mono?laneOf(d.id):d.lane&&d.lane.isConnected?d.lane:null};
   const ghost=(d,on)=>{const g=gridOf(d.id);if(!g)return;const ln=laneFor(d);
    if(g.mono){if(!ln)return;ln.querySelectorAll('.mxskc.ghost,.mxskc.moving').forEach(c=>c.classList.remove('ghost','moving'));ln.classList.toggle('dragging',on)}
    else{cellsOf(d.id).forEach(c=>c.classList.remove('ghost','moving'));if(ln)ln.classList.toggle('griddrag',on)}
    if(!on)return;(d.src||[]).forEach(it=>{const [j,s]=gCellOf(g,it);if(!d.copy)cellsAt(g,j,s).forEach(c=>c.classList.add('moving'));cellsAt(g,j+d.dRow,s+d.dStep).forEach(c=>c.classList.add('ghost'))})};
   // the marquee: a rectangle from where the drag began to the pointer, over the hits (gone on release)
   const band=(d,e)=>{const ln=laneFor(d);if(!ln)return;let b=ln.querySelector(':scope>.skband');if(!e){if(b)b.remove();return}if(!b){b=document.createElement('i');b.className='skband';ln.appendChild(b)}
    const r=ln.getBoundingClientRect(),x0=Math.min(d.x,e.clientX)-r.left,y0=Math.min(d.y,e.clientY)-r.top;b.style.cssText=`left:${x0}px;top:${y0}px;width:${Math.abs(e.clientX-d.x)}px;height:${Math.abs(e.clientY-d.y)}px`};
   const move=e=>{if(!sk||e.pointerId!==sk.ptr)return;const g=gridOf(sk.id);if(!g){end(e);return}if(sk.click)return;   // (a one-shot's ⇧-press: a drag is its pitch area's)
    if(!sk.moved&&Math.hypot(e.clientX-sk.x,e.clientY-sk.y)<4)return;sk.moved=true;sk.copy=e.altKey;const c=cellAt(e.clientX,e.clientY);
    if(sk.mode==='note'){if(c&&c.id===sk.id){[sk.dRow,sk.dStep]=gDelta(g,sk.src,c.j-sk.j,c.k-sk.k)}ghost(sk,true);return}
    if(sk.mode==='resize'){if(c&&c.id===sk.id)sk.d=c.k-sk.k;const ln=laneOf(sk.id);if(ln){ln.querySelectorAll('.mxskc.ghost').forEach(x=>x.classList.remove('ghost'));for(let s=sk.r[0];s<=Math.max(sk.r[0],sk.r[1]+sk.d);s++){const x=ln.querySelector(`[data-skcell="${CSS.escape(sk.id)}:${sk.r[2]}:${s}"]`);if(x)x.classList.add('ghost')}}return}
    sk.mode='band';band(sk,e);if(!c||c.id!==sk.id)return;const j0=Math.min(sk.j,c.j),j1=Math.max(sk.j,c.j),k0=Math.min(sk.k,c.k),k1=Math.max(sk.k,c.k),sel=new Set(sk.add?sk.before:[]);
    if(g.mono){for(let s=k0;s<=k1;s++)if(g.arr[s]>=j0&&g.arr[s]<=j1)sel.add(s)}else for(let j=j0;j<=j1;j++)for(let s=k0;s<=k1;s++)if(g.lit(j,s))sel.add(gK(j,s));
    skSetSel(sk.id,sel);gPaint(sk.id)};
   const end=e=>{if(!sk||e.pointerId!==sk.ptr)return;const d=sk;sk=null;window.removeEventListener('pointermove',move);window.removeEventListener('pointerup',end);window.removeEventListener('pointercancel',end);ghost(d,false);band(d,null);const g=gridOf(d.id);if(!g)return;d.copy=d.copy||e.altKey;
    if(e.type!=='pointerup'){gPaint(d.id);return}
    if(d.click){const c=cellAt(e.clientX,e.clientY);if(!c||c.id!==d.id||c.k!==d.k)return;const it=gItem(g,d.j,d.k),sel=skSel(d.id);   // (a one-shot's ⇧-click, released on its step: a hit in or out of the selection, an empty step a hit)
     if(g.lit(d.j,d.k)){if(sel.has(it))sel.delete(it);else sel.add(it);skSetSel(d.id,sel);gPaint(d.id);return}
     HIT[g.kind].put(g.p,d.j,d.k,{});sel.add(it);skSetSel(d.id,sel);MX._skAdded={id:d.id,j:d.j,k:d.k,t:performance.now()};gCommit(g);return}
    if(d.mode==='note'){if(d.moved){if(!gMove(d.id,new Set(d.src),d.dRow,d.dStep,d.copy))draw()}
     else if(d.how&&gClick(g,d.j,d.k,d.how))gCommit(g);   // (a rack's ⌥- or ⌘-click, a one-shot's ⌥-click: that hit's own setting)
     else{const sel=skSel(d.id),run=d.r?Array.from({length:d.r[1]-d.r[0]+1},(_,i)=>d.r[0]+i):[gItem(g,d.j,d.k)];if(d.add&&d.was)run.forEach(s=>sel.delete(s));else if(!d.add){sel.clear();run.forEach(s=>sel.add(s))}skSetSel(d.id,sel);gPaint(d.id)}return}  // a click selects; it never sounds the step
    if(d.mode==='resize'){const ln=laneOf(d.id);if(ln)ln.querySelectorAll('.mxskc.ghost').forEach(x=>x.classList.remove('ghost'));if(!d.moved||!vcResize(d.id,skSel(d.id),d.k,d.d||0))skPaintSel(d.id);return}
    if(d.mode==='add'){if(g.mono){if(skIsVC(g.p)){vcNst(g.p);if(g.arr[d.k+1]===d.j)g.p.nst[d.k+1]=1}g.arr[d.k]=d.j;skPutStart(g.p,d.k,1);skSetSel(d.id,new Set([d.k]));MX._skAdded={id:d.id,k:d.k,t:performance.now()};skEdited(d.id);return}
     if(!(d.how&&gClick(g,d.j,d.k,d.how)))HIT[g.kind].put(g.p,d.j,d.k,{});skSetSel(d.id,new Set([gK(d.j,d.k)]));MX._skAdded={id:d.id,j:d.j,k:d.k,t:performance.now()};gCommit(g);return}
    draw()};
   L.addEventListener('pointerdown',e=>{if(st.tab!=='M'||e.button!==0||!e.target.closest)return;const c=e.target.closest(CELL);if(!c)return;const {id,j:J,k:K}=cellData(c),g=gridOf(id);if(!g)return;e.preventDefault();
    MX._gPrev=MX._gLast||0;MX._gLast=performance.now();   // (when the press before this one began: a double-click's first, for dblclick)
    const ln=g.mono?laneOf(id):c.closest('[data-gridlane]');if(ln&&document.activeElement!==ln)ln.focus({preventScroll:true});
    const rk=g.kind==='rk',it=gItem(g,J,K),on=g.lit(J,K),add=e.shiftKey||!rk&&(e.metaKey||e.ctrlKey),sel=skSel(id),was=on&&sel.has(it),run=g.kind==='vc'&&on?vcRunAt(g.arr,K,g.p):null,cr=c.getBoundingClientRect();
    const edge=!!run&&run[1]===K&&e.clientX>cr.right-Math.min(6,cr.width/3);   // (a chopper's note's right edge: its length)
    const how=rk&&(e.metaKey||e.ctrlKey)?'pin':!g.mono&&e.altKey?'alt':null;   // (a rack's ⌘-click, a rack's or a one-shot's ⌥-click: gClick)
    sk={id,lane:ln,ptr:e.pointerId,x:e.clientX,y:e.clientY,j:J,k:K,moved:false,mode:edge?'resize':on?'note':'add',add,was,copy:e.altKey,how,click:g.kind==='os'&&e.shiftKey,before:new Set(sel),dRow:0,dStep:0,src:[],r:run,d:0};
    if(sk.click){}   // (put or selected on release, if it was a click)
    else if(on&&run){const steps=[];for(let s=run[0];s<=run[1];s++)steps.push(s);if(!was){if(!add)sel.clear();steps.forEach(s=>sel.add(s));skSetSel(id,sel)}sk.src=[...skSel(id)].filter(s=>g.arr[s]>=0);skPaintSel(id)}   // (a chopper: the whole note)
    else if(on){if(!was){if(!add)sel.clear();sel.add(it);skSetSel(id,sel)}sk.src=[...skSel(id)].filter(x=>gLitItem(g,x));gPaint(id)}
    else if(!add&&sel.size){skSetSel(id,null);gPaint(id)}
    window.addEventListener('pointermove',move);window.addEventListener('pointerup',end);window.addEventListener('pointercancel',end)});
   L.addEventListener('dblclick',e=>{if(st.tab!=='M'||!e.target.closest)return;const c=e.target.closest(CELL);if(!c)return;const {id,j:J,k:K}=cellData(c),g=gridOf(id);if(!g)return;e.preventDefault();const a=MX._skAdded;
    if(a&&a.id===id&&a.k===K&&(g.mono||a.j===J)&&performance.now()-a.t<700&&a.t>=(MX._gPrev||0)){MX._skAdded=null;return}  // (the first click of this double put the hit there: it stays; one put by a click before it goes)
    if(g.mono){if(g.arr[K]===J){g.arr[K]=-1;MX.skSel=null}else{if(skIsVC(g.p)){vcNst(g.p);if(g.arr[K+1]===J)g.p.nst[K+1]=1}g.arr[K]=J;skPutStart(g.p,K,1);skSetSel(id,new Set([K]))}skEdited(id);return}
    if(g.lit(J,K)){HIT[g.kind].del(g.p,J,K,false);MX.skSel=null}else{HIT[g.kind].put(g.p,J,K,{});skSetSel(id,new Set([gK(J,K)]))}gCommit(g)});
   L.addEventListener('keydown',e=>{if(st.tab!=='M'||!e.target.closest)return;const t=e.target;if(t.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName||''))return;   // (typing in a field of the rack's Edit)
    const ln=t.closest('[data-sklane],[data-gridlane]');if(!ln)return;const id=ln.dataset.sklane??ln.dataset.gridlane,g=gridOf(id);if(!g)return;const sel=skSel(id);
    if(e.key==='Escape'){if(sk){const d=sk;sk=null;ghost(d,false);band(d,null)}skSetSel(id,null);gPaint(id);e.preventDefault();e.stopPropagation();return}
    if((e.metaKey||e.ctrlKey)&&!e.shiftKey&&e.key.toLowerCase()==='d'){gDuplicate(id);e.preventDefault();e.stopPropagation();return}
    if(e.key==='Backspace'||e.key==='Delete'){if(sel.size)gRemove(id,sel);e.preventDefault();e.stopPropagation();return}
    if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='a'){const all=new Set();if(g.mono)g.arr.forEach((j,s)=>{if(j>=0)all.add(s)});else for(let j=0;j<g.rows;j++)for(let s=0;s<g.cyc;s++)if(g.lit(j,s))all.add(gK(j,s));skSetSel(id,all);gPaint(id);e.preventDefault();e.stopPropagation();return}
    if((e.metaKey||e.ctrlKey)&&!e.shiftKey&&e.key.toLowerCase()==='c'&&sel.size){
     if(g.mono){const ss=[...sel].filter(s=>g.arr[s]>=0).sort((a,b)=>a-b);const S0=vcStartsOf(g.p),inS=new Set(ss);MX.skClip={n:ss.length?ss[ss.length-1]-ss[0]+1:0,steps:ss.map(s=>[s-ss[0],g.arr[s],(g.p.cond||[])[s]||null,S0[s]||!inS.has(s-1)])}}
     else{const ks=[...sel].filter(k=>g.lit(gJ(k),gS(k)));if(ks.length){const s0=Math.min(...ks.map(gS));MX.gClip={kind:g.kind,hits:ks.map(k=>[gS(k)-s0,gJ(k),HIT[g.kind].get(g.p,gJ(k),gS(k))])}}}
     e.preventDefault();e.stopPropagation();return}
    if((e.metaKey||e.ctrlKey)&&!e.shiftKey&&e.key.toLowerCase()==='v'&&g.mono&&MX.skClip&&MX.skClip.steps.length){const C=MX.skClip,cyc=g.arr.length,res=g.p.res||16,ss=[...sel].sort((a,b)=>a-b);   // (at the playhead's step while it plays, else right after the selection)
     const at=MX.on?gNow(cyc,res):ss.length?ss[ss.length-1]+1:0,put=new Set();
     if(skIsVC(g.p)){const S0=vcStartsOf(g.p);vcNst(g.p);g.arr.forEach((j,s)=>{if(S0[s])g.p.nst[s]=1})}C.steps.forEach(([o,j,c,b])=>{const t=at+o;if(t>=cyc||j>=g.rows)return;g.arr[t]=j;skPutCond(g.p,t,c);skPutStart(g.p,t,b!==false);put.add(t)});if(put.size){skSetSel(id,put);skEdited(id)}e.preventDefault();e.stopPropagation();return}
    if((e.metaKey||e.ctrlKey)&&!e.shiftKey&&e.key.toLowerCase()==='v'&&!g.mono&&MX.gClip&&MX.gClip.kind===g.kind&&MX.gClip.hits.length){const ss=[...sel].map(gS).sort((a,b)=>a-b),at=MX.on?gNow(g.cyc,16):ss.length?ss[ss.length-1]+1:0,put=new Set();
     MX.gClip.hits.forEach(([o,j,d])=>{const t=at+o;if(t>=g.cyc||j>=g.rows)return;HIT[g.kind].put(g.p,j,t,d);put.add(gK(j,t))});if(put.size){skSetSel(id,put);gCommit(g)}e.preventDefault();e.stopPropagation();return}
    const dr=e.key==='ArrowUp'?-1:e.key==='ArrowDown'?1:0,ds=(e.key==='ArrowLeft'?-1:e.key==='ArrowRight'?1:0)*(e.shiftKey&&g.kind==='vc'?(g.p.res||16):1);
    if((dr||ds)&&!e.metaKey&&!e.ctrlKey&&!e.altKey){if(sel.size)gMove(id,sel,dr,ds);e.preventDefault();e.stopPropagation()}});
   // a one-shot's generate (its header)
   L.addEventListener('click',e=>{if(st.tab!=='M'||!e.target.closest)return;const b=e.target.closest('[data-osgen]');if(!b)return;if(osGenerate(b.dataset.osgen))osCommit()});
  }
 };
 // ---------------------------------------------------------------- one Generate
 // Every kind that plays steps generates the same way: STEPGEN's pattern over the kind's voices, from what each may play
 // where (ok) and where each has onsets of its own, nested to the density (nest: down then up gives the same steps back),
 // and the feel, each step's accent, from the same seed (STEPGEN.feel). genSpec is the one place the kinds differ:
 //   a Step Slicer: its layers, each where its chop sounds (skOk), its chops' attacks its onsets;
 //   a Vocal Chopper: its chops, anywhere, each chop's own step its onset;
 //   a drum rack: its pads, a muted one nowhere, each kind's starter pattern its onsets (rkOnsets);
 //   a one-shot: two voices, its hit (0) and its rests (1), so a run is a run of hits or of rests, and the density counts
 //   the hits (okNest)
 // (none: the kind has nothing to generate with, a chopper with no chops or a rack with no pads)
 function genSpec(p){if(!p)return null;
  if(isSk(p)&&skIsVC(p)){const C=vcChops(p),R=p.res||16,cyc=(p.n||1)*R;if(!C.length)return null;return {voices:C.length,steps:cyc,res:R,ok:()=>true,onsets:C.map((c,j)=>{const o=new Array(cyc).fill(false),s=vcOwnStep(p,j);if(s!=null)o[s]=true;return o})}}
  if(isSk(p)){const Ls=p.loops||[],R=p.res||16;return {voices:Ls.length,steps:(p.n||1)*R,res:R,ok:skOk(p),onsets:Ls.map(l=>skOnChops(p,l))}}
  if(isRk(p)){const P=p.pads||[];if(!P.length)return null;return {voices:P.length,steps:16*(p.n||1),res:16,ok:j=>!P[j].mute,onsets:rkOnsets(p)}}
  if(p.sample)return {voices:2,steps:16*(p.n||1),res:16,ok:()=>true,okNest:j=>j===0,onsets:null,os:true};
  return null}
 // a one-shot's density: its own default, a quarter of the cycle (4 hits a bar)
 const OS_DENS=0.25,osDens=p=>p&&p.density!=null?skDens(p.density):OS_DENS;
 // the pattern for a seed (STEPGEN.pattern: {lay, rank, order, seed}); null while stepgen.js is not in, or with nothing to play
 function genPattern(p,seed){const G=window.STEPGEN,s=G&&genSpec(p);if(!s)return null;return G.pattern({voices:s.voices,steps:s.steps,res:s.res,run:skRun(p.run),seed,ok:s.ok,onsets:s.onsets})}
 // the density on a line of steps and its pattern (STEPGEN.nest: nested; steps changed by hand stay where they can);
 // without a pattern, skDensify
 function genNest(p,seq,pat,dens){const s=genSpec(p),ok=s?s.okNest||s.ok:()=>true,V=s?s.voices:0;
  return pat&&window.STEPGEN?window.STEPGEN.nest(seq,pat,skDens(dens),ok,V):skDensify(seq,V,skDens(dens),ok)}
 // a press of Generate: a new line of steps from its seed, the voice a step (-1 a rest; a one-shot's hits: 0). null: none
 // (a rack without stepgen.js: its starters, rkGenerate)
 function genSeq(p,seed){const pat=genPattern(p,seed);
  if(isSk(p)&&skIsVC(p)){const cyc=(p.n||1)*(p.res||16);if(!vcChops(p).length)return new Array(cyc).fill(-1);
   const out=genNest(p,new Array(cyc).fill(-1),pat,p.density);
   if(skDens(p.density)>0&&!out.some(j=>j>=0)){const s=vcOwnStep(p,0);out[s!=null?s:0]=0}return out}   // (a density over 0 never leaves the roll empty)
  if(isSk(p)){const cyc=(p.n||1)*(p.res||16);return pat?genNest(p,new Array(cyc).fill(-1),pat,p.density):skipRandom((p.loops||[]).length,cyc,skRun(p.run),skDens(p.density),skOk(p),p.res||16,seed)}
  if(!pat)return null;const s=genSpec(p);return genNest(p,new Array(s.steps).fill(-1),pat,s.os?osDens(p):p.density)}
 // the feel of a press: each step's accent (about one in three), from its seed
 function genFeel(p,seed){const G=window.STEPGEN;if(!G||!G.feel)return;const s=genSpec(p),os=!!(s&&s.os);
  const f=G.feel({steps:s?s.steps:(p.n||1)*(p.res||16),res:s?s.res:p.res||16,density:os?osDens(p):skDens(p.density),seed});if(!os){delete p.glen;delete p.oct}p.acc=f.acc}
 // a one-shot's Generate: its hits from a new seed (each keeps its gate where it stays), its accents
 function osSetSeq(p,seq){p.steps=seq.map((v,s)=>v===0?s:-1).filter(s=>s>=0);if(p.gate){Object.keys(p.gate).forEach(k=>{if(!p.steps.includes(+k))delete p.gate[k]});if(!Object.keys(p.gate).length)delete p.gate}}
 function osGenerate(id){const p=MX.slots[id];if(!p||!p.sample||!isOS(id))return false;const seed=1+Math.floor(Math.random()*2147483646),seq=genSeq(p,seed);if(!seq)return false;
  p.rseed=seed;osSetSeq(p,seq);genFeel(p,seed);MX.skSel=null;return true}
 // a one-shot's density moved: its hits thinned or filled along its last Generate's pattern (none yet: kept for the next press)
 function osDensity(p,v){p.density=skDens(v);const pat=p.rseed?genPattern(p,p.rseed):null;if(!pat)return;const on=new Set(p.steps||[]);
  osSetSeq(p,genNest(p,Array.from({length:16*(p.n||1)},(_,s)=>on.has(s)?0:-1),pat,p.density))}
 // a one-shot hit's level at step s: louder by Accent (accAmt) where accented, softer elsewhere (a chopper's), 1 without the feel
 const osAccAmt=p=>p.accAmt!=null&&Number.isFinite(+p.accAmt)?Math.max(0,Math.min(100,+p.accAmt)):50;
 function osVel(p,s){if(!Array.isArray(p.acc)||p.acc.length!==16*(p.n||1))return 1;const a=osAccAmt(p)/100;return (p.acc[s]?100+27*a:100-60*a)/100}
 // its header's numbers (TR.num: drag numbers) and the button
 TR.P.osdens={min:0,max:100,step:6.25,def:25,unit:'pct',after:'skip',fmt:v=>`${Math.round(v)} %`,tip:'how much of the cycle plays: down, the weakest hits go; up, they come back (along the last Generate)',get:p=>osDens(p)*100,put:(p,id,v)=>{osDensity(p,v/100);MX.skSel=null;osCommit()}};
 [0,1].forEach(i=>{TR.P['osrun'+i]={min:1,max:64,step:1,def:i?3:1,unit:'',after:'skip',tip:i?'the longest run: how many steps in a row Generate keeps hitting, or resting, at most':'the shortest run: how many steps in a row Generate keeps hitting, or resting, at least',get:p=>skRun(p.run)[i],put:(p,id,v)=>{const r=skRun(p.run);r[i]=Math.max(1,Math.min(64,Math.round(v)||1));if(i&&r[1]<r[0])r[0]=r[1];if(!i&&r[0]>r[1])r[1]=r[0];p.run=skRun(r);save();markSave();draw()}}});
 TR.P.osacc={min:0,max:100,step:5,def:50,unit:'pct',after:'skip',tip:'how much louder the accented hits are than the others (about one in three is accented)',get:p=>osAccAmt(p),put:(p,id,v)=>{if(v===50)delete p.accAmt;else p.accAmt=v;osCommit()}};
 const osGenHTML=(id,p)=>p&&p.sample?`<span class="trgroup">${TR.num(id,'osdens','density')}<span class="trgroup skrun" title="a run: how many steps in a row Generate keeps hitting, or resting, at least and at most"><span class="mxlab">run</span>${TR.num(id,'osrun0','')}–${TR.num(id,'osrun1','')}</span>${TR.num(id,'osacc','Accent')}<button type="button" class="tbtn trfine" data-osgen="${id}" title="new hits: runs of hits and rests in phrases over the cycle, ${Math.round(osDens(p)*100)}% of it playing, about one hit in three accented">generate</button></span>`:'';
 return {gridOf,gSelHas,gPaint,gridListen,genPattern,genNest,genSeq,genFeel,osGenerate,osGenHTML,osVel};
};
