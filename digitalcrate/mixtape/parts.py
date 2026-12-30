"""A join made of the parts of its songs: voice, music, bass and drums change hands each at a line of its own. For songs that are
prepared (their stems are on file). The recipes are data (numbers.STEMS); which bar each line falls on is worked out here.

    read(track, path, from, to)     a stretch of a song as its parts -> (8, n): PARTS, each in stereo. They add up to the song exactly
    lines(blend, bars, ...)         the bars of the overlap over which each part leaves and comes
    gains(p, t)                     the same as curves: how loud each part of each song is (what the picture draws, too)
    mix(p)                          (2, n): the two songs of preview.sides() blended by them
    band_gains(hand, bars, after)   the power each song keeps in its lows, mids and highs: how score.py judges such a join
    bridge(p, get)                  bars of the new song's chords going round under the old one's voice

The music is what is left of the song without the other three, so nothing of it is lost, and a song whose parts are all up is
itself. The parts of a song go through one stretcher together, which keeps them in phase: added up again they are as loud as the
song stretched whole (stretched one by one they are not).
"""

import numpy as np

from .. import config as C
from . import desk, numbers as N
from .work import CORES, Pool

PARTS = ("voice", "music", "bass", "drums")
FILES = dict(voice="vocals", bass="bass", drums="drums")
MUTES = tuple(f"{who} {part}" for who in ("a", "b") for part in PARTS)      # what can be left out of a join: a part of the old song, or of the new
CUT_S = 0.01           # seconds a part takes to change hands on a line: done on the line, not after it
EARLY_S = 0.06         # ... but a kit so much before it (never more than half a sixteenth): a drummer's hits fall up to 50 ms ahead of their line, and one that
                       # is cut just after its start makes a double hit with the new kit's
SHUT_S = 0.009         # a filter that opens on a line is shut until so long before it, or what leads up to the beat bursts through


def there(*feats):
    """Can these songs be taken apart?"""
    return all(f.get("prepared") and f["tempo"]["grid"] != "none" for f in feats)


def read(track, path, start, end):
    import soundfile as sf
    from .preview import read_part
    n, at, folder = int(round((end - start) * C.SR)), int(round(start * C.SR)), C.DATA_DIR / "stems" / f"t{int(track)}"
    if not (folder / "drums.flac").is_file():
        raise OSError(f"the parts of song {track} are gone")

    def one(name):
        y, f = np.zeros((2, n), np.float32), folder / f"{name}.flac"
        if f.is_file():                                        # (a song nobody sings in has no voice to read)
            with CORES.one(), sf.SoundFile(f) as s:
                if s.samplerate != C.SR:
                    raise OSError(f"{f.name} of song {track} is not at {C.SR} Hz")
                lo, hi = max(0, at), min(len(s), at + n)
                if hi > lo:
                    s.seek(lo)
                    x = s.read(hi - lo, dtype="float32", always_2d=True).T
                    y[:, lo - at:lo - at + x.shape[1]] = x[:2] if len(x) > 1 else x
        return y
    with Pool(len(FILES) + 1) as pool:           # (each has to be unpacked from its start)
        song, got = pool.submit(read_part, path, start, end), {part: pool.submit(one, name) for part, name in FILES.items()}
        whole, out = song.result(), {part: y.result() for part, y in got.items()}
    out["music"] = whole - out["voice"] - out["bass"] - out["drums"]
    return np.concatenate([out[p] for p in PARTS])


# ------------------------------------------------------------------ which bar each part changes on

def _four(x):
    """A recipe's place as (the old one leaves from, to, the new one comes from, to)."""
    return (x,) * 4 if not isinstance(x, tuple) else (*x, *x) if len(x) == 2 else x


def moved(v, to, n):
    """A part's change as you put it: at bar `to` (None: you didn't). Where the old one leaves by itself, only the new one's coming moves."""
    if to is None:
        return v
    by = float(np.clip(to, 0, n)) - at(v)
    return [float(np.clip(p + by, 0, n)) if not apart(v) or i > 1 else p for i, p in enumerate(v)]


