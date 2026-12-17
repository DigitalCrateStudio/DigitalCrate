# 6 · Track state across the browser, renderer and Live

**Goal.** A developer adding a field can see which paths it affects, and a missed path fails a focused test. A musician can reopen yesterday's mix, undo today's change and export either version without losing a setting or hearing a stale render.

This extends phases 1–2 of [the component library](component-library.md). Start before adding new capabilities. Ship the first bug fix independently of the larger design.

## Where the contracts already live

| Owner | Authority today | Keep separate |
| --- | --- | --- |
| `digitalcrate/static/studio.js` | `TK`, `tkF`, `tkOf`, `tkKept`, `kindOf`, `adopt` | Slot identity, replacement policy, saved values, history and browser resources |
| `digitalcrate/mix/kinds.py` | `kind_of`, `role_kind`, `KINDS`, ordered cache fields | Recognition from a payload versus dispatch from a slot role |
| `BL.sameAudio` and `mix/strip.py::same_audio` | Whether a snapshot transition can continue the same source | Source continuity versus mixer automation and exact file identity |
| `mix/loops.py`, `mix/vchop.py`, `mix/live_export.py`, `mix/slicer_live.py` | Actual audio dependencies and Live mapping | Which stage consumes a value, including conditions and transformations |
| `tests/test_kind_roundtrip.py`, `test_kind_pins.py`, `test_kinds_server.py` | Existing browser round trips, signatures, cache names and dispatch | Preserve fixtures independently from production definitions |

The browser already classifies fields. P identifies a part for undo, I carries information, S allows defaults, C is specific to the current track, D is derived, R is runtime and K follows a replacement. Flags combine. **P alone cannot define an audio cache key.** A one-shot's steps are C and change the sound. A level change belongs to the mix and can leave a dry source intact. The bus has its own table. Underscore fields stay out of saved JSON.

## 6A · Fix one demonstrable mismatch first

1. Extend the existing strip and browser fixtures with adjacent snapshots sharing slot, source track, bar and tuning. Vary only the stem's bounce reference. Cover original → bounce, A → B, A → A and missing → missing. Include a file-only bounce, duplicate slot IDs across snapshots, muted/empty cases and the existing bounced *slicer layer* case as a control.
2. Record both the row classification and which asset the transition actually plays. For audible A → B expect `change`. Identical A → A remains `same` when other relevant settings match. Preserve enter/exit precedence. Confirm the stored reference shape from the writer. Compare its stable source identity on both sides, normalizing the same empty forms. Never compare buffers or temporary playback URLs.
3. Change the stem branch in both comparators together. Verify preview and exported strip switch to the correct synthetic tone. Keep the existing fade/transition rules. Add a release note for previously misclassified transitions. No cache format change should be needed for this comparison.
4. Reconcile stale notes. The current `slicer_live._cond` already reads dictionary keys as strings or integers and accepts lists. Pin equivalent inputs with track-level `acond`, absent steps, and per-step overrides. Only change the reader if a failing fixture demonstrates a discrepancy.

**Exit** when both engines agree on the fixture and unaffected transition and render pins remain unchanged. Revert this paired change as a unit if it changes unrelated transitions.

## 6B · Publish the field inventory as a test artifact

Extract a serializable view of TK through the existing test harness and a corresponding Python view from kinds.py. Add a small test-only mapping for role aliases, nested paths and intentional exceptions. Generate a human-readable coverage report from those views during tests. Avoid a third hand-maintained copy of every default. Keep runtime loading independent of this report.

Use a row per logical path with kind, persisted name, unset semantics, owner, flags, source comparison, dry key, playback consumer, export handling and fixture. Values can be conditional, for example “only include when set”. Give each exemption a reason. Distinguish missing, null, zero, false and empty containers. Compare canonical projections across languages only where their responsibilities overlap.

