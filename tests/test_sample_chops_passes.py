"""Sample Chops' feel and variations on the server (mix/schop.py lane_pass, lane_hits): which notes of the lane play in
which pass, with which chop, when and how loud; the loop the strip and the Live set hold; and the Live set's notes.
random_lanes() makes the parts the page's twin is held to (as test_sample_chops_page.py holds the braces)."""
import random

import numpy as np
import pytest

from digitalcrate.mix import schop as SC
from digitalcrate.mix import strip as S
from digitalcrate.mix.kinds import feel_offset_gain
from test_sample_chops_pins import song  # noqa: F401  (its fixture)
from test_sample_chops_pitch import BAR, BPM, P, SR, STEP, _live, _pads, lane, rms

tap = lambda s, j=1, n=2, **k: dict(s=s, j=j, len=n, **k)  # noqa: E731
LANE = [tap(0, 0, v=100), tap(4, 1), tap(8, 2, d=5), tap(12, 3, v=40), tap(16, 4), tap(20, 5, d=-2, v=70), tap(24, 6), tap(28, 7, v=20)]


def random_lanes(n, seed=11):
    """Parts as a person leaves them, and some written badly."""
    rnd, out = random.Random(seed), []
    for _ in range(n):
        bars = rnd.choice([1, 2, 2, 4, 8])
        rule = lambda: rnd.choice([None, None, None, dict(ab=rnd.choice([[1, 2], [2, 2], [3, 4], [1, 8], "fill", "nofill", [9, 2]])), dict(w=rnd.choice([0, 0.2, 0.5, 1])), dict(ab=[1, 2], w=0.6, fx="stutter")])  # noqa: E731
        taps = []
        for s in rnd.sample(range(16 * bars + 4), rnd.randint(1, 12 * bars)):
            t = tap(s, rnd.randrange(16), rnd.randint(1, 9))
            t.update({k: v for k, v in dict(d=rnd.choice([None, None, 5, -7]), v=rnd.choice([None, None, 90, 30]), c=rule()).items() if v is not None})
            taps.append(t)
        p = dict(P, n=bars, taps=taps, way=rnd.choice(SC.SC_WAYS), pseed=rnd.choice([1, 1, 7, 123456789]), feelSeed=rnd.choice([1, 5, 99]))
        p.update({k: v for k, v in dict(fill=rnd.choice([0, 0, 2, 4, 8, 3]), vary=rnd.choice([0, 0, 30, 70, 100, -40, -100]), drift=rnd.choice([0, 0, 15, 50]), shotSwing=rnd.choice([0, 0, 0.2, 0.4]),
                                        shotTime=rnd.choice([0, 0, 1]), shotDynamics=rnd.choice([0, 0, 0.5, 1]), hitGroove=rnd.choice([None, None, [0.1 * (s % 4 == 2) - 0.05 * (s % 3 == 1) for s in range(16)]])).items() if v})
        out.append(p)
    return out


def test_a_note_rests_off_its_loops_and_when_its_chance_misses():
    p = dict(P, taps=[tap(0), tap(4, 2, c=dict(ab=[1, 2])), tap(8, 3, c=dict(ab=[2, 2])), tap(12, 4, c=dict(ab="fill")), tap(16, 5, c=dict(ab="nofill")), tap(20, 6, c=dict(w=0))], fill=4)
    assert SC.lane_passes(p) == 4
    assert [[x[1] for x in SC.lane_pass(p, k)] for k in range(4)] == [[1, 2, 5], [1, 3, 5], [1, 2, 5], [1, 3, 4]]
    half = dict(P, taps=[tap(0, c=dict(w=0.5))])
    heard = [len(SC.lane_pass(half, k)) for k in range(400)]
    assert 150 < sum(heard) < 250 and heard == [len(SC.lane_pass(half, k)) for k in range(400)]
    assert heard != [len(SC.lane_pass(dict(half, pseed=2), k)) for k in range(400)]
    # its silence is silence: the note before it isn't cut by it
    q = dict(P, way="shot", taps=[tap(0, 1), tap(4, 2, c=dict(ab=[2, 2]))])
    assert [(h[0], round(h[3] / STEP, 3)) for h in SC.lane_hits(q, BPM)] == [(0, 16), (32, 4), (36, 16)]


def test_drift_only_takes_notes_out_the_softest_first():
    p = dict(P, taps=LANE, drift=50)
    left = [{x[0] for x in SC.lane_pass(p, k)} for k in range(200)]
    assert all(x <= {n["s"] for n in LANE} for x in left) and {len(x) for x in left} == {4, 5, 6, 7, 8}
    gone = lambda s: sum(s not in x for x in left)  # noqa: E731
    assert gone(28) >= gone(12) >= gone(20) >= max(gone(0), gone(4), gone(8)) and gone(28) > 150
    assert [x for x in SC.lane_pass(p, 3)] == [x[:5] for x in SC.lane_whole(p) if x[0] in left[3]]