def lines(blend, bars, clash=False, voices=None, yours=None, mute=(), take=0):
    """For every kind but stems, whose lines are those of ways.py. blend None: what Weave weighs a place by (numbers.WOVEN). bars: of the overlap (None: it has none to count, so places are shares of it). clash: their chords do, so the music is
    together as briefly as can be, or not at all (bare: the bars there is none in, from and to). voices: (old, new), how much each sings in every bar, or None: not known. yours: {voice, music, bass,
    drums: the bar it changes on}, those you set. mute: which of MUTES are left out while the two overlap. take: desk.places. -> dict(of: bars, and by part [old from, old to, new from, new to])"""
    R, n, yours = desk.places(blend, take) if blend else N.WOVEN, bars or 1, yours or {}
    bare, out = R.get("bare") if clash and bars else None, dict(of=n)
    R = dict(R, voice=bare["voice"], music=(*bare["music"], 1, 1)) if bare else R
    for part in PARTS if not bare else ("voice", "bass", "drums", "music"):
        x = R["clash"] if clash and part == "music" and "clash" in R else R[part]
        v = [p * n for p in _four(x)]
        if bars:
            snap = 1 if blend or part == "voice" else 8 if n >= 32 else 4 if n >= 16 else 1       # (it is long enough for them to fall on phrase lines)
            v = [float(snap * round(p / snap)) for p in v] if part != "music" else [round(p * 4) / 4 for p in v]
        if part == "voice" and bars and not isinstance(x, tuple) and 0 < x and voices:
            v = [float(_between_lines(*voices, v[0], n))] * 4
        if bare and part == "music":
            v[2:] = _back(out, voices, n, bare["back"])
        out[part] = moved(v, yours.get(part), n)
    for x in mute or ():
        who, part = x.split()
        over = min(1.0, n / 8) if part == "music" else 0.0     # (the music goes and comes over a bar, the rest on the line)
        out[part] = [0.0, over, *out[part][2:]] if who == "a" else [*out[part][:2], float(n) - over, float(n)]
    if bare and out["music"][2] > out["music"][1]:
        out["bare"] = out["music"][1:3]
    return out


