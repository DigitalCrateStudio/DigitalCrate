"""Several orders for the same songs, best first, each with one number for how well it fits.

    fit(joins)               0..100, or None: there is nothing to judge
    orders(feats, ...)       [dict(order, fit, words, weakest, say, ...)]: what plan.suggest gives (suggested), and other mixes

The number. Every join has a cost (score.py); FIT turns it into what is lost by it, 0 to 100, by what was said of 26 joins played to one listener: nothing
to speak of while it is Easy, a third where the first ones were disliked, most of it where a join is Rough, all but all off the beat. An order's
fit is 100 less the losses' root mean square. So a mixtape isn't marked down for being long, and one Rough join costs more than several that Work.
What it is worth: of two of those joins, one liked and one not, it put the liked one first 5 times in 6. It tells a join to stay away from; between two
good ones it knows little, and of styles that don't go together nothing. A few points between two orders mean nothing.
"""
import numpy as np

from . import numbers as N
from .order import Search
from .plan import KEEP, _answer, _keep_apart, _limits, _off, _pairs, _set_semis, _table, _walls, evaluate, suggest
from .shifts import pair_costs, solve


def lost(cost, off=False):
    """What a join takes off, 0..100."""
    x = np.interp(cost, *zip(*N.FIT))
    return np.maximum(x, N.FIT_OFF) if off else x


def fit(joins):
    if not joins:
        return None
    x = np.array([lost(j["cost"], not j["on"]) for j in joins], float)
    return int(round(100 - float(np.sqrt(np.mean(x ** 2)))))


def about(p):
    """What is said of any order, judged (plan.evaluate, plan.judge): fit, words, its weakest join, and the tempo each song plays at, [[track, bpm]]."""
    J = p["joins"]
    w = max(J, key=lambda j: (float(lost(j["cost"], not j["on"])), j["cost"]), default=None)
    return dict(fit=fit(J), words={k.split()[0].lower(): n for k, n in p["words"].items()}, tempos=[[s["track"], s["tempo"]["played"]] for s in p["songs"]],
                weakest=w and dict(a=w["a"], b=w["b"], word=w["word"], say=next((x["say"] for x in w["why"] if x["cost"] > 0), "")))


def apart_by(a, b):
    """How much of another mix one order is than the other, 0..1: the share of its joins that the other hasn't, counted half for two songs that
    are neighbors there the other way round."""
    if len(a) < 2:
        return 0.0
    A, B = list(zip(a[:-1], a[1:])), set(zip(b[:-1], b[1:]))
    return sum(0.0 if (x, y) in B else 0.5 if (y, x) in B else 1.0 for x, y in A) / len(A)


def moved(new, old):
    """The songs to take out and put elsewhere to come from one order to the other: the fewest."""
    at, best = {t: i for i, t in enumerate(old)}, []
    some = [t for t in new if t in at]
    for i, t in enumerate(some):       # (the longest run of songs that stay in the same order)
        before = max((r for r, u in zip(best, some) if at[u] < at[t]), key=len, default=[])
        best.append(before + [t])
    stay = set(max(best, key=len, default=[]))
    return [t for t in new if t not in stay]


def orders(feats, limits=None, now=(), n=6, places=None, joins=(), off=(), semis=None, apart=(), seed=0, first=None, last=None):
    """now: the order as it is (what moves, and what stays, is told from it). -> dict(orders, not_placed, asked, notes)"""
    limits, now = _limits(limits), [int(t) for t in now]
    ends = first, last
    first = suggest(feats, limits, *ends, places=places, joins=joins, off=off, seed=seed, semis=semis, apart=apart)
    notes, got = list(first["notes"]), [first]
    if n > 1 and len(first["order"]) > 2:
        got += _others(feats, first, limits, n - 1, places, joins, off, semis, apart, seed, ends)
        if len(got) < n:
            notes.append("no other order of these songs fits nearly as well" if len(got) == 1 else f"only {len(got)} orders of these songs fit about as well")
    # (best first; the one Suggest gives before others as good as makes no difference to the ear)
    got.sort(key=lambda p: -fit(p["joins"]) if p["joins"] else 0)
    if got[0] is not first and fit(first["joins"]) >= fit(got[0]["joins"]) - N.ORDERS["alike"]:
        got.remove(first)
        got.insert(0, first)
    out = [dict(order=p["order"], suggested=p is first, **about(p), same_start=bool(now and p["order"] and p["order"][0] == now[0]), same_end=bool(now and p["order"] and p["order"][-1] == now[-1]),
                moved=moved(p["order"], now)) for p in got]
    _say(out, got, now)
    return dict(orders=out, not_placed=first["not_placed"], asked=first["asked"], notes=notes)


