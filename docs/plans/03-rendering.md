# 3 · Playback, bounce and Ableton Live

*Since December 29, 2026, the place called Mashup here is called Studio in the app.*

Proposed continuation of [component library phase 5](component-library.md). The first release preserves the sound of every existing mix. Later releases introduce groove changes separately. The deliverable is an audible, testable contract for what each instrument plays, plus an honest account of what survives export.

## Define success from a musician's perspective

I program a pickup on a rack, chop a vocal across the bar, set a fill every fourth pass and export a strip. The pickup lands on the same beat, my chop uses the same slice and pitch, and the fill lands on the same pass. If an editable Live clip cannot reproduce the exact choice of hits, I know before exporting and can preserve a particular performance as audio. A difference in tone from Live's devices is a separate issue from a missing note.

Measure three things independently.

1. **Musical decisions.** Which source, region, start, gate, pitch, level and condition won? Compare events before DSP.
2. **Audio.** Did the renderer apply those decisions correctly? Preserve same-engine PCM pins. Compare timing, envelope and pitch across engines using controlled signals.
3. **Delivery.** Did playback schedule on time, did the bounce include the right bars and tails, and did Live receive the intended clips, devices and automation? Keep scheduler lateness separate from incorrect planned time.

## Starting point and scope

- Python already renders rack, slicer and one-shot/pad plans in `digitalcrate/mix/loops.py` and chopper plans in `mix/vchop.py` through `mix/hits.py`. A Hit carries a NumPy buffer. Keep that interface internal. Preserve each kind's MID/LINE/WIN/TAIL fades, REPITCH/INTERP/LINEAR shifts and ALL/ONCE/CUT wrapping.
- Browser paths include `osHits`/`osHit` in `static/studio.js`, `rkHit` in `mx-rack.js`, `vcHit` in `mx-chopper.js` and layer playback in `mx-slicer.js`. Start with Mashup. Sketchpad, pad audition and long stem playback have different lifecycles. Cover them at their boundaries without forcing them through the first migration.
- `mix/live_export.py`, `mix/slicer_live.py` and `mix/strip.py` interpret parts again. Consult [the Live plan](mashup-ableton.md) for layouts and calibration. A rendered clip, an editable MIDI clip and a native effect have different guarantees.
- The track-state work owns saved fields, migrations and cache signatures. This plan owns derived playback decisions. Never persist a second, potentially stale copy of the mix as hits.

## Contract for one pass

Use a small JSON fixture format shared by Python and JavaScript. Production works with native objects and buffer references. Only tests and opt-in diagnostics serialize them. Keep scheduling local, with no per-hit server calls.

| Group | Proposed fields and meaning |
|---|---|
| Context | Format revision, sample rate, tempo, beats per cycle, absolute pass starting at zero, slot and snapshot identity, effective groove and optional recorded choices |
| Identity | Slot, layer/pad, step, repeat and voice index. Preserve producer order for simultaneous hits, especially chokes. |
| Source | Stable fixture or asset ID, selected take, prepared buffer identity, source sample rate, half-open start/end frames and whether reads wrap |
| Placement | Musical beat relative to pass, offset from groove or humanize, intended start frame, gate in output frames or natural duration, wrap and choke policy |
| Expression | Velocity and gain separately, reverse, semitones and pitch mode, bend points with time units, fade policy with units, stutter parameters |
| Decision | Condition, pass outcome, chosen alternative and reason for a rest. Preserve probabilities separately when exporting editable rules. |

Compute absolute start from the transport origin. Never repeatedly add rounded step lengths. Record each engine's existing rounding at first and compare in seconds at differing rates. Convert boundaries independently. A source frame and an output frame can have different rates. Document which transformations are already baked into a prepared buffer to prevent applying pitch, groove or reverse twice. Normalize a composite stutter into repeats for comparison only. Preserve actual voice construction.

Separate **rules** from **a realized pass**. For tests inject a fixed stream of choices keyed by slot, step, pass and decision purpose. First verify existing behavior with recorded outcomes. Do not alter the production random sequence in a refactor. For a future reproducible take, share the audition's choices with bounce for an explicit finite range, including alternate takes and humanization. If no choices were captured, describe the result as a new performance. Coordinate choice ownership with [experimentation](04-experimentation.md).

## Incremental delivery

### R1 · Capture the baseline before sharing any player

