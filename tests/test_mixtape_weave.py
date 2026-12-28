"""A woven Mixtape (mixtape/weave.py) and all of a Mixtape as sound (mixtape/whole.py), on made-up songs."""
import numpy as np
import pytest
import soundfile as sf

from digitalcrate import config as C
from digitalcrate.master import _true_peak
from digitalcrate.mixtape import numbers as N, whole as H
from digitalcrate.mixtape.plan import judge
from digitalcrate.mixtape.timeline import timeline
from digitalcrate.mixtape.weave import weave
from tests.test_mixtape_parts import ready

SR = C.SR
FOUR = (120, 0), (121, 0), (122, 0), (121, 0)


def test_every_join_is_woven_and_they_follow_close_on_one_another():
    F = ready(*FOUR)
    joins, left = weave(F, [1, 2, 3, 4])
    assert not left and [(j["a"], j["b"], j["blend"]) for j in joins] == [(1, 2, "stems"), (2, 3, "stems"), (3, 4, "stems")]
    st = judge(F, [1, 2, 3, 4], joins=joins)
    for j, asked in zip(st["joins"], joins):
        assert [j[k] for k in ("blend", "out", "into", "bars")] == [asked[k] for k in ("blend", "out", "into", "bars")], "it was moved to fit"
        assert j["who"] == j["ways"][0] and "who" not in asked                 # (whose part is heard when: the best there is, as long as you don't say)
        assert not j["swap"] % 4 and not j["drums"] % 4
    T = timeline(st, F)
    assert not T["problems"]
    alone = [b["out"] - (a["into"] + a["bars_b"]) for a, b in zip(st["joins"], st["joins"][1:])]
    assert all(N.STAY <= x <= 24 for x in alone), alone
    assert st["joins"][0]["out"] >= N.PHRASE                                   # (the first song is by itself for a moment)


def test_how_far_a_song_may_be_moved_says_which_tempos_can_be_woven():
    F = ready((100, 0), (112, 0), (134, 0))                                    # 12% and 20% apart: each of two goes half way
    woven = lambda most: [(j["a"], j["b"]) for j in weave(F, [1, 2, 3], dict(tempo=most))[0]]  # noqa: E731
    assert woven(4) == [] and woven(7) == [(1, 2)] and woven(15) == [(1, 2), (2, 3)]


def test_keys_that_clash_are_no_reason_not_to_weave_the_chords_are_left_out_for_a_while():
    no = dict(key=0, tempo=4, mode="meet")                                     # (nothing may be shifted to fit)
    for keys in ((0, 6), (0, 1)):
        F = ready((120, keys[0]), (121, keys[1]))
        joins, left = weave(F, [1, 2], no)
        assert not left and joins[0]["blend"] == "stems", keys
        ways = judge(F, [1, 2], no, joins=joins)["joins"][0]["ways"]
        assert any(w[1] == "-" for w in ways) and any(w[1] != "-" for w in ways)
        j = judge(F, [1, 2], no, joins=[dict(joins[0], who=next(w for w in ways if w[1] == "-"))])["joins"][0]
        assert j["blend"] == "stems" and j["hand"]["bare"][1] - j["hand"]["bare"][0] >= 4 and j["word"] != "Rough"
        assert any("music of both is out for" in w["say"] for w in j["why"]) and not [w for w in j["why"] if w["what"] in ("clutter", "thin")]
    F = ready((120, 0), (121, 0))
    j = judge(F, [1, 2], no, joins=weave(F, [1, 2], no)[0])["joins"][0]
    assert not j["hand"].get("bare") and not any("-" in w for w in j["ways"])


def test_what_cannot_be_woven_says_why_and_stays_as_you_shaped_it():
    F = ready((120, 0), (121, 0), (150, 0), (151, 0))
    joins, left = weave(F, [1, 2, 3, 4], joins=[dict(a=2, b=3, blend="cut")])
    assert {(j["a"], j["b"]) for j in joins} == {(1, 2), (3, 4)} and [(x["a"], x["b"]) for x in left] == [(2, 3)] and "beats" in left[0]["say"]
    F[1]["prepared"] = False
    joins, left = weave(F, [1, 2])
    assert not joins and "prepared" in left[0]["say"]
    assert weave(F, [1]) == ([], [])


