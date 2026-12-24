"""The Mixtape engine's answers, as plain dicts ready for JSON (their shape: __init__.py). Everything here works on
features already read (features.features) and touches no file.

    suggest(feats, ...)                  an order, every join and shift in it, and what is left out and why
    evaluate(feats, order, ...)          the same for an order you made: nothing is moved or left out
    groups(feats, ...)                   which songs run together, and which fit nowhere
    bridges(feats, a, b, pool, ...)      songs that make two good joins out of a bad one
    swaps(feats, order, place, pool, ..) songs that could take this one's place
    after(feats, a, pool, ...)           the best next songs

The same input always gives the same answer, whatever order the songs come in: they are sorted by id before anything is
compared, and the search's chances come from the seed.
"""
import numpy as np

from . import numbers as N
from .order import FULL, Search, shape_costs, walls
from .score import SHAPES, Limits, Table, needs, pct, size
from .shifts import costs_at, how, pair_costs, ready, solve


def _limits(x):
    return x if isinstance(x, Limits) else Limits(**{k: v for k, v in (x or {}).items() if k in Limits.__dataclass_fields__})


def _table(feats, ids, limits, joins=(), off=(), shape=None, near=None):
    """near: [(a, b), ...]: only these joins are asked about (None: any)."""
    at = {t: i for i, t in enumerate(ids)}
    tab = ready(Table([feats[t] for t in ids], limits, joins, None if near is None else [(at[a], at[b]) for a, b in near]), off)
    if shape == "flat":               # (steps in energy count three times: once is in already)
        tab.on, tab.off = tab.on + 2 * tab.energy[..., None], tab.off + 2 * tab.energy[..., None]
    return tab


def _best(tab, idx, P=None, W=None, kicks=N.KICKS, start=None, seed=0, wall=None):
    """The best order of these songs (idx: places in tab) with their shifts decided together -> (cost, order, x, s).
    The search adds up pairs, where every song may shift to suit each neighbor by itself; the real cost of the few best
    orders is then worked out (shifts.solve), and the search goes on from there with the shifts that were chosen."""
    idx = list(idx)
    sub = np.ix_(idx, idx)
    walled = lambda M: M if wall is None else M + wall
    pc = lambda o: 0.0 if P is None else float(P[o, np.arange(len(o))].sum())

    def real(o):
        c, x, s = solve([idx[i] for i in o], tab)
        return c + pc(o) + (0.0 if wall is None else float(wall[o[:-1], o[1:]].sum())), o, x, s
    found = Search(walled(W[sub]), P).run(kicks, start, seed=seed)
    best = min((real(o) for _, o in found), key=lambda r: r[0])
    for k in range(3):
        n = len(tab.songs)
        x, s = np.zeros(n), np.zeros(n, int)
        x[[idx[i] for i in best[1]]], s[[idx[i] for i in best[1]]] = best[2], best[3]
        again = Search(walled(costs_at(tab, x, s)[sub]), P).run(4, best[1], keep=3, seed=seed + k + 1)
        got = min((real(o) for _, o in again), key=lambda r: r[0])
        if got[0] >= best[0] - 1e-6:
            break
        best = got
    return best[0], [idx[i] for i in best[1]], best[2], best[3]


def _meets(tab):
    """[from, to]: whether the limits let the two be joined on the beat."""
    ok = tab.matches & (np.abs(tab.gap) <= tab.cap_out[:, None] + tab.cap_in[None, :]) & (tab.cap_out[:, None] + tab.cap_in[None, :] >= 0)
    if tab.limits.mode == "steady":
        fits = np.abs(tab.steady) <= tab.room
        ok = ok & fits[:, None] & fits[None, :]
    np.fill_diagonal(ok, False)
    return ok


def _off(feats, off, notes):
    """The songs that may be joined off the beat: those you allowed, and where most of the songs have no beat, all of
    those (then that is what the Mixtape is made of, and leaving them out would leave nothing)."""
    if off == "all":
        return "all"
    off = {int(t) for t in off or ()}
    free = [t for t, f in feats.items() if f["tempo"]["grid"] == "none"]
    if free and 2 * len(free) >= len(feats):
        if set(free) - off:
            notes.append("most of these songs have no steady beat, so they are faded from one into the next")
        off |= set(free)
    return off