def test_change_chops_deals_the_lanes_own_chops_each_with_its_semitones():
    p = dict(P, taps=LANE, vary=100)
    own = sorted((x[1], x[3]) for x in SC.lane_whole(p))
    for k in range(20):
        got = SC.lane_pass(p, k)
        assert sorted((x[1], x[3]) for x in got) == own                         # (each once, its d with it)
        assert [(x[0], x[2], x[4]) for x in got] == [(x[0], x[2], x[4]) for x in SC.lane_whole(p)]   # (the rhythm and the strengths stay)
    assert len({tuple(x[1] for x in SC.lane_pass(p, k)) for k in range(20)}) > 15
    some = dict(p, vary=40)
    moved = np.mean([[a[1] != b[1] for a, b in zip(SC.lane_pass(some, k), SC.lane_whole(some))] for k in range(300)])
    assert 0.08 < moved < 0.2                                                      # (40%: 16 in 100, less those dealt their own)
    stay = dict(p, vary=-40)
    assert SC.lane_pass(stay, 0) == [x[:5] for x in SC.lane_whole(stay)]
    row = [SC.lane_pass(stay, k) for k in range(60)]
    changed = [np.mean([a[1] != b[1] for a, b in zip(x, y)]) for x, y in zip(row, row[1:])]
    assert 0 < np.mean(changed) < 0.25 and all((x[1], x[3]) in own for y in row for x in y)


def test_feel_moves_a_note_with_its_lines_and_weighs_it():
    p = dict(P, taps=[tap(1, 1, 2), tap(3, 2, 2), tap(8, 3, 3)], shotSwing=0.2, shotTime=1, shotDynamics=1, feelSeed=9, hitGroove=[0.1] * 16)
    line = [feel_offset_gain(p, s, STEP, 0.1 * STEP) for s in range(32)]
    hits = SC.lane_hits(p, BPM)
    for (s, _, _, off, vel, late, gain), end in zip(hits, (3, 5, 11)):
        assert (late, gain) == line[s] and vel == 127
        assert s * STEP + late + off == pytest.approx(min(end * STEP + line[end][0], SC.chop_times(p, BPM)[1]["b"] * 99))
    assert [h[5:] for h in SC.lane_hits(dict(P, taps=LANE), BPM)] == [(0, 1)] * 8


def test_the_loop_holds_the_passes_one_after_another(song):
    p = dict(P, taps=[tap(0, 1, 4), tap(8, 2, 4, c=dict(ab=[2, 2])), tap(20, 3, 4, d=5, c=dict(ab=[1, 4]))])
    y = lane(p)
    at = lambda k, s: rms(y[:, int((k * 32 + s + 1) * STEP * SR):int((k * 32 + s + 3) * STEP * SR)])  # noqa: E731
    assert y.shape[1] == round(4 * 2 * BAR * SR)
    assert [[at(k, s) > 0.01 for s in (0, 8, 20)] for k in range(4)] == [[True, False, True], [True, True, False], [True, False, False], [True, True, False]]
    late = lane(dict(P, taps=[tap(5, 1, 4)], shotSwing=0.4))
    first = int(np.flatnonzero(np.abs(late[0]) > 1e-4)[0])
    assert first == pytest.approx(5.4 * STEP * SR, abs=60)
    loud = lane(dict(P, taps=[tap(5, 1, 4)], shotDynamics=1))
    g = feel_offset_gain(dict(shotDynamics=1), 5, STEP)[1]
    assert g != 1 and np.allclose(loud, lane(dict(P, taps=[tap(5, 1, 4)])) * g, atol=1e-6)


def test_a_part_is_known_by_its_feel_and_variations_only_when_it_has_them():
    p = dict(P, taps=LANE)
    was = SC.chops_fields(p)
    for same in (dict(pseed=5), dict(feelSeed=5), dict(fill=0, vary=0, drift=0), dict(fill=3), dict(shotSwing=0), dict(hitGroove=[0] * 16), dict(hitGroove="x"), dict(gh=1),
                 dict(taps=[dict(LANE[0], c={}), *LANE[1:]]), dict(taps=[dict(LANE[0], c=dict(w=1, fx="reverse")), *LANE[1:]])):
        assert SC.chops_fields(dict(p, **same)) == was and SC.lane_passes(dict(p, **same)) == 1, same
    chance = dict(p, taps=[dict(LANE[0], c=dict(w=0.5)), *LANE[1:]])
    others = [dict(p, vary=20), dict(p, vary=20, pseed=5), dict(p, drift=20), dict(p, fill=2), chance, dict(chance, pseed=5), dict(p, shotTime=1), dict(p, shotTime=1, feelSeed=5), dict(p, hitGroove=[0.1] * 16)]
    assert len({S.part_sig(x) for x in [p, *others]}) == 10


