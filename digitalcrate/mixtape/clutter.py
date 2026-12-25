"""Do two songs get in each other's way while they overlap? Bar by bar: do their chords rub, are there two voices.

Two songs in keys that fit can still clash for a few bars, and two in keys that don't can go together where one of them
plays only drums. So each bar of the overlap is looked at for itself: what chord each song plays there, whether each sings, and
how much of each the blend lets through. It knows chords, not melodies, and nothing of how many instruments play.
"""
import numpy as np

from ..songkeys import bar_chords, parse
from . import numbers as N

NONE = 24              # a bar without a chord (the rest: the root, and 12 more for a minor chord)


def _table():
    """[chord, chord]: how badly two chords rub, 0..1. Chords of one key that share a note: not at all."""
    notes = [{r, (r + (3 if m else 4)) % 12, (r + 7) % 12} for m in (0, 1) for r in range(12)]
    keys = [{(k + d) % 12 + 12 * m for d, m in ((0, 0), (5, 0), (7, 0), (2, 1), (4, 1), (9, 1))} for k in range(12)]
    out = np.zeros((NONE + 1, NONE + 1))
    for a in range(24):
        for b in range(24):
            share, rubs = len(notes[a] & notes[b]), sum((x - y) % 12 in (1, 11) for x in notes[a] for y in notes[b])
            one_key, roots = any({a, b} <= k for k in keys), min((a - b) % 12, (b - a) % 12)
            if share:
                out[a, b] = 0.0 if one_key or not rubs else N.RUBS["shared"]
            else:
                out[a, b] = N.RUBS["neighbors"] if one_key else N.RUBS["far"] if rubs >= 2 or roots in (1, 6) else N.RUBS["apart"]
    return out


CLASH = _table()


def tunes(s):
    """What each bar of a song plays: dict(chord [bars], mid [bars]: the power of its mids against its own loudness, voice [bars] or
    None: not known), or None: a song without bars."""
    R = s["rows"]
    if R is None:
        return None
    got = [parse(c) for c in bar_chords(s["chords"], s["bars"])]
    n = len(got)
    mid = 10 ** (np.array(R["bands"][1], float) / 10) if R.get("bands") else np.full(n, 0.4)
    return dict(chord=np.array([NONE if c is None else c[0] + 12 * bool(c[1]) for c in got], int), mid=mid[:n],
                voice=None if R["voice"] is None else np.array(R["voice"], float)[:n])


def up(chord, semis):
    """Those chords so many semitones higher."""
    return np.where(chord == NONE, NONE, chord // 12 * 12 + (chord % 12 + semis) % 12)


def bars_of(T, bars):
    """The rows of tunes() at these bars -> (chord, mid, voice: -1 where not known)."""
    i = np.clip(bars, 0, len(T["chord"]) - 1)
    return T["chord"][i], T["mid"][i], np.full(len(i), -1.0) if T["voice"] is None else T["voice"][i]


def together(a, b, ga, gb):
    """How far both are heard in each bar, 0..1: 1 where they are as loud as each other, little where one is far under. a, b: (chord,
    mid, voice), arrays [..., bars]; ga, gb: the power the blend leaves each in its mids."""
    x, y = a[1] * ga, b[1] * gb
    return np.sqrt(np.minimum(x, y) / (np.maximum(x, y) + 1e-9))


def rub(a, b, semis):
    """How badly their chords rub in each bar, 0..1. semis: how much higher the second is moved than the first."""
    return CLASH[a[0], up(b[0], semis)]


def tunes_at_once(a, b):
    """How much both sing in each bar, 0..1 (0 where that isn't known)."""
    return np.where((a[2] >= 0) & (b[2] >= 0), np.minimum(a[2], b[2]), 0.0)


def worst(rubs):
    """[...]: the most they rub over RUB_BARS bars on end."""
    w = min(N.RUB_BARS, rubs.shape[-1])
    c = np.cumsum(np.concatenate([np.zeros((*rubs.shape[:-1], 1)), rubs], -1), -1)
    return ((c[..., w:] - c[..., :-w]) / w).max(-1)


def cost(level):
    return np.interp(level, *zip(*N.CLUTTER))


def where(chords, voices=None):
    """dict(share: of the bars, from, to: the longest stretch of bars (the end not in it), what: chords or voices, whichever there is
    more of in it) where they get in each other's way enough to hear, for RUB_LEAST bars or more, or None."""
    rubs = chords if voices is None else np.maximum(chords, voices)
    on = np.r_[False, rubs >= N.RUB_HEARD, False]
    # (one clean bar between two that aren't doesn't make it two stretches)
    on[1:-1] |= on[:-2] & on[2:]
    turn = np.flatnonzero(np.diff(on.astype(int)))
    if not len(turn):
        return None
    a, z = max(zip(turn[::2], turn[1::2]), key=lambda r: (r[1] - r[0], -r[0]))
    if z - a < min(N.RUB_LEAST, len(rubs)):
        return None
    what = "voices" if voices is not None and voices[a:z].sum() > chords[a:z].sum() else "chords"
    return {"share": round(float(np.mean(rubs >= N.RUB_HEARD)), 2), "from": int(a), "to": int(z), "what": what}
