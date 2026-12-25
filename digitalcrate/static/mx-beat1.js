// Beat 1 in the Mashup. A song's bar lines are sometimes a beat or two off; where its beat 1 falls (one: 0 to 3 beats after its
// lines) is the song's, kept by the server for Mashup and Mixtape alike (digitalcrate/beat1.py). The lines on file and every bar0
// stay as they are: one only says where the lane draws its lines and what a loop is moved onto (TR.one in studio.js: in bars).
// The panel is the shared one (beat1.js, asked for when it is first opened). Kept from a track, that track's loop goes along in
// the same undo step; the song's other loops stay until you say so.
(window.MASHUP=window.MASHUP||{}).beat1=function({MX,TR,api,role,has,isSk,skIsVC,VC_ALL,hpush,prFit,skChanged,save,markSave,sync,draw,play,checkpoint}){
 const ONE=new Map(),FACTS=new Map();  // ONE: {track: one}, what was answered since the songs were listed; FACTS: {track: {beat1, meter, at}}
 let songs=null,listed=new Map(),panel=null,resume=false;
 const song=t=>{if(songs!==MX.songs){songs=MX.songs;listed=new Map((songs||[]).map(s=>[s.track,s]))}return listed.get(t)};
 // 0..3, for a song's track id
 function one(t){const o=ONE.has(t)?ONE.get(t):(song(t)||{}).one;return o>0?o:0}
 function learn(t,r){const s=song(t);if(r.one!=null){ONE.set(t,r.one);if(s)s.one=r.one}FACTS.set(t,{beat1:r.beat1,meter:r.meter||(FACTS.get(t)||{}).meter||4,at:performance.now()})}
 window.addEventListener('beat1',e=>{const d=e.detail;learn(d.track,d);if(st.tab==='M')draw()});  // (settled in Mixtape)

 // ---------- a loop: a stem track's (its id), or a slicer's layer or a chopper's loop ('id~j'). Not a bounce, nor a whole song
 const loopAt=(m,ref)=>{const [id,j]=String(ref).split('~'),p=(m.slots||{})[j==null?ref:id]||(m.slots||{})[ref];if(!p)return null;
  if(isSk(p)){const l=j!=null&&p.loops[+j];return l&&l.track!=null&&!l.bounce&&!(skIsVC(p)&&(l.n||4)>=VC_ALL)?{id,p,l,n:skIsVC(p)?l.n||p.vbars||4:p.n||1}:null}
  return p.track!=null&&!p.sample&&!p.pads&&!p.bounce?{id:ref,p,l:p,n:p.n||1}:null};
 const loops=m=>Object.entries(m.slots||{}).flatMap(([id,p])=>p&&isSk(p)?p.loops.map((l,j)=>`${id}~${j}`):[id]).filter(ref=>loopAt(m,ref));
 const barsOf=x=>{const s=song(x.l.track),w=TR.song(x.l.track,x.l.stem||x.p.stem);return s&&s.bars||(w?w.bars.length-1:x.l.bars)||9999};
 // by d bars (quarters of one), inside its song. A splice goes piece by piece
 function shift(x,d){const nb=barsOf(x),to=(b,len)=>Math.max(0,Math.min(Math.max(0,nb-len),Math.round((b+d)*4)/4)),l=x.l;
  if(l.cut&&l.cut.length){l.cut=l.cut.map(c=>c[0]==null?c.slice():[to(c[0],c[1]),...c.slice(1)]);l.bar0=Math.floor(l.cut.find(c=>c[0]!=null)[0]);return}
  l.bar0=to(l.bar0||0,TR.srcBars(x.n,l.k||1))}
 function shiftLive(ref,d){const x=loopAt(MX,ref);if(!x)return;hpush(x.id);shift(x,d);
  if(x.l===x.p){Object.assign(x.p,{alt:null,legacyLoop:false,_loading:true});prFit(x.id);hpush(x.id)}
  else{hpush(x.id);x.p._loading=true;skChanged(x.id,skIsVC(x.p))}}
 // the other loops of a song: the mixer's, and the snapshots' (but the picked one's copy of the loop that was moved: the mixer has that one)
 function others(t,ref){const out=[];loops(MX).forEach(r=>{if(r!==ref&&loopAt(MX,r).l.track===t)out.push({live:r})});
  [...(MX.snaps||[]),MX.loose].forEach((m,i)=>{if(m)loops(m).forEach(r=>{if(loopAt(m,r).l.track===t&&!(i===MX.snapSel&&r===ref))out.push({m,ref:r})})});return out}
 function moveThem(l,d){checkpoint();l.forEach(x=>{if(x.live)shiftLive(x.live,d);else{const y=loopAt(x.m,x.ref);if(y)shift(y,d)}});save();markSave();draw();checkpoint();return sync()}

 // ---------- undo: a step of the mixer's holds what was settled since the page opened ({track: moved, or null: taken back}), so
 // that a correction and its loop are one step. In the undo steps only, never in the mix; none until something was settled
 let told={};const before={};
 const undoNote=()=>Object.keys(told).length?told:undefined;
 async function undoTo(want){want=want||{};let bad='';for(const t of new Set([...Object.keys(told),...Object.keys(want)])){const to=t in want?want[t]:before[t];if(t in told&&told[t]===to){if(!(t in want))delete told[t];continue}
   try{learn(+t,await api('api/song/beat1',{id:+t,moved:to}));if(t in want)told={...told,[t]:to};else{told={...told};delete told[t]}}catch(e){bad=e.message}}
  if(bad)toast(`Beat 1 stayed where it was: ${bad}`)}

 // ---------- the panel
 const need=()=>window.BEAT1?Promise.resolve():need.p||(need.p=new Promise((ok,no)=>{const s=document.createElement('script');s.src='studio/beat1.js';s.onload=ok;s.onerror=()=>{need.p=null;no(new Error('the panel did not load'))};document.head.append(s)}));
 // under the track, so its lane stays in sight; a slicer's layer and a chopper's loop: under its name
 const anchor=ref=>{const [id,j]=ref.split('~'),row=document.querySelector(`[data-mxrow="${CSS.escape(id)}"]`),e=row&&(j!=null&&row.querySelector(`[data-skmenu="${CSS.escape(id+':'+j)}"]`)||row.querySelector('.trsrc'));if(!e)return null;
  const a=e.getBoundingClientRect(),b=(j==null?row:e).getBoundingClientRect();return {left:a.left,top:b.top,bottom:b.bottom}};
 function make(){return BEAT1.panel({into:document.body,hush(){if(MX.on){resume=true;play(false)}const pb=window.BLEND&&BLEND.pb;if(pb&&pb.playing&&BLEND.pbStop)BLEND.pbStop();$('stop').click()},has:()=>false,
  song:t=>{const s=song(t)||{},f=FACTS.get(t);return f&&f.beat1&&{title:s.title||(panel.part||{}).title||'this song',beat1:f.beat1,of:f.meter}},
  listen:(id,moved)=>api('api/song/beat1/listen',{id,moved}),
  async keep(t,moved,b){const ref=b.on,x=loopAt(MX,ref),was=one(t),r=await api('api/song/beat1',{id:t,moved});learn(t,r);const d=(one(t)-was)/4,now=loopAt(MX,ref);
   if(!(t in told))before[t]=b.was.by==='you'?b.was.moved:null;told={...told,[t]:moved};checkpoint();
   if(d&&now&&x&&now.l===x.l)shiftLive(ref,d);save();markSave();draw();checkpoint();if(d)sync();
   const l=d?others(t,ref):[];if(l.length)offer(`${l.length} other loop${l.length===1?'':'s'} of this song stay${l.length===1?'s':''} where ${l.length===1?'it is':'they are'}`,l.length===1?'Move it too':'Move them too',()=>moveThem(l,d))},
  // the mix plays on as it did; after a press elsewhere, once that has done what it does (it may be ▶ itself)
  closed(b,why){if(!resume||why==='next')return;resume=false;const go=()=>{if(!MX.on&&st.tab==='M')play(true)};if(why==='outside')setTimeout(go,350);else go()},
  mine:e=>!!(e.target.closest&&e.target.closest('[data-mxbeat1]')),
  at(b,w,h){const r=st.tab==='M'&&loopAt(MX,b.on)&&anchor(b.on);if(!r)return null;return [Math.max(10,Math.min(innerWidth-w-10,r.left)),r.bottom+6+h<innerHeight-60?r.bottom+6:Math.max(10,r.top-h-6)]}})}
 function offer(text,label,go){const t=$('toast');clearTimeout(toast.t);t.innerHTML=`${esc(text)} <button id="mxoffer">${esc(label)}</button>`;t.hidden=false;toast.t=setTimeout(()=>t.hidden=true,12000);$('mxoffer').onclick=()=>{t.hidden=true;go()}}
 async function look(t){const f=FACTS.get(t);if(f&&(f.busy||f.beat1&&f.beat1.sure!=null||performance.now()-f.at<20000))return f;FACTS.set(t,{...f,busy:true,at:performance.now()});
  try{learn(t,await api(`api/song/beat1?id=${t}`))}catch(e){FACTS.set(t,{...f,busy:false,at:performance.now(),bad:e.message})}return FACTS.get(t)}
 async function open(ref){const x=loopAt(MX,ref);if(!x)return;const t=x.l.track;
  try{await need();const f=FACTS.get(t);if(!f||!f.beat1){FACTS.delete(t);await look(t)}}catch(e){toast(`Beat 1: ${e.message}`);return}
  const f=FACTS.get(t),y=loopAt(MX,ref);if(!y||y.l.track!==t||st.tab!=='M')return;if(!f||!f.beat1){toast(`Beat 1: ${f&&f.bad||'this song has no steady beat, so it has none to move'}`);return}
  if(!panel){panel=make();const _s=stopAll;stopAll=function(){panel.quiet();return _s.apply(this,arguments)}}panel.part=y.l;panel.open(t,ref)}
 // on the open track only, and only when its beat 1 is in doubt
 const doubt=(id,p)=>{const x=TR.selected===id&&!isSk(p)&&loopAt(MX,id),f=x&&FACTS.get(x.l.track);return !!(f&&f.beat1&&f.beat1.sure===false)};
 const checkHTML=(id,p)=>`<button type="button" class="mxbeat1" data-mxbeat1="${id}" title="where this song’s bars start isn’t certain: listen for a moment and say"${doubt(id,p)?'':' hidden'}>Check beat 1</button>`;
 // after each draw: the panel stays by its track; the open track's song is asked about (its note is put in without a redraw)
 let asked=null;
 function drawn(){if(panel)panel.place();const id=TR.selected,x=st.tab==='M'&&loopAt(MX,id||'');if(!x||isSk(x.p)||typeof SERVED!=='undefined'&&!SERVED)return;const t=x.l.track,k=id+':'+t;if(asked===k)return;asked=k;
  look(t).then(()=>{const p=MX.slots[id],b=document.querySelector(`.mxbeat1[data-mxbeat1="${CSS.escape(id)}"]`);if(b&&p&&p.track===t)b.hidden=!doubt(id,p)})}
 document.addEventListener('click',e=>{const b=st.tab==='M'&&e.target.closest&&e.target.closest('[data-mxbeat1]');if(!b)return;const ref=b.dataset.mxbeat1;MX.skMenu=null;if(panel&&panel.now&&panel.now.on===ref)panel.close();else open(ref)});
 window.addEventListener('keydown',e=>{if(panel)panel.key(e)},true);
 window.addEventListener('scroll',()=>{if(panel)panel.place()},true);
 return {one,undoNote,undoTo,checkHTML,drawn,open,close:()=>panel&&panel.close('undo'),get now(){return panel&&panel.now}};
};