1. Add synthetic fixtures using asymmetric impulses for region/reverse and channel order, a known sine for pitch, and a constant signal for fades. Include 100 and 97.3 BPM, 44.1 and 48 kHz where supported, adjacent regions, a rest, two simultaneous voices and a hit crossing the cycle.
2. Observe Python hits at the planner boundary before mixing. Observe browser starts, offsets, rates, gains and stops against a controlled clock. Capture intended and clamped times separately. Add one end-to-end browser test through actual playback to catch missed wiring.
3. Store a compact comparison report keyed by fixture and pass. Every existing discrepancy gets a narrow expected result, owner and follow-up. Never regenerate expected values from the candidate implementation during a test.

Exit when a deliberately moved note, swapped source, missing stop and extra repeat each fail the appropriate comparison. Keep the existing Python pins green.

### R2 · Share browser voice mechanics, one instrument per change

Introduce a browser module beside `mx-grid.js`, loaded through the same asset mechanism. Give it a context, destination, prepared source, timing and explicit playback options. Return a handle for scheduled stop, release and disposal. Keep track routing, choice of take, pitch preparation, condition logic and transport in the caller. Avoid allocations for disabled tracing.

Move rack first, including pad decay, choke and alternate takes. Then one-shots with held regions, area changes, envelopes and retriggers. Then chopper segments with reverse, wheel and stutter windows. For the slicer, compare its continuous loop and pass buffers at the audible segment boundary. Reuse voice helpers only where start, phase and stop behavior agree. Keep a separate path for continuous playback if needed.

For each move compare the old and new browser traces and offline output. Exercise stop/start, mute/unmute, jump, solo, tempo change, deletion and undo while playing. Check for hanging nodes, duplicated starts and lost tails. Remove the old implementation once that instrument passes. Revert one instrument independently if needed.

### R3 · Compare planners and fix divergences individually

Run the same fixture through the browser planner, Python and the Live clip reader. Diagnose the first mismatch in order of choice, placement, region, expression and output. For fixed inputs require identical source IDs, decisions, repeat counts and pass numbers. Start with a proposed tolerance of one output frame for dry deterministic event boundaries after rate conversion. Record a narrow exception if the baseline demonstrates a specific quantization constraint. Never widen the global tolerance to accommodate a single renderer.

**Phase 5.6 rack baseline.** The synthetic hats in `tests/test_rack_parity.py` use 20% swing and a fixed groove offset of 0.1 step on the pickup. The browser schedule, Python bounce and exported Session and Arrangement clips agree within one output frame at 100 and 97.3 BPM. The four-beat loop repeats twice in the eight-beat arrangement.

| Pass | Closed hat (key 36) | Open hat (key 37) | Boundary |
| --- | --- | --- | --- |
| 0 | Beat 0, velocity 127 | Beat 3.825, velocity 116 | Open hat crosses beat 4 |
| 1 | Beat 4, velocity 127 | Beat 7.825, velocity 116 | Closed hat at beat 4 chokes the preceding pickup |

The open hat reads 20–820 ms at double speed. Live stores a 0.225-beat MIDI note and the region and transpose on the Drum Sampler. Velocity 116 approximates the 0.6 hit gain within half a velocity step (0.2 dB), with another −6 dB on the pad. The bounce wraps the tail into frame zero. A fresh browser start has no preceding hit, so compare the choke at the second downbeat. Offline browser audio covers 44.1 and 48 kHz. The Live check reads the set and copied media. Device sound and choke timing still need a Live render.

**Phase 5.7 one-shot and Vocal Chopper baseline.** `tests/test_part_parity.py` supplies the same synthetic stereo signal after source preparation at 100 and 97.3 BPM. Browser checks use offline Web Audio at 44.1 and 48 kHz. Session and Arrangement audio files match the dry 44.1 kHz bounces sample for sample. The editable Chopper clip has six deterministic notes across eight beats. Live notes occupy 98% of each run.

| Part | Pass 0 | Pass 1 |
| --- | --- | --- |
| Reversed one-shot, trimmed to 250–750 ms and pitched up an octave | Beat 0 plays 250 ms. Beat 2 plays 125 ms at half gain | Same pattern at beats 4 and 6 |
| Chopper, two 500 ms regions, Tune off | Chop 1 at beat 0, reversed chop 2 at beat 1, fallback chop 2 at beat 2 | Chop 1 at beat 4, reversed chop 2 at beat 5, selected chop 1 at beat 6 |

