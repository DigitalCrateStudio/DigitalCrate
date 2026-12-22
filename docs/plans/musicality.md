# Musicality across DigitalCrate Studio

Design review of revision `02f7537`. These are proposals based on the code. The listening comparisons below have yet to be run. Follow the [Studio roadmap](studio-roadmap.md) for delivery order.

## First musical goal

Over a four-bar drum and bass groove, a vocal asks a question in bars 1 and 3. Put a short answer at the end of bar 4. Compare two endings while the loop plays, keep one and hear it again after reopening the mix.

Start with a one-bar one-shot pattern and a manually placed pickup. **Loop 4 of 4** gives that single hit a role in the longer phrase. Next, let the musician anchor a favorite hit, vary the surrounding rhythm, and decide whether the reply belongs earlier, later or nowhere at all. Leave room for intentional doubling, off-grid playing and dissonance. The musician chooses which relationship to pursue.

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

For Develop and Simplify, keep the bass, chords, melody and drums identical. Listen for whether the added answer supports the hook and whether thinning lets a chord change or vocal pickup come through. Compare the same four bars in each version.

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

### Phase 6 integration

1. Use the existing A/B workflow as the interaction model. Keep the original available, show what changed and let the musician pin the melody, bass or a bar. Save and export the accepted version only.
2. For **Answer**, use the guide’s actual sounding intervals, including sustained notes and gaps. Compare a sparse reply with intentional doubling. For **Push** and **Resolve**, change the approach to the next downbeat while keeping earlier bars fixed.
3. Offer a project direction as an optional input to [recommendations](02-recommendations.md). Keep the present behavior when unset. A request for a darker passage applies to that passage. Only remember preferences across projects by explicit choice, locally and with a reset. An audition or discard alone supplies no taste label.

## Audit

| Area | What already works | Where to improve |
| --- | --- | --- |
| Rhythm | `static/stepgen.js` builds seeded motifs, repeats and endings. Nested density can bring weaker hits back. | `studio.js` registers one-shots with no onset input. `mx-generate.js` passes the target's own options to the generator. There is no chosen guide track for a reply. |
| Expression | `osStrength` and `STEPGEN.feel` generate velocity contrast. Master Groove can align onsets across parts. | Feel picks grid positions, while `mix/slicetune.py:skip_feel_runs` reads an accent at the beginning of a sounding run. A sparse line can miss every accent. |
| Harmony | `mix/pitch.py:_quarter_target` weighs intervals and level. `mix/cycles.py:_cycle_lines` considers audible parts, pitch areas and sung notes. | A short library hit can contribute tones across a whole bar. `_cycle_long` also combines quarters. A short stab and a sustained pad can therefore provide too similar a context. |
| Development | Snapshot recall and `mix/strip.py:strip_plan` support layer handoffs and continuous level changes. | The strip uses one hold length and adds transitions separately. A short break between longer sections is awkward to time. |
| Discovery | `mix/fits.py:top_fits` excludes the replaced part. `mix/dice.py` already combines compatibility, preference and variety. | The listener needs an easy way to compare alternatives over the same passage. `mx-chopper.js:vcHarm` samples seeded passes, which can bias recommendations toward a particular outcome. |
| Creative control | Generate, undo, slot history and snapshots already preserve much of the work. | Generate writes to the part and `BL.keep` can save edits into a snapshot on leaving. An audition needs its own temporary state. |

Paths above are relative to `digitalcrate/` or its `static/` folder. Reuse these paths before adding another generator, ranking model or timing engine.

## Phase 6 priorities

| Order | Deliverable | Listening and release check |
| --- | --- | --- |
| 6.1 | **Choose the answering loop.** Show which repetition plays and where the phrase restarts. Count complete pattern passes, so pass 4 of a two-bar pattern starts in bar 7. | Compare legacy Every 4 with 4 of 4. On a one-bar pattern, the old version plays bars 1 and 5, the new one bars 4 and 8. Listen across the wrap, reload and export. |
| 6.2 | **Vary the ending.** Start with track and hit conditions. Apply the track rule first, then the hit rule. Use the absolute pattern pass for both. Make a silent result visible. | Keep a recurring downbeat and add a pickup only on the fourth pass. Check skipped retriggers, held notes, fills and reproducible choices across engines. |
| 6.3 | **Accent the notes people hear.** First rank eligible attacks after rhythm generation. Keep a recurring accent on a motif and optionally emphasize its ending. Preserve hand-set velocities. Add local swing and seeded humanization separately. | Compare sparse hits and long runs at 25% density over eight bars. Count accented attacks. Match listening levels and check that the main pulse remains clear. Verify Master Groove is applied once. |
| 6.4–6.5 | **Compare two endings.** Build seeded rhythm proposals and isolated A/B playback. Keep the source, tuning, trim, effects, locked hits and earlier bars fixed. Preserve direct Generate. | Switch at the next bar while playing. Compare the same phrase position. Discard, Keep, undo and reopen. Verify that previewing never changes ordinary saves, exports or preference history. |
| First experiment after A/B | **Answer a track.** Use the same preview controls and a guide chosen by the musician. | Compare the same seed and hit count with the guide off and on. Keep the option only if the response is useful in context. |

### How to audition an answer

1. Start with a programmed Vocal Chopper guide and a short one-shot reply. The guide already has note starts and durations. Defer raw vocal analysis until this works.
2. Read the guide's resolved notes across the shared phrase, including rests and muted steps. Distinguish a gap between attacks from a gap in sustained sound. A sustained word can occupy both.
3. Preserve locked attacks and the requested density. Favor available spaces after the guide's phrases. If nothing fits, explain why and let the user relax the constraints. Leave the guide unchanged.
4. Compare a neutral proposal, a response and the original over two repeats. Listen first without labels. Ask whether the words remain clear, the reply feels connected and the next downbeat still lands. Fewer collisions alone cannot establish musical quality.
5. Keep the actual chosen pattern. Later edits to the guide must not silently rewrite it. Consider a complementary **Play together** direction only after the response experiment works.

## Follow-on work across Studio

- **Harmony and pitch editors.** Compare a gated C stab with a held C over a mid-bar C to F♯ change. Check first-beat and last-beat suggestions. Reuse gate and duration decisions where known. Mark uncertain source durations. Evaluate local scoring alongside the current ranking before changing defaults.
- **Recommendations.** Separate what played on a selected pass from what is likely across several passes. Test a 50/50 alternative with two distinct notes across seeds. A selected pass should follow what sounded. Long-run fit should be less seed-sensitive. Use the [recommendations plan](02-recommendations.md) for evidence and privacy. A discarded trial alone says nothing about dislike.
- **Arrangement.** Try per-snapshot holds of 4, 8 and 2 bars with visible start bars. Keep the current hold as the default. Show transition time separately. Compare a drum pickup, held bass and delay tail against the exported Live locators.
- **New instruments.** Carry the same rhythm, phrase, expression and audition controls into the melodic Chopper once the shared editors are ready. Follow the [composition plan](01-composition.md) for source preservation.

## How to decide what ships

Use generated fixtures for timing, state, reproducibility and export checks. Start with the focused tests in `test_generate.py`, `test_stepgen.py`, `test_part_parity.py` and `test_slicer_variations.py` as relevant. Follow the [field review](06-track-state.md) and [audition contract](04-experimentation.md). Keep the existing behavior when a control is unset.

For listening, keep tempo, source and playback level comparable. Alternate presentation order. Record the passage, seed, intended change, which version the listener preferred and why, including “neither” and “no difference.” Repeat with both a sparse groove and a busy arrangement before proposing a default. Keep personal audio and listening notes outside the repository.
