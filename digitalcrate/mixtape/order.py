"""The order: the sequence whose joins cost least together, around what is pinned and locked.

It is the traveling salesman's problem with one-way roads (A into B is not B into A) and no way home. A good
search finds the best or something no ear could tell from it: every way of swapping two songs, turning a stretch round or
moving one elsewhere is tried until none helps, then the order is shaken and it starts again, keeping the best. The number
of tries is fixed, not the time, so the same songs always give the same order.

The ways to move a stretch grow with the cube of the songs. So a long list (over FULL songs) is searched in parts: the whole of it
with short stretches only, and then, a window of WINDOW songs at a time, as thoroughly as a short list.
"""
from functools import lru_cache

import numpy as np

from . import numbers as N

FULL = 80        # songs up to which every move is tried in the whole order
WINDOW = 40      # songs of a long list looked at together ...
SHORT = 5        # ... and the longest stretch that is moved across the whole of it
WALL = 1e4       # what breaking a pin or a lock costs: more than any order


@lru_cache(maxsize=16)
def _moves(n):
    """The places of every move: (i, j) pairs to swap or turn round, and (i, j, k): the stretches i..j and j..k change places."""
    i, j = np.triu_indices(n + 1, 1)
    keep = j - i >= 2
    a, b = np.triu_indices(n, 1)
    t = np.array([(x, y, z) for x in range(n) for y in range(x + 1, n) for z in range(y + 1, n + 1)], int).reshape(-1, 3)
    return (i[keep], j[keep]), (a, b), (t[:, 0], t[:, 1], t[:, 2])


@lru_cache(maxsize=4)
def _short_moves(n):
    """The same, but one of the two stretches that change places is at most SHORT songs."""
    i, j = np.triu_indices(n + 1, 1)
    a, b = np.triu_indices(n, 1)
    t = []
    for s in range(1, SHORT + 1):
        x, z = i[j - i > s], j[j - i > s]
        t.append(np.stack([x, x + s, z]))
        x, z = x[z - x > s + SHORT], z[z - x > s + SHORT]
        t.append(np.stack([x, z - s, z]))
    return (i[j - i >= 2], j[j - i >= 2]), (a, b), tuple(np.concatenate(t, 1))


