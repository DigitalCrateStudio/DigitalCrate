// DigitalCrate — the Mashup's one Generate: a new pattern for any pattern kind, its density and its run, on one step
// generator (static/stepgen.js, window.STEPGEN). A part of the Mashup in a file of its own (docs/plans/component-library.md,
// phase 4 step 3): studio.js calls MASHUP.generate(hooks) before the rack and gets back GEN. Each kind gives its options
// once, where its own code is (GEN.kind): the drum rack in mx-rack.js; the Step Slicer, the Vocal Chopper and the
// one-shot (one-shot, vox and pad) in studio.js. A kind is PAT's (PAT.kind: 'rack', 'slice', 'chop', 'shot').
//
// A kind's options, each a function of the part p (those marked * may be left out):
//   voices(p)          how many voices the pattern hops between (pads, layers, chops)
//   steps(p), res(p)   the cycle's steps, and steps a bar
//   run(p), dens(p)    [shortest, longest] steps a run holds one voice; the share of the cycle that plays (0..1)
//   ok(p)              (j, s) -> whether voice j sounds at step s
//   onsets(p)          per voice, true at a step where its sound starts there (its pattern leans to them), or null
//   ready(p)           whether there is a pattern to make (else there is none: alone, thin or the kind's put decide)
//   shape(p, pat)*     the generator's pattern made the kind's own (a one-shot's: a hit where the voice changes)
//   fill(p)*           the voices the density may fill rests with past the pattern's own steps (default: voices)
//   thin(p, seq, d)*   the density on a sequence without a pattern (none: the sequence is left as it is)
//   alone(p, seed)*    a press's sequence without a pattern (none: put is given null)
//   after(p, seq)*     a press's sequence made right (the chopper's: never empty)
//   can(p)*            whether a press does anything (the rack: only with pads)
//   read(p) -> seq     the pattern as a voice a step (-1: a rest); write(p, seq): a sequence written back (the density)
//   put(p, seq, seed)  a press's sequence written, with its seed (null: no pattern could be made)
//   feel(p, seed)*     the press's feel (a slicer's and chopper's accents)
//   done(id, what)     kept as an edit ('press', 'density'): the kind's redraw, undo step and selection
// A press: a new seed (1 + Math.random's draw), the sequence (the pattern at the density), put, feel, done. The density:
// the part's sequence nested again along the pattern of its last press (p.rseed), so down then up gives the same steps;
// without a press yet, a kind with thin thins, the others only keep the setting for the next press.
(window.MASHUP=window.MASHUP||{}).generate=function({MX,PAT,skDens}){
 const K={},opt=p=>p&&K[PAT.kind(p)]||null;
 function kind(name,o){K[name]=o}
 // the pattern for a seed (STEPGEN.pattern: {lay, rank, order, seed}); null while stepgen.js is not in, or none can be made
 function pattern(p,seed){const o=opt(p),G=window.STEPGEN;if(!o||!G||!o.ready(p))return null;
  const pat=G.pattern({voices:o.voices(p),steps:o.steps(p),res:o.res(p),run:o.run(p),seed,ok:o.ok(p),onsets:o.onsets(p)});return o.shape?o.shape(p,pat):pat}
 // the density on a sequence and its pattern (STEPGEN.nest: nested; steps changed by hand stay where they can)
 function nest(p,seq,pat,dens){const o=opt(p),G=window.STEPGEN,d=skDens(dens);
  return pat&&G?G.nest(seq,pat,d,o.ok(p),o.fill?o.fill(p):o.voices(p)):o.thin?o.thin(p,seq,d):seq}
 // a press's sequence for a seed: its pattern at the density (null: none, and the kind has nothing else)
 function fresh(p,seed){const o=opt(p);if(!o)return null;const pat=pattern(p,seed);
  const out=pat?nest(p,new Array(o.steps(p)).fill(-1),pat,o.dens(p)):o.alone?o.alone(p,seed):null;return out&&o.after?o.after(p,out):out}
 // a press's change to the part, not yet kept (a chopper's new chops run it inside their own step): false when none
 function make(p){const o=opt(p);if(!o||o.can&&!o.can(p))return false;const seed=1+Math.floor(Math.random()*2147483646);o.put(p,fresh(p,seed),seed);if(o.feel)o.feel(p,seed);return true}
 // the Generate button
 function press(id){const p=MX.slots[id];if(make(p))opt(p).done(id,'press')}
 // the density moved (d: 0..1)
 function density(id,d){const p=MX.slots[id],o=opt(p);if(!o)return;p.density=d;const pat=p.rseed?pattern(p,p.rseed):null;
  if(pat||o.thin)o.write(p,nest(p,o.read(p),pat,o.dens(p)));o.done(id,'density')}
 // Explore works from the serialized original on every draw. Rank the complete
 // suggestion before applying amount so a smaller draw always takes a prefix.
 function propose(input,{intent,seed=1,amount=1,range,pins=[],version=1}={}){
  const part=input==null?input:JSON.parse(JSON.stringify(input)),added=[],removed=[];
  const result=reason=>({part,added,removed,reason}),G=window.STEPGEN;
  if(version!==1||!G||!['develop','simplify'].includes(intent))return result('Unsupported rhythm proposal.');
  if(part?.lock)return result('Unlock the track to explore its rhythm.');
  if(!part?.sample||!Array.isArray(part.steps)||!part.steps.length)return result('Choose a sample and place a hit first.');
  const cyc=16*(part.n??1),steps=part.steps,hits=new Set(steps);
  if(!Number.isSafeInteger(cyc)||cyc<1||hits.size!==steps.length||steps.some(s=>!Number.isInteger(s)||s<0||s>=cyc))
   return result('Check the pattern length and hit positions.');
  if(range!=null&&!Array.isArray(range))return result('Select a valid step range.');
  const [lo,hi]=range??[0,cyc];
  if(!Number.isInteger(lo)||!Number.isInteger(hi)||lo<0||hi>cyc||lo>=hi)return result('Select a valid step range.');
  if(!Number.isFinite(amount)||amount<=0)return result('Original rhythm at zero amount.');
  const keep=new Set(pins||[]),first=new Set(),count=new Array(16).fill(0);
  const a=Math.min(100,Math.max(0,part.accAmt??50))/100,soft=Math.round((100-60*a)/(100+27*a)*100)/100;
  for(const [start,end] of part.pr||[]){
   for(const edge of [start,end]){keep.add(Math.floor(edge)%cyc);keep.add(Math.ceil(edge)%cyc)}
  }
  for(const s of [...steps].sort((a,b)=>a-b)){
   count[s%16]++;
   const bar=Math.floor(s/16);
   if(!first.has(bar)||s%4===0)keep.add(s);
   first.add(bar);
  }
  const develop=intent==='develop',rnd=G.rng(seed),ranked=[];
  for(let s=lo;s<hi;s++){
   if(hits.has(s)===develop||keep.has(s)||part.handVel?.[s]!=null||part.gate?.[s]!=null||part.shotCond?.[s])continue;
   const v=part.vel?.[s];
   if(v!=null&&(develop||!part.rseed||v!==soft))continue;
   const phase=s%16,recurs=count[phase]>0,near=hits.has((s+cyc-1)%cyc)||hits.has((s+1)%cyc);
   // Answer the motif toward the phrase ending. Thin quieter pickups before
   // removing strong subdivisions, keeping recurring offbeats as anchors.
   if(!develop&&count[phase]>1&&s%2===0)continue;
   const score=develop
    ? (recurs?1:0)+(s>=hi-4?1:0)+(s%2===0?0.4:0)-(near?0.8:0)
    : (v<1?1:0)+(s%2?0.6:0)+(near?0.5:0)-(count[phase]>1?0.5:0);
   ranked.push({s,score:score+rnd()});
  }
  ranked.sort((a,b)=>b.score-a.score||a.s-b.s);
  const candidates=[],occupied=new Set(hits);
  const limit=develop?Math.min(Math.ceil((hi-lo)/8),Math.ceil(hits.size/2)):Math.floor(hits.size/2);
  for(const {s} of ranked){
   if(candidates.length>=limit)break;
   if(develop){
    if(occupied.has((s+cyc-1)%cyc)&&occupied.has((s+1)%cyc))continue;
    occupied.add(s);
   }
   candidates.push(s);
  }
  if(!candidates.length)return result(develop?'No open space for an answer.':'No weaker hits to remove safely.');
  const changes=candidates.slice(0,Math.round(Math.min(1,amount)*candidates.length));
  if(!changes.length)return result('Raise the amount to hear a change.');
  for(const s of changes){
   if(develop){hits.add(s);added.push(s);if(soft<1){part.vel=part.vel||{};part.vel[s]=soft}}
   else{hits.delete(s);removed.push(s);if(part.vel)delete part.vel[s]}
  }
  part.steps=[...hits].sort((a,b)=>a-b);
  return result(develop?'Added an answer between existing hits.':'Left more space while keeping the pulse.');
 }
 const GEN={kind,pattern,nest,fresh,make,press,density,propose};
 return {GEN};
};
