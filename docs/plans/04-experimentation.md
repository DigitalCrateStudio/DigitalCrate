# 4 · Make experimentation reversible

**Proposal.** Let a producer keep a kick pattern, audition three alternative top lines over it, save one as a separate mix and recover a discarded version tomorrow. The original must remain recoverable even after closing the browser.

## Respect the existing boundaries

`static/mx-generate.js` already owns Generate. Its per-kind options supply sequence creation, writes, feel and completion. The seed in `p.rseed` also drives density changes. In `studio.js`, Mashup undo uses `UN`, per-slot browsing uses `hpush` and `hgo` with a 40-entry limit, and `BLEND` snapshots participate in arrangements and export. Keep these separate. A trial is an uncommitted alternative. A branch is a saved independent mix. A snapshot is still a musical section.

## One-shot Explore

On a one-shot, vocal one-shot or pad, open **Explore** next to Generate. A is the current pattern, including unsaved work. B is a temporary rhythm. **Develop** adds replies in rests while retaining the existing hits. **Simplify** removes weaker subdivisions while protecting the first hit in each bar, quarter-note hits and recurring eighth-note positions. Manually set strengths, gates, hit rules and pitch boundaries constrain both operations.

Choose all bars or one bar. The selection at opening supplies initial pins. Click a step in the comparison to pin or release a hit or rest. Amount takes a share of the proposed changes. **New idea** looks for a distinct pattern. **Previous** revisits the earlier seed using the current controls. The original grid, saved mix and export remain on A. **Keep B** applies only the changed hits and strengths in one undo step. **Discard** or Escape inside the panel closes it.

Starting A or B from stopped plays the mix. During playback the scheduler switches at the first bar it has yet to schedule. Held sounds currently restart the transport so a previous sustained note cannot overlap the new version. Seamless handoff for held notes and retiring already scheduled tails remain open. Closing the panel ends a comparison it started. Trials are temporary and never enter saved snapshots.

## First workflow

1. Open **Explore** beside Generate. A is the current saved or unsaved sound. Select rhythm and leave everything else fixed. B is generated from A. Show the target, affected step count and next switch point.
2. During playback tap A or B to switch on the next bar without restarting the transport. When stopped switch immediately. Offer **Another**, **Previous**, **Keep**, **Discard** and eventually **Save as branch**. A stays fixed across draws.
3. Keep creates one undo step and one relevant slot history entry. Discard restores A and its prior dirty state. Escape cancels within this panel. Preserve existing direct Generate, dice and keyboard shortcuts outside it.

## Implementation slices

### A. Pure proposal generation

Extract a deterministic candidate operation from GEN, leaving existing press behavior covered by `tests/test_generate.py` and `test_stepgen.py`. Pass a serialized part, target mask, range, seed, mutation amount and generator version. Give the operation read-only derived inputs such as valid voices and onsets separately. Never clone Web Audio nodes, DOM objects or network handles. Return a validated part and a changed-field summary. Route all randomness in the new path through seeded draws, including feel. Preserve existing seed interpretation and JS/Python step generator parity.

Start with one-shot rhythm. Compare the full-strength unconstrained path to existing Generate with identical draws. Add rack, slicer and chopper adapters individually. A rack may have multiple simultaneous hits, so retain its full per-pad state when merging. Slicer and chopper holds must remain valid. Treat the generator's single voice per step as a proposal, never as a lossless storage format.

### B. Locks, targets and mutation

Use the current slot lock as the outer protection for automatic replacement. Keep its existing meaning outside Explore. In Explore add group pins plus a grid selection to limit scope. First ship session-only pins. If persisted later, register them as editing preferences excluded from audio signatures.

| Target | Allowed mutation | Invariant |
|---|---|---|
| Rhythm | Trigger positions and valid gates | Source and pitch controls stay fixed |
| Voice | Reassign existing hits to available voices | Trigger times stay fixed |
| Pitch | Notes on supported pitched parts | Source, timing and locked notes stay fixed |
| Feel | Velocity, accents, timing offsets once available | Keep grid locations and pattern length |
| Source | Pick a compatible replacement | Preserve playable mapping, routing and timing or decline |

