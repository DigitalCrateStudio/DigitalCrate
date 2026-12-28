"""The ways to share out the parts of two songs in a transition (mixtape/ways.py): which there are, where each part changes hands, and which is the best, on made-up songs."""
import itertools

import numpy as np
import pytest

from digitalcrate.mixtape import numbers as N, parts as X, ways as Y
from digitalcrate.mixtape.plan import judge
from tests.test_mixtape_parts import ready


def songs(n, **less):
    """Two songs in which all is there all the time, but for less: {part_a or part_b: its bars}."""
    out = []
    for k in "ab":
        out.append({p: np.asarray(less.get(f"{p}_{k}", np.ones(n + Y.AFTER)), float) for p in X.PARTS})
    return out


def got(n, rub=0.0, clash=False, also=None, **less):
    return Y.ways(songs(n, **less), np.full(n + Y.AFTER, rub), n, clash, also)


@pytest.mark.parametrize("bars", [1, 2, 3, 4, 6, 8, 16, 26, 32, 48, 64, 128])
def test_every_way_is_there_once_and_is_heard_as_it_is_named_in_the_middle(bars):
    l = got(bars, 0.5, True)
    assert len(l) == len({w["who"] for w in l}) == (20 if bars >= 4 else 14) and all(Y.named(w["who"]) for w in l)
    assert [w["cost"] for w in l] == sorted(w["cost"] for w in l)
    for w in l:
        H = Y.lines(w["who"], w["at"], bars)
        p = dict(join=dict(hand=H, blend="stems"), over=(10.0, 10.0 + 2 * bars), bars=bars, beat=0.5)
        t = np.linspace(8, 12 + 2 * bars, 3000)
        G = X.gains(p, t)
        for part, x in zip(X.PARTS, w["who"]):
            a, b = G[part]
            assert (a[t < 10 - X.CUT_S] == 1).all() and (b[t > 10 + 2 * bars] == 1).all() and (b[t < 10 - X.CUT_S] == 0).all() and (a[t > 10 + 2 * bars] == 0).all()
            assert part == "music" or (np.minimum(a, b) > 0.05).mean() < 0.02                     # one voice, one bass and one kit at a time
            if bars >= 8:
                m = [10 + 2 * y for y in Y.middle(bars)]
                a, b = (v[(t > m[0] + 0.02) & (t < m[1] - 0.02)] for v in (a, b))
                assert (a > 0.99).all() == (x == "A") and (b > 0.99).all() == (x == "B") and (x != "-" or not a.any() and not b.any()), (w, part)


def test_the_kinds_of_a_part_are_known_by_a_letter():
    assert all(Y.named(w) for w in ("ABBA", "B-AA")) and not any(Y.named(w) for w in ("AAAA", "BBBB", "A-AA", "-BAB", "ABB", "ABBC", None, 4, ["A", "B", "B", "A"]))


def test_music_is_left_out_only_where_the_chords_clash_and_then_a_way_without_it_can_be_the_best():
    assert not any("-" in w["who"] for w in got(32)) and any("-" in w["who"] for w in got(32, 0.9, True))
    clean, bad = got(32), got(32, 1.0, True)
    assert "-" in bad[0]["who"] and min(w["cost"] for w in bad if "-" not in w["who"]) > max(w["cost"] for w in clean[:3])
    # chords that rub are kept apart: a voice or a bass over the other's music costs more than one with its own
    cost = {w["who"]: w["cost"] for w in got(32, 1.0)}
    assert cost["AAAB"] < cost["ABAB"] and cost["BBBA"] < cost["ABBA"]


def test_a_part_only_one_of_them_has_is_no_choice_but_yours_is_made_all_the_same():
    none = np.zeros(36)
    l = got(32, voice_b=none)
    assert {w["who"][0] for w in l} == {"A"} and len(l) == 7
    assert {w["who"][3] for w in got(32, drums_a=none)} == {"B"}
    l = got(32, voice_b=none, also="BABA")
    assert len(l) == 8 and any(w["who"] == "BABA" for w in l)
    assert len(got(32, **{f"{p}_b": none for p in X.PARTS})) == 14                                 # (nothing at all of the second: there is still a choice)


def test_a_voice_changes_where_no_line_is_cut_and_a_bass_where_the_new_beat_is():
    sings = np.array([1.0] * 10 + [0.0] * 26)
    at = next(w["at"] for w in got(32, voice_a=sings, voice_b=np.r_[np.zeros(11), np.ones(25)]) if w["who"] == "BBBA")
    assert at["voice"] in (10, 11)
    late = np.r_[np.zeros(28), np.ones(8)]                                                           # the new beat is there from bar 28 on
    w = next(w for w in got(32, drums_b=late, bass_b=late) if w["who"] == "BBAA")
    assert w["at"]["bass"] == 28