def test_short_songs_are_woven_with_shorter_joins_or_left():
    F = ready(*(dict(bpm=b, key=0, secs=112.0) for b in (120, 121, 122)))       # (56 bars each)
    joins, left = weave(F, [1, 2, 3])
    assert len(joins) == 2 and not left and all(j["bars"] <= 24 for j in joins)
    assert joins[1]["out"] >= joins[0]["into"] + joins[0]["bars"] + N.STAY


# ------------------------------------------------------------------ all of it

@pytest.mark.parametrize("near", [3.0, 16.0])
def test_the_pieces_are_all_of_it_with_no_join_cut(near):
    F = ready(*FOUR)
    for joins in (weave(F, [1, 2, 3, 4])[0], []):
        x = judge(F, [1, 2, 3, 4], joins=joins)
        T = timeline(x, F)
        P = H.pieces(x, T, [(max(0.0, j["start"]["sec"] - near), min(T["length"], j["end"]["sec"] + near)) for j in T["joins"]])
        assert P[0]["at"] == 0 and P[-1]["end"] == T["length"] and all(a["end"] == b["at"] < b["end"] for a, b in zip(P, P[1:]))
        assert [p["join"] for p in P if p["join"] is not None] == [0, 1, 2]
        for p in P:
            if p["join"] is not None:
                j = T["joins"][p["join"]]
                assert p["at"] <= j["start"]["sec"] and j["end"]["sec"] <= p["end"]
        for p in P[1:]:                                                        # (half a beat before a bar line of the song that is there)
            s = T["songs"][p["song"]]
            assert min(abs(m[3] - 60 / 121 / 2 - p["at"]) for m in s["markers"]) < 0.03


def test_one_piece_takes_over_from_another_at_the_same_place_of_the_sound(tmp_path):
    rng = np.random.default_rng(1)
    y = np.cumsum(rng.normal(0, 0.02, (2, SR * 12)), 1)
    y = (0.3 * (y - np.stack([np.convolve(v, np.ones(400) / 400, "same") for v in y])) / 0.3).astype(np.float32)
    y *= 0.3 / np.abs(y).max()
    lead, lap = int(H.LEAD * SR), int(H.LAP * SR)
    for off in (0, 140, -600):                                                  # (the second one runs so many samples off the clock)
        at = 5 * SR
        a, b = y[:, :at + lap], y[:, at - lead - off:]
        k, r = H.meet(a[:, at:at + lap - 2 * lead], b[:, :lap])
        assert k == lead + off and r > 0.999
        for n, z in enumerate((a, b)):
            sf.write(tmp_path / f"{n}.wav", z.T, SR, subtype="PCM_24")
        top = H.write(tmp_path / "all.part", [(tmp_path / "0.wav", 0.0, 5.0), (tmp_path / "1.wav", H.LEAD, 6.0)])
        got = sf.read(tmp_path / "all.part", dtype="float32", always_2d=True)[0].T
        assert got.shape[1] == 11 * SR and np.abs(got - y[:, :11 * SR]).max() < 1e-4, off
        assert top == pytest.approx(_true_peak(got, 10 * SR), abs=0.1)
    H.louder(tmp_path / "all.part", tmp_path / "loud.wav", 10 ** ((-1 - top) / 20))
    assert _true_peak(sf.read(tmp_path / "loud.wav", dtype="float32")[0].T, 10 * SR) == pytest.approx(-1, abs=0.1)
    assert H.meet(np.zeros((2, 3000), np.float32), np.zeros((2, 6000), np.float32))[1] == 0      # (silence: straight on)


def test_two_unlike_sounds_change_over_without_a_hole():
    for r in (0.0, 0.5, 1.0):
        o, w = H.over(200, r)
        assert np.allclose(o ** 2 + w ** 2 + 2 * r * o * w, 1, atol=1e-5) and o[0] == 1 and w[-1] == 1


def test_a_peak_too_high_is_turned_down_smoothly_and_nothing_else_is_touched():
    t = np.arange(SR * 8) / SR
    y = np.stack([0.4 * np.sin(2 * np.pi * 300 * t)] * 2).astype(np.float32)
    assert H.tame(y, -1.0) is y
    y[:, 4 * SR:4 * SR + 2000] *= 3.5
    z = H.tame(y, -1.0)
    assert _true_peak(z, 10 * SR) <= -0.9 and np.array_equal(z[:, :3 * SR], y[:, :3 * SR]) and np.array_equal(z[:, 6 * SR:], y[:, 6 * SR:])
    g = z[0][np.abs(y[0]) > 0.1] / y[0][np.abs(y[0]) > 0.1]
    assert np.abs(np.diff(g)).max() < 0.002
