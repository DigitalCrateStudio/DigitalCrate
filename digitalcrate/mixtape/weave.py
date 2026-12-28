"""A Mixtape woven from end to end: every join made of the songs' parts and as long as both have room for, each close on the one before, so
that nearly all of it is made of two songs at once. No song is heard whole.

    weave(feats, order, limits, semis, joins, keep)  ->  (joins, left)
        joins   [{a, b, out, into, bars, blend: stems}], to be judged like any you shape by hand: whose part is heard when is the best of ways.py
        left    [{a, b, say}]: the pairs that can't be woven, and why. They stay as they are: as suggested, or as in the joins given
        keep    [(a, b)]: joins among those given that stay as they are too, and are in neither list

Where each join lies is decided for the whole run at once: a song's way in and its way out share its bars.
"""
import numpy as np

from . import numbers as N, parts
from .plan import _count, _ends, _leaves, _limits, _table, judge
from .score import DS, thin_cost

AFTER = 8              # bars past a join that are looked at too
BEST = 3               # places kept at every bar of either song


def weave(feats, order, limits=None, semis=None, joins=(), keep=()):
    plain = judge(feats, order, limits, (), semis)
    can = [j["on"] and "stems" not in j["cant"] for j in plain["joins"]]
    keep = {(int(a), int(b)) for a, b in keep} & {(int(j["a"]), int(j["b"])) for j in joins}
    left = [dict(a=j["a"], b=j["b"], say=j["cant"].get("stems") or "their beats would have to meet for it") for j, ok in zip(plain["joins"], can) if not ok and (j["a"], j["b"]) not in keep]
    can = [ok and (j["a"], j["b"]) not in keep for j, ok in zip(plain["joins"], can)]
    stay = [j for j in joins if (int(j["a"]), int(j["b"])) in keep | {(x["a"], x["b"]) for x in left}]
    plain = judge(feats, order, limits, stay, semis) if stay else plain
    tab = _table(feats, order, _limits(limits), near=list(zip(order[:-1], order[1:]))) if any(can) else None
    up, made, n = {s["track"]: s["semis"] for s in plain["songs"]}, [], 0
    while n < len(can):
        if not can[n]:
            n += 1
            continue
        z = n
        while z < len(can) and can[z]:
            z += 1
        # (the joins either side of the run stay as they are, and keep their bars)
        low = _ends(plain["joins"][n - 1]) if n else None
        high = _leaves(feats, plain["joins"][z]) if z < len(can) else None
        got, short = _run(feats, tab, plain["joins"][n:z], n, up, low, high)
        made += got
        left += short
        n = z
    return made, left


def _run(feats, tab, js, first, up, low, high):
    """The joins js, one after the other (first: the place of the first song in tab) -> (joins, left)"""
    pairs = [_places(feats, tab, j, first + n, up) for n, j in enumerate(js)]
    if low is None:                                            # (the first song is by itself for a moment, where it can be)
        pairs[0] = [p for p in pairs[0] if p["out"] >= N.PHRASE] or pairs[0]
    else:
        pairs[0] = [p for p in pairs[0] if p["out"] >= low + N.STAY]
    if high is not None:
        pairs[-1] = [p for p in pairs[-1] if p["to"] <= high - N.STAY]
    W, out, left, best, back = N.WEAVE, [], [], None, []

    def close():
        """The best way through the pairs so far."""
        if best is None or not len(best):
            return
        i = int(np.argmin(best))
        for ps, way in reversed(back):
            out.append({k: ps[i][k] for k in ("a", "b", "out", "into", "bars")} | dict(blend="stems"))
            i = int(way[i]) if way is not None else i
    for n, ps in enumerate(pairs):
        cost, way = np.array([p["cost"] for p in ps]), None
        start = np.array([p["out"] for p in ps])
        if best is None:
            cost = cost + W["alone"] * np.maximum(0, start - (low or 0) - W["first"]) if len(ps) else cost
        elif len(ps):
            alone = start[:, None] - np.array([p["to"] for p in back[-1][0]])[None]
            through = np.where(alone < N.STAY, np.inf, best[None] + W["alone"] * np.maximum(0, alone - W["free"]))
            way = through.argmin(1)
            cost = cost + through.min(1)
        if not len(ps) or not np.isfinite(cost).any():        # (no room for another: this one stays as suggested, and a new run starts after it)
            left.append(dict(a=js[n]["a"], b=js[n]["b"], say="there are too few bars left for it"))
            close()
            best, back = None, []
            continue
        best = cost
        back.append((ps, way))
    close()
    return sorted(out, key=lambda j: [x["a"] for x in js].index(j["a"])), left


