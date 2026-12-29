# 5 · Keep the music on time while editing

*Since December 29, 2026, the place called Mashup here is called Studio in the app.*

**First deliverable.** Extend the existing benchmark and a small number of browser fixtures so we can answer a specific question. When a dense Mashup is playing and I drag a control, switch snapshots or audition another sound, which hit was late, what blocked it and did the edit take effect on the intended pass?

All targets below are **proposed acceptance budgets**. No baseline was measured for this plan. Profile before changing scheduling, introducing a worker or rewriting any UI. Retain a fast path for ordinary small mixes.

## Reconcile existing work

Read [the earlier performance audit](performance.md) as historical context. It largely examined Sketchpad. Current code has bounded maps for HOLDBUF, PADBUF and CHBUF, an AbortController in lane loading, hidden-tab undo handling and tests for a busy page and last-moment drum edits. Verify those behaviors and reuse the fixtures. Reopening every historical finding would duplicate work.

Mashup's `play` starts `osTick` every 50 ms. One-shots look 250 ms ahead and clamp late starts to the audio clock. Rack and slicer scheduling also look ahead. Slicer passes may use unprocessed material if a bake misses its deadline. `sync` uses a generation token and retries incomplete loads. The existing LAG warning compares the audio clock with wall time. These signals describe distinct failure modes.

| Symptom | Measurement | Likely next investigation |
| --- | --- | --- |
| Wrong beat in preview and bounce | Intended beat from plan 3 | Pattern resolution, offsets, groove |
| Correct beat in plan, late in preview | Intended time vs audio clock at submission, before clamping | Main-thread work and scheduling headroom |
| Timely submission, distorted or silent output | Audio tap, clock drift, graph size and device mode | Audio processing load, idle chains and transitions |
| Right rhythm, wrong timbre on a pass | Requested bake, deadline, selected buffer and fallback count | Worker queue or cache misses |
| Slow opening or replacement | Timed request, render, decode, attach and first audible frame | Server queue, duplicate requests and stale completions |

## P1 · Build a repeatable workload

Extend `tools/perf.py` with optional scenario and JSON output arguments. Keep its existing tab timing and median summary working. Use generated tones, clicks with unique source IDs and a seeded pattern for CI. Use a separate local mirror for realistic scale. The benchmark writes drafts, impressions and renders. Never run it on a listening library or reuse benchmark impressions for recommendation evaluation.

Existing baseline commands on macOS, from the repository root with LIBRARY set to the library directory, are below. Use a fresh destination. Leave the protected server running in one terminal and run the final command in another.

```sh
.venv/bin/python tools/perf.py mirror "$LIBRARY" "$HOME/dc-perf-mirror"
.venv/bin/python tools/perf.py serve "$HOME/dc-perf-mirror" --port 8790
# Second terminal
.venv/bin/python tools/perf.py run http://localhost:8790/ --n 5
```

Record revision, fixture ID, machine, browser, sample rate, buffer mode, power state, visibility and cache state. Separate first open with empty generated caches, warm reload and already-decoded playback. Use separate fixture directories for cold runs. Do not clear the user's caches. Run paired before/after trials on the same machine, alternating order. Time at least five opens per case and retain raw values. Use percentiles for hundreds of interactions or events, never infer a tail percentile from five opens.

| Scenario | Scripted actions | Verify |
| --- | --- | --- |
| Small | Four active slots, dry clicks at 100 BPM, 32 bars | Align clock origin, prove zero missing and duplicate hits |
| Dense | Twelve slots including two racks, held one-shot, chopper, slicer, stem effects and returns. Repeat at 140 and 200 BPM | CPU pressure, scheduled lead, tails, missed bakes and mute recovery |
| Edit | Drag a trim for 3 s, resize a selection, change pitch, generate, undo and toggle a step 50–125 ms before it plays | Gesture stays captured, correct pass, one undo per gesture |
| Load | Switch A → B → C rapidly, delay A, fail B, change tempo, then reopen C | Only C installs audio, retry count is bounded, old results never attach |
| Stress | Block the main thread for 50, 120, 190 and 300 ms at varied tick offsets | First missed deadline, no duplicated recovery hits, no incorrect shift of subsequent bars |
| Soak | Repeat open, play, solo, replace, undo, stop and close 30 times after warmup | Retained buffers, pending work, listeners, node lifetimes and steady-state memory |

Use headless runs for reproducible behavior and an audible foreground browser on the target device for listening and hardware pressure. Exercise stable and low buffer modes. Record backgrounding, sleep/resume and output-device changes separately from foreground budgets.

