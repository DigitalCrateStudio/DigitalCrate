// DigitalCrate — the Mashup's Vocal Chopper: a Step Slicer of vocals as its own track (its chops, piano roll, keys,
// wheel, Tune, material and bakes). A part of the Mashup in a file of its own (docs/plans/component-library.md, phase 4
// step 4): studio.js calls MASHUP.chopper(hooks) after the slicer and the grid, before the saved mix is restored.
(window.MASHUP=window.MASHUP||{}).chopper=function({voices,api,apply,barLenM,chain,decode,draw,fq,GEN,gProf,hint,hpush,isSk,
  L,mdKnobOf,mdRecTick,MX,heard,exploreHTML,PG_CELL,pgGrid,rateHTML,role,save,skChanged,skCond,skDens,skDensPut,skDockPaint,skFrom,
  skGrid,skKey,skLaneBars,skNum,skPaintSel,skPsteps,skPutStart,skRun,skSel,skSetSel,SKT,skTip,skTrack,skVoiceStop,
  skWave,sync,TR,trHist,trSM,trVol,UN,VC_SLOW,VC_SLOW_MS,vcStartsOf,words,chopVoices}){
 // ---------- the Vocal Chopper (＋ Add a track: Vocal Chopper).
 // THE RULE (Colin): with Tune on, the tuning steps everything. Every pitch movement a chopper makes (the wheel, the
 // glide effect, Transpose, a chop's own offset, Record's line, anything added later) moves from a note of the key to a
 // note of the key, a step at a time, the Tune card's Glide between steps; never a smooth sweep through the notes between.
 // Tune off: whole semitones. The server's render (mix/vchop.py) does the same. Don't add a smooth path.
 // THE RULE (Colin): pitch moves live. Every pitch control (the wheel, a chop's own line, a song's pitch, Transpose, Chop
 // notes, Tune on / off, Strength, Glide, Voice, the key) re-targets every voice of the chopper sounding now, as it moves
 // (on input, not on release), through vcRetune: each voice's detune, stepped in the key with the Tune's Glide. A bake
 // for the new note is asked for at once; until it is back the voice gets there by detune, the next hit uses it.
 // A Step Slicer whose stem is vocals, as its own track:
 // its loops (dealt as a slicer's layers are: the die, a die and × a loop, Use… for another vocal) joined by the server
 // into one waveform, their empty parts cut out (mix/vchop.py material: the slicer's silent-step measure). Highlighted
 // sections of it are its chops (p.chops: [start, end] as fractions of that waveform, proposed at its syllables and
 // words, moved, stretched, added and taken out by hand), each a row of the piano roll under it; p.seq[s] is the chop
 // step s plays (one a step, -1 a rest). Generate is static/stepgen.js with the chops as its voices (and its feel: each
 // step's accent, p.acc; a hit sounds as long as its note, the run of steps it holds, on its chop's note); the Variations are SLICETUNE.chopPass (the slicer's own vary,
 // unchanged). Every hit is tuned to the mixer's key by the slicer's engine (on unless p.autotune is false), moved by
 // the wheel, a pitch bend that springs back to 0 (p.wheel while held: -7..7 semitones; p.wauto: what Record wrote of it, a value a melody step) and by the Pitch
 // tab's notes (p.pitch). Its keys play the chops: 1 2 3 4 Q W E R A S D F Z X C V and MIDI notes from chop pad 1 up.
 // p.vsig: the loops its chops were found on (other loops: found again, and a new sequence)
 function skIsVC(p){return isSk(p)&&skFrom(p.from)==='vocals'}
 function vcChops(p){return Array.isArray(p&&p.chops)?p.chops:[]}
 // a whole number a step of the cycle (wnote, wvel: a chopper of whole words, mx-words.js), null where there is none; null when it says nothing
 function vcByStep(p,f,lo,hi){const a=p&&p.words?p[f]:null;if(!Array.isArray(a)||a.length!==(p.n||1)*(p.res||16))return null;const o=a.map(x=>Number.isFinite(x)&&x>=lo&&x<=hi?Math.round(x):null);return o.some(x=>x!==null)?o:null}
 // (declared, not const: a draw can run before these lines)
 var VC_MAX=32,VC_KEYS='awsedftgyhujkolp;'.split(''),vcMatN=0;   // (Live's computer MIDI keyboard: A is C, W C#, S D … ; the E above)
 // the computer keyboard's octave (Z down, X up: MX.vcOct, 0 is C3, chop 1) and velocity (C down, V up by 20: MX.vcVel)
 function vcOct(){return Math.max(-2,Math.min(8,MX.vcOct|0))}
 function vcVelNow(){const v=MX.vcVel==null?100:+MX.vcVel;return Math.max(1,Math.min(127,v))}
 // the computer key that plays chop j now ('' when its key is out of the keyboard's range)
 function vcKeyFor(j){const k=j-12*vcOct();return k>=0&&k<VC_KEYS.length?VC_KEYS[k]:''}
 function vcKeysText(){const a=VC_KEY0+12*vcOct();return `Keys ${vcName(a)}–${vcName(a+VC_KEYS.length-1)} · vel ${vcVelNow()}`}
 function vcCol(j){return `hsl(${Math.round((j*137.508+18)%360)} 62% 60%)`}
 function vcLoopCol(i){return `hsl(${Math.round((i*97+205)%360)} 32% 46%)`}
 function vcSrcSig(p){return JSON.stringify([p.res||16,(p.loops||[]).map(l=>vcLoopSig(p,l))])}
 function vcLoopSig(p,l){return [l.track??null,l.bar0||0,l.bounce?l.k||1:1,0,l.bounce||0,l.n||vcBars(p)]}   // (a song's bars play as they are: its pitch, l.semis, moves its chops, not the waveform; a bounce's speed is its own)
 // how many bars of its song each loop takes (the header's Bars: 1, 2, 4 or 8; 4 to start); a loop picked on its song
 // keeps its own (l.n)
 // Bars: how much of its song each loop takes: 1 to 16 bars, or all of it (VC_ALL: the whole song's vocal, a new chopper's
 // start; a chopper saved before, unset: 4). A deal picks its songs on 4 bars, then takes all of each (vcAll)
 var VC_ALL=999,VC_PROPOSE_N=5,VC_RECORD=false;   // (VC_RECORD: the chopper's Record (its keys and wheel into the roll and a line) shelved: hidden, a saved line not played)   // (VC_PROPOSE_N: the chops a new vocal brings, mix/vchop.py VC_PROPOSE)
 function vcBars(p){const v=+(p&&p.vbars);return [1,2,4,8,16,VC_ALL].includes(v)?v:4}
 function vcDealN(p){const b=vcBars(p);return b>=VC_ALL?4:b}
 function vcAll(p,loops){if(skIsVC(p)&&vcBars(p)>=VC_ALL)(loops||[]).forEach(l=>{if(l&&l.track!=null&&!l.bounce){l.n=VC_ALL;l.bar0=0}})}
 // a chopper's Tune: the Vocals track's own p.tune {amt: Strength 0..1, spd: Glide ms, off}; on (all the way, hard) until
 // set; p.autotune false (saved before): off
 function vcTuneOn(p){return p&&p.tune?!p.tune.off&&(p.tune.amt??1)>0:!(p&&p.autotune===false)}
 function vcTuneAmt(p){return p&&p.tune&&Number.isFinite(+p.tune.amt)?Math.max(0,Math.min(1,+p.tune.amt)):1}
 function vcGlide(p){return p&&p.tune&&Number.isFinite(+p.tune.spd)?Math.max(0,Math.min(300,+p.tune.spd)):0}
 function vcWheel(p){return Math.max(-7,Math.min(7,Math.round(+(p&&p.wheel)||0)))}
 // the wheel's recorded line, as long as the melody (skPsteps), made when Record first writes it
 function vcWauto(p){const PS=skPsteps(p);if(!Array.isArray(p.wauto))p.wauto=[];while(p.wauto.length<PS)p.wauto.push(null);p.wauto.length=PS;return p.wauto}
 function vcAccAmt(p){const v=p&&p.accAmt!=null?+p.accAmt:50;return Number.isFinite(v)?Math.max(0,Math.min(100,v)):50}
 // what a chopper keeps beyond a slicer's (saved, in its history, sent to the strip, the bounce and the Live set; skVarOut)
 // a slicer's feel as kept (Generate's accent a step, and Accent; each left out when unset, so a slicer saved
 // before it saves and sounds as it did)
 function skFeelOut(p){const cyc=(p.n||1)*(p.res||16),arr=(a,ok)=>Array.isArray(a)&&a.length===cyc&&a.every(ok)?a.slice():undefined;
  return {acc:arr(p.acc,x=>x===0||x===1),accAmt:vcAccAmt(p)!==50?vcAccAmt(p):undefined}}
 function vcOut(p){const cyc=(p.n||1)*(p.res||16),arr=(a,ok)=>Array.isArray(a)&&a.length===cyc&&a.every(ok)?a.slice():undefined,W=p.wauto;
  return {chops:vcChops(p).length?vcChops(p).map(c=>[c[0],c[1]]):undefined,vsig:p.vsig||undefined,
   wauto:Array.isArray(W)&&W.some(x=>Number.isFinite(x))?W.map(x=>Number.isFinite(x)?Math.max(-7,Math.min(7,Math.round(x))):null):undefined,
   vbars:vcBars(p)!==4?vcBars(p):undefined,trans:vcTrans(p)||undefined,tune:p.tune?{amt:vcTuneAmt(p),spd:vcGlide(p),...(p.tune.off?{off:true}:{})}:p.autotune===false?{amt:1,spd:0,off:true}:undefined,formant:p.formant==='keep'?'keep':undefined,cmode:p.cmode==='sung'?'sung':undefined,
   coff:vcChops(p).some((c,j)=>vcCoff(p,j))?vcChops(p).map((c,j)=>vcCoff(p,j)):undefined,ctgt:vcChops(p).some((c,j)=>vcTargetOf(p,j)!=null)?vcChops(p).map((c,j)=>vcTargetOf(p,j)):undefined,acc:arr(p.acc,x=>x===0||x===1),
   accAmt:vcAccAmt(p)!==50?vcAccAmt(p):undefined,nst:Array.isArray(p.nst)&&p.nst.length===cyc?p.nst.slice():undefined,clean:p.clean===false?false:undefined,ccond:Array.isArray(p.ccond)&&p.ccond.some(Boolean)?p.ccond.map(c=>c||null):undefined,handChops:p.handChops?true:undefined,vnew:vcNewOf(p)!=='1/8'?vcNewOf(p):undefined,words:p.words?1:undefined,wnote:vcByStep(p,'wnote',0,127)||undefined,wvel:vcByStep(p,'wvel',1,127)||undefined}}
 // what a chopper sings, for the harmony the other tracks are fitted to (state(): mix/cycles.py _sung_tones): each hit's note
 // as it sounds (vcNote: its chop's note, offset, Transpose, the melody, in the key; a step's pitch effect and the wheel's
 // bend on it), for as long as it sounds (its run, at most its chop), over the variation cycle.
 // -> {res, bars, notes: [[step, steps, MIDI]]}, or null while no chop has a note (its loops are counted instead)

 function vcHarm(p){const T=window.SLICETUNE,m=p&&p._vm,C=vcChops(p);if(!T||!m||!(m.dur>0)||!C.length||!C.some((c,j)=>vcSung(p,j)!=null))return null;
  const res=p.res||16,cyc=(p.n||1)*res,sl=barLenM()/res,A=vcTuneAmt(p),all=[];
  // Keep four seeded outcomes for two-pass chances. Bound long melody periods to the pass cache
  // and the harmony scorer's 32 bars, always allowing eight passes for Fill.
  const period=T.passes(vcConds(p),skTrack(p),cyc,p.pitch);
  const passes=Math.min(period===2?4:period,24,Math.max(8,Math.floor(32/(p.n||1))));
  for(let P=0;P<passes;P++){const out=[],own=vcByStep(p,'wnote',0,127);
   for(const [s0,L,j,f] of vcPassOf(p,P).runs){const c=C[j],s=vcSung(p,j);if(!c||s==null)continue;
    const pf=T.fxOf?T.fxOf(f,'pitch'):null,nt=vcNote(p,j,vcMel(p,P,s0),pf?pf.d:0,own&&own[s0]),base=s+(nt.tgt!=null&&A<1?nt.shift*A:nt.shift),len=Math.min(L,(c[1]-c[0])*m.dur/sl);
    for(let i=0;i<len;i++){const v=Math.round(base+vcBendOff(p,nt.tgt,vcWheelAt(p,P*cyc+s0+i))),d=Math.round(Math.min(1,len-i)*100)/100,l=out[out.length-1];
     if(i&&l[2]===v)l[1]=Math.round((l[1]+d)*100)/100;else out.push([s0+i,d,v])}}   // (a hit a note, or one a step where a recorded wheel moves it)
   all.push(out)}
  const one=all.every(x=>JSON.stringify(x)===JSON.stringify(all[0]));
  return {res,bars:(p.n||1)*(one?1:passes),notes:one?all[0]:all.flatMap((x,P)=>x.map(([a,b,v])=>[a+P*cyc,b,v]))}}
 // the material's request (api/stems/vchop): the loops as the slicer renders them, the mixer's tempo, key and groove
 function vcReq(p,info){const n=vcBars(p),tv=100;   // (a chopper has no Transients: one saved before is not read)
 return {loops:(p.loops||[]).map(l=>({track:l.track??null,bar0:l.bar0||0,n:l.n||n,...(l.bounce?{bounce:l.bounce,k:l.k||1}:{})})),...(p.clean===false?{clean:false}:{}),...(p.words||p._whole?{words:1}:{}),n,res:p.res||16,bpm:MX.bpm,key:skKey()||(info&&info.key)||null,groove:gProf(null,info)||null,...(tv<100?{tenv:tv}:{})}}
 // the material made (or found again) and decoded: p._vm {key, buf, dur, bits, hop, f0, chops (proposed), id}; then the
 // proposed chops taken when the loops are new to them (vcAdopt)
 // One waveform is made at a time: while one is on its way the latest one asked for waits behind it, and those between are never asked for
 // (each can take the server a second, a new song's a minute, and several at once hold each other up). VC_WAIT ms at most, then it goes too.
 // An answer is taken if it is of the loops, tempo and key wanted when it comes, whichever sync asked for it. None in VC_LIMIT ms: it failed.
 var VC_WAIT=4000,VC_LIMIT=180000;
 const vcAfter=(ms,f)=>new Promise((ok,no)=>setTimeout(()=>f?no(Error(f)):ok(),ms));
 function vcAsk(p,key,rq){const a=p._vask={key};a.got=Promise.race([api('api/stems/vchop',rq).then(async r=>({r,b:(r.chops||[]).length||!p._whole?await decode(url(r.url)):null})),vcAfter(MX.vcLimitMs||VC_LIMIT,'the server did not answer')]);a.done=a.got.then(()=>{},()=>{}).then(()=>{if(p._vask===a)p._vask=null});return a}
 async function vcSync(id,p,current,info){const owns=()=>MX.slots[id]===p&&JSON.stringify(vcReq(p,MX.info||info))===key;p.err=null;if(!p.loops.length){p._vm=null;p._vload=p._loading=false;return}
  const rq=vcReq(p,info),key=JSON.stringify(rq);if(p._vm&&p._vm.key===key){if(p._vload||p._loading){clearTimeout(p._vslowT);delete p._vslow;p._vload=false;p._loading=false;draw()}vcAdopt(id,p);return}   // (back to the material it has, as an undo during a load does: the load it was waiting for is not its own now)
  p._vload=true;p._loading=true;hint(id);const w=document.querySelector(`[data-vcwave="${CSS.escape(id)}"]`);if(w)w.classList.add('loading');
  clearTimeout(p._vslowT);delete p._vslow;p._vslowT=setTimeout(()=>{if(!owns()||!p._vload)return;p._vslow=true;const el=document.querySelector(`[data-mxrow="${CSS.escape(id)}"] .mxsrc .sub`);if(el)el.textContent=VC_SLOW},VC_SLOW_MS);   // (a song new to the chopper: its vocals' pitch tracked first, about a minute)
  if(p._vask&&p._vask.key!==key){await Promise.race([p._vask.done,vcAfter(VC_WAIT)]);if(!owns())return}
  let r,b;try{({r,b}=await (p._vask&&p._vask.key===key?p._vask:vcAsk(p,key,rq)).got)}catch(e){if(!owns())return;clearTimeout(p._vslowT);delete p._vslow;p._vload=false;p._loading=false;if(p._whole){delete p._whole;delete p._find}
   if(vcBack(id,p,Object.keys(p._was||{}).map(Number),`This voice could not be read (${e.message}), so the one before it stays.`))return;p.err=e.message;p._verr=e.message;draw();return}
  // the waveform its chops were found on, when it isn't known here (Next pressed before a mix just opened, or an undo, was in): where its parts lay
  for(let v=p.vsig;vcChops(p).length&&v&&v!==vcSrcSig(p)&&!(p._vmAt&&p._vmAt.has(v))&&owns();v=p.vsig){
   try{const [res,L]=JSON.parse(v),o=await api('api/stems/vchop',{...rq,res,loops:L.map(([track,bar0,k,,bounce,n])=>({track,bar0,n,...(bounce?{bounce,k}:{})}))});vcMeasured(p,o,v)}catch(e){break}}
  if(!owns()||p._vm&&p._vm.key===key)return;clearTimeout(p._vslowT);delete p._vslow;
  if(p._whole&&!(r.chops||[]).length){delete p._whole;delete p._find;p._vload=false;p._loading=false;toast('No whole words were found in this vocal, so it stays as it was.');draw();return}
  p._vmPrev=p._vm&&p._vm.buf?p._vm:p._vmPrev;p._vm={key,id:++vcMatN,buf:b,dur:+r.dur||b.duration,cell:240/(rq.bpm*rq.res),lbar:r.lbar||[],lmed:r.lmed||[],lprop:r.lprop||[],bits:r.bits||[],onsets:r.onsets||[],hop:+r.hop||256/22050,f0:Float64Array.from(r.f0||[]),chops:r.chops||[]};p._vcb=new Map();p._vsn=new Map();p._vs=null;
  p._vload=false;p._loading=false;delete p._verr;vcRemap(id,p);vcAdopt(id,p);if(p._c)apply(id);draw();if(r.clean_pending)vcCleanPoll(id,p,rq,key)}
 // the same loops on a waveform made again (cut otherwise: its clean vocal ready, a new rule): every chop moved to where its
 // sound is now, by its time in its song (one cut away: to the nearest of its song that stays), so chops set by hand stay on
 // their syllables
 function vcRemap(id,p){const pv=p._vmPrev,m=p._vm,C=vcChops(p),lp=vm=>JSON.stringify(JSON.parse(vm.key).loops);if(!pv||!m||pv===m||!C.length||p.vsig!==vcSrcSig(p)||lp(pv)!==lp(m)||JSON.stringify(pv.bits)===JSON.stringify(m.bits))return;   // (other loops before, as after an undo: its chops are already this material's)
  const at=(vm,t)=>(vm.bits||[]).find(b=>t>=b[5]-1e-6&&t<=b[6]+1e-6),mv=f=>{const t=f*pv.dur,b=at(pv,t);if(!b)return null;const src=b[3]+(t-b[5]),nb=(m.bits||[]).filter(x=>x[0]===b[0]);if(!nb.length)return null;
   let best=null,d=Infinity;for(const x of nb){const q=Math.max(x[3],Math.min(x[4],src)),dd=Math.abs(q-src);if(dd<d){d=dd;best=[x,q]}}return (best[0][5]+(best[1]-best[0][3]))/m.dur};
  p.chops=C.map(c=>{const a=mv(c[0]),b=mv(c[1]);if(a==null||b==null)return c;return [+a.toFixed(5),+Math.min(1,Math.max(b,a+0.05/m.dur)).toFixed(5)]});p._vcb=new Map();p._vsn=new Map()}
 // a song's clean vocals still to be made (the server says clean_pending; it plays as it is meanwhile): asked for again every
 // VC_POLL ms until they are, which is also how the server knows that this voice stayed in the mix (they are made when nothing plays,
 // quiet.py); then its audio swapped in place: the same chops (the same sung parts, so the same places), playing on, the voices
 // sounding now on the old audio, the next hits on the clean
 var VC_POLL=10000;
 function vcCleanPoll(id,p,rq,key){clearTimeout(p._vcp);p._vcp=setTimeout(async()=>{const same=()=>MX.slots[id]===p&&p._vm&&p._vm.key===key;if(!same())return;let r,b;
  try{if((await api('api/stems/cleaned',{loops:rq.loops,away:document.hidden})).pending){if(same())vcCleanPoll(id,p,rq,key);return}if(!same())return;r=await api('api/stems/vchop',rq);if(r.clean_pending||MX.on&&p._vm&&JSON.stringify(r.bits||[])!==JSON.stringify(p._vm.bits||[])){if(same())vcCleanPoll(id,p,rq,key);return}b=await decode(url(r.url))}catch(e){if(same())vcCleanPoll(id,p,rq,key);return}if(!same())return;
  const m=p._vm;if(Math.abs((+r.dur||b.duration)-m.dur)>0.01||JSON.stringify(r.bits||[])!==JSON.stringify(m.bits||[])){p._vmPrev=m;p._vm=null;sync();return}   // (not the same sung parts: taken as a new waveform, its chops kept by vcAdopt; that is a gap, so never while the mix plays)
  Object.assign(m,{id:++vcMatN,buf:b,f0:Float64Array.from(r.f0||[]),lmed:r.lmed||m.lmed,lprop:r.lprop||m.lprop,onsets:r.onsets||m.onsets,bits:r.bits||m.bits,clean:true});p._vcb=new Map();p._vsn=new Map();p._vcleaned=(p._vcleaned||0)+1;draw()},MX.vcPollMs||VC_POLL)}
 // a chopper new to its loops (just added, dealt again, a loop changed, a vocals slicer saved before the chopper): the
 // material's proposed chops and a first sequence, folded into the deal's own step (as skRepair folds its repair)
 function vcAdopt(id,p){const m=p._vm,sig=vcSrcSig(p),find=p._find||(p._roll1&&!vcChops(p).length),hand=p._hand,whole=p._whole;delete p._find;delete p._roll1;delete p._hand;delete p._whole;   // (_roll1: a loop's own 🎲 on a chopper with no chops: five, as a new one)
  if(!m||(p.vsig===sig&&(vcChops(p).length||p.handChops)&&!p._gen&&!find)){delete p._was;vcMeasured(p,m);return}
  if(!p._gen&&!find&&vcKeep(id,p,m,sig))return;   // (some loops are as they were: only the others' chops found again)
  if(find)delete p.handChops;   // (asked for: the found chops, chopped by hand no more)
  if(p.handChops&&!find){delete p._gen;save();UN.t=performance.now();p.vsig=sig;p.chops=[];p.seq=new Array((p.n||1)*(p.res||16)).fill(-1);MX.skSel=null;MX.vcSel=null;skChanged(id);return}   // (chopped by hand: new loops, no chops proposed; Find chops brings them)   // (some loops are as they were: only the others' chops found again)
  save();UN.t=hand?0:performance.now();   // (Find chops: a step of its own)
  if(whole)words.turn(p);delete p._gen;p.chops=(m.chops||[]).slice(0,VC_MAX).map(c=>vcInside(m,c)).filter(c=>c[1]>c[0]);p.vsig=sig;GEN.make(p);delete p.cnotes;MX.skSel=null;vcMeasured(p,m);skChanged(id)}   // (its Variations stay: THE RULE at skSetCond)
 // k of a loop's syllables (m.lprop[i]: [a, b, score, note] fractions of the material), spread over it as the server
 // proposes (mix/vchop.py spread_chops): the best in each of k equal stretches, singing a note none before sings where
 // one does, then the best of the rest. -> [[a, b]] in order
 function vcSpreadPick(cands,k){if(!cands||!cands.length||k<=0)return [];if(cands.length<=k)return cands.map(c=>[+c[0],+c[1]]);
  const lo=Math.min(...cands.map(c=>c[0])),hi=Math.max(...cands.map(c=>c[1])),pick=new Set(),sung=new Set(),nn=c=>c[3]==null?null:Math.round(c[3]);
  for(let i=0;i<k;i++){const a=lo+(hi-lo)*i/k,b=lo+(hi-lo)*(i+1)/k,inb=cands.map((c,j)=>j).filter(j=>cands[j][0]>=a&&cands[j][0]<b).sort((x,y)=>cands[y][2]-cands[x][2]);
   if(inb.length){const j=inb.find(j=>nn(cands[j])!=null&&!sung.has(nn(cands[j])))??inb[0];pick.add(j);if(nn(cands[j])!=null)sung.add(nn(cands[j]))}}
  for(const j of cands.map((c,j)=>j).sort((x,y)=>cands[y][2]-cands[x][2])){if(pick.size>=k)break;pick.add(j)}
  return [...pick].sort((x,y)=>cands[x][0]-cands[y][0]).map(j=>[+cands[j][0],+cands[j][1]])}
 // the bit of loop i (null: any) nearest to t; at 5: by its place in the waveform, 3: in its song
 function vcBitNear(vm,t,i,at=5){let best=null,d=Infinity;for(const b of vm.bits||[]){if(i!=null&&b[0]!==i)continue;const x=Math.max(b[at]-t,t-b[at+1],0);if(x<d){d=x;best=b}}return best}
 // a found chop as it is kept: to five places, and begun inside its own loop (a hair before, it would be read as the loop's before it)
 function vcInside(m,c){const b=vcBitNear(m,(+c[0]+ +c[1])/2*m.dur);let a=+(+c[0]).toFixed(7);if(b&&a*m.dur<b[5]&&(m.bits||[]).some(x=>x[0]!==b[0]&&x[6]<=b[5]+1e-4&&x[6]>=b[5]-1e-4))a=Math.ceil(b[5]/m.dur*1e5)/1e5;return [a,+(+c[1]).toFixed(5)]}
 // the chops of the loops that stayed, moved onto the new waveform where their sound now is (each on its own key, set by
 // hand or not); a loop dealt anew in a loop's place takes the keys that loop's chops had, as many chops, proposed on its
 // vocal (vcSpreadPick), so every note of the roll plays on (its line and per-chop settings stay with the key); one with fewer sings them on more
 // than one key, so that no key is lost and the next one has them all again; a loop
 // new to the chopper brings its proposed chops (none when chopped by hand). -> whether any stayed (else all found again)
 // the waveform the chops were found on, by the loops it is of (p.vsig): after an undo, or a press while another loop is on its way, it isn't the one before
 function vcMeasured(p,m,sig=p.vsig){const M=p._vmAt||(p._vmAt=new Map());M.delete(sig);M.set(sig,{dur:+m.dur,bits:m.bits||[]});if(M.size>120)M.delete(M.keys().next().value)}
 function vcKeep(id,p,m,sig){const pv=p._vmAt&&p._vmAt.get(p.vsig)||p._vmPrev,C=vcChops(p);let old;try{old=JSON.parse(p.vsig||'null')}catch(e){old=null}const now=JSON.parse(sig);
  if(!pv||!old||!C.length||old[0]!==now[0])return false;const used=new Set(),is=(i,o)=>i<now[1].length&&!used.has(i)&&JSON.stringify(now[1][i])===JSON.stringify(o);
  // (which loop is which: by its place; only when one was taken out or added is it looked for elsewhere: a song can leave one place and come to the other)
  const to=old[1].map((o,i)=>{if(!is(i,o))return -1;used.add(i);return i});if(old[1].length!==now[1].length)old[1].forEach((o,i)=>{if(to[i]<0){to[i]=now[1].findIndex((x,k)=>is(k,o));if(to[i]>=0)used.add(to[i])}});
  // a chop's loop is the one its middle is in: its ends can lie a hair over the line (a word begins just before it is heard; saved to five places)
  const fresh=now[1].map((x,k)=>!used.has(k)),loopOf=j=>{const b=vcBitNear(pv,(C[j][0]+C[j][1])/2*pv.dur);return b?b[0]:null};
  // a chop of a loop that stayed is never lost: its ends go to the nearest of what is there of its song (the word itself, where it is found again)
  const mv=(f,i)=>{const t=f*pv.dur,b=vcBitNear(pv,t,i),x=b&&vcBitNear(m,b[3]+t-b[5],to[i],3);return x?(x[5]+Math.max(x[3],Math.min(x[4],b[3]+t-b[5]))-x[3])/m.dur:null},E=0.003/m.dur;
  const out=C.map((c,j)=>{const i=loopOf(j);if(!(to[i]>=0))return null;const a=mv(c[0],i),b=mv(c[1],i);if(a==null||b==null)return null;const w=((m.lprop||[])[to[i]]||[]).find(w=>Math.abs(w[0]-a)<E&&Math.abs(w[1]-b)<E);return w?[w[0],w[1]]:[a,Math.max(b,a+0.05/m.dur)]});
  if(!out.some(Boolean)&&!fresh.some((f,i)=>f&&i<old[1].length))return false;
  const extra=[],now_=[];   // (now_: the keys sung by another voice; _was: {j: the voice that was there})
  const mute=Object.keys(p._was||{}).map(Number).filter(i=>fresh[i]&&p.loops[i]&&!((m.lprop||[])[i]||[]).length&&C.some((c,j)=>loopOf(j)===i));
  if(mute.length){if(p._vmPrev){p._vm=p._vmPrev;p._vcb=new Map();p._vsn=new Map()}return vcBack(id,p,mute,'Nothing is sung there, so the voice before it stays.')}   // (heard on as it was)
  delete p._was;
  now[1].forEach((x,i)=>{if(!fresh[i])return;const keys=C.map((c,j)=>j).filter(j=>!out[j]&&loopOf(j)===i&&!(to[i]>=0)),cands=(m.lprop||[])[i]||[];
   if(i<old[1].length&&!(to[i]>=0)){const nc=vcSpreadPick(cands,keys.length);keys.forEach((j,k)=>{if(nc.length)out[j]=nc[k%nc.length].slice();now_.push(j)})}   // (in its place: its keys, as many chops)
   else if(!p.handChops)vcSpreadPick(cands,VC_PROPOSE_N).forEach(c=>extra.push(c))});   // (a loop new to it: its own chops)
  const L=[],map=new Map();out.forEach((c,j)=>{if(c){map.set(j,L.length);L.push({c,from:j})}});extra.forEach(c=>L.push({c,from:-1}));
  const nw=L.map((x,i)=>x.from<0?i:-1).filter(i=>i>=0),gone=C.map((c,j)=>j).filter(j=>!map.has(j));gone.forEach((j,k)=>{if(nw.length)map.set(j,nw[k%nw.length])});
  save();UN.t=performance.now();p.seq=(p.seq||[]).map(j=>j>=0&&map.has(j)?map.get(j):-1);p.chops=L.slice(0,VC_MAX).map(x=>vcInside(m,x.c));
  if(Array.isArray(p.coff)){const o=p.coff;p.coff=L.map(x=>x.from>=0&&Number.isFinite(o[x.from])?o[x.from]:0);if(!p.coff.some(Boolean))delete p.coff}
  p.vsig=sig;vcMeasured(p,m);MX.skSel=null;MX.vcSel=null;if(p.words&&now_.length)words.choose(id,p,new Set(now_.map(j=>map.get(j))));skChanged(id);return true}
 // a chop's sung note: the median of its voiced frames in the material's contour (MIDI, to the cent; seg_notes' rule),
 // null with fewer than 3 (a consonant, a breath)
 // chop j's sung note (the median of its voiced frames, MIDI to the cent) folded by whole octaves to within 6 semitones of its
 // song's note (the server's lmed, octave-robust: a detection an octave off reads as the performance it is part of); null
 // with fewer than 3 voiced frames. vcOctOf: the semitones folded off (its contour is read the same way: vcChopBuf)
 function vcSungOf(p,j){const m=p._vm,c=vcChops(p)[j];if(!m||!c||!m.f0||!m.f0.length)return null;const k=c[0]+','+c[1],M=p._vsn||(p._vsn=new Map());if(M.has(k))return M.get(k);
  const z=[];for(let i=Math.floor(c[0]*m.dur/m.hop);i<Math.min(m.f0.length,Math.ceil(c[1]*m.dur/m.hop));i++)if(m.f0[i]>0)z.push(69+12*Math.log2(m.f0[i]/440));
  let v=null,o=0;if(z.length>=3){z.sort((a,b)=>a-b);const h=z.length>>1;v=Math.round((z.length%2?z[h]:(z[h-1]+z[h])/2)*100)/100;
   const b=vcBitAt(p,c[0]*m.dur+1e-6),md=b&&m.lmed?m.lmed[b[0]]:null;if(md!=null){o=12*Math.round((v-md)/12);if(o)v=Math.round((v-o)*100)/100}}
  const r={v,o};M.set(k,r);return r}
 function vcSung(p,j){const r=vcSungOf(p,j);return r?r.v:null}
 function vcOctOf(p,j){const r=vcSungOf(p,j);return r?r.o:0}
 // a chop's name: the note it is sung on, in the key when Tune is on; '·' when it has none
 // a note's name as Live writes it (C3 = MIDI 60)
 var VC_NAMES=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'],VC_KEY0=60;
 function vcName(n){n=Math.round(n);return VC_NAMES[((n%12)+12)%12]+(Math.floor(n/12)-2)}
 // the key chop j is played on: chop 1 on C3, chop 2 on C#3, … (MIDI 60 + j), whatever it sings
 function vcKeyName(j){return vcName(VC_KEY0+j)}
 function vcBlack(j){return [1,3,6,8,10].includes((VC_KEY0+j)%12)}
 // the note chop j sings (what Tune puts it on, before its own offset): spread across the key (p.cmode unset: SLICETUNE.chopSpread,
 // the scale's root, third and fifth first, then its other notes, neighbors never alike, each the nearest of its degree to where the
 // chop was sung: never more than 6 semitones from it), else as sung (p.cmode 'sung': its own note, in the key). null: as it is
 function vcSpread(p){const T=window.SLICETUNE,K=T?T.keyOf(skKey()):null,C=vcChops(p);if(!K||!T.chopSpread)return C.map(()=>null);return T.chopSpread(C.map((c,j)=>vcSung(p,j)),K)}
 // chop j's own pitch offset (its line on the waveform: -7..7 semitones, p.coff)
 function vcCoff(p,j){const v=Array.isArray(p&&p.coff)?+p.coff[j]:0;return Number.isFinite(v)?Math.max(-12,Math.min(12,Math.round(v))):0}
 // the song pitch of the loop chop j was cut from (its chip's number: l.semis, -12..12)
 function vcSemiOf(p,j){const m=p._vm,c=vcChops(p)[j],b=m&&c?vcBitAt(p,c[0]*m.dur+1e-6):null,l=b?p.loops[b[0]]:null;return l?Math.max(-12,Math.min(12,Math.round(+l.semis||0))):0}
 function vcTargetOf(p,j){if(p.cmode==='sung'||!vcTuneOn(p))return null;return vcSpread(p)[j]??null}
 function vcNoteName(p,j){const t=vcTargetOf(p,j);if(t!=null)return vcName(t);const v=vcSung(p,j);if(v==null)return '·';const T=window.SLICETUNE,K=T?T.keyOf(skKey()):null;return vcName(vcTuneOn(p)&&K?T.chopSnap(v,K):v)}
 // the loop a moment of the material came from, and that moment's step in its bar (a chop's own time: Generate's onsets)
 function vcBitAt(p,t){const m=p._vm;if(!m)return null;for(const b of m.bits||[])if(t>=b[5]&&t<b[6])return b;return null}
 function vcOwnStep(p,j){const m=p._vm,c=vcChops(p)[j],b=c&&vcBitAt(p,c[0]*m.dur);if(!b)return null;const cell=m.lbar&&m.lbar[b[0]]>0?m.lbar[b[0]]/(p.res||16):m.cell;if(!(cell>0))return null;   // (its loop's own bar: it plays at its own speed)
 
  return (()=>{const cyc=(p.n||1)*(p.res||16),k=Math.floor((b[3]+c[0]*m.dur-b[5])/cell+1e-6);return ((k%cyc)+cyc)%cyc})()}   // (b: [loop, c0, c1, its start in the loop, end, its start here, end] s)
 // Generate one accent map for all passes. A held note consumes only its first step's accent.
 function vcFeel(p,seed,sliceAttacks){
  const G=window.STEPGEN,T=window.SLICETUNE;if(!G||!G.feel)return;
  const res=p.res||16,steps=(p.n||1)*res,attacks=[];
  if(skIsVC(p)&&T){
   // The chopper can retrigger the same chop (note starts and effects), unlike a slicer gate.
   const passes=T.passes(vcConds(p),skTrack(p),steps);
   for(let k=0;k<passes;k++)for(const [s] of vcPassOf(p,k).runs)attacks.push(s);
  }else if(sliceAttacks)attacks.push(...sliceAttacks);
  const f=G.feel({steps,res,density:skDens(p.density),seed,attacks});
  delete p.glen;delete p.oct;p.acc=f.acc}
 // pass k of its line (SLICETUNE.chopPass: the Variations), once while nothing it rests on changes; runs: its hits
 // a chopper's conditions as its passes read them: each lit step's own, over its chop's (p.ccond[j], every hit of it), field
 // by field (a step's chance, its plays, its effects win); undefined when none (mix/vchop.py chop_conds)
 function vcCondMerge(cc,sc){const T=window.SLICETUNE;if(!cc)return sc||null;if(!sc)return cc;const o=Object.assign({},cc);for(const k of ['w','ab','sw','sab'])if(sc[k]!==undefined)o[k]=sc[k];
  if(sc.fx&&T){const base=T.fxList(cc),over=T.fxList(sc),key=T.fxKey,L=base.map(e=>over.find(x=>key(x)===key(e))||e).concat(over.filter(x=>!base.some(e=>key(e)===key(x))));delete o.fw;delete o.fxn;delete o.gd;o.fx=L}   // (an effect row of its own replaces the one under it; the others come through)
  return T?T.cleanCond(o):o}
 function vcConds(p){const own=skCond(p),cc=skIsVC(p)&&Array.isArray(p.ccond)?p.ccond:null,T=window.SLICETUNE,ac=p.acond&&T?T.cleanCond(p.acond):p.acond||null;if((!cc||!cc.some(Boolean))&&!ac)return own;const cyc=(p.n||1)*(p.res||16),seq=p.seq||[];
  const out=Array.from({length:cyc},(_,s)=>seq[s]>=0?vcCondMerge(vcCondMerge(ac,cc?cc[seq[s]]||null:null),own?own[s]:null):null);return out.some(Boolean)?out:undefined}   // (the track's own, under a chop's, under a step's)
 function vcPassOf(p,k){const T=window.SLICETUNE,cyc=(p.n||1)*(p.res||16),seq=(p.seq||[]).slice(0,cyc),n=vcChops(p).length,t=skTrack(p),cond=vcConds(p),nst=Array.isArray(p.nst)?p.nst.slice(0,cyc):null;
  const key=JSON.stringify([seq,cond,t,n,nst,p.words?1:0]);if(!p._vp||p._vp.key!==key)p._vp={key,cache:new Map()};const C=p._vp.cache;if(C.has(k))return C.get(k);
  const r=T?T.chopPass({seq,cond,count:n,fill:t.fill,vary:t.vary,drift:t.drift,seed:t.seed,nst,...(p.words?{words:1}:{})},k):{seq,fx:new Array(cyc).fill(null)};
  r.fx=r.fx.map(f=>T&&T.fxWithout?T.fxWithout(f,'stutter'):f&&f.fx==='stutter'?null:f);r.runs=T?T.chopRuns(r.seq,r.fx,r.st):[];C.set(k,r);while(C.size>24)C.delete(C.keys().next().value);return r}   // (a chopper has no stutter: one saved before plays plain)
 // the melody's note at step s of pass k (semitones from the key's root), or null
 function vcMel(p,k,s){const T=window.SLICETUNE;if(!T||!Array.isArray(p.pitch)||!p.pitch.some(Boolean))return null;const cyc=(p.n||1)*(p.res||16),key=JSON.stringify([p.pitch,p.pseed||1,cyc]);
  if(!p._vml||p._vml.key!==key)p._vml={key,cache:new Map()};const C=p._vml.cache;let r=C.get(k);
  if(r===undefined){r=T.resolveAt(p.pitch,p.pseed||1,cyc,k,0);C.set(k,r);while(C.size>24)C.delete(C.keys().next().value)}return r&&r.tgt[s]!=null?r.tgt[s]:null}
 // the wheel at absolute step K: what Record wrote there (its melody step), else where it stands
 function vcWheelAt(p,K){const W=VC_RECORD?p.wauto:null;if(Array.isArray(W)&&W.length){const v=W[((K%W.length)+W.length)%W.length];if(Number.isFinite(v))return v}return vcWheel(p)}
 // what a hit sings: its chop's note (spread or as sung) moved by its own offset (p.coff) and the Tune card's Transpose (p.trans), then in
 // the key (Tune on); the wheel bends that, live (vcBendOff)
 function vcTrans(p){return Math.max(-12,Math.min(12,Math.round(+(p&&p.trans)||0)))}
 // own: the note chosen for the word there (p.wnote), in place of its chop's
 function vcNote(p,j,mel,wheel,own){const T=window.SLICETUNE,tr=vcTrans(p);if(!T)return {tgt:null,shift:Math.round(+wheel||0)+tr};const K=T.keyOf(skKey()),tune=vcTuneOn(p),s=vcSung(p,j),tg=own??vcTargetOf(p,j);
  const off=tr+vcCoff(p,j)+vcSemiOf(p,j);   // (its loop's song pitch, its own offset, the Transpose)
  if(tune&&K&&s!=null&&(mel===null||mel===undefined)){const t=T.chopSnap((tg??s)+off+(+wheel||0),K);return {tgt:t,shift:Math.round((t-s)*100)/100}}   // (its note, spread or as sung, plus its offset and Transpose, in the key)
  return T.chopNote(s,mel,(+wheel||0)+off,K,tune)}
 // chop j's audio, from the contour frame at or before its start (its bake reads its frames from there): {buf, off: its
 // start in buf (s), dur, hz: its frames}; made once per span
 function vcChopBuf(p,j){const m=p._vm,c=vcChops(p)[j];if(!m||!m.buf||!c)return null;const k=c[0]+','+c[1],M=p._vcb||(p._vcb=new Map());if(M.has(k))return M.get(k);
  const b=m.buf,sr=b.sampleRate,t0=c[0]*m.dur,t1=Math.max(t0+0.01,c[1]*m.dur),f0=Math.floor(t0/m.hop),A=Math.max(0,Math.floor(f0*m.hop*sr)),B=Math.min(b.length,Math.ceil(t1*sr)),L=Math.max(1,B-A);
  const out=AC.createBuffer(b.numberOfChannels,L,sr),X=Math.min(L,Math.round(0.005*sr));for(let ch=0;ch<b.numberOfChannels;ch++){out.copyToChannel(b.getChannelData(ch).subarray(A,A+L),ch);const d=out.getChannelData(ch);for(let i=0;i<X;i++)d[L-1-i]*=(i+0.5)/X}   // (its end faded: a voice that reads to it, bent or held, ends softly)
  const o=vcOctOf(p,j),q=o?2**(-o/12):1,v={buf:out,off:t0-A/sr,dur:t1-t0,hz:m.f0&&m.f0.length?m.f0.slice(f0,Math.ceil(t1/m.hop)+1).map(x=>x>0?x*q:x):null,bk:`vc${m.id}|${k}`};M.set(k,v);if(M.size>64)M.delete(M.keys().next().value);return v}
 function vcRevOf(cb,buf){const R=cb._rev||(cb._rev=new Map());if(R.has(buf))return R.get(buf);const o=AC.createBuffer(buf.numberOfChannels,buf.length,buf.sampleRate);
  for(let ch=0;ch<buf.numberOfChannels;ch++){const x=buf.getChannelData(ch),y=o.getChannelData(ch),n=x.length;for(let i=0;i<n;i++)y[i]=x[n-1-i]}if(R.size>4)R.clear();R.set(buf,o);return o}
 // chop j sung on tgt (MIDI) by the slicer's engine in its worker (Keep: the formants kept; Move: tape-style): the bake
 // when it is back, else null and asked for now (a hit plays the chop read at the note's speed until it is)
 function vcBake(p,j,tgt,mode){const T=window.SLICETUNE,cb=vcChopBuf(p,j);if(!T||!SKT.worker||!cb||!cb.hz||cb.hz.length<4)return null;
  const h=cb.bk+'#'+mode+'|'+tgt,C=cb._tc||(cb._tc=new Map());if(C.has(h))return C.get(h).buf||null;
  if(!SKT.reg.has(cb.bk)){if(!cb.m)cb.m=T.chopReg?T.chopReg(T.prep(cb.hz)):T.prep(cb.hz);   /* (one register for the chop) */ const chs=[];for(let c=0;c<cb.buf.numberOfChannels;c++)chs.push(cb.buf.getChannelData(c).slice());
   SKT.worker.postMessage({type:'buf',key:cb.bk,chs,sr:cb.buf.sampleRate,m:cb.m,hop:p._vm.hop},chs.map(c=>c.buffer));if(SKT.reg.size>64)SKT.reg.clear();SKT.reg.add(cb.bk)}
  const job=++SKT.job,v={buf:null,job};C.set(h,v);while(C.size>24)C.delete(C.keys().next().value);
  SKT.jobs.set(job,{l:cb,h,v,sr:cb.buf.sampleRate});SKT.worker.postMessage({type:'bake',job,key:cb.bk,res:{tgt:[tgt],glide:[0],prev:null},mode,delay:SKT.slow||0});return null}
 // a hit: chop j from when, sounding dur seconds at most (its note's length; never past its own end), through the track's
 // chain. Tuned: its bake on the key's note when it is back, else at once the chop read faster or slower to that note.
 // The wheel bends it on top, live (its sources' detune), from the key's note to the key's note (chopBend; Tune off:
 // whole semitones), each step a quick glide, as it turns and as Record's line plays. One voice a chop: a hit stops the
 // same chop's voice still sounding (a 5 ms fade at its start). o: {mel, bend: [[time, the wheel there], …] (its first
 // at the start; else the wheel now), vel (its accent's gain), fx (reverse, pitch or glide), step}.
 // -> a voice {j, t, end, rate, tuned, base (the note it sounds, for the bend), off (its bend now), src, g, srcs}
 function vcBendOff(p,base,w){const T=window.SLICETUNE;return T?T.chopBend(base,w,T.keyOf(skKey()),vcTuneOn(p)):Math.round(+w||0)}
 function vcChoke(p,j,when){(p._sk||[]).forEach(e=>{if(e.j!==j||!(e.t<when)||!(e.end>when)||!e.g)return;try{e.g.gain.cancelScheduledValues(when);e.g.gain.setValueAtTime(1,Math.max(e.t,when-0.005));e.g.gain.linearRampToValueAtTime(0,when);(e.srcs||[]).forEach(s=>s.stop(when+0.01))}catch(x){}e.end=when})}
 function vcHit(id,p,j,when,dur,o){o=o||{};const cb=vcChopBuf(p,j);if(!cb||!p._c)return null;
  const FX0=window.SLICETUNE,pf0=FX0&&FX0.fxOf?FX0.fxOf(o.fx||null,'pitch'):null,nt=vcNote(p,j,o.mel??null,pf0?pf0.d:0,o.own),   // (a pitch effect: the whole hit that many semitones away, in the key)
  mode=p.formant==='keep'?'keep':'move';   // (its own note; its voice shifts with its pitch, chipmunky, unless the Pitch tab keeps its tone)
  let buf=cb.buf,rate=1,tuned=false;
  const A=vcTuneAmt(p);if(nt.tgt!=null&&A>=1){const b=p._vdrag?null:vcBake(p,j,nt.tgt,mode);if(b){buf=b;tuned=true}else rate=Math.pow(2,nt.shift/12)}else if(nt.shift)rate=Math.pow(2,nt.shift/12);
  const base=nt.tgt;if(nt.tgt!=null&&A<1){buf=cb.buf;tuned=false;rate=Math.pow(2,nt.shift*A/12)}   // (Strength under 100 %: that share of the way, tape-style; 0: as sung)
  let bend=(o.bend&&o.bend.length?o.bend:[[when,vcWheel(p)]]).map(([t,w])=>[t,vcBendOff(p,base,w)]);const off0=bend[0][1],gl=vcGlide(p)/3000;   // (its steps glide over the Tune's Glide; 0: hard)
  // a whole word (o.word): sung to its own end, or until the next one, falling away; backwards it is late, so that it swells into what comes next; one
  // that should have begun already comes in where it would be by now
  let skip=0,fade=0;if(o.word){const own=cb.dur/rate,rev=!!FX0.fxOf(o.fx||null,'reverse');if(rev){when+=Math.max(0,dur-own);dur=Math.min(dur,own)}
   fade=dur<own?FX0.WORD_CUT:FX0.WORD_END;dur=Math.min(dur,own*Math.pow(2,-Math.min(0,...bend.map(b=>b[1]))/12));skip=Math.max(0,AC.currentTime+0.003-when);if(dur-skip<0.02)return null}
  vcChoke(p,j,when);
  const len=Math.max(0.006,Math.min(cb.dur/rate*2,dur)),vel=o.vel??1,g=AC.createGain(),FX=window.SLICETUNE,f=FX&&FX.fxWithout?FX.fxWithout(o.fx||null,'stutter'):o.fx,fG=FX&&FX.fxOf?FX.fxOf(f,'glide'):null,fR=FX&&FX.fxOf?!!FX.fxOf(f,'reverse'):!!(f&&f.fx==='reverse'),srcs=[];g.connect(p._c.in);
  if(fG){const T=window.SLICETUNE,st=T?T.chopGlide(base,fG.d,T.keyOf(skKey()),vcTuneOn(p)):[],L=Math.min(len,cb.dur/rate);bend=[[when,off0],...st.map((x,k)=>[when+L*(k+1)/(st.length+1),off0+x])]}   // (the glide effect: a staircase over the hit, key's note to key's note)   // (×2: room for a bend down an octave, the chop's own end faded in its buffer; a stutter saved before: plain)
  // Repeats arrive as individual hits. Reverse only the window this hit plays.
  const buffer=fR?vcRevOf(cb,buf):buf,offset=fR?Math.max(0,buf.duration-cb.off-len*rate):cb.off;
  try{
   const voice=voices.start(AC,g,buffer,when+skip,{offset:offset+skip*rate,rate,gain:vel,duration:len-skip,bend,glide:gl,after:g,
    fadeIn:Math.min(0.004,len/3),fade:Math.min(fade||0.005,(len-skip)/3)});
   srcs.push(voice.source);
  }catch(x){g.disconnect();return null}
  p._vlast={j,base,shift:(nt.tgt!=null&&A<1?nt.shift*A:nt.shift)+off0,tuned,rate};const src=srcs[0]||null,c=vcChops(p)[j],s0=nt.tgt!=null&&A<1?nt.shift*A:nt.shift;return {j,t:when,end:when+Math.min(dur,cb.dur/rate*Math.pow(2,-off0/12)),rate,tuned,base,off:off0,s0,mel:o.mel??null,own:o.own??null,step:o.step,src,g,srcs,span:c?[c[0],c[1]]:null}}   // (s0: the semitones its source sounds from the chop as it is, before its detune)
 // what chop j sounds now, with its melody note mel and the wheel w: its note (vcNote: its song's pitch, its own line,
 // Transpose, in the key) and the wheel's bend from it. -> {base: its note or null, total: semitones from the chop as it is}
 function vcShiftOf(p,j,mel,w,own){const nt=vcNote(p,j,mel??null,0,own),A=vcTuneAmt(p);return {base:nt.tgt,total:(nt.tgt!=null&&A<1?nt.shift*A:nt.shift)+vcBendOff(p,nt.tgt,w)}}
 // THE RULE above: every voice of chopper id sounding now re-targeted to what its chop sounds now (each the same chop
 // still: a chop moved or taken out is left alone), by its detune, the Tune's Glide; the new note's bake asked for
 // the dev hook (CRATE.vcDebug(id)): each chop's sung note as detected, folded to its song's octave, the song's note, the
 // octaves taken off, its target and shift now; the last hit's applied shift
 function vcDebug(id){id=id||vcTarget();const p=MX.slots[id];if(!skIsVC(p)||!p._vm)return null;const m=p._vm;
  return {id,key:skKey(),tune:vcTuneOn(p),strength:vcTuneAmt(p),cmode:p.cmode||'spread',trans:vcTrans(p),wheel:vcWheel(p),lmed:m.lmed,last:p._vlast||null,chops:vcChops(p).map((c,j)=>{const b=vcBitAt(p,c[0]*m.dur+1e-6),o=vcOctOf(p,j),s=vcSung(p,j),nt=vcNote(p,j,null,0);
   return {j,key:vcKeyName(j),span:c,loop:b?b[0]:null,detected:s==null?null:Math.round((s+o)*100)/100,folded:s,octaves:o/12,song:b&&m.lmed?m.lmed[b[0]]:null,target:nt.tgt,shift:nt.shift,coff:vcCoff(p,j),semis:vcSemiOf(p,j)}})}}
 function vcRetune(id){const p=MX.slots[id];if(!skIsVC(p)||!p._sk||!p._sk.length)return;const now=AC.currentTime,C=vcChops(p),gl=vcGlide(p)/3000,w=vcWheel(p),A=vcTuneAmt(p),mode=p.formant==='keep'?'keep':'move';
  p._sk.forEach(e=>{if(!e.srcs||!(e.end>now)||e.s0==null)return;const c=C[e.j];if(!c||!e.span||c[0]!==e.span[0]||c[1]!==e.span[1])return;
   const r=vcShiftOf(p,e.j,e.mel,w,e.own),d=Math.round((r.total-e.s0)*100)/100;if(r.base!=null&&A>=1&&r.base!==e.base)vcBake(p,e.j,r.base,mode);e.base=r.base;p._vlast={j:e.j,base:r.base,shift:r.total};if(d===e.off)return;e.off=d;
   e.srcs.forEach(s=>{try{s.detune.cancelScheduledValues(now);if(gl>0)s.detune.setTargetAtTime(d*100,now,gl);else s.detune.setValueAtTime(d*100,now)}catch(x){}})})}
 // the voices (osTick → skipTick calls this): the line's hits scheduled a little ahead, a pass at a time as resolved
 // (vcPassOf), each as long as its note (the run of steps it holds), with its step's accent, the melody's note and the wheel (or its recording) there
 function vcTick(id,p,now){if(!p._vm||!p._vm.buf||!vcChops(p).length)return;if(!p._c){chain(id);apply(id)}
  const res=p.res||16,sl=barLenM()/res,S=p._sk||(p._sk=[]);
  if(!p._vs||p._vs.t0!==MX.t0||p._vs.sl!==sl||p._vs.key!==p._vm.key){for(let i=S.length-1;i>=0;i--)if(S[i].step!=null){skVoiceStop(S[i]);S.splice(i,1)}   // (the line's hits scheduled before: gone; a key's chop rings on)
   p._vs={t0:MX.t0,sl,key:p._vm.key,k:Math.ceil((Math.max(now+0.03,MX.t0)-MX.t0)/sl-1e-6)-1}}
  // (whole words: each starts early, by its lead, so they are looked for that much sooner; the word that starts where one ends, there as it is heard then)
  const V=p._vs,W=p.words&&words||null,K=Math.floor((now+0.25+(W?window.SLICETUNE.WORD_LEAD:0)-MX.t0)/sl),a=vcAccAmt(p)/100,startAt=k=>{const q=heard(id,p,k,res),cyc=(q.n||1)*res,P=Math.floor(k/cyc);return vcPassOf(q,P).runs.find(x=>x[0]===k-P*cyc)||null};
  for(let k=V.k+1;k<=K;k++){if(k<0)continue;const q=heard(id,p,k,res),cyc=(q.n||1)*res,P=Math.floor(k/cyc),s=k-P*cyc,r=vcPassOf(q,P),run=r.runs.find(x=>x[0]===s);if(W&&V.q&&V.q!==q)vcCut(p,MX.t0+k*sl);V.q=q;if(!run||vcHushed(p,MX.t0+k*sl))continue;
   const [s0,L,j,f]=run,{offset,gain}=voices.feel(p,s0,sl,voices.grooveShift(MX,k,sl,res)),t=MX.t0+k*sl+offset;
   const end=voices.feel(p,(s0+L)%cyc,sl,voices.grooveShift(MX,k+L,sl,res)).offset;
   const w=W&&W.hit(p,run,startAt(k+L)),D=L*sl+end-offset+(w?w.lead-w.after:0),vel=gain*(W&&W.vel(q,s0,vcAccAmt(p))||(Array.isArray(q.acc)?(q.acc[s0]?100+27*a:100-60*a)/100:1))*(w?w.even:1);
   const at=w?t-w.lead:Math.max(t,AC.currentTime+0.003),wl=vcWheelAt(p,k),bend=Array.from({length:L},(_,m)=>[at+m*sl,vcWheelAt(p,k+m)]),e=vcHit(id,p,j,at,D,{mel:vcMel(q,P,s0),own:W&&W.note(q,s0),word:!!w,bend,vel,fx:f,step:k});
   if(e){e.wheel=wl;S.push(e);const lg=p._vlog||(p._vlog=[]);lg.push({step:k,j,wheel:wl,tuned:e.tuned,span:e.span});if(lg.length>64)lg.shift()}}   // (_vlog: the hits as scheduled, for the console and the tests)
  V.k=Math.max(V.k,K);for(let i=S.length-1;i>=0;i--)if(S[i].end<now-0.2)S.splice(i,1);
  if(MX.mdRec&&MX.mdRec.id===id)mdRecTick(id,p,now,sl)}
 // what sounds of the line at t falls away there (another pattern begins, or the track is held back)
 function vcCut(p,t){const X=window.SLICETUNE.WORD_CUT;(p._sk||[]).forEach(e=>{if(e.step==null||!e.g||!(e.end>t))return;const g=e.g.gain,from=Math.max(AC.currentTime,t-X);try{g.cancelScheduledValues(from);g.setValueAtTime(1,from);g.linearRampToValueAtTime(0,Math.max(t,from+0.005));(e.srcs||[]).forEach(s=>s.stop(Math.max(t,from+0.005)+0.01))}catch(x){}e.end=Math.max(e.t,t)})}
 // the line held back from a to b, while a voice of it is heard by itself (mx-chopvoices.js); b now: it goes on
 function vcHush(id,a,b){const p=MX.slots[id];if(!skIsVC(p))return;if(a==null){if(p._hush)p._hush[1]=Math.min(p._hush[1],b);return}p._hush=[a,b];vcCut(p,a)}
 const vcHushed=(p,t)=>!!p._hush&&t>=p._hush[0]-0.001&&t<p._hush[1]-0.001;
 // a key or a MIDI note: chop j at once, for as long as it is held (hk: what holds it, let go in vcRelease) or to its
 // end; with Record on while it plays, written on the nearest step, as long as it was held (the take's one undo step:
 // mdRecEnd). MX.vcLat: each press's time from the key to its sound being started (ms)
 function vcKey(id,j,ev,hk){const p=MX.slots[id];if(!skIsVC(p)||!vcChops(p)[j]||!p._vm)return false;if(AC.state!=='running')AC.resume();if(!p._c){chain(id);apply(id)}
  const t=AC.currentTime,e=vcHit(id,p,j,t,60,{wheel:vcWheel(p),vel:ev&&ev.timeStamp!=null&&hk&&hk[0]==='k'?vcVelNow()/100:1});if(e)(p._sk||(p._sk=[])).push(e);
  if(ev&&ev.timeStamp!=null){const L=MX.vcLat||(MX.vcLat=[]);L.push({ms:Math.round((performance.now()-ev.timeStamp)*100)/100,ahead:Math.max(0,((e?e.t:t)-AC.currentTime)*1000),base:(AC.baseLatency||0)*1000,tuned:!!(e&&e.tuned)});if(L.length>50)L.shift()}
  const R=MX.mdRec;if(R&&R.id===id&&MX.on){const res=p.res||16,cyc=(p.n||1)*res,sl=barLenM()/res,k=Math.round((t-MX.t0)/sl);
   if(k>=0){if(R.k0==null)mdRecTick(id,p,t,sl);const s=((k%cyc)+cyc)%cyc;if(!Array.isArray(p.seq))p.seq=new Array(cyc).fill(-1);p.seq[s]=j;skPutStart(p,s,1);R.wrote=(R.wrote||0)+1;R.dirty=true;if(e)e.rec={s,sl,cyc}}}
  if(hk&&e)(MX.vcHeld||(MX.vcHeld=new Map())).set(hk,{id,e});
  document.querySelectorAll(`[data-vcrow="${CSS.escape(id)}:${j}"] .vcl`).forEach(el=>el.classList.add('lit'));vcGlow(id);return true}
 // a key or a MIDI note let go: its chop stops (a 5 ms fade); recorded, its note is as long as it was held (whole steps, one at least)
 function vcRelease(hk){const H=MX.vcHeld,h=H&&H.get(hk);if(!h)return;H.delete(hk);const p=MX.slots[h.id],e=h.e,now=AC.currentTime;if(!p)return;if(!vcHeldJ(h.id).has(e.j))document.querySelectorAll(`[data-vcrow="${CSS.escape(h.id)}:${e.j}"] .vcl`).forEach(el=>el.classList.remove('lit'));
  if(e.end>now){try{e.g.gain.cancelScheduledValues(now);e.g.gain.setValueAtTime(1,now);e.g.gain.linearRampToValueAtTime(0,now+0.005);(e.srcs||[]).forEach(s=>s.stop(now+0.02))}catch(x){}e.end=now+0.005}
  const R=MX.mdRec,r=e.rec;if(r&&R&&R.id===h.id&&Array.isArray(p.seq)){const n=Math.max(1,Math.round((now-e.t)/r.sl));for(let m=1;m<n&&m<r.cyc;m++){p.seq[(r.s+m)%r.cyc]=e.j;if(Array.isArray(p.nst))p.nst[(r.s+m)%r.cyc]=0}R.dirty=true}}
 // a row's key on the roll's left lit (.lit, its chop's color, a pressed piano key) while its key or MIDI note is held
 // (MX.vcHeld) and while its chop sounds (js: the chops sounding now, a click's or the line's); the class toggled, no redraw
 function vcHeldJ(id){const out=new Set();(MX.vcHeld||new Map()).forEach(h=>{if(h.id===id&&h.e)out.add(h.e.j)});return out}
 function vcLit(id,js){const p=MX.slots[id];if(!p)return;if(!js){const t=AC.currentTime;js=new Set((p._sk||[]).filter(e=>e.j!=null&&e.t<=t&&t<e.end).map(e=>e.j))}const h=vcHeldJ(id);
  fq(`[data-vcrow^="${CSS.escape(id)}:"] .vcl`).forEach(el=>{const j=+el.parentElement.dataset.vcrow.split(':')[1];el.classList.toggle('lit',h.has(j)||js.has(j))})}
 // the sounding chops lit while nothing plays (a key pressed while stopped): read heads drawn until the last ends
 function vcGlow(id){if(MX._vcGlow)return;const tick=()=>{MX._vcGlow=0;const p=MX.slots[id];if(!p||MX.on)return;vcReadHeads(id,p);if((p._sk||[]).some(e=>e.end>AC.currentTime-0.05))MX._vcGlow=requestAnimationFrame(tick)};MX._vcGlow=requestAnimationFrame(tick)}
 // the read heads, a frame at a time: the sections sounding now lit with their rows (.now), a thin line in the one heard
 // last at the place it is reading, and the hit sounding now in the roll
 function vcReadHeads(id,p){const at=`[data-vcbox="${CSS.escape(id)}"]`,box=fq(at)[0];if(!box)return;const t=AC.currentTime,on=(p._sk||[]).filter(e=>e.j!=null&&e.t<=t&&t<e.end),js=new Set(on.map(e=>e.j));
  const secs=fq(at+' [data-vcsec]'),rows=fq(at+' [data-vcrow]'),k=[...js].join()+'|'+[...vcHeldJ(id)].join();   // (told again only when another chop sounds, a key is held or let go, or it was drawn again)
  if(box._k!==k||box._secs!==secs||box._rows!==rows){Object.assign(box,{_k:k,_secs:secs,_rows:rows});secs.forEach(el=>el.classList.toggle('now',js.has(+el.dataset.vcsec.split(':')[1])));
   rows.forEach(el=>el.classList.toggle('now',js.has(+el.dataset.vcrow.split(':')[1])));vcLit(id,js)}
  const e=on[on.length-1],h=fq(at+' .vcrh')[0],c=e&&vcChops(p)[e.j];
  if(h){if(c&&p._vm){h.style.setProperty('--x',Math.min(c[1],c[0]+(t-e.t)*e.rate/p._vm.dur).toFixed(4));h.style.display='block'}else h.style.display='none'}
  const res=p.res||16,Ls=skLaneBars(p)*res,cell=e&&e.step!=null?fq(`${at} [data-skcell="${CSS.escape(id)}:${e.j}:${((e.step%Ls)+Ls)%Ls}"]`)[0]||null:null;
  if(box._now!==cell){box._now?.classList.remove('now');cell?.classList.add('now');box._now=cell}}
 // the chops changed by hand (moved, stretched, added, taken out): each on its own key (a new one on the next free key), the roll's hits
 // following their chops (a chop taken out: its hits go to rests), one edit. list: [{c: [a, b], from: its index or -1}]
 // (each chop keeps its key as it moves; a new one takes the next free key, C3 up)
 function vcCommit(id,list,sel){const p=MX.slots[id];if(!skIsVC(p))return;const L=list.filter(x=>x.c[1]-x.c[0]>1e-4).map(x=>({c:[Math.max(0,Math.min(1,x.c[0])),Math.max(0,Math.min(1,x.c[1]))],from:x.from}))
   .slice(0,VC_MAX),map=new Map();L.forEach((x,i)=>{if(x.from>=0)map.set(x.from,i)});
  p.seq=(p.seq||[]).map(j=>j>=0&&map.has(j)?map.get(j):-1);p.chops=L.map(x=>[+x.c[0].toFixed(7),+x.c[1].toFixed(7)]);   // (a whole song's material: 5 decimals of it are 2 ms and more)
 
  if(Array.isArray(p.coff)){const o=p.coff;p.coff=L.map(x=>x.from>=0&&Number.isFinite(o[x.from])?o[x.from]:0);if(!p.coff.some(Boolean))delete p.coff}   // (notes set by hand go with their chops)
  if(Array.isArray(p.ccond)&&L.length){const o=p.ccond,c=L.map(x=>x.from>=0?o[x.from]||null:null);while(c.length&&!c[c.length-1])c.pop();if(c.length)p.ccond=c;else delete p.ccond}   // (a chop's rule goes with it; Clear chops leaves them on their keys)
  const sj=sel==null?null:sel<0?L.findIndex(x=>x.from<0):map.get(sel);MX.vcSel=sj!=null&&sj>=0?{id,j:sj}:null;MX.skSel=null;skChanged(id)}
 // Clear chops (⋯, or ⌘A on the waveform then Backspace): every chop and its notes go, one undo step; from then on it is chopped by
 // hand (p.handChops: loops dealt later bring no proposed chops). Find chops (⋯): the proposed chops, whole words, and a new line of them
 function vcClear(id){const p=MX.slots[id];if(!skIsVC(p))return;UN.t=0;p.handChops=true;MX.vcSel=null;vcCommit(id,[],null)}
 function vcFind(id){const p=MX.slots[id];if(!skIsVC(p)||!p._vm)return;p._find=1;p._hand=1;if(p.words||!words){vcAdopt(id,p);return}p._whole=1;sync()}   // (one from before whole words: it is made one of them, if they are found)
 // the selected chop (MX.vcSel {id, j}), or every chop (⌘A over the waveform: all) taken out
 function vcDelSel(id){const p=MX.slots[id],s=MX.vcSel;if(!skIsVC(p)||!s||s.id!==id)return false;if(s.all){if(!vcChops(p).length)return false;vcClear(id);return true}
  if(!vcChops(p)[s.j])return false;vcCommit(id,vcChops(p).map((c,i)=>({c,from:i})).filter(x=>x.from!==s.j),null);return true}
 // New chop: how long a chop a click on the waveform makes, a note length at the mix's tempo (p.vnew; 1/8 unset)
 var VC_NEW=[['1/32','1/32'],['1/16','1/16'],['1/8','1/8'],['1/4','1/4'],['1/2','1/2'],['1','1 bar']];
 function vcNewOf(p){const v=p&&p.vnew;return VC_NEW.some(x=>x[0]===v)?v:'1/8'}
 function vcNewSec(p){const v=vcNewOf(p),[a,b]=v.split('/').map(Number);return (b?a/b:a)*240/(MX.bpm||120)}
 // a click on the waveform where no chop is: a chop from there (on the nearest onset within 30 ms), New chop long (to
 // the next chop or the end at most), on the next free key; it is selected and plays
 function vcAddAt(id,f){const p=MX.slots[id],m=p&&p._vm;if(!skIsVC(p)||!m)return;const C=vcChops(p);if(C.length>=VC_MAX){toast(`a chopper holds ${VC_MAX} chops`);return}
  let t=Math.max(0,Math.min(1,f))*m.dur;const on=(m.onsets||[]).reduce((b,o)=>Math.abs(o-t)<=0.03&&(b==null||Math.abs(o-t)<Math.abs(b-t))?o:b,null);if(on!=null)t=on;
  const a=t/m.dur;if(C.some(c=>a>=c[0]&&a<c[1]))return;const nx=C.map(c=>c[0]).filter(x=>x>a).reduce((x,y)=>Math.min(x,y),1),b=Math.min(nx,a+vcNewSec(p)/m.dur);if((b-a)*m.dur<0.01)return;
  p.handChops=true;UN.t=0;vcAddAt.at=MX.vcSelAt=performance.now();vcCommit(id,[...C.map((c,i)=>({c,from:i})),{c:[a,b],from:-1}],-1);if(MX.vcSel&&MX.vcSel.id===id)vcKey(id,MX.vcSel.j)}
 // the waveform's view: zoom z (1: all of it, fitted, as it opens; up to 200) and where the view starts, s (a fraction);
 // ⌘- or ctrl-scroll and a pinch zoom it about the pointer, a sideways scroll or the strip under it moves it. Its
 // chops, read head and pitch lines are in its frame (.vcin): they follow
 function vcView(p){const v=p&&p._vz;return v&&v.z>1?v:{z:1,s:0}}
 function vcInStyle(p){const v=vcView(p);return `left:${(-v.s*v.z*100).toFixed(4)}%;width:${(v.z*100).toFixed(4)}%`}
 function vcViewSet(id,z,s){const p=MX.slots[id];if(!skIsVC(p))return;z=Math.max(1,Math.min(200,z));s=Math.max(0,Math.min(1-1/z,s));p._vz={z,s};
  const st=vcInStyle(p);document.querySelectorAll(`[data-vcin="${CSS.escape(id)}"]`).forEach(el=>el.setAttribute('style',st));
  document.querySelectorAll(`[data-vcsb="${CSS.escape(id)}"]`).forEach(el=>{el.hidden=z<=1;const t=el.firstElementChild;if(t){t.style.left=(s*100).toFixed(3)+'%';t.style.width=(100/z).toFixed(3)+'%'}});
  const c=document.querySelector(`canvas[data-vccanvas="${CSS.escape(id)}"]`);if(c&&p._vm&&p._vm.buf)skWave(c,p._vm.buf,'rgba(230,232,236,.82)',s,s+1/z)}
 // a loop's name: its song and the bars it plays (never a file's name)
 function vcLoopName(l,p){if((l.n||vcBars(p))>=VC_ALL&&l.track!=null&&!l.bounce)return `${l.artist||''}${l.artist&&l.title?' — ':''}${l.title||''} · whole song`;const b0=TR.one(l)?TR.barNo(l,l.bar0||0):Math.floor(l.bar0||0)+1,nb=TR.srcBars(l.n||vcBars(p),l.k||1);return `${l.artist||''}${l.artist&&l.title?' — ':''}${l.title||''} · ${l.bounce&&l.track==null?`${nb} bar${nb===1?'':'s'}`:nb===1?`bar ${b0}`:`bars ${b0}–${b0+nb-1}`}`}
 // the wheel moved (a drag, the scroll wheel, a key, MIDI): where it stands, and touched for Record (as the knob was)
 function vcWheelSet(id,v,touch){const p=MX.slots[id];if(!skIsVC(p))return;const w=Math.max(-7,Math.min(7,Math.round(+v)||0));if(w)p.wheel=w;else delete p.wheel;
  const kn=mdKnobOf();kn.n=w;kn.raw=w;if(touch)kn.until=performance.now()+250;
  vcRetune(id);   // (the voices sounding now: bent at once, key's note to key's note)
  document.querySelectorAll(`[data-vcwheel="${CSS.escape(id)}"]`).forEach(el=>{const d=el.querySelector('.vcwdrum'),o=el.querySelector('output');if(d)d.style.setProperty('--w',w);if(o)o.textContent=`${w>0?'+':''}${w} st`;el.setAttribute('aria-valuenow',w);el.setAttribute('aria-valuetext',`${w>0?'+':''}${w} semitones`)})}
 // the chopper the wheel and the keys play: the selected track when it is one, else the one recording, else the first
 function vcTarget(){const ok=id=>id&&skIsVC(MX.slots[id])&&role(id)==='skip';if(ok(TR.selected))return TR.selected;if(MX.mdRec&&ok(MX.mdRec.id))return MX.mdRec.id;return MX.order.find(ok)||null}
 function vcWheelHTML(id,p){const w=vcWheel(p),R=MX.mdRec&&MX.mdRec.id===id;
  return `<div class="vcwbox"><div class="vcwh" data-vcwheel="${id}" tabindex="0" role="slider" aria-label="Pitch wheel" aria-valuemin="-7" aria-valuemax="7" aria-valuenow="${w}" aria-valuetext="${w>0?'+':''}${w} semitones" title="the pitch bend: drag it up or down or scroll it, up to 7 semitones either way; let go, it springs back to 0 · it bends everything the chopper plays, kept in the key while Tune is on · MIDI: pitch bend, or the mod wheel"><div class="vcwslot"><div class="vcwdrum" style="--w:${w}"></div><i class="vcwdet"></i></div><output>${w>0?'+':''}${w} st</output></div>
   <button type="button" class="trtoggle mdrec vcrec" data-mdrec="${id}"${VC_RECORD?'':' hidden'} aria-pressed="${!!R}" title="record while it plays: the chops you play go on the nearest step, the wheel's moves into its own line over the loops (past the cycle it grows, up to 16 bars); one take, one step to undo">Record</button></div>`}
 // the selected chop's Start and End, in seconds from the top of the joined waveform, beside it: dragged a millisecond a pixel (Shift: a tenth), typed, stepped with ↑ ↓
 const vcNumsHTML=(id,p)=>{const s=MX.vcSel,c=p._vm&&s&&s.id===id&&!s.all?vcChops(p)[s.j]:null;return ['l','r'].map((k,i)=>{const l=i?'End':'Start',t=c?(c[i]*p._vm.dur).toFixed(4):'';return `<span class="scnum vcnum" data-vcnum="${id}:${k}"${c?` tabindex="0" role="spinbutton" aria-label="${l} of ${vcKeyName(s.j)}" aria-valuenow="${t}" aria-valuetext="${t} s" title="${l} of ${vcKeyName(s.j)}, in seconds from the top of the waveform: drag sideways, a millisecond a pixel (hold ⇧ for a tenth of that) · click to type a value · ↑ ↓ step"`:' hidden'}>${l} <output>${t}</output></span>`}).join('')};
 function vcNumsPaint(id){const p=MX.slots[id],el=document.querySelector(`[data-vcnums="${CSS.escape(id)}"]`);if(!el||!skIsVC(p)||el.querySelector('input'))return;const h=vcNumsHTML(id,p);if(el._h===h)return;const at=el.contains(document.activeElement)&&document.activeElement.dataset.vcnum;el.innerHTML=h;el._h=h;if(at)el.querySelector(`[data-vcnum="${CSS.escape(at)}"]`)?.focus({preventScroll:true})}
 // (a chop is selected in several places, by the pointer or a key: the numbers follow after each)
 ['pointerup','keyup'].forEach(t=>window.addEventListener(t,()=>{if(st.tab==='M')requestAnimationFrame(()=>document.querySelectorAll('[data-vcnums]').forEach(el=>vcNumsPaint(el.dataset.vcnums)))}));
 function vcRow(id,p,{open,name,die,more,shut}){const n=p.n||1,res=p.res||16,cyc=n*res,L_=p.loops||[],seq=p.seq||[],C=vcChops(p),run=skRun(p.run),dens=skDens(p.density),sel=skSel(id),m=p._vm,dur=m?m.dur:0,vs=MX.vcSel&&MX.vcSel.id===id?MX.vcSel.j:null,vall=!!(MX.vcSel&&MX.vcSel.id===id&&MX.vcSel.all),held=vcHeldJ(id);
  const sm=trSM(id,p);
  const history=trHist(id,'loops','');
  const hits=p.words?vcStartsOf(p).filter(Boolean).length:seq.filter(j=>j>=0&&j<C.length).length,sub=p._vload||p._loading?'finding chops…':p._verr?'couldn’t make its waveform: '+p._verr:L_.length?`${L_.length} loop${L_.length===1?'':'s'} · ${C.length} chop${C.length===1?'':'s'} · ${hits} ${p.words?'word':'hit'}${hits===1?'':'s'}`:'no loops: the die deals them';
  const src=`<div class="mxsrc trsrc" title="vocal loops joined into one waveform, cut into chops you play and sequence · ${esc(sub)}"><span class="sub">${esc(sub)}</span><span class="sub vckeys" data-vckeys title="the computer keyboard: A W S E D F T G Y H U J K O L P ; play the chops from this C · Z X: an octave down, up · C V: velocity down, up">${vcKeysText()}</span></div>`;
  const settings=`${skNum('sklen',id,'Length',[1,2,4,8,16].map(l=>[l,`${l} bar${l===1?'':'s'}`]),n,'length: how many bars each loop is cut to and how long the sequence runs',1)}
    ${skNum('skcount',id,'Loops',[1,2,3,4,5,6,7,8].map(c=>[c,`${c} loop${c===1?'':'s'}`]),L_.length||2,'how many vocal loops are joined into the waveform (more: dealt now; fewer: the last ones go; either way its chops are found again)',2)}
    ${skNum('vcbars',id,'Bars',[1,2,4,8,16].map(b=>[b,`${b} bar${b===1?'':'s'}`]).concat([[VC_ALL,'All']]),vcBars(p),'how much of its song each loop takes: bars, or All, its whole vocal (its silences cut out, its chops found on all of it; ▾ on a loop picks a part)',VC_ALL)}
    ${skNum('skres',id,'Step',[[8,'1/8'],[16,'1/16'],[32,'1/32']],res,'step size: how often a chop can start',16)}`;
  const dsl=TR.num(id,'vcdens','density');   // (the header's numbers: one component, live as they move; a chopper has no Transients)
  const gen=`<span class="trgroup skrun" title="a run: how many steps Generate holds one chop, at least and at most"><span class="mxlab">run</span>${TR.num(id,'skrun0','')}–${TR.num(id,'skrun1','')}</span>${TR.num(id,'vcacc','Accent')}<button type="button" class="tbtn trfine" data-skrand="${id}" title="${p.words?'a new line of its words: a phrase, its opening again, then room; each word held for as long as it is, on a note that fits the other tracks':`a new sequence: a home chop and a motif, phrases ending in a fill, the chop changing more often than it stays, ${Math.round(dens*100)}% of the cycle playing; each hit as long as its note, about one in three accented`}">Generate</button>`;
  const mix=trVol(id,p);
  const bits=m?(m.bits||[]).map(b=>`<i class="vcbit" style="left:${(100*b[5]/dur).toFixed(3)}%;width:${(100*(b[6]-b[5])/dur).toFixed(3)}%;--lc:${vcLoopCol(b[0])}"></i>`).join(''):'';
  const nth=C.map((c,j)=>C.slice(0,j).filter(x=>x[0]===c[0]&&x[1]===c[1]).length);   // (a word on more than one key: its names one under another)
  const secs=m?C.map((c,j)=>`<div class="vcsec${vs===j||vall?' sel':''}" data-vcsec="${id}:${j}" style="left:${(100*c[0]).toFixed(3)}%;width:${(100*(c[1]-c[0])).toFixed(3)}%;--vc:${vcCol(j)}" title="${vcKeyName(j)}${vcKeyFor(j)?' (the '+vcKeyFor(j).toUpperCase()+' key)':''} · click: hear it · drag: move it · drag an edge: longer or shorter · Backspace: take it out"><i class="vced l" data-vced="l"></i><b${nth[j]?` style="top:${2+11*nth[j]}px"`:''}>${vcKeyName(j)}</b><i class="vcoff${vcCoff(p,j)?' on':''}" data-vcoff="${id}:${j}" style="--o:${vcCoff(p,j)}" title="this chop's own pitch: drag the line up or down (−12 to +12 semitones; in the key while Tune is on) · double-click: 0"><b>${vcCoff(p,j)>0?'+':vcCoff(p,j)<0?'−':'+'}${Math.abs(vcCoff(p,j))}</b></i><i class="vced r" data-vced="r"></i></div>`).join(''):'';
  const vst=vcInStyle(p),vv=vcView(p);
  const wave=`<div class="vcwave${p._vload?' loading':''}" data-vcwave="${id}" tabindex="0" aria-label="The joined vocal and its chops" title="the vocal loops joined, their silences cut out · click where no chop is: a new chop there (New chop long) · ⌘A here: every chop (Backspace: all go) · ⌘-scroll or pinch: zoom · scroll sideways: move">${bits?`<div class="vcin" data-vcin="${id}" style="${vst}">${bits}</div>`:''}<canvas class="vcwc" data-vccanvas="${id}"></canvas><div class="vcin vctop" data-vcin="${id}" style="${vst}">${secs}<i class="vcrh"></i></div>${p._vload?'<span class="vcload">finding chops…</span>':!m&&p._verr?`<span class="vcload">${esc(p._verr)}</span>`:''}</div>`;
  const C_=skCond(p)||[],Ls=skLaneBars(p)*res,pc=w=>Math.round(w*100)+'%';
  const mark=k=>{const c=C_[k%cyc];let s='',tip='';if(!c)return {s,tip};if(c.sw){if(Array.isArray(c.sab))s+=c.sab[0]+'/'+c.sab[1];tip+=` · another chop plays it ${pc(c.sw)} of ${Array.isArray(c.sab)?`loop ${c.sab[0]} of every ${c.sab[1]}`:'loops'}`}if(c.w!==undefined&&c.w<1)tip+=` · plays its own chop ${pc(c.w)} of loops, else another chop`;
   if(Array.isArray(c.ab)){s+=c.ab[0]+'/'+c.ab[1];tip+=` · on loop ${c.ab[0]} of ${c.ab[1]}`}else if(c.ab==='fill'){s+='F';tip+=' · only in fills'}else if(c.ab==='nofill'){s+='¬F';tip+=' · not in fills'}
   for(const e of (window.SLICETUNE?SLICETUNE.fxList(c):[])){if(e.fx==='reverse'){s+='◂';tip+=' · reverse'}else if(e.fx==='glide'){s+=e.gd>0?'↗':'↘';tip+=` · glide ${e.gd>0?'+':'−'}${Math.abs(e.gd||7)}`}else if(e.fx==='repeat'){s+='»';tip+=' · plays again on the step after it when that one rests'}if(e.fw!==undefined&&e.fw<1)tip+=` ${pc(e.fw)} of the time`}return {s,tip,w:c.sw?1-c.sw:c.w}};
  const CC=Array.isArray(p.ccond)?p.ccond:[],cm=j=>{const c=CC[j];if(!c)return '';let s='',tip='';if(c.w!==undefined&&c.w<1){s+=Math.round(c.w*100)+'%';tip+=` · plays ${pc(c.w)} of loops, else another chop`}if(Array.isArray(c.ab)){s+=c.ab[0]+'/'+c.ab[1]}else if(c.ab==='fill')s+='F';else if(c.ab==='nofill')s+='¬F';for(const e of (window.SLICETUNE?SLICETUNE.fxList(c):[]))s+=e.fx==='reverse'?'◂':e.fx==='glide'?(e.gd>0?'↗':'↘'):e.fx==='repeat'?'»':'';return s?`<b class="skm vccm" title="every hit of this chop${esc(tip)}">${s}</b>`:''};   // (a chop's own condition, on its key)
  const ST=vcStartsOf(p),rows=C.map((c,j)=>`<div class="mxskr vcr${vs===j||vall?' sel':''}${vcBlack(j)?' bk':''}" data-vcrow="${id}:${j}" style="--vc:${vcCol(j)}"><b class="mxskl vcl${held.has(j)?' lit':''}"><button type="button" class="vcplay" data-vcplay="${id}:${j}" title="${vcKeyName(j)}${vcKeyFor(j)?` (or the ${vcKeyFor(j).toUpperCase()} key)`:''} · click: hear it and select it (Backspace: take it out)"><kbd>${vcKeyFor(j).toUpperCase()}</kbd><span class="vckey">${vcKeyName(j)}</span>${cm(j)}</button><i class="vcx" data-vcdel="${id}:${j}" role="button" aria-label="Take ${vcKeyName(j)} out" title="take this chop out: its notes go, the chops after it move down a key">×</i></b><div class="mxsks" style="--n:${Ls}">${Array.from({length:Ls},(_,k)=>{const on=seq[k%cyc]===j,M=on?mark(k):null,s=k%cyc,ac=Array.isArray(p.acc)&&p.acc[s];
    return k<cyc?`<i class="mxskc${on?' on':''}${on&&ST[s]?' st':''}${on&&ac?' acc':''}${sel.has(k)&&on?' sel':''}${sel.has(k)?' tsel':''}${M&&M.w!==undefined&&M.w<1?' cw':''}${k%res===0?' b':k%(res/4)===0?' q':''}" data-skcell="${id}:${j}:${k}"${M&&M.w!==undefined&&M.w<1?` style="--cw:${M.w}"`:''} title="${skTip(res,k)}${on?` · ${vcKeyName(j)}${ac?' · accented':''}`:''}${M?M.tip:''}">${M&&M.s?`<b class="skm">${M.s}</b>`:''}</i>`
     :`<i class="mxskc rep${on?' on':''}${k%res===0?' b':k%(res/4)===0?' q':''}" data-skrep="${id}:${j}:${k}" title="${skTip(res,k)} · the cycle again, under the melody's own step (click: select it for the Pitch tab)"></i>`}).join('')}</div></div>`).join('');
  const roll=`<div class="mxsklane vcroll" data-sklane="${id}" tabindex="0" aria-label="Vocal Chopper piano roll" title="a row a chop, its hits on the steps · click a step: that chop plays there · drag a hit: it moves (to another row: that chop) · ⌥-drag or ⌘D: a copy · double-click, Backspace: take it out · ⇧-click, a drag across empty steps: more of them">${C.length?rows:`<span class="sub vcempty">${p._vload?'finding chops…':'click the waveform to add a chop'}</span>`}${C.length?`<i class="mxrkph" data-rkph="${id}" style="--o:113px"></i>`:''}</div>`;
  return `${open}<div class="trh">${name}${sm}<span class="trgroup trpick">${die}${history}</span>${src}${rateHTML(id,p)}<div class="trbars">${settings}</div><span class="trgroup">${dsl+gen}</span><span class="trgroup">${mix}</span>${more}${shut}</div>
   <div class="vcbox" data-vcbox="${id}">${chopVoices.html(id,p)}<div class="vcmain"><div class="vcleft"><div class="vcwrow"><div class="vcgut">${skNum('vcnew',id,'New chop',VC_NEW,vcNewOf(p),'how long a chop a click on the waveform makes, at the mix\'s tempo (to the next chop at most)','1/8',true)}<div class="vcnums" data-vcnums="${id}">${vcNumsHTML(id,p)}</div></div>${wave}</div><div class="vcsb" data-vcsb="${id}"${vv.z>1?'':' hidden'}><i style="left:${(vv.s*100).toFixed(3)}%;width:${(100/vv.z).toFixed(3)}%"></i></div>${roll}</div>${vcWheelHTML(id,p)}</div></div>${exploreHTML(id)}${TR.actions(id)}${TR.dock(id)}</div>${BLEND.cpHTML(id)}`}
 // the chopper's numbers in its header (TR.num: drag numbers): Gate, how long the steps' hits sound (Generate's short,
 // medium and long, as a share of a step; 100 %: as drawn), and Accent, how far the accented hits stand out
 TR.P.vctrans={min:-12,max:12,step:1,def:0,unit:'st',after:'skip',tip:'every chop up or down by this many semitones (with Tune on, then on the nearest note of the key)',get:p=>vcTrans(p),put:(p,id,v)=>{if(v)p.trans=v;else delete p.trans;vcRetune(id);skChanged(id)}};
 ['tamt','tspd'].forEach(k=>{const P=TR.P[k],put=P&&P.put;if(put)P.put=(p,id,v)=>{put(p,id,v);if(skIsVC(p))vcRetune(id)}});   // (Strength, Glide: a chopper's voices re-targeted as they move)
 TR.P.vcdens={min:0,max:100,step:6.25,def:87.5,unit:'pct',after:'skip',fmt:v=>`${Math.round(v)} %`,tip:'how much of the cycle plays: down, the weakest notes go; up, they come back',get:p=>skDens(p.density)*100,put:skDensPut};
 TR.P.vcacc={min:0,max:100,step:5,def:50,unit:'pct',after:'skip',tip:'how much louder the accented hits are than the others (about one in three is accented)',get:p=>vcAccAmt(p),put:(p,id,v)=>{if(v===50)delete p.accAmt;else p.accAmt=v;skChanged(id)}};
 // its sections: a click hears one (and selects it); a drag moves it, an edge's drag stretches or shortens it;
 // a double-click on the waveform where there is none adds one; Backspace or Delete takes the selected one out
 {let d=null;
  const secEl=(id,j)=>document.querySelector(`[data-vcsec="${CSS.escape(id)}:${j}"]`);
  L.addEventListener('pointerdown',e=>{if(st.tab!=='M'||e.button!==0||!e.target.closest)return;const el=e.target.closest('[data-vcsec]');if(!el)return;const [id,j]=el.dataset.vcsec.split(':'),p=MX.slots[id],c=vcChops(p)[+j],box=el.parentElement;if(!c||!box)return;
   e.preventDefault();const ed=e.target.closest('[data-vced]');d={id,j:+j,mode:ed?ed.dataset.vced:'move',x:e.clientX,x0:e.clientX,by:0,w:box.getBoundingClientRect().width,c0:c.slice(),c:c.slice(),moved:false,ptr:e.pointerId};try{el.setPointerCapture(e.pointerId)}catch(x){}});
  // its Start or End as a number: the edge's drag, a pixel a millisecond
  L.addEventListener('pointerdown',e=>{if(st.tab!=='M'||e.button!==0||!e.target.closest||e.target.closest('input'))return;const el=e.target.closest('[data-vcnum]');if(!el)return;const [id,k]=el.dataset.vcnum.split(':'),p=MX.slots[id],s=MX.vcSel,c=s&&s.id===id&&vcChops(p)[s.j];if(!c||!p._vm)return;e.preventDefault();el.focus({preventScroll:true});
   d={id,j:s.j,mode:k,num:k,x:e.clientX,x0:e.clientX,by:0,w:p._vm.dur*1000,c0:c.slice(),c:c.slice(),moved:false,ptr:e.pointerId};try{el.closest('[data-vcnums]').setPointerCapture(e.pointerId)}catch(x){}});
  // an edge put at a time (typed, stepped): one edit
  function vcEdge(id,j,k,t){const p=MX.slots[id],c=vcChops(p)[j];if(!c||!p._vm||!Number.isFinite(t))return;const f=t/p._vm.dur,min=0.03/p._vm.dur,n=k==='l'?[Math.max(0,Math.min(c[1]-min,f)),c[1]]:[c[0],Math.min(1,Math.max(c[0]+min,f))];if(Math.abs(n[0]-c[0])+Math.abs(n[1]-c[1])<1e-8)return;vcCommit(id,vcChops(p).map((x,i)=>({c:i===j?n:x,from:i})),j);vcNumsPaint(id);const back=()=>document.querySelector(`[data-vcnum="${CSS.escape(id)}:${k}"]`)?.focus({preventScroll:true});back();requestAnimationFrame(back);if(!MX.on)vcKey(id,j)}   // (drawn again: the next press is still the number's)
  function vcNumType(id,j,k){const el=document.querySelector(`[data-vcnum="${CSS.escape(id)}:${k}"]`),p=MX.slots[id],c=vcChops(p)[j];if(!el||!c||el.querySelector('input'))return;TR.typeBox(el,(c[k==='l'?0:1]*p._vm.dur).toFixed(4),'decimal',(text,ok)=>{const t=parseFloat(text.replace(',','.'));if(ok&&MX.slots[id]===p)vcEdge(id,j,k,t)})}
  L.addEventListener('keydown',e=>{const el=e.target.closest&&e.target.closest('[data-vcnum]'),by={ArrowUp:1,ArrowRight:1,ArrowDown:-1,ArrowLeft:-1}[e.key];if(!el||!by||e.metaKey||e.ctrlKey||e.altKey||e.target.closest('input'))return;e.preventDefault();e.stopPropagation();const [id,k]=el.dataset.vcnum.split(':'),p=MX.slots[id],s=MX.vcSel,c=s&&s.id===id&&vcChops(p)[s.j];if(c)vcEdge(id,s.j,k,c[k==='l'?0:1]*p._vm.dur+by*(e.shiftKey?0.0001:0.001))});
  L.addEventListener('pointermove',e=>{if(!d||e.pointerId!==d.ptr)return;if(!d.moved&&Math.abs(e.clientX-d.x0)<3)return;d.moved=true;d.by+=(e.clientX-d.x)*(e.shiftKey?0.1:1);d.x=e.clientX;const dx=d.by/Math.max(1,d.w);   // (Shift: a tenth of the movement)
  
   const p=MX.slots[d.id],min=p&&p._vm?0.03/p._vm.dur:0.005,[a,b]=d.c0;
   if(d.mode==='move'){const s=Math.max(-a,Math.min(1-b,dx));d.c=[a+s,b+s]}else if(d.mode==='l')d.c=[Math.max(0,Math.min(b-min,a+dx)),b];else d.c=[a,Math.min(1,Math.max(a+min,b+dx))];
   const el=secEl(d.id,d.j);if(el){el.style.left=(100*d.c[0]).toFixed(3)+'%';el.style.width=(100*(d.c[1]-d.c[0])).toFixed(3)+'%'}
   if(!d.raf)d.raf=requestAnimationFrame(()=>{const x=d;x.raf=0;const p=MX.slots[x.id];if(!skIsVC(p)||!p.chops[x.j])return;p.chops[x.j]=[x.c[0],x.c[1]];p._vdrag=true;vcNumsPaint(x.id);
    const now=AC.currentTime,on=(p._sk||[]).find(e=>e.j===x.j&&e.t<=now&&e.end>now);
    if(on){const left=on.end-now;vcChoke(p,x.j,now+0.005);const e=vcHit(x.id,p,x.j,now+0.005,left,{});if(e)p._sk.push(e)}
    else if(!MX.on&&performance.now()-(x.au||0)>100){x.au=performance.now();vcKey(x.id,x.j)}})});   // (live: the chop moves as it is dragged)
  const end=e=>{if(!d||e.pointerId!==d.ptr)return;const x=d;d=null;cancelAnimationFrame(x.raf||0);const p=MX.slots[x.id];if(!skIsVC(p))return;delete p._vdrag;if(x.moved&&e.type!=='pointerup')p.chops[x.j]=x.c0.slice();
   if(x.num&&!x.moved){if(e.type==='pointerup')vcNumType(x.id,x.j,x.num);return}
   if(!x.moved||e.type!=='pointerup'){if(e.type==='pointerup'){const again=MX.vcSel&&MX.vcSel.id===x.id&&MX.vcSel.j===x.j&&!MX.vcSel.all&&performance.now()-(MX.vcSelAt||0)>500;MX.vcSel=again?null:{id:x.id,j:x.j};MX.vcSelAt=performance.now();vcKey(x.id,x.j);skDockPaint(x.id);if(again){document.querySelectorAll(`[data-vcsec^="${CSS.escape(x.id)}:"],[data-vcrow^="${CSS.escape(x.id)}:"]`).forEach(el=>el.classList.remove('sel'));return}   // (the selected chop clicked again: let go, the card on every hit)
   document.querySelectorAll(`[data-vcsec^="${CSS.escape(x.id)}:"],[data-vcrow^="${CSS.escape(x.id)}:"]`).forEach(el=>el.classList.toggle('sel',+(el.dataset.vcsec||el.dataset.vcrow).split(':')[1]===x.j))}else draw();return}
   vcCommit(x.id,vcChops(p).map((c,i)=>({c:i===x.j?x.c:c,from:i})),x.j)};
  L.addEventListener('pointerup',end);L.addEventListener('pointercancel',end);
  window.addEventListener('keydown',e=>{if(e.key!=='Escape'||!d||!d.moved)return;end({pointerId:d.ptr,type:'pointercancel'});e.preventDefault();e.stopImmediatePropagation()},true);   // (Esc: as it was)
  L.addEventListener('click',e=>{if(st.tab!=='M'||e.button!==0||!e.target.closest)return;const w=e.target.closest('[data-vcwave]');if(!w||e.target.closest('[data-vcsec]'))return;const id=w.dataset.vcwave,p=MX.slots[id];if(!skIsVC(p)||!p._vm||p._vload)return;
   const r=(w.querySelector('.vctop')||w).getBoundingClientRect();vcAddAt(id,(e.clientX-r.left)/Math.max(1,r.width))});
  L.addEventListener('dblclick',e=>{if(st.tab!=='M'||!e.target.closest)return;const w=e.target.closest('[data-vcwave]');if(!w||e.target.closest('[data-vcsec]'))return;const id=w.dataset.vcwave,p=MX.slots[id];if(!skIsVC(p)||!p._vm)return;e.preventDefault();if(performance.now()-(vcAddAt.at||0)<700)return;   // (its first click made the chop)
   const r=(w.querySelector('.vctop')||w).getBoundingClientRect(),f=Math.max(0,Math.min(1,(e.clientX-r.left)/Math.max(1,r.width))),half=Math.min(0.12,0.25*p._vm.dur)/p._vm.dur,C=vcChops(p);if(C.length>=VC_MAX){toast(`a chopper holds ${VC_MAX} chops`);return}
   const nx=C.map(c=>c[0]).filter(a=>a>f).reduce((a,b)=>Math.min(a,b),1),pv=C.map(c=>c[1]).filter(b=>b<=f).reduce((a,b)=>Math.max(a,b),0),a=Math.max(pv,f-half/2),b=Math.min(nx,Math.max(a+0.01,f+half));
   p.handChops=true;vcCommit(id,[...C.map((c,i)=>({c,from:i})),{c:[a,b],from:-1}],-1)});
  L.addEventListener('wheel',e=>{if(st.tab!=='M'||!e.target.closest)return;const w=e.target.closest('[data-vcwave]');if(!w)return;const id=w.dataset.vcwave,p=MX.slots[id];if(!skIsVC(p)||!p._vm)return;
   const v=vcView(p),r=w.getBoundingClientRect(),x=Math.max(0,Math.min(1,(e.clientX-r.left)/Math.max(1,r.width))),side=Math.abs(e.deltaX)>Math.abs(e.deltaY)?e.deltaX:e.shiftKey?e.deltaY:0;
   if(e.ctrlKey||e.metaKey){e.preventDefault();const z=Math.max(1,Math.min(200,v.z*Math.exp(-e.deltaY*0.01))),at=v.s+x/v.z;vcViewSet(id,z,at-x/z);return}   // (about the pointer: what is under it stays there)
   if(side&&v.z>1){e.preventDefault();vcViewSet(id,v.z,v.s+side/Math.max(1,r.width)/v.z)}},{passive:false});
  {let sb=null;L.addEventListener('pointerdown',e=>{if(st.tab!=='M'||e.button!==0||!e.target.closest)return;const el=e.target.closest('[data-vcsb]');if(!el)return;const id=el.dataset.vcsb,p=MX.slots[id];if(!skIsVC(p))return;e.preventDefault();
    const r=el.getBoundingClientRect(),v=vcView(p),f=(e.clientX-r.left)/Math.max(1,r.width);if(e.target===el)vcViewSet(id,v.z,f-0.5/v.z);sb={id,x:e.clientX,s:vcView(p).s,w:r.width,ptr:e.pointerId};try{el.setPointerCapture(e.pointerId)}catch(x){}});
   L.addEventListener('pointermove',e=>{if(!sb||e.pointerId!==sb.ptr)return;const p=MX.slots[sb.id];vcViewSet(sb.id,vcView(p).z,sb.s+(e.clientX-sb.x)/Math.max(1,sb.w))});
   const up=e=>{if(sb&&e.pointerId===sb.ptr)sb=null};L.addEventListener('pointerup',up);L.addEventListener('pointercancel',up)}
  L.addEventListener('keydown',e=>{if(st.tab!=='M'||(e.key!=='Backspace'&&e.key!=='Delete')||!e.target.closest)return;const w=e.target.closest('[data-vcwave]');if(!w)return;const id=w.dataset.vcwave,p=MX.slots[id],s=MX.vcSel;if(!skIsVC(p)||!s||s.id!==id||(!s.all&&!vcChops(p)[s.j]))return;
   e.preventDefault();e.stopPropagation();vcDelSel(id)});
  // a row's note: hear its chop; Tune; a voice's bars
  L.addEventListener('click',e=>{if(st.tab!=='M'||!e.target.closest)return;const dl=e.target.closest('[data-vcdel]');if(dl){const [id,j]=dl.dataset.vcdel.split(':'),p=MX.slots[id];if(skIsVC(p))vcCommit(id,vcChops(p).map((c,i)=>({c,from:i})).filter(x=>x.from!==+j),null);return}
   const pk=e.target.closest('[data-vcpick]');if(pk){const [id,j]=pk.dataset.vcpick.split(':');MX.vcPick=MX.vcPick&&MX.vcPick.id===id&&MX.vcPick.j===+j?null:{id,j:+j};if(MX.vcPick){const l=vcPickPart(`${id}~${j}`);if(l){delete l._v;delete l._viewKey;l._preset='song'}}draw();return}   // (opened on its whole song, its bars lit)
   const px=e.target.closest('[data-vcpickx]');if(px){MX.vcPick=null;draw();return}
   const sc=e.target.closest('[data-vcsect]');if(sc){const [id,j,d]=sc.dataset.vcsect.split(':'),pid=`${id}~${j}`,l=vcPickPart(pid);if(!l)return;const song=TR.song(l.track,'vocals'),b=vcSection(song,l.bar0||0,l.n||1,+d,TR.one(l));if(b==null){toast(+d>0?'no more sung bars after these':'no sung bars before these');return}vcPickSet(pid,b,l.n||1);return}
  });
 }
 // a row's key: a click hears its chop and selects it (Backspace or Delete, the roll focused: it goes)
 // Tune on / off (the Tune card's switch; its Strength and Glide kept)
 function vcTuneToggle(id){const p=MX.slots[id];if(!skIsVC(p))return;const on=vcTuneOn(p);if(!p.tune)p.tune={amt:1,spd:0};delete p.autotune;if(on)p.tune.off=true;else{delete p.tune.off;if(!(p.tune.amt>0))p.tune.amt=1;if(p.words&&!p.wnote)words.choose(id,p)}vcRetune(id);skChanged(id)}
 function vcStepNote(n,d,K){let x=Math.round(n);const sc=K?(K.minor?[0,2,3,5,7,8,10]:[0,2,4,5,7,9,11]):null;for(let i=0;i<Math.abs(d);i++){do{x+=Math.sign(d)}while(sc&&!sc.includes(((x-K.root)%12+12)%12))}return x}
 {L.addEventListener('click',e=>{if(st.tab!=='M'||!e.target.closest)return;const b=e.target.closest('[data-vcplay]');if(!b)return;const [id,j]=b.dataset.vcplay.split(':'),p=MX.slots[id];if(!skIsVC(p))return;
   const again=MX.vcSel&&MX.vcSel.id===id&&MX.vcSel.j===+j&&!MX.vcSel.all&&performance.now()-(MX.vcSelAt||0)>500;MX.vcSel=again?null:{id,j:+j};MX.vcSelAt=performance.now();MX.skSel=null;vcKey(id,+j);skDockPaint(id);if(again){document.querySelectorAll(`[data-vcsec^="${CSS.escape(id)}:"],[data-vcrow^="${CSS.escape(id)}:"]`).forEach(el=>el.classList.remove('sel'));return}   // (its key clicked again: let go)
   document.querySelectorAll(`[data-vcsec^="${CSS.escape(id)}:"],[data-vcrow^="${CSS.escape(id)}:"]`).forEach(el=>el.classList.toggle('sel',+(el.dataset.vcsec||el.dataset.vcrow).split(':')[1]===+j))});
  L.addEventListener('keydown',e=>{if(st.tab!=='M'||(e.key!=='Backspace'&&e.key!=='Delete')||!e.target.closest)return;const ln=e.target.closest('[data-sklane]');if(!ln)return;const id=ln.dataset.sklane,p=MX.slots[id],s=MX.vcSel;
   if(!skIsVC(p)||skSel(id).size||!s||s.id!==id||(!s.all&&!vcChops(p)[s.j]))return;e.preventDefault();e.stopImmediatePropagation();vcDelSel(id)});
  // a selected chop goes with Backspace or Delete wherever focus is (a click on its section or key does not keep the focus), unless typing
  document.addEventListener('keydown',e=>{if(st.tab!=='M'||(e.key!=='Backspace'&&e.key!=='Delete')||e.defaultPrevented)return;const t=e.target;if(t&&(t.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName||'')))return;const s=MX.vcSel,p=s&&MX.slots[s.id];
   if(!skIsVC(p)||skSel(s.id).size||(!s.all&&!vcChops(p)[s.j]))return;e.preventDefault();e.stopPropagation();vcDelSel(s.id)});
 }
 // a loop's bars, picked on its song: its chip's ▾ opens the song's vocal under the loops as a stem track's waveform
 // shows its song (the same .trwave, dragged, resized, clicked and keyed the same: TR's, through these hooks), the loop
 // addressed as `id~j`; a change deals that loop from there, and only its chops are found again (vcAdopt). ◀ ▶: the
 // previous or next sung stretch of the same song (its picture's level, bar by bar)
 // the voice in loop j's place, kept until another there is found to sing
 // those voices put back. -> whether there were any
 function vcBack(id,p,at,say){at=at.filter(i=>p._was&&p._was[i]&&p.loops[i]);if(!at.length)return false;at.forEach(i=>{p.loops[i]=p._was[i];if(!i){p.artist=p.loops[i].artist;p.title=p.loops[i].title}delete p._was[i]});if(!Object.keys(p._was).length)delete p._was;toast(say);skChanged(id,true);return true}
 function vcWas(p,j){if(!p._was)p._was={};if(!p._was[j])p._was[j]={...p.loops[j]}}
 function vcPickPart(id){if(typeof id!=='string'||!id.includes('~'))return null;const [sid,j]=id.split('~'),p=MX.slots[sid],l=skIsVC(p)&&p.loops[+j];if(!l||l.track==null||l.bounce)return null;if(!l.n)l.n=vcBars(p);l._maxn=9999;return l}   // (_maxn: as long as its song)
 async function vcPickSet(pid,bar0,n){const [sid,j]=pid.split('~'),p=MX.slots[sid],l=vcPickPart(pid);if(!l)return;if(l.bar0===bar0&&l.n===n)return;hpush(sid);vcWas(p,+j);l.bar0=bar0;l.n=Math.max(1,Math.round(n));delete l.words;if(+j===0){p.artist=l.artist;p.title=l.title}hpush(sid);p._loading=true;skChanged(sid,true)}
 function vcPickHTML(id,p){const P=MX.vcPick;if(!P||P.id!==id)return'';const l=p.loops[P.j],pid=`${id}~${P.j}`;if(!vcPickPart(pid))return'';
  return `<div class="vcpick" style="--trcol:var(--VOX)"><span class="vcpickh"><button type="button" class="tbtn" data-vcsect="${id}:${P.j}:-1" aria-label="The sung part before" title="the sung part of this song before these bars">◀</button><span class="trbars">${esc(TR.barsText(l))}</span><button type="button" class="tbtn" data-vcsect="${id}:${P.j}:1" aria-label="The sung part after" title="the sung part of this song after these bars">▶</button><span class="sub">${esc(l.artist||'')} — ${esc(l.title||'')}: drag the lit bars to move them, their edges for more or fewer, click elsewhere to start there</span><button type="button" class="tbtn" data-mxbeat1="${pid}" style="margin-left:auto" title="hear where this song’s bars start, and move it if it is wrong: this loop goes with it">Beat 1…</button><button type="button" class="tbtn" data-vcpickx="${id}">done</button></span>
   <div class="mxwave trwave" data-mxwave="${pid}" tabindex="0" aria-label="${esc(l.title||'')} vocal: its bars"><canvas></canvas><i></i><span class="trtip" hidden></span></div></div>`}
 function vcPickPaint(){const P=MX.vcPick;if(!P)return;const pid=`${P.id}~${P.j}`,l=vcPickPart(pid);if(!l)return;TR.load(l.track,'vocals').then(song=>{if(song&&vcPickPart(pid)===l)TR.paintWave(pid)})}
 // the sung stretch of a song before (-1) or after (1) bars a..a+n: where its vocal's picture is loud again after a quieter bar
 function vcSection(song,a,n,d,one=0){if(!song||!song.pk)return null;if(one){const b=vcSection(song,a-one,n,d);return b==null||b+one+n>song.bars.length-1?null:b+one}const B=song.bars,nb=B.length-1,lv=b=>{const i0=Math.floor(B[b]*song.rate),i1=Math.max(i0+1,Math.floor(B[b+1]*song.rate));let s=0;for(let i=i0;i<i1&&i<song.pk.length;i++)s+=song.pk[i];return s/(i1-i0)};
  const L=Array.from({length:nb},(_,b)=>lv(b)),top=Math.max(...L,1),on=b=>b>=0&&b<nb&&L[b]>0.18*top,start=b=>on(b)&&!on(b-1);
  if(d>0){for(let b=Math.floor(a)+1;b<=nb-n;b++)if(start(b))return b;for(let b=Math.floor(a)+n;b<=nb-n;b++)if(on(b))return b;return null}
  for(let b=Math.min(nb-n,Math.ceil(a)-1);b>=0;b--)if(start(b))return b;return null}
 // a chop's own pitch: the line across its section (shown on hover, and while it is not 0), dragged up or down a semitone
 // every 6 px, -12..+12, double-click back to 0; ⌥↑ ⌥↓ step the selected chop's. Heard at once on its voices sounding
 // (and, stopped, the chop is heard as it moves); kept (one undo step) when let go
 function vcCoffSet(id,j,v,keep){const p=MX.slots[id];if(!skIsVC(p)||!vcChops(p)[j])return;const w=Math.max(-12,Math.min(12,Math.round(v)||0)),was=vcCoff(p,j);
  if(w!==was){if(!Array.isArray(p.coff))p.coff=vcChops(p).map(()=>0);p.coff[j]=w;if(!p.coff.some(Boolean))delete p.coff;
   vcRetune(id);
   document.querySelectorAll(`[data-vcoff="${CSS.escape(id)}:${j}"]`).forEach(el=>{el.style.setProperty('--o',w);el.classList.toggle('on',!!w);const b=el.querySelector('b');if(b)b.textContent=(w>0?'+':w<0?'−':'+')+Math.abs(w)})}
  if(keep)skChanged(id)}
 {let d=null;
  L.addEventListener('pointerdown',e=>{if(st.tab!=='M'||e.button!==0||!e.target.closest)return;const el=e.target.closest('[data-vcoff]');if(!el)return;const [id,j]=el.dataset.vcoff.split(':'),p=MX.slots[id];if(!skIsVC(p))return;
   e.preventDefault();e.stopPropagation();d={id,j:+j,y:e.clientY,v0:vcCoff(p,+j),ptr:e.pointerId,moved:false,au:0};try{el.setPointerCapture(e.pointerId)}catch(x){}},true);
  L.addEventListener('pointermove',e=>{if(!d||e.pointerId!==d.ptr)return;const dy=d.y-e.clientY;if(!d.moved&&Math.abs(dy)<3)return;d.moved=true;vcCoffSet(d.id,d.j,d.v0+Math.round(dy/6),false);
   const sk=MX.slots[d.id]&&MX.slots[d.id]._sk||[];if(!MX.on&&!sk.some(v=>v.j===d.j&&v.end>AC.currentTime)&&performance.now()-d.au>120){d.au=performance.now();vcKey(d.id,d.j)}});   // (heard: one sounding already moves with it, vcRetune)
  const end=e=>{if(!d||e.pointerId!==d.ptr)return;const x=d;d=null;if(x.moved&&vcCoff(MX.slots[x.id],x.j)!==x.v0)skChanged(x.id)};
  L.addEventListener('pointerup',end,true);L.addEventListener('pointercancel',end,true);
  L.addEventListener('dblclick',e=>{if(st.tab!=='M'||!e.target.closest)return;const el=e.target.closest('[data-vcoff]');if(!el)return;e.preventDefault();e.stopPropagation();const [id,j]=el.dataset.vcoff.split(':');vcCoffSet(id,+j,0,true)},true);
  window.addEventListener('keydown',e=>{if(st.tab!=='M'||!e.altKey||e.metaKey||e.ctrlKey||(e.key!=='ArrowUp'&&e.key!=='ArrowDown'))return;const t=e.target;if(t&&(['INPUT','SELECT','TEXTAREA'].includes(t.tagName)||t.isContentEditable))return;
   const S=MX.vcSel,p=S&&MX.slots[S.id];if(!skIsVC(p)||!vcChops(p)[S.j]||role(TR.selected)==='schop')return;e.preventDefault();e.stopImmediatePropagation();vcCoffSet(S.id,S.j,vcCoff(p,S.j)+(e.key==='ArrowUp'?1:-1),true);vcKey(S.id,S.j)},true);
 }
 // ⌘A selects every lit step of the selected chopper or Step Slicer wherever focus is (a click does not keep the roll's
 // focus), or every hit of a rack's or a one-shot's grid that has the focus, not the page's text; not while typing
 window.addEventListener('keydown',e=>{if(st.tab!=='M'||!(e.metaKey||e.ctrlKey)||e.shiftKey||e.altKey||String(e.key).toLowerCase()!=='a')return;const t=e.target;if(t&&(['INPUT','SELECT','TEXTAREA'].includes(t.tagName)||t.isContentEditable))return;
  const wv=document.querySelector('[data-vcwave]:hover'),vid=wv&&wv.dataset.vcwave;if(vid&&skIsVC(MX.slots[vid])){e.preventDefault();e.stopImmediatePropagation();skSetSel(vid,new Set());skPaintSel(vid);MX.vcSel={id:vid,j:0,all:true};document.querySelectorAll(`[data-vcsec^="${CSS.escape(vid)}:"],[data-vcrow^="${CSS.escape(vid)}:"]`).forEach(el=>el.classList.add('sel'));try{window.getSelection().removeAllRanges()}catch(x){}return}   // (over the waveform: every chop)
  const fb=t&&t.matches&&t.matches('[data-pgrid],'+PG_CELL)?t.closest('[data-pgrid]'):null;   // (a rack's or a one-shot's grid with the focus: its hits)
  const id=fb?fb.dataset.pgrid.split(':')[0]:TR.selected,g=fb?pgGrid(id):id&&role(id)==='skip'?skGrid(id):null;if(!g)return;e.preventDefault();e.stopImmediatePropagation();skSetSel(id,new Set(g.all()));skPaintSel(id);try{window.getSelection().removeAllRanges()}catch(x){}},true);
 // the wheel, a pitch bend: dragged up or down (10 px a semitone, ⇧ finer), scrolled (a semitone a notch), ↑ ↓; let go
 // (the pointer up, the scrolling stopped a moment, the key up) it springs back to 0 over 120 ms, through vcWheelSet,
 // so Record takes the return too. While held it is touched, as Record needs
 function vcSpring(id){cancelAnimationFrame(vcSpring.r||0);vcSpring.r=0;const p=MX.slots[id],w0=vcWheel(p);if(!skIsVC(p)||!w0)return;const t0=performance.now();
  const step=()=>{const f=Math.min(1,(performance.now()-t0)/120);vcWheelSet(id,Math.round(w0*(1-f)),true);vcSpring.r=f<1?requestAnimationFrame(step):0};vcSpring.r=requestAnimationFrame(step)}
 {let w=null,acc=0,sk=0;
  L.addEventListener('pointerdown',e=>{if(st.tab!=='M'||e.button!==0||!e.target.closest)return;const el=e.target.closest('[data-vcwheel]');if(!el)return;const id=el.dataset.vcwheel,p=MX.slots[id];if(!skIsVC(p))return;
   e.preventDefault();cancelAnimationFrame(vcSpring.r||0);el.focus({preventScroll:true});const kn=mdKnobOf();kn.held=true;w={id,y:e.clientY,raw:vcWheel(p),ptr:e.pointerId};try{el.setPointerCapture(e.pointerId)}catch(x){}});
  L.addEventListener('pointermove',e=>{if(!w||e.pointerId!==w.ptr)return;const dy=w.y-e.clientY;w.y=e.clientY;w.raw=Math.max(-7,Math.min(7,w.raw+dy/(e.shiftKey?40:10)));vcWheelSet(w.id,w.raw,true)});
  const end=e=>{if(!w||e.pointerId!==w.ptr)return;const x=w;w=null;const kn=mdKnobOf();kn.held=false;kn.until=performance.now()+100;vcSpring(x.id)};
  L.addEventListener('pointerup',end);L.addEventListener('pointercancel',end);
  L.addEventListener('wheel',e=>{if(st.tab!=='M'||!e.target.closest)return;const el=e.target.closest('[data-vcwheel]');if(!el)return;e.preventDefault();const id=el.dataset.vcwheel;cancelAnimationFrame(vcSpring.r||0);clearTimeout(sk);sk=setTimeout(()=>vcSpring(id),250);
   acc+=e.deltaY;if(Math.abs(acc)<30)return;const d=acc<0?1:-1;acc=0;vcWheelSet(id,vcWheel(MX.slots[id])+d,true)},{passive:false});
  L.addEventListener('keydown',e=>{if(st.tab!=='M'||!e.target.closest)return;const el=e.target.closest('[data-vcwheel]');if(!el||(e.key!=='ArrowUp'&&e.key!=='ArrowDown'))return;e.preventDefault();e.stopPropagation();const id=el.dataset.vcwheel;cancelAnimationFrame(vcSpring.r||0);vcWheelSet(id,vcWheel(MX.slots[id])+(e.key==='ArrowUp'?1:-1),true)});
  L.addEventListener('keyup',e=>{if(st.tab!=='M'||!e.target.closest)return;const el=e.target.closest('[data-vcwheel]');if(!el||(e.key!=='ArrowUp'&&e.key!=='ArrowDown'))return;vcSpring(el.dataset.vcwheel)});
 }
 // the computer's keys play the selected chopper's chops as Live's computer MIDI keyboard does (A is C3, chop 1; W C#3,
 // chop 2 …; K the C above), while the mixer is open and nothing is being typed: Z and X move the keyboard an octave,
 // C and V its velocity by 20 (its readout in the header); a key with no chop under it plays nothing
 window.addEventListener('keydown',e=>{if(st.tab!=='M'||e.metaKey||e.ctrlKey||e.altKey||e.repeat)return;const t=e.target;if(t&&(['INPUT','SELECT','TEXTAREA'].includes(t.tagName)||t.isContentEditable))return;
  const id=TR.selected;if(!id||role(id)!=='skip'||!skIsVC(MX.slots[id]))return;const key=String(e.key||'').toLowerCase();
  if('zxcv'.includes(key)&&key.length===1){e.preventDefault();e.stopImmediatePropagation();if(key==='z')MX.vcOct=vcOct()-1;else if(key==='x')MX.vcOct=vcOct()+1;else MX.vcVel=Math.max(1,Math.min(127,vcVelNow()+(key==='v'?20:-20)));
   document.querySelectorAll('[data-vckeys]').forEach(el=>{el.textContent=vcKeysText()});document.querySelectorAll('[data-vcplay]').forEach(b=>{const k=b.querySelector('kbd');if(k)k.textContent=vcKeyFor(+b.dataset.vcplay.split(':')[1]).toUpperCase()});return}
  const k=VC_KEYS.indexOf(key);if(k<0)return;const j=k+12*vcOct();e.preventDefault();e.stopImmediatePropagation();if(j<0||!vcChops(MX.slots[id])[j])return;vcKey(id,j,e,'k:'+key)},true);
 window.addEventListener('keyup',e=>{const hk='k:'+String(e.key||'').toLowerCase();if(MX.vcHeld&&MX.vcHeld.has(hk)){vcRelease(hk);e.preventDefault()}},true);
 window.addEventListener('blur',()=>{if(MX.vcHeld)[...MX.vcHeld.keys()].forEach(vcRelease)});   // (keys let go while away: let go)
 // MIDI (studio.js midiMsg): a note from chop pad 1's note up plays that chop; pitch bend turns the wheel. -> handled
 function vcMidi(type,d1,d2,pad1){const id=vcTarget();if(!id)return false;const p=MX.slots[id];
  if(type===0xE0){cancelAnimationFrame(vcSpring.r||0);vcWheelSet(id,Math.round(((d2<<7|d1)-8192)/8192*7),true);return true}   // (a controller's bend springs back itself)
  if(type===0x90&&d2>0){const j=d1-VC_KEY0;if(j>=0&&j<vcChops(p).length){vcKey(id,j,{timeStamp:performance.now()},'m:'+d1);return true}}
  if(type===0x80||type===0x90&&d2===0){if(MX.vcHeld&&MX.vcHeld.has('m:'+d1)){vcRelease('m:'+d1);return true}}return false}
 return {vcReq,vcWas,vcByStep,vcHush,skFeelOut,skIsVC,VC_ALL,VC_NEW,VC_RECORD,vcAccAmt,vcAddAt,vcAll,vcBake,vcBars,vcChopBuf,vcChops,vcClear,
  vcCommit,vcConds,vcDealN,vcDebug,vcFeel,vcFind,vcHarm,vcHit,vcKey,vcKeyName,vcLoopCol,vcLoopName,vcMidi,vcNote,vcOut,vcOwnStep,vcPassOf,
  vcPickHTML,vcPickPaint,vcPickPart,vcPickSet,vcReadHeads,vcRelease,vcRetune,vcRow,vcSpring,vcSung,vcSync,vcTarget,vcTick,
  vcTuneOn,vcTuneToggle,vcView,vcWauto,vcWheelSet};
};
