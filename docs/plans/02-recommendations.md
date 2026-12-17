# 2 · Recommendations that hear the mix

**Proposal for DigitalCrate.** Start with a single decision. While a four-bar drums-and-bass loop plays, ask for three vocal alternatives. Hear each over the same bars at the pitch and speed it would actually use. Keep one or dismiss all three without losing the original. The goal is fewer auditions to find a keeper while retaining the breadth of the collection.

This extends [the recommendation plan](recommend.md), especially its phase 4 evidence requirement. Its numbering is independent of the [component library](component-library.md). The first two increments can proceed alongside the browser renderer. Richer timing features depend on agreement about what plays.

## Where to start

- In `digitalcrate/mix/dice.py`, `features`, `_candidates` and `pick` already handle stem scoring, candidate selection and a randomized draw. Taste influences rank. It stays out of the draw's score multiplier because counting it twice previously concentrated rolls on a handful of songs.
- Trace `mix/fits.py:top_fits` for lists and `mix/samples.py` for sample deals. Preserve existing chord, played-note, clarity, transposition and song diversity logic. A second harmony bonus would double count evidence.
- `mix/deals.py` currently declares policy 10, newer than the policy 2 discussion in the original plan. Its context excludes the target slot. It logs up to 40 candidates, tail totals, the chosen item and probabilities for draws. Prefetch and actual delivery are separate. Review the current code before assigning the next version.
- Reuse `reco/live.py`, `reco/rejected.py`, `reco/tasks.py`, `reco/eval.py` and the Taste settings. Keep learned preferences local. No additional service, network inference or mandatory embedding model.
- The previous by-song gains had wide forward-time uncertainty, especially for bass. Recheck on today's data per role. The private research script `vibe_eval.py` uses held-out same-song partners with artist controls. Use that idea as a retrieval sanity check only. A recorded arrangement cannot tell us whether a listener likes an unfamiliar pairing. Keep private scripts, library metadata and caches out of the repository.

## Interaction and choice

Add **Suggest** beside the existing slot actions. Open a small panel with the current part pinned as Original, three alternatives and a single mode selector. Preserve the existing dice gesture, filters, shortcuts and distribution. Start with Fit in this panel only. Remember the last explicit mode as a local preference. Opening a saved mix must never require a model or reselect a part.

| Mode | Ranking within eligible material | Example explanation when supported |
| --- | --- | --- |
| Fit | Prioritize compatible notes, timing and space around the other parts | “Voice enters after the snare fill” |
| Taste | Keep a musical compatibility floor and favor the listener's learned preferences | “Similar to your starred vocals” |
| Discover | Keep that floor, reward less-heard songs and reduce repetition across the three choices | “Unheard artist, close harmonic fit” |

Only show explanations backed by measured features. For example, onset overlap alone supports “Few overlapping attacks”. Detecting a fill needs separate evidence. Show actual pitch shift, tempo ratio and source. Distinguish “No recent plays recorded” from “Never played”. With sparse preference data, show “Using Fit until there’s enough listening history”. Never infer dislike from a missing rating.

Preview switches on the same transport boundary, preserving loop position, mute/solo and the original gain. Use the shared audition and cancellation path from the experimentation work. Keep commits the exact selected source, bounds, rate and pitch as one undo operation. Cancel, Escape, panel close and failed audio loads restore the original. If mix state changes, invalidate the results and offer refresh. Ignore responses for obsolete requests. Leave a slot alone when locked. Preserve rhythm, tuning and other locked fields when replacing a source. Explain incompatible locks and offer fewer choices when needed.

## Implementation sequence

### 1. Measure the existing policy and pin the control