- **Phase 5.8 short reverse.** Studio and the bounce reverse the note window after base pitch preparation and before the wheel bend. A 150 ms note at normal speed reads the first 150 ms of a 500 ms chop backward. Longer notes reverse the whole chop. Previous bounces read the tail first. New renders of saved parts with reverse rules use a fresh cache key. Existing printed files stay unchanged. Live audio exports follow the bounce. Editable Simpler pads still reference the full region with Reverse enabled and need a Live listening check.
- **One-shot gate rounding.** At 97.3 BPM the second hit in the bounce reaches silence at frame 59,899, two frames before the rounded ideal end. Python truncates the half gate to 5,512 frames and the linear fade ends at zero on its last frame. Pin this calculation in the one-shot test and retain the one-frame tolerance elsewhere.

Use the same resolved notes for harmony in `mix/cycles.py` where the pass is known. A recommendation before playback should use expected note weights over the cycle, with no consumption of playback randomness. Verify a silent step contributes nothing and a transposed chopper contributes its played pitch.

### R4 · Introduce groove as a separate sound change

**Phase 5.9.** Enable **shots + chops** beside Master Groove to hear one-shots, pads and Vocal Chopper notes follow the selected profile. The switch affects newly scheduled hits without restarting playback. Undo restores the previous setting. The mix saves `grooveHits` only when enabled. New tracks inherit the mix setting. New and older mixes default to off. None and Straight leave these triggers on the grid.

The 16 profile values are offsets in sixteenths. Eighth notes read every other value and 32nd notes interpolate between them. An early downbeat wraps to the end of a bounced loop. One-shot sample lengths stay fixed, held pads last until the moved retrigger and Chopper notes move both edges. Racks and continuous slicer layers keep their existing timing paths.

The strip and Live export resolve each snapshot's profile before comparing parts. Only playback copies and render requests carry `hitGroove`. Prepared sources and saved snapshots do not. The editable Chopper clip keeps its 98% gate on the adjusted duration. `tests/test_part_parity.py` compares both modes against browser audio, bounces and Live clips. Retain the legacy pins and review drums against chopped vocals by ear before changing defaults.

### R5 · Show export fidelity before writing files

**Phase 5.10.** The Ableton dialog previews affected tracks under **What changes in Live**. Changing an option requests a fresh report. The preview runs the exporter's format, device, mute and strip decisions without rendering samples or writing the set. It shows audio clips with fixed controls, probability and partial cycle warnings for playable Step Slicers, and effects limitations including snapshot changes. The completed export returns the report under `fidelity`, including `not_carried` and the affected track IDs. Existing export defaults stay in place.

The preview cannot verify source media or determine which fallback layers contain silence. A warning about independent probabilities describes a possible outcome.

**Phase 5.11.** To export audio and MIDI together, choose editable Drum Racks or playable chops, then check individual tracks under **Render patterns as audio**. Each checked track exports its existing rendered loop for each snapshot, including any additional strip lanes. Unchecked tracks keep the selected format. Effects follow the separate effects setting. Tracks already exported as audio have no checkbox. Choices last until the dialog closes and leave saved mixes unchanged.

The preview and export share the same mixer slot IDs. The report lists eligible tracks in `fidelity.audioChoices`. Mixed rack and slicer summaries count audio and editable Live tracks separately. The default is to render the existing cycle.

**Phase 5.12.** When at least one rack, Step Slicer or Vocal Chopper exports as audio, **Pattern length** offers **Auto** or 1–8 passes. Auto keeps each pattern’s existing cycle. A number prints the first N passes of every rendered pattern in each snapshot, using the saved seeds and conditions. One rack pass includes the wait between repeats set by Every. The clip loops over the printed range with the instrument’s usual tail handling. MIDI clips, one-shots, pads and the Arrangement timeline keep their existing lengths.

The preview and export share `audioPasses` and report each rendered pattern’s section, bars per pass, Auto count and loop length under `fidelity.patterns`. Auto counts can be unknown when vocal conditions depend on proposed chops. With a fixed count the preview warns about partial Auto cycles and incomplete loops in Arrangement. Closing the dialog resets the choice.

**Phase 5.13 · Choose a pass range.** Set **Start at pass** to 1–32. Pass 1 is the default. For example, start at 5 and choose four passes to loop passes 5–8. Seeds, conditions, takes, melodic steps and fills use the original pass numbers. The first selected pass starts at the beginning of the exported clip. The selection applies independently to each snapshot. Clip boundaries use the selected loop’s wrap and choke rules, so sustained tails can differ from a cut out of a longer recording. This reconstructs saved decisions. It cannot capture unsaved gestures from a previous performance.