## P2 · Instrument boundaries

- Add an opt-in bounded ring of numeric events behind the test harness. Capture transport generation, slot, pass, step, intended audio time, tick time, submission time, actual requested start, cancellation and completion. Correlate with the event identities from [plan 3](03-rendering.md). No JSON formatting or network logging in the scheduler. Flush after stopping. Discard paths and track names.
- Calculate lead as intended time minus audio clock at submission. A negative value measures a missed deadline even if the scheduled call clamps to now. For processed sounds include pickup and attack compensation. Match actual output using dry synthetic impulses on isolated buses. Subtract the known graph delay. A scheduled timestamp alone cannot prove audible timing.
- Observe long tasks where supported, animation-frame gaps, input-to-next-paint, waveform recomputations, `draw` calls, retries, request counts, bytes and phase durations. Split server queue time from DSP and network using request IDs and monotonic durations on each side. Never subtract clocks from different processes.
- Track distinct AudioBuffer bytes as length × channels × 4, counting shared references once. Count outstanding sources, nodes and jobs by owner. Keep diagnostics free of strong references to audio objects. Compare instrumented and uninstrumented runs to bound measurement overhead.

## P3 · Decide using evidence

| Proposed gate | Initial criterion | Where enforced |
| --- | --- | --- |
| Correctness | Zero missing, duplicate or stale events on deterministic normal runs. Intentional rests and cancellations are explicit | CI with controlled fixtures |
| Playback | At most 2 ms late at submission in the dry 190 ms stress case. Report observed onset error separately with sample rate and quantum | Reference machine first. Preserve existing Sketchpad test |
| Responsiveness | p95 input-to-paint below 50 ms during drags. No lost pointer capture | Foreground benchmark |
| Opening | Flag a median regression over 10% and 100 ms on paired runs. Track first usable edit and complete audio independently | Report first, gate after variance is known |
| Resources | After stop and tails settle, no orphan tasks or voices. Retained cache bytes plateau under a documented budget | Soak test and local profile |

The 300 ms stall intentionally exceeds the current one-shot lookahead. Report recovery behavior and the first failure boundary. Do not silently discard a hit to satisfy a latency target. Store raw traces for failed synthetic runs. Avoid hard wall-clock CI thresholds until repeated controls establish noise.

## P4 · Apply the smallest measured fix

1. **If redraw dominates**, separate playhead and drag overlays from static peaks and rows. Coalesce paints per animation frame, always commit the last pointer value, preserve focused controls and pointer capture. Key peaks by buffer identity, range and display resolution. Share with component phase 7. Verify actual recomputation counts.
2. **If loading dominates**, coalesce identical requests with reference-counted consumers. Preserve existing sync and ownership checks. Cancel only obsolete consumers, ignore stale errors and retry genuine failures. A cancelled browser fetch may leave a server render running. Measure it before adding cooperative cancellation. Prioritize audible material over speculative prefetch and recommendation previews.
3. **If deadlines still slip**, isolate common clock arithmetic and cancellation handling. Keep instrument-specific planners. Test a longer horizon only with cancellable future events indexed by transport, slot and step. Edits inside the horizon must replace future hits exactly once without truncating active tails. Preserve separate slicer gate and bake behavior. Compare with baseline before considering a different scheduler.
4. **If audio processing dominates**, profile graph branches with effects toggled individually. Reuse existing idle-chain behavior. Test solo, mute, snapshot recalls, released tails and click-free reconnection. Propose quality changes only as explicit choices. Avoid automatically modifying an exported mix.
5. **If memory grows**, distinguish reachable cache entries from leaked owners. Apply byte limits to the measured offender, protect active voices, evict unused entries first and drop rejected promises. Verify a reloaded buffer is musically identical. Avoid global eviction when switching tabs.

## P5 · Release and maintain

Start with `tests/test_ui.py` cases for the busy page, just-ahead drum edit and muted tracks. Add the Mashup matrix beside the existing Playwright fixtures. Run the new scenarios against phase 5 player changes and again when waveform, pitch, A/B audition or recommendation work changes load. Pair tests with a short audible session covering held notes, vocal attacks and effect tails.

Land instrumentation independently. For each optimization attach before/after traces, exact repro, listening result and a rollback path to the prior scheduler, cache policy or redraw path. Reject a faster build that loses edits, changes rendered audio or hides fallback playback. A sound-preserving result with no measurable benefit does not justify added complexity.

[Studio roadmap and delivery order](studio-roadmap.md)