def _back(hand, voices, n, over):
    """[from, to]: where the new one's music comes in when their chords clash: on the first phrase line after the old bass and the old voice."""
    v = b = int(at(hand["voice"]))
    low = int(at(hand["bass"]))
    while voices and b > low and voices[0][b - 1] < 0.1:       # (nobody has sung for a while)
        b -= 1
    b = min(max(v, low), -(-max(b, low) // 4) * 4)
    return [float(b), float(min(n, b + over))]


def apart(v):
    """Does the old one leave at another time than the new one comes?"""
    return v[:2] != v[2:]


def at(v):
    """The one bar a part's change is known by: where the new one comes in, or the middle of it."""
    return (v[2] + v[3]) / 2


def _between_lines(old, new, usual, n):
    """The bar near the usual one where a change of voices cuts the least: the old one has ended its line, the new one starts one."""
    def cuts(b):
        over = lambda v: min(v[b - 1], v[b]) if 0 < b < len(v) else 0.0
        return over(old) + over(new) + N.VOICE_NEAR[1] * abs(b - usual)
    near = [b for b in range(int(usual) - N.VOICE_NEAR[0], int(usual) + N.VOICE_NEAR[0] + 1) if 1 <= b <= n]
    return min(near, key=lambda b: (round(cuts(b), 3), abs(b - usual), b))


# ------------------------------------------------------------------ as curves

def _ramps(v, t, cut):
    """(old, new) at places t: equal power over where they change, on the line where that is no time at all."""
    x = lambda a, b: np.clip((t - min(a, b - cut)) / max(b - a, cut), 0, 1)
    old, new = np.cos(x(*v[:2]) * np.pi / 2), np.sin(x(*v[2:]) * np.pi / 2)
    old, new = np.where(x(*v[:2]) >= 1, 0, old), np.where(x(*v[2:]) <= 0, 0, new)
    even = np.maximum(1, np.sqrt(old ** 2 + new ** 2))         # (both whole at once: no louder than one)
    return old / even, new / even


def _faded(v, t, cut):
    """The same for one part at a time: a fader that goes evenly from one song to the other (desk.law)."""
    return desk.law(np.clip((t - v[0]) / max(v[1] - v[0], cut), 0, 1)) if v[1] - v[0] > cut else _ramps(v, t, cut)


def seconds(p, bar):
    """The second of the clip a bar of the overlap (or a share of it) is at."""
    (s, e), H = p["over"], p["join"]["hand"]
    return s + np.asarray(bar, float) / H["of"] * (e - s)


def gains(p, t):
    """{part: (old, new)}: how loud each part of each song is at seconds t."""
    H, t = p["join"]["hand"], np.asarray(t, float)
    ramps = _faded if H.get("one") else _ramps
    out = {part: ramps([float(seconds(p, b)) for b in H[part]], t, CUT_S) for part in PARTS}
    if p.get("bars") is None:                                  # (no shared beat: the new one's drums and bass start on a bar line of its own)
        first = own_line(p)
        for part in ("bass", "drums"):
            out[part] = out[part][0], np.clip((t - first + CUT_S) / CUT_S, 0, 1)
    elif len(set(H["drums"])) == 1 and (line := float(seconds(p, H["drums"][0]))) - EARLY_S > p["over"][0]:
        out["drums"] = _ramps([line - min(EARLY_S, p["beat"] / 8)] * 4, t, CUT_S)
    return desk.faders(p, t, out) if p["join"].get("deck") else out


def recipe(p):
    """What its kind and take make of this join (numbers.STEMS)."""
    return desk.places(p["join"]["blend"], p["join"].get("take"))


def own_line(p):
    """The second a new song without a shared beat starts its drums and bass at: its own bar line nearest the end of the overlap."""
    s, e = p["over"]
    return min((x for x, _ in p.get("lines", {}).get("b", ()) if s < x), key=lambda x: abs(x - e), default=e)


def level(p, t):
    """(old, new): each song as a whole, for a picture that has no room for its parts."""
    G = gains(p, t)
    return tuple(np.sqrt(np.mean([G[part][k] ** 2 for part in PARTS], 0)) for k in (0, 1))


def band_gains(hand, bars, after=0):
    """-> (old, new), each [bars + after, 3]: about what gets through of its lows, mids and highs, by who makes them."""
    k = 8
    x = (np.arange(bars * k) + 0.5) / k
    G, out = {part: _ramps(hand[part], x, 1e-3) for part in PARTS}, []
    for q in (0, 1):
        P = np.stack([sum(w * G[part][q] ** 2 for part, w in band.items()) for band in N.MADE_OF], 1)
        out.append(np.r_[P.reshape(bars, k, 3).mean(1), np.full((after, 3), float(q))])
    return out


def pitched(hand, bars):
    """The share of the overlap in which something with a pitch of one song sounds over something of the other's."""
    x = (np.arange(bars * 4) + 0.5) / 4
    G = {part: _ramps(hand[part], x, 1e-3) for part in PARTS}
    old, new = (np.max([G[part][q] for part in ("voice", "music", "bass")], 0) for q in (0, 1))
    return float(np.mean((old > 0.25) & (new > 0.25)))


# ------------------------------------------------------------------ as sound

def _sweep(p, t, points):
    """Hz at seconds t, straight on a log scale between points [(second, Hz)]."""
    s, hz = zip(*points)
    return np.exp(np.interp(t, s, np.log(hz)))


def squeeze(p):
    """Where the drums change before the bass does: the seconds a high-pass climbs over them from, the change (or so many bars before the bass), the last beat before the
    bass, the bass; or None: it doesn't, or there is no time for it."""
    H = p["join"]["hand"]
    d, b, Q = H["drums"], H["bass"], N.SQUEEZE
    if H.get("one"):                                          # (they fade: from the middle of one fade to that of the other)
        d, b = [at(d)] * 4, [at(b)] * 4
    if not recipe(p).get("squeeze") or apart(d) or apart(b) or p.get("bars") is None or b[0] - d[0] < Q["least"]:
        return None
    s = max(d[0], b[0] - Q["most"])
    return tuple(float(seconds(p, x)) for x in (max(0, s - Q["before"]), s, b[0] - 0.25, b[0]))


def _open(p, last):
    """The second the filter over the drums is open again: on the last beat before the bass; one part at a time: a little before it."""
    return last - N.ONE["early"] if p["join"]["hand"].get("one") else last


def filters(p, t, part, new):
    """What the recipe does to a part of a song (new: of the new one) along seconds t, beside how loud it is -> {highpass, lowpass: Hz, two stages each, only
    where it has them}. part: one of PARTS, or "round": the new song's bars that go round."""
    from .preview import _slide
    R, H = recipe(p), p["join"]["hand"]
    if part == "round":                                        # (in, and opening)
        return dict(lowpass=_sweep(p, t, [(p["over"][0], 220), (float(seconds(p, R["opens"][1] * H["of"])), 21000)]))
    if part == "music" and not new and p["join"].get("bridge"):
        a, b = (float(seconds(p, x * H["of"])) for x in R["closes"])
        return dict(highpass=_sweep(p, t, [(a, 15), (b, 2500)]))
    if part != "drums":
        return {}
    got = squeeze(p)
    if got:                                                    # (both kits: narrower and narrower, then all of it with the bass)
        Q, (s0, s1, last, line) = N.SQUEEZE, got
        last = _open(p, last)
        return dict(highpass=_sweep(p, t, [(s0 - 1e-3, 15), (s0, 15), (s1, Q["hz"][0]), (last - SHUT_S, Q["hz"][1]), (last, Q["body"]), (line - SHUT_S, Q["body"]), (line, 15)]),
                    lowpass=_sweep(p, t, [(s1 + (last - s1) * Q["then"], 21000), (last - SHUT_S, Q["low"]), (last, 21000)]))
    if R.get("kick"):                                          # (both kits play on: the kick's low end goes with the bass)
        line = float(seconds(p, H["bass"][0]))
        return dict(highpass=_slide(t, line - p["beat"], line, new))
    if R.get("thin") and not new:                              # (the old one's go round and thin out before they are gone)
        a, b = (float(seconds(p, x * H["of"])) for x in R["thin"])
        return dict(highpass=_sweep(p, t, [(a, 20), (b, 300)]))
    return {}


def lift(p, t):
    """How far both kits are turned up as they narrow (dB) at seconds t, or None: they aren't."""
    got = squeeze(p)
    if not got:
        return None
    Q, (_, s1, last, _) = N.SQUEEZE, got
    last = _open(p, last)
    return np.interp(t, [s1 + (last - s1) * Q["then"], last - SHUT_S, last], [0, Q["lift"], 0])


def _through(p, y, part, new):
    from .preview import _pass, _steps
    for kind, hz in filters(p, _steps(y.shape[1]), part, new).items():
        y = _pass(y, kind, hz, 2)
    return y


def _drums(p, y, new):
    """A song's drums through what the recipe does to them."""
    y, up = _through(p, y, "drums", new), lift(p, np.arange(y.shape[1]) / C.SR)
    return y if up is None else y * (10 ** (up / 20)).astype(np.float32)


def mix(p):
    """The two songs in their parts (p["a"], p["b"]: (8, n)) -> (2, n) float32, not limited."""
    n = p["a"].shape[1]
    G = gains(p, np.arange(n) / C.SR)
    heard, more = layers(p, {(q, part) for q in (0, 1) for part in PARTS if G[part][q].any()})
    with CORES.one():
        out = np.zeros((2, n), np.float32) if more is None else more
        for (q, part), y in heard.items():
            out += y * G[part][q].astype(np.float32)
        return out


def layers(p, which=None):
    """What a join in parts is put together from, everything done to it but how loud each part is -> ({(0 the old song's, 1 the new
    one's; part): (2, n)}, the new song's bars that go round, or None). which: only these of them."""
    n, on = p["a"].shape[1], lambda q, part: which is None or (q, part) in which
    out = {(q, part): p["ab"[q]][2 * i:2 * i + 2] for q in (0, 1) for i, part in enumerate(PARTS) if on(q, part)}
    with Pool(2) as both:                                      # (their filters are most of the work)
        out.update(zip(kits := [k for k in out if k[1] == "drums"], both.map(lambda k: _kit(p, out[k], bool(k[0])), kits)))
    if p.get("round") is None:
        return out, None
    with CORES.one():
        if (0, "music") in out:
            out[0, "music"] = _through(p, out[0, "music"], "music", False)
        return out, _through(p, p["round"], "round", True) * bridge_level(p, np.arange(n) / C.SR).astype(np.float32)


def _kit(p, y, new):
    with CORES.one():
        return _drums(p, y, new)


def bridge_level(p, t):
    """How loud the new song's bars that go round are at seconds t: they come in, and are gone where its own begin."""
    (s, e), a = p["over"], float(seconds(p, recipe(p)["opens"][0] * p["join"]["hand"]["of"]))
    return np.sin(np.clip((t - s) / max(a - s, CUT_S), 0, 1) * np.pi / 2) * np.clip((e - t) / CUT_S, 0, 1)


def bridge_second(p, t):
    """The second of the new song that is heard of them at seconds t of the overlap."""
    (s, e), r, own = p["over"], p["join"]["bridge"], np.asarray(p["songs"]["b"]["bars"], float)
    x = (np.asarray(t, float) - s) / (e - s) * p["join"]["bars_b"]
    return np.interp(r["from"] + x % int(r["bars"]), np.arange(len(own)), own)


def bridge(p, get):
    """The bars of the new song's music that go round through the overlap (the join's bridge: from, bars) -> (2, n), on the clip's clock.
    get(from, to): its parts between two of its seconds."""
    from .preview import _place, onto, rounds
    x, r = p["songs"]["b"], p["join"]["bridge"]
    (s, e), own, m = p["over"], x["bars"], int(r["bars"])
    to = np.array([v for v, _ in p["lines"]["b"] if s - 0.01 <= v <= e + 0.01]) + p["at"]
    pieces, S, v = [], [], 0.0
    for i in range(0, len(to) - 1, m):
        k = min(m, len(to) - 1 - i)
        a = own[r["from"]]
        S += [v + own[r["from"] + j] - a for j in range(k)]
        pieces.append((a, own[r["from"] + k], v))
        v += own[r["from"] + k] - a
    music = 2 * PARTS.index("music")
    y, _ = onto(rounds(lambda a, b: get(a, b)[music:music + 2], pieces), np.array(S + [v]), to, to[0], to[-1], "in",
                (p["join"]["tempo"].get("pitch") or "held") != "follows", x["semis"], whole=True)
    return _place(y * np.float32(x["gain"]), int(round((to[0] - p["at"]) * C.SR)), int(round(p["secs"] * C.SR)))