| Example | Save/defaults and replacement | Audio proof |
| --- | --- | --- |
| One-shot `vel` | Track-specific, empty legacy pattern preserved | Hit strength changes. Absent velocity retains the old key |
| Stem `bounce` | Part identity, never a template choice | Switching file changes strip continuity and chosen source |
| `db` | Defaultable, follows replacement | Gain changes downstream. Dry cache remains reusable |
| `solo`, buffers, pending requests | Session-only, test replacement separately | Never leak into serialized state |
| Chopper `loops` | C on chopper, P on slicer | Undo restores chops and refreshes owned material |
| Rack pad `takes`, slicer layer `bounce` | Nested path owned by its parent | Changing a child invalidates the correct parent render |

Seed fixtures with **realistic valid values** per kind. Use an independent expected outcome table for critical fields. Discover actual fields from creation, edits, imports, saves and exports in tests. An unknown new field in emitted state should fail with kind, path and producer. Reading a user's old mix must remain tolerant. First characterize what the current reader drops. Preserve unknown data only through an explicit compatible extension path, never by serializing the runtime object wholesale.

## 6C · Consolidate one path per change

1. **Routing.** Trace `layers.py` and `serve.py` from request to renderer. Capture representative payloads before replacing equivalent local checks with the shared helpers. Keep role-aware dispatch for empty slots. Cover a vocal one-shot, a pad, absent `from`, a vocal slicer, a bounced stem and ambiguous historical payloads. Document differences between page roles and server kinds. Never infer the instrument exclusively from a future source type.
2. **Comparison.** Give each kind a pure projection for source continuity and a separately named dry-render dependency list. Preserve existing numeric normalization, conditional omissions, field order and hash serialization. Delegate exceptional pitch, envelope, condition and nested-layer rules to named functions. Check equality under JSON round trips, including different dictionary insertion orders. Report differences before changing behavior.
3. **History.** Trace `undoNote`, dirty checking, named saves, snapshots, defaults, duplicate and replacement. Replace any remaining fragile serialized-string exclusions with typed projections one exclusion at a time. Test late metadata arriving during a drag, one undo per gesture, edit after undo clearing redo, and a save followed by a delayed decode. A stale completion must never attach to the replacement slot.
4. **Export.** For each audible path classify handling as editable parameter, rendered into media, mix-stage effect, or unsupported with an explicit user message. Verify what the exporter actually writes. Share the fixtures with plan 3. Keep UI-only state out of Live metadata by default.

Stop after each kind to compare outputs. Begin with one-shots, then rack children, slicer layers, chopper material, stems and the bus. Move an invariant into shared declarative data only after the same rule has been demonstrated on both sides. Keep DSP, UI lifecycle and file hashing in their owning language.

## 6D · Evolution and rollback

Use the existing saved mix version mechanism only when a format change is unavoidable. Read older payloads into a copy, apply ordered idempotent migrations, then validate. Opening a mix must not rewrite its file. Preserve earlier names as read aliases through the supported compatibility window. If a newer format cannot be interpreted safely, offer a copy or read-only view before any overwrite. Test named saves, browser recovery, snapshots and defaults independently. Preserve the original for recovery.

For a deliberately changed sound, add a separate opt-in or explicit migration with an A/B fixture. Include new dependencies only for the affected render stage. Keep old caches available and avoid library-wide invalidation. Roll back readers last if newly written data depends on them.

## Review gate for every new field

- Declare owner, scope, default and meaning of absence. Supply at least one non-default and one legacy fixture.
- Mutate only that field. Assert which of save, duplicate, undo, replacement, dirty state, default capture, source reuse, cache key, preview, bounce and Live should change. Include a negative assertion.
- For nested arrays test reorder, removal and deep-copy independence. For async changes test a slow old result arriving last.
- Run the targeted suites below, then the repository's full normal and browser suites. Review any changed golden values as behavior changes.

```sh
.venv/bin/python -m pytest -q tests/test_kinds_server.py tests/test_kind_pins.py tests/test_hit_pins.py tests/test_slicer_live.py
.venv/bin/python -m pytest -q --ui tests/test_kind_roundtrip.py tests/test_slicer_bounce.py
```

**Completion criterion.** Implement the next real field from phase 6 using this process. A deliberately omitted field, stale comparison and missing Live mapping each fail with a useful path. Reassess generation of shared definitions only if this still requires routinely editing duplicate tables.

[Studio roadmap and delivery order](studio-roadmap.md)
