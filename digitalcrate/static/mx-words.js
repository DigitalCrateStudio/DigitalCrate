// A Vocal Chopper of whole words (p.words 1; without it a chopper is as it always was): how a word is played, which notes the words sing and
// Generate's line of them. The rules themselves are shared with the server's render: static/slicetune.js (word...), mix/words.py, and
// STEPGEN.words. The chopper (mx-chopper.js) asks here and plays; nothing here sounds or draws.
//   p.wnote: a note a step (MIDI, or null: its chop's own) for the word that starts there; p.wvel: how hard it is sung (100: as it is)
//
// The notes are chosen against what the other tracks hold (the server's: api/stems/under), and only when a line is made (a deal, Generate,
// the density), when new words come, and from the menu (Notes from the chords): never by themselves while you edit another track. Until the
// answer is there the key's own chord stands in; then they are chosen again within the same undo step, if the line is still that line.
(window.MASHUP=window.MASHUP||{}).words=function({MX,api,state,barLenM,skKey,UN,save,skChanged,skRun,skDens,vcByStep,vcChops,vcSung,vcTuneOn,vcNote,vcBake}){
 const NEW=true;  // whether a new chopper is one of whole words (false: it starts as it did before them; Find chops still makes any chopper one)
 const T=()=>window.SLICETUNE,START={density:.5,run:[2,8]};  // (a new line: about four words a bar, each held for as long as it is)
 const resOf=p=>p.res||16,idOf=p=>MX.order.find(id=>MX.slots[id]===p);
 // ---------- played
 // each chop's lead (s until its vowel is felt) and the gain that evens it with the others, from its audio; once while the chops stay
 function feel(p){const m=p._vm,C=vcChops(p);if(!m||!m.buf)return [];const W=p._wf&&p._wf.buf===m.buf?p._wf:p._wf={buf:m.buf,by:new Map()},key=C.join(';');
  if(W.key!==key){const n=m.buf.length,chs=Array.from({length:m.buf.numberOfChannels},(_,c)=>m.buf.getChannelData(c)),of=c=>{const k=c.join();if(!W.by.has(k))W.by.set(k,T().wordFeel(chs.map(d=>d.subarray(Math.round(c[0]*n),Math.round(c[1]*n))),m.buf.sampleRate));return W.by.get(k)};
   const F=C.map(of),L=F.map(f=>f.level);W.key=key;W.F=F.map(f=>({lead:f.lead,even:T().wordGain(f.level,L)}))}
  return W.F}
 // a word of a pass (run: chopRuns' own; next: the word that starts right where it ends, or null) -> how early it starts, how early its end is, its gain
 function hit(p,run,next){const F=feel(p),n=next&&[run[0]+run[1],...next.slice(1)],[h]=T().wordHits([run],n,0,j=>F[j]?F[j].lead:0);return {lead:h.lead,after:h.after||0,even:F[run[2]]?F[run[2]].even:1}}
 // how hard the word at step s is sung, as a gain (null: this line has no strengths of its own); its note (null: its chop's)
 const vel=(p,s,amount)=>{const v=vcByStep(p,'wvel',1,127);return v?T().wordVel(v[s],amount):null},note=(p,s)=>{const w=vcByStep(p,'wnote',0,127);return w?w[s]:null};
 // ---------- the notes
 const HELD=new Map();   // {what the other tracks are: the notes they hold in each beat, or the promise of them}
 const others=id=>{const o=state();Object.keys(o.slots).forEach(k=>{if(k===id||k.startsWith(id+'~'))delete o.slots[k]});return o},lens=p=>vcChops(p).map(c=>(c[1]-c[0])*p._vm.dur/(barLenM()/resOf(p))),sung=p=>vcChops(p).map((c,j)=>vcSung(p,j));
 const known=id=>{const x=HELD.get(JSON.stringify(others(id)));return x&&!x.then?x:null};
 function ask(id){const st=others(id),k=JSON.stringify(st);if(!HELD.has(k)){HELD.set(k,api('api/stems/under',{state:st,slot:id,bars:8}).then(r=>{HELD.set(k,r.beats||[]);while(HELD.size>12)HELD.delete(HELD.keys().next().value)},()=>{HELD.delete(k)}));}return Promise.resolve(HELD.get(k))}
 const line=p=>JSON.stringify([p.seq,T().heldSteps(p.seq,p.nst),p.chops,skKey(),p.cmode||'',vcTuneOn(p)]);
 // written into the part; only: a Set of chops, whose words alone take new ones
 function write(id,p,only){if(!p._vm)return;if(!vcTuneOn(p)||p.cmode==='sung'){delete p.wnote;return}
  const w=T().wordNotes({seq:p.seq,nst:p.nst,res:resOf(p),dur:lens(p),sung:sung(p),under:known(id)||[],key:skKey()}),was=only&&vcByStep(p,'wnote',0,127)||null;
  p.wnote=only?w.map((x,s)=>only.has(p.seq[s])?x:was?was[s]:null):w;if(!p.wnote.some(x=>x!=null))delete p.wnote;else p.seq.forEach((j,s)=>{if(p.wnote&&p.wnote[s]!=null){const n=vcNote(p,j,null,0,p.wnote[s]);if(n.tgt!=null)vcBake(p,j,n.tgt,p.formant==='keep'?'keep':'move')}})}   // (sung on them ahead of time)
 function choose(id,p,only){write(id,p,only);if(!p._vm||known(id))return Promise.resolve();const was=line(p);
  return ask(id).then(()=>{if(MX.slots[id]!==p||!p.words||line(p)!==was||!known(id))return;const had=JSON.stringify(p.wnote);save();UN.t=performance.now();write(id,p,only);if(JSON.stringify(p.wnote)!==had)skChanged(id)})}
 // the menu's: against the tracks as they are now
 async function again(id){const p=MX.slots[id],had=JSON.stringify(p.wnote),was=line(p);await ask(id);if(MX.slots[id]!==p||line(p)!==was)return;if(!known(id)){toast('The other tracks could not be read. Try again in a moment.');return}
  UN.t=0;write(id,p);if(JSON.stringify(p.wnote)===had){toast('Its notes fit the other tracks already.');return}skChanged(id);UN.t=0}
 // ---------- a line of words for a seed (Generate, the density: mx-generate.js own); false: not a chopper of words
 function make(p,seed){const C=vcChops(p);if(!p.words)return false;if(!p._vm||!C.length||!window.STEPGEN)return true;
  // (each word once, whatever keys it is on: the line is of different words)
  const one=C.map((c,j)=>j).filter(j=>C.findIndex(c=>c[0]===C[j][0]&&c[1]===C[j][1])===j),L=lens(p),r=window.STEPGEN.words({lens:one.map(j=>L[j]),steps:(p.n||1)*resOf(p),res:resOf(p),density:skDens(p.density),run:skRun(p.run),seed});Object.assign(p,{rseed:seed,seq:r.seq.map(j=>j<0?j:one[j]),nst:r.nst,wvel:r.wvel});delete p.acc;MX.skSel=null;choose(idOf(p),p);return true}
 // a part becomes one of words: each note is chosen in the key, so a song's shift on top would be wrong
 function turn(p){Object.assign(p,{words:1,density:START.density,run:START.run.slice()});if(p.cmode!=='sung')(p.loops||[]).forEach(l=>{delete l.semis})}
 // what Explore's ideas need to know of it
 const ideas=(id,p)=>p&&p.words&&p._vm?{lens:lens(p),sung:sung(p),under:known(id)||[],key:skKey()}:{};
 return {NEW,START,hit,vel,note,choose,again,make,turn,ideas,known,ask};
};
