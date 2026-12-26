"""What is done about a join that sounds wrong (mixtape/mend.py): the mildest thing first, and something else every time it is asked again."""
from functools import lru_cache

import pytest

from digitalcrate.mixtape import parts as X
from digitalcrate.mixtape.mend import WHAT, mend
from digitalcrate.mixtape.plan import judge
from tests.test_mixtape import crate
from tests.test_mixtape_parts import ready


def again(F, what, times=8, **own):
    """Every step it takes: [(what it set, what it said)], and the join it came to."""
    e, out = dict(a=1, b=2, **own), []
    for _ in range(times):
        j = judge(F, [1, 2], joins=[e])["joins"][0]
        got = mend(j, what, F)
        out.append((got["set"], got["say"]))
        if got["set"] is None:
            return out, j
        was = e
        e = {**{k: v for k, v in e.items() if "blend" not in got["set"] or k not in ("voice", "music", "drums", "swap")}, **got["set"]}
        assert e != was, got
        after = judge(F, [1, 2], joins=[e])["joins"][0]
        assert all(after[k] == v for k, v in got["set"].items()), (got, {k: after[k] for k in got["set"]})      # (it can be made as asked)
    return out, after


@lru_cache
def three():
    """Two songs that are prepared, two that aren't, and one of them without a beat."""
    return ready((120, 0), (121, 5)), crate((120, 0), (121, 5)), crate((120, 0), (None, 0))


def test_chords_that_clash_are_kept_apart_a_step_at_a_time():
    steps, j = again(ready((120, 0), (120, 1)), "chords", blend="stems")
    assert [s for s, _ in steps] == [dict(mute=["b music"]), dict(mute=["a music", "b music"]), dict(blend="echo"), None]
    assert not j["on"] and "key" in steps[-1][1]
    steps, _ = again(ready((120, 0), (120, 1)), "chords", 1, blend="slow")
    assert steps[0][0] == dict(blend="stems", mute=["b music"])
    steps, _ = again(crate((120, 0), (120, 1)), "chords", blend="slow")                  # (not prepared: there are no parts)
    assert [s for s, _ in steps] == [dict(blend="echo"), None]


def test_a_join_that_comes_too_soon_starts_later_with_both_songs_in_step():
    F = ready((120, 0), (120, 0))
    for what, way in (("early", 1), ("late", -1)):
        j = judge(F, [1, 2], joins=[dict(a=1, b=2, blend="stems", bars=16, out=40, into=24)])["joins"][0]
        got = mend(j, what, F)
        assert got["set"] == dict(out=40 + 8 * way, into=24 + 8 * way, bars=16) and "8 bars" in got["say"]
    steps, j = again(F, "early", 40, blend="stems", bars=16)
    assert steps[-1][0] is None and j["out"] == j["room"]["out"][1]


def test_a_voice_that_is_cut_off_changes_between_two_lines_and_then_not_before_the_end():
    F = ready((120, 0), (120, 0))
    j = judge(F, [1, 2], joins=[dict(a=1, b=2, blend="stems", bars=16, voice=5)])["joins"][0]
    for k, t in (("out", 1), ("into", 2)):
        F[t]["rows"]["voice"] = [0.0] * len(F[t]["rows"]["drums"])
    F[1]["rows"]["voice"][j["out"]:j["out"] + 9] = [1.0] * 9                               # (it sings nine bars, and then no more)
    steps, j = again(F, "voice", blend="stems", bars=16, voice=5)
    assert steps[0][0] == dict(voice=9) and steps[1][0] == dict(voice=16) and steps[2][0] is None and len(steps) == 3
    steps, _ = again(crate((120, 0), (120, 0)), "voice", blend="slow", bars=8)
    assert steps[0][0]["bars"] == 16 and steps[-1][0] is None


def test_a_busy_join_gets_shorter_and_then_thinner():
    steps, j = again(ready((120, 0), (120, 0)), "busy", blend="stems", bars=32)
    assert [s.get("bars") or s.get("mute") or s["blend"] for s, _ in steps[:-1]] == [16, 8, ["a music"], ["a music", "a drums"], "cut"] and steps[-1][0] is None


@pytest.mark.parametrize("what", WHAT)
@pytest.mark.parametrize("blend", ["slow", "weave", "drop", "quiet", "loop", "echo", "fade"])
def test_every_complaint_has_an_answer_and_comes_to_an_end(what, blend):
    for F in three():
        steps, _ = again(F, what, 60, blend=blend)
        assert steps[-1][0] is None and all(say and say[-1] != "." for _, say in steps), steps[-1]
    with pytest.raises(ValueError):
        mend({}, "loud", {})
    assert len(X.MUTES) == 8
