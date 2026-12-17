"""Vocal Chopper timing and gain in the bounce and Live note plan."""
import numpy as np
import pytest
import soundfile as sf

from digitalcrate.mix import kinds, slicer_live, vchop
from test_part_parity import CHOP, SR, signal  # noqa: F401


def _notes(p, root):
    notes, beats = slicer_live.build_chopper(p, 100, root, dict(pads=[], keys={}), root)
    return [(t, length, velocity) for t, _, length, velocity, _ in notes], beats


@pytest.mark.parametrize("res", [8, 16, 32])
def test_swing_moves_the_attack_and_release_with_master_once(signal, res):
    seq = [-1, 0, 0, 0] + [-1] * (res - 4)
    p = dict(CHOP, res=res, seq=seq, cond=None, shotSwing=.2, hitGroove=[.1] * 16)
    beat = 4 / res
    start = 1.2 * beat + .025
    end = 4 * beat + .025
    notes, beats = _notes(p, signal.parent)
    assert beats == 4
    assert notes[0] == pytest.approx((start, (end - start) * .98, 100))
    wav = signal.parent / "swing.wav"
    assert vchop.vchop_loop(p, 100, wav) == 4
    on = np.flatnonzero(sf.read(wav)[0][:, 0])
    assert on[0] == pytest.approx(start * .6 * SR, abs=2)
    # A long note can exhaust its half-second chop before the release.
    assert on[-1] == pytest.approx(min(end * .6, start * .6 + .5) * SR, abs=3)


def test_timing_wraps_to_the_next_pass_and_dynamics_scale_the_accent(signal):
    p = dict(CHOP, seq=[0] + [-1] * 14 + [1], cond=None,
             acc=[1] + [0] * 15, accAmt=50, shotTime=1, shotDynamics=.75, feelSeed=19)
    notes, _ = _notes(p, signal.parent)
    (first, last) = vchop.chop_plan(p, 100)["hits"]
    assert last["endBeat"] == pytest.approx(first["startBeat"] + 4)
    wav = signal.parent / "timing.wav"
    vchop.vchop_loop(p, 100, wav)
    audio = sf.read(wav)[0][:, 0]
    for hit, note, accent, sample in zip([first, last], notes, [113.5, 70], [.125, .3125]):
        offset, gain = kinds.feel_offset_gain(p, hit["s0"], .15)
        start = hit["s0"] / 4 + offset / .6
        assert hit["startBeat"] == pytest.approx(start)
        assert hit["vel"] == pytest.approx(accent * gain)
        assert note[0] == pytest.approx(start % 4)
        assert note[2] == min(127, round(accent * gain))
        assert audio[round((start * .6 + .02) * SR) % len(audio)] == pytest.approx(sample * accent * gain / 100)


def test_chopper_feel_seed_alone_preserves_the_original_bounce(signal):
    plain, seeded = signal.parent / "plain.wav", signal.parent / "seeded.wav"
    vchop.vchop_loop(CHOP, 100, plain)
    vchop.vchop_loop(dict(CHOP, feelSeed=12, shotSwing=0, shotTime=0, shotDynamics=0), 100, seeded)
    assert plain.read_bytes() == seeded.read_bytes()