**Phase 5.14 · Keep the notes editable.** Enable **Write chosen passes as editable MIDI** for the remaining MIDI instruments. Racks put the selected timing in the notes, including when the normal rack setting uses the Groove Pool. The Step Slicer resolves its seeded fallback, repeat, reverse, stutter and fill choices before writing notes with probability 1. Vocal Chopper uses the same note plan as the selected audio passes. Missing sources or MIDI pad exhaustion can prevent fixed MIDI export. Correct the source or select audio for that track. Sampler envelopes, continuous pitch bends, note gates and stutter levels can differ in Live. The normal editable export remains the default.

**Phase 5.15 · Compare snapshot mixes.** Enable **Save a stereo reference WAV per snapshot** for numbered float WAVs in the set’s Parts folder. Each file runs for **bars each**, starting with its own snapshot. Editable instruments are rendered temporarily for the reference with the chosen range. Dry bypasses effects. Live-device mode uses the mixer’s channel processing for each snapshot. Rendered mode reuses the processed audio. Both effects modes include enabled Glue and Master and model drums ducking bass. These independent mixes omit strip transitions, Spatial FX, Warble, other duck routes and Live clip envelopes. Files stop at the section boundary without normalization. Check playback levels before listening.

**Phase 5 verification.** Browser and server strip planners compare the selected stem bounce file. `tests/test_live_layouts.py` checks the actual referenced audio, tempo, track references, scenes and locators for each layout. `tests/test_live_scheduler.py` reports scheduled, requested and submitted times separately under mixer activity. `tests/test_chopper_harmony.py` checks transposed notes, rests and later fills against the rendered pass plan. Seeded harmony samples a bounded set of passes, so it estimates chance outcomes. The Live application round trip below remains a separate release check.

| Situation | Editable choice | Preserve a fixed performance |
|---|---|---|
| Rack and slicer notes | Compare MIDI position, length, velocity, pad mapping and sample references | Render only the affected part for the selected pass range |
| Slicer fallback, reverse or stutter with probability | Explain that complementary independent Live probabilities can both fire or both miss | Materialize chosen notes if representable, otherwise print audio |
| Every A of B, fill or no-fill | Expand over explicit passes as in `slicer_live.py`. Warn when the chosen range truncates a cycle. | Print the requested range, with explicit loop and tail policy |
| One-shot or pad rendered as audio | Identify which controls are baked into the clip | Keep the rendered clip and verify onset and loop length |
| Device approximations, ducking, changed effects across snapshots | Report approximations, omissions and layout-specific automation | Offer a reference mix for bus or sidechain interactions that isolated stems cannot preserve |

Test session, arrangement, both and strip separately. Verify files exist, IDs resolve, tempo and locators agree, scene order survives, and a bounced source remains the selected source. Inspect `slicer_live._cond` with both indexed and dictionary forms. Test changed stem bounces across snapshots through both `BL.sameAudio` and `strip.same_audio` in coordination with the state plan.

## Verification and release

- Start with `.venv/bin/python -m pytest tests/test_hit_pins.py tests/test_kind_pins.py tests/test_slicer_live.py tests/test_slicer_bounce.py tests/test_vocal_chopper_server.py`. Add dedicated browser and cross-engine fixtures, then run the full suite per change.
- Use offline Web Audio for dry timing and envelope probes. Match same-engine deterministic fixtures exactly where stable. Across engines compare onset after known latency, steady-state pitch, peak, RMS and tail length. Establish tolerances from repeated baseline runs before enforcing them. Keep raw and aligned timing in reports so alignment cannot mask a late note.
- Stress live scheduling during scrolling, drag, regeneration and cache misses using the performance plan. Report late starts separately from offline agreement.
- A parsed Live file proves its structure only. For releases affecting export, open calibration sets in the supported Live version, verify no missing media, edit a note, bounce the same range with normalization off, and record version, sample rate, layout, device settings and observed differences. Label untested paths explicitly. Keep personal recordings out of fixtures.
- Ship each step independently. Stop rollout on a changed legacy pin, dropped event, unexpected cache miss or unreported loss of editability. Retain a minimal failing fixture and revert the affected adapter. Version any new opt-in behavior so old files remain readable.

The first useful change is R1 with one rack fixture and a single cross-bar choke. It establishes the test method before any playback code moves.

[Studio roadmap and delivery order](studio-roadmap.md)
