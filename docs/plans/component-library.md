# Plan: one component library for the Mashup

*Since December 29, 2026, the place called Mashup here is called Studio in the app.*

Status: phases 0 to 6 are done. What is left is phases 7 (one region editor) and 8 (one pitch card), done in slices as
new instruments need them, and what remains of 9. "The order from here" says in which order. The sections named after a
phase further down say how each was built. Each step ships on its own and leaves the app working.

## The problem

This is how it was when the plan was written; the component table below says how it is now.

The Mashup had six track kinds: stem loops, one-shots and pads, the drum rack, the Step Slicer, the Vocal Chopper and
the Mix bus. (Sample Chops came later.) Each grew its own version of the same ideas, so a feature built for one was
missing from the others, and a fix had to be made several times.

| Idea | Separate versions today | What is missing because of it |
|---|---|---|
| Step pattern | 4 data shapes, 3 grids (one-shot, rack, slicer and chopper) | Marquee, copy, duplicate and resize exist only in the slicer and chopper grid |
| Waveform regions | 6 editors (loop, splice sections, one-shot trim, pad start and end, chops, pitch areas) | Each snaps and drags its own way; some use old mouse events |
| Pitch | 5 systems (shift and cents, pitch areas, Tune, slicer melody, chopper pitch and wheel) | Tune and melody work on vocals only |
| Generate | 3 wrappers on one generator | One-shots have no density, run or accent |
| Variations | 3 engines; one-shots have only "every" | No chance or "loop a of b" on one-shots |
| Swing and groove | Stems warp, the rack offsets hits, the slicer inherits | One-shots ignore the groove; the chopper's is passed but unused |
| Number widgets | `TR.num` and `skNum` | Two sets of gestures to keep alike |
| Track header | 4 row builders | Solo, mute, history, volume written four times |
| What a track is | The same field list in about 8 places on the page, 3 to 4 on the server | A new field is easy to forget in save, undo, snapshots or the Live set |
| Hit rendering (server) | 4 renderers (rack, one-shot, slicer, chopper), 7 cache-key builders | Same fades and joins written 4 to 7 times |

The kind of a track is also guessed from its fields in several hundred places (`p.pads`, `p.loops`, `skIsVC`, `isOS`),
on the page and on the server.

## The model to work toward

A track is three things, and every kind is a choice of each:

1. **Source**: where the audio comes from. A song's stem, a library sample, several songs joined (the chopper's
   material), a bounce.
2. **Regions**: named stretches of a source. The loop, a splice's sections, chops, a trim, a pad's start and end.
3. **Pattern**: hits over the cycle, each playing a region with a note, a velocity and a length. A stem loop is the
   trivial pattern: one region, played once a cycle.

On top of those sit components that any track can load when its kind allows it:

