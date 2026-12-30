"""The ways to share out the parts of two songs in a transition (mixtape/ways.py): which there are, where each part changes hands, and which is the best, on made-up songs."""
import itertools

import numpy as np
import pytest

from digitalcrate.mixtape import desk, numbers as N, parts as X, ways as Y
from digitalcrate.mixtape.mend import mend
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
                a, b = (v[(t > m[0] + 0.02) & (t < m[1] - 0.02 - X.EARLY_S)] for v in (a, b))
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


# ------------------------------------------------------------------ the other choice: one part at a time

def test_one_part_after_the_other_over_all_of_it():
    H = Y.one(songs(16), 16)
    assert H == dict(of=16, one=True, drums=[3, 5, 3, 5], bass=[7, 9, 7, 9], music=[8.5, 13, 8.5, 13], voice=[14] * 4)
    for n in (8, 9, 12, 16, 20, 24, 32, 48, 64, 128):
        H = Y.one(songs(n), n)
        at = [X.at(H[p]) for p in Y.ORDER]
        assert at == sorted(at) and len(set(at)) == 4 and all(0 <= H[p][0] and H[p][1] <= n for p in X.PARTS), (n, H)
        assert at[0] == int(at[0]) and at[1] == int(at[1]) and at[3] == int(at[3]) < n
        assert H["drums"][1] - H["drums"][0] <= 2 and H["bass"][1] - H["bass"][0] <= 2 and H["music"][1] - H["music"][0] <= 8
        # only the music of the two is heard while the bass goes over, and nothing starts to go before the drums are done
        assert H["drums"][1] <= H["bass"][0] and H["music"][1] <= H["voice"][0]


def test_the_voice_goes_over_between_two_lines_and_yours_are_yours():
    sung = np.array([1.0] * 15 + [0.0] * 5)
    assert Y.one(songs(16, voice_a=sung, voice_b=1 - sung), 16)["voice"] == [15] * 4
    H = Y.one(songs(16), 16, yours=dict(drums=6, bass=10, voice=12))
    assert (H["drums"], H["bass"], H["voice"], H["music"]) == ([5, 7, 5, 7], [9, 11, 9, 11], [12] * 4, [8.5, 13, 8.5, 13])


def test_it_says_why_where_it_cannot_be_done():
    assert "8 bars or more" in Y.one(songs(6), 6) and "rub for long" in Y.one(songs(16), 16, True)
    assert Y.one(songs(16, drums_b=np.zeros(20)), 16) == "the second has no drums there" and Y.one(songs(16, bass_a=np.zeros(20)), 16) == "the first has no bass there"
    assert isinstance(Y.one(songs(16, voice_a=np.zeros(20), voice_b=np.zeros(20)), 16), dict)       # (nobody sings: the other three)


def _p(H, bars=16):
    return dict(join=dict(hand=H, blend="stems"), over=(10.0, 10.0 + 2 * bars), bars=bars, beat=0.5)


def test_its_faders_go_evenly_and_the_filter_opens_before_the_hit():
    p = _p(Y.one(songs(16), 16))
    t = np.linspace(8, 44, 6001)
    G = X.gains(p, t)
    x = np.clip((t - 16) / 4, 0, 1)                                                                  # (bars 3 to 5, of 2 seconds each)
    assert np.allclose(G["drums"], desk.law(x), atol=2e-3)
    assert all((np.maximum(*G[v]) > 0.7).all() for v in X.PARTS)                                     # (nothing is gone in between)
    assert X.squeeze(p) == (10.0, 18.0, 25.5, 26.0)
    t = np.array([25.5 - 0.06, 25.5 - 0.0405, 25.5 - 0.039, 25.5])
    F_ = X.filters(p, t, "drums", False)
    assert F_["lowpass"][0] < 2200 and F_["lowpass"][2:] == pytest.approx([21000, 21000]) and X.lift(p, t)[0] > 7 and X.lift(p, t)[3] == 0


def test_the_ways_there_were_sound_as_they_did():
    """The filter, the lift and the faders of today's ways, against what they were before there was the other choice."""
    Q, t = N.SQUEEZE, np.linspace(0, 100, 40001)
    p = dict(join=dict(hand=dict(of=48, drums=[8.0] * 4, bass=[32.0] * 4, music=[4.0, 12.0] * 2, voice=[40.0] * 4), blend="stems"), over=(0.0, 96.0), bars=48, beat=0.5)
    s0, s1, last, line = X.squeeze(p)
    want = dict(highpass=X._sweep(p, t, [(s0 - 1e-3, 15), (s0, 15), (s1, Q["hz"][0]), (last - X.SHUT_S, Q["hz"][1]), (last, Q["body"]), (line - X.SHUT_S, Q["body"]), (line, 15)]),
                lowpass=X._sweep(p, t, [(s1 + (last - s1) * Q["then"], 21000), (last - X.SHUT_S, Q["low"]), (last, 21000)]))
    got_ = X.filters(p, t, "drums", False)
    assert all(got_[k].tobytes() == want[k].tobytes() for k in want)
    assert X.lift(p, t).tobytes() == np.interp(t, [s1 + (last - s1) * Q["then"], last - X.SHUT_S, last], [0, Q["lift"], 0]).tobytes()
    a, b = X.gains(p, t)["music"]
    u = np.clip((t - 8.0) / 16.0, 0, 1)
    assert np.allclose(a, np.cos(u * np.pi / 2), atol=1e-3) and np.allclose(b, np.sin(u * np.pi / 2), atol=1e-3)


def test_you_choose_it_and_nothing_else_changes():
    F = ready((120, 0), (120, 0))
    j = one(F, bars=16)
    assert j["who"] == j["ways"][0] != Y.ONE and Y.ONE not in j["ways"] and j["one"] is None and "one" not in j["hand"]
    k = one(F, bars=16, who="one")
    assert k["who"] == "one" and k["hand"]["one"] and k["ways"] == j["ways"] and (k["drums"], k["swap"], k["music"], k["voice"]) == (4, 8, 10.75, 14) and k["by"] == "you"
    assert (k["out"], k["into"], k["bars"]) == (j["out"], j["into"], j["bars"])
    m = one(F, bars=16, who="one", swap=10)
    assert (m["swap"], m["drums"]) == (10, 4)
    short = one(F, bars=6, who="one")
    assert short["who"] == short["ways"][0] and "8 bars" in short["one"] and any("one part at a time can't be done here" in w["say"] for w in short["why"])
    assert judge(F, [1, 2], joins=[dict(a=1, b=2, blend="slow")])["joins"][0]["one"] is None
    assert Y.now(dict(a=1, b=2, blend="stems", who="one", bars=16)) == dict(a=1, b=2, blend="stems", who="one", bars=16)


def test_it_is_kept_with_the_mixtape():
    from digitalcrate.mixtape import web
    st = dict(v=1, name="Tape", songs=[1, 2], aside=[], joins=[dict(a=1, b=2, blend="stems", who="one", swap=9)], semis={}, limits={}, apart=[])
    assert web._state(dict(state=st))["joins"] == st["joins"]
    with pytest.raises(ValueError):
        web._state(dict(state=dict(st, joins=[dict(a=1, b=2, blend="stems", who="two")])))


def test_what_is_wrong_with_it_is_put_right():
    F = ready((120, 0), (120, 0))
    k = one(F, bars=16, who="one")
    fix = mend(k, "chords", F)
    assert fix["set"] == dict(who="A-BB") and one(F, bars=16, **fix["set"])["who"] == "A-BB"