def _places(feats, tab, j, i, up):
    """The places the join j (tab's song i into the next) can be woven at: [dict(a, b, out, into, bars, to: the new song's bar it is over at, cost)]. Every
    one is looked at; what takes longer to work out (chords that rub, holes, a beat that stumbles) only for the few best at every bar of either song."""
    A, B, W, k = feats[j["a"]], feats[j["b"]], N.WEAVE, float(j["count"])
    na, nb, ds = _count(A), _count(B), int(up[j["b"]] - up[j["a"]]) - int(DS[0])
    lines = lambda f, n: [b for b in range(n) if (b - f["phase"]) % N.PHRASE == 0] if n > N.PHRASE else [0][:max(0, n)]
    out = []
    for L, dear in W["lengths"].items():
        lb = int(round(L / k))
        if L < 32 and min(na, nb * k) >= 2 * 32 + 2 * N.PHRASE:                   # (a longer one fits on both sides of either)
            continue
        olds = [(o, _heard(A, [o + x for x in range(L + AFTER)])) for o in lines(A, na - L + 1)]
        news = [(r, _heard(B, [r + int(x / k) for x in range(L + AFTER)])) for r in lines(B, nb - lb + 1)]
        if not olds or not news:
            continue
        got = []
        for o, old in olds:
            for r, new in news:
                sung = (old["sung"], new["sung"]) if old["voice"] and new["voice"] else None
                hand = parts.lines(None, L, voices=sung)
                got.append((dear + W["skip"] * r / nb + _cost(old, new, hand, L), o, r, hand, old, new, sung))
        rough = np.array([g[0] for g in got]).reshape(len(olds), len(news))
        best = (rough.argsort(1).argsort(1) < BEST) | (rough.argsort(0).argsort(0) < BEST)
        for (c, o, r, hand, old, new, sung), ok in zip(got, best.ravel()):
            if ok:
                p = dict(out=o, into=r, bars=L, bars_b=lb, loop=None, hand=hand)
                clash, rubs = tab.clashes(i, i + 1, ds, p, k)
                if clash:                                      # (the music is out of both: best where somebody sings over the drums and the bass)
                    p["hand"], c, rubs = parts.lines(None, L, True, sung), c - _cost(old, new, hand, L), 0.0
                    x, y = (int(b) for b in p["hand"].get("bare", (0, 0)))
                    line = int(parts.at(p["hand"]["voice"]))
                    alone = np.where(np.arange(L) < line, old["sung"][:L], new["sung"][:L])[x:y] if sung else np.ones(y - x)
                    c += _cost(old, new, p["hand"], L) + W["bare"][0] + W["bare"][1] * (y - x) + W["bare"][2] * int((alone < 0.1).sum())
                dip = None if clash else tab._dip(i, i + 1, p, k)
                c += W["rub"] * rubs + (float(thin_cost(dip["level"], dip["high"])) if dip else 0.0) + tab._flows(i, i + 1, p, k, "stems")[0]
                out.append(dict(a=j["a"], b=j["b"], out=o, into=r, bars=L, to=r + lb, cost=c))
    return out


def _heard(f, bars):
    """What a song has in these bars: drums, bass, sung (0 past its end); voice: is that known?"""
    R, n = f["rows"], _count(f)
    at = lambda key, usual: np.array([R[key][b] if b < n and b < len(R[key]) else 0.0 for b in bars], float) if R and R.get(key) is not None else np.full(len(bars), usual)
    return dict(drums=at("drums", 1.0), bass=at("deep", 1.0), sung=at("voice", 0.0), voice=bool(R and R.get("voice") is not None))


def _cost(old, new, hand, L):
    W, x = N.WEAVE, np.arange(L + AFTER)
    line = {part: int(parts.at(hand[part])) for part in ("voice", "bass", "drums")}
    got = {key: np.where(x < line[part], old[key], new[key]) for key, part in (("drums", "drums"), ("bass", "bass"), ("sung", "voice"))}
    v, b = line["voice"], slice(line["bass"], line["bass"] + 4)
    cut = lambda s: min(s[v - 1], s[v]) if 0 < v < len(s) else 0.0
    c = W["drums"] * float(np.mean(got["drums"] < 0.25)) + W["bass"] * float(np.mean(got["bass"] < 0.25))
    c += W["land"] * (1 - float(np.clip(min(new["drums"][b].mean(), new["bass"][b].mean()), 0, 1)))
    if old["voice"] and new["voice"]:
        c += W["voice"] * float(np.mean(got["sung"] < 0.1)) + W["cut"] * float(cut(old["sung"]) + cut(new["sung"])) + W["kept_out"] * float(new["sung"][:v].mean())
    return c
