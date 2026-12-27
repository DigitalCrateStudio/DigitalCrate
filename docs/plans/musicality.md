# Musicality across DigitalCrate Studio

Design review of revision `02f7537`, brought up to date after component phase 6. Loops, fills, chance, accents, local Feel and Explore are built, and the guide says how they work. The harmony and cross-track sections are still proposals. Follow the [Studio roadmap](studio-roadmap.md) for delivery order.

## First musical goal

Over a four-bar drum and bass groove, a vocal asks a question in bars 1 and 3. Put a short answer at the end of bar 4. Compare two endings while the loop plays, keep one and hear it again after reopening the mix.

Start with a one-bar one-shot pattern and a manually placed pickup. **Loop 4 of 4** gives that single hit a role in the longer phrase. Explore varies the rhythm around the hits you pin, and its *Right behind the voice* places a reply where the vocal pauses. Leave room for intentional doubling, off-grid playing and dissonance. The musician chooses which relationship to pursue.

## Eight-bar listening check

Use a steady backing beat and a short, distinctive one-shot. Keep the pattern at one bar. Start playback from the beginning for each comparison.

1. Put a hit on step 1. Choose **Loop 1 of 4** (the old Every 4). Expect it on bars 1 and 5.
2. Choose **Loop 4 of 4**. Expect the same hit on bars 4 and 8. Listen for the space after each answer.
3. Choose **Every loop** and add step 15. Open **Variations**, choose step 15 and set **Plays on** to **Loop 4 of 4**. The downbeat should repeat every bar. Only bars 4 and 8 should have the extra pickup.
4. Save a snapshot, reload and export to Live. Compare the pickup against the backing beat across the wrap. Record the listening result separately from automated audio checks.

One-shots, vocal one-shots and pads count complete pattern passes from the same starting point. The track rule runs first. Each hit uses that same pass number, including silent passes. For example, track 2 of 2 and hit 1 of 2 never coincide. Variations flags the silent hit. A held pad rings past a skipped retrigger and stops at the start of a fully silent pass.

### Try an alternate ending

On a one-bar pattern, keep step 1 steady. Set step 13 to **Outside fills** and step 15 to **Only in fills**. The first fill rule sets the interval to four loops. Listen for the ending to move half a beat later in bars 4 and 8. Change **Fill** to every 2 or 8 loops to move the turnaround. With Fill off, only the outside-fills hit of this pair plays.

For a less regular rhythm, select step 13 and set **Chance** to 50%. The numbers lit in **Loops** show where the selected hit actually plays. The track rule runs first, then the hit's loop or fill rule, then chance. Each hit gets its own repeatable draw over eight absolute passes. A three-pass rule combined with chance can take 24 passes to repeat. A percentage describes the chance on each eligible pass, so a particular draw can miss them all.

**New draw** (the die on the Movement card) changes chance outcomes across the track and leaves the grid intact. Undo restores the previous draw. The saved mix, bounce and Live audio use the same choices. For a listening check, compare the pattern before and after reload, then compare the export over the same eight bars.

### Listen for accents

Generate a sparse one-shot rhythm at 25% density. Compare Accent at 0 and 100 over eight bars, matching playback levels by ear. Expect a recurring pulse with quieter surrounding hits. Scroll over a hit to set its strength, adjust Accent again and listen for that hit to stay at the level you chose. Lower density and restore it. A wheel edit should return with its hit. A fresh Generate keeps wheel edits at positions that survive the new rhythm.

Repeat with long Step Slicer runs and Vocal Chopper notes. Listen for emphasis at the start of the sound. Generate ranks distinct attacks across the variation cycle, including retriggers. About one third of eligible starts get accents, with at least one when any are available. Repeated motifs favor the same position within the bar.

Saved mixes keep their existing sound until edited. Older saves only stored the resulting one-shot strength. A manual edit matching the generated soft level or full strength can be indistinguishable from a generated value. New wheel edits preserve that distinction.

### Compare local Feel

Use **Variations → Feel** on a one-shot, vocal one-shot, pad, Step Slicer or Vocal Chopper. Try a closed hi-hat on every sixteenth against a steady kick and snare. Start with all three sliders at zero. At 96 BPM, try Swing at 30%, Timing at 80% and Velocity at 100%. Listen for the second hat in each pair to land later while the kick stays in place.