1. Add a read-only coverage report to the evaluation harness. Group by surface, policy, role and week. Count unique sessions, displayed items, heard items, outcomes, repeated saves, missing joins, candidates with known probabilities and the proportion of probability mass in the tail. Report incomplete historical fields as unknown.
2. Capture synthetic fixtures for an empty mix, drums only, a tonal mix, a muted part, a solo, a repeated song, a sparse library and an unavailable file. Pin candidate membership, score components, ordered probabilities and selected item with fixed seeds. Verify the feature flag off path consumes the same random draws.
3. Benchmark warm and cold requests on representative small and large libraries. Report median and p95, cache size, unique artists and songs per 200 draws and top-five song share. Keep fixtures independent of personal data.

**Exit** when a control run is reproducible and the report identifies which comparisons the logged data can support. Missing outcomes block training, while feature and interface work can proceed.

### 2. Build a read-only mix description

Introduce a pure helper in proposed `mix/context.py`. Inputs are the normalized mix, target slot, requested role, bar range and any retained pattern. Output includes tempo, key, bar count, other audible sources, per-step activity, optional pitch-class evidence, confidence masks and a stable revision. Reuse current key and fit helpers. Keep the removed source's role and phrasing in a separate optional replacement reference so it cannot score itself as accompaniment.

- Start with one cycle of the requested length at sixteenth-note resolution. Map source bars through the actual rate, offset, reversal and loop boundaries. Split notes across bins by duration. Use fractional offsets for close attacks. Test half-time, double-time, pickups, wrap and noninteger BPM.
- For patterned parts, consume the same planned hits as playback and export once available. Use existing played-note estimates meanwhile. For conditional steps, label expected activity explicitly or evaluate a fixed cycle. Never advance the transport's random generator. Mask unsupported transformations instead of treating them as silence.
- Cache source descriptors by audio revision, region and analysis version. Cache the assembled context by audible state, target slot, range, locks and descriptor version. Keep model weights and recent exposure revisions in the ranking cache only. Exclude UI focus and hover. Invalidate after edits, undo, snapshot changes or source replacement.
- Return immediately with existing evidence on cache misses. Build optional descriptors off the playback path, with bounded work, cancellation and a clear-cache action. Freeze the ordering of a visible list until refresh.

**Exit** when excluding a slot or silencing another changes only the expected evidence, and unknown inputs reproduce the baseline fit.

### 3. Rank a shortlist in shadow mode

Use the current eligibility rules for source policy, availability, role, tempo, user filters, exclusions and explicit locks. Preserve the existing rejection penalty once. Collect the existing top candidates before the final draw. First rescore at most 24 distinct song candidates and compare against a wider offline pool to quantify missed choices. The current early selection of a best region can hide a better phrase. If measured recall suffers, retain two regions per shortlisted song before rescoring and collapse to one afterward.

| Evidence | First calculation | Guardrail |
| --- | --- | --- |
| Musical fit | Existing musical score with the personal taste contribution separated | Preserve role-specific weights and low-confidence handling |
| Phrase space | Compare candidate activity with existing lead activity over occupied steps | Simultaneous attacks may be desirable for drums and bass |
| Spectral space | Compare gain-adjusted low, mid and high band energy only in overlapping active windows | Normalize loudness and bound the bonus so silence cannot win |
| Replacement similarity | Compare duration, attack density and register with the outgoing part | Enable only for an explicit “Similar role” request |
| Personal taste | Reuse the shared predictor and current evidence threshold | Avoid own-song leakage during evaluation |
| Novelty | Recent heard count by song and artist plus distance to already selected candidates | Missing history has neutral weight |

Start with the first two rows and existing taste and history. Add spectral analysis only after the inexpensive baseline has been evaluated. Use a small, versioned configuration. As a testable starting point, express available scores as within-role percentile ranks with tied values sharing a rank. Fit combines 80% current musical evidence and 20% phrase space. Taste combines 60% Fit and 40% taste. Discover combines 70% Fit and 30% novelty. Renormalize over supported signals. Apply existing penalties in their native units before ranking, and keep a fixture proving a repeatedly rejected item cannot be promoted solely for novelty. For small pools with indistinguishable evidence, keep baseline order.

