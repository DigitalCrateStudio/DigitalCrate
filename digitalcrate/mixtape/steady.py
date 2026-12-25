"""Does the beat hold while a song carries a join? A new song's intro can have drums and still stumble: bars that aren't alike, or
aren't as long as the ones around them. That is heard most where it takes over, and it sounds like chaos, not like a break.

    stumbles(rows, bars, prepared)     every bar of a song: how much its beat stumbles, how much of a beat there is
    heard(a, b, old, new)              the two together through a join, bar by bar
"""
import numpy as np

from . import numbers as N


def stumbles(rows, bars, own_drums):
    """rows: features' (db, low, drive, alike, drums, voice); own_drums: whether the drums were listened to by themselves (else how
    much is being struck says so) -> (stumble, beat), each [bars], 0..1."""
    _, _, drive, alike, drums, _ = (None if r is None else np.asarray(r, float) for r in rows)
    beat = drums if own_drums else drive / (np.percentile(drive, 75) + 1e-6)
    beat = np.clip((beat - 0.3) / 0.4, 0, 1)
    usual = np.percentile(alike[beat > 0.5], 60) if (beat > 0.5).sum() >= 8 else 0.0
    lo, hi = N.STUMBLE["alike"]
    # (a beat that is hardly ever the same twice can't be told from one that stumbles: then only its lengths speak)
    odd = np.clip((hi * usual - alike) / ((hi - lo) * usual + 1e-6), 0, 1) * np.interp(usual, N.STUMBLE["usual"], (0, 1))
    d = np.diff(np.asarray(bars, float))
    near = np.array([np.median(d[max(0, i - 8):i + 9]) for i in range(len(d))])
    lo, hi = N.STUMBLE["length"]
    return np.maximum(odd, np.clip((np.abs(d / near - 1) - lo) / (hi - lo), 0, 1)), beat


def heard(a, b, old, new):
    """How much the beat that is heard stumbles, bar by bar, and whose it is (1: the new song's). a, b: (stumble, beat), arrays [..., bars]
    of the two songs; old, new: the power the blend leaves each. Where one song holds the beat the other's stumbling counts as
    little as it is heard; where both stumble alike it is how these two songs go, and where there are no drums there is no beat to hold."""
    (sa, pa), (sb, pb) = a, b
    x, y = old * pa, new * pb
    both = np.minimum(sa * (pa > 0.5), sb * (pb > 0.5)) * (np.minimum(old, new) > 0.05)
    da, db = x * np.maximum(0, sa - both), y * np.maximum(0, sb - both)
    there = x + y
    s = (da + db) / np.maximum(there, 1e-6) * np.clip(there / 0.3, 0, 1)
    return s, db / np.maximum(da + db, 1e-9)


def worst(s):
    """The most it stumbles over HOLD_BARS bars on end -> (0..1, the first of them)"""
    w = min(N.HOLD_BARS, s.shape[-1])
    c = np.cumsum(np.concatenate([np.zeros((*s.shape[:-1], 1)), s], -1), -1)
    m = (c[..., w:] - c[..., :-w]) / w
    return m.max(-1), m.argmax(-1)


def cost(level):
    return np.interp(level, *zip(*N.HOLDS))
