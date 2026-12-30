"""Whose voice, music, bass and drums are heard together while one song goes into the next: every way to share them out, best first.

    ways(songs, rub, bars, clash, also)  ->  [dict(who, at, cost)]
        who     four letters, in the order of parts.PARTS: A from the old song, B from the new one, - (the music only) from neither
        at      {part: the bar of the overlap it changes on}
        songs   (old, new): {part: how much of it there is in each bar of the overlap, and in AFTER more}
        rub     how badly their chords rub in each of those bars, 0..1
        clash   they do so for long: then there are ways without any music in the middle, too
        also    one to be among them whatever speaks against it: the one you chose
    lines(who, at, bars, yours)  ->  what parts.py makes the sound of: {of, part: [the old one leaves from, to, the new one comes from, to]}
    one(songs, bars, clash)      ->  what lines() gives, for the other choice: one part at a time (ONE, in the place of who), spread over all of the overlap in
                                     ORDER; or why the two songs can't have it, in words
    named(who)                   ->  is it one of them? now(join): a join as it was saved before there were these, as one of them

They all have the same middle, from 3/8 to 5/8 of the overlap, where each is heard as its letters say, so that one can be held against another. What
comes from the new song has changed hands before it, what stays with the old one does so after it. A voice, a bass and a kit change on a line; the
music crosses. The lines are those that cost the least (numbers.WAYS, and what a bar without drums or a cut voice counts in numbers.WEAVE).
"""
import itertools

import numpy as np

from . import numbers as N
from .parts import PARTS, moved

AFTER = 4              # bars past the overlap that are looked at too
WAS = dict(weave="ABAB", vocal="BAAA", acapella="ABBB", stems="ABAB")      # the kinds there were before, by what was heard in their middle


ONE, ORDER = "one", ("drums", "bass", "music", "voice")


def named(who):
    return isinstance(who, str) and len(who) == 4 and set(who) <= set("AB-") and "-" not in who[0] + who[2:] and {"A", "B"} <= set(who)


def now(j):
    """A join with one of the old kinds' names, parts left out or a take of them -> the same as one of these (else as it is)."""
    if j.get("blend") not in WAS or j["blend"] == "stems" and not j.get("mute") and not j.get("take") or j.get("who") == ONE:
        return j
    mute, out = j.get("mute") if isinstance(j.get("mute"), list) else [], {k: v for k, v in j.items() if k not in ("mute", "take")}
    if (mute or j["blend"] != "stems") and not named(j.get("who")):
        gone = [{x for x in "ab" if f"{x} {part}" in mute} for part in PARTS]
        who = "".join(x if not g else "B" if g == {"a"} else "A" if g == {"b"} else "-" if part == "music" else x for part, x, g in zip(PARTS, WAS[j["blend"]], gone))
        if named(who):
            out["who"] = who
    return dict(out, blend="stems")


def middle(bars):
    return 3 * bars // 8, bars - 3 * bars // 8