Initially restrict Taste and Discover to the upper half by Fit, retaining at least three eligible options if available. This relative floor cannot guarantee good compatibility. Warn when absolute fit evidence is weak. Greedily prefer distinct songs, then different artists, relaxing artist variety first. Log relaxations. These weights, pool sizes and cutoffs are proposed experiments. Shadow mode records comparisons locally without changing draws, presenting unheard results as impressions or blocking playback.

### 4. Ship an opt-in vocal shortlist

Extend the existing suggestions request with optional mode, role, request revision and limit. Old callers get the old response. Return a list identifier and stable candidate identifiers, existing playable part payloads, source revision, applied transforms and up to two evidence-backed reasons. Keep the panel behind a local setting. Use a list-specific policy key and version. Bump the deal policy when actual drawing rules change.

Record list delivery, audition start, explicit keep, explicit rejection and subsequent save separately. Attach list ID, item ID, position, mode, context version, policy, frozen component scores and a session-local request ID. Reuse existing list and outcome hooks where their semantics match. Keep the chosen candidate even beyond a truncated log. Deduplicate network retries and repeated saves. Treat stepping through previews as exploration. Do not penalize three alternatives when only one was heard. Keep logging best-effort under database contention. Store IDs and summaries only, never audio or absolute paths.

A deterministic top-three list has no randomized exposure outside the list. Leave unknown draw probabilities null. For a later opt-in comparison, randomly assign the whole request to control or challenger and record the assignment probability separately from item probabilities. Never estimate unbiased effects for candidates that had zero chance of exposure.

### 5. Evaluate and extend one role at a time

- Extend `tests/test_reco.py`, `test_reco_live.py` and `test_reco_mashup.py` with frozen request replay, missing data, normalization, rejection decay, strict locks, mode fallback, deterministic ties and disabled-mode equivalence. Add browser tests for stale responses, repeated clicks, uninterrupted transport, cancel, Keep, undo, save and reopen.
- Use held-out songs and forward-time splits. Fit all learned transforms on training data only. Compare the current policy, Fit, each single feature addition and the complete challenger on identical pools. Report within-slot AUC where meaningful, NDCG@3 for labeled lists, coverage and paired intervals grouped by session or song. Do not label unplayed candidates negative.
- Run a blind listening comparison on matched mixes with equal monitoring levels and randomized order. Include sparse and dense arrangements, weak tonality, swung drums and high stretch. Allow ties and neither. Record audible clashes, timing, usefulness and surprise separately.
- For actual use, measure heard alternatives before a keep, keep-to-save conversion, immediate undo, abandonment, repeat exposure, unique songs and top-five share. Compare modes against matched controls within role. Users selecting Discover themselves introduce selection bias. Report those results descriptively.
- Proposed budget for warm rescoring is at most 50 ms additional p95 on the same machine, with no synchronous decoding during a roll. Fall back to the existing list on timeout. Check playback timing under concurrent requests against the performance plan.
- Apply the promotion rule in [recommend.md](recommend.md) per surface. Require evidence of improvement, no material forward-time regression, acceptable breadth and a listening pass before changing defaults. If intervals are inconclusive, retain the opt-in mode and gather more evidence. Discover should increase artist breadth without materially reducing keeps. Agree on the tolerated reduction before running the comparison.

Expand first to pitched stems, then drums with role-specific rhythm evidence, then one-shots and pads through their own song-aware selector. Treat counter-melody retrieval as a separate later experiment requiring reliable note timing, register and contour. Keep Samples, Scout, mining and edit recommendations unchanged until independently evaluated.

## Rollback and first review

Disable the panel, bypass new scoring and retain the existing Taste switches. Version optional log fields and discard derived caches independently. Already accepted parts must open, bounce and export with the feature disabled. The first review should contain only the coverage report, baseline fixtures and timing measurements. Use those results to select the first role with adequate evidence and confirm whether vocals remain the best starting point.

[Studio roadmap and delivery order](studio-roadmap.md)