| Component | Does | Kinds that have it today | Kinds that could |
|---|---|---|---|
| Region editor | Move, resize, add, delete regions on a waveform; fades; snap | All, separately (seven now, with Sample Chops' braces) | All, one editor (phase 7) |
| Pattern grid / roll | Steps or notes; select, move, copy, duplicate, resize | Slicer, chopper, rack, one-shot (one grid; resize on the chopper) | Sample Chops, whose lane has a click and Record |
| Pitch | Shift, cents, areas, Tune to key, drawn melody, wheel | Split across kinds: Tune on Vocals tracks and the chopper, a note a step on the chopper | Any pitched source (phase 8) |
| Generate | Density, run, accent, lean toward a played part | Rack, slicer, chopper, one-shots (one wrapper) | Sample Chops |
| Variations | Plays on, chance, effects, fills, movement | Rack, slicer, chopper, one-shots (one editor; no effects on one-shots) | Sample Chops |
| Explore | Up to three named ideas beside yours, heard in the mix | One-shots, pads, rack, slicer, a chopper of whole words | Sample Chops |
| Feel | Swing, timing, velocity, on top of the Master Groove | One-shots, slicer, chopper (one card); the rack has its own swing and humanize in Edit | Sample Chops |
| Shape | Fades, reverse, transients | Split across kinds | All |
| Keys and MIDI play | Play regions from the keyboard | Chopper (keys and MIDI), Sample Chops (its own sixteen keys, with Record) | Rack, slicer, one-shots; MIDI on Sample Chops |
| Header, numbers, device cards | The track row and its controls | All, one set (sliders since) | |

One-shots here means one-shots, vocal one-shots and pads.

A kind then becomes a short declaration: its source, which components it loads, and its defaults. A "Vocal Chopper" is
"joined vocal material + chops + roll + pitch with Tune on + keys". The same chopper on a bass or a synth stem is a
one-line change, not a new track kind.

## Rules for the whole project

- **Old mixes keep opening and sounding the same.** Saved mixes, snapshots, defaults and render caches are read as they
  are. A renamed field gets a migration on load.
- **Behavior first, features second.** A phase that merges code changes nothing a user can hear or see. Spreading a
  feature to more kinds is its own later step, judged by ear.
- **Tests before moving.** Before code is merged, a test pins what it does now: the same render, sample for sample; the
  same saved mix; the same signature. The page and server twins (`slicetune`, `stepgen`) stay in step, checked by the
  existing parity tests.
- **Small pull requests.** One merge at a time, full test suite each time.
- **The Live export stays editable**, and anything that changes how a track sounds is checked against a bounce.

## Phases

### 0. Safety net (small)

- Tests that pin each kind's server render, cache key and signature, and a saved mix of every kind round-tripping
  through save, undo, snapshot and reload.
- Fix three bugs the survey found: a bounced slicer layer is left out of the "chops" Live export; the chopper ignores
  the groove it is given; one-shots ignore the Master Groove in the play strip and the Live set. (The last two change
  the sound, so they wait for phase 5 unless wanted sooner.)

### 1. One description of each kind (large, no visible change)

- **Page:** a kind table. Each kind lists its fields once, and save, snapshots, undo, signatures and "save as default"
  all read that list. The several hundred field checks become `kindOf(p)`.
- **Server:** the same table for signatures, cache keys, "does it play" and the export's branches. Old mixes with no
  kind stored get it worked out on load.
- Rename the field that means two things (`cond`: Clean level on stems, step conditions on slicers), with a migration.

This is the foundation: every later phase adds a component to the table instead of touching every kind.

### 2. Shared small parts (medium)

- **Page:** one number widget (`skNum` folded into `TR.num`), one device card, one track header, one "save as default".
- **Server:** one audio loader, one fade window, one crossfade join, one tape-speed shift, one key parser, one octave
  fold.

### 3. Split the mixer file (medium, no visible change)

`studio.js` is about 9,000 lines; the Mashup is one 3,600-line block. Move the rack, slicer, chopper, melody,
Variations, Layers and Open dialog into files of their own, each taking the hooks it needs, the way BLEND and TR
already do. After this, two pieces of work no longer collide in one file.

### 4. One pattern model and grid (large)

- One step model for one-shots, the rack, the slicer and the chopper (the rack keeps layered hits, flams and pins as
  per-hit data).
- The slicer and chopper grid, which has the best gestures, becomes the grid for all four.
- One Generate wrapper, so one-shots get density, run and accent.

### 5. One hit renderer (large)

- **Server:** one renderer takes a list of hits (time, length, source region, pitch, velocity, effects, fade, choke)
  and makes the loop. Each kind keeps only a planner that turns its pattern into hits. Replaces four renderers.
- **Page:** the same for the per-hit players (one-shot, rack, chopper).
- Groove applied in one place. One-shots and choppers then follow the Master Groove: a change in sound, checked by ear.
- Harmony read from the same hits, so every pattern kind counts by what it plays (the chopper does already).

### 6. Variations and Feel everywhere (done)

- One-shots got the Variations card, and "every" became "loop a of b".
- Swing, timing and velocity on one-shots, the slicer and the chopper.
- It grew from there: Explore, better vocal choppers, Vary across snapshots. See "Phase 6: what was built" and "Phase 6:
  tried and dropped".

### 7. One region editor (large, in slices)

One pointer-based waveform component: the same handles, snap and keyboard nudges everywhere, one waveform cache. The
regions edited today: the loop, splice sections, a one-shot's trim, a pad's start and end, the Vocal Chopper's chops,
Sample Chops' braces, and pitch areas. The one-shot's trim and the pad's start and end still use mouse events of their own.

| Slice | With | What a person gains |
|---|---|---|
| 7a. One chop editor for the two choppers | step b | What one chopper's waveform can do, the other can: a Sample Chops chop is dragged whole and its pitch is a line on the waveform; a Vocal Chopper chop has its start and end as numbers to type and nudge |
| 7b. The same editor for a pad's start and end, a one-shot's trim, and a library loop in a slicer | step c | A drum hit is trimmed as a chop is, with zoom and nudges, and the part of a library loop that plays can be chosen |
| 7c. The loop, splice sections and pitch areas | only if 7a and 7b show it is worth it | One set of gestures on every waveform. Nothing new can be done with it, so it comes last |

### 8. One pitch card (large, in slices)

Shift, areas, Tune, melody and wheel as one card with parts a kind turns on.

| Slice | With | What a person gains |
|---|---|---|
| 8a. The card on Sample Chops | step b | A chop can be played on another note, the sixteen chops can be spread over the key, and the whole song can be moved by semitones or cents. Today it only follows the mix's key, and its Pitch button is grayed |
| 8b. The card on the drum rack and the slicer | step c | A pad is played as a melody from the keys, and a library loop used as a layer comes into the key of the mix |
| 8c. Tune and a drawn melody on any source with one clear note at a time | when 8a and 8b are in | A bass line or a synth lead is pulled to the key, and a one-shot follows a melody you draw |

### 9. Loading across contexts (what is left of it)

Keys and MIDI on the rack and slicer, and library loops as slicer layers, are step c below. What is left then: the Vocal
Chopper on any stem, a one-shot with a drawn melody (8c), and opening a copy of one kind of track as another
([1 · Compose instruments](01-composition.md)).

## The order from here

- **a. Mixtape to Ableton: done**, with **Swap** and **Find a bridge**. [The Mixtape plan](mixtape.md#phases), phase 4, has what was
  measured in Live and what stays different there.
- **b. The two choppers brought together: next.** Sample Chops gets pitch (8a), Variations and Explore; both get the same
  handles on the waveform (7a). Sample Chops' lane goes onto the pattern grid first: Variations and Explore read it.
- **c. More to play and more to layer.** Keys and MIDI on the drum rack and the slicer, library loops as the slicer's
  layers (7b, 8b).
- **Then** 7c and 8c where they are still wanted, and phase 9.

## What phase 0 found

Phase 0 added `tests/test_kind_pins.py` (server: each kind's render, cache name, key fields and signature) and
`tests/test_kind_roundtrip.py` (page: each kind through reload, named save, undo, snapshots and defaults). Set
`PIN_RECORD=1` to print the pinned server values when one is changed on purpose. The bounced slicer layer missing from
the "chops" Live export is fixed.

Bugs the tests found, marked as expected failures until fixed (good loose ends to pick up):

- **Undo leaves settings behind.** `eq8`, `fxOrder`, a spliced stem's `speed` and the rack's `run` and `density` are
  missing from `UNDO_OPT`, and `partId` leaves out a slicer's loops.
- **"Save as default" stores runtime fields** (`buf`, `sid`, `sub`, `cat`, `dur`, `key`, `fit` and more), because
  `KD_SOURCE` lists what to leave out instead of what to keep. A new stem track from such a default throws a page
  error, and a new pad can hang the page.
- **A mix with a Vocal Chopper opens as "unsaved"**: the dirty check counts `ctgt`, which is worked out after the
  material loads.

Smaller gaps, not yet under test:

- Server signatures (`_skip_sig`, `part_sig`) ignore `bounce`; the page's include it. `same_audio` for stems ignores
  Tune.
- The page's `partSig` and `sameAudio` lack `bounce`, `half` and the rack's `fill`, `vary` and `drift`; `sig()` lacks
  `half` and `speed`.
- The render reads a slicer's `cond` only as a list; the chops export also takes a dict.
- A slicer's `formant` is saved only with a melody. A default cannot say "none". `mxsldefault` looks unreachable.
- A chopper saved with the old `autotune:false` comes back with Tune on.
- Duplicate shares nested objects with the original.

What phase 1 should take from this:

- Field lists are in well over 20 places on the page, not 8: `mixNow`, `sig()`, `restore()`, three copies of the
  mix-level load, `UNDO_OPT`, `partId`, `kdCapture`, `skdCapture`, five keep-lists used when a part is replaced,
  history, snapshots, Layers, the play strip's requests, and the signature and request builders.
- The server has about 12 file caches (`render.cached` and its `-f`, `-t`, `-b` suffixes, `cl-`, `os-`, `bn-`, `rk-`,
  `sk-`, `sl-`, `vc-`, `vcs-`, `-sh`) and 8 signature builders (`strip.part_sig`, `_skip_sig`, `_skip_vsig`,
  `_rack_sig`, `same_audio`, `vchop.chopper_fields`, the export's `fx_sig`, `slicetune.skip_fx_sig`).
- The kind table should list the settings a kind keeps (an allow-list), and mark worked-out fields such as `ctgt` as
  derived so they stay out of the dirty check.
- Some keys count fields the render never reads (every rack pad field, a rack's `pseed`, a straight groove on a
  slicer). Harmless; a merge should not change them by accident, since that would orphan cached renders.
- `slicer_live._layer_audio` is a second copy of the slicer's per-layer render. It merges with `skip_loop` in phase 5.

## Phase 1 (page)

- **The kind table.** `TK` in `studio.js` (just after `has`) declares every field of each kind once: the stem loop, the
  one-shot (also vox and pad, which differ in how they are dealt, not in what they keep), the drum rack, the Step
  Slicer, the Vocal Chopper and the Mix bus, with the every-track mix and effects fields shared. Each field has letters
  for what it is (P part, I about the part, S setting kept by "Save as default", C the track's own content, D derived, R
  runtime, K follows a new part) and, where it has one, its default. `tkF(kind, letters)` lists fields; `kindOf(x)` takes
  a slot id or a part. A test fails when save() writes, or a part holds, a field its kind does not declare.
- **Names.** What each kind is called (its name, its short form in a line of text, its icon, what it plays) is one list,
  `BL.KIND`, read by kind (`kindOf`, or `BL.kindAt(role, part)` for a part of a snapshot); the server's twin is `NAMES` in
  `mix/kinds.py` (`track_name`).
- **Read from the table:** undo (`partId`, now with a slicer's layers; `UNDO_OPT`), "Save as default" (`kdCapture` an
  allow-list of the kind's S fields; `kdFor` cleans an older default on read), the dirty check (`sig()` leaves out D
  fields; a working mix kept by an older page is still taken as saved), the four keep-lists used when a part is replaced
  (`tkKept`), and Duplicate (a copy of its own now, not sharing nested settings). The mix-level load is one copy, in
  `restore()`.
- **Save and history share one writer.** `mixNow` (what save() writes) and `snap()` (a track's ↶ ↷ history, and Layers
  through `lyPart`) build a part from the same pieces: `partHead` (what it is and where it plays), `partInst` (an
  instrument's pattern and settings) and `partShot` (a one-shot's sample and steps). Each keeps its own order and its
  own small differences (history: no `semis`, `legacyLoop` as true or false, its own copies of `steps` and `trim`, and
  `alt`), so a saved mix, an undo step and a layer are written exactly as before: `test_save_history_and_layers_write_the_track_as_before`
  holds the three writers as they were and compares, field for field and in order, for every kind as dealt and as set.
- **Kind guesses.** A part's kind told by its shape is two predicates beside `has`: `isRk(p)` (a drum rack: its pads)
  and `isSk(p)` (a Step Slicer or Vocal Chopper: its loops); `skIsVC(p)` is `isSk` of vocals. `kindOf`, `has`,
  `rackPads`, `skipLoops`, `skVarOut` and about 75 guards and branches across the mixer read them in place of `p.pads`
  and `p.loops`. `isOS(id)` is `kindOf(id)` in the three one-shot kinds.
- The three bugs phase 0 found are fixed and their expected failures are gone.

Left as they are, and why:

- **`sig()`'s part list** is positional and versioned: a saved mix's `savedSig` is compared with it, so any change in
  what it lists or in what order marks old mixes unsaved. Its D fields already come from the table.
- **`splitKits`'s copy list** migrates mixes from before v3 (a kit's Tops row): a historical shape that must not grow with
  the table.
- **`skdCapture`** is the per-stem slicer default ("Save as default for bass slicers"), in the server's own shape
  (`count`, `n`, `res`, `run`, `density`, `db`, `fx`, `var`) and compared as text to tell an untouched slicer. Taking its
  lists from the table would change what the server stores.
- **The signatures twinned with the server** (`BL.skipSig`, `BL.rackSig`, `BL.sameAudio`, `BL.partSig`, `renderKey`,
  `lyKey`): their text must not change, and BLEND has its own shape predicates (`BL.isRack`, `BL.isSkip`, `BL.isShot`,
  with a `track == null` guard the mixer's do not have). Reading the table there adds risk and nothing else.
- **`undoNote`'s `bare()`** strips three fields from the undo text by pattern (`imp`, `align`, `ck`). Taking "every I
  or D field" from the table would also strip a song's name or bars, which undo counts today.
- **`.sample`** is read for the sample itself nearly everywhere (to fetch, conform, label or star it); the few places
  that ask "is it a one-shot" by it (an outcome record, a new one-shot keeping the old one's steps) read it on purpose:
  a part's kind there is what it holds. `role(id)==='skip'` means a slicer slot of either kind (a chopper's role is
  skip) and stays as it is; `role(id)==='rack'` is the slot's kind already.
- Signatures are unchanged. `partSig` and `strip.part_sig` are twins, so a rack's `fill`, `vary` and `drift` or a
  `bounce` go in on both sides at once. `half` is the fade editor's snap, not heard, so it is right that no signature
  has it; a speed change moves `k`, `off` or a layer's `k`, which `sig()` already counts.

## Phase 2 (page)

- **Sliders (since).** `TR.num` is a slider of its own now, in `static/mx-slider.js`: under the pointer, sideways only, wide in the
  editors and opened over a number in a header. What makes it heard as it moves is `static/mx-live.js` (pitch and Tune: a stand-in, then
  renders) and `static/mx-rooms.js` (the reverbs' rooms, made in a worker). `skNum` keeps `TR.numGestures`. The `TR.num` column below is
  how it was.
- **One number widget.** `TR.numGestures(root, A)` holds the drag number's gestures once (press, drag up or right with
  a 3 px threshold, a click that types a value 280 ms later so a double-click can still reset, double-click, arrow keys,
  Esc while dragging) and `TR.typeBox` the box a value is typed into. `TR.num` (on `#list`) and `skNum` (on the whole
  document) each pass what their kind of number does. The two still differ, each kept as it was, for a later choice:

  | | `TR.num` | `skNum` |
  |---|---|---|
  | Value | a number in a range, set on the part (live as it moves for most) | an index over named values; a `change` event on release, as the select it replaced |
  | Drag | the whole range over 220 px or 3 px a step, whichever is longer; ⇧ five times finer | 24 px a value; ⇧ 120 px |
  | Arrow keys | ↑ ↓ | ↑ → up, ↓ ← down |
  | A click | types a number (a comma is a decimal point, the step rounds it); none on numbers that name their values (a note, a time, Warble's length) | types a value, its name, or a number at its end; anything else is ignored |
  | Double-click | its default, or the field's own reset (a band of the EQ) | its default |
  | Esc while dragging | also cancels a click about to type, and puts a band of the EQ back | no more than the value |
  | Listens on | `#list` | the document |
  | Look | a level line under the number; its label when one is given; aria values are the range | no level line; its label only when asked; aria values are 1 to the count |

  Neither has a wheel gesture.

- **One device card.** `TR.card(key, body, on)` is the `trdev` card (dimmed `mxoff` when off) for the effects dock, the
  pitch and Variations docks of the slicer and chopper, Tune, and the Mix bus.
- **One track header.** `trSM` (solo and mute), `trVol` (the volume) and `trHist` (↶ ↷, what it steps through) are
  written once for the four row builders: the stem and one-shot row, the rack's, the slicer's and the chopper's. The
  rows keep their own sources, numbers and buttons.
- **"Save as default"** stays two features: `kdCapture` (every kind, from the table) and `skdCapture` (the per-stem
  slicer default, see above). `mxsldefault` is reachable: the slicer's ⋯ menu offers "Save as default for … slicers"
  (not on a chopper), and `tests/test_slicer_defaults.py` uses it.
- `tests/test_page_parts.py` pins the two numbers' gestures, the header's parts on every kind, and the device cards.

Notes for phase 3 (splitting `studio.js`):

- The Mashup is one block (`{let apiBusy=0, ...}` to the `window.CRATE` exports) whose function declarations are hoisted
  through it: a redraw can run code far below the line being executed (Layers says so). A split file has to be loaded
  before anything can call it, or be reached through hooks set at init, as `TR.init(hooks)` does.
- Natural seams, each a run of lines with few ties out: the rack (`rackPads` to `rkSetCond`, the saved beats, the kit
  finder), the Step Slicer (`skFrom` to `skipTick`, the lane and grid, `skSetCond`, the Variations dock), the Vocal
  Chopper (the block after the slider gestures: `vcTick`, chops, keys, Record), melody (`md*`), Variations (`skVar*`,
  `skTrack`, `skScope`, `skCondAt`), Layers (`ly*`), the Open dialog, and the save, undo and history core (`TK` to
  `restore`, `snap`, `hpush`, `hgo`).
- Shared hooks nearly every piece needs: `MX`, `role`, `kindOf`, `isRk`, `isSk`, `skIsVC`, `has`, `save`, `draw`,
  `sync`, `hpush`, `api`, `AC`, `barLenM`, `toast`, `esc`, `TR`, `BLEND`, and the `CRATE` exports the tests read.
- Risky: `const` names used above their line by hoisted functions (`skFrom` is declared, not const, for that reason;
  `isRk`, `isSk` and `TK` are consts near the top, so they are safe only while they stay there); two local names
  `kindOf` that shadow the kind function (a parameter of `acceptAudio`, and the list number's own helper); the
  test hooks on `window.CRATE` (tests reach many internals by name).

## Phase 3 (page)

Five parts of the Mashup are files of their own. No change to what the page does or shows.

| File | What it holds | Lines |
|---|---|---|
| `static/mx-open.js` | the Open dialog (`mxo*`) | 71 |
| `static/mx-layers.js` | Layers (`ly*`, `rateHTML`) | 127 |
| `static/mx-rack.js` | the drum rack: `rkSet` to `rkSetLen`, the row, saved beats, the kit finder, its listeners | 436 |
| `static/mx-melody.js` | a vocals slicer's melody and Pitch editor (`md*`, its numbers and edits) | 127 |
| `static/mx-variations.js` | the Variations editor: `skScope`, `skCondAt`, `skVaryHTML`, its numbers, `skSetCond`, `rkSetCond`, `skSetTrackVar` | 125 |

`studio.js` is down from 9,587 lines to about 8,770.

**How the page loads them.** Browser.html is written into the library by `digitalcrate build` and served from there.
It lists the parts before studio.js (`browser.STUDIO_PARTS`, `studio_scripts`), as plain script tags, in order. A page
built before them has studio.js alone; the server adds the tags as it serves such a page (`serve.py`, the page's end is
read to tell), so it needs no rebuild. The parts only define functions, so studio.js then runs exactly as before. From
the Mashup block to the end of studio.js is `MASHUP.main`, run at the end of the file. Should the parts be missing (an
older page from a server that was not restarted), studio.js asks for them itself (in order, while the page is still
parsing) and runs `MASHUP.main` once they are in; that is a few milliseconds later than usual, so it puts back the tab
the page was on, which a redraw meanwhile would have stored as the list's. Every file under `static/` is served at `studio/` with an ETag and
asked about on each load, and ships with the package (`static/*`).

**The hook pattern.** A part is one function on `window.MASHUP`. Its parameters are what it needs of the Mashup, by
name; it returns what the Mashup calls. Inside, the code is the code as it was, line for line:

```js
(window.MASHUP=window.MASHUP||{}).open=function({MX,dirty,openSaved,refreshSaved}){
 ...the code as it stood in studio.js...
 return {mxoPlace,mxoClose,mxoOpen};
};
```

and studio.js calls it where the code stood, so its consts and listeners are made at the same moment as before:

```js
 const {mxoPlace,mxoClose,mxoOpen}=MASHUP.open({MX,dirty,openSaved,refreshSaved});
```

Rules that keep it the same:

- The Mashup's function declarations are hoisted through the whole block; a part's functions are consts from its call.
  So a part is called before anything that runs as the page loads can reach it. Layers is called before the rack
  (which reads it) and before the first draw (the reload's `render()`), not where it stood.
- A hook is passed as it is when it is a function declaration or a const already set at the call. A function const set
  later, or a part called later, goes in as `name:(...a)=>name(...a)`: the same call, the same error if it came too
  early (the rack's `skFromName` and `rkSetCond`). Data set later cannot be a hook: move the call or leave the code.
- Globals of the page (`$`, `S`, `st`, `toast`, `esc`, `AC`, `BLEND`...) are seen as they are; only the Mashup's own
  names are hooks.
- `rackPads` stays in studio.js: the dirty check and restore read it while the page loads, before the rack's call, and
  what that does then (it runs, or fails on `rkSet`) must not change.
- Since the Mashup is now a function, its function declarations are no longer properties of `window` (sloppy-mode
  functions in a top-level block were). Nothing read them that way.

**Adding a part.** Cut a run of whole statements; put them, unchanged, in `static/mx-<name>.js` inside
`(window.MASHUP=window.MASHUP||{}).<name>=function({hooks}){ ... return {exports}; };`. The hooks are the Mashup names
the code uses, the exports the names of the part the rest uses. Call it in studio.js where the code stood (earlier if
something run at load reaches it), add the file to `STUDIO_PARTS` (browser.py) and to the list at the end of studio.js,
in the same order. `tests/test_fix_js.py` checks that the lists match the files and that each part parses and is
called.

Not moved, and why:

- **The Step Slicer and the Vocal Chopper.** The reload's first draw reaches a slicer's row before the slicer's consts
  are set (`skStem`, `SKT`, `SK_PLENS`), and fails there, quietly (the next draw shows it). Moving the slicer would
  change which code runs in that draw. The chopper shares `var` names with the core (`VC_START` is set through
  `CRATE.vcStart`; `VC_RECORD` and the others are read above their line), and the slicer's defaults (`skd*`) are read
  at load. Each needs its load order made explicit first.
- **The Variations model** (`skCond`, `skTrack`, `skVarOut`, `skVarSig`, `skVarOn`, `skVarNow`, `skPassOf`): save and the
  dirty check read it at load, and `skVarOut` reads `SK_PLENS` before its line; it stays with the slicer.
- **The save, undo and history core** (`TK` to `restore`, `snap`, `hpush`, `hgo`): everything reads it; it is the
  Mashup itself.
- **BLEND and TR** are already self-contained blocks (about 1,800 and 1,500 lines) that run as studio.js loads. They
  could be loaded before studio.js the same way; left for a later step, since they hold no conflicts with the parts.

## Phase 4 step 1 (page)

One pattern model, `PAT`, in `static/mx-pattern.js` (a part as phase 3 made them: `MASHUP.pattern(hooks)`, called in
studio.js just before the rack, which uses it; listed in `STUDIO_PARTS` after `mx-rack.js`). It needs no page. Nothing a
user sees, hears or saves changed, and nothing the server is sent.

**The model is a view, not a storage format.** `PAT.of(p)` reads any pattern kind's own fields and never writes them;
`PAT.set(p, pat)` writes back into the same fields, place by place, only what differs, each field the way the kind's own
edits wrote it. So `PAT.set(p, PAT.of(p))` changes nothing, whatever shape the fields are in, and the kind's tidy
(`skChanged`, `rkChanged`) still runs after an edit, as before. Saved mixes, snapshots, defaults, undo and the server's
requests are unchanged field for field.

```js
PAT.of(slicer) ->
{kind: 'slice', cyc: 16, steps: 16, res: 16, rows: 4, mono: true,
 hits: [{s: 0, len: 1, lane: 0, v: 1, chop: 7},                    // layer 0 plays chop 7 at step 0 (its order)
        {s: 2, len: 1, lane: 1, v: 1, chop: 2, cond: {ab: [1, 2]}}], // a rule (the Variations) on the hit
 keep: {'1': {cond: {w: 0.5}}}}                                     // a step's rule waiting for its note to come back
PAT.of(chopper).hits[0] -> {s: 0, len: 2, lane: 3, v: 1, conds: [null, {w: 0.5}]}  // a note: its steps, a rule a step
PAT.of(rack).hits[1]    -> {s: 8, len: 1, lane: 0, v: 0.6, flam: 1}                // pad 0, its strength and a flam
PAT.of(oneShot).hits[1] -> {s: 6, len: 1, lane: 0, v: 1, gate: 0.5}       // (v: its strength since phase 4 step 3)
```

- `kind`: `shot` (one-shot, vox, pad), `rack`, `slice`, `chop`. `cyc`: steps a cycle. `steps`: the steps the grid edits
  (a slicer's or chopper's sequence as stored, which an old mix can have longer or shorter than its cycle; the cycle for
  the others). `rows`: lanes (layers, chops, pads; 1). `mono`: one hit a step at most, a hit put down takes its step
  from any other lane (one-shot, slicer, chopper); the rack's lanes are independent.
- A hit: `s`, `len` (a chopper's note; 1 elsewhere), `lane`, `v` (a rack pad's strength; 1 elsewhere: the slicer's and
  chopper's accents, `acc`, stay a step's own and are not on hits), and what the kind keeps on a hit: `cond`, `chop`
  (a slicer layer's order there), `flam`, `pin` (a take), `gate`, `conds` (a chopper note's rules, one a step).
  `tie` (given to `set` only): the hit goes on with the note of its lane that ends right before it.
- `keep`: what waits at a place with no hit, by place (`'s'`: a step's, on a mono grid; `'lane:s'`: a lane's): a
  step's rule, a layer's re-cut chop, a pad's strength, flam, pin or rule, a one-shot's gate. A hit put on a place takes
  what waits there (as the old edits left it in the fields). A field left out of a hit or of `keep` is left as stored.
- The edits are the model's: `PAT.remove`, `move`, `duplicate`, `copy`/`paste` (a clip: `{n, hits: [{o, lane, start,
  …fields}]}`), `add`, `resize` (a chopper note's length), `run` (the note at a step), `shift` (how far places can move),
  `lanes` (a mono grid's lane a step). Each takes a pattern and places (a mono grid's steps, or `'lane:s'`) and gives
  `{pat, sel}` or null. They work on cells (a lit step of a lane, with whether a note begins there), which is how the
  slicer's and chopper's code worked before, so the chopper's note rules (a piece of a note moved begins its own note; a
  note cut at its head by another of its chop joins it; a resized tail stops at the next note) are the same.

**What moved onto it.** The Step Slicer's and Vocal Chopper's grid: `skGrid(id)` is now `{p, pat, rows, steps, at(s),
run(k)}` (studio.js 7608), and every edit goes through `PAT` and `skPut` (7611): `skRemove`, `skMove` (its clamp
`skDelta` is `PAT.shift`), `skDuplicate`, the new `skAddAt` (a click or double-click on an empty cell), `skToggleAt`
(a double-click), `skPaste` (8477 to 8490), `vcResize` (8503), ⌘C (`MX.skClip` is now `PAT.copy`'s clip). The
gestures (8509 to 8547: the marquee, ghosts, pointer down, move and up, the double-click and the keys, and ⌘A at 8379)
read the grid through `g.at(s)`, `g.steps` and `g.run(k)`, not `p.seq`. `vcRunAt` is gone (`PAT.run`). The one-shot's
plain click (7095) and the rack's plain click (mx-rack.js 361) turn a step on or off through `PAT.add`/`PAT.remove`.
`CRATE.PAT` and `CRATE.skGridEdit` (the grid's edits by name) are test hooks.

**Not moved, and why.** Code that rewrites a whole pattern at once still writes the kind's fields directly: Generate
(`skGenerate`, `skGen`, `vcGen`, `rkGenerate`, `rkSetSeq`), density (`skDensPut`, the density input), a slicer's length
(`skSetLen`), step size (`skres`), layer count and a layer taken out, a deal or a new part, a bounce, a chopper's chop
edits (`vcCommit` and Clear or Find chops remap `seq`), Record (`vcKey`, `vcRelease`), the melody's repeats (mx-melody.js
122, which still reads `skGrid(id).arr`, the sequence itself), and the rack's modifier clicks, wheel, copy and paste
steps, clear, starter, length, saved beats and kit swaps. Drawing (`skipRow`, `vcRow`, `rackRow`, the one-shot row) and
the play clocks (`skipTick`, `vcTick`, `rackTick`/`rkPlan`, `osTick`) still read the fields: they are per kind and hot,
and step 2 replaces the drawing anyway. Each of these can move to `PAT` without a change to what it writes.

Pinned before the move, in `tests/test_pattern_model.py`: every gesture of the slicer's and chopper's grid (a click,
⇧ and ⌘ clicks, double-clicks, drags across rows and steps, ⌥ copies, partial notes, resizing one and two notes,
marquees, Backspace and Delete, ⌘C ⌘V, ⌘D, ⌘A, Esc, arrows and ⇧ arrows, ⌘Z), the rack's clicks (⇧ ⌥ ⌘, the wheel)
and the one-shot's (⇧), each from a set pattern, as a hand does it (`pattern_grid_pins.json`: the saved pattern and the
selection after); and 320 edits on seeded random slicer and chopper patterns (`pattern_edit_corpus.json`), both
recorded from the page before the move (`PAT_RECORD=1` records them again). The model's own tests: every kind read and
written back is left as it was (odd shapes: empty, unsorted and doubled steps, steps past the cycle, rests as null, a
step on a layer or chop that is gone, orders short, long and broken, rules as a dict or longer than the cycle, notes
unmarked or marked wrongly, takes and pins, waiting strengths, every step size, several bars), a pattern written into an
empty part reads back the same, and the edits on a rack and a one-shot.

### The survey: pattern shapes and every place that reads or edits one

| Kind | Stored shape | Notes |
|---|---|---|
| One-shot, vox, pad | `steps`: 16ths from the cycle's start (kept sorted by the click; a new sound keeps the old one's); `gate`: `{step: 0.5 \| 0.25}`; `n` bars, `every`, `hold`, `pr` (pitch areas over steps) | Always 16ths |
| Drum rack | per pad: `steps`, `vel` `{step: v}` (only under 1), `flam` [steps], `pins` `{step: take}` (with `takes`, `order`, `seed`), `cond` [rule a step]; rack `n` bars, `every`, swing, humanize | Several pads a step |
| Step Slicer | `seq` [layer a step, -1 rest], `n`, `res` (8, 16, 32), `cond` [rule a step, kept on empty steps], `acc` (Generate's accents a step), a layer's `order` [chop a step], `pitch` (the melody, `plen` bars) | One layer a step |
| Vocal Chopper | `seq` [chop a step], `nst` [1 where a note begins; dropped when no note begins right after one of its chop], `cond`, `ccond` (a chop's rule), `acond`, `acc`, `wauto` (the wheel a step), `pitch` | A note is a run of one chop |

Edit sites (studio.js unless named; lines as of this step):

- **One-shot:** the row's step buttons `data-mxstep` (6810, drawn), a click and ⇧-click (7095), its length (`mxlen`, 7213:
  steps past it dropped), a new sound keeping the steps (6494), the waveform's hit marks (6693), the play clock (`osTick`,
  6146), the server (`shotSig` 3076, the `api/stems/shotloop` request 3099), save (`partShot`, 5848).
- **Rack (mx-rack.js):** `rkStarter` (31), `rkKeepPlaced` (62), `rkSetLen` (133), the lane (`rackRow`, 155; its cells
  `data-rkstep` when tall, 166) and the Edit grid (291), the click with ⇧ strength, ⌥ flam, ⌘ pin (361), the wheel and ⌥
  wheel (394), a pad's copy and paste steps (373, 374), clear (345), Generate (`rkGenerate` 330, `rkSeq` 324, `rkSetSeq`
  327), saved beats (`rkBeatPads` 185, use pattern 189), a sketch's drum lane (427), slices (`rkSlice`, 307), its rules
  (`rkSetCond`, mx-variations.js 99; `rkCondOf` 109), the play clock (`rkPlan` 115, `rkPasses` 106, `rkVar` 111,
  `rackTick` 125), undo (`rkChanged`, 130), save (`rackPads`, studio.js 7250), the server (`BL.rackSig`, 2662).
- **Step Slicer and Vocal Chopper:** the grid (above), the rows (`skipRow` 8415, `vcRow` 8250), selection paint
  (`skPaintSel` 8491) and the density's repaint (`skPaintCells` 8562), Generate (`skGenerate` 7557), tidy (`skTidy` 7558,
  `vcNstTidy` 7567, `skCondTidy` 8475), density (`skDensPut` 8285, 8563, 8565), length (`skSetLen` 8466), step size (8575),
  layer count (8567) and a layer taken out (7759), a deal (7771), a bounce (8633), its rules (`skSetCond`, mx-variations.js
  89), the melody (mx-melody.js), the chopper's chops (Clear 7994, a commit remapping `seq` 8022), Record (8168, `vcRelease`
  8172), the play clocks (`skipTick` 7803, `skLayerAt` 7674, `vcTick` 8150, `vcPassOf` 8076), undo (`skChanged` 8471),
  save (`partInst` 5847), the server (`skipReq` 7509, BLEND's `api/stems/skiploop` request 3097, `BL.skipSig` 2659).

How the grids differ in gestures today:

| Gesture | Step Slicer | Vocal Chopper | Drum rack (tall lane or Edit) | One-shot |
|---|---|---|---|---|
| Click an empty cell | puts the step (selected) | puts a one-step note (selected) | puts the hit | puts the hit |
| Click a lit cell | selects it (⇧ ⌘: add or drop) | selects the whole note | takes it out | takes it out |
| Double-click | lit: out; empty: in | the same | (two clicks) | (two clicks) |
| Drag a lit cell | moves the selection, rows and steps, ghosts; ⌥ copies | the same, notes; the right edge drags the length | none | none |
| Drag from an empty cell | marquee (⇧: adds) | the same | none | none |
| ⌘C ⌘V | steps (at the playhead while playing) | notes | a pad's whole steps, "copy steps" and "paste steps" buttons | none |
| ⌘D, ⌘A, Esc, Backspace or Delete | yes | yes | none | none |
| Arrows | rows and steps; ⇧: a step | rows and steps; ⇧: a bar | none | none |
| Modifiers on a click | add to the selection | the same | ⇧ strength (1, 0.6, 0.35), ⌥ flam, ⌘ pin a take | ⇧ gate (all, 1/2, 1/4) |
| Wheel | none | none | strength; ⌥: chance | none |
| Selection | `MX.skSel` (steps), focus in the lane for keys | the same | none | none |

What step 2 should do (one-shots and the rack on the slicer's and chopper's grid):

- Draw every pattern grid from `PAT.of(p)` and give the gestures a grid object as `skGrid` now is (`{p, pat, rows,
  steps, at, run}`), from the part's kind, not from `p.seq`. The gesture code (8509 to 8547) is already kind-free except
  for three places that ask `skIsVC`: a note's selection and its right edge (needs `len > 1`: the chopper's), ⇧ arrows
  (a bar on the chopper, a step on the slicer) and `skPaintSel`'s time band. Make those a kind's option.
- The rack is not mono: its selection must be places (`'lane:s'`, as `rkSetCond`'s keys are `lane*1024+s`), not steps;
  `MX.skSel.steps` holds steps today. `PAT`'s edits already take places on a rack (`tests/test_pattern_model.py`
  `test_the_edits_work_on_a_rack_and_a_one_shot_too`), and a move or paste on a rack replaces only its own lane's hit.
- Keep the rack's and one-shot's click meanings or change them on purpose: today a click on a lit rack step takes it out,
  where the slicer's selects. The modifiers (⇧ strength, ⌥ flam, ⌘ pin, the wheel; the one-shot's ⇧ gate) are field
  edits on a hit: `PAT.of`, change the hit, `PAT.set`. The rack's whole-pad copy and paste can stay as buttons.
- A pin names a take of its own pad; a hit moved to another pad keeps its number (decide: drop it, or keep it when that
  pad has as many takes). A one-shot's gate moves with its hit.
- `skDuplicate` and paste on the rack keep `vel`, `flam` and `pin` (the clip carries every field but a slicer's chop).
- Undo: each edit ends in `skEdited` (slicer, chopper) or `rkChanged` (rack) or `save();markSave();draw();refits()`
  (one-shot); keep each kind's.

## Phase 4 step 2 (page)

The drum rack's grids (the tall lane and the Edit grid) and a one-shot's steps (one-shot, vox, pad) take the Step
Slicer's and Vocal Chopper's gestures, through the same code: the first change a user sees in this project.

**What a user can do now, on the rack and a one-shot:** a marquee (a press on an empty step or a hit not selected that
moves 6 px or more; on the rack ⇧ or ⌘ adds to the selection), ⌘A (the grid has the focus), Esc, a selected hit dragged
to move the selection (on the rack across pads too; ⌥ copies), ⌘C ⌘V (a clip of the grid's own kind: `MX.rkHits`,
`MX.osHits`; the slicer and chopper keep sharing `MX.skClip`), ⌘D, Backspace or Delete, ← → a step, ⇧← ⇧→ a bar, and
on the rack ↑ ↓ a pad. The selection is drawn as the slicer's (`sel`: the same tint and outline; `ghost` and `moving`
while dragged). Each of these is its own undo step.

**Kept as it was:** a click on a lit step takes it out, on an empty step puts a hit, at once (the click is the rack's
and the one-shot's own click handler, on release; nothing waits for a double-click, and two quick clicks are on and
off). ⇧ strength, ⌥ flam, ⌘ pin and the wheel (⌥: chance) on the rack, ⇧ gate and the ⇧-drag of a pitch area on a
one-shot, the rack's copy steps and paste steps buttons. Each modifier click and the wheel keep the selection; a plain
click drops it. Save, snapshots, undo and the server's requests are unchanged in shape: every edit is `PAT.set`.

**The click and the drag.** A press on a cell starts the gesture at once (`pointerdown`), and only a move of 6 px
(the slicer's 4) makes it a drag: a marquee, or, from a selected hit, a move. A press that never gets that far does
nothing of its own; the browser's click that follows is the step's toggle, as before. When it was a drag, the click
that ends it is swallowed (`MX._pgDrag`, a capture listener on the list, cleared on the next tick, as the one-shot's
pitch-area drag does with `MX._prDragged`), and the track is selected as that click would have. So clicks are never
delayed and a hand's wobble under 6 px stays a click. A one-shot's ⇧ press is left to the pitch area and the gate.

**The kind options** (`PG_OPT` in studio.js, beside `pgGrid`): `cell` (the cells' data attribute; `one`: `'id:step'`),
`slop` (4 or 6 px), `clip`, `done` (how an edit is kept: `skEdited` for the slicer and chopper; `rkChanged` or the
one-shot's save and redraw, each after `UN.t=0`), `tap` (a click toggles; the keys Esc, Delete and the arrows act on a
selection only; a press selects nothing), `notes` (the chopper: whole-note selection and the right edge's length),
`bar` (⇧ arrows by a bar: chopper, rack, one-shot), `band` (the chopper's time band in `skPaintSel`) and `shift` (a
one-shot's ⇧ press is not a marquee's). These replace the three `skIsVC` checks step 1 found.

**The code.** `pgGrid(id)` is `skGrid` for every pattern kind (`{p, pat, o, rows, steps, at, on, place, pos, lit, all,
inside, run}`); `skGrid(id)` is `pgGrid` for a slicer or chopper only (the melody and the slicer's ⌘A use it). The
selection, `MX.skSel`, holds places: a mono grid's steps (as before, so the slicer's pins are unchanged), a rack's
`'pad:step'`. `skPut`, `skRemove`, `skMove`, `skDuplicate`, `skPaste`, `skPaintSel` and `vcResize` take any grid. The
gestures find a cell by `[data-skcell], [data-rkstep], [data-mxstep]` and its box by `[data-sklane], [data-pgrid]`: the
rack's tall lane (`data-pgrid="id"`), its Edit grid's rows (a new wrapper, `.mxrkgrid`, `data-pgrid="id:e"`) and a
one-shot's `.mxsg` (`data-pgrid="id"`); each box takes the focus on a press (tabindex -1, not a tab stop) and keeps it
through a redraw (`TR.retainFocus`). The keys act only when the focus is on the box or a cell (a pad's own controls in
Edit keep theirs). A rack's selection lasts while only the grid, a step's modifier clicks and the wheel change the rack:
any other `rkChanged` (generate, clear, a pad taken out, a new length, a kit swap) drops it (`MX._pgKeep`).

**What travels with a moved rack hit:** its strength, flam, pin and Variations rule (`PAT.move` clones the cell). A pin
names a take by number, so on another pad it plays that pad's take of that number (`takeIdx` clamps to its last), or
the pad's own sample when it has no takes; `rackPads` saves pins only on a pad with takes, as before, so there the pin
lasts until the mix is saved and opened again. A pad's takes list is the pad's own and stays. A one-shot hit takes its
gate.

**Left off:** resize on the rack and a one-shot (a hit there is one step long; `notes` is off); double-click as a
toggle there (two clicks already are on and off); the Variations dock does not yet narrow to a rack's selection
(`skScope` reads every hit, as before). Selection after an undo on the rack or a one-shot may name places that changed;
an edit only acts on lit places, so a stale one is harmless.

**Tests.** `tests/test_pattern_grid.py`: each gesture on the rack (the tall lane and Edit) and on a one-shot, with the
saved form and one undo step; fast clicks and a wobbling click still toggle. The step 1 pins all pass unchanged.

**What step 3 (one Generate wrapper, so one-shots get density, run and accent) needs to know:**

- Generate rewrites a whole pattern; on the rack it should drop the grid's selection (any `rkChanged` without
  `MX._pgKeep` does), and on a one-shot it should do the same (`MX.skSel=null` when `MX.skSel.id` is the track), as the
  slicer's does.
- A one-shot has no `run`, `density`, `rseed` or `acc` fields today; adding them means new fields in the kind table
  (`TK`, S letters for "save as default"), in `partShot`, in `shotSig` and the `api/stems/shotloop` request, and in
  `sig()` only with care (its list is positional). `PAT.of` reads a one-shot as one lane, mono, `res` 16, so
  `STEPGEN.pattern({voices: 1, ...})` and `nest` fit it as they fit the rack (`rkPattern`, `rkDensity`).
- The rack's `rkPattern`, `rkSeq`, `rkSetSeq` and `rkDensity` and the slicer's `skGen`, `skNest`, `skDensPut` are the
  three wrappers to fold. Accent is the slicer's and chopper's `acc` (a step's own, not on PAT's hits); the rack's
  equivalent is its strengths (`vel`, a hit's `v`). A one-shot accent would need a per-step strength, which a one-shot
  does not keep today (no `vel`; its hits are planned at the track's level), on the page and in `mix/loops.py`
  `oneshot_loop`.
- Undo: a Generate press is one step; the rack's and one-shot's `PG_OPT.done` set `UN.t=0`, Generate should too.

## Phase 4 step 3

One Generate for every pattern kind, and one-shots (one-shot, vox and pad) get it, with a strength a step.

**What a user can do now, on a one-shot, vox or pad track:** the header has the chopper's Generate group: **density**
(25% at first), **run** (2 to 4 steps at first), **Accent** (50) and **Generate**, all drag numbers (`TR.num`). A press
writes a new pattern, as its own undo step (`UN.t=0`), and drops the track's grid selection. The density nests along
the last press's pattern; Accent sets every hit's strength again from that press's accents. **Scrolling** over a step
sets its strength a tenth at a time, as on the rack (down to nothing takes the hit out; up on an empty step puts a hit
at 0.1). The wheel was free on a one-shot (⇧-click is its gate, ⇧-drag a pitch area); the selection stays, as the
rack's wheel keeps it. A softer hit is drawn fainter (`--v`, the rack's look). On a pad with hold, the run is how long
each hit holds. Nothing changed for the rack, the Step Slicer or the Vocal Chopper.

**The wrapper** is `static/mx-generate.js` (a part: `MASHUP.generate({MX, PAT, skDens})`, called in studio.js after
`PAT` and before the rack; in `STUDIO_PARTS` after `mx-pattern.js`). `GEN.kind(name, options)` takes a kind's options
by `PAT.kind`'s name; `GEN.pattern(p, seed)`, `GEN.nest(p, seq, pat, dens)`, `GEN.fresh(p, seed)` (a press's sequence),
`GEN.make(p)` (a press's change, not kept: a chopper's new chops run it in their own step), `GEN.press(id)` and
`GEN.density(id, d)`. Every kind works on one line of steps (a voice a step, -1 a rest) and STEPGEN; the options say
how a kind differs:

| Option | Rack (mx-rack.js) | Slicer, chopper (studio.js) | One-shot (studio.js) |
|---|---|---|---|
| voices, ok, onsets | pads, not muted, its kind's starter | layers, `skOk`, `skOnChops`; chops, always, `vcOwnStep` | 2, always, none |
| run, dens | `skRun`, `skDens` | the same | `[2, 4]`, 0.25 when unset |
| ready, can | with pads | slicer always; chopper with chops | always |
| shape, fill | | | a hit where the voice changes; fill 0 (no rest filled past the pattern) |
| thin, alone, after | none (no pattern: the setting waits) | `skDensify`; `skipRandom` (slicer), `skDensify` (chopper); never empty (chopper) | none |
| read, write | `rkSeq`, `rkSetSeq` | `p.seq` | `p.steps`, through `PAT` (new hits at the press's strength) |
| put, feel | pads' steps, full strength, no flams or pins; starters without STEPGEN | `p.seq`, no `nst`, `vcFeel` | through `PAT`: every hit new, at its strength, no gates |
| done | `rkChanged` | `MX.skSel=null; skChanged` | `UN.t=0` on a press; selection dropped; save and redraw |

It replaced the rack's `rkPattern`, `rkGenerate` and `rkDensity`, and the slicer's and chopper's `skGenerate`,
`skPattern`, `skNest`, `skGen`, `vcPattern`, `vcGen` and `skDensPut`'s body (it is `GEN.density` now), and two dead
listeners for a density slider no longer drawn (`data-skdens`). `rkSeq`, `rkSetSeq`, `vcFeel`, `skipRandom` and
`skDensify` stay as each kind's own. `CRATE.skGen`, `CRATE.vcGen` and `CRATE.GEN` are test hooks.

**Through PAT where lossless:** only the one-shot writes through `PAT`. The rack's press and density, and the slicer's
and chopper's, keep writing their fields directly: `PAT.set` would keep a rack's rule differently, leave stale
strengths that `rkSetSeq` cleans, and give a hit put on a place what waits there, so a rewrite through it is not the
same rewrite.

**The one-shot's new fields** (`TK_SHOT`): `vel` (C: `{step: strength}`, the rack's shape, only lit steps under 1),
`density`, `run`, `accAmt` (S: "Save as default" keeps them) and `rseed` (C). Each is written only when set
(`osGenOut`, at the end of `partShot`), so a one-shot from before is saved, kept in history and Layers exactly as before
(`test_save_history_and_layers_write_the_track_as_before` holds its frozen writers with this one addition). Where the
strength reaches:

- `PAT`: a one-shot hit's `v` (a step field beside `gate`; a move, copy or paste carries it; a hit taken out takes it).
- The page's player: `osTick` passes it to `osHits`/`osHit`, a gain on the hit's envelope.
- `BL.shotVel(p)` (the strengths of lit steps under 1, or undefined) feeds `shotSig`, the `api/stems/shotloop` request,
  `BL.partSig` (`'vel'` at its end) and `partShot`; `sig()` pushes `'gen'` with the five fields only when any is set,
  so an older mix's saved signature still matches (no `MX._sigOld` needed).
- The server: `kinds.SHOT_VARS = ("vel",)`, in `shot_render`'s key (`sl-`) only when set, as `RACK_VARS`;
  `oneshot_loop` sets the hit's gain (after its fades, as `osHit` does); `strip.part_sig` adds `"vel"` only when set.
- The Live export: a one-shot goes to Live as its rendered pattern (`oneshot_loop`; one-shots have no MIDI form), so
  its strengths are in the part's audio at the gain the mixer plays: the rack's audio form (`rack_loop`) puts its
  strengths in the same way; its MIDI form uses `als.drum_velocity`. An editable one-shot form (a Simpler with notes
  at `drum_velocity`) would need its own calibration against a bounce. To check by ear: export a one-shot with soft
  hits and bounce it in Live against the mixer.

**Pins:** `tests/test_generate.py` holds the three wrappers as they were (`FROZEN`, line for line, on the page's
helpers) and, for 5 rack, 4 slicer and 4 chopper cases (seeds, cycle lengths, step sizes, a muted pad, pad kinds),
runs 11 steps each (a density before any press, Generate, density and run changes, a reroll) through `FROZEN` and
through the page's own controls with `Math.random` seeded alike: 143 steps, the same before and after the fold.
`tests/test_shot_strength.py`: the render with strengths, the cache key without them, the strip's signature, the Live
export's part.

**What step 4 (the slicer and chopper in files of their own) needs to know:**

- The slicer's and chopper's Generate options are `SK_GEN` and the two `GEN.kind('slice')`, `GEN.kind('chop')` calls
  (studio.js, where `skPattern` stood, after `skOnChops`); they move with the slicer and need `GEN`, `skOk`,
  `skOnChops`, `skDensify`, `skipRandom`, `vcChops`, `vcOwnStep`, `vcFeel`, `skChanged` and `MX`. They run at load,
  so `GEN` must exist first (it is made before the rack). `GEN.make` is called by `vcAdopt`, `GEN.fresh` by
  `skRepair`, `GEN.press` by the `data-skrand` button, `GEN.density` by `skDensPut` (`TR.P.skdens`, `TR.P.vcdens`).
- The one-shot's options, its `TR.P` numbers (`osdens`, `osrun0`, `osrun1`, `osacc`) and its wheel are right after
  `MASHUP.generate`'s call, before the reload's first draw (`TR.num` needs them then); `osDens`, `osRun` and
  `osStrength` are function declarations for the same reason.
- `vcAccAmt` (the chopper's) is also the one-shot's Accent reading; it would need to stay reachable from the core.

## Phase 4 step 4

The Step Slicer, the pattern grid and the Vocal Chopper are files of their own, the way phase 3 made the others. Nothing
a user sees, hears or saves changed, but one thing: the first draw after a reload now shows the mix (below).

| File | What it holds | Lines |
|---|---|---|
| `static/mx-slicer.js` | the Step Slicer: `skFrom`, its saved defaults (`skd*`), the layers, chops and orders, the Variations model (`skCond`, `skTrack`, `skVarOut`, `skVarSig`, `skVarOn`, `skVarNow`, `skPassOf`), the tune engine (`SKT`), `skEmpty`, `skDensify`, `SK_GEN` and the slice and chop `GEN.kind` options, deal and roll, `syncSkip`, `skipTick`, `skipRow`, `skSetLen`, `skChanged`, the header's listeners (`skListen`: randomize, the layer menu, ×, die, the header numbers) and Bounce | 495 |
| `static/mx-grid.js` | the pattern grid, every pattern kind's since step 2: `pgGrid`, `skGrid`, `PG_OPT`, the selection (`skSel`, `skSetSel`), the edits (`skPut`, `skRemove`, `skMove`, `skDuplicate`, `skAddAt`, `skToggleAt`, `skPaste`, `vcResize`), `skPaintSel` and the gestures (`pgListen`) | 133 |
| `static/mx-chopper.js` | the Vocal Chopper: the `vc*` block (chops, material, bakes, keys, wheel, Tune, roll, row, its listeners and numbers) | 534 |

`studio.js` is down from about 8,860 lines to 7,783. The parts' files run in this order: `mx-open.js`, `mx-layers.js`,
`mx-rack.js`, `mx-pattern.js`, `mx-generate.js`, `mx-slicer.js`, `mx-grid.js`, `mx-chopper.js`, `mx-melody.js`,
`mx-variations.js` (`STUDIO_PARTS` and the list at the end of studio.js).

**Where they are set up.** Restore, save, the dirty check and the first draw all read the slicer and the chopper while the
page loads, so their parts are called before the saved mix is restored (studio.js, just before `skdLoad();kdLoad();`),
with what they need, in this order: `const L=$('list')` (moved up from the list's listeners), Layers (the slicer's Bounce
reads `LY_GROUPS`), the pattern model, Generate (the slicer's `GEN.kind` calls run as it is set up), the slicer, the
grid, the chopper, the melody and the Variations editor (the first draw reaches both). A function one needs from what is
set up later goes in as `name:(...a)=>name(...a)` (the slicer's `vc*` calls, the grid's `rkChanged`, Layers' `gProf` and
`snap`, the melody's `barLenM`). No part calls a hook as it is set up; each only defines, puts its `TR.P` numbers and
`GEN.kind` options in, and listens.

**Listeners keep their order.** Listeners on the same element and event run in the order they were added, and a few of
the grid's and the chopper's act on the same keys (Backspace on a chopper's lane: the chopper's own listener comes first
and may stop the grid's). So the grid's gestures and the slicer's header listeners are not added as their parts are set
up but by `pgListen()` and `skListen({VC_ALL,VC_NEW})`, which studio.js calls where that block stood, after the chopper's,
melody's and Variations' listeners, as before. The chopper's, the melody's and the Variations' own listeners are now added
before the core's (the list's click, change and key listeners, the splice and undo keys); each checked: they act on their
own data attributes and keys, which the core's do not, and none stops or reads another's event (the one shared flag, the
pressed button for a redrawn click, is set the same either way). Bounce's listener (a click on Use…) is added as the
slicer is set up, among document click listeners on other elements.

**Moved, not line for line.** The grid's gestures and the slicer's header listeners were one block; it is two, one in
each file, each inside its `*Listen` function. `VC_SLOW` and `VC_SLOW_MS` (the "reading these songs' vocals" note) moved
from the chopper's lines into the slicer's file, since the slicer's row shows it and the slicer is set up first; the
chopper takes them as hooks. The comment on the slicer's saved defaults went with `skdMap`. Every other statement is in
its file as it was, in its order.

**The first draw, a behavior change.** A reload on the Mashup tab draws the mix right away (`render()` in studio.js
after `TR.init`). Before, that draw threw at the first slicer or chopper row (`skStem` not set yet, the error dropped),
the list stayed empty and the next draw (a sync, soon after) showed the mix. Now every row is there at once. Pinned by
`test_a_reload_draws_every_track_at_once` (tests/test_page_parts.py), which fails on the code before this step.

**Checked.** A static pass over each new file: every free name is one the same code used as a page or browser global in
studio.js (none was a Mashup name), every hook is used, every returned name is defined. studio.js uses no new free name.
The load-order pass: nothing that runs while the page loads reaches a part's names before its call, and no part calls a
hook as it is set up.

**Stayed in studio.js, and why:**

- The save, undo and history core (`TK` to `restore`, `snap`, `hpush`, `hgo`), as before.
- Every kind's saved defaults (`kd*`) and `VC_START` (written by `CRATE.vcStart`, read by ＋ Vocal Chopper).
- `skNum` (the list number of the rack's, slicer's, chopper's and Variations' headers), its gestures and the range
  sliders' vertical drag (every slider on the page): shared widgets, at their place.
- `rackPads`: restore and the dirty check read it while the page loads, before the rack's call, which stays after the
  list's listeners for the same reason as above (its listeners keep their place). It could move with an early rack
  call, after the same check of the rack's listeners.
- BLEND and TR, as before.

**Tests that read page code as text:** `test_skip_empty_parity.py` (`skEmpty`, run under jsc) and
`test_slicer_tune.py::test_chops_cut_in_and_their_contour_as_the_page_does` (`skChopRuns`, `skReorder`, jsc) read
`mx-slicer.js` now. Those run under node (`test_chop_register.py`, `test_stepgen_lean.py`) read `slicetune.js` and
`stepgen.js`, which did not move.

**Adding a feature to the slicer or the chopper now:** work in `mx-slicer.js` or `mx-chopper.js`. A Mashup name the code
needs that the file does not have goes in its parameter list and in the call in studio.js (`MASHUP.slicer({...})` or
`MASHUP.chopper({...})`): as it is when it is set up before the call, as `name:(...a)=>name(...a)` when it is a function
set up later (the chopper's names in the slicer's call). A name the rest uses goes in the file's `return {...}` and the
call's `const {...}`. A new listener that shares an element and event with the grid's gestures or the header's goes in
`pgListen` or `skListen`; one of the chopper's own goes where its code is. Data (not a function) from a later part
cannot be a hook: put the code in the part set up first, or pass it to a `*Listen` function. `tests/test_fix_js.py`
checks the file lists and that each part parses.

## Phase 6: what was built

| What | Where |
|---|---|
| One Variations editor for one-shots, vocal one-shots, pads, the rack, the slicer and the chopper | `mx-variations.js` ("Phase 6: one Variations editor", below) |
| Feel (swing, timing, velocity) on one-shots, the slicer and the chopper, on top of the Master Groove | the Feel card in `mx-variations.js`; `mix/kinds.py` `shot_feel`, `feel_offset_gain` |
| Explore for every pattern kind: named ideas, heard beside yours in the mix, kept in one undo step. The Vocal Chopper has it once its chops are whole words | `mx-explore.js`, `mx-ideas.js` ("Explore's ideas") |
| Right behind the voice, one of Explore's ideas for a vocal or pitched one-shot: it answers where the mix's voice pauses | `mx-behind.js`, `mix/voice.py` |
| Shorter cuts of a vocal one-shot, one to four words or one held note | `mx-cuts.js` |
| Vary across snapshots: a part that is the same in several snapshots gets its own treatment in each | `mx-vary.js` |
| Beat 1 heard and moved, in Mashup and in Mixtape, for the song and not the mix | `beat1.js`, `mx-beat1.js` ("Beat 1") |
| New Vocal Choppers of whole words, with a line that leaves room and notes from the chords the other tracks play. Old ones play as they did | `mx-words.js`, `mix/words.py` |
| A chopper's voices easy to change: hear one, Next, or a list with those you kept first | `mx-chopvoices.js`, `mix/singers.py` |
| Real sliders, heard as they move, and Shape, Pitch and FX one click away on every track | `mx-slider.js`, `mx-live.js`, `mx-rooms.js` |
| No heavy work of the app's own while anything plays: cleaning vocals, the map, second opinions on beat 1 | `quiet.py` |

Explore's ideas, the chopper's words and notes, and the voices it is dealt were settled by blind listening checks, and the new
choppers then in use. Sample Chops, a seventh kind of track, came in beside this phase (`mx-schop.js`, `mix/schop.py`). It has
the sliders, but no Variations, Feel, Explore or pitch yet: step b above.

## Phase 6: tried and dropped

Built, heard and taken out. Don't build them again without a new idea of why they would work.

- **Develop, Simplify and an amount slider** in Explore: the versions were too hard to tell apart. An idea now has to differ
  by ear from yours and from every other one shown (`IDEAS.apart`).
- **Stutters before a hit, and a hit said again right after it:** stiff, or not noticed.
- **A run of 16ths as a turn at the end, and half-time**, on a drum rack or a slicer: mechanical. More room, a second half
  that differs and longer pieces won instead.
- **Another slicer layer for half a bar:** off kilter.
- **Answer a track**, a mode in which you pick a guide track and get replies to it: most replies were no better than the
  pattern as it was. The one that was, the reply right behind a voice's pause, became an idea in Explore, with no guide to pick.
  It is never offered for percussion or pads.
- **Dealing voices that sound like those you kept:** no better than the ordinary deal (`reco/voices.py` has the numbers).
  What decides is the voice's mood against the mix, which nothing here measures. So one voice you kept comes first when it suits,
  and changing a voice is quick.

Dropped on the Mixtape's side: [finding each song's phrase lines](mixtape.md#tried-and-dropped).

## Phase 6: one Variations editor

The Mashup had two: the slicer's, chopper's and rack's in `mx-variations.js`, and the one-shot's own in `studio.js`. There
is one now, in `mx-variations.js`, for every pattern kind. The engines, what is saved, the signatures and the server are
as they were. What a user sees is in the guide (Variations).

**How a kind declares its editor.** One entry in `VK` (the top of `mx-variations.js`); the card, its numbers, its edits
and its listeners read that and ask almost nothing else about the kind. `vkOf(part)` finds it.

| Option | What it says | One-shot, vox, pad | Rack | Slicer | Chopper |
|---|---|---|---|---|---|
| `word` | what a lit place is called | hit | hit | step | step |
| `lit(p)`, `place(x)` | its lit places, and how the grid's selection names one | steps | pad * 1024 + step, `'pad:step'` | steps | steps |
| `picks(p)` | what the title offers beside all of them | each hit | each pad | each layer | its chops |
| `plays` | the loops Plays on offers | any of 2, 3, 4, 8 | `SLICETUNE.PLAYS` | the same | the same |
| `levels` | its rules are the track's, a chop's and a step's, one over the other | | | yes | yes |
| `fx` | effect rows (`SK_FXDEF`) | none | stutter | repeat, reverse, stutter | repeat, reverse, glides, pitch |
| `move` | Movement's numbers before Fill | none | Change pads, Density drift | Change chops, Density drift | the same |
| `fill` | the field Fill is kept in | `shotFill` | `fill` | `fill` | `fill` |
| `feel` | the Feel card | yes | no (its Edit header) | yes | yes |
| `draw(id)`, `random(p)` | a new draw, and whether anything is left to chance | `shotSeed` | `pseed` | `pseed` | `pseed` |
| `loops(p)`, `pass(p, k)`, `alt` | how many loops to show, what loop k plays at a place (`on`, `alt`, or nothing; `fx`), and what `alt` is | `osPassOn`, `osStepOn` | `rkPassOf` | `skPassOf` | `vcPassOf` |

`pass` must be the logic the kind's player reads, never a copy of it; `tests/test_variations_editor.py` compares it, kind
by kind, with the play plan. A new pattern kind adds an entry, a branch in `vkOf`, and, if it keeps its rules in fields of
its own, one in `skCondAt` and `skSetCond`. `CRATE.skLoops(id)` is the Loops card's data. Explore is on its
own (below).

- **Edits.** `vyRule(id, 'ab' | 'w', value)` sets Plays on or Chance for what the card edits; `skSetCond` takes any kind.
  A looser rule than the track's cannot be written on one step (`cleanCond` drops "every loop" and 100 %), so then the
  track's rule is given to each of the other steps instead, and they play as before.
- **Slicer and chopper** always read a step's `ab` and `w`; the card had stopped offering them and showed an "old" tag.
  They are Plays on and Chance again. Swap chop (`sw`, `sab`) shows as a row only in a mix that has it.
- **Fill** is never disabled. A one-shot saves `shotFill` only while a hit plays by it (`BL.shotPhrase`), so Fill turned up
  alone is not kept there; the button under it sets the rule and the interval in one step.
- **The rack's card** follows the grid's selection now, and an edit in it keeps the selection (`MX._pgKeep`).
- **Not on every kind, for want of a field:** effects, Change chops and Density drift on one-shots; Feel's fields on the
  rack. Loops 2 to 8 of 8 on the rack, slicer and chopper would need `PLAYS` widened here and in `mix/slicetune.py`.

## Phases 1, 2 and 5 (server): done

- `mix/kinds.py`: `kind_of`, `role_kind`, the `KINDS` table and the key field lists. The signature builders, the Live
  export's branches and the rack, one-shot and slicer cache keys read it.
- `mix/common.py`: `load_audio`, `song_bars`, `ramp_up` and `ramp_down`, `fade_ends`, `equal_power`, `octaves`,
  `pc_shift`.
- `mix/hits.py`: one hit renderer for the rack, one-shots and pads, the slicer and the chopper. Each kind keeps a
  planner and its cache key. The kinds' differences are named options: fade (`MID`, `LINE`, `WIN`, `TAIL`), tape shift
  (`REPITCH`, `INTERP`, `LINEAR`) and wrap (`ALL`, `ONCE`, `CUT`). Every render is sample for sample as before;
  `tests/test_hit_pins.py` holds that.
- The strip export's `same_audio` now counts Tune on vocals, and `_skip_sig` counts a layer's bounce.

Since then: one-shots, pads and choppers follow the Master Groove when **shots + chops** is on beside it (off to start, so
old mixes sound as they did); a stem part's `bounce` counts in `BL.sameAudio` and `strip.same_audio`; `slicer_live._cond` reads
a dict as well as a list.

Still open on the server:

- Choosing one fade, one tape shift and one wrap for every kind. Each changes samples.
- `layers.py` still has its own names for the kinds (`layers.kind_of`).

## Known bugs to pick up

- `test_hovering_a_row_lays_the_native_grip_over_it` and `test_muted_tracks_idle_and_come_back` failed now and then on
  GitHub; cause not found.

## Order and size

Phases 0 to 3 were groundwork: nothing new on screen, but they made everything after cheaper and safer. Phases 4 to 6 each
removed one duplicate and spread one feature. Phases 7 and 8 are too large to do for their own sake, so each slice is tied to
an instrument that needs it. "The order from here" has them.

## Explore's ideas

`static/mx-ideas.js`, `MASHUP.ideas()`: a pattern in, up to three others out (`IDEAS.ideas`), and how far two patterns are apart by ear
(`IDEAS.apart`). It touches no page and plays nothing, so `tests/test_ideas.py` runs it under jsc. Its first lines say what it takes and
gives.

The ideas: for one-shots and pads *An answer*, *More room*, *A second half*, *Cut up at the end*, *Breathes*, *Every second time* and,
for one-shots, *Right behind the voice*; for the rack *The kick answers* and *The kick steps out*, played by a hand (varied strengths, loose timing); for the
slicer *Longer pieces*, *Half a bar each* and *Air between*; for a chopper of whole words *A line that climbs* and *Other words, same rhythm*.

`static/mx-explore.js`, `MASHUP.explore(hooks)`: the panel, the button, and which pattern the clock plays. `heard(id, p, k)` gives the
players (`osTick`, `rackTick`, `skipTick`, `vcTick`) the track or an idea laid over it, for each step; nothing else asks. `KINDS` names the
kinds with a button.

## Around Explore

| File | What it holds |
|---|---|
| `static/mx-vary.js` | Vary across snapshots, `MASHUP.vary(hooks)`: `plan()` (pure: which treatment each snapshot gets), the list, and hearing a line in its snapshot. While you listen, `save()` and `sig()` answer with the mix from before (`held()`), so nothing is stored and no undo step is made |
| `static/mx-words.js` | A Vocal Chopper of whole words, `MASHUP.words(hooks)`: how early, how loud and on which note a word is played (from `slicetune.js`), when the notes are chosen against the other tracks (`api/stems/under`), Generate's line. The chopper schedules and plays |
| `static/mx-chopvoices.js` | A chopper's voices, `MASHUP.chopVoices(hooks)`: the chips, a phrase heard by itself, Next, and the list to choose from (`api/stems/voices`). Took over the loop chips, Use… and the loop's die from `mx-chopper.js` |
| `static/mx-cuts.js` | Shorter cuts, `MASHUP.cuts(hooks)`: `of()` (pure: which pieces of a sample's words are worth hearing, and their names) and the words asked of the server |
| `static/mx-behind.js` | the voices a one-shot can answer (asked of the server once each), and how long and how loud its own sound is |
| `static/mx-areas.js` | the renders of a one-shot's pitch areas, moved out of `studio.js`, and those of a cut that is only being heard |

`BLEND.ask(p, semis, key)` says what a part's loop is rendered from: the play strip, its late Tune and `mx-behind.js` send the same.

## Beat 1

One panel for Mixtape and Mashup, in files of its own.

| File | What it holds |
|---|---|
| `static/beat1.js`, `static/beat1.css` | the panel: `BEAT1.panel(h)`, where `h` is the place it is in (its songs, its calls, where the panel goes, what to hush). Mixtape loads it with its other files; Mashup asks for it when it is first opened |
| `static/mx-beat1.js` | Mashup's side, `MASHUP.beat1`: each song's `one`, "Check beat 1" on the open track, a correction with its loop, the offer to move the song's other loops, and its part of undo |

What stays in `studio.js` is the lane: `TR.one(p)` (where beat 1 falls after the bar lines on file, in bars), `TR.barNo`, `TR.onLine` and
`TR.toLine`. With `one` 0 each of them leaves the lane's numbers and places as they were.

Nothing new is saved in a mix. A correction is the song's, kept by the server (`digitalcrate/beat1.py`). An undo step holds `beat1:
{track: moved}` for the songs settled since the page opened, in memory only (`undoNote`), so that undo takes back a correction and its loop
together.

## Open questions

- **Working alongside pull requests.** New instruments arrive as large pull requests against the same files. Step b touches nearly
  every line of `mx-schop.js` and much of `mx-chopper.js`: agree on it with the contributor first, and start when no such branch is open.
- **Where Sample Chops' lane keeps its notes.** It has its own list (`taps`). The pattern grid can read it through one more kind in
  `PAT`, without a change to what is saved.