def test_the_same_lanes_give_the_same_notes_again():
    for p in random_lanes(60):
        steps, whole = 16 * SC.lane_bars(p), SC.lane_whole(p)
        hits, passes = SC.lane_hits(p, BPM), SC.lane_passes(p)
        assert hits == SC.lane_hits(p, BPM) and 1 <= passes <= 8
        own = {(x[1], x[3]) for x in whole}
        coff = SC.chop_shifts(p)[2]
        assert all(0 <= h[0] < steps * passes and (h[1], h[2] - coff[h[1]]) in own and h[3] > 0 for h in hits)
        starts = [h[0] * STEP + h[5] for h in hits]
        assert all(a < b for a, b in zip(starts, starts[1:])) and all(a + h[3] <= b + 1e-9 for a, h, b in zip(starts, hits, starts[1:]))   # (one voice)
        part = [(h[0] - 3 * steps, *h[1:3]) for h in SC.lane_hits(p, BPM, 6) if 3 * steps <= h[0] < 5 * steps]
        assert [h[:3] for h in SC.lane_hits(p, BPM, 2, 3)] == part               # (from the fourth time round on: the same passes)


# ---------------------------------------------------------------- the Live set
def _written(t):
    (clip,) = t.iter("MidiClip")
    return sorted((float(n.get("Time")), int(k.find("MidiKey").get("Value")), float(n.get("Duration")), int(float(n.get("Velocity")))) for k in clip.iter("KeyTrack") for n in k.iter("MidiNoteEvent")), \
        float(clip.find("Loop/LoopEnd").get("Value"))


def test_the_live_set_has_the_passes_written_out(song, tmp_path, monkeypatch, stems_scratch):
    from digitalcrate.mix.slicer_live import chop_velocity
    p = dict(P, taps=[tap(0, 1, 4), tap(8, 2, 4, v=64, c=dict(ab=[2, 2])), tap(21, 3, 4)], shotSwing=0.4, shotDynamics=1, shotTime=1)
    r, (t,), _ = _live(tmp_path, monkeypatch, stems_scratch, [p])
    got, end = _written(t)
    hits = SC.lane_hits(p, BPM)
    assert end == 16 and len(got) == len(hits) == 5
    for (at, key, n, vel), (s, j, _, off, v, late, gain) in zip(got, hits):
        assert at == pytest.approx(max(0, s / 4 + late * BPM / 60), abs=1e-5) and key == 60 + j
        assert at + n == pytest.approx(min(16, s / 4 + (late + off) * BPM / 60), abs=1e-5)
        assert vel == chop_velocity(v * gain / 1.15)                              # (room over full: the pads are 1.15 times as loud)
    assert {round(float(b.find("MixerDevice/Volume/Manual").get("Value")), 3) for b in t.iter("DrumBranch")} == {1.15} and len(_pads(t)) == 3
    r, (t,), _ = _live(tmp_path / "2", monkeypatch, stems_scratch, [p], fixed_midi=True, audio_passes=1, audio_start=2)
    got, end = _written(t)
    assert end == 8 and [x[1] for x in got] == [61, 62, 63]
    assert r["fidelity"]["patterns"][0]["autoPasses"] == 2 and r["fidelity"]["patterns"][0]["barsPerPass"] == 2


def test_the_live_sets_audio_holds_them_too_and_follows_the_groove_only_when_asked(song, tmp_path, monkeypatch, stems_scratch):
    from digitalcrate.mix import live_export as X
    seen = []
    loop = X.schop_loop
    monkeypatch.setattr(X, "schop_loop", lambda p, *a, **k: seen.append((p.get("hitGroove"), k)) or loop(p, *a, **k))
    monkeypatch.setattr(X, "target", lambda state, lib: dict(prof=[0.1] * 16, label="made up", **{"from": None}))
    p = dict(P, taps=[tap(0, 1, 4), tap(8, 2, 4, c=dict(ab=[1, 2]))])
    for i, (q, more) in enumerate(((p, {}), (dict(p, gh=1), {}), (dict(p, gh=1), dict(groove_hits=True)), (p, dict(groove_hits=True)))):
        r, (t,), _ = _live(tmp_path / str(i), monkeypatch, stems_scratch, [q], audio_tracks=("c",), groove="", **more)
        assert t.tag == "AudioTrack" and float(next(t.iter("AudioClip")).find("Loop/LoopEnd").get("Value")) == 16
    assert [g is not None for g, _ in seen] == [False, False, True, False]
    plain = dict(P, taps=[tap(0, 1, 4)])
    r, _, _ = _live(tmp_path / "p", monkeypatch, stems_scratch, [plain], audio_tracks=("c",), audio_passes=3)
    assert seen[-1][1] == {} and not r["fidelity"]["patterns"]                   # (nothing to choose where every pass is the same)