def test_no_other_lines_would_cost_less(monkeypatch):
    rng = np.random.default_rng(4)
    old, new = ({p: rng.random(52) for p in X.PARTS} for _ in "ab")
    rub, (g, early, late) = rng.random(52), Y._lines_of(48)
    assert (g, early, late) == (4, [4, 8, 12, 16], [32, 36, 40, 44]) and Y._lines_of(8) == (2, [2], [6]) and Y._lines_of(64) == (8, [8, 16, 24], [40, 48, 56])
    for who in ("ABAB", "BAAB", "A-BB"):
        w = Y._best(who, old, new, rub, 48, set(X.PARTS))
        assert all(w["at"][p] in (early if x != "A" else late) for p, x in zip(X.PARTS[1:], who[1:]))
        with monkeypatch.context() as m:
            for a, z in itertools.product(early, late):
                m.setattr(Y, "_lines_of", lambda n, a=a, z=z: (g, [a], [z]))
                assert Y._best(who, old, new, rub, 48, set(X.PARTS))["cost"] >= w["cost"] - 1e-9


def test_the_drums_are_narrowed_for_no_more_than_eight_bars_before_the_bass():
    p = lambda d, b: dict(join=dict(hand=dict(of=48, drums=[d] * 4, bass=[b] * 4), blend="stems"), over=(0.0, 96.0), bars=48, beat=0.5)       # noqa: E731
    assert X.squeeze(p(8.0, 32.0)) == (2 * 20.0, 2 * 24.0, 63.5, 64.0) and X.squeeze(p(8.0, 14.0)) == (2 * 4.0, 2 * 8.0, 27.5, 28.0)
    assert X.squeeze(p(8.0, 10.0)) is None and X.squeeze(p(32.0, 8.0)) is None
    assert N.SQUEEZE["most"] == 8


# ------------------------------------------------------------------ in a Mixtape

def one(F, **own):
    return judge(F, [1, 2], joins=[dict(a=1, b=2, blend="stems", **own)])["joins"][0]


def test_a_join_has_the_best_way_until_you_choose_and_says_all_there_are():
    F = ready((120, 0), (120, 0))
    j = one(F, bars=32)                                              # (only one of them sings there)
    assert j["who"] == j["ways"][0] and len(j["ways"]) == 7 and not j["takes"] and j["mute"] is None and j["does"] is None
    k = one(F, bars=32, who=j["ways"][3])
    assert k["who"] == j["ways"][3] and k["ways"] == j["ways"] and k["hand"] != j["hand"] and k["by"] == "you"
    m = one(F, bars=32, who=j["ways"][3], swap=13, voice=7)
    assert (m["who"], m["swap"], m["voice"]) == (k["who"], 13, 7) and m["drums"] == k["drums"]
    assert one(F, bars=32, who="B-AA")["who"] == "B-AA" and one(F, bars=32, who="B-AA")["hand"]["bare"]
    assert judge(F, [1, 2], joins=[dict(a=1, b=2, blend="slow")])["joins"][0]["ways"] is None


def test_what_was_saved_before_there_were_these_is_one_of_them():
    j = dict(a=1, b=2, out=40, bars=32, voice=20)
    assert Y.now(dict(j, blend="weave", take=3)) == dict(j, blend="stems", who="ABAB")
    assert Y.now(dict(j, blend="vocal"))["who"] == "BAAA" and Y.now(dict(j, blend="acapella"))["who"] == "ABBB"
    assert Y.now(dict(j, blend="stems", mute=["b music"])) == dict(j, blend="stems", who="AAAB")
    assert Y.now(dict(j, blend="weave", mute=["a music", "b music"]))["who"] == "A-AB"
    assert Y.now(dict(j, blend="weave", mute=["a voice", "a bass"])) == dict(j, blend="stems")        # (all of it from one song is no way: the best then)
    assert Y.now(dict(j, blend="weave", who="BABA", mute=["b music"]))["who"] == "BABA"
    assert Y.now(dict(j, blend="stems", take=2)) == dict(j, blend="stems")
    for same in (dict(j, blend="stems"), dict(j, blend="stems", who="ABBA"), dict(j, blend="chords", mute=["a drums"], take=2), dict(a=1, b=2)):
        assert Y.now(same) is same
