"""How much each song is moved for good, decided for the whole order at once.

A song has two neighbors: a key that fits the one before can spoil the one after. So the shifts are the cheapest path
through the order, over every shift each song may take (a dynamic programme), and never one join at a time.

    meet     the songs keep their tempo (score.meet does the leaning); only the key may move
    drift    a song may also be sped up or slowed down for good, a little: songs between two tempos close the distance, and
             the whole wanders gently instead of leaning at every join
    steady   every song at one tempo

A key shift applies to the whole song, so it is paid for once and judged at both ends: one that makes either end worse is
taken back. Speeding tape up moves pitch and tempo together, about 6% a semitone, with no processing at all: where the
limits allow that much and it helps both, only the larger of the two changes is paid for.
"""
import numpy as np

from . import numbers as N
from .score import DS, lp, meet, pct

SEMI = 100 * np.log(2) / 12          # a semitone on tape, in log percent: 5.78
D0 = -int(DS[0])


def lasting(x, s):
    """What it costs to play a whole song x log percent faster and s semitones higher."""
    x, s = np.asarray(x, float), np.asarray(s, int)
    t = N.LASTS[0] * np.abs(x) + N.LASTS[1] * np.maximum(0, np.abs(x) - N.FREE) ** 2
    k, u = np.asarray(N.SEMIS)[np.abs(s)], np.abs(x - s * SEMI)
    return np.maximum(t, k) + 0.5 * np.minimum(t, k) * np.minimum(1, u / 3) + N.STRETCHED * u


def how(x, s):
    """(what plays it, in words): as is; tape (stretch.repitch); stretch (stretch.signalsmith); both, one after the other."""
    if not s and abs(x) < 0.01:
        return "as is", "as recorded"
    semis = f"{abs(s)} semitone{'s' if abs(s) > 1 else ''} {'up' if s > 0 else 'down'}"
    tempo = f"{abs(pct(x)):.1f}% {'faster' if x > 0 else 'slower'}"
    if abs(x - s * SEMI) <= N.FOLLOWS:
        return "tape", f"{tempo} and {semis} in one move, like tape" if s else f"{tempo}, like tape"
    if not s:
        return "stretch", f"{tempo}, its key kept"
    return "tape+stretch", f"{semis}, {tempo}" if abs(x) >= 0.01 else f"{semis}, its tempo kept"


def to_steady(tab, bpm):
    """What each song must change by (log percent) to play at bpm, counted at double or half time where that is nearer."""
    T = [s["tempo"]["bpm"] for s in tab.songs]
    oct_ = 100 * np.log(2)
    x = np.array([lp(bpm / t) if t else 0.0 for t in T])
    return x - oct_ * np.round(x / oct_)


def one_tempo(tab):
    """The tempo most songs can play at within their limits, asking least of them."""
    T = [s["tempo"]["bpm"] for s in tab.songs if s["tempo"]["bpm"]]
    if not T:
        return None
    best = None
    for b in np.arange(round(min(max(70, min(T)), 140)), round(min(180, max(max(T), 75) * 1.05)) + 0.5, 0.5):
        x = np.abs(to_steady(tab, b))
        ok = (x <= tab.room) & tab.beat
        c = (-int(ok.sum()), round(float(lasting(np.where(ok, x, 0), 0).sum()), 6), abs(float(b) - 118))
        if best is None or c < best[0]:
            best = c, float(b)
    return best[1]