def suggest(feats, limits=None, first=None, last=None, places=None, locks=(), joins=(), off=(), shape=None, seed=0, everything=False, semis=None):
    """An order. first, last: track ids pinned there; places: {track id: place from 0}; locks: [[a, b], ...], a straight
    into b; joins: the ones you shaped (kept where those two songs still meet); off: songs that may be joined off the beat,
    or "all"; shape: rise, fall, arc, flat; everything: place every song, off the beat where nothing else works; semis: {track id:
    semitones} you set yourself."""
    limits, notes = _limits(limits), []
    if shape not in (None, *SHAPES):
        raise ValueError(f"no such energy shape: {shape}")
    feats = {int(t): feats[t] for t in sorted(feats, key=int)}
    ids = list(feats)
    if not ids:
        return _answer(None, [], [], [], limits, [], [], notes, joins)
    first, last = (None if t is None else int(t) for t in (first, last))
    places = {int(t): int(p) for t, p in (places or {}).items()}
    locks = [(int(a), int(b)) for a, b in locks]
    unknown = {t for t in [first, last, *places, *(t for ab in locks for t in ab)] if t is not None} - set(ids)
    if unknown:
        raise ValueError(f"pinned or locked, but not among the songs: {sorted(unknown)}")
    off = "all" if everything else _off(feats, off, notes)
    tab = _table(feats, ids, limits, joins, off, shape)
    _set_semis(tab, semis)
    must = {tab.at[t] for t in [first, last, *places, *(t for ab in locks for t in ab)] if t is not None}
    W = pair_costs(tab)
    ok = _meets(tab) | (tab.may[:, None] | tab.may[None, :])
    np.fill_diagonal(ok, False)

    kept, run = list(range(len(ids))), None
    if off != "all":
        kept, run = _runs_together(tab, W, ok, must, first, last, locks, seed)
    if places and max(places.values()) >= len(kept):
        notes.append("fewer songs fit than the place one was pinned to, so it is as near to it as it can be")
    build = lambda without=None: _walls(tab, W, kept, first, last, places, locks, shape, feats, without)
    P, wall = build()
    cost, order, x, s = _best(tab, kept, P, W, seed=seed, wall=wall, start=[kept.index(i) for i in run] if run and len(run) > FULL else None)
    # anything left that goes between two neighbors after all
    left = [i for i in range(len(ids)) if i not in kept]
    for i in list(left):
        for p in sorted(range(len(order) + 1), key=lambda p: _detour(W, order, p, i)):
            if (p == 0 or ok[order[p - 1], i]) and (p == len(order) or ok[i, order[p]]) and not _guarded(tab, order, p, first, last, places, locks):
                order = order[:p] + [i] + order[p:]
                left.remove(i)
                kept = sorted(order)
                break
    if len(order) != len(x):
        P, wall = build()
        cost, order, x, s = _best(tab, kept, P, W, start=[kept.index(i) for i in order], seed=seed, wall=wall, kicks=N.KICKS // 2)
    asked = _asked(tab, W, kept, order, cost, build, first, last, places, locks, seed)
    return _answer(tab, order, x, s, limits, [_kept_out(tab, i, order, ok) for i in left], asked, notes, joins)


def _runs_together(tab, W, ok, must, first, last, locks, seed):
    """The songs to place: the longest run in which every join is on the beat (or allowed off it), and what you pinned
    -> (sorted, as they run)"""
    n = len(W)
    some = [i for i in range(n) if ok[i].any() or ok[:, i].any() or i in must]
    if not some:
        return ([0], [0]) if not must else (sorted(must), sorted(must))
    best = []
    parts, seen = [], set()
    near = ok | ok.T
    for i in some:                    # (songs no chain of joins can link are searched apart)
        if i in seen:
            continue
        part, todo = [], [i]
        seen.add(i)
        while todo:
            a = todo.pop()
            part.append(a)
            for b in np.flatnonzero(near[a]):
                if int(b) not in seen:
                    seen.add(int(b))
                    todo.append(int(b))
        parts.append(sorted(part))
    for part in parts:
        if len(part) < len(best):
            continue
        sub, runs = np.ix_(part, part), W[np.ix_(part, part)]
        o, long_ = None, len(part) > FULL
        for M, kicks in ((runs, 0.5), (np.where(ok[sub], 0.2 * np.minimum(runs, 2), 1.0), 1.5)):      # (the second counts little but the breaks)
            # (a long list goes on from the first, and spends its time on the second, which says how many songs there will be)
            o = Search(M).run(int(kicks * N.KICKS) if long_ else N.KICKS, o if long_ else None, seed=seed)[0][1]
            run = [part[o[0]]]
            for a, b in zip(o[:-1], o[1:]):
                if not ok[part[a], part[b]]:
                    best = max(best, run, key=len)
                    run = []
                run.append(part[b])
            best = max(best, run, key=len)
    return sorted(set(best) | must), best + sorted(must - set(best))


def _walls(tab, W, kept, first, last, places, locks, shape, feats, without=None):
    """(P, wall) for these songs: pins and shape by place, locks by pair. without: one ("lock", a, b) or ("pin", t) let go."""
    n = len(kept)
    at = {tab.ids[i]: k for k, i in enumerate(kept)}
    pl = {}
    for t, p in sorted(places.items(), key=lambda kv: (kv[1], kv[0])):       # (songs left out before it: it moves up)
        p = min(p, n - 1)
        while p in pl.values() and p > 0:
            p -= 1
        pl[t] = p
    f, l, lk = first, last, list(locks)
    if without:
        if without[0] == "lock":
            lk.remove(without[1:])
        else:
            t = without[1]
            pl.pop(t, None)
            f, l = (None if f == t else f), (None if l == t else l)
    M, P = walls(n, at, np.zeros((n, n)), f, l, pl, lk)
    Q = shape_costs(shape, np.array([feats[tab.ids[i]]["energy"] for i in kept]))
    P = Q if P is None else P if Q is None else P + Q
    return P, (M if lk else None)


def _detour(W, order, p, i):
    a, b = order[p - 1] if p else None, order[p] if p < len(order) else None
    return (W[a, i] if a is not None else 0) + (W[i, b] if b is not None else 0) - (W[a, b] if a is not None and b is not None else 0)


def _guarded(tab, order, p, first, last, places, locks):
    """Whether something you decided keeps a song from going in at place p."""
    a, b = tab.ids[order[p - 1]] if p else None, tab.ids[order[p]] if p < len(order) else None
    return (b is not None and b == first) or (a is not None and a == last) or (a, b) in locks or any(
        tab.ids[i] in places for i in order[p:])


def _asked(tab, W, kept, order, cost, build, first, last, places, locks, seed):
    """What each pin and lock costs: how much better the joins could be without it, most first."""
    all_ = [("lock", a, b) for a, b in locks] + [("pin", t) for t in dict.fromkeys(t for t in [first, last, *places] if t is not None)]
    P, wall = build()
    now, out = _joins_cost(tab, W, kept, order), []
    for w in all_[:12]:
        P, wall = build(w)
        o = _best(tab, kept, P, W, kicks=6, start=[kept.index(i) for i in order], seed=seed, wall=wall)[1]
        c = now - _joins_cost(tab, W, kept, o)
        out.append(dict(what=w[0], **(dict(a=w[1], b=w[2]) if w[0] == "lock" else dict(track=w[1])), cost=round(max(0.0, c), 3),
                        size=size(c, N.ASKED)))
    return sorted(out, key=lambda r: -r["cost"])


def _joins_cost(tab, W, kept, order):
    return solve(order, tab)[0]


def _kept_out(tab, i, order, ok):
    """The one fact that keeps a song out, and what would let it in."""
    f, t = tab.songs[i], tab.ids[i]
    if not tab.beat[i]:
        return dict(track=t, fact="beat", say="no steady beat found", needs=None, limit=None, nearest=None, can=["off", "bpm", "leave"])
    same = [j for j in order if tab.matches[i, j] or tab.matches[j, i]]
    if not same:
        beats = any(tab.beat[j] for j in order)
        return dict(track=t, fact="meter" if beats else "beat", nearest=None, needs=None, limit=None, can=["off", "leave"],
                    say=f"counts {f['tempo']['meter']} beats to a bar, and the others don't" if beats else "the others have no steady beat")
    if tab.limits.mode == "steady":
        x, cap = abs(float(tab.steady[i])) + float(tab.cap[i] - tab.room[i]), float(tab.cap[i])
        if x > cap:
            return dict(track=t, fact="tempo", nearest=None, needs=round(pct(x), 1), limit=round(pct(cap), 1), can=["allow", "off", "leave"],
                        say=f"needs {pct(x):.1f}% to play at {tab.bpm:.1f}, the limit is {pct(cap):.0f}%")
    gaps = [(min(abs(float(tab.gap[i, j])) if tab.matches[i, j] else 1e9, abs(float(tab.gap[j, i])) if tab.matches[j, i] else 1e9), j) for j in same]
    g, j = min(gaps)
    say = needs(g, float(tab.cap[i]), float(tab.cap[j]), None if ok[i].any() or ok[:, i].any() else float(max(
        tab.cap_out[i] + tab.cap_in[j], tab.cap_out[j] + tab.cap_in[i])))
    if say is None:
        near = [tab.ids[k] for k in same if ok[i, k] or ok[k, i]]
        return dict(track=t, fact="place", nearest=tab.ids[j], needs=None, limit=None, can=["bridge", "off", "leave"],
                    say=f"goes with only {len(near)} of the songs placed, and not between any two of them")
    a, b = tab.songs[i]["tempo"]["bpm"], tab.songs[j]["tempo"]["bpm"]
    both = min(tab.cap[i], tab.cap[j]) > 0.01
    return dict(track=t, fact="tempo", nearest=tab.ids[j], needs=round(pct(g / 2 if both else g), 1), limit=round(pct(float(tab.cap[i])), 1),
                can=["allow", "bridge", "off", "leave"], say=f"{a:.0f}, and the nearest song is {b:.0f}: {say}")


# ------------------------------------------------------------------ an order as given

def evaluate(feats, order, limits=None, joins=(), semis=None, shape=None):
    """Your order as it is: every join, with the shifts chosen for it. semis: {track id: semitones} you set yourself."""
    limits = _limits(limits)
    order = [int(t) for t in order]
    feats = {int(t): f for t, f in feats.items()}
    if len(set(order)) != len(order):
        raise ValueError("a song is in the order twice")
    missing = [t for t in order if t not in feats]
    if missing:
        raise ValueError(f"not read: {missing}")
    if not order:
        return _answer(None, [], [], [], limits, [], [], [], joins)
    ids = sorted(order)
    tab = _table(feats, ids, limits, joins, "all", shape, list(zip(order[:-1], order[1:])))
    _set_semis(tab, semis)
    at = [tab.at[t] for t in order]
    _, x, s = solve(at, tab)
    return _answer(tab, at, x, s, limits, [], [], [], joins)


def left_out(feats, order, aside, limits=None, joins=(), semis=None):
    """What keeps each song aside out of this order, as suggest() says it (not_placed). A song that would go in after all has no entry."""
    order, aside = [int(t) for t in order], [int(t) for t in aside]
    if not order or not aside:
        return []
    some = {t: feats[t] for t in sorted(order + aside)}
    tab = _table(some, list(some), _limits(limits), joins, _off(some, (), []), near=[(int(j["a"]), int(j["b"])) for j in joins if int(j["a"]) in some and int(j["b"]) in some])
    _set_semis(tab, semis)
    ok, at = _meets(tab) | (tab.may[:, None] | tab.may[None, :]), [tab.at[t] for t in order]
    np.fill_diagonal(ok, False)
    goes = lambda i: any((not p or ok[at[p - 1], i]) and (p == len(at) or ok[i, at[p]]) for p in range(len(at) + 1))
    return [_kept_out(tab, i, at, ok) for i in map(tab.at.get, aside) if not goes(i)]


def _set_semis(tab, semis):
    """Key shifts you set yourself: the only one that song may have (never more than KEY_MOST)."""
    for t, v in (semis or {}).items():
        if int(t) in tab.at and v is not None:
            i, v = tab.at[int(t)], int(np.clip(int(v), -N.KEY_MOST, N.KEY_MOST))
            had = tab.states[i]
            keep = had[had[:, 1] == v]
            tab.states[i] = keep if len(keep) else np.array([[had[0, 0], v, N.SEMIS[abs(v)]]])


# ------------------------------------------------------------------ the answer

def _answer(tab, order, x, s, limits, not_placed, asked, notes, shaped):
    want = {(int(j["a"]), int(j["b"])): j for j in shaped or ()}
    songs, joins = [], []
    for p, i in enumerate(order):
        f, xi, si = tab.songs[i], float(x[p]), int(s[p])
        engine, say = how(xi, si)
        k, t = f["key"], f["tempo"]
        songs.append(dict(track=tab.ids[i], artist=f["artist"], title=f["title"], duration=f["duration"], semis=si, change=round(pct(xi), 2),
                          how=engine, say=say, limit=dict(tempo=round(limits.of(tab.ids[i])[0], 2), key=limits.of(tab.ids[i])[1]),
                          tempo=dict(bpm=t["bpm"], first=t["first"], last=t["last"], also=t["also"], grid=t["grid"], meter=t["meter"], trust=t["trust"],
                                     played=t["bpm"] and round(t["bpm"] * float(np.exp(xi / 100)), 2)),
                          key=dict(start=_k(k["start"], si), end=_k(k["end"], si), start_was=_k(k["start"], 0), end_was=_k(k["end"], 0),
                                   unsure=not k["start"] or not k["end"] or min(k["start"]["sure"], k["end"]["sure"]) < N.UNCLEAR),
                          energy=f["energy"], loudness=f["loudness"], fixed=f["fixed"]))
        if p + 1 < len(order):
            b = order[p + 1]
            joins.append(tab.join(i, b, xi, float(x[p + 1]), si, int(s[p + 1]), want.get((tab.ids[i], tab.ids[b]))))
    even_out(songs)
    return dict(v=1, limits=limits.json(), bpm=getattr(tab, "bpm", None) if tab else None, order=[g["track"] for g in songs], songs=songs,
                joins=joins, not_placed=sorted(not_placed, key=lambda r: r["track"]), asked=asked, notes=notes,
                cost=round(sum(j["cost"] for j in joins), 3), words={w: sum(j["word"] == w for j in joins) for w in ("Easy", "Works", "Rough", N.OFF)})


def even_out(songs):
    """Each song's gain (dB), into the answer's songs: turned down to the quietest within reason, never up."""
    level = min((g["loudness"] for g in songs), default=0.0)
    level = max(level, float(np.median([g["loudness"] for g in songs])) - 6) if songs else 0.0
    for g in songs:
        g["gain"] = round(min(0.0, level - g["loudness"]), 1)


def _k(key, s):
    from .score import moved
    k = moved(key, s)
    return k and dict(name=k["name"], camelot=k["camelot"], sure=k["sure"])


# ------------------------------------------------------------------ what goes with what

def groups(feats, limits=None, seed=0):
    """-> dict(groups=[dict(songs=[ids, in an order that works], tempo=[low, high], say)], alone=[dict(track, say, nearest)])
    A group is songs that can be played straight through with no join worse than Works. Not merely "each goes with one other":
    there is an order for it, and it is the one given."""
    limits, out, alone = _limits(limits), [], []
    # (songs with a beat and songs without are looked at apart: anything can be faded over a song without one, so it would
    # hold songs together that don't go together at all)
    for beat in (True, False):
        some = {int(t): feats[t] for t in sorted(feats, key=int) if (feats[t]["tempo"]["grid"] != "none") == beat}
        if not some:
            continue
        tab = _table(some, list(some), limits, (), () if beat else "all")
        W = pair_costs(tab)
        # (past the line it no longer matters how bad: the fewest breaks, not the mildest)
        o = Search(np.where(W <= N.GROUP, 0.25 * W, 1.5 + 0.02 * np.minimum(W, 10))).run(seed=seed)[0][1]
        runs = [[o[0]]]
        for a, b in zip(o[:-1], o[1:]):
            if W[a, b] <= N.GROUP:
                runs[-1].append(b)
            else:
                runs.append([b])
        for r in runs:
            if len(r) == 1:
                alone.append(dict(track=tab.ids[r[0]], **_alone(tab, W, r[0], [j for j in range(len(W)) if j != r[0]])))
                continue
            t = [tab.songs[r[0]]["tempo"]["bpm"]] if beat else []
            for i in r[1:] if beat else []:          # (as counted next to the first: 72 among songs at 140 is 144)
                v = tab.songs[i]["tempo"]["bpm"]
                t.append(v * min((1.0, 2.0, 0.5), key=lambda k: abs(np.log(v * k / t[0]))))
            t = sorted(round(v) for v in t)
            out.append(dict(songs=[tab.ids[i] for i in r], tempo=[t[0], t[-1]] if t else None, say=f"{len(r)} songs that run together" + (
                ", none with a steady beat" if not t else f", all at {t[0]}" if t[0] == t[-1] else f", {t[0]} to {t[-1]}")))
    return dict(groups=sorted(out, key=lambda g: -len(g["songs"])), alone=sorted(alone, key=lambda r: r["track"]))


def _alone(tab, W, i, others):
    """Why a song is in no group: what is wrong with its best join."""
    if not others:
        return dict(nearest=None, say="there is nothing to go with it")
    c, a, b = min([(float(W[i, j]), i, j) for j in others] + [(float(W[j, i]), j, i) for j in others])
    near = tab.ids[b if a == i else a]
    ok = _meets(tab)
    if not (ok[i].any() or ok[:, i].any()):
        return dict(nearest=near, say=_kept_out(tab, i, others, ok)["say"])
    if c <= N.GROUP:
        return dict(nearest=near, say="goes with some of these songs, but they are better placed with each other")
    j = tab.join(a, b)
    return dict(nearest=near, say=f"even its best join has a flaw: {j['why'][0]['say']}")


def _middle(feats, a, b, pool, limits, semis, top, off):
    """Every song of the pool between a and b (either may be None), best first."""
    limits, out = _limits(limits), []
    feats = {int(t): f for t, f in feats.items()}
    ends = [t for t in (a, b) if t is not None]
    pool = sorted({int(t) for t in pool} - set(ends))
    pool = [t for t in pool if t in feats]
    for k in range(0, len(pool), 40):                                  # (a table of a thousand songs squared would be gigabytes)
        ids = ends + pool[k:k + 40]
        new = ids[len(ends):]
        tab = _table(feats, ids, limits, (), "all", near=[(a, t) for t in new if a is not None] + [(t, b) for t in new if b is not None])
        _set_semis(tab, semis)
        for t in ids[len(ends):]:
            o = [tab.at[v] for v in (a, t, b) if v is not None]
            cost, x, s = solve(o, tab)
            js = [tab.join(o[n], o[n + 1], float(x[n]), float(x[n + 1]), int(s[n]), int(s[n + 1])) for n in range(len(o) - 1)]
            if any(not j["on"] for j in js) and not off:
                continue
            worst = max(j["cost"] for j in js)
            p = 1 if a is not None else 0
            out.append(((not all(j["on"] for j in js), round(worst + 0.25 * cost, 4), t), dict(
                track=t, semis=int(s[p]), change=round(pct(float(x[p])), 2), word=max((j["word"] for j in js), key=("Easy", "Works", "Rough", N.OFF).index),
                cost=round(cost, 3), joins=js)))
    return [r for _, r in sorted(out, key=lambda r: r[0])[:top]]


def bridges(feats, a, b, pool, limits=None, semis=None, top=8):
    """Songs that go between a and b with two better joins than the one there is. semis: the key shifts a and b have already.
    -> dict(now: the join as it is, bridges: [dict(track, word, joins, semis, ...)], say: None, or why there is none)"""
    a, b = int(a), int(b)
    now = evaluate({a: feats[a], b: feats[b]}, [a, b], limits, semis=semis)["joins"][0]
    got = [r for r in _middle(feats, a, b, pool, limits, semis, 10 ** 6, False) if r["word"] != "Rough" and max(j["cost"] for j in r["joins"]) < now["cost"] - 0.05]
    return dict(now=now, bridges=got[:top], say=None if got else "none of the songs read so far makes this easier")


def swaps(feats, order, place, pool, limits=None, semis=None, top=8):
    """Songs that could take the place of order[place], best first, between the neighbors it has now."""
    order = [int(t) for t in order]
    a, b = order[place - 1] if place else None, order[place + 1] if place + 1 < len(order) else None
    return _middle(feats, a, b, set(int(t) for t in pool) - set(order), limits, semis, top, False) if a is not None or b is not None else []


def after(feats, a, pool, limits=None, semis=None, top=10 ** 6):
    """Every song of the pool as the next one after a, best first (Easy, Works, Rough, then off the beat)."""
    return _middle(feats, int(a), None, pool, limits, semis, top, True)
