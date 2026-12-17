# 1 · Compose instruments from reusable parts

**Proposal for component library phase 9.** A producer should be able to hear a synth phrase in a stem, open a copy in the Chopper, play its fragments, and export the result to Live while the original still plays exactly as saved. Start there. Do not build a plugin framework or expose every possible combination.

## Separate the questions the code asks

Today `digitalcrate/mix/kinds.py` infers a slicer from a part with loops and no track. `slicer_kind` and `static/mx-chopper.js`'s `skIsVC` then use the source being vocals to select the instrument. In `mx-slicer.js` the same check also influences picking, pitch, activity detection and lane length. Simply relaxing the picker would change how the part plays.

| Question | Proposed owner | Example |
|---|---|---|
| Where is the sound? | Source resolver at layer or slot level | Stem ID and bars, library sample ID and region, existing bounce reference |
| How does it play? | Existing kind registry plus explicit playback choice on ambiguous new parts | Step Slicer or Chopper |
| How is it triggered? | PAT, grid, keyboard and MIDI adapters | Step, stable voice, note, length, strength |
| Which controls apply? | Derived capabilities in the shared track definitions | Regions, tuning with valid pitch data, modulation, Feel |
| What is heard? | Instrument planner and phase 5 renderer | Resolved hits with the same source regions on each output |
| What can Live edit? | Export adapter per supported combination | Chops and MIDI, with disclosed exceptions |

Keep the existing part format. Add one optional playback discriminator for ambiguous parts through the track-state plan. For legacy inputs continue inference exactly, including absent `from`. Write the discriminator only when needed. Preserve the actual source stem. Keep `skip` as the slot role where required. Resolve instrument before PAT dispatch, rendering, suggestions and export. Reject unknown explicit modes visibly and preserve the raw part. Older builds may misinterpret new combinations, so warn on downgrade and keep originals available.

Derive controls from supported intersections of source properties, instrument and output support. Do not persist capability flags. Separate vocal-specific processing such as formants from Chopper operations such as choosing chops. Keep Mix bus and routing outside source conversion. Start with an allowlist. Missing files must retain their references and show relink or replace actions.

## Delivery sequence

### A. Map and pin existing behavior

1. Inventory every source check in the picker, cleaner, pattern editor, load and retry paths, signatures, harmony analysis, server jobs and Live branches. Classify it as source, instrument or analysis policy. Include string literals outside the registries.
2. Create one fixture per current combination, including bounced layers and legacy vocals. Run the same table in JS and Python. Assert kind, available editors, round-trip state, cache identity, event stream and export route.
3. Replace checks by category with derived queries, keeping old JSON and audio unchanged. Build on the track-state definitions and phase 5 parity fixtures. This step can begin before phases 6–8 finish.

### B. First vertical slice, Chopper on another stem

Add **Open copy in → Chopper** to a loaded stem. Start with a single non-vocal melodic stem. Reuse the selected bars, project timing and original source reference. Show chop boundaries before applying. Use transient or equally spaced cuts when vocal analysis yields no useful boundaries. Offer manual correction via phase 7. Default to native pitch with vocal processing off for non-vocals.

Audit the Chopper's audio requests and server source resolution end to end. Route to the requested stem even when preview buffers are cold. Include explicit playback and resolved source in affected cache keys. Never rename a source to vocals to enter an editor. Check sparse and silent layers, an unpitched drum stem, and a stem with no vocal counterpart. Expand to other existing stem roles once playback, save, bounce, harmony and Live all pass.

### C. Library loops as slicer layers

Add **Add layer → Library** with audition at project tempo. Start with loops having reliable bar counts. Store a stable library ID and source bounds inside a layer, mutually exclusive with song and bounce references. Validate bounds and resolve IDs through existing library access. Extend layer cleaning, loading, replacement, waveform analysis, cache invalidation and export. Inspect `mix/loops.py`'s `shot_source` for reusable lookup and `skip_layer` for the shared gain and transient path used by Live. Conform once before gain and slicing. Detect changed audio under an unchanged ID.

For unknown tempo, require the user to mark a region and assign bars before beat matching. Show the proposed stretch ratio. Preserve layer indices when a source goes missing so later steps still address the right layer. Test a mixed song, bounce and library stack at two tempos with a replaced middle layer.

### D. Reuse pitched and playable controls

After phase 8, expose drawn notes on a pitched one-shot. Use an explicit root override when confidence is poor. Define note length, gate, retrigger and bend behavior against the existing one-shot planner. Keep unpitched hits playable. Verify no double transposition when project key changes.

Add keyboard triggering to the rack and slicer first, then MIDI input through the same trigger adapter. Display the mapping and record through PAT. Define rack notes by pad and slicer notes by layer or chop with an explicit bank. Preserve choke groups and velocity. Handle focus loss, device disconnect, all notes off and typing in text fields. Verify recorded playback and Live MIDI against the captured trigger sequence.

### E. Conversion and discovery

Offer compatible targets in the library and track menu. Preview a conversion summary with **kept**, **translated** and **left behind** fields. Default to a new muted copy with temporary solo audition. Share immutable source references and deep-copy editable data. Copy track settings only when supported. Preserve the original automation and snapshot membership on the original slot. Create the copy as one undoable edit after resources resolve. Cancel or stale responses leave no slot behind.

Only transfer patterns when voice mapping and timing are unambiguous. Otherwise offer a fresh pattern and an explicit bounce option with a warning about lost editability. Do not promise arbitrary round trips. Add in-place conversion later only if usage warrants it.

## Release criteria

- Extend `test_kinds_server.py`, `test_kind_roundtrip.py`, `test_kind_pins.py`, `test_vocal_chopper_server.py`, `test_slicer_bounce.py` and `test_slicer_live.py`. Add browser cases for undo, duplicate, snapshot, missing source and project reload.
- For each enabled pairing compare onset, region, pitch, duration, velocity and routing across preview, bounce and Live. Inspect editable devices and audition an exported set in Live. Keep a pairing experimental until the export path works.
- Run existing render pins unchanged for legacy mixes. Measure cold load and live switching with the performance fixtures. Disable new creation independently of reading already saved parts if a release regresses.
- First milestone succeeds when a producer can complete the opening workflow without bouncing, source relabeling or manual reconstruction. Expand one source or control at a time, with a matching test row per addition.

[Studio roadmap and delivery order](studio-roadmap.md)
