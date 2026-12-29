// DigitalCrate — the Mashup's pattern grid: one code for the four grids (the Step Slicer's and Vocal Chopper's lane, the
// drum rack's lane and Edit grid, a one-shot's steps): the grid of a part (pgGrid), its options per kind (PG_OPT), the
// selection, the edits through PAT and the gestures. A part of the Mashup in a file of its own (docs/plans/
// component-library.md, phase 4 step 4): studio.js calls MASHUP.grid(hooks) with the slicer, and pgListen() where the
// gestures' listeners stood (after the chopper's own, which come first on the same keys).
(window.MASHUP=window.MASHUP||{}).grid=function({lane,barLenM,draw,isSk,L,markSave,MX,PAT,refits,rkChanged,save,skChanged,
  skDockPaint,TR,UN}){
 // what a pattern grid's gestures edit (one code for the four grids: the slicer's and chopper's lane, the rack's lane and
 // Edit grid, a one-shot's steps): the part's pattern (PAT), a row a lane (a layer, a chop, a pad; a one-shot's one).
 // The selection (skSel) is places, as PAT's edits take them: a mono grid's steps, a rack's 'pad:step'. at(s): the row
 // step s has lit on a mono grid (-1: none); on(j,s): row j lit at step s; place(j,s) and pos(place) -> [j,s]; lit(place);
 // all(): every lit place; inside(j0,j1,k0,k1): the lit places in a box; run(k): the chopper's note at step k; o: the
 // kind's options (PG_OPT). (arr: the sequence itself, for the melody's repeats)
 function pgGrid(id){const p=MX.slots[id],pat=PAT.of(p);if(!pat||!PG_OPT[pat.kind])return null;const L=pat.mono?PAT.lanes(pat):null,lit=L?null:new Set(pat.hits.map(h=>h.lane+':'+h.s)),at=s=>L[s]??-1;
  return {id,p,pat,o:PG_OPT[pat.kind],rows:pat.rows,steps:pat.steps,at:s=>L?at(s):-1,on:(j,s)=>L?at(s)===j:lit.has(j+':'+s),place:(j,s)=>L?s:j+':'+s,pos:x=>L?[at(+x),+x]:String(x).split(':').map(Number),
   lit:x=>L?at(+x)>=0:lit.has(String(x)),all:()=>L?L.map((j,s)=>j>=0?s:-1).filter(s=>s>=0):[...lit],
   inside:(j0,j1,k0,k1)=>{const o=[];for(let s=k0;s<=k1;s++){if(L){if(at(s)>=j0&&at(s)<=j1)o.push(s)}else for(let j=j0;j<=j1;j++)if(lit.has(j+':'+s))o.push(j+':'+s)}return o},
   run:k=>PAT.run(pat,k),arr:p.seq}}
 function skGrid(id){return isSk(MX.slots[id])?pgGrid(id):null}
 const skEdited=id=>skChanged(id);
 // the four grids' differences, as options (the gestures are one code):
 //  cell: its cells' data attribute ('id:row:step'; one: a one-row grid's, 'id:step'); slop: how far (px) a press moves
 //   before it is a drag; clip: where ⌘C keeps its clip (the slicer and the chopper share one); done: an edit kept
 //  tap: a plain click turns a step on or off, as it always did on the rack and a one-shot (each modifier click and the
 //   wheel keep their own meaning): a marquee or ⌘A selects, a press on a selected hit that moves drags the selection, and
 //   Esc, Delete and the arrows act on a selection only; else a click selects (on an empty cell: puts a step there,
 //   selected) and a double-click turns a step on or off
 //  grab: with tap: a press on any hit that moves drags it, picked or not, and a click with ⇧ or ⌘ picks it (Sample Chops' lane); click: what a plain click does there; picked: told of a new selection
 //  notes: a hit can be a note of several steps: a click selects it whole, its right edge drags its length (the chopper's)
 //  bar: ⇧← ⇧→ move by a bar (else by a step, as ← →); band: the selected steps a faint band down every row (a chopper's
 //   time selection); shift: a ⇧ press is another gesture's (a one-shot's: its gate's click, its pitch area's drag)
 //  Each rack or one-shot gesture is its own undo step (UN.t=0), however fast the next comes; the slicer's are as they were
 const PG_OPT={slice:{cell:'skcell',slop:4,clip:'skClip',done:skEdited},chop:{cell:'skcell',slop:4,clip:'skClip',notes:1,bar:1,band:1,done:skEdited},
  rack:{cell:'rkstep',slop:6,clip:'rkHits',tap:1,bar:1,done:id=>{UN.t=0;MX._pgKeep=id;rkChanged(id)}},
  shot:{cell:'mxstep',one:1,slop:6,clip:'osHits',tap:1,bar:1,shift:1,done:()=>{UN.t=0;save();markSave();draw();refits()}},
  schop:{cell:'sccell',slop:6,clip:'scNotes',tap:1,notes:1,grab:1,bar:1,click:(...a)=>lane.click(...a),picked:id=>lane.picked(id),done:id=>{UN.t=0;lane.done(id)}}};
 const PG_CELL='[data-skcell],[data-rkstep],[data-mxstep],[data-sccell]',PG_BOX='[data-sklane],[data-pgrid]';
 // a grid's cell at row j, step s, under root (null: not drawn)
 const pgCell=(root,g,j,s)=>root.querySelector(`[data-${g.o.cell}="${CSS.escape(g.id)}:${g.o.one?'':j+':'}${s}"]`);
 // the grid's boxes drawn now (a slicer's lane; a rack's lane and its Edit grid; a one-shot's steps)
 const pgBoxes=id=>{const e=CSS.escape(id);return [...document.querySelectorAll(`[data-sklane="${e}"],[data-pgrid="${e}"],[data-pgrid="${e}:e"]`)]};
 // an edit of the model ({pat, sel}: PAT's) put into the part, its selection made, kept as an edit
 function skPut(id,r){const g=pgGrid(id);if(!g||!r)return false;PAT.set(g.p,r.pat);skSetSel(id,new Set(r.sel));g.o.done(id);return true}
 function skSel(id){const s=MX.skSel;return s&&s.id===id?s.steps:new Set()}
 function skSetSel(id,steps){MX.skSel=steps&&steps.size?{id,steps}:null}
 function skRemove(id,steps){const g=pgGrid(id);if(!g)return;const r=PAT.remove(g.pat,steps);MX.skSel=null;if(r){PAT.set(g.p,r.pat);g.o.done(id)}else draw()}
 // how far the steps src can move: every one stays in the lane
 const skDelta=(g,src,dRow,dStep)=>PAT.shift(g.pat,src,dRow,dStep);
 // move the selected steps by dRow rows and dStep steps (copy: the originals stay); what they land on gives way. Each takes
 // its chop along on its own row; on another layer's row it plays that layer's own chop there; its condition goes with it (PAT.move)
 function skMove(id,steps,dRow,dStep,copy){const g=pgGrid(id);return !!g&&skPut(id,PAT.move(g.pat,steps,dRow,dStep,copy))}
 // ⌘D: the selected steps copied right after their own span (an arrangement's duplicate), each with its chop; what they land on gives way, the copies selected
 function skDuplicate(id){const g=pgGrid(id);if(g)skPut(id,PAT.duplicate(g.pat,skSel(id)))}
 // a click on an empty cell: row j plays step k (it takes the step's waiting rule; a chopper's note of j right after stays its own), selected
 function skAddAt(id,j,k){const g=pgGrid(id);if(g)skPut(id,PAT.add(g.pat,j,k))}
 // a double-click on a cell: its step taken out (no selection then), or put there
 function skToggleAt(id,j,k){const g=pgGrid(id);if(!g)return;if(g.at(k)!==j){skAddAt(id,j,k);return}PAT.set(g.p,PAT.remove(g.pat,[k]).pat);MX.skSel=null;g.o.done(id)}
 // ⌘V: the copied steps (the kind's clip, MX[o.clip]: PAT.copy) from step at, selected
 function skPaste(id,at){const g=pgGrid(id);if(g)skPut(id,PAT.paste(g.pat,MX[g.o.clip],at))}
 // the selection drawn on the grid's cells (in every box it is drawn in), and the open Variations or Pitch dock again
 function skPaintSel(id){const B=pgBoxes(id),g=pgGrid(id);if(!B.length||!g)return;const S=skSel(id);B.forEach(ln=>{ln.querySelectorAll('.mxskc.sel,[data-rkstep].sel,[data-mxstep].sel,[data-sccell].sel').forEach(c=>c.classList.remove('sel'));
  if(g.o.band)ln.querySelectorAll(`[data-${g.o.cell}]`).forEach(c=>c.classList.toggle('tsel',S.has(+c.dataset[g.o.cell].split(':').pop())));   // (a chopper's roll: the selected steps a faint band down every row, as Live's time selection)
  S.forEach(x=>{const [j,s]=g.pos(x),c=pgCell(ln,g,j,s);if(c&&g.on(j,s))c.classList.add('sel')})});g.o.picked?.(id);skDockPaint(id)}
 // the steps' gestures (a step sequencer's, as Drum Sequencer's grid has them): click an empty cell to put the step
 // there; click a step to select it (⇧ or ⌘: more of them); drag a step (4 px) to move the selection to the loop and
 // step under the pointer (shown as a ghost); drag from an empty cell to select the steps it crosses;
 // double-click a step to take it out; Backspace or Delete takes the selection out; Esc drops it; arrows nudge it; ⌥ while
 // dropping copies; ⌘D duplicates it. A step's chop goes with it (skMove)
 // a chopper's notes, as a piano roll's (Live's gestures): a hit is its run of steps on one chop; a click selects the whole
 // note, its right edge drags its length (every selected note's), a click on an empty step (no move over 4 px) puts a
 // one-step note of its row's chop there, the new selection, every time (a press that moves: a marquee), ⌘C ⌘V copy and paste, ⇧← ⇧→ nudge a bar
 // (a note: from its start to the next start, PAT.run; its length: PAT.resize, a tail never into the next note, it stops at its start)
 // The rack's and a one-shot's grids (PG_OPT tap) take the same gestures but the click: a click turns a step on or off as
 // it always did (on release, by the rack's and the one-shot's own click handlers, never delayed), a press that moves 6 px
 // or more is a drag instead (a marquee; from a selected hit, the selection moved, across pads too; ⌥: copied), and the
 // click that ends a drag is not a step's. Every field of a hit moves with it (PAT.move): a pad's strength, flam, pin and
 // rule, a one-shot's gate
 function vcResize(id,steps,k0,d){const g=pgGrid(id);if(!g||!g.o.notes||!d)return false;return skPut(id,PAT.resize(g.pat,steps,k0,d))}
 function pgListen(){   // (the gestures' listeners: studio.js runs this where they stood, after the chopper's)
 {let sk=null;
  const laneOf=d=>document.querySelector(d.box);   // (the box the drag began in, as drawn now)
  const cellOf=el=>{const c=el&&el.closest&&el.closest(PG_CELL);if(!c)return null;const v=(c.dataset.skcell||c.dataset.rkstep||c.dataset.mxstep||c.dataset.sccell).split(':');return v.length<3?{id:v[0],j:0,k:+v[1],el:c}:{id:v[0],j:+v[1],k:+v[2],el:c}};
  const cellAt=(x,y)=>cellOf(document.elementFromPoint(x,y));
  const ghost=(d,on)=>{const ln=laneOf(d);if(!ln)return;ln.querySelectorAll('.ghost,.moving').forEach(c=>c.classList.remove('ghost','moving'));ln.classList.toggle('dragging',on);if(!on)return;const g=pgGrid(d.id);if(!g)return;
   (d.src||[]).forEach(x=>{const [j,s]=g.pos(x),c=pgCell(ln,g,j,s);if(c&&!d.copy)c.classList.add('moving');const c2=pgCell(ln,g,j+d.dRow,s+d.dStep);if(c2)c2.classList.add('ghost')})};
  // the marquee: a rectangle from where the drag began to the pointer, over the steps (gone on release)
  const band=(d,e)=>{const ln=laneOf(d);if(!ln)return;let b=ln.querySelector(':scope>.skband');if(!e){if(b)b.remove();return}if(!b){b=document.createElement('i');b.className='skband';ln.appendChild(b)}
   const r=ln.getBoundingClientRect(),x0=Math.min(d.x,e.clientX)-r.left,y0=Math.min(d.y,e.clientY)-r.top;b.style.cssText=`left:${x0}px;top:${y0}px;width:${Math.abs(e.clientX-d.x)}px;height:${Math.abs(e.clientY-d.y)}px`};
  const move=e=>{if(!sk||e.pointerId!==sk.ptr)return;const g=pgGrid(sk.id);if(!g){end(e);return}
   if(!sk.moved&&Math.hypot(e.clientX-sk.x,e.clientY-sk.y)<g.o.slop)return;
   if(!sk.moved&&g.o.grab&&sk.r&&!sk.was){const own=new Set(sk.add?sk.before:[]);for(let s=sk.r[0];s<=sk.r[1];s++)own.add(s);skSetSel(sk.id,own);sk.src=[...own].filter(g.lit);skPaintSel(sk.id)}   // (the note under the hand, whole)
   sk.moved=true;sk.copy=e.altKey;const c=cellAt(e.clientX,e.clientY);
   if(sk.mode==='note'){if(c&&c.id===sk.id){[sk.dRow,sk.dStep]=skDelta(g,sk.src,c.j-sk.j,c.k-sk.k)}ghost(sk,true);return}
   if(sk.mode==='resize'){if(c&&c.id===sk.id)sk.d=c.k-sk.k;const ln=laneOf(sk);if(ln){ln.querySelectorAll('.ghost').forEach(x=>x.classList.remove('ghost'));for(let s=sk.r[0];s<=Math.max(sk.r[0],sk.r[1]+sk.d);s++){const x=pgCell(ln,g,sk.r[2],s);if(x)x.classList.add('ghost')}}return}
   sk.mode='band';band(sk,e);if(!c||c.id!==sk.id)return;const j0=Math.min(sk.j,c.j),j1=Math.max(sk.j,c.j),k0=Math.min(sk.k,c.k),k1=Math.max(sk.k,c.k),sel=new Set(sk.add?sk.before:[]);
   g.inside(j0,j1,k0,k1).forEach(x=>sel.add(x));skSetSel(sk.id,sel);skPaintSel(sk.id)};
  const end=e=>{if(!sk||e.pointerId!==sk.ptr)return;const d=sk;sk=null;window.removeEventListener('pointermove',move);window.removeEventListener('pointerup',end);window.removeEventListener('pointercancel',end);ghost(d,false);band(d,null);const g=pgGrid(d.id);if(!g)return;d.copy=d.copy||e.altKey;
   if(g.o.click&&!d.moved){if(e.type!=='pointerup')return;const sel=skSel(d.id);
    if(d.add&&d.r){const now=new Set(sel);for(let s=d.r[0];s<=d.r[1];s++)d.was?now.delete(s):now.add(s);skSetSel(d.id,now);skPaintSel(d.id);return}
    if(sel.size){skSetSel(d.id,null);skPaintSel(d.id)}if(!d.mods){UN.t=0;g.o.click(d.id,d.j,d.k,g.on(d.j,d.k))}return}
   if(g.o.tap){if(d.moved){MX._pgDrag=1;setTimeout(()=>{MX._pgDrag=0},0)}   // (the click that ends a drag is not a step's)
    else{if(!d.mods&&skSel(d.id).size){skSetSel(d.id,null);skPaintSel(d.id)}return}}   // (a click: the rack's or the one-shot's own (a plain one drops the selection))
   if(e.type!=='pointerup'){skPaintSel(d.id);return}
   if(d.mode==='note'){if(d.moved){if(!skMove(d.id,new Set(d.src),d.dRow,d.dStep,d.copy))draw()}else{const sel=skSel(d.id),run=d.r?Array.from({length:d.r[1]-d.r[0]+1},(_,i)=>d.r[0]+i):[d.k];if(d.add&&d.was)run.forEach(s=>sel.delete(s));else if(!d.add){sel.clear();run.forEach(s=>sel.add(s))}skSetSel(d.id,sel);skPaintSel(d.id)}return}  // a click selects; it never sounds the step
   if(d.mode==='resize'){const ln=laneOf(d);if(ln)ln.querySelectorAll('.ghost').forEach(x=>x.classList.remove('ghost'));if(!d.moved||!vcResize(d.id,skSel(d.id),d.k,d.d||0))skPaintSel(d.id);return}
   if(d.mode==='empty'){if(!d.moved)skPaintSel(d.id);else draw();return}   // (a chopper: a click on an empty step drops the selection; a double-click puts a note)
   if(d.mode==='add'){MX._skAdded={id:d.id,k:d.k,t:performance.now()};skAddAt(d.id,d.j,d.k);return}
   draw()};
  L.addEventListener('pointerdown',e=>{if(st.tab!=='M'||e.button!==0||!e.target.closest)return;const c=cellOf(e.target);if(!c)return;const {id}=c,g=pgGrid(id),box=c.el.closest(PG_BOX);if(!g||!box)return;const o=g.o;
   if(o.shift&&e.shiftKey)return;e.preventDefault();
   if(document.activeElement!==box)box.focus({preventScroll:true});
   const J=c.j,K=c.k,P=g.place(J,K),on=g.on(J,K),add=e.shiftKey||e.metaKey||e.ctrlKey,sel=skSel(id),was=on&&sel.has(P),run=o.notes&&on?g.run(K):null,cr=c.el.getBoundingClientRect();
   const edge=!!run&&run[1]===K&&e.clientX>cr.right-Math.min(6,cr.width/3);   // (a chopper's note's right edge: its length)
   sk={id,box:box.dataset.sklane!=null?`[data-sklane="${CSS.escape(id)}"]`:`[data-pgrid="${CSS.escape(box.dataset.pgrid)}"]`,ptr:e.pointerId,x:e.clientX,y:e.clientY,j:J,k:K,moved:false,mode:edge?'resize':on&&(was||!o.tap||o.grab)?'note':o.tap?'tap':'add',add,mods:add||e.altKey,was,copy:e.altKey,before:new Set(sel),dRow:0,dStep:0,src:[],r:run,d:0};
   if(o.tap){if(was)sk.src=[...sel].filter(g.lit)}   // (a rack's or a one-shot's: a press selects nothing; on a selected hit it may drag the selection)
   else if(on&&run){const steps=[];for(let s=run[0];s<=run[1];s++)steps.push(s);if(!was){if(!add)sel.clear();steps.forEach(s=>sel.add(s));skSetSel(id,sel)}sk.src=[...skSel(id)].filter(g.lit);skPaintSel(id)}   // (a chopper: the whole note)
   else if(on){if(!was){if(!add)sel.clear();sel.add(P);skSetSel(id,sel)}sk.src=[...skSel(id)].filter(g.lit);skPaintSel(id)}
   else if(!add&&sel.size){skSetSel(id,null);skPaintSel(id)}
   window.addEventListener('pointermove',move);window.addEventListener('pointerup',end);window.addEventListener('pointercancel',end)});
  L.addEventListener('click',e=>{if(!MX._pgDrag)return;MX._pgDrag=0;e.preventDefault();e.stopImmediatePropagation();const row=e.target.closest&&e.target.closest('[data-mxrow]');if(row)TR.select(row.dataset.mxrow)},true);   // (a drag's click: the track selected, no step turned)
  L.addEventListener('dblclick',e=>{if(st.tab!=='M'||!e.target.closest)return;const c=cellOf(e.target);if(!c)return;const {id}=c,g=pgGrid(id);if(!g||g.o.tap)return;e.preventDefault();const K=c.k,J=c.j,a=MX._skAdded;
   if(a&&a.id===id&&a.k===K&&performance.now()-a.t<700){MX._skAdded=null;return}  // (the first click of this double put the step there: it stays)
   skToggleAt(id,J,K)});
  L.addEventListener('keydown',e=>{if(st.tab!=='M'||!e.target.closest)return;const ln=e.target.closest(PG_BOX);if(!ln)return;const id=(ln.dataset.sklane??ln.dataset.pgrid).split(':')[0],g=pgGrid(id);if(!g)return;const o=g.o,sel=skSel(id),M=e.metaKey||e.ctrlKey,key=String(e.key).toLowerCase();
   if(o.tap&&e.target!==ln&&!e.target.matches(PG_CELL))return;   // (in a rack's Edit grid: a pad's own controls keep their keys)
   const none=o.tap&&!sel.size&&!(sk&&sk.id===id);   // (a rack or a one-shot: Esc, Delete and the arrows act on a selection only)
   if(e.key==='Escape'){if(none)return;if(sk){const d=sk;sk=null;ghost(d,false);band(d,null)}skSetSel(id,null);skPaintSel(id);e.preventDefault();e.stopPropagation();return}
   if(M&&!e.shiftKey&&key==='d'){skDuplicate(id);e.preventDefault();e.stopPropagation();return}
   if(e.key==='Backspace'||e.key==='Delete'){if(none)return;if(sel.size)skRemove(id,sel);e.preventDefault();e.stopPropagation();return}
   if(M&&key==='a'){skSetSel(id,new Set(g.all()));skPaintSel(id);e.preventDefault();e.stopPropagation();return}
   if(M&&!e.shiftKey&&key==='c'&&sel.size){MX[o.clip]=PAT.copy(g.pat,sel);e.preventDefault();e.stopPropagation();return}
   if(M&&!e.shiftKey&&key==='v'&&MX[o.clip]&&MX[o.clip].hits.length){const cyc=g.steps,res=g.pat.res,ss=[...sel].map(x=>g.pos(x)[1]).sort((a,b)=>a-b);   // (at the playhead's step while it plays, else right after the selection)
    skPaste(id,MX.on?((Math.floor((AC.currentTime-MX.t0)/(barLenM()/res))%cyc)+cyc)%cyc:ss.length?ss[ss.length-1]+1:0);e.preventDefault();e.stopPropagation();return}
   const dr=e.key==='ArrowUp'?-1:e.key==='ArrowDown'?1:0,ds=(e.key==='ArrowLeft'?-1:e.key==='ArrowRight'?1:0)*(e.shiftKey&&o.bar?g.pat.res:1);
   if((dr||ds)&&!M&&!e.altKey){if(none)return;if(sel.size)skMove(id,sel,dr,ds);e.preventDefault();e.stopPropagation()}});
 }
 }
 return {PG_CELL,pgGrid,pgListen,skAddAt,skDuplicate,skEdited,skGrid,skMove,skPaintSel,skPaste,skRemove,skSel,
  skSetSel,skToggleAt,vcResize};
};