def _lines_of(bars):
    """The bars a part can change on -> (step, before the middle, after it)."""
    g, (a, z) = 8 if bars >= 64 else 4 if bars >= 16 else 2 if bars >= 8 else 1, middle(bars)
    return g, list(range(g, a + 1, g)) or [a], list(range(-(-z // g) * g, bars - g + 1, g)) or [bars - a]


def ways(songs, rub, bars, clash=False, also=None):
    old, new = songs
    # (a part that only one of them has is no choice)
    there = {p: [float(s[p][:bars].mean()) for s in songs] for p in PARTS}
    both = {p for p in PARTS if min(there[p]) > N.WAYS["there"]}
    only = {p: "AB"[there[p][1] > there[p][0]] for p in PARTS if p not in both}
    every = ["".join(w) for w in itertools.product("AB", "AB-" if clash and bars >= 4 else "AB", "AB", "AB")]
    some = [w for w in every if named(w) and all(x in ("-", only.get(p, x)) for p, x in zip(PARTS, w))] or [w for w in every if named(w)]
    if also and also not in some:
        some.append(also)
    return sorted((_best(w, old, new, rub, bars, both) for w in some), key=lambda x: x["cost"])


def _best(who, old, new, rub, n, both):
    """One of them on the lines that cost the least."""
    W, V, t, (g, early, late), (m0, m1) = N.WEAVE, N.WAYS, np.arange(n + AFTER), _lines_of(n), middle(n)
    cut = lambda b: sum(min(s["voice"][b - 1], s["voice"][b]) if 0 < b < n else 0.0 for s in (old, new))
    sung = lambda b: float(np.mean(np.where(t < b, old["voice"], new["voice"]) < 0.1))
    can = [early if x != "A" else late for x in who]
    # (a voice changes at any bar, wherever the least of a line is cut: the few best are looked at)
    can[0] = sorted(range(min(g, m0), m0 + 1) if who[0] == "B" else range(m1, max(m1, n - g) + 1), key=lambda b: (W["voice"] * sung(b) + W["cut"] * cut(b), b % 4 > 0, b))[:V["voices"]]
    at = dict(zip(PARTS, (x.ravel() for x in np.meshgrid(*can, indexing="ij"))))
    own = {p: t[None] < at[p][:, None] for p in PARTS}
    got = {p: np.where(own[p], old[p], new[p]) for p in PARTS}
    f, none = at["music"][:, None], who[1] == "-"
    if none:
        got["music"] = np.where((t >= f) & (t < n - g), 0.0, got["music"])
    mean = lambda x: x.mean(1)
    cost = W["drums"] * mean(got["drums"] < 0.25) + W["bass"] * mean(got["bass"] < 0.25) + W["voice"] * mean(got["voice"] < 0.1) + V["music"] * (0.6 if none else 1) * mean(got["music"] < 0.2)
    # the new bass lands with the new beat, and no line of a voice is cut
    land = {b: 1 - min(1.0, new["drums"][b:b + 4].mean(), new["bass"][b:b + 4].mean()) if b < n else 0.0 for b in can[2]}
    cuts = {b: cut(b) for b in can[0]}
    cost = cost + W["land"] * np.array([land[b] for b in at["bass"]]) + W["cut"] * np.array([cuts[b] for b in at["voice"]])
    # chords that rub, as far as they are heard over each other: music over music, a voice or a bass over the other's music, a voice over the other's bass
    over = (t >= f - np.minimum(V["cross"], f)) & (t < f) if who[1] == "B" else (t >= f) & (t < np.minimum(n, f + V["cross"]))
    r, live = np.where(over & (not none), 1.0, 0.0), np.minimum(1, 3 * got["music"])
    for p in ("voice", "bass"):
        r = np.maximum(r, np.where(own[p] != own["music"], V["over"] * got[p] * live, 0))
    r = np.maximum(r, V["low"] * (own["voice"] != own["bass"]) * np.minimum(got["voice"], got["bass"]))
    cost = cost + V["rub"] * mean((r * rub)[:, :n])
    # both songs are to be heard, their parts change one after the other, bass and drums where a phrase does; and what it is named for is there
    mixed = np.maximum.reduce([(own[p] != own[q]) * np.minimum(got[p], got[q]) for p, q in itertools.combinations(PARTS[:3], 2)])
    apart = 1 + np.count_nonzero(np.diff(np.sort(np.stack([at[p] for p in PARTS]), 0), axis=0), 0)
    cost = cost + V["alone"] * (1 - mean(mixed[:, :n])) + V["at_once"] * (4 - apart) / 3 + V["off"] * (1.5 * (at["bass"] % N.PHRASE > 0) + (at["drums"] % N.PHRASE > 0))
    s = slice(m0, max(m1, m0 + 1))
    here = {p: float((old if x == "A" else new)[p][s].mean()) for p, x in zip(PARTS, who) if p in both and x != "-"}
    cost = cost + V["thin"] * sum(v < 0.2 and max(old[p][s].mean(), new[p][s].mean()) > v + 0.1 for p, v in here.items())
    i = int(np.argmin(cost))
    return dict(who=who, at={p: int(at[p][i]) for p in PARTS}, cost=float(cost[i]))


def one(songs, bars, clash=False, yours=None):
    Q, (old, new), n = N.ONE, songs, bars
    if n < Q["least"]:
        return f"it takes {Q['least']} bars or more, and the two are together for {n}"
    if clash:
        return "their chords rub for long here, so their music should not be heard at once"
    for part in ORDER[:3]:
        for s, song in (("first", old), ("second", new)):
            if float(np.mean(song[part][:n])) <= N.WAYS["there"]:
                return f"the {s} has no {part} there"
    s, out, yours = n / Q["of"], dict(of=n, one=True), yours or {}
    for part in ORDER[:3]:
        a, b = (x * s for x in Q[part])
        if part == "music":
            a = max(a, b - Q["slow"])
        else:                                                  # (around a bar line)
            m, w = round((a + b) / 2), min(b - a, Q["wide"]) / 2
            a, b = m - w, m + w
        out[part] = moved([float(a), float(b)] * 2, yours.get(part), n)
    cut = lambda b: sum(min(x["voice"][b - 1], x["voice"][b]) for x in (old, new))
    at = min(range(int(np.ceil(Q["music"][1] * s)), n), key=lambda b: (round(float(cut(b)), 2), abs(b - Q["voice"] * s), b))
    out["voice"] = moved([float(at)] * 4, yours.get("voice"), n)
    return out


def lines(who, at, bars, yours=None):
    n, g, out, yours = bars, _lines_of(bars)[0], dict(of=bars), yours or {}
    for part, x in zip(PARTS, who):
        b, w = at[part], N.WAYS["cross"]
        if part != "music":
            v = [b] * 4
        elif x == "-":                                         # (gone by its line, and the new one's is there for the last bars)
            v = [max(0, b - 2), b, n - g, min(n, n - g + 2)]
        else:
            v = [max(0, b - w), b] * 2 if x == "B" else [b, min(n, b + w)] * 2
        out[part] = moved([float(y) for y in v], yours.get(part), n)
    if who[1] == "-" and out["music"][2] > out["music"][1]:
        out["bare"] = out["music"][1:3]
    return out
