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
//   own(p, seed)*      a pattern the kind makes itself, written into the part (a chopper's of whole words): true when it did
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
 function make(p){const o=opt(p);if(!o||o.can&&!o.can(p))return false;const seed=1+Math.floor(Math.random()*2147483646);if(o.own&&o.own(p,seed))return true;o.put(p,fresh(p,seed),seed);if(o.feel)o.feel(p,seed);return true}
 // the Generate button
 function press(id){const p=MX.slots[id];if(make(p))opt(p).done(id,'press')}
 // the density moved (d: 0..1)
 function density(id,d){const p=MX.slots[id],o=opt(p);if(!o)return;p.density=d;if(o.own&&o.own(p,p.rseed||1)){o.done(id,'density');return}const pat=p.rseed?pattern(p,p.rseed):null;
  if(pat||o.thin)o.write(p,nest(p,o.read(p),pat,o.dens(p)));o.done(id,'density')}
 const GEN={kind,pattern,nest,fresh,make,press,density};
 return {GEN};
};
