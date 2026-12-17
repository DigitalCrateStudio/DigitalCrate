"""Harmony and recommendations follow the same pass rules as shot playback."""
import numpy as np
import pytest

from test_notes import _chords, _measured
from test_reco import STATE, mashup  # noqa: F401


def test_shot_fit_uses_the_chord_of_the_selected_turn(mashup, monkeypatch):
    stems, con = mashup
    _chords(monkeypatch, stems, stems.library(), 1, ["C", "F", "C", "F"])
    shot = dict(sample="trial", stem="oneshot", n=1, steps=[0], every=2, loopA=2)
    state = dict(STATE, key="C", slots=dict(STATE["slots"], shot=shot))
    weights, _ = stems.cycle_target(state, 1, skip="shot", con=con)
    assert weights[0, 5] == stems.CHORD and weights[0, 4] == stems.SCALE
    shot.update(every=1, loopA=1, shotCond=[dict(ab=[3, 4])] + [None] * 15)
    weights, _ = stems.cycle_target(state, 1, skip="shot", con=con)
    assert weights[0, 4] == stems.CHORD and weights[0, 5] != stems.CHORD


@pytest.mark.parametrize("role", ["oneshot", "vox", "pad"])
def test_only_the_sounding_pass_contributes_to_harmony(mashup, role):
    stems, con = mashup
    path = con.execute("SELECT path FROM samples WHERE category='Vocals' LIMIT 1").fetchone()[0]
    _measured(con, path, 3 * 3, 0.0)
    p = dict(stem=role, sample=path, key=None, cat="Vocals", n=1, steps=[0], hold=role == "pad",
             every=2, loopA=2, shotCond=[dict(ab=[4, 4])] + [None] * 15, pr=[[0, 16, 2]])
    weights, _ = stems.cycle_target(dict(key="C", slots=dict(x=p)), 4, con=con)
    assert list(weights[:, 5]) == [stems.SCALE] * 3 + [stems.CHORD]


def test_pitch_frames_keep_local_gates_and_respect_silent_passes(mashup, monkeypatch):
    from digitalcrate import notes
    stems, con = mashup
    path = con.execute("SELECT path FROM samples WHERE category='Vocals' LIMIT 1").fetchone()[0]
    monkeypatch.setattr(notes, "line", lambda *a: (np.ones((16, 12)), np.ones(16), .15 / 4))
    p = dict(sample=path, key=None, cat="Vocals", n=1, steps=[0, 8], every=2, loopA=2,
             shotCond=[dict(ab=[1, 2])] + [None] * 15, gate={"8": .5})
    pos = stems._shot_line(con, p, None, 100)[2]
    np.testing.assert_allclose(pos, 24 + np.arange(8) / 4)
    pos = stems._shot_line(con, dict(p, hold=True), None, 100)[2]
    np.testing.assert_allclose(pos, 24 + np.arange(32) / 4)


def test_recommendations_weight_hits_by_pass_frequency():
    from digitalcrate.mix.samples import _fit_where_played
    p = dict(sample="trial", n=2, steps=[0, 16], shotCond=[dict(ab=[1, 3])] + [None] * 31)
    assert _fit_where_played(np.eye(2), p, 2, 2, [1, 1]) == pytest.approx([.25, .75])


def test_fill_and_nofill_score_complementary_chords(mashup, monkeypatch):
    stems, con = mashup
    _chords(monkeypatch, stems, stems.library(), 1, ["C", "F", "C", "F"])
    p = dict(stem="vox", sample="trial", n=1, steps=[0, 1], shotFill=2,
             shotCond=[dict(ab="fill"), dict(w=0)] + [None] * 14)
    state = dict(STATE, key="C", slots=dict(STATE["slots"], voice=p))
    weights, _ = stems.cycle_target(state, 1, skip="voice", con=con)
    assert weights[0, 5] == stems.CHORD and weights[0, 4] == stems.SCALE
    p["shotCond"][0] = dict(ab="nofill")
    weights, _ = stems.cycle_target(state, 1, skip="voice", con=con)
    assert weights[0, 4] == stems.CHORD and weights[0, 5] != stems.CHORD


def test_recommendations_and_dealt_pitch_share_seeded_hits(monkeypatch):
    from digitalcrate.mix import samples
    from digitalcrate.mix.kinds import shot_events
    p = dict(sample="trial", n=2, steps=[0, 16], shotFill=4, shotSeed=57,
             shotCond=[dict(w=.5)] + [None] * 15 + [dict(ab="nofill")] + [None] * 15)
    hits = [local // 16 for _, local, _, _ in shot_events(p)]
    weights = np.bincount(hits, minlength=2) / len(hits)
    assert samples._fit_where_played(np.eye(2), p, 2, 2, [1, 1]) == pytest.approx(weights)
    captured = {}

    def deal_off(state, slot, part):
        captured.update(part)
        return 0, None

    monkeypatch.setattr(samples, "deal_off", deal_off)
    samples._dealt_off(dict(slots=dict(voice=p)), "voice", dict(sample="new", n=2))
    assert captured["shotSeed"] == 57 and captured["shotFill"] == 4
    assert list(shot_events(captured)) == list(shot_events(p))


def test_shot_phrase_does_not_leak_into_new_track_defaults(mashup):
    from digitalcrate import layers
    _, con = mashup
    data = dict(steps=[0], every=2, loopA=2, shotFill=4, shotSeed=57, shotCond=[dict(w=.5)], db=-3)
    layers.save_kind_default("oneshot", data, con)
    assert layers.kind_defaults(con)["oneshot"] == {"db": -3}
