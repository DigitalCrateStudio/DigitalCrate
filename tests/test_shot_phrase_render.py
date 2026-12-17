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


@pytest.mark.parametrize("seed,first,second", [(1, "11101011", "11000110"),
                                              (2, "00110111", "10110101"),
                                              (42, "01011001", "10010100")])
def test_seeded_chance_matches_studio_draws_and_render(part, seed, first, second):
    p = dict(part, every=1, loopA=1, shotCond=[{"w": .5}] + [None] * 7 + [{"w": .5}], shotSeed=seed)
    y = sf.read(loops.shot_render(p, 120, "C"))[0][:, 0].reshape(8, C.SR * 2)
    for step, pattern in [(0, first), (8, second)]:
        expected = [int(c) for c in pattern]
        assert [kinds.shot_plays(p, step, k) for k in range(16)] == expected * 2
        assert list(y[:, step * C.SR // 8 + 500] > .01) == expected


def test_fill_and_no_fill_use_absolute_pass_after_track_rule(part):
    p = dict(part, shotCond=[{"ab": "fill"}] + [None] * 7 + [{"ab": "nofill"}], shotFill=4)
    assert list(kinds.shot_events(p)) == [(24, 8, 8, True), (48, 0, 16, True)]
    assert list(kinds.shot_events(dict(p, shotFill=0))) == [(24, 8, 8, True)]
    y = sf.read(loops.shot_render(p, 120, "C"))[0][:, 0].reshape(4, C.SR * 2)
    np.testing.assert_allclose(y[:, 500], [0, 0, 0, .4], atol=1e-6)
    np.testing.assert_allclose(y[:, C.SR + 500], [0, .2, 0, 0], atol=1e-6)


def test_seed_and_fill_keys_only_affect_relevant_rules(part):
    same = dict(part, shotSeed=42, shotFill=4, shotCond=[{"ab": [1, 3], "w": 1}])
    assert strip.same_audio(same, part)
    assert loops.shot_render(same, 120, "C") == loops.shot_render(part, 120, "C")
    p = dict(part, shotCond=[{"ab": "fill", "w": .5}], shotFill=4, shotSeed=42)
    variants = [p, dict(p, shotSeed=1), dict(p, shotFill=2)]
    assert len({loops.shot_render(x, 120, "C") for x in variants}) == 3
    assert all(not strip.same_audio(p, x) for x in variants[1:])
    assert kinds.shot_phrase(dict(part, shotCond=[{"ab": [1, 3], "w": .5}]))[0] == 24


def test_zero_and_invalid_chance_have_no_random_cycle(part):
    p = dict(part, shotSeed=42, shotCond=[{"w": 0}])
    assert kinds.shot_phrase(p) == (2, {"loopA": 2, "shotCond": [{"w": 0}] + [None] * 15})
    assert list(kinds.shot_events(p)) == [(24, 8, 8, True)]
    for w in [-1, 1.5, True, ".5", None]:
        assert kinds.shot_phrase(dict(p, shotCond=[{"w": w}])) == (2, {"loopA": 2})


def test_live_audio_keeps_the_selected_draw_and_fill(part, tmp_path, monkeypatch, stems_scratch):
    from test_units import _live_set, _mash_env
    stems, _, _ = _mash_env(stems_scratch, tmp_path, monkeypatch)
    path = tmp_path / "Pickup.als"
    shot = dict(part, every=1, loopA=1, shotFill=2, shotSeed=2,
                shotCond=[{"ab": "nofill", "w": .5}] + [None] * 7 + [{"ab": "fill"}])
    stems.export("Pickup", 120, "C", [dict(label="A", slots=dict(v=shot))], to=path,
                 effects="dry", reveal=False)
    clip = next(_live_set(path).iter("AudioClip"))
    assert float(clip.find("Loop/LoopEnd").get("Value")) == 32
    audio = sf.read(tmp_path / clip.find("SampleRef/FileRef/RelativePath").get("Value"))[0]
    bars = audio[:, 0].reshape(8, 2 * C.SR)
    assert list(np.flatnonzero(bars[:, 500] > .01) + 1) == [3, 7]
    assert list(np.flatnonzero(bars[:, C.SR + 500] > .01) + 1) == [2, 4, 6, 8]


def test_feel_keys_and_chance_are_independent(part):
    unchanged = dict(part, shotSwing=0, shotTime=0., shotDynamics=0, feelSeed=17)
    assert kinds.shot_feel(unchanged) == {}
    assert kinds.shot_feel(dict(shotTime=3, shotSwing=.5, shotDynamics=-1, feelSeed=0)) == dict(shotTime=1., shotSwing=.4)
    assert kinds.shot_feel(dict(shotSwing=.2, feelSeed=8)) == dict(shotSwing=.2)
    assert loops.shot_render(part, 120, "C") == loops.shot_render(unchanged, 120, "C")
    assert strip.same_audio(part, unchanged)
    shot = dict(part, every=1, loopA=1, shotCond=[{"w": .5}], shotSeed=42)
    variants = [shot, dict(shot, shotSwing=.1), dict(shot, shotDynamics=.1),
                dict(shot, shotTime=.1), dict(shot, shotTime=.1, feelSeed=2)]
    assert all(list(kinds.shot_events(v)) == list(kinds.shot_events(shot)) for v in variants)
    assert len({loops.shot_render(v, 120, "C") for v in variants}) == len(variants)
    assert len({strip.part_sig(v) for v in variants}) == len(variants)


def test_live_vox_feel_matches_studio_draws_and_strip(part, tmp_path, monkeypatch, stems_scratch):
    from test_units import _live_set, _mash_env
    stems, _, _ = _mash_env(stems_scratch, tmp_path, monkeypatch)
    path = tmp_path / "Feel.als"
    shot = dict(part, stem="vox", steps=[1, 8], every=1, loopA=1, shotCond=[None] * 8 + [{"ab": [1, 2]}],
                shotSwing=.2, shotTime=.75, shotDynamics=1, feelSeed=42, vel={"1": .6})
    stems.export("Feel", 120, "C", [dict(label="A", slots=dict(v=shot))], to=path, effects="dry", reveal=False)
    clip = next(_live_set(path).iter("AudioClip"))
    ref = tmp_path / clip.find("SampleRef/FileRef/RelativePath").get("Value")
    assert ref.read_bytes() == loops.shot_render(shot, 120, "C").read_bytes()
    y = sf.read(ref)[0][:, 0]
    # Studio's unsigned 32-bit draws for seed 42, step 1, timing and strength respectively.
    at = round((.125 * 1.2 + (2 * 1683310514 / 2**32 - 1) * .012 * .75) * C.SR)
    gain = .6 * (1 + (2 * 2954947138 / 2**32 - 1) * .15)
    for start in [at, 2 * C.SR + at]:
        assert y[start] == 0 and y[start + 1] > 0
        assert y[start + 500] == pytest.approx(.4 * gain, abs=1e-6)
    assert y[C.SR + 500] == pytest.approx(.4, abs=1e-6)  # positive dynamics cannot exceed full strength
    assert y[3 * C.SR + 500] == 0


def test_held_feel_combines_groove_and_swing_then_clamps(part, monkeypatch):
    monkeypatch.setattr(loops, "held_loop", lambda *args: (100, 18000, 200))
    pad = dict(part, stem="pad", hold=True, steps=[0, 1], loopA=1, shotCond=None,
               shotSwing=.4, hitGroove=[.1, .2] + [0] * 14)
    y = sf.read(loops.shot_render(pad, 120, "C"))[0][:, 0]
    for step in [.1, 1.45]:
        i = round(step * C.SR / 8)
        assert y[i] == 0 and y[i + 1] > 0
    assert y[2 * C.SR - 500] > .1
    assert not y[2 * C.SR:].any()
