"""A one-shot's strength a step (p.vel {step: 0..1}, the drum rack's shape: docs/plans/component-library.md phase 4 step
3) on the server: the render (loops.oneshot_loop: each hit's gain), its cache key (loops.shot_render: only when set),
the strip's signature (strip.part_sig) and the Live export (the one-shot's part, rendered with them). A one-shot with
no strengths renders, keys and signs as before: tests/test_kind_pins.py pins that, and these tests check the empty
forms against it."""
import json

import numpy as np
import pytest

from test_kind_pins import lib, _shot, BPM, SR  # noqa: F401  (the fixture: a scratch library with a sung note)

STEP = int(round(60 / BPM / 4 * SR))


def _read(f):
    import soundfile as sf
    y, sr = sf.read(str(f), dtype="float64", always_2d=True)
    assert sr == SR
    return y.T


def test_a_hit_with_a_strength_plays_that_much_quieter(lib):
    """Each hit at its step's strength: the hit at step 4 at 0.5 is the same audio at half the level; the others are
    as they were. (The note rings under four steps, so the hits do not overlap.)"""
    stems, _ = lib
    a = _read(stems.shot_render(_shot(), BPM, None))
    b = _read(stems.shot_render(_shot(vel={"4": 0.5}), BPM, None))
    c = _read(stems.shot_render(_shot(vel={"0": 0.25, "10": 0.8}), BPM, None))
    assert a.shape == b.shape == c.shape
    h4 = slice(4 * STEP, 10 * STEP)
    rest = np.ones(a.shape[1], bool)
    rest[h4] = False
    assert np.abs(a[:, h4]).max() > 0.05
    assert np.allclose(b[:, h4], 0.5 * a[:, h4], atol=2e-6)          # (PCM_24: a step of 1.2e-7)
    assert np.array_equal(b[:, rest], a[:, rest])
    h0, h10 = slice(0, 4 * STEP), slice(10 * STEP, a.shape[1])
    assert np.allclose(c[:, h0], 0.25 * a[:, h0], atol=2e-6) and np.allclose(c[:, h10], 0.8 * a[:, h10], atol=2e-6)
    assert np.array_equal(c[:, h4], a[:, h4])


def test_a_held_hit_takes_its_strength_too(lib):
    stems, _ = lib
    a = _read(stems.shot_render(_shot(hold=True, steps=[0, 8]), BPM, None))
    b = _read(stems.shot_render(_shot(hold=True, steps=[0, 8], vel={"8": 0.4}), BPM, None))
    h0, h8 = slice(0, 8 * STEP - 1), slice(8 * STEP + 1, 16 * STEP)
    assert np.array_equal(a[:, h0], b[:, h0])
    assert np.abs(a[:, h8]).max() > 0.01 and np.allclose(b[:, h8], 0.4 * a[:, h8], atol=2e-6)


def test_the_cache_key_moves_only_when_a_strength_is_set(lib):
    """No strengths, or an empty set of them, keeps the key as it was (every cached render of a one-shot stays
    found); a strength moves it, and another strength moves it again."""
    stems, _ = lib
    base = stems.shot_render(_shot(), BPM, None).name
    assert stems.shot_render(_shot(vel={}), BPM, None).name == base
    assert stems.shot_render(_shot(vel=None), BPM, None).name == base
    a = stems.shot_render(_shot(vel={"4": 0.5}), BPM, None).name
    b = stems.shot_render(_shot(vel={"4": 0.6}), BPM, None).name
    assert len({base, a, b}) == 3
    from digitalcrate.mix import kinds
    assert "vel" in kinds.KINDS[kinds.SHOT]["plays"] and "vel" not in kinds.SHOT_KEYS


def test_the_strips_signature_counts_a_strength_only_when_set():
    from digitalcrate.mix import strip
    p = _shot()
    assert strip.part_sig(dict(p, vel={})) == strip.part_sig(p)
    q = dict(p, vel={"4": 0.5})
    assert strip.part_sig(q) != strip.part_sig(p) and json.loads(strip.part_sig(q))[-2:] == ["vel", {"4": 0.5}]
    assert not strip.same_audio(p, q) and strip.same_audio(q, dict(q))
    rack = dict(track=None, pads=[dict(sample="k.wav", steps=[0], vel={"0": 0.5})], vel={"0": 0.5})   # (only a one-shot's own counts)
    assert strip.part_sig(rack) == strip.part_sig({k: v for k, v in rack.items() if k != "vel"})


def test_the_live_export_carries_the_strengths(lib, tmp_path):
    """A one-shot goes to Live as its pattern rendered (oneshot_loop: there is no MIDI form for one-shots), so its
    strengths are in the part's audio at the gain the mixer plays (the rack's audio form, rack_loop, puts its
    strengths in the same way); without them the part is the plain render."""
    from digitalcrate.mix import live_export as LE
    stems, _ = lib
    got = {}
    for name, vel in (("plain", None), ("soft", {"4": 0.5})):
        p = _shot(**({"vel": vel} if vel else {}))
        sec = dict(label="A", order=["oneshot"], roles={"oneshot": "oneshot"}, slots={"oneshot": p})
        to = tmp_path / name / f"{name}.als"
        to.parent.mkdir()
        try:
            LE.export(name, BPM, None, [sec], effects="dry", to=to, reveal=False, extras=False, glue=False, master=False)
        except (FileNotFoundError, OSError) as e:
            pytest.skip(f"needs Live's set template: {e}")
        parts = [f for f in to.parent.rglob("*.wav") if f.name.startswith("One-shot")]
        assert len(parts) == 1, sorted(f.name for f in to.parent.rglob("*"))
        got[name] = _read(parts[0])
    a = _read(stems.shot_render(_shot(), BPM, None))
    b = _read(stems.shot_render(_shot(vel={"4": 0.5}), BPM, None))
    assert np.allclose(got["plain"], a, atol=2e-6) and np.allclose(got["soft"], b, atol=2e-6)
    h4 = slice(4 * STEP, 10 * STEP)
    assert np.allclose(got["soft"][:, h4], 0.5 * got["plain"][:, h4], atol=2e-6)