Pins override selection and targets. Treat linked holds and ties as one unit. If changing a hit would require editing a locked neighbor, skip it. Validate after merge. Report why no change was possible when every option is blocked. Never silently relax a constraint.

Define amount as the share of eligible musical units allowed to change. At zero return A exactly. At full strength allow the complete eligible proposal. Use a stable seeded ordering and a growing prefix for intermediate amounts. Derive every slider movement from A and the same proposal. Avoid cumulative drift. Display actual changes because some generated steps already match. Preserve density behavior by storing the actual result and testing a subsequent density adjustment with pinned steps.

### C. Isolated audition

Create a candidate buffer outside `MX.slots` with baseline signature, slot ID, context revision, candidate ID and request token. Use the same planner and effect routing as normal playback. Preload only the next candidate. Switch voices at a common transport boundary, retiring scheduled old hits at the switch and handling tails consistently. If B misses the deadline keep A playing and queue the next bar. Drop stale responses and release unused resources.

Initially permit one trial at a time. Invalidate on conflicting edits, slot deletion, undo, snapshot change, project tempo or key changes and mix load. Explain when the user must regenerate. Keep unrelated live fader edits by applying only the accepted delta. Explicitly label export as using the committed mix and offer Keep first. Autosave, favorites, arrangement snapshots and recommendation feedback must never observe a temporary slot swap.

### D. Commit and history

On Keep recheck the baseline, validate the delta and call the existing edit completion flow once. Prevent undo coalescing with the preceding or following edit. Update signatures, redraw and record history exactly once. For an identical candidate perform no edit. Compare history using the shared track-state semantics so changes in strength or pitch cannot disappear. Undo returns A, redo returns the exact accepted B without generation or network picks.

Add a bounded **Recent trials** view per mix, separately from undo. Start with a proposed cap of 20 unpinned trials per mix, plus explicit pins. Store the full materialized part, stable source references, seed, generator version, baseline signature, target mask, amount and timestamp. Persist through a versioned local server store keyed by stable mix identity. For unnamed mixes keep session history until first save. Warn when a referenced file is missing. Offer preview or restore as a copy when the slot type has changed. Never prune underlying library audio when deleting history.

### E. Branches and recommendation feedback

Save a branch by copying the full serialized current mix including unsaved edits, arrangement, automation and routing, then applying B to the active section only. Show the scope before saving. Reuse the mix save API with a fresh ID and optional parent ID and revision. Ensure independent mutable data and retain references to any managed bounces. Opening, renaming or deleting a branch must leave its parent usable and vice versa. On failed save preserve the trial and leave the parent untouched. Defer merging branches.

For source trials, use the recommendation plan's compatible candidates and record exposure only after audible playback. Distinguish preview, switch, keep, explicit dislike and branch. Fast cycling and discard are ambiguous feedback. Deduplicate repeated A/B switches. Store no trial audio in event logs.

## Checks and rollout

- Property tests across seeds and masks cover unchanged locked values, legal voices, ties, deterministic replay, zero amount, stable slider reversal, silent sources and no-op proposals.
- Browser tests cover A/B/A at different bar lengths, rapid switching, delayed fetch, stale requests, cancellation, one undo per Keep, dirty-state preservation, saved section isolation and focus-safe shortcuts.
- Compare accepted B with bounce and Live through the parity fixtures. Stress switching under the performance plan. Verify no leaked voices or buffers after 100 switches.
- Reopen a branch and a pinned trial after restarting the server. Simulate source deletion and a failed write. Confirm ordinary Generate still works with Explore disabled.
- Ship A–C with Keep and undo for one-shot rhythm first. Extend each target independently. Add persistent history and branches once serialization is stable. Judge success by time to compare alternatives, successful recovery after interruption and absence of accidental edits. Keep rate is diagnostic, since rejecting ideas is part of the workflow.

[Studio roadmap and delivery order](studio-roadmap.md)