- **Swing** delays every second grid step by up to 40% of a step. On a sixteenth grid, steps 2, 4, 6 and so on move later.
- **Timing** shifts each hit by up to 12 ms either way at 100%.
- **Velocity** varies the played level by up to 15% at 100%, capped at full strength. The grid keeps the edited strengths.
- **New feel** (the card's die) changes the timing and velocity choices together. Hit chance uses a separate draw. The same step keeps the same feel each time through the pattern.

Repeat with Master Groove enabled for hits. Its shift is added once. With local swing or timing active, the total shift is limited to 45% of a step in either direction so neighboring hits stay in order. Try a held pad across the wrap. Its release should meet the shifted retrigger or stop at the straight boundary before a silent pass. Compare the saved mix and Live audio over the same bars.

For a fuller comparison, hold the drums and bass steady. Play a four-bar phrase three times with hats, gated chords and short vocal answers. Start straight, then try 15% swing with light variation, then 36% swing with stronger variation. Listen for whether the last vocal answer still leads naturally into the downbeat.

The Step Slicer moves its gates over continuously playing layers. Master Groove is already part of each layer. Velocity applies to the whole run. The Vocal Chopper moves each note start and release, including any Master Groove offset enabled for hits. Live audio preserves the render. Editable slicer MIDI plays individual chops, so moving a note can expose a different part of the source than moving a gate over a running loop.

### Listening reference

In the three-groove comparison the lightly swung middle version felt most musical to the listener. Straight and heavily swung versions both worked as stylistic choices. Use the middle version as a reference when comparing ideas. Leave the default at zero. The basic harmony and melody made this a useful timing check but a limited example of a finished arrangement.

When comparing Explore's ideas, keep the bass, chords, melody and drums identical. Listen for whether an added answer supports the hook and whether more room lets a chord change or vocal pickup come through. Compare the same four bars in each version.

## Harmony by mood

**Proposed workflow.** The harmony engine already infers style from sample mood tags and scores chord colors. Give the musician direct control, starting with an audible comparison over a fixed hook. Keep Auto and accessible pop progressions available.

- **Mood** describes the desired feeling in familiar words such as wistful, bright, tense or weightless. Let the listener choose by ear without reading chord symbols.
- **Movement** controls how the progression travels. Offer a familiar cadence, a surprising turn, or an open loop. A single borrowed chord, a bass pedal or a moving inner voice can transform a simple phrase.
- **Chord detail** ranges from plain triads and suspended chords to close jazz voicings, extensions and altered dominants. Changing this control should preserve the chosen mood and melody as far as possible.
- **Tension** is optional. Leave it unset to preserve the existing behavior. Let musicians keep a phrase settled throughout, introduce tension in selected bars or sustain it across the loop. Offer release as a separate choice. Rich voicings can feel serene, and an ambiguous ending can stay open indefinitely.

For a first comparison in C, hold a G in the melody over C–G–Am–F, then try C–G/B–B♭–F/A. Listen for the descending bass and the color of the borrowed B♭. Compare a richer treatment such as Cmaj9–G13/B–B♭maj13–Fmaj9/A with the same bass contour. Keep tempo, timbre, playback level and rhythm matched. Let people lock the bass, melody or favorite chord and change only the selected bars. Audition the last chord returning to the first. Show optional note names and voicings for users who want to edit or export them.

### Listening check for tension over time

Keep the melody, bass, tempo, instrument and playback level fixed. Compare three four-bar versions with the same number of chord voices. First keep all four bars settled. Then change one inner voice in bar 4 and let it resolve on the next downbeat. Finally, let that voice linger across the loop. Repeat with simpler and richer voicings.

Ask where the listener heard tension, whether they wanted a release and which version suited the passage. Include “settled throughout” as a successful outcome. Check that increasing chord detail alone leaves the chosen tension pattern intact.

## Creative direction across tracks

**Proposal for Explore.** Let a musician steer a passage while hearing the rest of the mix. For example, keep the drums driving and the bass steady while making the chords less settled. A quiet vocal answer could enter in the space left by the hook. Keep the musician’s chosen parts fixed throughout the comparison.

Treat these dimensions as listening questions. Start with one choice at a time. Only add a control when listeners can hear what it does and use it to make a decision.

| Dimension | Range to explore | First audible change |
| --- | --- | --- |
| Harmonic clarity | Ambiguous to defined | Sustain a common tone through the turnaround or land on the tonic. |
| Emotional character | Melancholic to euphoric | Compare alternate inner voices under the same melody. Let listeners describe the effect in their own words. |
| Movement | Static to restless | Hold a bass pedal or let the bass walk between chords. |
| Familiarity | Conventional to unexpected | Substitute one borrowed chord while keeping the melody and chord density fixed. |
| Rhythm | Floating to propulsive | Place an answering part in the gaps or reinforce the main pulse. Preserve the guide track’s timing. |
| Texture | Pristine to weathered | Compare clean and softened attacks on the same source at matched loudness. |
| Development | Hypnotic to transformative | Repeat an eight-bar motif with one changing detail, then try a longer variation across 16 or 32 bars. |
| Space | Intimate to expansive | Compare short room reflections with a longer tail. Listen for whether the next phrase stays clear. |

### First listening experiment

Use a sparse four-bar hook with a sustained G over the third bar. Keep the drums, tempo, instrument, register, rhythm and playback loudness comparable. Let each version loop twice. The bass follows the same roots across all four versions.

| | Familiar route | Borrowed chord in bar 3 |
| --- | --- | --- |
| Simple voicings | C – Am – F – G | C – Am – Fm – G |
| Richer voicings | Cmaj9 – Am9 – Fmaj9 – G13 | Cmaj9 – Am9 – Fm9 – G13 |

First compare across one row. Listen for the A moving down to A♭ under the sustained G and for the return home. Then compare down one column. Does the added chord detail help the hook or crowd it? Shuffle the order, hide labels until after listening and include “keep the original.” Ask separately which version felt more surprising and which one the musician would use. A simple borrowed chord may be the favorite.

### How it would join Explore

1. Use Explore as the interaction model. Keep the original available, show what changed and let the musician pin the melody, bass or a bar. Save and export the accepted version only.
2. For **Push** and **Resolve**, change the approach to the next downbeat while keeping earlier bars fixed.
3. Offer a project direction as an optional input to [recommendations](02-recommendations.md). Keep the present behavior when unset. A request for a darker passage applies to that passage. Only remember preferences across projects by explicit choice, locally and with a reset. An audition or discard alone supplies no taste label.

## Audit

| Area | What already works | Where to improve |
| --- | --- | --- |
| Rhythm | `static/stepgen.js` builds seeded motifs, repeats and endings. Nested density can bring weaker hits back. `static/mx-ideas.js` makes named variations that differ by ear, and one that answers a voice. | Generate itself still doesn't listen to the other tracks: one-shots are registered with no onset input. |
| Expression | `STEPGEN.feel` ranks the attacks that sound, so sparse lines get accents too. Swing, timing and velocity are a track's own, on top of Master Groove. | The drum rack has its own swing and humanize, apart from the Feel card. |
| Harmony | `mix/pitch.py:_quarter_target` weighs intervals and level. `mix/cycles.py:_cycle_lines` considers audible parts, pitch areas and sung notes. | A short library hit can contribute tones across a whole bar. `_cycle_long` also combines quarters. A short stab and a sustained pad can therefore provide too similar a context. |
| Development | Snapshot recall and `mix/strip.py:strip_plan` support layer handoffs and continuous level changes. | The strip uses one hold length and adds transitions separately. A short break between longer sections is awkward to time. |
| Discovery | `mix/fits.py:top_fits` excludes the replaced part. `mix/dice.py` already combines compatibility, preference and variety. | The listener needs an easy way to compare alternatives over the same passage. `mx-chopper.js:vcHarm` samples seeded passes, which can bias recommendations toward a particular outcome. |
| Creative control | Generate, undo, slot history and snapshots preserve the work. Explore's ideas and Vary's treatments live outside the mix until they are kept. | An idea that was closed can't be found again later. |

Paths above are relative to `digitalcrate/` or its `static/` folder. Reuse these paths before adding another generator, ranking model or timing engine.

## What came of the phase 6 priorities

Choosing the answering loop, varying the ending, accents on the notes people hear, local Feel and comparing endings side by side were all built, as **Variations** and **Explore**.

**Answer a track**, a reply made for a guide track of your choice, was built and dropped after a blind listening check: most replies were no better than the pattern as it was. What stayed is *Right behind the voice*, an idea in Explore for vocal and pitched one-shots. See [tried and dropped](component-library.md#phase-6-tried-and-dropped). Two rules from that work hold for any later attempt: a reply starts after the voice has stopped and is over before it returns, and it plays only a little softer than the voice.

## Follow-on work across Studio

- **Harmony and pitch editors.** Compare a gated C stab with a held C over a mid-bar C to F♯ change. Check first-beat and last-beat suggestions. Reuse gate and duration decisions where known. Mark uncertain source durations. Evaluate local scoring alongside the current ranking before changing defaults.
- **Recommendations.** Separate what played on a selected pass from what is likely across several passes. Test a 50/50 alternative with two distinct notes across seeds. A selected pass should follow what sounded. Long-run fit should be less seed-sensitive. Use the [recommendations plan](02-recommendations.md) for evidence and privacy. A discarded trial alone says nothing about dislike.
- **Arrangement.** Try per-snapshot holds of 4, 8 and 2 bars with visible start bars. Keep the current hold as the default. Show transition time separately. Compare a drum pickup, held bass and delay tail against the exported Live locators.
- **New instruments.** Carry the same rhythm, phrase, expression and audition controls into the melodic Chopper once the shared editors are ready. Follow the [composition plan](01-composition.md) for source preservation.

## How to decide what ships

Use generated fixtures for timing, state, reproducibility and export checks. Start with the focused tests in `test_generate.py`, `test_stepgen.py`, `test_part_parity.py` and `test_slicer_variations.py` as relevant. Follow the [field review](06-track-state.md) and [audition contract](04-experimentation.md). Keep the existing behavior when a control is unset.

For listening, keep tempo, source and playback level comparable. Alternate presentation order. Record the passage, seed, intended change, which version the listener preferred and why, including “neither” and “no difference.” Repeat with both a sparse groove and a busy arrangement before proposing a default. Keep personal audio and listening notes outside the repository.