def _others(feats, first, limits, n, places, joins, off, semis, apart, seed, ends=(None, None)):
    """Up to n more orders of the songs that are placed: found by asking again and again for the best one that isn't made of the joins there are, and
    for the best that climbs, falls, builds up or calms down. ends: the songs pinned first and last. Every pinned song goes where the first order has it."""
    O = N.ORDERS
    ids = sorted(first["order"])
    some = {t: feats[t] for t in ids}
    places = {t: first["order"].index(t) for t in [*(places or {}), *ends] if t in some}      # (as they were brought to hold together)
    tab = _table(some, ids, limits, joins, _off(some, off, []) if not places else "all")
    _keep_apart(tab, _pairs(apart, some))
    _set_semis(tab, semis)
    W, k = pair_costs(tab), len(ids)
    L = lost(W) / 100
    M = L ** 2 + 0.05 * np.minimum(W, 3) + np.maximum(0, W - 3)               # (what the fit is made of; what may not be stays as dear as it is)
    P, wall = _walls(tab, W, list(range(k)), None, None, places, [], None, some)
    M = M if wall is None else M + wall
    place = np.arange(k) / (k - 1)
    rank = lambda v: np.argsort(np.argsort(v, kind="stable"), kind="stable") / (k - 1)
    beat = np.array([s["tempo"]["bpm"] or 0 for s in first["songs"]])[np.argsort(first["order"])]
    by = [rank(beat), rank([some[t]["energy"] for t in ids])]
    leans = [w * (r[:, None] - (place if up else 1 - place)[None, :]) ** 2 for w in O["leans"] for r in by for up in (True, False)] if k > 3 else []
    used, seen, pool = np.zeros((k, k)), {tuple(first["order"])}, []
    kicks = int(np.clip(O["kicks"] * (14 / k) ** 1.5, 1, O["kicks"]))

    def use(o):
        used[o[:-1], o[1:]] += 1
        used[o[1:], o[:-1]] += 0.5
    use(np.searchsorted(ids, first["order"]))
    for turn in range(O["turns"] + len(leans)):
        Q = leans[turn - O["turns"]] if turn >= O["turns"] else None
        Q = P if Q is None else Q if P is None else P + Q
        for _, o in Search(M + O["again"] * (used if turn < O["turns"] else 0), Q).run(kicks, keep=2, seed=seed + turn):
            t = tuple(ids[i] for i in o)
            if turn < O["turns"]:
                use(np.array(o))
            if t not in seen:
                seen.add(t)
                pool.append((float(M[o[:-1], o[1:]].sum()), o))
    far, picked = {frozenset(p) for p in _pairs(apart, some)}, []
    for _, o in sorted(pool, key=lambda x: (x[0], x[1])):                      # (each another mix than all before it; twice as many as are asked for)
        t = [ids[i] for i in o]
        if any(frozenset(p) in far for p in zip(t[:-1], t[1:])) or any(t[p] != s for s, p in places.items()):
            continue
        if len(picked) < 2 * n and all(apart_by(t, q) >= O["other"] for q in (first["order"], *(q for q, _ in picked))):
            picked.append((t, o))
    judged = []
    for _, o in picked:
        _, x, s = solve(o, tab)
        judged.append(_answer(tab, o, x, s, limits, [], [], [], joins))
    judged.sort(key=lambda p: (-fit(p["joins"]), p["cost"], p["order"]))
    top = max(fit(p["joins"]) for p in (first, *judged))
    return [p for p in judged if fit(p["joins"]) >= top - O["worse"]][:n]


