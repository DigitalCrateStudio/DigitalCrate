// DigitalCrate — the Mashup's Step Slicer: a track that hops between drum layers (or any stem's) a step at a time:
// its layers and chops, defaults, Generate options, play clock (skipTick), row (skipRow), header and Bounce. The Vocal
// Chopper (static/mx-chopper.js) is a slicer of vocals and shares all of this. A part of the Mashup in a file of its own
// (docs/plans/component-library.md, phase 4 step 4): studio.js calls MASHUP.slicer(hooks) before the saved mix is restored
// (restore, save and the first draw read it), and skListen() where the header's listeners stood, after the chopper's.
(window.MASHUP=window.MASHUP||{}).slicer=function({voices,api,apply,barLenM,chain,decode,draw,favMiss,GEN,gProf,gSig,has,
  hint,hpush,ICON,isRk,isSk,kindOf,L,LY_GROUPS,lyDraw,lyIn,lyOpen,lyS,markSave,mdCount,mdKey,mdName,mdRecTick,MX,heard,exploreHTML,
  PITCHED,kdFor,kdMap,rateHTML,role,save,skFeelOut,skIsVC,skNum,skSel,skTenvBuf,state,stopSrc,sync,tkF,tkKept,TR,trHist,trSM,
  trVol,UN,vcAll,vcBars,vcChops,vcConds,vcDealN,vcFeel,vcOut,vcOwnStep,vcPickPaint,vcRetune,vcRow,vcSync,vcTick,
  vcView,words}){
 // ---------- the Step Slicer: a track that hops between drum layers, a step at a time
 // A slot: {stem:'skip', loops:[{track, bar0, n, k, artist, title}] (2..8 drums parts, each n bars long at the tempo, the
 //   whole kit), seq:[a loop's index, or -1 for a rest, a step of the cycle], res: 8|16|32 steps a bar, n: bars a cycle
 //   (1 for now; the server takes any), run:[min, max] steps Generate holds one loop, artist, title (the first loop's),
 //   and the usual mix fields}. Every loop plays all the time, in the mixer's phase, through the track's one chain; step s
 //   opens loop seq[s]'s gain and closes the others': the leaving loop's over the 4 ms before the step line, the entering
 //   loop's from the line (1 ms on drums, tops and low, 4 ms on pitched stems: skXin), so nothing a leaving loop plays after
 //   the line (the next hit in its song) leaks through; a run of steps on one loop is the loop itself and a hop is a cut.
 //   stems.skip_loop sums the same for the strip and the Live set.
 //   A lit step is a piece of its layer's audio: the chop it plays (l.order, "the chops" below) goes with it when it is moved or copied; its loop is re-cut, the gating above it unchanged.
 // what a Step Slicer's layers are: a stem, or 'low', the drums without their tops (the kit's low half) from songs that have Tops
 function skFrom(f){return ['drums','low','tops','bass','vocals','other'].includes(f)?f:'drums'}  // (declared, not const: mixNow can run before this line)
 // "Save as default for new <stem> slicers" (the ⋯ menu): a new Step Slicer of that stem starts with these settings. Kept on the
 // server (mash_defaults, layers.py), loaded once at Mashup load. Settings only: count, length, step size, density, run,
 // volume, the effects chain (eq, delay, reverb send, the eight bands, order, room, wobble, tenv, harm, speed, tune) and the
 // Variations' track values (vary, drift, fill, formant, the rule for every step: acond) and Accent; never a layer's audio,
 // the sequence, chops, a step's conditions or p.pitch.
 // There used to be a second default, one for every new slicer (kdSave, the kind 'skip'). Where one was saved it is still
 // laid over the stem's as ＋ adds a slicer (mxAdd), so while it is there it is what a new slicer starts from. Saving a
 // stem's takes its place: a new slicer opens on drums, so another stem's save first moves it into drums' (skdFold),
 // then it goes. Reset takes away the stem's and it
 function skdMap(){return skdMap.m||(skdMap.m={})}
 function skdLoad(){skdMap.p=api('api/stems/skip_defaults',{}).then(r=>{skdMap.m=r&&r.defaults||{}}).catch(()=>{});return skdMap.p}
 async function skdWait(){if(!skdMap.p)skdLoad();await skdMap.p}
 function skdFor(stem){const d=skdMap()[stem];return d?JSON.parse(JSON.stringify(d)):null}
 function skdCapture(p){const o={};['eq','dly','dt','fb','eqOn','dlyOn','rev','revOn','harm','speed','tune'].forEach(k=>{if(p[k]!==undefined)o[k]=p[k]});
  const v=BLEND.shotFeel(p);['vary','drift','fill','formant'].forEach(k=>{if(p[k]!==undefined&&p[k]!==0&&p[k]!==null)v[k]=p[k]});['acond','accAmt'].forEach(k=>{if(p[k]!=null)v[k]=p[k]});
  return JSON.parse(JSON.stringify({count:p.loops.length,n:p.n||1,res:p.res||16,run:skRun(p.run),density:skDens(p.density),db:p.db,fx:{...o,...BLEND.fxFields(p)},var:v}))}
 function skdUntouched(p){return isSk(p)&&!!p._skd0&&JSON.stringify(skdCapture(p))===p._skd0}
 // the older default for every slicer as drums' own: over what drums' has (else the built-in start), as mxAdd lays it
 function skdFold(old){const d=skdFor('drums')||{count:4,n:1,res:16,run:[1,3],density:0.875,db:-2},fx={...d.fx},v={...d.var};
  Object.entries(old).forEach(([k,x])=>{if(['res','run','density','db'].includes(k))d[k]=x;else if(['vary','drift','fill','formant','acond','accAmt','shotSwing','shotTime','shotDynamics','feelSeed'].includes(k))v[k]=x;else fx[k]=x});
  return {...d,fx,var:v}}
 function skdHas(p){return !!(skdMap()[skFrom(p.from)]||kdMap().skip)}
 async function skdSave(id,reset){const p=MX.slots[id];if(!isSk(p))return;const stem=skFrom(p.from),said=skFromName(stem),old=kdFor('skip'),data=reset?null:skdCapture(p),
   put=async(stem,data)=>{const r=await api('api/stems/skip_default_save',{stem,data});skdMap.m=r&&r.defaults||skdMap()};
  try{if(old&&!reset&&stem!=='drums')await put('drums',skdFold(old));
   await put(stem,data);
   if(old){const r=await api('api/stems/kind_default_save',{kind:'skip',data:null});kdMap.m=r&&r.defaults||kdMap()}
   toast(reset?`New ${said} slicers start as built in`:`New ${said} slicers will start like this`);draw()}catch(e){toast('default: '+e.message)}}
 const SK_FROMS=['drums','low','tops','bass','other'],skStem=f=>f==='low'?'drums':f,skPickStem=f=>f==='low'?'tops':f,skFromName=f=>f==='low'?'drums (low)':f;
 function skDens(d){return Number.isFinite(+d)&&d!==null&&d!==''?Math.max(0,Math.min(1,+d)):0.85}
 // level-matched loops: the loudness of what sounds (above -50 dBFS, as the sketchpad levels its lanes: skNorm) to 0.07 RMS,
 // at most ×6, the peaks held under 0.95 (stems.skip_gain is the same, so the strip and the Live set agree with the mixer)
 function skLoopGain(b){let s=0,n=0,pk=0;const g=Math.pow(10,-50/20);for(let c=0;c<b.numberOfChannels;c++){const d=b.getChannelData(c);for(let k=0;k<d.length;k+=8){const v=Math.abs(d[k]);if(v>pk)pk=v;if(v>g){s+=d[k]*d[k];n++}}}
  const rms=n?Math.sqrt(s/n):0.05;return Math.min(6,0.07/Math.max(rms,1e-4),0.95/Math.max(pk,1e-9))}
 function skRun(r){const a=Array.isArray(r)?r:[1,3],lo=Math.max(1,Math.min(64,Math.round(+a[0])||1)),hi=Math.max(lo,Math.min(64,Math.round(+a[1])||lo));return [lo,hi]}
 function skipLoops(p){return isSk(p)?p.loops.map(l=>({track:l.track,bar0:l.bar0,n:skIsVC(p)?l.n||vcBars(p):p.n||1,k:l.k||1,semis:l.semis||0,order:skIsOrder(l.order,(p.n||1)*(p.res||16))&&!skNatural(l.order)?l.order.slice():undefined,artist:l.artist||'',title:l.title||'',bounce:l.bounce||undefined,words:l.words||undefined})):undefined}
 function skipReq(p){return {groove:gProf(),hitGroove:MX.grooveHits&&skIsVC(p)?gProf():undefined,from:skFrom(p.from),n:p.n||1,res:p.res||16,seq:(p.seq||[]).slice(),...skMelody(p,true),...skVarOut(p),...(skIsVC(p)||(p.loops||[]).some(l=>l.bounce)?{key:skKey()}:{}),loops:(p.loops||[]).map(l=>({track:l.track,bar0:l.bar0,n:skIsVC(p)?l.n||vcBars(p):p.n||1,k:l.k||1,semis:l.semis||0,...(skOrder(p,l)?{order:l.order.slice()}:{}),...(l.bounce?{bounce:l.bounce}:{})}))}}
 // the slicer's drawn melody (static/slicetune.js): p.pitch, a note or null a step of the cycle, whichever layer plays it
 // ({n: semitones from the key's root, g: glide 0..1, w: chance, alts}), p.pseed (the seed of its per-pass draws) and
 // p.formant ('move': tape-style; else the formants kept). As saved (undefined when no step has a note), and the fields
 // a part carries (key: with the mixer's key, for a render request). The die, Generate and every chop gesture leave it be
 function skPitch(p){if(!p||!Array.isArray(p.pitch))return undefined;const cyc=skPsteps(p);return window.SLICETUNE?window.SLICETUNE.clean(p.pitch,cyc):JSON.parse(JSON.stringify(p.pitch))}
 // the melody's own length (p.plen: 1, 2, 4, 8 or 16 bars, left out when it is the slicer's): it runs round that many
 // bars while the chops cycle, pass k singing its steps k*cyc .. (static/slicetune.js win); a recording past its end
 // makes it longer (mdRecTick). In steps: skPsteps
 const SK_PLENS=[1,2,4,8,16];
 function skPlen(p){const v=+(p&&p.plen);return SK_PLENS.includes(v)?v:(p&&p.n)||1}
 function skPsteps(p){return skPlen(p)*((p&&p.res)||16)}
 // the Variations (static/slicetune.js vary): p.cond, a condition a step of the cycle (null, or {w: its chance, ab:
 // the passes it plays, fx: 'stutter' | 'reverse', fw: the effect's chance, fxn: a stutter's repeats}: the lit step's,
 // travelling with its chop), p.fill (fill every 2, 4 or 8 passes), p.vary (-100..100), p.drift (0..50 %), and the one
 // seed of every per-pass draw, p.pseed (the melody's too). As saved (each left out when unset; cond undefined when no
 // step has one) and as a part carries them
 function skCond(p){if(!p?.cond||typeof p.cond!=="object")return undefined;const cyc=(p.n||1)*(p.res||16),T=window.SLICETUNE;return T?T.conds(p.cond,cyc):Object.values(p.cond).some(Boolean)?Array.from({length:cyc},(_,s)=>p.cond[s]||null):undefined}
 function skTrack(p){const T=window.SLICETUNE;return T?T.trackOf(p):{fill:[2,4,8].includes(+p.fill)?+p.fill:0,vary:Math.max(-100,Math.min(100,Math.round(+p.vary)||0)),drift:Math.max(0,Math.min(50,Math.round(+p.drift)||0)),seed:Math.max(1,Math.round(+p.pseed)||1)}}
 function skVarOut(p){if(isRk(p)){const t=skTrack(p);return {fill:t.fill||undefined,vary:t.vary||undefined,drift:t.drift||undefined,pseed:t.seed>1?t.seed:undefined}}   // (a rack's: its steps' conditions are its pads')
  if(!isSk(p))return {};const t=skTrack(p),pl=SK_PLENS.includes(+p.plen)&&+p.plen!==(p.n||1)?+p.plen:undefined;
  return {...BLEND.shotFeel(p),cond:skCond(p),acond:p.acond&&window.SLICETUNE?SLICETUNE.cleanCond(p.acond)||undefined:p.acond||undefined,fill:t.fill||undefined,vary:t.vary||undefined,drift:t.drift||undefined,pseed:t.seed>1?t.seed:undefined,plen:pl,...(skIsVC(p)?vcOut(p):skFeelOut(p))}}  // (a chopper's own: vcOut; a slicer's feel: skFeelOut)
 // the same as a signature's part (BL.skipSig; mix/strip.py _skip_vsig): null when the slicer has none. dirty: for
 // the mix's dirty check, without what is worked out from the material (TK's D fields: a chopper's ctgt)
 function skVarSig(p,dirty){const v=skVarOut(p),local=BLEND.shotFeel(p),hasLocal=Object.keys(local).length;if(dirty)tkF(kindOf(p),'D').forEach(k=>delete v[k]);const vc=skIsVC(p)?[v.chops||null,v.wauto||null,v.autotune===false?0:1,v.acc||null,v.accAmt??50,v.ctgt||null,v.formant||0,v.trans||0,v.tune||null,v.coff||null,...(v.handChops?[1]:[]),...(v.nst?[['nst',v.nst]]:[]),...(v.clean===false?[['clean',0]]:[]),...(v.ccond?[['ccond',v.ccond]]:[]),...(v.words?[['words',v.wnote||null,v.wvel||null]]:[])]:null,fe=!vc&&(v.acc||v.accAmt!=null)?['feel',v.acc||null,v.accAmt??50]:null;return v.cond||v.acond||v.fill||v.vary||v.drift||v.plen||vc||fe||hasLocal?[v.cond||null,v.fill||0,v.vary||0,v.drift||0,v.pseed||1,v.plen||0,...(vc?[vc]:[]),...(fe?[fe]:[]),...(hasLocal?[['local',local]]:[]),...(v.acond?[['acond',v.acond]]:[])]:null}
 function skMelody(p,key){const t=skPitch(p);return t?{pitch:t,pseed:p.pseed>1?p.pseed:undefined,formant:p.formant==='move'?'move':undefined,...(key&&skFrom(p.from)==='vocals'?{key:skKey()}:{})}:{}}
 function skKey(){return MX.key||(MX.info&&MX.info.key)||''}
 // the chops: each layer's loop re-cut in another order. l.order[s] is the chop (the loop's own step) that plays at step s
 // of the cycle, or -1 for none there; a chop may sit in several places; left out when it is the song's own order (so an
 // older save reads and compares the same). A lit cell is a piece of an arrangement's audio: its layer (seq) and its chop
 // (order) at that step, drawn under it. Dragging, nudging, ⌥-dragging or ⌘D-ing a step takes its chop along (to another
 // layer's row: that layer's own chop there); a place its layer does not play holds its own chop (skTidy), so a click on
 // an empty cell puts the song's own sound there, the one drawn faint under it. A layer's name menu shuffles or restores it
 // the fade in of an entering loop or chop, from the line (stems.skip_xin): 1 ms where the stem is hits, 4 ms on pitched stems; the fade out is always the 4 ms before the line
 const skXin=f=>f==='drums'||f==='low'||f==='tops'?0.001:0.004;
 const skNatural=o=>!o||o.every((c,s)=>c===s);
 const skIsOrder=(o,cyc)=>Array.isArray(o)&&o.length===cyc&&o.every(c=>Number.isInteger(c)&&c>=-1&&c<cyc);
 // any array made an order of a cyc-step cycle: a place beyond the array, or holding what is not a chop of it, gets its own chop
 const skFixOrder=(o,cyc)=>Array.from({length:cyc},(_,s)=>{const c=Array.isArray(o)&&s<o.length?Math.round(+o[s]):s;return Number.isInteger(c)&&c>=-1&&c<cyc?c:s});
 // a layer's order (repaired in place when a save or a change left it short); null when it is the song's own
 function skOrder(p,l){if(!l||!Array.isArray(l.order))return null;const cyc=(p.n||1)*(p.res||16);if(!skIsOrder(l.order,cyc))l.order=skFixOrder(l.order,cyc);if(skNatural(l.order)){delete l.order;return null}return l.order}
 const skSetOrder=(l,o)=>{if(skNatural(o))delete l.order;else l.order=o};
 // the chop layer j plays at step s; one put there (the order made, or dropped when it is the song's own again)
 const skChopAt=(p,j,s)=>{const o=skOrder(p,p.loops[j]);return o?o[s]:s};
 function skPutChop(p,j,s,c){if(skIsVC(p))return;const l=p.loops[j];if(!l)return;const o=skOrder(p,l)?l.order.slice():Array.from({length:(p.n||1)*(p.res||16)},(_,k)=>k);o[s]=c;skSetOrder(l,o)}
 // every place a layer does not play back to its own chop, so what an empty cell would put there is what is drawn under it
 function skTidy(p){(p.loops||[]).forEach((l,j)=>{const o=skOrder(p,l);if(o)skSetOrder(l,o.map((c,s)=>(p.seq||[])[s]===j?c:s))});vcNstTidy(p)}
 // a chopper's notes (THE RULE: the roll holds notes, not runs): p.nst[s] 1 where a note begins; a lit step without it
 // goes on with the note before (the same chop there), else it begins one. Without p.nst (saved before, or a fresh
 // Generate) every run of one chop is one note. vcStartsOf: whether each step begins a note
 function vcStartsOf(p){const q=p&&p.seq||[],n=Array.isArray(p&&p.nst)?p.nst:null;return q.map((j,s)=>j>=0&&(s===0||q[s-1]!==j||(n?!!n[s]:false)))}
 // p.nst made whole (from the notes as they are) before an edit writes a start
 function vcNst(p){const cyc=(p.seq||[]).length;if(!Array.isArray(p.nst)||p.nst.length!==cyc)p.nst=vcStartsOf(p).map(b=>b?1:0);return p.nst}
 function skPutStart(p,s,v){if(!skIsVC(p))return;const n=vcNst(p);if(s>=0&&s<n.length)n[s]=v?1:0}
 // kept only where it says something: 1 at every note's start, dropped when no note begins right after the same chop's
 function vcNstTidy(p){if(skIsVC(p)&&p.words){const st=vcStartsOf(p);['wnote','wvel'].forEach(f=>{if(Array.isArray(p[f]))p[f]=p[f].map((x,s)=>st[s]?x??null:null)})}   // (a word's note and strength: where one starts)
  if(!skIsVC(p)||!Array.isArray(p.nst))return;const q=p.seq||[],st=vcStartsOf(p);p.nst=st.map(b=>b?1:0);if(!q.some((j,s)=>s>0&&j>=0&&q[s-1]===j&&p.nst[s]))delete p.nst}
 // a shuffle: every chop once, in a random order
 function skShuffled(cyc){const a=Array.from({length:cyc},(_,s)=>s);for(let i=a.length-1;i>0;i--){const r=Math.floor(Math.random()*(i+1));[a[i],a[r]]=[a[r],a[i]]}return a}
 // the empty chops: which of a layer's own steps hold nothing to hear (a gap, a breath, a reverb tail, the end of a word
 // that stopped, another stem's bleed). Vocals: a chop sounds when at least a quarter of its 5 ms frames are within
 // 16 dB of the loop's loud level (the level 10% of its frames reach, or 10 dB under the loudest 1% when less of it is
 // sung) and above -60 dBFS. Every other stem: when at least one 5 ms frame is within 16 dB of the loop's sounding level
 // (skLoopGain's: the loudness of what is above -50 dBFS): a hit, and the loud part of its decay; not in the chop's last
 // 4 ms, faded out at the line (a hit's first ms there, early or smeared by the stretch, are the next chop's). Measured on real
 // layers of every stem (vocals at 1/8 and 1/16). An array by chop (true: empty), made once per loop as rendered and
 // step size; null until the loop is in
 const SK_EMPTY_ANY=[-16,1];
 function skEmpty(p,l){if(!l||!l._buf||l._bn!==(p.n||1))return null;const cyc=(p.n||1)*(p.res||16),key=l._bk+'|'+cyc;if(l._eb===l._buf&&l._ek===key)return l._em;
  const b=l._buf,N=b.length,C=b.numberOfChannels,chs=Array.from({length:C},(_,c)=>b.getChannelData(c)),g=Math.pow(10,-50/20),out=new Array(cyc).fill(true),fl=Math.max(1,Math.floor(0.005*b.sampleRate));
  if(skFrom(p.from)==='vocals'){const nf=Math.floor(N/fl),db=new Float64Array(nf);
   for(let f=0;f<nf;f++){let s=0;const i0=f*fl;for(const d of chs)for(let k=i0;k<i0+fl;k++)s+=d[k]*d[k];db[f]=10*Math.log10(s/(fl*C)+1e-20)}
   const live=Array.from(db).filter(x=>x>-60).sort((x,y)=>x-y);
   if(live.length){const q=r=>live[Math.min(live.length-1,Math.floor(r*live.length))],thr=Math.max(Math.max(q(0.9),q(0.99)-10)-16,-60);
    for(let c=0;c<cyc;c++){const f0=Math.floor(Math.round(c*N/cyc)/fl),f1=Math.min(nf,Math.max(f0+1,Math.floor(Math.round((c+1)*N/cyc)/fl)));let k=0;for(let f=f0;f<f1;f++)if(db[f]>thr)k++;out[c]=k<0.25*Math.max(1,f1-f0)}}}
  else{let s2=0,n=0;for(const d of chs)for(let k=0;k<N;k+=8){const v=d[k];if(v>g||v<-g){s2+=v*v;n++}}
   if(n){const [T,D]=SK_EMPTY_ANY,thr=Math.max(s2/n*Math.pow(10,T/10),1e-6)*fl*C;
    for(let c=0;c<cyc;c++){const a=Math.round(c*N/cyc),e=Math.round((c+1)*N/cyc)-Math.round(0.004*b.sampleRate);let hit=0;
     for(let i=a;i+fl<=e&&hit<D;i+=fl){let s=0;for(const d of chs)for(let k=i;k<i+fl;k++)s+=d[k]*d[k];if(s>thr)hit++}
     out[c]=hit<D}}}
  l._eb=b;l._ek=key;l._em=out;return out}
 // whether layer j sounds at step s (its chop there is not empty); a layer not in yet sounds, unless known: then it doesn't
 function skOk(p,known){if(skIsVC(p)){const n=vcChops(p).length;return j=>j>=0&&j<n}return (j,s)=>{const l=p.loops&&p.loops[j];if(!l)return false;const e=skEmpty(p,l);if(!e)return !known;const c=skChopAt(p,j,s);return c>=0&&!e[c]}}
 // the sound changes more often than not (Colin: "a slight probabilistic preference for changing the sound", so no
 // clusters of six of one sample): when a layer is drawn, the one just left weighs SK_STAY of another's (with two layers
 // and a run of 1, it stays one time in three, never none), halved again for every run it has already stayed
 const SK_STAY=0.5,skStay=k=>SK_STAY*Math.pow(0.5,Math.max(0,k-1));
 // a draw by weight (r: a number in [0, 1), Math.random's by default); -1 when nothing weighs
 function skPickW(w,r){const t=w.reduce((a,x)=>a+x,0);if(!(t>0))return -1;let x=(r??Math.random())*t;for(let i=0;i<w.length;i++){x-=w[i];if(x<0)return i}return w.length-1}
 // another layer for step s where j is silent: any that sounds there, the layers next to it (prefs) down-weighted as the
 // one just left is (skStay); else a rest
 function skAlt(ok,count,j,s,prefs){const w=[];for(let q=0;q<count;q++)w.push(q!==j&&ok(q,s)?((prefs||[]).includes(q)?SK_STAY:1):0);return skPickW(w)}
 // a shuffle of a layer's sounding chops over the places it plays: each at most once while there are enough, then again
 function skDealChops(cyc,snd,places){const o=Array.from({length:cyc},(_,s)=>s);let bag=[];
  for(const s of places){if(!bag.length){bag=snd.slice();for(let i=bag.length-1;i>0;i--){const r=Math.floor(Math.random()*(i+1));[bag[i],bag[r]]=[bag[r],bag[i]]}}o[s]=bag.pop()}return o}
 // an order as runs of chops that follow each other in the loop: [[first step, steps, the chop it starts at]]; a place with
 // no chop is no run; a run over the cycle's end joins the one at its start, so one run over the whole cycle (the song's
 // order, or a rotation of it) has no seam
 function skChopRuns(order){const cyc=order.length,runs=[];for(let s=0;s<cyc;s++){const c=order[s];if(!(c>=0))continue;const l=runs[runs.length-1];if(l&&l[0]+l[1]===s&&(l[2]+l[1])%cyc===c)l[1]++;else runs.push([s,1,c])}
  if(runs.length>1){const f=runs[0],l=runs[runs.length-1];if(f[0]===0&&l[0]+l[1]===cyc&&(l[2]+l[1])%cyc===f[2]){runs.shift();l[1]+=f[1]}}return runs}
 // a layer's loop re-cut in its order, the server's arithmetic (stems.skip_loop's runs): each run's samples placed at its steps,
 // faded out over the 4 ms before its last line and in from its first line (skXin), so nothing a chop's song plays after it
 // (the next hit) leaks past the line
 function skReorder(buf,order,xin){const cyc=order.length,N=buf.length,X=Math.max(2,Math.round(0.004*buf.sampleRate)),XI=Math.max(2,Math.round(xin*buf.sampleRate)),out=AC.createBuffer(buf.numberOfChannels,N,buf.sampleRate);
  for(const [s0,L,c0] of skChopRuns(order)){const a=Math.round(s0*N/cyc),b=Math.round((s0+L)*N/cyc),n=b-a,src=Math.round(c0*N/cyc);
   for(let ch=0;ch<buf.numberOfChannels;ch++){const y=buf.getChannelData(ch),o=out.getChannelData(ch);
    for(let i=0;i<n;i++){let w=1;if(L<cyc){if(i<XI)w*=(i+0.5)/XI;if(i>=n-X)w*=(n-i-0.5)/X}o[(((a+i)%N)+N)%N]+=y[(((src+i)%N)+N)%N]*w}}}
  return out}
 // what a layer plays (and what its picture draws): its loop as rendered, or that loop re-cut in its order, made once per loop and order
 function skBuf(p,l){const o=skOrder(p,l);if(!o||!l._buf)return l._buf;const key=l._bk+'|'+o.join(',');if(l._pk!==key){l._pb=skReorder(l._buf,o,skXin(skFrom(p.from)));l._pk=key}return l._pb}
 // the drawn melody on a vocals slicer (static/slicetune.js has the model, the resolver and the engine; the strip and
 // the Live set do the same on the server, mix/slicetune.py). While the slicer has a melody each layer plays a pass of
 // its cycle at a time (skipTick): as each pass is scheduled the melody is resolved for that pass (seeded by it, so a
 // note's chances draw anew each time), sung by the layer in its own register, and the layer plays that pass's bake,
 // asked of the worker passes ahead; a pass whose bake is not back in time plays as it is, never late. Passes that
 // resolve the same share a bake.
 // SKT.slow: milliseconds the worker waits before each bake (a test's slow worker); SKT.log: the passes as scheduled
 const SKT={worker:null,jobs:new Map(),reg:new Set(),job:0,slow:0,log:[],cuts:0,flog:[]};  // (flog: the feel's runs as scheduled, skipTick)  // (cuts: per-pass buffers made, skCutBuf)
 {const base=((document.currentScript&&document.currentScript.src)||'').replace(/studio\.js(\?.*)?$/,'')||'studio/';
  try{const s=document.createElement('script');s.src=base+'slicetune.js';document.head.appendChild(s)}catch(e){}
  try{const s=document.createElement('script');s.src=base+'stepgen.js';document.head.appendChild(s)}catch(e){}   // (Generate's: skPattern)
  try{SKT.worker=new Worker(base+'slicetune.js');SKT.worker.onmessage=e=>skTuneDone(e.data);SKT.worker.onerror=()=>{SKT.worker=null}}catch(e){SKT.worker=null}}
 function skTunes(p){return skFrom(p.from)==='vocals'&&!!skPitch(p)}
 // the song's pitch on the layer's own loop (api/stems/contour, the render's request): asked once per render; null until it is in
 function skContour(l){if(!l._bk||!l._rq)return null;if(l._ct&&l._ct.key===l._bk)return l._ct.hz?l._ct:null;
  const c=l._ct={key:l._bk,hz:null};api('api/stems/contour',l._rq).then(r=>{if(l._ct!==c)return;if(r.pending){setTimeout(()=>{if(l._ct===c)l._ct=null},2500);return}c.hop=r.hop;c.hz=Float64Array.from(r.hz)}).catch(e=>{if(l._ct===c)c.err=e.message});return null}
 // pass k of layer l, tuned: its bake when it is back, else null (asked for now, if it hasn't been)
 // c: the pass's cut ({o, fx}: skCutOf, with Variations), else the layer's own order
 function skTuneFor(p,l,k,c){const T=window.SLICETUNE;if(!T||!SKT.worker||!l._buf||!skTunes(p))return null;const ct=skContour(l);if(!ct)return null;
  const cyc=(p.n||1)*(p.res||16),root=T.rootOf(skKey());if(ct.root!==root){ct.root=root;ct.anc=T.anchor(ct.hz,root)}
  const res=T.resolveAt(p.pitch.length===skPsteps(p)?p.pitch:skPitch(p),p.pseed||1,cyc,k,ct.anc);if(!res)return null;
  const o=c?c.o:skOrder(p,l),fx=c&&c.fx||null,mode=p.formant==='move'?'move':'keep',B=c&&skCutBuf(p,l,c)||skBuf(p,l),bk=l._bk+'|'+(o?o.join(','):'')+(fx?'|'+T.fxSig(fx):''),h=bk+'#'+mode+T.sig(res),C=l._tc||(l._tc=new Map());
  if(C.has(h)){const v=C.get(h);C.delete(h);C.set(h,v);return v.buf||null}
  if(!SKT.reg.has(bk)){if(!ct.m)ct.m=T.prep(ct.hz);const chs=[];for(let c=0;c<B.numberOfChannels;c++)chs.push(B.getChannelData(c).slice());
   SKT.worker.postMessage({type:'buf',key:bk,chs,sr:B.sampleRate,m:T.reorder(ct.m,ct.hop,B.sampleRate,B.length,o,fx),hop:ct.hop},chs.map(c=>c.buffer));if(SKT.reg.size>64)SKT.reg.clear();SKT.reg.add(bk)}
  const job=++SKT.job,v={buf:null,job};C.set(h,v);while(C.size>8)C.delete(C.keys().next().value);
  SKT.jobs.set(job,{l,h,v,sr:B.sampleRate});SKT.worker.postMessage({type:'bake',job,key:bk,res,mode,delay:SKT.slow||0});return null}
 // for the console and the tests: CRATE.skTune.set(id, steps) gives a slicer its melody (steps[s]: null, or {n, g, w,
 // alts}) and keeps it as an edit does (saved, undoable); resolve(id, j, pass): layer j's targets that pass
 SKT.set=(id,steps)=>{const p=MX.slots[id];if(!isSk(p))return false;const t=window.SLICETUNE?window.SLICETUNE.clean(steps,(p.n||1)*(p.res||16)):steps;if(t)p.pitch=t;else delete p.pitch;skChanged(id);return true};
 SKT.resolve=(id,j,k)=>{const p=MX.slots[id],l=p?.loops?.[j],T=window.SLICETUNE,ct=l&&skContour(l);return ct&&T?T.resolveAt(p.pitch,p.pseed||1,(p.n||1)*(p.res||16),k,T.anchor(ct.hz,T.rootOf(skKey()))):null};
 // ---- the Variations as they play (static/slicetune.js vary): each pass of the slicer resolved from p.pseed, once while
 // nothing it rests on changes (the sequence, the conditions, the settings, the layers' orders and which of their chops
 // are known to be empty: skEmpty, unknown ones counted as sounding). skVarNow: that input, or null when the slicer has
 // no Variations (the gate reads p.seq as before)
 // the feel on a slicer (Generate's accent a step: skFeelOut); its run starting at step s of pass P, as
 // SLICETUNE.feelRuns gives it on that pass's line ([s, L, layer, velocity]), or null
 function skFeelOn(p){const T=window.SLICETUNE;return !!T&&!skIsVC(p)&&T.feelOn(p,(p.n||1)*(p.res||16))}
 function skFeelAt(p,VV,P,s,F){const T=window.SLICETUNE,cyc=(p.n||1)*(p.res||16),line=VV?skPassOf(VV,P).seq:(p.seq||[]).slice(0,cyc),key=JSON.stringify([line,F]),C=p._fr||(p._fr=new Map());
  let r=C.get(key);if(!r){r=T.feelRuns(line,F);C.set(key,r);while(C.size>16)C.delete(C.keys().next().value)}return r.find(x=>x[0]===s)||null}
 function skVarOn(p){const t=skTrack(p);return !!(t.fill||t.vary||t.drift||vcConds(p))}
 function skVarNow(p){if(!window.SLICETUNE||!isSk(p)||!skVarOn(p)){p._vv=null;return null}
  const ems=p.loops.map(l=>skEmpty(p,l)),t=skTrack(p),cond=vcConds(p),key=JSON.stringify([p.seq,cond,t,p.loops.map(l=>skOrder(p,l)),ems.map((e,j)=>e?p.loops[j]._bk:0)]);
  if(p._vv&&p._vv.key===key)return p._vv;
  p._vv={key,cache:new Map(),V:{...t,seq:(p.seq||[]).slice(),cond,layers:p.loops.map((l,j)=>({order:skOrder(p,l)?l.order.slice():null,em:ems[j]}))}};return p._vv}
 function skPassOf(VV,k){const C=VV.cache;if(C.has(k))return C.get(k);const T=window.SLICETUNE,r=T.repeats?T.repeats(T.vary(VV.V,k),VV.V):T.vary(VV.V,k);/* (its own seeded pick of another layer: skAlt draws at random, so the server's passes would differ) */C.set(k,r);while(C.size>24)C.delete(C.keys().next().value);return r}
 // the layer playing absolute step k: its pass's (Variations), else the sequence's
 function skLayerAt(p,VV,k,cyc){if(!VV)return p.seq[((k%cyc)+cyc)%cyc];const P=Math.floor(k/cyc);return skPassOf(VV,P).seq[k-P*cyc]}
 // whether its layers play a pass at a time: sung (a melody), or their chops vary, or a step has an effect
 function skPerPass(p,VV){return skTunes(p)||!!(VV&&(VV.V.vary||(VV.V.cond||[]).some(c=>c&&c.fx)))}
 // pass k of layer j: its chops that pass and that pass's effects on the steps it plays ({o, fx}; o: its own order when not varied)
 function skCutOf(p,VV,l,j,k){let o=skOrder(p,l),fx=null;if(VV){const r=skPassOf(VV,k);if(r.orders[j])o=r.orders[j];const f=r.fx.map((x,s)=>x&&r.seq[s]===j?x:null);if(f.some(Boolean))fx=f}return {o,fx}}
 // that as audio: the layer's loop cut so (SLICETUNE.cut), made once per order and effects (a few kept); null when it is the layer as placed (skBuf)
 function skCutBuf(p,l,c){const T=window.SLICETUNE,pl=skOrder(p,l);if(!T||!l._buf||!c.fx&&(c.o===pl||c.o&&pl&&c.o.join()===pl.join()))return null;
  const key=l._bk+'|'+(c.o?c.o.join(','):'')+'|'+T.fxSig(c.fx),M=l._vb||(l._vb=new Map());if(M.has(key))return M.get(key);
  const b=l._buf,chs=[];for(let ch=0;ch<b.numberOfChannels;ch++)chs.push(b.getChannelData(ch));const out=T.cut(chs,b.sampleRate,c.o,skXin(skFrom(p.from)),c.fx),B=AC.createBuffer(out.length,b.length,b.sampleRate);out.forEach((x,ch)=>B.copyToChannel(x,ch));
  M.set(key,B);while(M.size>8)M.delete(M.keys().next().value);SKT.cuts++;return B}
 // what pass k of layer j plays: its bake when it is sung and the bake is back, else its cut, else null (the layer as placed)
 function skPassBuf(p,VV,l,j,k){const c=skCutOf(p,VV,l,j,k);if(skTunes(p)){const tb=skTuneFor(p,l,k,c);if(tb)return {buf:tb,tuned:true}}const B=skCutBuf(p,l,c);return B?{buf:B,tuned:false}:null}
 function skTuneDone(d){const j=SKT.jobs.get(d.job);SKT.jobs.delete(d.job);if(!j)return;
  if(d.missing){SKT.reg.delete(d.key);if(j.l._tc&&j.l._tc.get(j.h)===j.v)j.l._tc.delete(j.h);return}   // (the worker let the audio go: sent again next time)
  const b=AC.createBuffer(d.chs.length,d.chs[0].length,j.sr);d.chs.forEach((c,i)=>b.copyToChannel(c,i));j.v.buf=b;j.v.ms=d.ms}
 // a new sequence: static/stepgen.js's pattern (STEPGEN.generate: the layers its voices; res: steps a bar; seed: a new
 // one when not given). ok(j, s): whether layer j sounds at step s (skOk). Until stepgen.js is in: runs of run[0]..run[1]
 // steps, each on a layer drawn at random, the one just left down-weighted, not left out (skStay), a step where its
 // layer is silent to another that sounds there (skAlt), else a rest, thinned to the density
 function skipRandom(count,steps,run,dens,ok,res,seed){const G=window.STEPGEN;if(G)return G.generate({voices:count,steps,res:res||16,density:skDens(dens),run:skRun(run),seed:seed||1+Math.floor(Math.random()*2147483646),ok}).seq;
  const [lo,hi]=skRun(run),seq=[];ok=ok||(()=>true);let pj=-1,k=0;
  while(seq.length<steps){const len=lo+Math.floor(Math.random()*(hi-lo+1)),j=count>0?skPickW(Array.from({length:count},(_,q)=>q===pj?skStay(k):1)):-1;k=j===pj?k+1:1;pj=j;
   for(let i=0;i<len&&seq.length<steps;i++){const s=seq.length;seq.push(j<0||ok(j,s)?j:skAlt(ok,count,j,s,[seq[s-1]]))}}
  return skDensify(seq,count,skDens(dens),ok)}
 // the runs of a sequence: [[start, length, loop], ...]
 const skRuns=seq=>{const out=[];for(let s=0;s<seq.length;s++){const l=out[out.length-1];if(l&&l[2]===seq[s])l[1]++;else out.push([s,1,seq[s]])}return out};
 // the share of the cycle that plays, kept in whole runs: too many hits and runs go to rests (the one that would
 // overshoot cut at its end); too few and rests fill with a loop, the ones either side down-weighted (skStay).
 // What counts is what sounds (ok, as skipRandom's): a lit step on a silent chop (put there by hand) is neither counted
 // nor cut, and a rest fills only with a layer that sounds at that step; where none does it stays a rest, so a target
 // more than the layers can sound is filled as far as it can be. cap: fill only, at most that many steps (a deal's repair)
 function skDensify(seq,count,dens,ok,cap){const out=seq.slice(),target=Math.round(dens*out.length);if(count<1){out.fill(-1);return out}
  const shuffle=a=>{for(let i=a.length-1;i>0;i--){const r=Math.floor(Math.random()*(i+1));[a[i],a[r]]=[a[r],a[i]]}return a};
  ok=ok||(()=>true);const snd=s=>out[s]>=0&&ok(out[s],s);
  let h=0;for(let s=0;s<out.length;s++)if(snd(s))h++;
  if(h>target&&cap==null)for(const [a,len] of shuffle(skRuns(out).filter(r=>r[2]>=0))){if(h<=target)break;for(let s=a+len-1;s>=a&&h>target;s--)if(snd(s)){out[s]=-1;h--}}
  else if(h<target){let room=cap==null?target-h:Math.min(cap,target-h);
   for(const [a,len] of shuffle(skRuns(out).filter(r=>r[2]<0))){if(room<=0)break;const before=out[a-1],after=out[a+len],near=q=>q===before||q===after?SK_STAY:1,j=skPickW(Array.from({length:count},(_,q)=>near(q)));
    for(let s=a,cur=j;s<a+len&&room>0;s++){let k=ok(cur,s)?cur:ok(j,s)?j:-1;
     if(k<0)k=skPickW(Array.from({length:count},(_,q)=>ok(q,s)?near(q):0));
     if(k<0)continue;out[s]=k;cur=k;room--}}}
  return out}
 // ---------- Generate: static/stepgen.js (window.STEPGEN, a voice-agnostic step generator: a motif,
 // a home layer, phrases over longer cycles, the sound changing more often than it stays, a fixed rank the density
 // keeps the top of), with the layers as its voices, skOk as which sound where and skOnChops as their onsets. p.rseed:
 // the press's seed, kept with the slicer (↶ ↷, ⌘Z and saving give the same pattern back)
 // the attacks in a loop (the sketchpad's skOnsets, round the loop, a little keener: a sung syllable rises less than a
 // hit): where the level rises 3 dB or more over 20 ms,
 // within 30 dB of its peak, 90 ms apart at least. -> seconds
 function skAttacks(b){const sr=b.sampleRate,hop=256,n=Math.floor(b.length/hop),e=new Float32Array(n),chs=Array.from({length:b.numberOfChannels},(_,c)=>b.getChannelData(c));
  for(let i=0;i<n;i++){let s=0;for(const d of chs)for(let k=i*hop;k<(i+1)*hop;k++)s+=d[k]*d[k];e[i]=10*Math.log10(1e-12+s/(hop*chs.length))}
  let pk=-200;for(let i=0;i<n;i++)pk=Math.max(pk,e[i]);const floor=pk-30,w=Math.max(1,Math.round(0.02*sr/hop)),gap=Math.round(0.09*sr/hop),f=new Float32Array(n);
  for(let i=0;i<n;i++){let pre=-200;for(let k=1;k<=w;k++)pre=Math.max(pre,e[(i-k+n)%n]);f[i]=e[i]>floor?Math.max(0,e[i]-pre):0}
  const v=[];let last=-1e9;for(let i=0;i<n;i++){const a=f[(i-1+n)%n],c=f[(i+1)%n];if(f[i]>=3&&f[i]>=a&&f[i]>=c){if(i-last>gap){v.push(i*hop/sr);last=i}else if(f[i]>f[Math.round(v[v.length-1]*sr/hop)]){v[v.length-1]=i*hop/sr;last=i}}}
  return v}
 // a layer's chops that start a syllable or a hit: an attack from 30 ms before the step's line to a third into it.
 // Made once per loop as rendered and step size; null until the loop is in
 function skOnChops(p,l){if(!l||!l._buf||l._bn!==(p.n||1))return null;const cyc=(p.n||1)*(p.res||16),key=l._bk+'|'+cyc;if(l._ob===l._buf&&l._ok2===key)return l._oc;
  const sl=l._buf.duration/cyc,out=new Array(cyc).fill(false);
  skAttacks(l._buf).forEach(t=>{const c=Math.floor((t+0.03)/sl);if(c>=0&&c<cyc&&t<=c*sl+sl/3)out[c]=true});l._ob=l._buf;l._ok2=key;l._oc=out;return out}
 // Generate on the Step Slicer and the Vocal Chopper (its button; a chopper's 🎲, a new chopper and Find chops run it too):
 // the one Generate, GEN (static/mx-generate.js), with these options. A slicer's layers are its voices, skOk which sound
 // where and skOnChops their onsets; a chopper's chops are its voices, each sounding anywhere (only the density makes
 // rests), each starting where it was sung in its bar (vcOwnStep). Without stepgen.js: skipRandom's runs, and skDensify
 // for the density. A press writes p.seq (its notes begin again: no p.nst) and its feel (vcFeel); skChanged tidies after.
 // p.rseed: the press's seed, kept with the slicer (↶ ↷, ⌘Z and saving give the same pattern back)
 function skGenerateFeel(p,seed){
  const T=window.SLICETUNE;
  if(skIsVC(p)||!T)return vcFeel(p,seed);
  const steps=SK_GEN.steps(p),V=skVarNow(p),attacks=[],F={acc:new Array(steps).fill(0)};
  const passes=V?T.passes(V.V.cond,V.V,steps):1;
  for(let k=0;k<passes;k++){
   const line=V?skPassOf(V,k).seq:p.seq;
   for(const [s] of T.feelRuns(line,F))attacks.push(s);
  }
  vcFeel(p,seed,attacks)}
 const SK_GEN={steps:p=>(p.n||1)*(p.res||16),res:p=>p.res||16,run:p=>skRun(p.run),dens:p=>skDens(p.density),read:p=>p.seq,write:(p,seq)=>{p.seq=seq},
  put:(p,seq,seed)=>{p.rseed=seed;p.seq=seq;delete p.nst;MX.skSel=null},feel:skGenerateFeel,done:id=>{MX.skSel=null;skChanged(id)}};
 GEN.kind('slice',{...SK_GEN,voices:p=>(p.loops||[]).length,ok:p=>skOk(p),onsets:p=>(p.loops||[]).map(l=>skOnChops(p,l)),ready:()=>true,
  thin:(p,seq,d)=>skDensify(seq,(p.loops||[]).length,d,skOk(p)),alone:(p,seed)=>skipRandom((p.loops||[]).length,SK_GEN.steps(p),skRun(p.run),skDens(p.density),skOk(p),p.res||16,seed)});
 GEN.kind('chop',{...SK_GEN,own:(p,seed)=>!!words&&words.make(p,seed),voices:p=>vcChops(p).length,ok:()=>()=>true,ready:p=>vcChops(p).length>0,
  onsets:p=>{const cyc=SK_GEN.steps(p);return vcChops(p).map((c,j)=>{const o=new Array(cyc).fill(false),s=vcOwnStep(p,j);if(s!=null)o[s]=true;return o})},
  thin:(p,seq,d)=>skDensify(seq,vcChops(p).length,d,()=>true),
  alone:p=>{const n=vcChops(p).length,blank=new Array(SK_GEN.steps(p)).fill(-1);return n?skDensify(blank,n,skDens(p.density),()=>true):blank},
  after:(p,out)=>{if(vcChops(p).length&&skDens(p.density)>0&&!out.some(j=>j>=0)){const s=vcOwnStep(p,0);out[s!=null?s:0]=0}return out}});   // (a density over 0 never leaves the roll empty)
 // the mixer's state with this track's loops in it as drums parts, so the dice leaves their songs out as it does the other tracks'
 function skipState(id,loops,from){const s=state();loops.forEach((l,i)=>{s.slots[id+'~'+i]={stem:skStem(skFrom(from)),track:l.track,bar0:l.bar0,n:l.n||1,k:l.k||1,off:0}});return s}
 const skLoopOf=(q,n,speed=1)=>({track:q.track,bar0:q.bar0,n,k:(q.k||1)*speed,semis:q.semis||0,artist:q.artist||'',title:q.title||''});
 // whole: for a chopper of whole words: bars that have them (the first of a new one: a voice you kept, when one suits), each at its own pitch
 async function skipDeal(id,count,n,rec,via,have,from,speed,whole){const loops=have.slice();speed=speed||1;from=skFrom(from);
  for(let i=loops.length;i<count;i++){let r;try{r=await api('api/stems/pick',{stem:skPickStem(from),slot:id,state:skipState(id,loops,from),avoid:rec.filter(Number.isInteger).slice(-60),n,deal:via,fav:!!MX.favOnly,...(from==='vocals'?{free_tempo:true}:{}),...(whole?{words:1,...(i?{}:{kept:1})}:{})})}catch(e){toast('Studio: '+e.message);loops.err=true;break}
   if(!r||!r.part){if(r&&r.favs!=null)loops.favs=r.favs;break}const q=r.part;loops.push(skLoopOf(whole?{...q,k:1,semis:0}:q,n,speed));rec.push(q.track);if(rec.length>80)rec.splice(0,rec.length-80)}
  try{localStorage.setItem('dcStemsRecent',JSON.stringify(MX.recent))}catch(e){}
  return loops}
 // one row's die: another loop of the stem for that row alone (the others, and the sequence, stay)
 async function skipDealOne(id,j){const p=MX.slots[id],put=MX._put;if(!isSk(p)||!p.loops[j]||p.lock)return;const rec=MX.recent[id]||(MX.recent[id]=[]),from=skFrom(p.from);
  let r;try{r=await api('api/stems/pick',{stem:skPickStem(from),slot:id,state:state(),avoid:rec.filter(Number.isInteger).slice(-60),n:skIsVC(p)?vcDealN(p):p.n||1,deal:'dice',fav:!!MX.favOnly,...(skIsVC(p)?{free_tempo:true}:{}),...(p.words?{words:1}:{})})}catch(e){toast('Studio: '+e.message);return}
  if(put!==MX._put||MX.slots[id]!==p||!p.loops[j])return;if(!r||!r.part){toast(r&&r.favs!=null?favMiss(id,r.favs):`no other ${skFromName(from)} part fits this tempo${PITCHED.has(from)?' and key':''}`);return}
  const o=p.loops[j].order;p.loops[j]=skLoopOf(p.words?{...r.part,k:1,semis:0}:r.part,skIsVC(p)?vcBars(p):p.n||1,TR.speedOf(p));vcAll(p,[p.loops[j]]);if(skIsVC(p))p._roll1=1;if(o)p.loops[j].order=o;p.loops[j]._deal=1;rec.push(r.part.track);if(rec.length>80)rec.splice(0,rec.length-80);try{localStorage.setItem('dcStemsRecent',JSON.stringify(MX.recent))}catch(e){}
  if(j===0){p.artist=p.loops[0].artist;p.title=p.loops[0].title}hpush(id);await sync()}
 // a row taken out (×): the loops after it move up, its steps fill back to the density with the loops that stay
 function skipRemoveLoop(id,j){const p=MX.slots[id];if(!isSk(p)||p.loops.length<2||!p.loops[j])return;p.loops.splice(j,1);
  if(skIsVC(p)){if(j===0){p.artist=p.loops[0].artist;p.title=p.loops[0].title}MX.skMenu=null;hpush(id);skChanged(id,true);return}  // (a chopper: its waveform made again, its chops found again)
  p.seq=skDensify((p.seq||[]).map(x=>x===j?-1:x>j?x-1:x),p.loops.length,skDens(p.density),skOk(p));if(j===0){p.artist=p.loops[0].artist;p.title=p.loops[0].title}MX.skSel=null;hpush(id);skChanged(id)}
 // the die: new loops (as many as before), the sequence kept, as a rack keeps its pattern through a new kit
 async function skipRoll(id,quiet,via,dflt){if(!MX.slots[id])await skdWait();const old=MX.slots[id],D=dflt===undefined?(old?null:skdFor(skFrom(old&&old.from))):dflt||null;  // (D: the stem's saved default, for a new slicer or one whose stem changed while still untouched)
  if(old&&old.lock&&via!=='role'&&via!=='from')return;const put=MX._put;
  const rec=MX.recent[id]||(MX.recent[id]=[]),n=D?D.n:isSk(old)&&old.n>0?old.n:1,speed=D&&D.fx.speed||TR.speedOf(old),res=D?D.res:old&&[8,16,32].includes(old.res)?old.res:16,run=skRun(D?D.run:old&&old.run),dens=skDens(D?D.density:old&&old.density!=null?old.density:0.875),from=skFrom(old&&old.from),count=D?D.count:isSk(old)&&old.loops.length?old.loops.length:skIsVC(old)?2:4;  // (a slicer left empty deals four again; a Vocal Chopper starts with two)
  const keep=old?{...tkKept(old),speed:old.speed,...(isSk(old)&&old.n===n?skMelody(old):{}),...(isSk(old)?skVarOut(old):{})}:{db:-2};
  if(D)Object.assign(keep,D.db!==undefined?{db:D.db}:{},D.fx,D.var);  // (the melody too: the die deals new voices to sing it)
  if(has(old)&&!(isSk(old)&&!old.loops.length)&&!(MX.hist[id]||[]).length)hpush(id);  // (not a new Vocal Chopper's empty start)
  const whole=skIsVC(old)&&via!=='from'&&!!words&&(old.words||words.start());   // (whole words: what a new chopper's start says)
  const loops=await skipDeal(id,count,skIsVC(old)?vcDealN(old):n,rec,via||'dice',[],from,speed,whole);   // (a chopper's loops: its Bars each)
  if(put!==MX._put||MX.slots[id]!==old||!MX.order.includes(id))return;vcAll(old,loops);const fresh0=skIsVC(old)&&via!=='from';   // (a chopper's 🎲: new loops, new chops (even chopped by hand before) and Generate)  // (the track went or changed while the loops were picked)
  if(!loops.length&&loops.favs!=null){if(!quiet)toast(favMiss(id,loops.favs));return 'fav'}  // (favorites only, none fits: the slicer keeps its loops)
  if(!loops.length&&!quiet&&!loops.err)toast(`no ${skFromName(from)} part fits this tempo${PITCHED.has(from)?' and key':''}: try another tempo, or prepare more songs${from==='low'||from==='tops'?' (digitalcrate stems --tops-only makes Tops for songs that lack them)':''}`);
  const cyc=n*res,seq=isSk(old)&&Array.isArray(old.seq)&&old.seq.length===cyc&&old.seq.some(j=>j>=0&&j<loops.length)?old.seq.map(j=>j<loops.length?j:-1):skipRandom(loops.length,cyc,run,dens,null,res),fresh=!(isSk(old)&&Array.isArray(old.seq)&&old.seq.length===cyc&&old.seq.some(j=>j>=0&&j<loops.length));  // (fresh: no sequence to keep; its own is drawn (skGen) once the audio is in)
  loops.forEach((l,j)=>{const o=old?.loops?.[j]?.order;if(skIsOrder(o,cyc)&&!skNatural(o))l.order=o.slice();l._deal=1});  // (each row's order kept through the deal, as the sequence is; _deal: its steps repaired once its audio is in, skRepair)
  stopSrc(id);  // (the old loops played on while the new ones were picked; their voices go with their slot)
  MX.slots[id]=Object.assign(keep,{...(skIsVC(old)&&old.vbars?{vbars:old.vbars}:{}),...(fresh0?{_find:1}:{}),stem:'skip',from,loops,seq,res,n,run,density:dens,ck:1,...(fresh?{rseed:1+Math.floor(Math.random()*2147483646),_gen:1}:old?.rseed?{rseed:old.rseed}:{}),artist:loops[0]?.artist||'',title:loops[0]?.title||'',since:performance.now(),_next:null});if(whole&&!old.words)words.turn(MX.slots[id]);
  if(!old||(via==='from'&&D))MX.slots[id]._skd0=JSON.stringify(skdCapture(MX.slots[id]));  // (what "untouched" is compared with)
  MX.skSel=null;hpush(id);await sync()}
 // a deal's repair, once every layer's audio is in: each lit step of a dealt layer (_deal) whose chop is empty there
 // goes to the layer next to it if that sounds there, else to another that does, else it rests; the density then fills
 // back as many as went to rests, with layers that sound. Part of the deal's step (↶ ↷ and ⌘Z), not one of its own;
 // the other layers' chops and the melody stay
 function skRepair(id,p){const L=p.loops||[],old=!p.ck;if(!(old||p._gen||L.some(l=>l._deal))||!L.every(l=>l._buf||l._err)||!L.some(l=>l._buf))return;
  if(p._gen){delete p._gen;L.forEach(l=>{delete l._deal});p.ck=1;save();UN.t=performance.now();p.seq=GEN.fresh(p,p.rseed);skGenerateFeel(p,p.rseed);skChanged(id);return}  // (a fresh slicer: Generate's pattern, in the deal's step)
  const dealt=new Set();L.forEach((l,j)=>{if((old||l._deal)&&l._buf)dealt.add(j);delete l._deal});p.ck=1;  // (ck: its steps checked; a slicer saved before there was a check has every layer's checked once, as a deal's are)
  const ok=skOk(p,true),seq=(p.seq||[]).slice();let lost=0,moved=0;
  for(let s=0;s<seq.length;s++){const j=seq[s];if(!(j>=0)||!dealt.has(j)||ok(j,s))continue;const k=skAlt(ok,L.length,j,s,[seq[s-1],seq[s+1]]);seq[s]=k;if(k<0)lost++;else moved++}
  if(!lost&&!moved)return;
  save();UN.t=performance.now();  // (the deal as it came noted first, then this change folded into that step)
  p.seq=lost?skDensify(seq,L.length,skDens(p.density),ok,lost):seq;skChanged(id)}
 // each loop rendered at the tempo, the whole kit, n bars (stems.render), decoded once per tempo and length
 // what a layer's loop is rendered from. semis: its song's shift to the mix's key, as the server has it
 const skAsk=(p,l,semis,info)=>{const from=skFrom(p.from),n=p.n||1,bpm=MX.bpm;return l.bounce?{track:l.track,stem:skStem(from),bar0:l.bar0,n,bpm,bounce:l.bounce,key:MX.key||(info&&info.key)||undefined}:{track:l.track,stem:skStem(from),bar0:l.bar0,n,k:l.k||1,bpm,semis:PITCHED.has(from)?semis||0:0,whole:from==='drums'||undefined,groove:gProf(null,info)}};
 async function syncSkip(id,p,current,info){if(skIsVC(p))return vcSync(id,p,current,info);const owns=()=>current()&&MX.slots[id]===p;p.err=null;const bpm=MX.bpm,n=p.n||1,from=skFrom(p.from),pitched=PITCHED.has(from);
  p.loops.forEach((l,i)=>{const s=info&&info.slots&&info.slots[id+'~'+i];if(s&&Number.isFinite(+s.semis))l.semis=+s.semis});
  const gp=gProf(null,info),want=l=>[from,l.track,l.bar0,n,l.k||1,pitched?l.semis||0:0,bpm].join('|')+(l.bounce?'|b'+l.bounce+'|'+(MX.key||(info&&info.key)||''):'')+gSig(gp);
  if(p.loops.some(l=>!(l._buf&&l._bk===want(l)))){p._loading=true;hint(id)}
  await Promise.all(p.loops.map(async l=>{const key=want(l);if(l._buf&&l._bk===key)return;
   const rq=skAsk(p,l,l.semis,info);
   try{const r=await api('api/stems/render',rq);const b=await decode(url(r.url));if(owns()&&want(l)===key){l._raw=b;l._buf=skTenvBuf(p,l);l._bk=key;l._bn=n;l._rq=l.bounce?null:rq;l._gain=skLoopGain(b);delete l._err}}catch(e){if(owns())l._err=e.message}}));
  if(skTunes(p))p.loops.forEach(l=>skTuneFor(p,l,0));   // (a sung layer's contour, and its first pass, asked before it plays)
  if(owns()){p._loading=false;skRepair(id,p);if(p._c)apply(id)}}
 // the voices (osTick calls this): a looping source a loop, started on the mixer's phase through the track's chain,
 // its gain gated on the step clock a little ahead: open where its loop owns the step, shut elsewhere; it shuts over the
 // 4 ms before a line it loses and opens from a line it takes (skXin), as the server's render does. A loop that went, or
 // whose audio or the clock changed, is dropped; a new one joins
 function skipTick(now){MX.order.forEach(id=>{const p=MX.slots[id];if(role(id)!=='skip'||!isSk(p)||!(p.seq||[]).length)return;if(skIsVC(p)){vcTick(id,p,now);return}
   if(!p._c){chain(id);apply(id)}const res=p.res||16,sl=barLenM()/res,cyc=p.seq.length,X=0.004,XI=skXin(skFrom(p.from)),S=p._sk||(p._sk=[]),VV=skVarNow(p),per=skPerPass(p,VV);
   // the slicer at step k, or an idea for it being heard (static/mx-explore.js): {q, VV, cyc, FE}
   const PQ=new Map(),at=k=>{const q=heard(id,p,Math.max(0,k),res);let m=PQ.get(q);if(!m)PQ.set(q,m=q===p?{q,VV,cyc,FE}:{q,VV:skVarNow(q),cyc:q.seq.length,FE:skFeelOn(q)?skFeelOut(q):null});return m},layerAt=k=>{const m=at(k);return skLayerAt(m.q,m.VV,k,m.cyc)};
   // Move gates and accents together. The layer's source clock never moves.
   const timing=p.shotSwing>0||p.shotTime>0,dynamics=p.shotDynamics>0,FE=skFeelOn(p)?skFeelOut(p):null;
   const edge=k=>MX.t0+k*sl+(timing?voices.feel(p,k%cyc,sl).offset:0);
   function runGain(k){
    const m=at(k),s=k%m.cyc,f=m.FE&&skFeelAt(m.q,m.VV,Math.floor(k/m.cyc),s,m.FE);
    return (f?f[3]:1)*(dynamics?voices.feel(p,s,sl).gain:1);
   }
   for(let i=S.length-1;i>=0;i--){const e=S[i];if(!p.loops.includes(e.l)||e.buf!==skBuf(p,e.l)||e.sl!==sl||e.t0!==MX.t0||!!e.passes!==per){skVoiceStop(e);S.splice(i,1)}}
   p.loops.forEach((l,i)=>{if(!l._buf||S.some(e=>e.l===l))return;const B=skBuf(p,l),when=Math.max(now+0.03,MX.t0),g=AC.createGain();
    const norm=AC.createGain(),fg=AC.createGain();norm.gain.value=l._gain||1;g.connect(fg);fg.connect(norm);norm.connect(p._c.in);
    let k=Math.floor((when-MX.t0)/sl+1e-6);
    if(timing){if(edge(k)>when)k--;else if(edge(k+1)<=when)k++}
    const v=k>=0&&layerAt(k)===i?1:0;
    if(v&&(timing||dynamics)&&(at(k).FE||dynamics)){
     let first=k;while(first%cyc&&layerAt(first-1)===i)first--;
     fg.gain.setValueAtTime(runGain(first),when);
    }
    g.gain.setValueAtTime(v,when);if(per){S.push({l,g,fg,fgOn:dynamics||!!FE,buf:B,v,k,t:when,sl,t0:MX.t0,passes:new Map()});return}   // (its passes: below)
    const src=voices.layer(AC,g,B,when,MX.t0);if(!src)return;
    S.push({l,src,g,fg,fgOn:dynamics||!!FE,buf:B,v,k,t:when,sl,t0:MX.t0})});
   // a sung layer (the slicer has a melody): each pass of its cycle its own source, started on the pass's line (or where the voice joins) and
   // stopped on the next, playing that pass's bake when it is back and the layer as it is when not; bakes asked 2 passes ahead
   S.forEach(e=>{if(!e.passes)return;const d=e.buf.duration,j=p.loops.indexOf(e.l),k0=Math.floor((Math.max(e.t,now)-MX.t0)/d),k1=Math.floor((now+0.25-MX.t0)/d);
    for(let k=k0;k<=k1;k++){if(e.passes.has(k))continue;const ps=MX.t0+k*d,pe=ps+d,st=Math.max(ps,e.t,AC.currentTime+0.005);if(st>=pe-0.001)continue;
     const m=at(k*cyc),pb=skPassBuf(m.q,m.VV,e.l,j,k),src=voices.layer(AC,e.g,pb?pb.buf:e.buf,st,ps,pe);if(!src)continue;
     e.passes.set(k,{src,tuned:!!pb&&pb.tuned,end:pe});SKT.log.push({id,j,pass:k,tuned:!!pb&&pb.tuned,cut:!!pb&&!pb.tuned,at:st});if(SKT.log.length>400)SKT.log.shift()}
    for(let k=k0;k<=k0+2;k++){const m=at(k*cyc);skPassBuf(m.q,m.VV,e.l,j,k)}   // (made 2 passes ahead)
    e.passes.forEach((x,k)=>{if(x.end<now-0.1)e.passes.delete(k)})});
   const K=Math.ceil((now+0.25-MX.t0)/sl),felt=!!FE||!!at(K).FE;
   S.forEach(e=>{const i=p.loops.indexOf(e.l);if(!felt&&!dynamics&&e.fgOn){e.fg.gain.cancelScheduledValues(0);e.fg.gain.setValueAtTime(1,Math.max(e.t,now));e.fgOn=false}
    for(let k=e.k+1;k<=K;k++){if(k<0)continue;const want=layerAt(k)===i?1:0,s=k%cyc;
     if((felt||dynamics)&&want&&(s===0||layerAt(k-1)!==i)){
      const vel=runGain(k);e.fg.gain.setValueAtTime(vel,Math.max(e.t,edge(k)));e.fgOn=true;
      let L=1;while(s+L<cyc&&layerAt(k+L)===i)L++;
      SKT.flog.push({id,j:i,k,s,L,vel});if(SKT.flog.length>400)SKT.flog.shift()}
     if(want===e.v)continue;const t=edge(k);
     if(want){const t0=Math.max(e.t,t);e.g.gain.setValueAtTime(0,t0);e.g.gain.linearRampToValueAtTime(1,t0+XI)}else{const t0=Math.max(e.t,t-X);e.g.gain.setValueAtTime(1,t0);e.g.gain.linearRampToValueAtTime(0,Math.max(t0+0.0005,t))}e.v=want}e.k=Math.max(e.k,K)});
   if(MX.mdRec&&MX.mdRec.id===id)mdRecTick(id,p,now,sl)})}
 const skVoiceStop=(e,t=AC.currentTime)=>{try{e.g.gain.cancelScheduledValues(t);e.g.gain.setTargetAtTime(0,t,0.006);if(e.src)e.src.stop(t+0.05)}catch(x){}
  if(e.passes)e.passes.forEach(x=>{try{x.src.stop(t+0.05)}catch(_){}})};
 function skipStop(p,when){if(!p||!p._sk)return;const t=when||AC.currentTime;p._sk.forEach(e=>skVoiceStop(e,t));p._sk=null}
 const skTip=(res,k)=>`bar ${Math.floor(k/res)+1}, beat ${Math.floor(k%res/(res/4))+1}${k%(res/4)?' + '+(k%(res/4))+'/'+res:''}`;
 // the bars the lane shows: the cycle's, or a vocals slicer's melody's own when longer (zoomed out: rackPlayhead too)
 function skLaneBars(p){return skFrom(p.from)==='vocals'&&skPlen(p)>(p.n||1)?skPlen(p):(p.n||1)}
 // a chopper's material taking a while: most likely a song whose vocals' pitch isn't tracked yet (the first time it is used:
 // about a minute a song; stems --contour-only tracks every song's ahead)
 var VC_SLOW_MS=4000,VC_SLOW="reading these songs' vocals for the first time (about a minute a song)…";
 // density (a slicer's in fortieths, a chopper's in sixteenths) and a run's shortest and longest: the header's drag numbers,
 // each move the sequence nested again at once (GEN.density: what the pattern placed goes and comes back in its order)
 const skDensPut=(p,id,v)=>GEN.density(id,skDens(v/100));
 TR.P.skdens={min:0,max:100,step:2.5,def:87.5,unit:'pct',after:'skip',fmt:v=>`${Math.round(v)} %`,tip:'how much of the cycle plays: down, whole runs become rests; up, rests fill with a layer',get:p=>skDens(p.density)*100,put:skDensPut};
 [0,1].forEach(i=>{TR.P['skrun'+i]={min:1,max:64,step:1,def:i?3:1,unit:'',after:'skip',tip:i?'the longest run: how many steps one chop holds at most':'the shortest run: how many steps one chop holds at least',get:p=>skRun(p.run)[i],put:(p,id,v)=>{const r=skRun(p.run);r[i]=Math.max(1,Math.min(64,Math.round(v)||1));if(i&&r[1]<r[0])r[0]=r[1];if(!i&&r[0]>r[1])r[1]=r[0];p.run=skRun(r);skChanged(id)}}});
 function skipRow(id,p,{open,name,die,more,shut}){if(skIsVC(p))return vcRow(id,p,{open,name,die,more,shut});const n=p.n||1,res=p.res||16,cyc=n*res,L_=p.loops||[],seq=p.seq||[],run=skRun(p.run),dens=skDens(p.density),from=skFrom(p.from),mn=MX.skMenu&&MX.skMenu.id===id&&L_[MX.skMenu.j]?MX.skMenu.j:null,recut=L_.filter(l=>skOrder(p,l)).length,sel=skSel(id);
  const sm=trSM(id,p);
  const history=trHist(id,'layers');
  const hops=seq.reduce((a,j,i)=>a+(j>=0&&j!==(i?seq[i-1]:seq[cyc-1])?1:0),0),rests=seq.filter(j=>j<0).length;
  const sub=p._loading?(p._vslow?VC_SLOW:'rendering…'):L_.length?`${L_.length} layer${L_.length===1?'':'s'} · ${hops} hop${hops===1?'':'s'}${rests?` · ${rests} rest${rests===1?'':'s'}`:''}${recut?` · ${recut} layer${recut===1?'':'s'} re-cut`:''}${TR.speedOf(p)!==1?` · ${TR.speedText(TR.speedOf(p))}`:''}${from==='vocals'&&mdCount(p)?` · ${mdCount(p)} note${mdCount(p)===1?'':'s'}`:''}`:'no layers: the die deals them';
  const src=`<div class="mxsrc trsrc" title="hops between drum layers, a step at a time: each step plays its layer from that step's own place · ${sub}"><span class="sub">${sub}</span></div>`;
  const settings=`${skNum('sklen',id,'Length',[1,2,4,8,16].map(l=>[l,`${l} bar${l===1?'':'s'}`]),n,'length: how many bars each layer is cut to from its song, and how long the sequence runs (a longer one repeats the steps, a shorter one cuts them; the density and run stay)',1)}
    <select data-skfrom="${id}" title="the stem its layers are: changing it deals new ones, the sequence stays">${SK_FROMS.map(x=>`<option value="${x}" ${from===x?'selected':''}>${ICON[skStem(x)]} ${skFromName(x)}</option>`).join('')}</select>
    ${skNum('skcount',id,'Layers',[1,2,3,4,5,6,7,8].map(c=>[c,`${c} layer${c===1?'':'s'}`]),L_.length||4,'how many layers it hops between (more: dealt now; fewer: the last ones go, their steps to the rest)',4)}
    ${skNum('skres',id,'Step',[[8,'1/8'],[16,'1/16'],[32,'1/32']],res,'step size: how often it can hop',16)}`;
  const dsl=TR.num(id,'skdens','density')+TR.num(id,'tenv','transients');
  const rnd=`<span class="trgroup skrun" title="a run: how many steps Generate stays on one layer, at least and at most"><span class="mxlab">run</span>${TR.num(id,'skrun0','')}–${TR.num(id,'skrun1','')}</span>${TR.num(id,'vcacc','Accent')}<button type="button" class="tbtn trfine" data-skrand="${id}" title="a new sequence, about one hit in three accented: runs of ${run[0]===run[1]?run[0]:run[0]+' to '+run[1]} step${run[1]===1?'':'s'} on one layer, ${Math.round(dens*100)}% of the cycle playing">Generate</button>`;
  const mix=trVol(id,p);
  // a lit step on an empty chop (one put there by hand: Generate, shuffle and deals never light one) is drawn hollow
  const mtOf=(l,j,o)=>{const em=skEmpty(p,l);return k=>seq[k]===j&&!!em&&!((o?o[k]:k)>=0&&!em[o?o[k]:k])};
  // a lit step's marks (as .mv's dot): dimmed by its chance; its passes (a/b, F the fill, ¬F not the fill), stutter ⁞,
  // reverse ◂ and ♯ for a melody note with alternatives (its note's name where there is room), each with its rule in the
  // tooltip. A melody longer than the cycle widens the lane to its length (Ls steps, zoomed out): the cycle repeats,
  // ghosted (rep), under the melody's own steps
  const C_=skCond(p)||[],PS=skPsteps(p),Ls=skLaneBars(p)*res,P_=from==='vocals'?skPitch(p)||[]:[],K_=P_.length?mdKey():null,room=Ls<=32,pc=w=>Math.round(w*100)+'%';
  const vm=k=>{const c=C_[k%cyc],st=P_.length?P_[k%PS]:null;let m='',tip='',sty='',nm='';
   if(c){if(c.sw){sty=`--cw:${1-c.sw}`;if(Array.isArray(c.sab))m+=c.sab[0]+'/'+c.sab[1];tip+=` · another layer plays it ${pc(c.sw)} of ${Array.isArray(c.sab)?`loop ${c.sab[0]} of every ${c.sab[1]}`:'loops'}`}
    if(c.w!==undefined&&c.w<1){sty=`--cw:${c.w}`;tip+=` · plays ${pc(c.w)} of passes, else another layer that sounds here`}
    if(Array.isArray(c.ab)){m+=c.ab[0]+'/'+c.ab[1];tip+=` · plays pass ${c.ab[0]} of every ${c.ab[1]}, else another layer`}else if(c.ab==='fill'){m+='F';tip+=' · plays only on the fill pass, else another layer'}else if(c.ab==='nofill'){m+='¬F';tip+=' · plays on every pass but the fill'}
    for(const x of (window.SLICETUNE?SLICETUNE.fxList(c):[])){const ch=x.fw!==undefined&&x.fw<1?' on '+pc(x.fw)+' of the passes it plays':'';if(x.fx==='stutter'){m+='⁞';tip+=` · stutters ×${x.fxn||4}${ch}`}else if(x.fx==='reverse'){m+='◂';tip+=` · reversed${ch}`}else if(x.fx==='repeat'){m+='»';tip+=` · plays again on the step after it when that one rests${ch}`}}}
   if(st){if(st.alts&&st.alts.length){m+='♯';tip+=` · sings ${mdName(st.n,K_)} or ${st.alts.map(a=>mdName(a.n,K_)).join(', ')}, drawn each pass`}else tip+=` · sings ${mdName(st.n,K_)}`;if(room)nm=mdName(st.n,K_);else if(!(st.alts&&st.alts.length))m+='·'}   // (no room for its name: a dot)
   return {cls:sty?' cw':'',sty:sty?` style="${sty}"`:'',tip,html:(m?`<b class="skm">${m}</b>`:'')+(nm?`<b class="skn">${esc(nm)}</b>`:'')}};
  const rowHTML=(l,j,o,mt=mtOf(l,j,o))=>`<div class="mxskr"><b class="mxskl" title="${esc(l.artist||'')} — ${esc(l.title||'')}${l._err?' · failed: '+esc(l._err):''}"><button type="button" class="skdie" data-skdie="${id}:${j}" aria-label="New layer for this row" title="another ${skFromName(from)} layer for this row (the others stay)" ${p.lock?'disabled':''}>${TR.DIE}</button><button type="button" class="skname${mn===j?' on':''}" data-skmenu="${id}:${j}" aria-haspopup="menu" aria-expanded="${mn===j}" title="its chops: shuffle them, or the song's order">${esc(l.artist||'')}${l.artist&&l.title?' — ':''}${esc(l.title||'')}</button><button type="button" class="skx" data-skx="${id}:${j}" aria-label="Take this layer out" title="take this layer out: its steps go to the others" ${L_.length<2?'disabled':''}>×</button></b><div class="mxsks" style="--n:${Ls}"><canvas class="mxskw" data-skwave="${id}:${j}"${Ls>cyc?` style="width:${(100*cyc/Ls).toFixed(3)}%"`:''}></canvas>${Array.from({length:Ls},(_,k)=>{const on=seq[k%cyc]===j,V=on?vm(k):null;return k<cyc?`<i class="mxskc${on?' on':''}${sel.has(k)&&on?' sel':''}${o&&o[k]!==k?' mv':''}${mt(k)?' mt':''}${V?V.cls:''}${k%res===0?' b':k%(res/4)===0?' q':''}" data-skcell="${id}:${j}:${k}"${V?V.sty:''} title="${skTip(res,k)}${on&&o&&o[k]!==k?(o[k]<0?' · plays nothing here':' · plays its '+skTip(res,o[k])):''}${mt(k)&&!(o&&o[k]<0)?' · nothing sounds here':''}${on?' · this loop':''}${V?V.tip:''}">${V?V.html:''}</i>`
   :`<i class="mxskc rep${on?' on':''}${sel.has(k)&&on?' sel':''}${V?V.cls:''}${k%res===0?' b':k%(res/4)===0?' q':''}" data-skrep="${id}:${j}:${k}"${V?V.sty:''} title="${skTip(res,k)} · the cycle again, under the melody's own step (click: select it for the Pitch editor)${V?V.tip:''}">${V?V.html:''}</i>`}).join('')}</div></div>`;
  const use=mn!=null&&MX.skMenu.use,bns=use?(lyS().list||[]).filter(x=>x.part&&x.part.bounce):[];
  const menu=mn==null?'':`<div class="trmenu skmenu" role="menu" style="top:${4+(mn+1)*23}px${use?';width:240px;max-height:220px;overflow:auto':''}">${use?(bns.length?bns.map(x=>`<button type="button" role="menuitem" data-skpick="${id}:${mn}:${x.id}" title="${esc(x.source)}">${esc(x.name||x.source||'bounce')} <span class="sub">${esc(TR.name(x.role))}</span></button>`).join(''):'<span class="sub">no bounced layers yet: ⋯ Bounce to a layer, on a Step Slicer, makes one</span>'):`<button type="button" role="menuitem" data-skshuf="${id}:${mn}">Shuffle its chops</button><button type="button" role="menuitem" data-skorder="${id}:${mn}" ${skOrder(p,L_[mn])?'':'disabled'}>Song's order</button><button type="button" role="menuitem" data-skuse="${id}:${mn}" title="play one of your bounced layers (Layers) in this row">Use a bounce…</button>${L_[mn].track!=null&&!L_[mn].bounce?`<button type="button" role="menuitem" data-mxbeat1="${id}~${mn}" title="hear where this song’s bars start, and move it if it is wrong: this layer goes with it">Beat 1…</button>`:''}`}</div>`;
  const lane=`<div class="mxsklane" data-sklane="${id}" tabindex="0" aria-label="Step Slicer steps" title="each lit step is a piece of its layer's audio · click a step: that layer plays there · drag a step: its sound goes with it (to another layer: that layer's own) · ⌥-drag or ⌘D: a copy · double-click, Backspace: take it out · ⇧-click, a drag across empty steps: more of them · a layer's name: shuffle its chops${from==='vocals'?' · moving or randomizing chops changes what is sung, not the melody; a note\'s chances vary the tune each pass, never the audio':''}">${L_.length?L_.map((l,j)=>rowHTML(l,j,skOrder(p,l))).join(''):'<span class="sub">no layers yet: the die deals them</span>'}${menu}${L_.length?`<i class="mxrkph" data-rkph="${id}" style="--o:113px"></i>`:''}</div>`;
  return `${open}<div class="trh">${name}${sm}<span class="trgroup trpick">${die}${history}</span>${src}${rateHTML(id,p)}<div class="trbars">${settings}</div><span class="trgroup">${dsl+rnd}</span><span class="trgroup">${mix}</span>${more}${shut}</div>${lane}${exploreHTML(id)}${TR.actions(id)}${TR.dock(id)}</div>${BLEND.cpHTML(id)}`}
 // each loop's picture under its steps (drawn after the mixer is, as the rack's pad pictures are)
 function skipWaves(){const colOf=c=>{const row=c.closest('[data-mxrow]');return (row&&getComputedStyle(row).getPropertyValue('--trcol').trim())||'#d96c6c'};
  document.querySelectorAll('canvas[data-skwave]').forEach(c=>{const [id,j]=c.dataset.skwave.split(':'),p=MX.slots[id],l=p?.loops?.[+j];if(!l||!l._buf)return;skWave(c,skBuf(p,l),colOf(c))});
  document.querySelectorAll('canvas[data-vccanvas]').forEach(c=>{const p=MX.slots[c.dataset.vccanvas];if(p&&p._vm&&p._vm.buf){const v=vcView(p);skWave(c,p._vm.buf,'rgba(230,232,236,.82)',v.s,v.s+1/v.z)}});vcPickPaint()}  // (the chopper's joined vocal)
 function skWave(canvas,buf,col,f0,f1){const dpr=window.devicePixelRatio||1,w=canvas.clientWidth,h=canvas.clientHeight;if(!w||!h)return;canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);const g=canvas.getContext('2d');g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,w,h);
  const a=buf.getChannelData(0),i0=Math.floor((f0||0)*a.length),step=((f1==null?1:f1)-(f0||0))*a.length/w,peaks=new Float32Array(w),sk=Math.max(1,Math.floor(step/400));let max=0;   // (f0..f1: the part in view; the loudest of the whole for the scale)
  for(let x=0;x<w;x++){const end=Math.min(a.length,i0+Math.floor((x+1)*step));for(let i=i0+Math.floor(x*step);i<end;i+=sk)peaks[x]=Math.max(peaks[x],Math.abs(a[i]));max=Math.max(max,peaks[x])}
  if(f0||f1!=null&&f1<1){const M=buf._vcMax||(buf._vcMax=(()=>{let m=0;for(let i=0;i<a.length;i+=7)m=Math.max(m,Math.abs(a[i]));return m})());max=M||max}
  g.fillStyle=col;for(let x=0;x<w;x++){const amp=Math.max(1,peaks[x]/(max||1)*h);g.fillRect(x,(h-amp)/2,1,amp)}}
 // a change to the sequence or the settings: kept, in the ↶ ↷ entry too (as a rack's pattern is), drawn; resync: the loops rendered again
 // the length: every layer cut n bars long from its song (the next sync renders them), the sequence repeated or cut to n × res steps as a rack's pattern is (rkSetLen), the density and run as they were; each layer's order repeated a bar at a time (a bar's chops its own) or cut, then made a permutation again
 function skSetLen(p,n){const was=p.n||1,res=p.res||16,seq=(p.seq||[]).slice(0,was*res);while(seq.length<was*res)seq.push(-1);
  p.seq=[];for(let r=0;r<Math.ceil(n/was);r++)p.seq.push(...seq);p.seq=p.seq.slice(0,n*res);p.n=n;p._next=null;MX.skSel=null;if(Array.isArray(p.cond)){const c0=Array.from({length:was*res},(_,s)=>p.cond[s]||null),out=[];for(let r=0;r<Math.ceil(n/was);r++)out.push(...c0);p.cond=out.slice(0,n*res)}  // (the conditions as the sequence)
  ['acc',...(p.words?['wnote','wvel','nst']:[])].forEach(f=>{const a=p[f];if(!Array.isArray(a)||a.length!==was*res)return;const out=[];for(let r=0;r<Math.ceil(n/was);r++)out.push(...a);p[f]=out.slice(0,n*res)});  // (the feel too; a word's note, strength and start)
  if(SK_PLENS.includes(+p.plen)){if(+p.plen===n)delete p.plen}else if(p.pitch&&window.SLICETUNE){const t=window.SLICETUNE.resize(p.pitch,was*res,n*res);if(t)p.pitch=t;else delete p.pitch}  // (a melody of its own length keeps it)
  (p.loops||[]).forEach(l=>{if(skIsVC(p))return;l.n=n;const o=skIsOrder(l.order,was*res)?l.order:null;if(!o)return;const out=[];for(let r=0;r<Math.ceil(n/was);r++)out.push(...o.map(c=>c<0?-1:c+r*was*res));skSetOrder(l,out.slice(0,n*res).map(c=>c<n*res?c:-1))})}
 function skChanged(id,resync){const p=MX.slots[id];if(!p)return;skTidy(p);skCondTidy(p);const e=MX.hist[id]?.[MX.hpos[id]];if(isSk(e)){e.loops=skipLoops(p);e.from=skFrom(p.from);e.seq=(p.seq||[]).slice();e.res=p.res;e.n=p.n;e.run=skRun(p.run);e.density=skDens(p.density);e.rseed=p.rseed;const mel=skMelody(p);e.pitch=mel.pitch;e.pseed=mel.pseed;e.formant=mel.formant;Object.assign(e,skVarOut(p))}
  save();markSave();draw();if(resync)sync()}
 // a step's condition put there (null: none), or each one kept only where a step is lit (skChanged)
 function skPutCond(p,s,c){if(!c&&!Array.isArray(p.cond))return;const cyc=(p.n||1)*(p.res||16);if(!Array.isArray(p.cond))p.cond=new Array(cyc).fill(null);while(p.cond.length<cyc)p.cond.push(null);p.cond[s]=c?JSON.parse(JSON.stringify(c)):null}
 function skCondTidy(p){if(!Array.isArray(p.cond))return;const c=Array.from({length:(p.n||1)*(p.res||16)},(_,s)=>p.cond[s]||null),   // (cleaned, never dropped: a step's rule waits for its note to come back)
  T=window.SLICETUNE,k=T?T.conds(c,c.length):c.some(Boolean)?c:undefined;if(k)p.cond=k;else delete p.cond}
 function skListen({VC_ALL,VC_NEW}){   // (the header's listeners: studio.js runs this where they stood)
 {
  // the lane's own clicks: Generate, and the settings (change)
  L.addEventListener('click',e=>{if(st.tab!=='M'||!e.target.closest)return;const b=e.target.closest('[data-skrand]');if(!b)return;const id=b.dataset.skrand,p=MX.slots[id];if(!isSk(p))return;
   GEN.press(id)});
  // a layer's name opens its menu (one a page, this session only): shuffle its chops (every chop once, where it plays), or
  // the song's order; a click elsewhere or Esc shuts it
  const skMenuShut=()=>{if(!MX.skMenu)return;MX.skMenu=null;document.querySelectorAll('.skmenu').forEach(m=>m.remove());document.querySelectorAll('[data-skmenu][aria-expanded="true"]').forEach(b=>{b.setAttribute('aria-expanded','false');b.classList.remove('on')})};
  document.addEventListener('pointerdown',e=>{if(MX.skMenu&&!(e.target.closest&&e.target.closest('.skmenu,[data-skmenu]')))skMenuShut()},true);
  document.addEventListener('keydown',e=>{if(e.key!=='Escape'||!MX.skMenu)return;skMenuShut();e.preventDefault();e.stopPropagation()},true);
  L.addEventListener('click',e=>{if(st.tab!=='M'||!e.target.closest)return;const m=e.target.closest('[data-skmenu]');
   if(m){const [id,j]=m.dataset.skmenu.split(':'),o=MX.skMenu;MX.skMenu=o&&o.id===id&&o.j===+j?null:{id,j:+j};draw();return}
   const b=e.target.closest('[data-skshuf],[data-skorder]');if(!b)return;const [id,j]=(b.dataset.skshuf||b.dataset.skorder).split(':'),p=MX.slots[id],l=p?.loops?.[+j];MX.skMenu=null;if(!l){draw();return}
   if(b.dataset.skshuf){const cyc=(p.n||1)*(p.res||16),e=skEmpty(p,l),snd=e?e.map((x,c)=>x?-1:c).filter(c=>c>=0):[];  // (its sounding chops only, while it has any)
    skSetOrder(l,snd.length?skDealChops(cyc,snd,(p.seq||[]).map((x,s)=>x===+j?s:-1).filter(s=>s>=0)):skShuffled(cyc))}else delete l.order;MX.skSel=null;skChanged(id)});
  L.addEventListener('click',e=>{if(st.tab!=='M'||!e.target.closest)return;const x=e.target.closest('[data-skx]');if(x){const [id,j]=x.dataset.skx.split(':');skipRemoveLoop(id,+j);return}const b=e.target.closest('[data-skdie]');if(!b)return;const [id,j]=b.dataset.skdie.split(':');skipDealOne(id,+j)});
  L.addEventListener('change',async e=>{if(st.tab!=='M')return;const t=e.target,ds=t.dataset||{};
   if(ds.skfrom){const id=ds.skfrom,p=MX.slots[id];if(!isSk(p))return;const v=skFrom(t.value);if(v===skFrom(p.from))return;const D=skdUntouched(p)?skdFor(v):null;p.from=v;save();draw();await skipRoll(id,false,'from',D||false);return}
   if(ds.skcount){const id=ds.skcount,p=MX.slots[id];if(!isSk(p))return;const want=+t.value;
    if(want<p.loops.length&&skIsVC(p)){p.loops=p.loops.slice(0,want);skChanged(id,true)}  // (a chopper: its waveform made again from the loops that stay)
    else if(want<p.loops.length){p.loops=p.loops.slice(0,want);p.seq=skDensify(p.seq.map(j=>j<want?j:-1),want,skDens(p.density),skOk(p));MX.skSel=null;skChanged(id)}
    else if(want>p.loops.length){const put=MX._put;p._loading=true;draw();const rec=MX.recent[id]||(MX.recent[id]=[]),had=p.loops.length,loops=await skipDeal(id,want,skIsVC(p)?vcDealN(p):p.n||1,rec,'add',p.loops,p.from,TR.speedOf(p),!!p.words);if(MX.slots[id]!==p)return;if(put!==MX._put){p._loading=false;draw();return}vcAll(p,loops.slice(had));p.loops=loops;p._loading=false;skChanged(id,true)}return}
   if(ds.vcnew){const p=MX.slots[ds.vcnew];if(!skIsVC(p))return;const v=VC_NEW.some(x=>x[0]===t.value)?t.value:'1/8';if(v==='1/8')delete p.vnew;else p.vnew=v;skChanged(ds.vcnew);return}   // (New chop: a click's chop length)
   if(ds.vcsemi){const [id,i]=ds.vcsemi.split(':'),p=MX.slots[id],l=skIsVC(p)&&p.loops[+i];if(!l)return;const v=Math.max(-12,Math.min(12,Math.round(+t.value)||0));if(v)l.semis=v;else delete l.semis;vcRetune(id);skChanged(id);return}   // (a loop's song pitch: its chops up or down)
   if(ds.vcbars){const id=ds.vcbars,p=MX.slots[id];if(!skIsVC(p))return;const v=+t.value;if(![1,2,4,8,16,VC_ALL].includes(v)||v===vcBars(p))return;if(v===4)delete p.vbars;else p.vbars=v;p.loops.forEach(l=>{l.n=v;if(v>=VC_ALL&&l.track!=null&&!l.bounce)l.bar0=0});p._loading=true;skChanged(id,true);return}   // (a chopper's Bars: its loops that long, from where they start)
   if(ds.sklen){const id=ds.sklen,p=MX.slots[id];if(!isSk(p))return;const to=+t.value;if(!(to>0)||to===(p.n||1)){draw();return}skSetLen(p,to);p._loading=true;skChanged(id,true);return}
   if(ds.skres){const id=ds.skres,p=MX.slots[id];if(!isSk(p))return;const to=+t.value,from=p.res||16;if(to===from)return;const f=to/from,cyc=(p.n||1)*to,seq=[];  // finer: each step repeated; coarser: the first of each pair
    for(let s=0;s<cyc;s++)seq.push(p.seq[Math.floor(s/f)]??-1);p.loops.forEach(l=>{const o=skIsOrder(l.order,(p.n||1)*from)?l.order:null;if(!o)return;const out=[];for(let s=0;s<cyc;s++){const c=o[Math.floor(s/f)];out.push(c<0?-1:f>1?c*f+s%f:Math.floor(c*f))}skSetOrder(l,out)});if(p.pitch&&window.SLICETUNE){const t=window.SLICETUNE.restep(p.pitch,f,skPlen(p)*to);if(t)p.pitch=t;else delete p.pitch}if(Array.isArray(p.cond)){const c0=p.cond;p.cond=Array.from({length:cyc},(_,s)=>c0[Math.floor(s/f)]||null)}['acc'].forEach(k=>{const a=p[k];if(Array.isArray(a)&&a.length===(p.n||1)*from)p[k]=Array.from({length:cyc},(_,s)=>a[Math.floor(s/f)]??0)});if(p.words)['wnote','wvel','nst'].forEach(k=>{const a=p[k];if(Array.isArray(a)&&a.length===(p.n||1)*from)p[k]=Array.from({length:cyc},(_,s)=>Number.isInteger(s/f)?a[s/f]:k==='nst'?0:null)});p.seq=seq;p.res=to;p._next=null;MX.skSel=null;skChanged(id);return}
   if(ds.skrun){const [id,i]=ds.skrun.split(':'),p=MX.slots[id];if(!isSk(p))return;const r=skRun(p.run),v=Math.max(1,Math.min(64,Math.round(+t.value)||1));r[+i]=v;if(+i===1&&v<r[0])r[0]=v;if(+i===0&&v>r[1])r[1]=v;p.run=skRun(r);save();markSave();draw()}});
 }
 }
 // ---------- Bounce to a layer: a Step Slicer's cycle kept as audio. The server renders it as the play strip does (its chops, sequence,
 // levels and melody in, the track's effects left out), at the mixer's tempo and key (serve.bounce_skip), and keeps it twice: a loop in
 // the library (tag bounce), and a layer in Layers under the slicer's stem. A layer, a slicer's row or a stem part can then play that
 // file (bounce: its library path) as it plays a song's bars. Flatten: this slicer's rows become the one bounced layer, sequenced all on it
 async function slBounce(id){const p=MX.slots[id];if(!isSk(p)||!p.loops.length||!(p.seq||[]).some(j=>j>=0)){toast('nothing to bounce: the slicer has no steps');return}
  if(MX._slBn)return;MX._slBn=id;toast('bouncing…');
  try{const r=await api('api/stems/skipbounce',{bpm:MX.bpm,key:skKey()||undefined,skip:skipReq(p)});lyIn(r);lyDraw();draw();
   try{const row=r.row,js=typeof BYTRACK!=='undefined'&&r.layer?BYTRACK.get(r.layer.part.track):null;if(row&&js&&js.length&&!byPath.has(row.path))window.CRATE.addRow(js[0],row)}catch(e){}   // (in Samples too, as the sketch's bounce is)
   slToast(`Bounced: a loop in your library, and in Layers under ${(LY_GROUPS.find(g=>g[0]===r.layer.role)||[0,r.layer.role])[1]}.`,id,r.layer)}
  catch(e){toast('bounce failed: '+e.message)}finally{MX._slBn=null}}
 function slToast(msg,id,layer){let el=$('slbntoast');if(el)el.remove();el=document.createElement('div');el.id='slbntoast';el.className='lypop';
  el.style.cssText='left:50%;bottom:24px;top:auto;transform:translateX(-50%);width:auto;max-width:92vw';el.setAttribute('role','status');
  el.innerHTML=`<div><span>${esc(msg)}</span> <button type="button" class="tbtn" data-slflat title="this slicer's layers become the one bounced layer, all its steps on it (↶ brings them back)">Flatten</button> <button type="button" class="tbtn" data-lypopopen>open Layers</button> <button type="button" class="tbtn" data-lypopx aria-label="Close">×</button></div>`;
  el.addEventListener('click',e=>{if(e.target.closest('[data-slflat]')){el.remove();slFlatten(id,layer)}else if(e.target.closest('[data-lypopopen]')){el.remove();lyOpen(true)}else if(e.target.closest('[data-lypopx]'))el.remove()});
  document.body.appendChild(el);setTimeout(()=>{if(el.isConnected)el.remove()},20000)}
 function slFlatten(id,layer){const p=MX.slots[id];if(!isSk(p)||!layer||!layer.part||!layer.part.bounce)return;
  hpush(id);const q=layer.part,cyc=(p.n||1)*(p.res||16);
  p.loops=[{track:q.track,bar0:q.bar0||0,n:p.n||1,k:1,semis:0,bounce:q.bounce,artist:'Bounce',title:layer.name||layer.source||'slicer bounce'}];
  p.seq=Array(cyc).fill(0);delete p.pitch;delete p.pseed;delete p.formant;p._next=null;MX.skSel=null;MX.skMenu=null;
  hpush(id);skChanged(id,true);toast('flattened: one layer, every step on it · ↶ brings the layers back')}
 // a slicer's row plays one of your bounced layers
 function slUse(id,j,x){const p=MX.slots[id],l=p&&p.loops&&p.loops[j];MX.skMenu=null;if(!l||!x||!x.part||!x.part.bounce){draw();return}
  Object.assign(l,{track:x.part.track,bar0:x.part.bar0||0,k:1,semis:0,bounce:x.part.bounce,artist:'Bounce',title:x.name||x.source||'bounced layer'});
  delete l.order;delete l._buf;delete l._bk;delete l._rq;delete l._ct;skChanged(id,true)}
 document.addEventListener('click',e=>{if(st.tab!=='M'||!e.target.closest)return;const u=e.target.closest('[data-skuse]');
  if(u){const [id,j]=u.dataset.skuse.split(':');MX.skMenu={id,j:+j,use:true};draw();return}
  const k=e.target.closest('[data-skpick]');if(!k)return;const [id,j,lid]=k.dataset.skpick.split(':');slUse(id,+j,(lyS().list||[]).find(x=>x.id===+lid))});
 return {SK_PLENS,skAsk,skChanged,skCond,skCondTidy,skContour,skCutOf,skDens,skDensify,skDensPut,skdHas,skdLoad,skdSave,skEmpty,
  skFixOrder,skFrom,skFromName,skipLoops,skipReq,skipRoll,skipRow,skipStop,skipTick,skipWaves,skIsOrder,skKey,
  skLaneBars,skLayerAt,skListen,skMelody,skOk,skOnChops,skOrder,skPassOf,skPerPass,skPlen,skPsteps,skPutChop,skPutCond,
  skPutStart,skRun,skStem,SKT,skTip,skTrack,skVarNow,skVarOut,skVarSig,skipDealOne,skVoiceStop,skWave,slBounce,syncSkip,VC_SLOW,
  VC_SLOW_MS,vcNst,vcStartsOf};
};
