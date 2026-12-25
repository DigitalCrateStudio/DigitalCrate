"""The blends as curves: how loud each song is along an overlap, before any sound is made. preview.py plays them; score.py
adds two songs up under them, to know how a join will sound from what is known of their bars.
"""
from functools import lru_cache

import numpy as np

from . import numbers as N


def swap_bar(bars):
    """The bar of an overlap on which the bass has changed hands: the first phrase line from its middle on (short ones: half way)."""
    n, half = N.PHRASE, bars / 2
    return int(np.ceil(half / n) * n) if bars >= 2 * n else half


def _curve(points, x, swap):
    """A recipe's points, in dB, read at x (0..1 along the overlap, the phrase line at 1/2) -> gains. swap: where the bass
    starts to change hands. Straight in dB; to and from silence straight in gain."""
    pts = sorted(((swap if p == "swap" else p, v) for p, v in points), key=lambda q: q[0])      # (4 bars: the swap starts at 0 too)
    out = np.zeros(len(x))
    for (p, u), (q, v) in zip(pts[:-1], pts[1:]):
        k = (x >= p) & (x <= q)
        w = (x[k] - p) / max(q - p, 1e-9)
        out[k] = (1 - w) * (0 if u is None else 10 ** (u / 20)) + w * (0 if v is None else 10 ** (v / 20)) if None in (u, v) else (
            10 ** ((u + (v - u) * w) / 20))
    return out


def levels(blend, x, bars, line=None):
    """(old, new): the two songs' gains at places x (0..1) of an overlap of so many bars, evened out."""
    if blend not in N.BLENDS:
        return np.cos(x * np.pi / 2), np.sin(x * np.pi / 2)
    R, line = N.BLENDS[blend], (swap_bar(bars) if line is None else line) / bars
    u = _halves(x, line)
    s = _halves(np.array([max(0.0, line - R["swap"] / bars)]), line)[0]
    old, new = (_curve(R[k]["level"], u, s) for k in ("old", "new"))
    even = np.maximum(1, np.sqrt(old ** 2 + new ** 2))
    return old / even, new / even


def sweep(x):
    """The filter handoff's cutoff (Hz) at places x (0..1) along the overlap."""
    p, hz = zip(*N.SWEEP)
    return np.exp(np.interp(x, p, np.log(hz)))


def edges(x):
    """(old, new): a filter handoff's gains at places x: whole but for the ends, where the sound has gone anyway."""
    return np.minimum(1, (1 - x) / N.EDGE), np.minimum(1, x / N.EDGE)


def _halves(x, line):
    """Places along the overlap with the phrase line put at 1/2."""
    return np.where(x < line, 0.5 * x / line, 0.5 + 0.5 * (x - line) / (1 - line))


def together(blend, bars):
    """The share of an overlap in which the two songs are within 6 dB of each other: how long both are really there."""
    x = (np.arange(2000) + 0.5) / 2000
    a, b = levels(blend, x, bars)
    return float(np.mean(np.abs(20 * np.log10((a + 1e-9) / (b + 1e-9))) <= 6))


@lru_cache(maxsize=512)
def band_gains(blend, bars, swap="usual", after=0):
    """The power each song keeps in its lows, mids and highs in every bar of an overlap, and `after` bars past it -> (old, new),
    each [bars + after, 3]. swap: the bar the bass has changed hands on (None: it doesn't)."""
    n = 8                                                   # (read at so many places a bar)
    x = (np.arange(bars * n) + 0.5) / (bars * n)
    line = swap_bar(bars)
    if blend == "filter":                                   # (a second-order filter, at the middle of each band)
        hz, f = sweep(x)[:, None], np.array([np.sqrt(20 * N.CUT_HZ[1]), np.sqrt(N.CUT_HZ[1] * N.SHELF_HZ), 2 * N.SHELF_HZ])[None]
        G = [e[:, None] ** 2 * h for e, h in zip(edges(x), (1 / (1 + (hz / f) ** 4), 1 / (1 + (f / hz) ** 4)))]
        return [np.r_[h.reshape(bars, n, 3).mean(1), np.full((after, 3), float(q))] for q, h in enumerate(G)]
    g = dict(zip(("old", "new"), levels(blend if blend in N.BLENDS else "xfade", x, bars)))
    at = line if isinstance(swap, str) else swap
    out = []
    for who in ("old", "new"):
        G = np.repeat(g[who][:, None] ** 2, 3, 1)
        if blend in N.BLENDS:
            u = _halves(x, line / bars)
            G[:, 1] *= _curve(N.BLENDS[blend][who]["mid"], u, 0.5) ** 2
            G[:, 2] *= _curve(N.BLENDS[blend][who]["high"], u, 0.5) ** 2
        if at is not None:
            w = min(N.BLENDS[blend]["swap"] if blend in N.BLENDS else N.XFADE_SWAP, bars)
            z = max(at, w)
            on = np.clip((x * bars - (z - w)) / w, 0, 1)
            G[:, 0] *= on ** 2 if who == "new" else (1 - on) ** 2
        G = G.reshape(bars, n, 3).mean(1)
        out.append(np.r_[G, np.full((after, 3), float(who == "new"))])
    return out


def worst_dip(level, before, after):
    """level [..., bars]: how loud a join is, bar by bar, in dB; before, after: how loud the songs either side are. The deepest it
    stays under the quieter of them for DIP_BARS bars on end -> (dB, the bar it is in)."""
    under = np.minimum(before, after)[..., None] - level
    w = min(N.DIP_BARS, level.shape[-1])
    lasting = np.min(np.stack([under[..., i:under.shape[-1] - w + 1 + i] for i in range(w)]), 0)
    k = lasting.argmax(-1)
    return np.maximum(0.0, np.take_along_axis(lasting, k[..., None], -1)[..., 0]), k + w // 2


def thin_cost(level, high):
    """What a dip of so many dB costs, overall and in the highs: the worse of the two."""
    return np.maximum(np.interp(level, *zip(*N.THIN)), np.interp(high, *zip(*N.THIN_HIGH)))