# ------------------------------------------------------------------ in words

def _trend(v):
    """How steadily a row of numbers goes up, -1..1."""
    v = np.array([x for x in v if x], float)
    if len(v) < 4 or np.ptp(v) == 0:
        return 0.0
    r = lambda x: np.argsort(np.argsort(x, kind="stable"), kind="stable")
    return float(np.corrcoef(r(v), np.arange(len(v)))[0, 1])


def _name(s):
    t = s["title"] or f"song {s['track']}"
    return "“" + (t if len(t) <= 32 else t[:31].rsplit(" ", 1)[0].rstrip(" ,:;-(") + "…") + "”"


def _facts(x, p, now, most):
    """What can be said of an order: [(what, sentence)]; two orders of which the same what is true are alike in it."""
    O, out = N.ORDERS, []
    t, e, w, k = [v for _, v in x["tempos"] if v], [s["energy"] for s in p["songs"]], x["words"], len(p["order"])
    a, z = (float(np.mean(v)) for v in (t[:max(1, k // 4)], t[-max(1, k // 4):])) if t else (0, 0)
    up, lift = _trend(t) if t and max(t) / min(t) > 1.05 else 0, _trend(e)
    if abs(up) >= O["trend"]:
        out.append(("climbs", f"starts slow and climbs, {a:.0f} to {z:.0f} bpm") if up > 0 else ("slows", f"starts fast and slows down, {a:.0f} to {z:.0f} bpm"))
    if abs(lift) >= O["trend"]:
        out.append(("builds", "builds up as it goes") if lift > 0 else ("calms", "calms down as it goes"))
    bad = [i for i, j in enumerate(p["joins"]) if j["word"] not in ("Easy", "Works")]
    if not bad:
        out.append(("smooth", "no rough join" if w["works"] else "every join is easy"))
    elif len(bad) == 1:
        i = bad[0]
        out.append(("one bad", f"only one join that is {p['joins'][i]['word'].lower()}, {'near the start' if i < k / 3 else 'near the end' if i >= 2 * k / 3 - 1 else 'in the middle'}"))
    if x["same_start"] or x["same_end"]:
        out.append((f"keeps {x['same_start']} {x['same_end']}", f"keeps your {'first and last' if x['same_start'] and x['same_end'] else 'first' if x['same_start'] else 'last'} song"))
    if len(now) > 1 and x["moved"] and apart_by(p["order"], now) <= 0.4:
        out.append(("close", "close to the order you have"))
    if w["easy"] and w["easy"] == most:
        out.append(("easiest", f"the most easy joins, {w['easy']} of {k - 1}"))
    return out


def _say(out, got, now):
    """Each order's sentence: two things at most, what only it has first, nothing that all of them have."""
    easy = sorted(x["words"]["easy"] for x in out)
    F = [_facts(x, p, now, easy[-1] if easy[-1:] != easy[-2:-1] else None) for x, p in zip(out, got)]
    has = lambda what: sum(any(w == what for w, _ in f) for f in F)                        # noqa: E731
    for f, x, p in zip(F, out, got):
        if now and p["order"] == list(now):
            x["say"] = "the order you have"
            continue
        tell = sorted((w for w in f if len(out) == 1 or has(w[0]) < len(out)), key=lambda w: has(w[0]))[:2]
        if p["songs"] and (not tell or has(tell[0][0]) > 1):                              # (nothing of its own: how it begins, or ends)
            alone = lambda i: sum(q["order"][i] == p["order"][i] for q in got) == 1       # noqa: E731
            tell = tell[:1] + [("name", f"begins with {_name(p['songs'][0])}" if alone(0) else f"ends with {_name(p['songs'][-1])}" if alone(-1) else
                                f"{_name(p['songs'][0])} to {_name(p['songs'][-1])}")]
        x["say"] = ", ".join(s for _, s in tell)