class Search:
    """W [from, to]: the cost of every join. P [song, place]: what each place costs a song (pins, an energy shape). ends: (what it
    costs each song to come first, to come last), where the order is a part of a longer one."""

    def __init__(self, W, P=None, ends=(0.0, 0.0)):
        n = self.n = len(W)
        self.W = np.zeros((n + 1, n + 1))          # (song n is the silence at both ends)
        self.W[:n, :n] = W
        self.W[n, :n], self.W[:n, n] = ends
        self.P = P

    def cost(self, o):
        o = np.asarray(o)
        return float(self.W[o[:-1], o[1:]].sum() + self.W[self.n, o[0]] + self.W[o[-1], self.n] + (0 if self.P is None else self.P[o, np.arange(self.n)].sum()))

    def descend(self, o):
        """The best move, again and again, until none helps. In a long list, all those that don't touch each other at once."""
        n, W, P = self.n, self.W, self.P
        if n < 2:
            return o
        (ri, rj), (sa, sb), (bi, bj, bk) = _moves(n) if n <= FULL else _short_moves(n)
        places = np.arange(n)
        for _ in range(20 * n):
            e = np.r_[n, o, n]                     # place p is e[p + 1]
            step = W[e[:-1], e[1:]]                # step[p]: into place p
            # turning i..j round
            f, b = np.r_[0, np.cumsum(step)], np.r_[0, np.cumsum(W[e[1:], e[:-1]])]
            d1 = (W[e[ri], e[rj]] + W[e[ri + 1], e[rj + 1]] - step[ri] - step[rj] + (b[rj] - b[ri + 1]) - (f[rj] - f[ri + 1]))
            # i..j and j..k change places
            d2 = (W[e[bi], e[bj + 1]] + W[e[bk], e[bi + 1]] + W[e[bj], e[bk + 1]] - step[bi] - step[bj] - step[bk])
            # two songs change places (neighbors: one of the moves above)
            A, B = o[sa], o[sb]
            d3 = (W[e[sa], B] + W[B, e[sa + 2]] + W[e[sb], A] + W[A, e[sb + 2]] - step[sa] - step[sa + 1] - step[sb] - step[sb + 1])
            d3 = np.where(sb - sa == 1, np.inf, d3)
            if P is not None:
                now = P[o, places]
                d3 = d3 + P[B, sa] + P[A, sb] - now[sa] - now[sb]
                at = np.full((2 * n + 1, n + 1), 0.0)       # at[n + m, q]: the first q songs, each m places later
                p = places[None, :] + np.arange(-n, n + 1)[:, None]
                inside = (p >= 0) & (p < n)
                at[:, 1:] = np.cumsum(np.where(inside, P[o[None, :], np.clip(p, 0, n - 1)], 0.0), 1)
                d2 = d2 + (at[n + bk - bj, bj] - at[n + bk - bj, bi]) + (at[n + bi - bj, bk] - at[n + bi - bj, bj]) - (at[n, bk] - at[n, bi])
                tu = np.zeros((2 * n, n + 1))               # tu[c, q]: the first q songs, each at place c - its own
                p = np.arange(2 * n)[:, None] - places[None, :]
                inside = (p >= 0) & (p < n)
                tu[:, 1:] = np.cumsum(np.where(inside, P[o[None, :], np.clip(p, 0, n - 1)], 0.0), 1)
                d1 = d1 + tu[ri + rj - 1, rj] - tu[ri + rj - 1, ri] - (at[n, rj] - at[n, ri])
            if n > FULL:
                o, moved = self._several(o, ((d1, ri, rj, rj), (d2, bi, bj, bk), (d3, sa, sb, sb + 1)))
                if not moved:
                    break
                continue
            ms = [(float(d.min()), k, int(d.argmin())) for k, d in enumerate((d1, d2, d3)) if len(d)]
            gain, kind, m = min(ms)
            if gain > -1e-9:
                break
            o = o.copy()
            self._move(o, kind, *(x[m] for x in ((ri, rj), (bi, bj, bk), (sa, sb))[kind]))
        return o

    @staticmethod
    def _move(o, kind, i, j, k=None):
        if kind == 0:
            o[i:j] = o[i:j][::-1]
        elif kind == 1:
            o[i:k] = np.r_[o[j:k], o[i:j]]
        else:
            o[i], o[j] = o[j], o[i]

    def _several(self, o, kinds):
        """The best moves that lie apart: what one saves doesn't depend on the others. kinds: (what each saves, i, j, its last place)"""
        some = []
        for kind, (d, i, j, z) in enumerate(kinds):
            m = np.flatnonzero(d < -1e-9)
            m = m[np.argsort(d[m], kind="stable")[:4 * self.n]]
            some += zip(d[m].tolist(), [kind] * len(m), i[m].tolist(), j[m].tolist(), z[m].tolist())
        o, free = o.copy(), np.ones(self.n + 2, bool)
        for _, kind, i, j, z in sorted(some):
            if free[i:z + 1].all():
                free[i:z + 1] = False
                self._move(o, kind, i, j, z)
        return o, bool(some)

    def greedy(self, start):
        left, o = set(range(self.n)) - {start}, [start]
        while left:
            o.append(min(left, key=lambda j: (self.W[o[-1], j], j)))
            left.remove(o[-1])
        return np.array(o)

    def run(self, kicks=N.KICKS, start=None, keep=12, seed=0):
        """-> the best few orders found, best first: [(cost, order)]"""
        n = self.n
        if n < 2:
            return [(0.0, list(range(n)))]
        rng = np.random.default_rng(seed)
        found = {}

        def note(o):
            found[tuple(int(v) for v in o)] = self.cost(o)
        firsts = [np.asarray(start)] if start is not None else [self.greedy(i) for i in np.linspace(0, n - 1, min(n, 6 if n <= FULL else 3)).astype(int)]
        best = min((self.descend(o) for o in firsts), key=self.cost)
        note(best)
        if n > FULL:
            for o in self._in_parts(best, kicks, rng):
                note(o)
            return sorted(((c, list(o)) for o, c in found.items()))[:keep]
        kicks = max(min(kicks, 40), int(kicks * min(1.0, (40 / n) ** 2)))
        for _ in range(kicks if n > 3 else 0):
            if n >= 8:                             # two stretches change places: far from anything one move undoes
                a, b, c = np.sort(rng.choice(np.arange(1, n), 3, replace=False))
                o = np.r_[best[:a], best[b:c], best[a:b], best[c:]]
                x, y = rng.choice(n, 2, replace=False)
                o[x], o[y] = o[y], o[x]
            else:
                o = rng.permutation(n)
            o = self.descend(o)
            note(o)
            if self.cost(o) < self.cost(best) - 1e-9:
                best = o
        return sorted(((c, list(o)) for o, c in found.items()))[:keep]


    def _in_parts(self, best, kicks, rng):
        """A long list's search: each window of the order as thoroughly as a list that long, and the whole shaken between."""
        n, W, P, out = self.n, self.W, self.P, []
        for lap in range(max(1, 4 * kicks // n)):
            for a in range(-(WINDOW // 2) * (lap % 2), n - 3, WINDOW // 2):
                a, z = max(0, a), min(n, max(0, a) + WINDOW)
                some = best[a:z]
                part = Search(W[np.ix_(some, some)], None if P is None else P[some, a:z],
                              (W[best[a - 1] if a else n, some], W[some, best[z] if z < n else n]))
                o = best.copy()
                o[a:z] = some[part.run(min(kicks, 12), np.arange(z - a), keep=1, seed=int(rng.integers(2 ** 31)))[0][1]]
                if self.cost(o) < self.cost(best) - 1e-9:
                    best = o
            out.append(best)
            for _ in range(min(kicks, 6)):
                a, b, c = np.sort(rng.choice(np.arange(1, n), 3, replace=False))
                o = self.descend(np.r_[best[:a], best[b:c], best[a:b], best[c:]])
                if self.cost(o) < self.cost(best) - 1e-9:
                    best = o
                    out.append(best)
        return out


def walls(n, at, W, first=None, last=None, places=None, locks=()):
    """(W, P) with what you decided built in. at: {track id: song}; places: {track id: place from 0}; locks: [[a, b], ...]
    a straight into b. Raises ValueError where two of them can't both hold."""
    W, P, want = W.copy(), None, {}
    for t, p in list((places or {}).items()) + ([(first, 0)] if first is not None else []) + ([(last, n - 1)] if last is not None else []):
        t, p = int(t), int(p)
        if t not in at:
            continue
        if not 0 <= p < n:
            raise ValueError(f"song {t} is pinned to place {p + 1}, and there are {n} songs")
        if want.get(p, t) != t or any(u == t and q != p for q, u in want.items()):
            raise ValueError("two pins want the same place" if want.get(p, t) != t else f"song {t} is pinned to two places")
        want[p] = t
    if want:
        P = np.zeros((n, n))
        for p, t in want.items():
            P[at[t], :] += WALL
            P[:, p] += WALL
            P[at[t], p] = 0.0
    nxt, prv = {}, {}
    for a, b in locks:
        a, b = int(a), int(b)
        if a not in at or b not in at:
            continue
        if a == b or nxt.get(a, b) != b or prv.get(b, a) != a:
            raise ValueError("a song is locked to two songs on the same side")
        nxt[a], prv[b] = b, a
        W[at[a], at[b]] -= WALL
    for a in nxt:                                  # (locks that go round in a ring have no first song)
        b, seen = nxt[a], 1
        while b in nxt and b != a:
            b, seen = nxt[b], seen + 1
        if b == a:
            raise ValueError("the locked joins go round in a circle")
    return W, P


def shape_costs(shape, energy):
    """[song, place]: how far each song's energy, ranked among the others, is from what the shape asks for there."""
    n = len(energy)
    if not shape or n < 3:
        return None
    if shape == "flat":                            # (no place is wrong: near neighbors in energy, which the caller adds)
        return None
    rank = np.argsort(np.argsort(energy, kind="stable"), kind="stable") / (n - 1)
    p = np.arange(n) / (n - 1)
    want = dict(rise=p, fall=1 - p, arc=np.where(p <= N.PEAK, p / N.PEAK, 1 - 0.7 * (p - N.PEAK) / (1 - N.PEAK)))[shape]
    return N.SHAPE * (rank[:, None] - want[None, :]) ** 2 * 2