def states(tab, i, coarse=False):
    """Every (x, s) song i may be played at, and what each costs -> [[x, s, cost], ...], as recorded first."""
    cap, K, L = float(tab.cap[i]), int(tab.semis[i]), tab.limits
    ss = sorted(range(-K, K + 1), key=lambda s: (abs(s), s))
    if L.mode == "steady" and tab.beat[i]:
        x = float(tab.steady[i])
        xs = [x if abs(x) <= tab.room[i] else 0.0]
    elif L.mode == "drift" and tab.beat[i] and cap > 0.25:
        step = max(1.0, 2 * cap / max(2, 32 // len(ss) - 1)) if coarse else 0.25
        n = int(cap / step)
        xs = sorted((v * step for v in range(-n, n + 1)), key=lambda v: (abs(v), v))
    else:
        xs = [0.0]
    got = [(x, s) for s in ss for x in xs]
    if L.mode != "steady":           # (both in one move, where the limit has room for it)
        got += [(s * SEMI, s) for s in ss if s and abs(s) * SEMI <= cap]
    x, s = np.array([g[0] for g in got]), np.array([g[1] for g in got], int)
    c = lasting(x, s) if L.mode != "steady" else np.asarray(N.SEMIS)[np.abs(s)] + (lasting(x, 0) if tab.beat[i] else 0.0)
    if L.mode == "drift":
        c = np.where(s == 0, N.DRIFTS * c, c)
    return np.stack([x, s, c], 1)


def _edge(tab, a, b, xa, sa, xb, sb):
    """The cost of a into b at these shifts (arrays that broadcast): on the beat where the limits let it be."""
    d = (np.asarray(sb) - np.asarray(sa)).astype(int) + D0
    lean = meet(tab.gap[a, b], xa, xb, tab.cap_out[a], tab.cap_in[b])[2]
    on = tab.on[a, b, d] + lean
    return np.where(np.isfinite(on), on, tab.off[a, b, d] + tab.fine[a, b])


def solve(order, tab):
    """The cheapest shifts for this order -> (total cost, x, s), arrays in the order's order."""
    ban = set()
    while True:
        total, x, s = _path(order, tab, ban)
        bad = _spoils(order, tab, x, s)
        if bad is None:
            return total, x, s
        ban.add(order[bad])


def _path(order, tab, ban):
    st = [tab.states[i] if i not in ban else tab.states[i][tab.states[i][:, 1] == 0] for i in order]
    cost, back = st[0][:, 2], []
    for (a, b), A, B in zip(zip(order[:-1], order[1:]), st[:-1], st[1:]):
        m = cost[:, None] + _edge(tab, a, b, A[:, 0, None], A[:, 1, None], B[None, :, 0], B[None, :, 1])
        back.append(m.argmin(0))
        cost = m.min(0) + B[:, 2]
    i = int(np.argmin(cost))
    total, at = float(cost[i]), [i]
    for bk in reversed(back):
        at.append(int(bk[at[-1]]))
    at.reverse()
    return total, np.array([S[k, 0] for S, k in zip(st, at)]), np.array([S[k, 1] for S, k in zip(st, at)], int)


def _spoils(order, tab, x, s):
    """The place of a song whose key shift doesn't earn its keep, or None: it makes one of its ends worse than leaving the
    key alone, or helps neither of them much."""
    for p, i in enumerate(order):
        if not s[p] or not (tab.states[i][:, 1] == 0).any():        # (a shift you set yourself is yours)
            continue
        earns = False
        for q, r in ((p - 1, p), (p, p + 1)):
            if q < 0 or r >= len(order):
                continue
            now = _edge(tab, order[q], order[r], x[q], s[q], x[r], s[r])
            was = _edge(tab, order[q], order[r], x[q], 0 if q == p else s[q], x[r], 0 if r == p else s[r])
            if now > was + N.WORSE:
                return p
            earns = earns or was - now >= N.EARNS
        if not earns:
            return p
    return None


def pair_costs(tab):
    """Every song into every other at the best shifts for the two alone, each paying half of its own (its other neighbor
    has use for them too): what the order search adds up."""
    n = len(tab.songs)
    st = [states(tab, i, coarse=True) for i in range(n)]
    S = max(len(x) for x in st)
    X, K, C = np.zeros((n, S)), np.zeros((n, S), int), np.full((n, S), np.inf)
    for i, x in enumerate(st):
        X[i, :len(x)], K[i, :len(x)], C[i, :len(x)] = x.T
    W = np.full((n, n), np.inf)
    every = np.arange(n)
    for a in range(n):               # (a row at a time: 80 songs with wide limits would be millions of numbers at once)
        xa, sa, xb, sb = X[a][None, :, None], K[a][None, :, None], X[:, None, :], K[:, None, :]
        d = sb - sa + D0
        lean = meet(tab.gap[a][:, None, None], xa, xb, tab.cap_out[a], tab.cap_in[:, None, None])[2]
        on = tab.on[a][every[:, None, None], d] + lean
        e = np.where(np.isfinite(on), on, tab.off[a][every[:, None, None], d] + tab.fine[a][:, None, None])
        W[a] = (e + 0.5 * C[a][None, :, None] + 0.5 * C[:, None, :]).reshape(n, -1).min(1)
    np.fill_diagonal(W, 0.0)
    return W


def costs_at(tab, x, s):
    """Every song into every other with the shifts already chosen (by song)."""
    n = np.arange(len(x))
    d = s[None, :] - s[:, None] + D0
    a, b = n[:, None], n[None, :]
    on = tab.on[a, b, d] + meet(tab.gap, x[:, None], x[None, :], tab.cap_out[:, None], tab.cap_in[None, :])[2]
    W = np.where(np.isfinite(on), on, tab.off[a, b, d] + tab.fine)
    np.fill_diagonal(W, 0.0)
    return W


def ready(tab, off=()):
    """Fills in what the shifts need. off: the songs that may be joined off the beat ("all": any)."""
    n = len(tab.songs)
    may = np.ones(n, bool) if off == "all" else np.isin(tab.ids, list(off)) if n else np.zeros(0, bool)
    tab.fine = np.where(may[:, None] | may[None, :], 0.0, N.BREAK)
    tab.may = may
    # (a song that wanders is pulled straight by a line that doesn't: that comes off its limit)
    w = np.array([s["tempo"]["wander"] or 0.0 for s in tab.songs])
    tab.room = tab.cap - np.where(w > N.EVEN, w / 2, 0.0)
    if tab.limits.mode == "steady":
        tab.bpm = tab.limits.bpm or one_tempo(tab)
        tab.steady = to_steady(tab, tab.bpm) if tab.bpm else np.zeros(n)
    tab.states = [states(tab, i) for i in range(n)]
    return tab
