# DigitalCrate · Studio roadmap

**Current position after component phase 5 (`001092b`).** Follow the [component library plan](component-library.md) for delivery order. The six links below identify areas of work. Their numbers are independent of component phases.

[Playback, bounce and Live](03-rendering.md) now includes a shared browser voice layer, opt-in Master Groove for hits, export previews, selected pass ranges, fixed MIDI and snapshot reference WAVs. Browser and server strip playback distinguish changed bounced stems. The Live drum rack calibration bounce at 120 BPM and 44.1 kHz had no missing MIDI clicks or clipping. The rack comparisons measured zero sample lag and a level difference within 0.34 dB. The listening check passed for those rack examples. Other instruments and effects still need their own Live listening checks when changed.

**Next milestone** · Audition [Develop and Simplify](04-experimentation.md#one-shot-explore) against a real arrangement. Check held sounds across a change of rhythm before extending Explore to other instruments.

**Musical direction** · Use the [musicality audit and listening plan](musicality.md) across these workstreams. The first example is a vocal phrase with a one-shot reply in bar 4. Build the manual placement, expressive controls and safe comparison first. Then test whether a generated reply can leave room for the vocal.

**Harmony direction** · Give musicians separate choices for [mood, harmonic movement, chord detail and optional tension](musicality.md#harmony-by-mood). Let a phrase stay settled or [shape tension and release over time](musicality.md#listening-check-for-tension-over-time). Keep familiar pop progressions alongside more unusual turns and jazz harmony. Compare them over the same melody.

**Creative direction** · During Phase 6, test [musical choices across tracks](musicality.md#creative-direction-across-tracks) in Explore. Start with a listening comparison that varies harmonic familiarity and chord detail independently. Keep the project’s direction separate from a listener’s long-term preferences.

## Read by outcome

| Plan | First change a musician can use | Evidence to expand |
| --- | --- | --- |
| [1 · Composable instruments](01-composition.md) | Open a copy of a melodic stem in the Chopper | Both copies reopen and export with the right source and controls |
| [2 · Contextual recommendations](02-recommendations.md) | Compare three vocals over the playing mix using Fit, Taste or Discover | Matched listening and forward-time results justify changing a default |
| [3 · Playback, bounce and Live](03-rendering.md) | Keep a chosen performance through export and see fidelity limits | Equivalent decisions, verified audio and a Live round trip |
| [4 · Reversible experiments](04-experimentation.md) | Hear rhythm B against A, keep or discard in one action | No lost edits, transport restart or accidental feedback |
| [5 · Performance](05-performance.md) | Drag, generate and switch while the mix stays in time | Measured scheduling headroom, correct edits and bounded resources |
| [6 · Track state](06-track-state.md) | Hear the right bounced stem after a section change | Paired browser and server fixtures catch omitted fields |

## Delivery order

### Baselines and remaining parallel work

Phase 5 covered items 1 and 3. The Brave scheduling probe covers interactive edits and fresh decodes. Deliberate stalls, warm and cold benchmarks and the recommendation coverage review remain independent follow-ups.

1. **3 / R1.** Create a synthetic rack and two-pass event trace. Record source identity, intended beat, duration, choke and wrap behavior. Save the current render pin. Compare browser and server before choosing any new semantics. File discrepancies individually.
2. **5 / P1–P2.** Reuse that fixture with deliberate main-thread stalls and a just-ahead edit. Establish warm and cold benchmark reports. A correct event that arrives late belongs here.
3. **6 / 6A.** Compare two snapshots where only the bounced file changes. Pin browser and server outcomes, then fix both sides together. Keep the bug fix separate from player extraction.
4. **2 / step 1.** Check coverage of real impressions and accepted parts using read-only aggregates. Exclude synthetic and benchmark sessions. Freeze current recommendation results on seeded fixtures. No collection-wide analysis job is needed to make this decision.

### Component phase 5 · Share playback mechanics (delivered)

Follow R2–R3 one player at a time. Use the track inventory from 6B to distinguish source identity from mix settings. Test interrupted loads, repeated playback and bar boundaries on each change. A deliberate audible fix gets its own listening review. Keep new groove semantics separate and preserve legacy playback. Start the source-versus-instrument survey in 1A and proposal generation in 4A while the browser work proceeds.

### Component phase 6 · Deliver the first creative workflow

| Step | Musician-facing outcome | Ready when |
| --- | --- | --- |
| 6.1 · One-shot loop selection (implemented, listening pending) | Choose which loop in a phrase plays the pattern, such as 4 of 4 | Existing Every settings still play on loop 1 of each group. A four-pass fixture agrees in Brave, bounce and Live audio. Undo, reload, snapshots and cache keys preserve the selection. |
| 6.2 · One-shot Variations (implemented, listening pending) | Use the Variations card to place a hit on selected passes, set chance and play fills | The track rule and hit rules have a documented order. Playback and export resolve the same seeded choices. A skipped hit does not cut a held sound. |
| 6.3 · Feel (implemented, three grooves reviewed) | Place generated accents on sounding attacks and preserve manual velocities. Add local swing and seeded humanization one instrument at a time | Zero settings preserve existing renders. With Master Groove enabled, each timing offset is applied once. Check early downbeats, retriggers and loop boundaries. |
| 6.4 · Rhythm proposals (one-shot Develop and Simplify implemented) | Generate a repeatable alternative that changes only the selected rhythm | Identical seeds reproduce the candidate. Source, trim, tuning and effects survive. Generating a candidate leaves the accepted part and history unchanged. |
| 6.5 · Explore (one-shot comparison in progress) | Compare A and B beside Generate, then Keep or Discard | Switch at the next bar during playback and immediately when stopped. Keep creates one undo step. Discard restores the prior dirty state. Save and export use the accepted part. |

Synthetic checks cover Brave, rendered audio and the WAV referenced by a Live set. Try the [eight-bar listening check](musicality.md#eight-bar-listening-check) next. Use focused tests for each change and a short listening review for new timing behavior. Follow the [track-state field review](06-track-state.md) for new saved controls and the [Explore plan](04-experimentation.md) for audition and recovery. Defer persistent trials until recovery is tested.

Once A/B is safe, try **Answer a track** as an optional rhythm direction. Start with programmed Chopper notes as the guide. Hold density constant and listen for phrasing, space and the return to the downbeat.

Begin recommendation scoring in the background for evaluation only. When the audition path can replace a source safely, let the proposed vocal shortlist feed that same path. If evidence is thin, continue shipping Explore independently.

### Component phases 7–8 · Reuse the waveform and pitch editors

Start with two consumers per editor. For regions use a trim and a chop. For pitch use a pitched one-shot and a chopper. Test source-frame positions through zoom, snap, reverse and resampling. Check note and cents changes by comparing events and listening. Profile drags before moving the remaining consumers. Reuse these controls for trial previews and for editing a new instrument copy.

### Component phase 9 · Open new combinations one at a time

Ship the non-vocal Chopper first. Then try a library loop inside the slicer, followed by pitched one-shots and keyboard or MIDI control. Each combination needs explicit source resolution, supported controls, reopening, undo and an export policy. Unsupported combinations stay unavailable with a reason. Continue recommendations and branch recovery independently.

## Decisions shared across plans

| Question | Proposed decision | Responsible plan |
| --- | --- | --- |
| What is saved? | Persist the musical part and its settings. Derive capabilities, resolved events, buffers and ranking features. A pinned trial stores a reproducible part, never a live node | 6, with 4 for history |
| What should sound? | A planner resolves the part for a specified pass, seed and tempo. Consumers use the same musical decisions. Each engine owns its audio objects | 3 |
| When can a result attach? | Match transport generation, slot, part revision and trial identity as applicable. Drop superseded results without replacing newer work | 5 and 4 |
| What can be changed? | Source properties and playback mode determine capabilities. Trial locks narrow them. A suggestion cannot bypass either | 1 and 4 |
| What counts as feedback? | Distinguish shown, heard, kept, saved and explicitly rejected. Existing analytics retain their meanings. Switching and cancelling alone do not imply dislike | 2 |
| What leaves the app? | Preview experimental state locally. Ordinary save and export use accepted state. Explicit branch or performance export shows its scope and any rendered fallback | 3 and 4 |

## End-to-end release rehearsal

Use generated assets for repeatable automation and a separate listening session for musical judgment.

1. Open a legacy mix with a swung rack, a pitched one-shot, an old vocal slicer and two snapshots containing distinct bounced files. Verify no unexpected dirty indicator or changed render key.
2. Play through the wrap. Drag a control while a delayed request completes. Confirm the correct bounce, one choke and uninterrupted timing.
3. Lock the source, audition B, cancel, then repeat and Keep. Undo and redo once. A named save and a fresh browser session must recover the accepted result.
4. Request vocals over the same passage. Switch rapidly, delay the first response and dismiss the panel. Verify the original survives and logs distinguish heard from merely shown.
5. Open a melodic stem copy in the Chopper and save it as a branch. Remove a test source, reopen and relink. Confirm the parent still opens unchanged.
6. Export the accepted branch. Inspect editable notes, media references, conditions and declared exceptions. Open in Live and bounce the same range. Record timing, pitch, tail and editable-device differences.

Run the available subset after each increment. Preserve the smallest failing fixture. Roll back the specific writer, player or ranking policy that failed while retaining readers for any new saved data. Defer universal conversion, automatic score changes, a new scheduler and broad schema rewrites until a concrete case warrants them.
