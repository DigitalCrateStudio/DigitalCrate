"""What to do about a join that sounds wrong, by what is wrong with it. The mildest thing first: asked again, it goes a step further.

    mend(j, what, feats) -> dict(set: the fields of the join to change, or None: there is nothing more to do; say: what was done)
        j       the join as judged (plan.judge)
        what    chords: they clash; early, late: the new song comes in too soon, or not soon enough; voice: one is cut off in the
                middle of a line; busy: too much at once
        feats   {track: its features}

It never touches the songs themselves: a wrong key or beat 1 is corrected for the song (web.key, web.beat1)."""
import numpy as np

from . import numbers as N
from .parts import MUTES, at
from .score import played

WHAT = ("chords", "early", "late", "voice", "busy")
MOVE = (8, 4, 2, 1)    # bars a join moves by: the most of these there is room for
SHORT = 8              # bars a join is not made shorter than
BETTER = 0.1           # a voice moves to another line where that much less of a line is cut


def mend(j, what, feats):
    if what not in WHAT:
        raise ValueError(f"there is nothing called {what} to put right")
    return dict(zip(("set", "say"), dict(chords=_chords, early=_early, late=_late, voice=_voice, busy=_busy)[what](j, feats)))


def _parts(j):
    """Can it be made of the songs' parts?"""
    return j["on"] and "stems" not in j["cant"]


def _with(j, *more):
    return [x for x in MUTES if x in (*(j["mute"] or ()), *more)]


def _chords(j, feats):
    had = j["mute"] or ()
    if not j["on"]:
        return None, "The two are hardly heard at once as it is. If it still sounds wrong, the key of one of them may be: click it to correct it"
    if _parts(j):
        if not j["hand"]:
            return dict(blend="stems", mute=["b music"]), "Made of the songs’ parts now, and the new one’s music waits until the old one’s is gone"
        if not {"a music", "b music"} & set(had) and not j["hand"].get("bare"):
            return dict(mute=_with(j, "b music")), "The new one’s music now waits until the old one’s is gone"
        if not {"a music", "b music"} <= set(had):
            return dict(mute=_with(j, "a music", "b music")), "The music of both is out while they overlap: voice, bass and drums carry it over"
    return dict(blend="echo"), "The old one now stops and rings out, so the two are never in each other’s way"


def _lengths(j):
    """The usual lengths there is room for."""
    r = j["room"]["bars"]
    return [x for x in N.FITS if r[0] <= x <= r[1]] if r and j["bars"] else []


def _early(j, feats):
    return _move(j, 1)


def _late(j, feats):
    return _move(j, -1)


def _move(j, way):
    r = j["room"]
    if not r["out"] or j["out"] is None or j["into"] is None or not r["into"]:
        return None, "There are no bars to move it by"
    x = j["loop"]
    top = r["out"][1] - (0 if j["on"] else 1) - (x["bars"] * (x["times"] - 1) if x and x["side"] == "a" else 0)      # (a song is cut before its last bar line; bars that go round are played on where it is moved)
    n = next((n for n in MOVE if r["out"][0] <= j["out"] + way * n <= top), None)
    if n is None:
        return None, f"The songs have no room for it any {'later' if way > 0 else 'earlier'}"
    return (dict(out=j["out"] + way * n, into=int(np.clip(j["into"] + way * n, *r["into"])), **(dict(bars=j["bars"]) if j["on"] else {})),
            f"It starts {n} bar{'' if n == 1 else 's'} {'later' if way > 0 else 'earlier'}")


def _voice(j, feats):
    if _parts(j) and not j["hand"]:
        return dict(blend="stems"), "Made of the songs’ parts now, so the voices change between two lines"
    sung = _sung(j, feats) if j["hand"] and j["bars"] else None
    if sung:
        n, now = j["bars"], int(round(at(j["hand"]["voice"])))
        old, new = sung
        cut = lambda b: (min(old[b - 1], old[b]) if b < n else 0.0) + (min(new[b - 1], new[b]) if b < n else 0.0)
        best = min(range(1, n + 1), key=lambda b: (round(cut(b), 2), abs(b - now), b))
        if best != now and cut(best) < cut(min(n, max(1, now))) - BETTER:
            return dict(voice=best), "The voices now change " + (f"at bar {best}, between two lines" if best < n else "where the old song ends")
        if now < n:
            return dict(voice=n), "The old voice now stays until the end of the join"
        return None, "The voices already change where the least of a line is cut: drag the line in the Voice row to put it elsewhere"
    more = [x for x in _lengths(j) if x > j["bars"]]
    if more:
        end = len(feats[j["a"]]["bars"]) - 1                    # (it starts where it did, or as late as leaves room for it)
        return dict(out=min(j["out"], end - more[0]), into=j["into"], bars=more[0]), f"Both are heard for {more[0]} bars now, so the old voice has longer to go"
    return None, "Neither song’s voice is known apart from the rest of it, and there is no room for a longer join"


def _sung(j, feats):
    """(old, new): how much each sings in every bar of the overlap, or None: not known."""
    A, B = ((feats[j[k]]["rows"] or {}).get("voice") for k in "ab")
    if A is None or B is None:
        return None
    loop = lambda k: j["loop"] if j["loop"] and j["loop"]["side"] == k else None
    n, get = j["bars"], lambda v, i: v[i] if 0 <= i < len(v) else 0.0
    new = played(j["into"], j["bars_b"], loop("b"))
    return [get(A, i) for i in played(j["out"], n, loop("a"))], [get(B, new[min(len(new) - 1, int(i / j["count"]))]) for i in range(n)]


def _busy(j, feats):
    if not j["on"]:
        return None, "The two are hardly heard at once as it is"
    less = [x for x in _lengths(j) if SHORT <= x <= j["bars"] / 2] or [x for x in _lengths(j) if SHORT <= x < j["bars"]]
    if less:
        return dict(out=j["out"], into=j["into"], bars=less[-1]), f"Both are heard for {less[-1]} bars now, not {j['bars']}"
    if _parts(j):
        for part, say in (("music", "music"), ("drums", "drums")):
            if f"a {part}" not in (j["mute"] or ()):
                return dict(mute=_with(j, f"a {part}"), **({} if j["hand"] else dict(blend="stems"))), f"The old one’s {say} now stop{'s' if part == 'music' else ''} as the new one comes in"
    return dict(blend="cut"), "One now stops where the other starts"
