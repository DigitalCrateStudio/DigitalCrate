// Explore's ideas: a pattern in, up to three others out, each one musical move with a name and what to listen for (docs/plans/04-experimentation.md).
// A part of the Mashup in a file of its own: studio.js calls MASHUP.ideas() and gets back IDEAS. No page and no audio: a serialized part and a
// seed in. Its draw is stepgen.js's (window.STEPGEN).
//
// IDEAS.ideas(part, {seed, bpm, range, pins, avoid, busy, sounds, voices, rings, loud, lens, sung, under, key}) -> {ideas: [{id, move, name, say, part, changed, differs, hand}], why, short}
//   seed: the same seed gives the same ideas; "more" is the next one. avoid: parts shown already: nothing like them comes back
//   bpm: the mixer's (how long a sound rings in steps); range: [from, to) in steps, else all of it
//   pins: steps that stay as they are, lit or not (s, or 'lane:s' for one pad)
//   busy: how much the other tracks sing or play at each step of the cycle (0..1): an answer goes where they leave room
//   voices: when the mix's voices sing: [{beats, phrases: [[start, end]], loud}], each over its own loop, in beats, loud in dB as it is heard (the
//     server's, mix/voice.py, and its track's level); rings, loud: how many seconds this part's sound is heard, and how loud it is
//   sounds: a slicer's: per layer, true at a step where it sounds (its chop there isn't empty)
//   lens, sung, under, key: a Vocal Chopper's (one with whole words): each word's length in steps, the note it was sung on (MIDI or null), what the other tracks
//     hold in each beat ([[12 weights]]), the mixer's key
//   chops: Sample Chops' (what is known of its chops: see SCHOP)
//   changed: [{s, lane, what: 'in' | 'out' | 'level' | 'length' | 'note'}], counted on the idea's own steps ({what: 'every'}: the part's every)
//   hand: a kit's: how it is played, in words. differs: how far from the original, by ear
//   why: in plain words, when there are fewer than three; short: {move: why it was left out}
// IDEAS.hear(part, {bpm}) -> what a pattern sounds like; IDEAS.apart(a, b) -> how far two of those are apart, 0 to 1
//
// An idea is at least FAR from the original and from every other one shown, by ear. Develop and Simplify, which were hard to tell apart, are
// mostly 0.1 to 0.33 on a busy pattern. (A kit's floor is lower: more goes on while one part of it changes; one hit gone or moved is 0.2 at
// most there, against 0.33.) What is yours stays: a locked track, a muted pad, pinned steps, strengths set by hand, gates, rules, and hits in a
// pitch area; the first hit of the cycle too, and a kit's backbeat and first kick unless the idea says it moves them. A pattern too short to
// have a shape comes back longer, said over before it changes, where its kind can be (LONGEST).
//
// What was liked by ear: space, the same thing said again, longer pieces. Left out since: a run of 16ths at the end (a kit, a slicer: stilted),
// another slicer layer for half a bar (off kilter), a stutter before a hit (stiff), a hit said again right after it (not noticed), half-time (stilted). A Vocal Chopper has ideas once its chops are whole words (p.words).
(window.MASHUP=window.MASHUP||{}).ideas=function(){
  'use strict';
  const FAR = { shot: 0.4, slice: 0.4, chop: 0.4, schop: 0.3, rack: 0.3 }, LONGEST = { shot: 16, rack: 4, slice: 0, chop: 8, schop: 8 }, BACK = ['snare', 'clap'], HATS = ['hat', 'shaker'], SOFT = 0.5, UNDER = 3;   // (UNDER: dB an answer is under the voice)
  const clone = x => JSON.parse(JSON.stringify(x)), range = n => Array.from({ length: n }, (_, i) => i);
  const has = o => o && Object.keys(o).length > 0;

  // ------------------------------------------------------------------ a part as hits, and back
  // a hit: {s, lane, v, len (a slicer's piece), gate, set (its strength is yours)}; fixed(lane, s): not to be touched
  function read(p, o) {
    const kind = kindOf(p), n = kind === 'schop' ? laneBars(p) : Math.max(1, p.n | 0 || 1), R = kind === 'slice' || kind === 'chop' ? p.res || 16 : 16, cyc = n * R, held = new Set((o.pins || []).map(String));
    const P = { kind, n, R, cyc, part: p, lanes: 1, hits: [], held };
    if (kind === 'shot') {
      P.ring = ring(p, o.bpm); P.hold = !!p.hold; P.long = P.hold || P.ring >= 24;
      (p.steps || []).slice().sort((a, b) => a - b).forEach(s => P.hits.push({ s, lane: 0, v: (p.vel || {})[s] ?? 1, gate: (p.gate || {})[s] }));
      const inArea = s => (p.pr || []).some(([a, b]) => s >= Math.floor(a) && s < Math.ceil(b));
      P.hits.forEach(h => { if ((p.handVel || {})[h.s] != null || h.gate != null || (p.shotCond || [])[h.s] || inArea(h.s) || h.v < 1 && !p.rseed) held.add(String(h.s)); });
      // (a line drawn with pitch areas: a hit copied elsewhere has to come out on its own note)
      P.note = s => { const a = (p.pr || []).find(([a, b]) => s % cyc >= a && s % cyc < b); return a ? a[2] : 0; };
    } else if (kind === 'rack') {
      P.lanes = p.pads.length; P.kinds = p.pads.map(x => x.kind);
      p.pads.forEach((x, j) => (x.steps || []).forEach(s => { P.hits.push({ s, lane: j, v: (x.vel || {})[s] ?? 1, set: (x.vel || {})[s] != null }); if (x.mute || (x.pins || {})[s] || (x.cond || [])[s] || (x.flam || []).includes(s)) held.add(j + ':' + s); }));
      P.off = p.pads.map(x => !!x.mute || x.sample == null);
    } else if (kind === 'schop') {
      P.lanes = 16; P.chops = o.chops; laneNotes(p).forEach(h => { P.hits.push(h); if (h.cond) held.add(String(h.s)); });
    } else {
      P.lanes = kind === 'chop' ? (p.chops || []).length : p.loops.length; P.lens = o.lens || []; P.sung = o.sung || []; P.under = o.under || []; P.key = o.key;
      notes(p).forEach(h => { P.hits.push({ ...h, v: 1, ...(kind === 'chop' ? { note: (p.wnote || [])[h.s] ?? null, vel: (p.wvel || [])[h.s] ?? null } : {}) }); range(h.len).forEach(i => { if ((p.cond || [])[h.s + i]) held.add(String(h.s + i)); }); });
    }
    P.voices = (o.voices || []).filter(v => v && v.beats > 0 && (v.phrases || []).length); P.rings = o.rings ? o.rings * (o.bpm || 100) / 15 : P.ring; P.loud = o.loud;
    const [lo, hi] = o.range || [0, cyc];
    P.fixed = (lane, s) => { const q = s % cyc; return q < lo || q >= hi || held.has(String(q)) || held.has(lane + ':' + q) || !!(P.off && P.off[lane]); };
    P.stay = h => range(h.len || 1).some(i => P.fixed(h.lane, h.s + i));
    // (longer: only whole, never a part that already waits its turn, or one with something drawn along its length)
    const drawn = has(p.pitch) || has(p.wauto) || Array.isArray(p.glen) || (p.pr || []).length;
    P.most = o.range && (o.range[0] > 0 || o.range[1] < cyc) || drawn || (p.every || 1) > 1 ? n : Math.max(n, LONGEST[kind]);
    return P;
  }
  const over = (h, s) => s >= h.s && s < h.s + (h.len || 1);

  // the hits written into a copy of the part, n bars long
  function write(P, hits, n) {
    const p = clone(P.part), k = n / P.n, cyc = P.cyc, many = a => Array.isArray(a) ? [].concat(...range(k).map(() => range(cyc).map(i => a[i] ?? null))) : a;
    const sort = a => [...new Set(a)].sort((x, y) => x - y), again = o => { const out = {}; range(k).forEach(q => Object.keys(o || {}).forEach(s => { if (+s < cyc) out[+s + q * cyc] = o[s]; })); return out; };
    p.n = n;
    const keep = (was, on, out) => { const o = again(was); Object.keys(o).forEach(s => { if (!on.has(+s)) delete o[s]; }); Object.assign(o, out); return o; };
    if (P.kind === 'shot') {
      const on = new Set(hits.map(h => h.s)), vel = {}, gate = {};
      hits.forEach(h => { if (h.v < 1) vel[h.s] = +h.v.toFixed(2); if (h.gate != null) gate[h.s] = h.gate; });
      p.steps = sort([...on]);
      if (has(vel)) p.vel = vel; else delete p.vel;
      if (has(gate)) p.gate = gate; else if (has(p.gate)) p.gate = {};
      if (p.handVel) p.handVel = keep(p.handVel, on, {});
      if (p.shotCond && k > 1) p.shotCond = many(p.shotCond);
      if (Array.isArray(p.fit) && k > 1) p.fit = [].concat(...range(k).map(() => P.part.fit));
    } else if (P.kind === 'rack') {
      p.pads.forEach((x, j) => {
        const mine = hits.filter(h => h.lane === j), on = new Set(mine.map(h => h.s)), vel = {}; mine.forEach(h => { if (h.v < 1) vel[h.s] = +h.v.toFixed(2); });
        x.steps = sort([...on]); if (has(vel) || x.vel) x.vel = vel;
        if (x.flam) { x.flam = Object.keys(again(Object.fromEntries(x.flam.map(s => [s, 1])))).map(Number).filter(s => on.has(s)).sort((a, b) => a - b); if (!x.flam.length) delete x.flam; }
        if (x.pins) { x.pins = keep(x.pins, on, {}); if (!has(x.pins)) delete x.pins; }
        if (x.cond && k > 1) x.cond = many(x.cond);
      });
    } else if (P.kind === 'schop') {
      p.taps = [...hits.slice().sort((a, b) => a.s - b.s).map(h => ({ s: h.s, j: h.lane, len: h.len, ...(h.note ? { d: h.note } : {}), ...(h.v < 1 ? { v: Math.max(1, Math.round(h.v * 127)) } : {}), ...(h.cond ? { c: clone(h.cond) } : {}) })), ...(p.taps || []).filter(t => t && t.s >= n * 16)];
    } else {
      const N = n * P.R, seq = new Array(N).fill(-1); hits.forEach(h => range(h.len).forEach(i => { if (h.s + i < N) seq[h.s + i] = h.lane; }));
      p.seq = seq; if (Array.isArray(p.acc)) p.acc = p.acc.map((a, s) => seq[s] === P.part.seq[s] ? a : 0);
      if (P.kind === 'chop') {
        const by = f => { const a = new Array(N).fill(null); hits.forEach(h => { if (h.s < N && h[f] != null) a[h.s] = Math.round(h[f]); }); return a; };
        p.nst = new Array(N).fill(0); hits.forEach(h => { if (h.s < N) p.nst[h.s] = 1; }); p.wnote = by('note'); p.wvel = by('vel'); delete p.acc; if (k > 1 && Array.isArray(p.cond)) p.cond = many(p.cond);
        ['wnote', 'wvel'].forEach(f => { if (!p[f].some(x => x != null)) delete p[f]; });
      }
    }
    return p;
  }

  // ------------------------------------------------------------------ what a move works with
  // a sketch: the hits, said over until they are n bars, to be changed; what is fixed can't be (add and drop refuse)
  function sketch(P, n, rnd, busy) {
    const R = P.R, hits = []; range(n / P.n).forEach(k => P.hits.forEach(h => hits.push({ ...h, s: h.s + k * P.cyc })));
    const S = { P, n, R, end: n * R, hits, rnd };
    S.free = (lane, s) => !P.fixed(lane, s);
    S.at = (s, lane) => S.hits.find(h => over(h, s) && (lane == null || h.lane === lane));
    S.drop = f => { S.hits = S.hits.filter(h => !(f(h) && !P.stay(h) && !S.keep(h))); };
    S.first = Math.min(...hits.map(h => h.s)); S.keep = h => h.s === S.first;
    S.add = (s, o, from) => {   // from: the step of the hit it copies
      if (from != null && P.note(s) !== P.note(from)) return false;
      const h = { s, lane: 0, v: 1, ...(P.kind === 'slice' || P.kind === 'chop' ? { len: 1 } : {}), ...o }, L = h.len || 1;
      if (s < 0 || s + L > S.end || range(L).some(i => !S.free(h.lane, s + i) || (P.kind === 'rack' ? S.at(s + i, h.lane) : S.at(s + i)))) return false;
      S.hits.push(h); return true;
    };
    S.bar = b => S.hits.filter(h => h.s >= b * R && h.s < (b + 1) * R).sort((x, y) => x.s - y.s);
    S.room = (s, len) => { let m = 0; for (let i = 0; i < len; i++) m += (busy || [])[(s + i) % ((busy || []).length || 1)] || 0; return 1 - m / Math.max(1, len); };
    return S;
  }
  // the best few of what could be, one of them by the seed (a better one likelier)
  const pick = (rnd, list, score) => { const a = list.map(x => [score(x), x]).filter(x => x[0] > 0).sort((x, y) => y[0] - x[0]).slice(0, 4); if (!a.length) return null; return a[Math.max(0, window.STEPGEN.pickW(a.map((x, i) => x[0] * Math.pow(0.7, i)), rnd()))][1]; };
  const one = (rnd, a) => a[Math.floor(rnd() * a.length)];
  // so many bars, or as near as the part can be brought by saying it again
  const bars = (P, want) => { let n = P.n; while (n < want && n * 2 <= P.most) n *= 2; return n; };

  // ------------------------------------------------------------------ the moves
  // each: {name, can(P) -> why not (nothing: it can), make(S) -> what to listen for, or nothing when it came to nothing, bars: how many it wants}
  const spread = P => P.hits.length / P.n;     // hits a bar
  const nth = b => ['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth'][b] || (b + 1) + 'th';
  // The voices' pauses in n bars: [{from, to}] in steps, from where the last of them stops to where the first comes back, a beat and a half at least
  const PAUSE = 6, CLEAR = 1;
  function pauses(voices, n) {
    const end = n * 16, on = []; voices.forEach(v => { for (let k = 0; k * v.beats < n * 4; k++) v.phrases.forEach(([a, b]) => on.push([(a + k * v.beats) * 4, (b + k * v.beats) * 4])); });
    const all = [...on.map(([a, b]) => [a - end, b - end]), ...on, ...on.map(([a, b]) => [a + end, b + end])].sort((x, y) => x[0] - y[0]), out = []; let stop = -Infinity;
    all.forEach(([a, b]) => { if (a - stop >= PAUSE && stop >= 0 && stop < end) out.push({ from: stop, to: a }); stop = Math.max(stop, b); });
    return out;
  }
  const loops = v => Math.round(v.beats / 4), fits = P => [1, 2, 4, 8, 16].filter(n => n % P.n === 0 && P.voices.every(v => n % loops(v) === 0) && (n === P.n || n <= P.most))[0];
  const SHOT = {
    behind: {   // (heard: on the beat or half between it was the more natural pattern of two mixes; a 16th beside it, "off kilter" in another)
      name: 'Right behind the voice', bars: P => { let n = fits(P); while (n < 8 && n * 2 <= P.most && pauses(P.voices, n).length < 3) n *= 2; return n; },
      can: P => P.part.cat === 'Percussion' ? 'a drum does not answer a voice' : !P.voices.length ? 'no voice sings in the mix' : (P.part.every || 1) > 1 ? 'it waits its turn already' : P.part.stem === 'pad' ? 'a pad has no edge to answer with' : P.hold ? 'a held sound would run into the next phrase'
        : P.voices.some(v => Math.abs(v.beats - 4 * loops(v)) > 0.05) || !fits(P) ? 'the voice goes round in another length' : !pauses(P.voices, fits(P)).length ? 'the voice never stops long enough' : null,
      make(S) {
        const { P, R } = S, hit = P.rings < 1.5, open = pauses(P.voices, S.n), spots = [];
        open.forEach(x => {   // (over before the voice is back, and before the bar line it comes back round)
          const line = Math.floor(x.to / R) * R, to = x.to - line <= 4 && line > x.from + PAUSE ? line : x.to - CLEAR, lo = Math.ceil(x.from + CLEAR);
          const g = [1, 0.5, 0.25].find(q => Math.max(1, P.rings * q) <= (to - lo) * 0.7); if (!g) return; const len = Math.max(1, P.rings * g);
          const at = range(Math.min(8, Math.floor(to - len) - lo + 1)).map(i => lo + i).filter(s => s % (hit ? 4 : 2) === 0 && !P.note(s % S.end) && S.free(0, s % S.end)); if (at.length) spots.push({ at, to, len, gate: g });
        });
        if (!spots.length) return null;
        const most = spots.length < 2 ? 1 : Math.min(spots.length - 1, Math.max(1, Math.round(spots.length * (0.45 + 0.3 * S.rnd())))), use = spots.map(x => [S.rnd() * Math.min(4, x.at.length), x]).sort((a, b) => b[0] - a[0]).slice(0, most).map(x => x[1]), was = [];
        const v = P.loud == null || !P.voices.some(x => x.loud != null) ? 0.75 : Math.max(0.35, Math.min(1, Math.pow(10, (Math.max(...P.voices.map(x => x.loud ?? -99)) - UNDER - P.loud) / 20)));
        S.hits = S.hits.filter(h => P.stay(h)); const bars_ = new Set();
        use.sort((a, b) => a.at[0] - b.at[0]).forEach(x => {
          const s = pick(S.rnd, x.at, q => (q % 4 === 0 ? 1.5 : 1) * (was.includes(q % R) ? 1.6 : 1) * Math.pow(0.86, q - x.at[0])); if (s == null || !S.add(s % S.end, { v, ...(x.gate < 1 ? { gate: x.gate } : {}) })) return;
          was.push(s % R); bars_.add(Math.floor(s % S.end / R) + 1); const d = (hit ? [4] : [4, 6]).find(q => q >= x.len * 0.75 && s + q + x.len <= x.to); if (d && S.rnd() < 0.5) S.add((s + d) % S.end, { v: v * 0.85, ...(x.gate < 1 ? { gate: x.gate } : {}) });
        });
        const b = [...bars_].sort((x, y) => x - y), left = spots.length - b.length; if (!b.length) return null;
        return `When the voice stops in bar${b.length > 1 ? 's' : ''} ${b.length > 1 ? b.slice(0, -1).join(', ') + ' and ' : ''}${b[b.length - 1]}, it answers, a little under it.` + (left > 0 ? ' Another pause it leaves alone.' : '');
      } },
    answer: {
      name: 'An answer', bars: P => spread(P) >= 1 ? 4 : 2,
      can: P => P.hold && P.n < 2 ? 'a held sound of one bar has no room for a second' : null,
      make(S) {
        const { P, R } = S, a = S.hits.slice().sort((x, y) => x.s - y.s), f = a[0].s, thick = spread(P) >= 1.5;
        if (thick) {   // (the last bar gives up its own to the head of the first, late and softer)
          const w = S.n < 4 ? S.n : 4, head = a.filter(h => h.s < f + R / 2).slice(0, 3).map(h => h.s - f), late = one(S.rnd, [6, 7, 8]); let k = 0; if (w < 2) return null;
          for (let b = w - 1; b < S.n; b += w) { S.drop(h => h.s >= b * R && h.s < b * R + R); k += head.filter(d => S.add(b * R + late + d, { v: SOFT }, f + d)).length; }
          return k ? `Every ${nth(w - 1)} bar falls quiet, then the opening comes back late and softer.` : null;
        }
        const L = Math.min(P.ring, R * 2), rest = s => { const q = a.map(h => h.s), pv = Math.max(...q.map(x => x <= s ? x : x - S.end)), nx = Math.min(...q.map(x => x > s ? x : x + S.end)); return [s - pv, nx - s]; };
        const spots = range(S.end / 2).map(i => i * 2).filter(s => { const [u, d] = rest(s); return s > f && P.note(s) === P.note(f) && u >= (P.long ? R : 4) && d >= (P.long ? R / 2 : 4); });
        const s = pick(S.rnd, spots, s => { const [u, d] = rest(s), rel = (s - f + S.end) % R; return (0.3 + S.room(s, 8)) * Math.min(1, u / L) * Math.min(1, d / L) * (P.long ? rel % 8 === 0 ? rel ? 1 : 0.4 : 0.1 : { 0: 0.15, 6: 1, 10: 0.9, 8: 0.6, 4: 0.5, 14: 0.6, 12: 0.5 }[rel] || 0.2) * (s >= S.end / 2 ? 1 : 0.35); });
        if (s == null || !S.add(s, { v: P.long ? 0.7 : 0.55 }, f)) return null;
        return `The same sound comes back softer in bar ${Math.floor(s / R) + 1}, where there was nothing.`;
      } },
    room: {
      name: 'More room', bars: () => 2,
      can: P => P.hits.length < 2 ? 'one hit is as few as there can be' : spread(P) < 1 ? 'there is a lot of room in it already' : null,
      make(S) {
        const w = S.n >= 8 && spread(S.P) < 2 ? 2 : 1, was = S.hits.length; S.drop(h => Math.floor(h.s / S.R / w) % 2 === 1);
        return S.hits.length < was ? `It plays ${w === 1 ? 'a bar' : 'two bars'} as it was, then leaves ${w === 1 ? 'a bar' : 'two'} empty.` : null;
      } },
    half: {   // (A to B: the shape least like its own)
      name: 'A second half', bars: () => 2,
      can: P => P.long ? 'the sound rings too long for a quick pattern' : P.hits.some(h => P.stay(h)) ? 'hits you set would get in its way' : spread(P) < 1.5 ? 'there are too few hits to have a pulse of their own' : null,
      make(S) {
        const { R } = S, on = range(R).map(i => S.hits.filter(h => h.s % R === i).length / S.n);
        const T = pick(S.rnd, [[[0, 3, 6, 9, 12, 14], 'counts in threes across the beat'], [[0, 3, 6, 10, 12], 'counts in threes across the beat'], [[0, 4, 8, 12, 14], 'falls straight on the beat'], [[2, 6, 10, 14], 'sits between the beats'], [[2, 6, 10, 13, 14], 'sits between the beats']], ([t]) => 1.05 - t.reduce((m, d) => m + on[d], 0) / t.length);
        let k = 0; range(S.n).slice(S.n / 2).forEach(b => { if (!S.bar(b).length) return; S.drop(h => Math.floor(h.s / R) === b); T[0].forEach((d, i) => { if (S.add(b * R + d, { v: i % 2 && T[0].length > 4 ? 0.7 : 1 })) k++; }); });
        return k > 3 ? `The second half ${T[1]}, then it falls back in at the start.` : null;
      } },
    cut: {
      name: 'Cut up at the end', bars: () => 2,
      can: P => P.hold ? null : 'only for a held sound',
      make(S) {
        const from = S.end - S.R, t = one(S.rnd, [[0, 6, 12], [0, 3, 6, 10], [4, 8, 12, 14], [8, 11, 14]]); const last = Math.max(...S.hits.map(h => h.s).filter(s => s <= from + t[0]), S.first); let k = 0;
        t.forEach(d => { if (S.add(from + d, { v: 0.85 }, last)) k++; });
        return k > 2 ? 'In the last bar it starts over in short pieces, off the beat, then rings again.' : null;
      } },
    breathe: {
      name: 'Breathes', bars: () => 2,
      can: P => P.hold ? 'a held sound plays until its next hit' : P.ring < 24 ? 'only for a long sound' : P.hits.every(h => P.stay(h)) ? 'you set how long each hit rings' : null,
      make(S) {
        const gap = S.end / S.hits.length * 0.75, G_ = [0.5, 0.25].find(g => S.P.ring * g <= gap); let k = 0; if (!G_) return null; S.hits.forEach(h => { if (h.gate == null && !S.P.fixed(0, h.s)) { h.gate = G_; k++; } });
        return k ? `It stops after ${G_ === 0.5 ? 'half' : 'a quarter'} of its length, so there is silence before the next one.` : null;
      } },
    rest: {   // (a setting of the track, not its steps: every)
      name: 'Every second time', bars: () => 1,
      can: P => (P.part.every || 1) > 1 ? 'it waits its turn already' : P.n > 4 ? 'its pattern is so long that you would wait for it' : spread(P) > 1 ? 'there is a better way to thin a busy pattern' : has(P.part.shotCond) || P.most === P.n && P.held.size ? 'its hits have rules of their own' : null,
      make(S) { S.every = 2; return `It plays one time round and leaves the next out: ${S.n === 1 ? 'a bar' : S.n + ' bars'} with it, ${S.n === 1 ? 'a bar' : S.n + ' bars'} without.`; } } };

  // ---- a kit is played by a hand: how hard each hit is struck, by its drum and its place in the bar. Every hit an idea adds, and every hit
  // whose strength was never set (it has none of its own: full); one that has keeps it. The loose timing is the rack's own humanize
  const LOOSE = 0.35;
  function played(S) {
    const { P, rnd } = S;
    S.hits.forEach(h => {
      if (h.set || P.stay(h)) return;
      const q = h.s % 16, k = P.kinds[h.lane], on = q % 4 === 0, eighth = q % 2 === 0, bar = Math.floor(h.s / 16), hat = HATS.includes(k);
      const v = h.low ? 0.28 : k === 'kick' ? q === 0 ? 1 : on ? 0.92 : eighth ? 0.82 : 0.66 : BACK.includes(k) ? on ? 0.97 : eighth ? 0.75 : 0.6
        : hat ? (on ? 0.8 : eighth ? 0.56 : 0.38) + (q >= 12 ? 0.06 : 0) : q === 0 ? 0.95 : on ? 0.85 : 0.65;
      h.v = +Math.max(0.2, Math.min(1, v * (1 + (rnd() - 0.5) * (hat || h.low ? 0.22 : 0.08)) * (bar % 2 && !on ? 0.94 : 1))).toFixed(2);
    });
  }

  const lanesOf = (P, kinds) => range(P.lanes).filter(j => !P.off[j] && kinds.includes(P.kinds[j]) && P.hits.some(h => h.lane === j));
  const RACK = {
    kick: {
      name: 'The kick answers', bars: () => 2,
      can: P => lanesOf(P, ['kick']).length ? null : 'there is no kick playing',
      make(S) {
        const j = lanesOf(S.P, ['kick'])[0], on = new Set(S.hits.filter(h => S.P.kinds[h.lane] === 'kick').map(h => h.s % 16)), T = pick(S.rnd, [[3, 6, 10], [6, 7, 10], [7, 10, 13], [3, 10, 11], [6, 11, 14], [3, 7, 14]], t => 1 + 3 * t.filter(d => !on.has(d)).length); let k = 0;
        range(S.n).filter(b => b % 2).forEach(b => { S.drop(h => S.P.kinds[h.lane] === 'kick' && h.s > b * 16 && h.s < b * 16 + 16); T.forEach(d => { if (S.add(b * 16 + d, { lane: j })) k++; }); });
        return k ? 'Every second bar the kick plays off the beat, against the bar before. The rest of the kit stays.' : null;
      } },
    out: {
      name: 'The kick steps out', bars: () => 4,
      can: P => !lanesOf(P, ['kick']).length ? 'there is no kick playing' : lanesOf(P, [...HATS, ...BACK, 'tom', 'perc', 'cymbal']).length < 1 ? 'nothing would be left without the kick' : null,
      make(S) {
        const b = S.n - 1, half = S.n < 2, from = half ? 8 : S.n < 4 ? b * 16 : (S.n - 2) * 16, to = half ? 16 : S.n < 4 ? S.end : S.end - 4, was = S.hits.length, back = lanesOf(S.P, BACK);
        S.drop(h => h.s >= from && h.s < to && (S.P.kinds[h.lane] === 'kick' || back.includes(h.lane) && h.s % 16 !== 12));
        if (S.hits.length === was) return null;
        const kick = lanesOf(S.P, ['kick'])[0]; if (!half) S.add(S.end - 2, { lane: kick });
        return half ? 'The kick leaves the second half of the bar.' : `The kick and most of the backbeat leave for ${S.n < 4 ? 'the second bar' : 'the last two bars'}, and one kick just before the 1 brings it back.`;
      } } };

  const runs = S => S.hits.slice().sort((a, b) => a.s - b.s);
  // each stretch of w steps on one layer: the one that has it at its start; turn: never the layer of the stretch before, while another plays there
  function held(S, w, turn) {
    const a = runs(S), was = a.length, out = []; let last = null;
    for (let s = 0; s < S.end; s += w) { let h = a.find(x => over(x, s)) || a.find(x => x.s >= s && x.s < s + w); if (!h) continue;
      if (turn && h.lane === last) { const much = j => range(w).filter(i => a.some(x => x.lane === j && over(x, s + i)) && S.ok(j, s + i)).length, to = [...new Set(a.filter(x => x.s < s + w && x.s + x.len > s && x.lane !== last).map(x => x.lane))].sort((x, y) => much(y) - much(x) || x - y)[0]; if (to != null) h = { lane: to }; }
      last = h.lane; range(w).forEach(i => { const o = a.find(x => over(x, s + i)), k = S.P.fixed(h.lane, s + i) || !S.ok(h.lane, s + i) ? o && o.lane : h.lane; if (k != null) out.push({ s: s + i, lane: k }); }); }
    S.hits = join(out); return S.hits.length < was && new Set(S.hits.map(h => h.lane)).size > 1 ? `Each piece holds for ${w === S.R / 4 ? 'a whole beat' : 'half a bar'}, so you hear what the layers play rather than the cuts.` : null;
  }
  const SLICE = {
    longer: { name: 'Longer pieces', bars: () => 1, can: P => P.hits.length <= P.n * 4 ? 'its pieces are long already' : null, make: S => held(S, S.R / 4) },
    halves: { name: 'Half a bar each', bars: () => 1, can: P => P.hits.length <= P.n * 2 ? 'its pieces are long already' : P.lanes < 2 ? 'there is only one layer' : null, make: S => held(S, S.R / 2, true) },
    air: {
      name: 'Air between', bars: () => 1,
      can: () => null,
      make(S) {
        let k = 0; const w = S.R / one(S.rnd, [8, 4]); const cells = split(S.hits).filter(c => { const out = Math.floor(c.s / w) % 2 === 1 && !S.P.fixed(c.lane, c.s); if (out) k++; return !out; }); S.hits = join(cells);
        return k ? w === S.R / 8 ? 'Every piece is chopped short, with an 8th of silence after it.' : 'Every second beat is left empty.' : null;
      } } };
  const split = hits => [].concat(...hits.map(h => range(h.len).map(i => ({ s: h.s + i, lane: h.lane }))));
  const join = cells => { const out = []; cells.slice().sort((a, b) => a.s - b.s).forEach(c => { const l = out[out.length - 1]; if (l && l.lane === c.lane && l.s + l.len === c.s) l.len++; else out.push({ s: c.s, lane: c.lane, len: 1, v: 1 }); }); return out; };

  // ---- a chopper's words, against what the other tracks hold (slicetune.js has the rules of their notes)
  const TUNE = () => window.SLICETUNE, median = a => { const z = a.filter(x => x != null).sort((x, y) => x - y); return z.length ? z[z.length >> 1] : null; };
  const tuned = P => !P.key || !TUNE() ? 'it needs the mix\'s key' : P.part.cmode === 'sung' || P.part.autotune === false || P.part.tune && P.part.tune.off ? 'Tune is off, so its words keep the notes they were sung on' : has(P.part.pitch) && P.part.pitch.some(Boolean) ? 'its melody is drawn already' : median(P.sung) == null ? 'its words have no notes' : null;
  // the hits as slicetune's events, in beats
  const inBeats = (S, hits) => hits.map(h => ({ h, j: h.lane, b: h.s / (S.R / 4), d: Math.min(h.len, S.P.lens[h.lane] > 0 ? S.P.lens[h.lane] : h.len) / (S.R / 4), t: h.note }));
  const CHOP = {
    line: {   // (heard: the best of one chopper's versions, as good as any of two others')
      name: 'A line that climbs', bars: () => 8, can: P => tuned(P) || (P.hits.length < 3 ? 'there are too few words for a line' : P.most < 8 ? 'its length can\'t change' : null),
      make(S) {
        const { P, rnd } = S, T = TUNE(), K = T.keyOf(P.key), sc = T.SCALE[K.minor ? 'minor' : 'major'], pc = x => ((x - K.root) % 12 + 12) % 12, mid = median(S.hits.map(h => P.sung[h.lane])), keep = [], peak = 0.4 + 0.3 * rnd(), swing = 5 + 2 * rnd();
        const busy = S.hits.length > 8 * S.n, first = new Map(); let changed = 0, higher = 0;
        for (let two = 0; two * 2 < S.n; two++) {
          const from = two * 8, turn = two % 4; let U = inBeats(S, S.hits).filter(e => e.b >= from && e.b < from + 8).sort((a, b) => a.b - b.b); if (busy && turn % 2) U = U.filter(e => e.b < from + 6 || P.stay(e.h));
          // its phrases: where it pauses, else its two bars
          let ph = []; U.forEach(e => { const l = ph[ph.length - 1], p = l && l[l.length - 1]; if (p && e.b - p.b - p.d < 1.2) l.push(e); else ph.push([e]); }); if (ph.length < 2) ph = [U.filter(e => e.b < from + 4), U.filter(e => e.b >= from + 4)];
          ph.forEach((E, k) => {
            const n = E.length, top = Math.max(0, Math.min(n - 1, Math.round((n - 1) * (k ? 0.3 : peak))));
            E.forEach((e, i) => {
              if (P.stay(e.h)) { keep.push(e); return; }
              if (turn === 3 && k) { changed++; return; }   // (the last time only its first half is said)
              const x = i <= top && top ? i / top : 1 - (i - top) / Math.max(1, n - 1 - top), end = i === n - 1, sung = P.sung[e.j];
              const want = end ? (k || turn % 2 ? mid - 4 : mid + 1) : mid - 3 + swing * x + (turn === 2 ? 3 : 0);   // (a question, then its answer)
              e.h.vel = Math.max(40, Math.min(127, 68 + 44 * x + (turn === 2 ? 8 : turn === 1 ? -10 : 0) + (i === top ? 8 : 0)));
              if (sung != null) {
                const w = T.heldUnder(P.under, e.b, e.d), c = T.wordChord(w, K), ring = T.wordRing([...keep, e], keep.length, S.n * 4), last = keep.length ? keep[keep.length - 1].t : null; let best = null, low = Infinity;
                for (let q = Math.ceil(sung - 5); q <= sung + 5; q++) { if (!sc.includes(pc(q)) || (T.wordHeld(e) || end) && !c.includes(((q % 12) + 12) % 12)) continue; const v = Math.abs(q - want) + 0.6 * Math.max(0, Math.abs(q - sung) - 2) + 8 * Math.max(0, T.wordRub(q, w, ring) - 0.2) + (q === last ? 2.5 : 0); if (v < low - 1e-9) { low = v; best = q; } }
                if (best !== null) { e.t = e.h.note = best; if (turn === 0) first.set(e.b % 8, best); else if (turn === 2 && best > (first.get(e.b % 8) ?? best)) higher++; }
              }
              changed++; keep.push(e);
            });
          });
        }
        S.hits = keep.map(e => e.h); return changed > 2 ? 'Each phrase climbs to one word and comes down, louder as it climbs. Every two bars differ: said, said again with another ending, said ' + (higher ? 'higher' : 'louder') + ', then only half of it.' : null;
      } },
    order: {   // (heard: the best of the first three)
      name: 'Other words, same rhythm', bars: () => 2, can: P => new Set(P.hits.map(h => h.lane)).size < 3 && P.lanes < 3 ? 'it needs three different words' : null,
      make(S) {
        const { P, rnd } = S, a = runs(S), d = 1 + Math.floor(rnd() * (P.lanes - 1)), room = i => (i + 1 < a.length ? a[i + 1].s : S.end) - a[i].s, T = TUNE(), moved = []; let k = 0;
        a.forEach((h, i) => {
          if (h.s < S.end / 2 || P.stay(h)) return; const long = j => P.lens[j] > 0 ? P.lens[j] : h.len, to = range(P.lanes).map(q => (h.lane + d + q) % P.lanes).filter(j => j !== h.lane && (!i || a[i - 1].lane !== j) && (i + 1 >= a.length || a[i + 1].lane !== j));
          const j = to.find(j => long(j) <= room(i) + 0.5) ?? to[0]; if (j == null) return; h.lane = j; h.len = Math.max(1, Math.min(room(i), Math.ceil(long(j) - 1e-6))); h.note = null; moved.push(h); k++;
        });
        if (k < 2) return null;
        if (!tuned(P)) { const seq = new Array(S.end).fill(-1), nst = new Array(S.end).fill(0); a.forEach(h => { range(h.len).forEach(i => { if (h.s + i < S.end) seq[h.s + i] = h.lane; }); nst[h.s] = 1; }); const w = T.wordNotes({ seq, nst, res: S.R, dur: P.lens, sung: P.sung, under: P.under, key: P.key }); moved.forEach(h => { h.note = w[h.s]; }); }
        return 'The second half keeps the rhythm and sings other words to it.';
      } } };

  // ---- Sample Chops: chops of whole music, each with its own chords. What the page knows of them comes with the call (o.chops): lens: how long each lasts (steps); gap: how
  // far on the next one begins in the song, where a chop runs right into it (else null); stays: the semitones from the record at which all its notes are in the key (null: its
  // chord isn't clear); base: where it is now; key: the key by name (null: the mix has none). An idea says which chops it plays by their keys
  const KEYS = '1234QWERASDFZXCV', QUIET = { shotTime: 0.15, shotDynamics: 0.3 };   // (QUIET: how loosely an idea is played where the lane has no feel of its own)
  const chop = j => 'chop ' + KEYS[j], chopsOf = l => { const a = [...new Set(l)].map(j => KEYS[j]); return a.length === 1 ? 'chop ' + a[0] : 'chops ' + a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1]; };
  const infoOf = P => P.chops || {}, moved = h => h.note || 0, own = (S, h) => S.P.fixed(h.lane, h.s) || S.P.stay(h);
  // the notes from step a up to b, cut off at a and gone from there on (a note you set stays whole)
  const clear = (S, a, b) => { S.hits = S.hits.filter(h => h.s < a || h.s >= b || own(S, h)); S.hits.forEach(h => { if (h.s < a && h.s + h.len > a && !own(S, h)) h.len = a - h.s; }); };
  const kept = (S, a, b) => S.hits.some(h => own(S, h) && h.s < b && h.s + h.len > a);   // (whether a note you set sounds there)
  const free = (S, a, b) => range(b - a).every(i => !S.at(a + i) && S.free(0, a + i));
  // a chop other than those: one whose notes stay in the key where it is, and that begins where the last of them ends in the song, or near; none: null
  function reply(S, used) {
    const { stays, base } = infoOf(S.P), last = used[used.length - 1], ok = j => !stays || !stays[j] || stays[j].includes(Math.round((base || [])[j] || 0));
    return pick(S.rnd, range(S.P.lanes).filter(j => !used.includes(j) && ok(j) && (!stays || !stays[last] || stays[j])), j => { const d = (j - last + S.P.lanes) % S.P.lanes; return (stays && stays[j] ? 1.4 : 1) * (d === 1 ? 1.6 : 1 / (1 + Math.min(d, S.P.lanes - d) * 0.35)); });
  }
  const twice = P => Math.min(8, Math.max(2, P.n * 2)), full = 'the lane is as long as it can be';
  const SCHOP = {
    answer: {
      name: 'An answer', bars: twice, can: P => P.most <= P.n ? full : P.hits.length < 2 ? 'one note is no phrase to answer' : null,
      make(S) {
        const { R } = S, from = S.end - R, says = S.bar(S.n - 1).filter(h => !own(S, h)); if (says.length < 2) return null;
        const mine = [...new Set(S.hits.map(h => h.lane))], as = h => h.lane + ':' + moved(h), to = new Map(); for (const j of new Set(says.map(as))) { const r = reply(S, [...mine, ...to.values()]); if (r == null) return null; to.set(j, r); }   // (each chop, and each pitch of one, its own reply: the line keeps its shape)
        says.forEach(h => { h.lane = to.get(as(h)); h.note = null; }); const l = says[says.length - 1], next = Math.min(S.end, ...S.hits.filter(h => h.s > l.s).map(h => h.s)); l.len = Math.max(l.len, Math.min(next - l.s, 4));
        return `The last bar keeps the rhythm and answers with ${chopsOf([...to.values()])}, which the lane didn't play before.`;
      } },
    longer: {
      name: 'Longer pieces', bars: P => P.n, can: P => P.hits.reduce((s, h) => s + h.len, 0) / P.hits.length >= 7 ? 'its pieces are long already' : P.hits.length <= P.n * 2 ? 'there are few pieces as it is' : null,
      make(S) {
        const { lens } = infoOf(S.P), a = S.hits.slice().sort((x, y) => x.s - y.s), w = spread(S.P) > 6 ? one(S.rnd, [4, 8]) : 8, out = a.filter(h => own(S, h)), used = [];
        for (let s = 0; s < S.end; s += w) {
          if (range(w).some(i => out.some(h => over(h, s + i)) || !S.free(0, s + i))) continue;
          const here = a.filter(h => h.s < s + w && h.s + h.len > s), h = here.sort((x, y) => (Math.min(w, (lens || [])[y.lane] ?? w) - Math.min(w, (lens || [])[x.lane] ?? w)) || Math.abs(x.s - s) - Math.abs(y.s - s))[0]; if (!h) continue;
          const p = out[out.length - 1]; if (p && !own(S, p) && p.lane === h.lane && moved(p) === moved(h) && p.s + p.len === s && ((lens || [])[h.lane] ?? 99) >= p.len + w) p.len += w; else out.push({ ...h, s, len: w }); used.push(h.lane);
        }
        if (out.length > a.length * 0.7 || !used.length) return null; S.hits = out;
        return `Each piece holds for ${w === 4 ? 'a beat' : 'half a bar'}, so you hear the music in ${chopsOf(used)} rather than the cuts.`;
      } },
    run: {
      name: 'Let it run', bars: () => 2, can: P => { const g = infoOf(P).gap; return g === undefined ? 'its song is still loading' : !g ? 'the song has a tempo of its own' : P.hits.length < 3 ? 'there are too few cuts to come back to' : !P.hits.some(h => g[h.lane]) ? 'none of its chops runs on into the next' : null; },
      make(S) {
        const { gap, coff } = infoOf(S.P), { R } = S, b = S.n > 2 && S.rnd() < 0.4 ? S.n / 2 - 1 : S.n - 1, from = b * R;
        const lead = pick(S.rnd, [...new Set(S.hits.map(h => h.lane))], j => { let at = 0, q = j; while (at < R && gap[q] && (!coff || coff[q] === coff[j])) at += gap[q++]; return at >= R ? 1 + 1 / (1 + j) : at >= R / 2 && q >= 15 ? 0.2 : 0; }); if (lead == null) return null;
        const d = (S.hits.find(h => h.lane === lead) || {}).note ?? null; if (kept(S, from, from + R) || range(R).some(i => !S.free(0, from + i))) return null; clear(S, from, from + R);
        for (let s = from, j = lead; s < from + R && j < 16; j++) { const L = Math.min(gap[j] || from + R - s, from + R - s); S.hits.push({ s, lane: j, len: L, v: 1, note: d }); s += L; if (!gap[j]) break; }
        return `In bar ${b + 1} the song runs on from ${chop(lead)} as it was recorded, then the cuts come back.`;
      } },
    room: {
      name: 'More room', bars: () => 2, can: P => spread(P) < 2 ? 'there is a lot of room in it already' : null,
      make(S) {
        const { R } = S, was = S.hits.length; let k = 0;
        range(S.n).filter(b => b % 2).forEach(b => { const a = b * R + one(S.rnd, [8, 10]); if (S.hits.some(h => h.s < b * R + R && h.s + h.len > a && !own(S, h))) { clear(S, a, b * R + R); k++; } });
        const shut = S.hits.filter(h => !own(S, h) && h.s !== S.first && h.s % R !== 0 && S.room(h.s, h.len) < 0.35).slice(0, Math.floor(was / 5)); S.hits = S.hits.filter(h => !shut.includes(h));
        return k ? `Every second bar stops before its end and leaves it empty${shut.length ? ', and a note gives way where the others are busy' : ''}.` : null;
      } },
    half: {
      name: 'A second half', bars: twice, can: P => P.most <= P.n ? full : P.hits.length < 3 ? 'there are too few notes for another ending' : null,
      make(S) {
        const { lens } = infoOf(S.P), last = a => S.hits.filter(h => h.s >= S.end - a), back = [8, 10, 12, 6].find(a => last(a).length > 1 && !last(a).some(h => own(S, h))); if (!back) return null; const at = S.end - back, end = last(back);
        const before = S.hits.filter(h => h.s < at).sort((x, y) => y.s - x.s)[0], cand = [...new Set(S.hits.map(h => h.lane))].filter(j => ((lens || [])[j] ?? 8) >= 6 && !(before && before.lane === j)), first = S.hits.find(h => h.s === S.first).lane, j = pick(S.rnd, cand, j => (j === first ? 0.5 : 1) * (end.some(h => h.lane === j) ? 1.5 : 1)); if (j == null) return null;
        const d = S.hits.find(h => h.lane === j).note ?? null; clear(S, at, S.end); if (!free(S, at, S.end)) return null; S.hits.push({ s: at, lane: j, len: back, v: 1, note: d });
        return `The same twice, but the second time it ends on ${chop(j)}, held in place of the last ${end.length} notes.`;
      } },
    pickup: {
      name: 'A pickup', bars: () => 2, can: P => P.hits.filter(h => h.s % P.R === 0).length < (P.n > 1 ? 2 : 1) ? 'no chop but the first starts on a bar line' : null,
      make(S) {
        const { R } = S, q = one(S.rnd, [2, 4, 4]), says = [];
        range(S.n).slice(1).forEach(b => { const h = S.hits.find(h => h.s === b * R); if (!h || own(S, h) || range(q).some(i => !S.free(0, b * R - 1 - i))) return; if (kept(S, b * R - q, b * R)) return; clear(S, b * R - q, b * R); h.s -= q; h.len += q; says.push([h.lane, b + 1]); });
        if (!says.length) return null;
        return `${chop(says[0][0]).replace('c', 'C')} comes in ${q === 2 ? 'an 8th' : 'a quarter'} before bar ${says[0][1]} and holds over the line${says.length > 1 ? `, and so at bar${says.length > 2 ? 's' : ''} ${says.slice(1).map(x => x[1]).join(', ').replace(/, (\d+)$/, ' and $1')}` : ''}.`;
      } },
    up: {
      name: 'Up and back', bars: twice,
      can: P => { const { key, stays } = infoOf(P), odd = [...new Set(P.hits.map(h => h.lane))].filter(j => !stays || !stays[j]); return P.most <= P.n ? full : !key ? 'the mix has no key to stay in' : odd.length ? `it isn't clear which notes ${chopsOf(odd)} ${odd.length === 1 ? 'plays' : 'play'}, so a move could leave the key` : !shifts(P).length ? `no move keeps all its chops in ${key}` : null; },
      make(S) {
        const x = pick(S.rnd, shifts(S.P), x => ({ 5: 1.5, 2: 1.2, 7: 1 }[Math.abs(x)] || 0.8) * (x > 0 ? 1.1 : 1)), half = S.end / 2, l = S.hits.filter(h => h.s >= half); if (x == null || l.some(h => own(S, h))) return null;
        l.forEach(h => { h.note = moved(h) + x || null; });
        return `The second time it is ${Math.abs(x)} semitones ${x > 0 ? 'higher' : 'lower'}, where ${chopsOf(l.map(h => h.lane))} ${new Set(l.map(h => h.lane)).size > 1 ? 'stay' : 'stays'} in ${infoOf(S.P).key}, then it is back.`;
      } } };
  // the moves that leave every chop of the lane in the key, from where each note of it is
  function shifts(P) { const { stays, base } = infoOf(P); return range(15).map(i => i - 7).filter(x => x && P.hits.every(h => { const at = Math.round(base[h.lane] || 0) + moved(h); return Math.abs(moved(h) + x) <= 14 && (stays[h.lane] || []).includes(at + x); })); }

  const MOVES = { shot: SHOT, rack: RACK, slice: SLICE, chop: CHOP, schop: SCHOP };
  // what comes first, by what the part is: the move that changes most about it for the better
  const ORDER = { shot: ['answer', 'room', 'half', 'cut', 'breathe', 'rest', 'behind'], rack: ['kick', 'out'], slice: ['longer', 'halves', 'air'], chop: ['line', 'order'], schop: ['answer', 'longer', 'run', 'half', 'room', 'pickup', 'up'] };

  function changes(P, a, b, n) {   // hit by hit, on the idea's steps
    const key = h => h.lane + ':' + h.s, was = new Map(), now = new Map(b.map(h => [key(h), h])), out = [];
    range(n / P.n).forEach(k => a.forEach(h => was.set(h.lane + ':' + (h.s + k * P.cyc), h)));
    now.forEach((h, k) => { const o = was.get(k); if (!o) out.push({ s: h.s, lane: h.lane, what: 'in' }); else if (o.note !== h.note) out.push({ s: h.s, lane: h.lane, what: 'note' }); else if (o.v !== h.v || o.vel !== h.vel) out.push({ s: h.s, lane: h.lane, what: 'level' }); else if ((o.len || 1) !== (h.len || 1) || o.gate !== h.gate) out.push({ s: h.s, lane: h.lane, what: 'length' }); });
    was.forEach((h, k) => { if (!now.has(k)) { const [j, s] = k.split(':').map(Number); out.push({ s, lane: j, what: 'out' }); } });
    return out.sort((x, y) => x.s - y.s || x.lane - y.lane);
  }

  function ideas(input, o) {
    o = o || {}; const part = input == null ? null : clone(input), none = why => ({ ideas: [], why, short: {} });
    const kind = part && kindOf(part); if (!kind) return none('Put a sound on the track first.');
    if (kind === 'chop' && !part.words) return none('Its chops start and stop in the middle of words. Press Find chops for whole ones, then there are ideas.');
    if (!window.STEPGEN) return none('Still loading. Try again in a moment.');
    if (part.lock) return none('This track is locked. Unlock it to look for ideas.');
    const P = read(part, o); if (!P.hits.length) return none('There is nothing in the pattern yet.');
    if (P.hits.some(h => !Number.isInteger(h.s) || h.s < 0 || h.s >= P.cyc)) return none('The pattern has hits past its end. Check its length.');
    if (o.range && !(o.range[0] >= 0 && o.range[0] < o.range[1] && o.range[1] <= P.cyc)) return none('Choose some steps of the pattern.');
    const seed = o.seed | 0 || 1, was = hear(part, o), heard = (o.avoid || []).map(p => hear(p, o)), short = {}, got = [], far = FAR[kind];
    const sounds = o.sounds, order = ORDER[kind];
    order.forEach((id, i) => {
      const M = MOVES[kind][id], no = M.can(P); if (no) { short[id] = no; return; }
      let best = null, near = 0, made = 0;
      for (let t = 0; t < 6; t++) {   // (a few ways of the same move: the first that is far enough from all that was shown)
        const rnd = window.STEPGEN.rng((Math.imul(seed, 1000003) + i * 7919 + t * 104729) >>> 0); for (let q = 0; q < 3; q++) rnd();
        const S = sketch(P, bars(P, Math.max(P.n, M.bars(P))), rnd, o.busy); S.ok = (j, s) => !sounds || !sounds[j] || !!sounds[j][s % P.cyc];
        const say = M.make(S); if (!say || !S.hits.length) continue; made++;
        if (kind === 'rack') played(S);
        const out = write(P, S.hits, S.n), all = !o.range || o.range[0] <= 0 && o.range[1] >= P.cyc; if (S.every) out.every = S.every;
        if (kind === 'rack' && all && !(out.human > 0)) { out.human = LOOSE; if (!out.seed) out.seed = 1 + Math.floor(rnd() * 99999); }
        if (kind === 'schop' && all && !out.shotTime && !out.shotDynamics) Object.assign(out, QUIET, { feelSeed: 2 + Math.floor(rnd() * 99999) });
        const ear = hear(out, o), d = apart(was, ear); near = Math.max(near, d);
        if (d < far || heard.some(x => apart(x, ear) < far / 2)) continue;
        best = { id: `${kind}-${id}-${seed}-${t}`, move: id, name: M.name, say: say + (S.n > P.n ? ` It is ${S.n} bars now.` : ''), part: out, changed: [...(S.every ? [{ what: 'every' }] : []), ...changes(P, P.hits, S.hits, S.n)], differs: +d.toFixed(3), ear, at: id === 'behind' ? 0 : i }; break;
      }
      if (best) got.push(best); else short[id] = !made ? 'there is nowhere free for it' : near < far ? 'you would hardly hear it' : 'you have heard it';
    });
    // the first by order and seed, then each next one far from those before it (Sample Chops: heard blind, none of
    // the seven was bad, so all get their turn; Let it run stood out in both loops it was in, so where it fits it is one of the first three)
    const turn = window.STEPGEN.rng((seed ^ 0x51ED270B) >>> 0), w = got.map(x => [x, kind === 'schop' ? 7 * turn() - 0.4 * x.at : 2.5 * turn() - x.at]).sort((a, b) => b[1] - a[1]).map(x => x[0]), out = [], sure = (o.avoid || []).length ? null : w.find(x => x.id.startsWith('schop-run-'));
    if (sure) out.push(sure);
    w.forEach(x => { if (x === sure) return; if (out.length < 3 && out.every(y => apart(x.ear, y.ear) >= far)) out.push(x); else if (out.length < 3) short[x.move] = 'it sounds too much like another idea here'; });
    out.sort((a, b) => w.indexOf(a) - w.indexOf(b));
    const free = P.hits.some(h => !P.stay(h));
    const why = out.length >= 3 ? null : !out.length ? (free ? 'Nothing here can change enough to hear while its pulse stays.' : 'Every hit is pinned, or set by hand, or in a pitch area, so nothing is free to change.') : (o.avoid || []).length ? 'That is all that sounds different enough here.' : `Only ${out.length === 1 ? 'one idea' : 'two ideas'} would sound different enough here.`;
    return { ideas: out.map(({ ear, at, ...x }) => kind === 'rack' ? { ...x, hand: 'played softer and a little loose' } : kind === 'schop' && x.part.shotTime !== part.shotTime ? { ...x, hand: 'played a little loose' } : x), why, short };
  }

  // ------------------------------------------------------------------ the ear
  // hear() -> {n, R, hits: [{t, lane, v, len, w}]}: the hits of one pass: t its bar (a fraction), lane which sound, v how loud (1: as it is), len
  //   how long it rings (bars), w how much of the ear it takes (a kick more than a hat)
  // apart() -> 0: the same, 1: nothing in common. Hits are paired, each at most once: on the same place a pair counts in full, a 16th off a
  //   third, an 8th off a tenth; less for another level (4 dB: a sixth less) and another length (half as long: a tenth less for a hit, four
  //   tenths for a sound of a bar or more, or a slicer's piece, which is cut off and leaves silence); a word on another note counts for six tenths, a chop of whole music for three; another sound on the same place counts
  //   for a quarter, since the rhythm is still there. What is left unpaired is what changed. Taken bar by bar, over the bars where either
  //   plays, and averaged by cubes: a bar that is all new is heard, a few hits spread over four bars are not. A kit is heard whole and by its
  //   parts (the kick, the backbeat, the hats, the rest): half the one, half the part that changed most, a hat's counting a third of a kick's.
  const NEAR = [1, 0.35, 0.1], OTHER = 0.25, PART = { kick: 0, snare: 1, clap: 1, hat: 2, shaker: 2 };
  const EAR = { kick: 1, snare: 1, clap: 0.9, tom: 0.7, cymbal: 0.7, perc: 0.5, shaker: 0.35, hat: 0.35 };
  const gates = p => p.gate || {}, num = (x, d) => Number.isFinite(+x) && x !== null && x !== '' ? +x : d;
  const kindOf = p => !p ? null : Array.isArray(p.pads) ? 'rack' : Array.isArray(p.loops) ? (p.from === 'vocals' ? 'chop' : 'slice') : Array.isArray(p.lines) ? 'schop' : p.sample != null ? 'shot' : null;
  // Sample Chops' lane: its bars, and its notes that play, each up to the next (one voice): {s, len, lane, v, note: its semitones from its chop, or null, cond}
  const laneBars = p => [1, 2, 4, 8].includes(p.n) ? p.n : 2;
  function laneNotes(p) {
    const end = 16 * laneBars(p), m = new Map(); (p.taps || []).forEach(t => { if (t && Number.isInteger(t.s) && t.s >= 0 && t.s < end && t.j >= 0 && t.j < 16) m.set(t.s, t); });
    const a = [...m.values()].sort((x, y) => x.s - y.s);
    return a.map((t, i) => ({ s: t.s, lane: t.j, len: Math.min(Math.max(1, t.len | 0), (i + 1 < a.length ? a[i + 1].s : end) - t.s), v: t.v > 0 && t.v < 127 ? t.v / 127 : 1, note: t.d || null, ...(t.c ? { cond: t.c } : {}) }));
  }
  // how long a one-shot's piece rings, in steps
  function ring(p, bpm) {
    const t = Array.isArray(p.trim) && p.trim[1] - p.trim[0] > 0.005 ? p.trim[1] - p.trim[0] : 1;
    if (p.warp) return p.warp * 4;
    return Math.max(0.5, num(p.dur, 1) * t / Math.pow(2, num(p.off, 0) / 12) * num(bpm, 100) / 15);
  }
  // a sequence's notes: [{s, len, lane}]; a chopper's begin where nst says too
  function notes(p) {
    const q = p.seq || [], n = kindOf(p) === 'chop' && Array.isArray(p.nst) ? p.nst : null, out = [];
    q.forEach((j, s) => { const l = out[out.length - 1]; if (!(j >= 0)) return; if (l && l.s + l.len === s && l.lane === j && !(n && n[s])) l.len++; else out.push({ s, len: 1, lane: j }); });
    return out;
  }
  function hear(p, o) {
    o = o || {}; const kind = kindOf(p), n = Math.max(1, p && p.n | 0 || 1), hits = [];
    if (kind === 'shot') {   // (every: it plays one time round in so many)
      const every = Math.max(1, p.every | 0 || 1), st = (p.steps || []).slice().sort((a, b) => a - b), L = ring(p, o.bpm), cyc = 16 * n;
      st.forEach((s, i) => { const gap = (i + 1 < st.length ? st[i + 1] : st[0] + cyc) - s; hits.push({ t: s / 16, lane: 0, v: num((p.vel || {})[s], 1), len: Math.min(n, (p.hold ? gap : L * num(gates(p)[s], 1)) / 16), w: 1 }); });
      return { n: n * every, R: 16, hits };
    }
    if (kind === 'rack') {
      p.pads.forEach((x, j) => { if (!x || x.mute || x.sample == null) return; (x.steps || []).forEach(s => hits.push({ t: s / 16, lane: j, part: PART[x.kind] ?? 3, v: num((x.vel || {})[s], 1), len: 1 / 16, w: EAR[x.kind] || 0.5 })); });
      return { n, R: 16, hits, kit: true };
    }
    if (kind === 'schop') {   // (a chop shorter than its note leaves silence, but in the ways that go round)
      const lens = (o.chops || {}).lens, round = p.way === 'loop' || p.way === 'pong', b = laneBars(p), a = laneNotes(p);
      a.forEach((h, i) => { const to = (i + 1 < a.length ? a[i + 1].s : a[0].s + 16 * b) - h.s, L = p.way === 'shot' ? to : h.len; hits.push({ t: h.s / 16, lane: h.lane, note: h.note || 0, v: h.v, len: Math.min(L, round || !lens ? 99 : lens[h.lane] ?? 99) / 16, w: 1, on: true, whole: true }); });
      return { n: b, R: 16, hits };
    }
    if (kind) {
      const R = p.res || 16, ac = num(p.accAmt, 50) / 100;
      const w = kind === 'chop' && p.words, vel = w && p.wvel, own = w && p.wnote;
      notes(p).forEach(h => hits.push({ t: h.s / R, lane: h.lane, note: own ? own[h.s] ?? null : null, v: vel ? Math.max(0.15, 1 + (num(vel[h.s], 100) - 100) / 50 * ac) : Array.isArray(p.acc) && !p.acc[h.s] ? 1 - 0.38 * ac * 2 * (ac < 0.5 ? 1 : 0.5 / ac) : 1, len: h.len / R, w: 1, on: true }));
      return { n, R, hits };
    }
    return { n, R: 16, hits };
  }
  const db = v => 20 * Math.log10(Math.max(0.03, v));
  const sure = (a, b) => {   // what a pair counts for (0..1), but for its time and sound (whole: a chop of whole music, which is plainly another once it is moved)
    const l = Math.min(1, Math.abs(db(a.v) - db(b.v)) / 24), hi = Math.max(a.len, b.len), lo = Math.min(a.len, b.len);
    return (a.note != null && b.note != null && a.note !== b.note ? a.whole ? 0.3 : 0.6 : 1) * (1 - l) * (1 - (a.on ? 0.7 : 0.2 + 0.6 * Math.min(1, Math.max(0, hi - 0.25) / 0.75)) * (1 - lo / hi));
  };
  const gcd = (a, b) => b ? gcd(b, a % b) : a;
  function apart(A, B) {
    const all = whole(A, B); if (!A.kit || !B.kit) return all;
    const part = (P, g) => ({ ...P, hits: P.hits.filter(h => h.part === g) });
    return (all + Math.max(...[0, 1, 2, 3].map(g => (g === 2 ? EAR.hat : g === 3 ? EAR.perc : 1) * whole(part(A, g), part(B, g))))) / 2;
  }
  function whole(A, B) {
    const n = Math.min(64, A.n * B.n / gcd(A.n, B.n)), lay = P => { const out = []; for (let k = 0; k * P.n < n; k++) P.hits.forEach(h => out.push({ ...h, t: h.t + k * P.n, left: 1 })); return out.sort((x, y) => x.t - y.t); };
    const a = lay(A), b = lay(B), pairs = [], loud = h => h.w * Math.sqrt(h.v);
    if (!a.length && !b.length) return 0;
    let from = 0;
    a.forEach((x, i) => { while (from < b.length && b[from].t < x.t - 0.13) from++; for (let j = from; j < b.length && b[j].t < x.t + 0.13; j++) {
      const y = b[j], off = Math.round(Math.abs(x.t - y.t) * 16), near = NEAR[off]; if (!near || x.lane !== y.lane && off) continue;
      pairs.push([near * (x.lane === y.lane ? 1 : OTHER) * sure(x, y), i, j]); } });
    pairs.sort((x, y) => y[0] - x[0] || x[1] - y[1] || x[2] - y[2]);
    const ua = new Set(), ub = new Set();
    pairs.forEach(([c, i, j]) => { if (ua.has(i) || ub.has(j)) return; ua.add(i); ub.add(j); a[i].left = b[j].left = 1 - c; });
    const all = new Float64Array(n), left = new Float64Array(n);
    [a, b].forEach(P => P.forEach(h => { const k = Math.min(n - 1, Math.floor(h.t)); all[k] += loud(h); left[k] += loud(h) * h.left; }));
    let m = 0, k = 0; for (let i = 0; i < n; i++) if (all[i] > 0) { m += (left[i] / all[i]) ** 3; k++; }
    return Math.cbrt(m / k);
  }

  return { IDEAS: { ideas, hear, apart, ORDER, FAR } };
};
