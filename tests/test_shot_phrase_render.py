"""Pattern-level and per-step one-shot conditions in the strip and Live audio."""
import numpy as np
import pytest
import soundfile as sf

from digitalcrate import config as C
from digitalcrate.mix import kinds, loops, strip


@pytest.fixture
def part(tmp_path, monkeypatch, stems_scratch):
    sample = tmp_path / "tick.wav"
    sf.write(sample, np.full((C.SR // 2, 2), .4, np.float32), C.SR, subtype="FLOAT")
    monkeypatch.setattr(loops, "shot_source", lambda *args: sample)
    return dict(stem="oneshot", sample=sample.name, steps=[0, 8], n=1, every=2, loopA=2,
                shotCond=[{"ab": [1, 3]}], gate={"8": .5}, vel={"8": .5})


def test_phrase_uses_absolute_pass_and_local_controls(part):
    assert list(kinds.shot_events(part)) == [(24, 8, 8, True), (48, 0, 8, False),
                                             (56, 8, 8, True), (88, 8, 8, True)]
    y = sf.read(loops.shot_render(part, 120, "C"))[0][:, 0].reshape(6, C.SR * 2)
    np.testing.assert_allclose(y[:, 500], [0, 0, 0, .4, 0, 0], atol=1e-6)
    np.testing.assert_allclose(y[:, C.SR + 500], [0, .2, 0, .2, 0, .2], atol=1e-6)
    assert not y[:, C.SR + C.SR // 3].any()


def test_phrase_cache_signatures_and_legacy_defaults(part):
    old = dict(part)
    del old["loopA"], old["shotCond"]
    same = dict(old, loopA=1, shotCond=[None] * 16)
    assert loops.shot_render(old, 120, "C") == loops.shot_render(same, 120, "C")
    assert strip.same_audio(old, same)
    variants = [old, dict(old, loopA=2), part]
    assert len({loops.shot_render(p, 120, "C") for p in variants}) == 3
    assert all(not strip.same_audio(x, y) for x, y in zip(variants, variants[1:]))


def test_phrase_rules_canonical_and_lcm(part):
    part["shotCond"] += [None] * 7 + [{"ab": [2, 8]}]
    assert kinds.shot_phrase(part)[0] == 24
    malformed = dict(part, loopA=3, shotCond=[{"ab": [2, 7]}, {"ab": [1, 3]}])
    assert kinds.shot_phrase(malformed) == (2, {})


def test_held_pad_next_active_hit_or_straight_rest_boundary(part, monkeypatch):
    monkeypatch.setattr(loops, "held_loop", lambda *args: (100, 18000, 200))
    pad = dict(part, stem="pad", hold=True, loopA=1, every=1, hitGroove=[.2] + [0] * 15,
               shotCond=[{"ab": [1, 3]}] + [None] * 7 + [{"ab": [2, 3]}])
    assert list(kinds.shot_events(pad)) == [(0, 0, 24, False), (24, 8, 8, True)]
    y = sf.read(loops.shot_render(pad, 120, "C"))[0][:, 0]
    assert y[2 * C.SR + 500] > .1
    assert y[3 * C.SR] == 0
    assert y[4 * C.SR - 500] > .1
    assert not y[4 * C.SR:].any()


def test_live_phrase_repeats_pitch_areas(part, tmp_path, monkeypatch, stems_scratch):
    from test_units import _live_set, _mash_env
    stems, _, _ = _mash_env(stems_scratch, tmp_path, monkeypatch)
    path = tmp_path / "Phrase.als"
    shot = dict(part, stem="vox", pr=[[0, 4, 2]])
    stems.export("Phrase", 120, "C", [dict(label="A", slots=dict(v=shot))], to=path,
                 areas="live", effects="dry", reveal=False)
    clip = next(_live_set(path).iter("AudioClip"))
    assert float(clip.find("Loop/LoopEnd").get("Value")) == 24
    assert sf.info(tmp_path / clip.find("SampleRef/FileRef/RelativePath").get("Value")).frames == 12 * C.SR
    assert len([e for e in clip.iter("FloatEvent") if float(e.get("Value")) == 2]) >= 6


@pytest.mark.parametrize("answer", [1, 4])
def test_four_pass_bounce_and_live_audio(part, tmp_path, monkeypatch, stems_scratch, answer):
    from test_units import _live_set, _mash_env
    stems, _, _ = _mash_env(stems_scratch, tmp_path, monkeypatch)
    shot = dict(part, steps=[0], every=4)
    del shot["loopA"], shot["shotCond"]
    if answer == 4:
        shot["loopA"] = answer
    path = tmp_path / "Answer.als"
    stems.export("Answer", 120, "C", [dict(label="A", slots=dict(v=shot))], to=path,
                 effects="dry", reveal=False)
    clip = next(_live_set(path).iter("AudioClip"))
    assert float(clip.find("Loop/LoopEnd").get("Value")) == 16
    for source in (loops.shot_render(shot, 120, "C"),
                   tmp_path / clip.find("SampleRef/FileRef/RelativePath").get("Value")):
        audio = sf.read(source)[0].reshape(4, 2 * C.SR, 2)
        assert np.flatnonzero(np.abs(audio).max(axis=(1, 2)) > .01).tolist() == [answer - 1]
