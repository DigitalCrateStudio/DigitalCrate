"""One join as sound: the two songs apart, each already on the timeline, and a function that blends them.

    place(state, feats, a, b, ...)   -> where everything in it lies, on one clock: no sound yet
    sides(state, feats, a, b, ...)   -> that, and the two songs' stretches (a, b: (2, n))
    mix(p, blend, bass)              -> (2, n): the two blended; another blend costs nothing but this (one made of the songs' parts: parts.py)
    volumes, lows, handover          the blend as curves, those mix() uses: what a picture of it draws

A song that bends keeps its pitch or lets it follow, as the join says. Held: one Signalsmith Stretch follows the tempo line
beat by beat (mix/ssmap.py), with no cut inside. Followed: played faster and slower, like tape. Where a song is at its own
speed it is the recording itself, untouched.

The seam between touched and untouched is where a click or a dip would be. The engine gives back exactly what it is fed
until the first bend, and drifts out of phase with it after: so it is always started on the untouched side. The song that
leaves is stretched forward from there; the one that comes in is stretched backwards, from its untouched end to its start.
"""
import subprocess

import numpy as np

from .. import config as C, keycheck
from . import desk, numbers as N, parts
from .blends import _curve, _halves, edges, levels, swap_bar, sweep, together  # noqa: F401  (together: asked for here too)
from .timeline import Tempo, timeline
from .work import CORES, Pool

SR = C.SR
LEAD = 0.35            # seconds the engine is fed before the first sound that is kept, and after the last
SEAM = 0.05            # seconds of crossfade at a seam (both sides are the same sound there)
STEP = 128             # samples between two settings of a moving filter (3 ms)
LOW_HZ = 80.0          # what a picture calls the low end: how much of this gets through a filter
ROUND = (0.025, 0.003) # where bars go round: the fade back to their start runs from so long before the beat to so long, and the
                       # beat itself is whole


# ------------------------------------------------------------------ the sound of a stretch of a song

def read_part(path, start, end):
    """Seconds start..end of a song, (2, n) at config.SR; silence where it reaches past either end of the file. The file is
    decoded from its beginning and the rest thrown away: jumping straight in lands a few hundredths of a second off in some
    MP3s, and the bar lines were measured on the whole file."""
    a, n = int(round(start * SR)), int(round((end - start) * SR))
    lo = max(0, a)
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-threads", "1", "-i", str(path), "-map", "0:a:0", "-af", f"aresample={SR},atrim=start_sample={lo}:end_sample={a + n}",
           "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(SR), "-"]
    y = np.zeros((2, 0), np.float32)
    if a + n > 0:
        with CORES.one():
            y = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).T
    out = np.zeros((2, n), np.float32)
    y = y[:, :n - (lo - a)]
    out[:, lo - a:lo - a + y.shape[1]] = y
    return out


def from_library(feats, con=None):
    """(track, start, end) -> its sound, for songs in the library."""
    from ..drumcheck import _ro
    own = con or _ro()
    paths = {int(t): keycheck.song_file(own.execute("SELECT path FROM tracks WHERE id=?", (int(t),)).fetchone()["path"]) for t in feats}
    if con is None:
        own.close()
    return lambda t, a, b: read_part(paths[int(t)], a, b)


# ------------------------------------------------------------------ onto the line

def beats_of(song, line, zero):
    """A song of the timeline beat by beat: (its seconds, the set's seconds), and its pieces [(first second, last, where it
    starts)]. The timeline has its bars; inside a glide the beats of a bar are not evenly spaced. Where bars go round its
    seconds go on counting, as if the recording were that long: rounds() reads it so."""
    s, t, pieces, run = [], [], [], 0.0
    for a, z in song.get("parts") or [[0, len(song["markers"]) - 1]]:
        m = song["markers"][a:z + 1]
        add = run - m[0][1] if pieces else 0.0
        pieces.append((m[0][1], m[-1][1], m[0][1] + add))
        for (b0, s0, k0, t0), (b1, s1, k1, t1) in zip(m[:-1], m[1:]):
            n = max(1, int(round(k1 - k0))) if b0 is not None and b1 is not None else 1
            for i in range(n):
                s.append(s0 + (s1 - s0) * i / n + add)
                t.append(t0 if i == 0 else line.sec(k0 + (k1 - k0) * i / n) + zero)
        run = m[-1][1] + add
    return np.array(s + [run]), np.array(t + [song["markers"][-1][3]]), pieces


def rounds(get, pieces):
    """get(a, b), a song's sound between two of its seconds, as beats_of counts them: its pieces end to end. Each jump back is
    a short fade just before the beat, from what led to the end of the bars into what led to their start."""
    if len(pieces) < 2:
        return get

    def read(a, b):
        n, out = int(round((b - a) * SR)), None
        f0, f1 = (int(v * SR) for v in ROUND)
        for k, (s0, s1, v0) in enumerate(pieces):
            i = int(round((v0 - a) * SR))                              # where the piece starts and ends in what is asked for
            j = n + f0 if k == len(pieces) - 1 else int(round((v0 + s1 - s0 - a) * SR))
            i = -f0 if k == 0 else i
            lo, hi = max(0, i - f0), min(n, j)
            if hi <= lo:
                continue
            y = get(s0 + (lo / SR + a - v0), s0 + (lo / SR + a - v0) + (hi - lo) / SR)[:, :hi - lo]
            out = np.zeros((len(y), n), np.float32) if out is None else out
            p, q = i - f0, i - f1
            if k and q > lo and p < n:                                 # the fade from the piece before
                e = min(q, n)
                x, z = out[:, lo:e], y[:, :e - lo]
                r = float(np.clip((x * z).sum() / (np.sqrt((x * x).sum() * (z * z).sum()) + 1e-9), 0, 1))
                w = ((np.arange(lo, e) - p) / (q - p)).astype(np.float32)
                y = y.copy()
                y[:, :e - lo] = ((1 - w) * x + w * z) / np.sqrt((1 - w) ** 2 + w ** 2 + 2 * r * w * (1 - w))
            out[:, lo:hi] = y
        return get(a, b) * 0 if out is None else out
    return read


def _read_at(y, pos):
    """y at fractional samples pos: a cubic through four times as many samples, which the ear can't tell from the song."""
    from scipy.signal import resample_poly
    u = np.pad(resample_poly(y, 4, 1, axis=1), ((0, 0), (4, 8)))
    p = np.clip(np.asarray(pos, float) * 4, 0, y.shape[1] * 4 - 1) + 4
    i = p.astype(np.int64)
    f = (p - i).astype(np.float32)
    a, b, c, d = (u[:, i + k] for k in (-1, 0, 1, 2))
    return b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)))


def _stretch(y, P, T):
    """y (from input sample P[0]) through one stretcher, the points P landing on T: what lies between T[0] and T[-1]."""
    from ..mix.ssmap import ss_map
    P, T = P - P[0], T - T[0]
    n = int(round(T[-1]))
    z = ss_map(y, P, T, n)
    if z is None:              # (no compiler on this machine: one steady stretch a beat would click, so the pitch follows instead)
        z = _read_at(y, np.interp(np.arange(n), T, P))
    return z


def _seam(raw, z, at, raw_first):
    """raw and z, on the same clock, joined at sample `at`: SEAM seconds of crossfade ending (or starting) there. The two
    are the same sound there, so the fade adds up to 1; what little they differ by is evened out by how alike they are."""
    n = int(SEAM * SR)
    a, b = (at - n, at) if raw_first else (at, at + n)
    a, b = max(0, a), min(raw.shape[1], b)
    if b <= a:
        return z if raw_first else raw
    x, y = raw[:, a:b], z[:, a:b]
    r = float(np.clip((x * y).sum() / (np.sqrt((x * x).sum() * (y * y).sum()) + 1e-9), 0, 1))
    w = np.linspace(0, 1, b - a, dtype=np.float32)
    g0, g1 = (1 - w, w) if raw_first else (w, 1 - w)
    even = np.sqrt(g0 ** 2 + g1 ** 2 + 2 * r * g0 * g1)
    out = np.where(np.arange(raw.shape[1]) < (a if raw_first else b), raw if raw_first else z, z if raw_first else raw)
    out[:, a:b] = (g0 * x + g1 * y) / even
    return out


def onto(get, S, T, t0, t1, side, held=True, semis=0, whole=False, alone=None):
    """A song on the line between the set's seconds t0 and t1 -> (2, n), and the second its processing starts or ends at (None:
    it is not processed, or all of it is). get(a, b): its sound between those seconds of its own. S, T: its beats, in its
    seconds and the set's. side: "out" for the song that leaves (its untouched part comes first), "in" for the other.
    whole: process all of it, seam or no seam. alone: the set's second up to which (out) or from which (in) nothing else is
    heard and the tempo rests: there the recording may run a few ms off the line, which nobody can hear, rather than be
    stretched to follow it."""
    n = int(round((t1 - t0) * SR))
    # the beats around the stretch, carried on at the speed they end with
    lo, hi = t0 - LEAD - 0.05, t1 + LEAD + 0.05
    at = lambda t: np.where(t < T[0], S[0] + (t - T[0]) * (S[1] - S[0]) / (T[1] - T[0]),
                            np.where(t > T[-1], S[-1] + (t - T[-1]) * (S[-1] - S[-2]) / (T[-1] - T[-2]), np.interp(t, T, S)))
    inside = (T > lo + 0.02) & (T < hi - 0.02)
    t = np.r_[lo, T[inside], hi]
    s = at(t)
    rate = np.diff(s) / np.diff(t)
    off = 100 * np.abs(rate - 1)
    if off.max() <= 0.02 and not semis:                              # its own speed all through
        a = float(at(np.array((t0 + t1) / 2))) - (t1 - t0) / 2
        return get(a, a + n / SR)[:, :n], None
    y = get(s[0], s[-1] + 0.1)
    with CORES.one():
        return _onto(y, t, s, rate, off, n, t0, side, held, semis, whole, alone)


def _onto(y, t, s, rate, off, n, t0, side, held, semis, whole, alone):
    """onto(), once the song is read. t, s: the beats, in the set's seconds and the song's; rate, off: how fast it is between them, and how far from its own."""
    from ..stretch import repitch
    speed = 2.0 ** (semis / 12)                                      # (a key shift is played faster, like tape, and what that
    if semis:                                                        # does to the tempo is taken back by the stretch below)
        y = repitch(y, semis)
        speed = (s[-1] + 0.1 - s[0]) * SR / y.shape[1]
    P = (s - s[0]) * SR / speed
    X = (t - t0) * SR
    if not held:
        return _read_at(y, np.interp(np.arange(n), X, P)), None
    edge = None
    if not whole:
        edge = _untouched(t, s, speed, off if not semis else 100 * np.abs(rate / speed - 1), side, alone)
    if edge is None:
        z = _stretch(y, P, X)
        return z[:, int(round(-X[0])):][:, :n], None
    if edge == (0 if side == "in" else len(t) - 1):                   # (within a hair of its own speed everywhere)
        c = float(P[len(P) // 2] - X[len(X) // 2])
        return _cut(y, round(c), round(c) + n), None
    # untouched up to the edge, or from it on; the engine starts LEAD on the untouched side, where it changes nothing
    lead = int(LEAD * SR)
    e = int(round(X[edge]))
    c = round(float(P[edge] - X[edge]))
    raw = _cut(y, c, c + n)
    if side == "out":
        i0 = int(round(P[edge])) - lead
        p, x = np.r_[i0, P[edge:]], np.r_[X[edge] - lead, X[edge:]]
        z = _stretch(_cut(y, i0, y.shape[1]), p, x)
        z = _place(z, e - lead, n)
    else:
        i1 = int(round(P[edge])) + lead
        p, x = np.r_[P[:edge + 1], i1], np.r_[X[:edge + 1], X[edge] + lead]
        back = _cut(y, 0, i1)[:, ::-1]
        z = _stretch(back, (i1 - p)[::-1], (x[-1] - x)[::-1])[:, ::-1]
        z = _place(z, e + lead - z.shape[1], n)
    return _seam(raw, z, e, side == "out"), t0 + e / SR


def _cut(y, a, b):
    out = np.zeros((len(y), b - a), np.float32)
    lo, hi = max(0, a), min(y.shape[1], b)
    out[:, lo - a:hi - a] = y[:, lo:hi]
    return out


def _place(z, at, n):
    """z starting at sample `at` of n."""
    out = np.zeros((len(z), n), np.float32)
    a, b = max(0, at), min(n, at + z.shape[1])
    if b > a:
        out[:, a:b] = z[:, a - at:b - at]
    return out


def _untouched(t, s, speed, off, side, alone=None):
    """The beat up to which (side out) or from which (in) the song can simply be played: as far as it goes at its own speed,
    with no beat on the way more than AS_IS_MS off the line (ALONE_MS while it is by itself). None: nowhere."""
    n, best = len(t), None
    off = np.convolve(np.pad(off, (1, 2), mode="edge"), np.ones(4) / 4, "valid")      # (a beat by itself is only good to a few ms)
    resting = np.zeros(n, bool) if alone is None else (t <= alone + 1e-3 if side == "out" else t >= alone - 1e-3)
    for e in (range(1, n) if side == "out" else range(n - 2, -1, -1)):
        if off[e - 1 if side == "out" else e] > N.AS_IS:
            if not resting[e]:
                break
            continue
        k = slice(0, e + 1) if side == "out" else slice(e, n)
        if np.abs((t[k] - t[e]) - (s[k] - s[e]) / speed).max() <= (N.ALONE_MS if resting[e] else N.AS_IS_MS) / 1000:
            best = e
    if best is None or abs(t[best] - (t[0] if side == "out" else t[-1])) < 2 * LEAD:
        return None                                                  # (too little of it to be worth a seam)
    return best


# ------------------------------------------------------------------ the two sides of a join

def place(state, feats, a, b, glide=N.GLIDE, around=N.AROUND, span=None, T=None):
    """Where the join a -> b lies on the timeline, from `around` bars before the first glide to as many after the last. glide: its
    length in bars. span: seconds before and after the overlap instead (a float, or a pair), or bars of the line (an int), whatever
    the glide; less than nothing: from inside the overlap. T: the timeline, where it is known. -> dict(secs, sr; at: the set's second the clip starts at; over: (start, end) of the overlap in the clip;
    swap: (start, end) of the plain crossfade's bass swap; turn: of a recipe's, up to its line (either is
    None where the old song's bass leaves with it); phrase: the line where a recipe's halves meet; join; bars: the overlap's; beat: seconds;
    line: [[second in the clip, bpm]]; and by song, dict(a, b): beats, every beat's second in the clip; lines: [[second in the clip,
    the song's bar, from 0]]; heard: (from, to) in the clip; songs: dict(track, count, semis, gain, S, X, pieces: beats_of, rests: onto's alone))"""
    a, b = int(a), int(b)
    T = T or timeline(state, feats, glide)
    n = next(i for i, j in enumerate(T["joins"]) if (j["a"], j["b"]) == (a, b))
    jt, join = T["joins"][n], next(j for j in state["joins"] if (int(j["a"]), int(j["b"])) == (a, b))
    line = Tempo([(k, v) for k, _, v in T["tempo"]])
    zero = T["tempo"][0][1]
    k0, k1 = jt["start"]["beat"], jt["end"]["beat"]
    A, B = T["songs"][n], T["songs"][n + 1]
    if isinstance(span, (float, tuple)):
        before, after = span if isinstance(span, tuple) else (span, span)
        t0, t1 = jt["start"]["sec"] - before, jt["end"]["sec"] + after
    else:
        before, after = (4 * span, 4 * span) if span is not None else (around * x["bar"] + jt["glide"][k] for x, k in ((A, "a"), (B, "b")))
        t0, t1 = line.sec(k0 - before) + zero, line.sec(k1 + after) + zero
    beats, lines, heard, songs = {}, {}, {}, {}
    gains = {int(s["track"]): 10 ** (float(s.get("gain") or 0) / 20) for s in state["songs"]}
    tail = 0.0 if jt["on"] or join["blend"] == "fade" else 0.05
    for name, song, lo, hi in (("a", A, max(t0, A["start"]["sec"]), min(t1, jt["end"]["sec"] + tail)), ("b", B, jt["start"]["sec"], min(t1, B["end"]["sec"]))):
        S, X, pieces = beats_of(song, line, zero)
        rests = line.sec(k0 - jt["glide"]["a"] if name == "a" else k1 + jt["glide"]["b"]) + zero if jt["on"] else None
        beats[name] = X[(X >= lo - 1e-6) & (X <= hi + 1e-6)] - t0
        # (where bars go round, the line they go back from is also the one they go back to: that one is played)
        lines[name] = [[m[3] - t0, m[0]] for m, z in zip(song["markers"], song["markers"][1:] + [None])
                       if m[0] is not None and lo - 1e-6 <= m[3] <= hi + 1e-6 and not (z and z[1] < m[1])]
        heard[name] = lo - t0, hi - t0
        songs[name] = dict(track=song["track"], count=song["count"], semis=song["semis"], gain=gains.get(song["track"], 1.0), S=S, X=X, pieces=pieces, rests=rests, bars=feats[song["track"]]["bars"])
    mid, half = (k0 + k1) / 2, 2.0 * N.XFADE_SWAP
    half = min(half, (k1 - k0) / 2)
    per = (k1 - k0) / join["bars"] if jt["on"] else 4.0               # (beats of the line in a bar of the first song)
    usual = swap_bar(join["bars"]) if jt["on"] else None
    phrase = k0 + usual * per if jt["on"] else mid                    # (where a recipe's halves meet, whoever has the bass)
    where = join.get("swap", usual)                                   # (None: the old song keeps its bass until it is gone)

    def window(bars):
        """The bass swap over so many bars, up to its line; from the start when that is where it is."""
        z = max(k0 + where * per, k0 + min(bars, join["bars"]) * per)
        return z - min(bars, join["bars"]) * per, z
    turn = (mid - half, mid + half) if not jt["on"] else None if where is None else window(N.BLENDS.get(join["blend"], N.BLENDS["slow"])["swap"])
    swap = (mid - half, mid + half) if not jt["on"] or where == usual else None if where is None else window(N.XFADE_SWAP)
    at = lambda k: line.sec(k) + zero - t0
    return dict(secs=t1 - t0, sr=SR, at=t0, over=(jt["start"]["sec"] - t0, jt["end"]["sec"] - t0), swap=swap and tuple(map(at, swap)),
                turn=turn and tuple(map(at, turn)), phrase=at(phrase), bars=join["bars"], beats=beats, lines=lines, heard=heard, songs=songs, join=join,
                beat=60 / jt["bpm"], line=[[s + 0.0 - t0, v] for _, s, v in T["tempo"] if t0 - 60 < s < t1 + 60])


def song_second(p, side, t):
    """The second of song `side` ("a" or "b") heard at seconds t of the clip."""
    x = p["songs"][side]
    v = np.interp(np.asarray(t, float) + p["at"], x["X"], x["S"])
    s0, _, v0 = np.array(x["pieces"]).T
    k = np.maximum(0, np.searchsorted(v0, v + 1e-9, "right") - 1)
    return v - v0[k] + s0[k]


def sides(state, feats, a, b, get=None, glide=N.GLIDE, around=N.AROUND, span=None, whole=False, pitch=None, T=None):
    """The two songs of the join a -> b, each on the timeline and at its gain. get(track, from, to): a song's sound
    (from_library; its parts, parts.read, for a join that is made of them: it has a hand). whole: process everything. pitch: "held" or "follows", over the join's own.
    -> what place() returns, and a, b: (2, n) float32, or (8, n) in parts; seams: dict(a, b): where processing ends or starts; round: the bars that go round (parts.bridge), or None"""
    a, b = int(a), int(b)
    get = get or from_library({a: 1, b: 1})
    p = place(state, feats, a, b, glide, around, span, T)
    held = (pitch or p["join"]["tempo"].get("pitch") or "held") != "follows"
    t0, n_all, out, seams = p["at"], int(round(p["secs"] * SR)), {}, {}

    def one(name, side):
        x, (lo, hi) = p["songs"][name], p["heard"][name]
        z, seam = onto(rounds(lambda u, v, t=x["track"]: get(t, u, v), x["pieces"]), x["S"], x["X"], t0 + lo, t0 + hi, side, held, x["semis"], whole, x["rests"])
        return _place(z * x["gain"], int(round(lo * SR)), n_all), None if seam is None else seam - t0
    with Pool(2) as both:                        # (the stretcher is most of the work, and lets other threads run)
        for name, got in {name: both.submit(one, name, side) for name, side in (("a", "out"), ("b", "in"))}.items():
            out[name], seams[name] = got.result()
    again = parts.bridge(p, lambda u, v: get(b, u, v)) if p["join"].get("hand") and p["join"].get("bridge") else None
    return dict(p, **out, seams=seams, round=again)


# ------------------------------------------------------------------ blends

def _filter(y, make, values):
    """y through a biquad that moves: make(value) -> (b, a), a value every STEP samples; its state is carried along, and where
    the value rests it is one plain filter. Causal, as Web Audio's and Live's are: what the preview does, they can do."""
    from scipy.signal import lfilter
    y, n = y.astype(np.float64), y.shape[1]
    out, zi = np.empty_like(y), np.zeros((y.shape[0], 2))
    v = np.asarray(values, float)
    turns = np.r_[0, np.flatnonzero(np.abs(np.diff(v)) > 1e-9) + 1, len(v)]
    for i, j in zip(turns[:-1], turns[1:]):
        lo, hi = i * STEP, n if j == len(v) else min(n, j * STEP)
        if hi > lo:
            b, a = make(float(v[i]))
            out[:, lo:hi], zi = lfilter(np.asarray(b) / a[0], np.asarray(a) / a[0], y[:, lo:hi], axis=1, zi=zi)
    return out.astype(np.float32)


def _steps(n):
    """The second of each value a moving filter takes."""
    return np.arange(0, n, STEP) / SR


def _pass(y, kind, hz, stages=1):
    from ..mixfx import EQ_LP_Q_DB, biquad
    for _ in range(stages):
        y = _filter(y, lambda f: biquad(kind, SR, float(np.clip(f, 5, SR / 2 - 100)), q=EQ_LP_Q_DB), hz)
    return y


def low_cut(y, s, e, opens):
    """The song with its bass brought in (opens) or taken out between seconds s and e: a low cut sliding between CUT_HZ, open
    or shut before and after. It is there all through, so nothing switches."""
    return _pass(y, "highpass", _slide(_steps(y.shape[1]), s, e, opens), 2)


def _slide(t, s, e, opens):
    """Where that cut is at seconds t, in Hz."""
    x = np.clip((t - s) / max(e - s, 1e-3), 0, 1)
    lo, hi = N.CUT_HZ
    return lo * (hi / lo) ** (1 - x if opens else x)


def _sweep(p, t):
    """Where the filter handoff's one cutoff is at seconds t, in Hz."""
    s, e = p["over"]
    return sweep(np.clip((t - s) / max(e - s, 1e-3), 0, 1))


def _asked(p, blend, bass):
    """(blend, bass) as asked, else as the join has them; an overlap of next to nothing is a cut."""
    blend = blend or p["join"]["blend"]
    if blend != "echo" and p["over"][1] - p["over"][0] < 0.05:
        blend = "cut"
    return blend, bool(p["join"].get("bass")) if bass is None else bool(bass)


def handover(p, blend=None, bass=None):
    """The seconds between which the bass changes hands, or None: it doesn't."""
    if in_parts(p, blend):
        at = parts.at(p["join"]["hand"]["bass"])
        return tuple(float(parts.seconds(p, x)) for x in (at, at))
    blend, bass = _asked(p, blend, bass)
    return None if not bass or blend in ("cut", "echo", "filter") else p["turn"] if blend in N.BLENDS else p["swap"]


def in_parts(p, blend=None):
    """Is this join made of the songs' parts?"""
    return bool(p["join"].get("hand")) and blend in (None, p["join"]["blend"])


def _halfway(p):
    """(bars of the overlap, where along it a recipe's halves meet)"""
    s, e = p["over"]
    return p.get("bars") or 16, ((p["phrase"] if "phrase" in p else p["turn"][1]) - s) / max(e - s, 1e-3)


def volumes(p, t, blend=None):
    """(old, new): the gain the blend gives each song at seconds t."""
    if in_parts(p, blend):
        return parts.level(p, t)
    return desk.volumes(p, t) if desk.moved(p, blend) else _volumes(p, t, blend)


def _volumes(p, t, blend=None):
    """The same of a kind's usual take, with nothing moved."""
    blend, (s, e) = _asked(p, blend, None)[0], p["over"]
    x = np.clip((t - s) / max(e - s, 1e-3), 0, 1)
    if blend in ("cut", "echo"):
        x = np.clip((t - s) / 0.01 + 0.5, 0, 1)                                    # (10 ms: a cut without a click)
        return np.sqrt(1 - x), np.sqrt(x)
    if blend in N.BLENDS:
        bars, line = _halfway(p)
        return levels(blend, x, bars, line * bars)
    if blend == "filter":
        return edges(x)
    return np.where(x >= 1, 0, np.cos(x * np.pi / 2)), np.where(x <= 0, 0, np.sin(x * np.pi / 2))


def lows(p, t, blend=None, bass=None):
    """(old, new): how much of each song's low end (at LOW_HZ) the blend's filters let through at seconds t, 0..1."""
    from ..mixfx import EQ_LP_Q_DB, biquad
    if in_parts(p, blend):
        return parts.gains(p, t)["bass"]
    if desk.moved(p, blend):
        return desk.lows(p, t)
    t, win = np.asarray(t, float), handover(p, blend, bass)

    def through(kind, hz, stages):
        z, out = np.exp(-2j * np.pi * LOW_HZ / SR), []
        for f in hz:
            c, d = biquad(kind, SR, float(np.clip(f, 5, SR / 2 - 100)), q=EQ_LP_Q_DB)
            out.append(abs(np.polyval(c[::-1], z) / np.polyval(d[::-1], z)) ** stages)
        return np.clip(out, 0, 1)
    if win:
        return through("highpass", _slide(t, *win, False), 2), through("highpass", _slide(t, *win, True), 2)
    if _asked(p, blend, bass)[0] == "filter":
        return through("highpass", _sweep(p, t), 1), through("lowpass", _sweep(p, t), 1)
    if _asked(p, blend, bass)[0] == "echo":
        return 10 ** (N.ECHO["low"] * _echo_rise(p, t)[0] / 20), np.ones(len(t))
    return np.ones(len(t)), np.ones(len(t))


def _recipe(p, blend, turn):
    """The two songs through a recipe's filters (numbers.BLENDS)."""
    from ..mixfx import biquad
    R, (s, e), (_, line), out = N.BLENDS[blend], p["over"], _halfway(p), []
    u = _halves(np.clip((_steps(p["a"].shape[1]) - s) / max(e - s, 1e-3), 0, 1), line)
    for k, who in (("a", "old"), ("b", "new")):
        y = low_cut(p[k], *turn, opens=k == "b") if turn else p[k]
        db = lambda what: 20 * np.log10(_curve(R[who][what], u, 0.5))
        for what, make in (("mid", lambda g: biquad("peaking", SR, N.BELL_HZ, q=N.BELL_Q, gain=g)), ("high", lambda g: biquad("highshelf", SR, N.SHELF_HZ, gain=g))):
            v = np.round(db(what), 2)
            y = _filter(y, make, v) if v.any() else y
        out.append(y)
    return out


def mix(p, blend=None, bass=None):
    """The two sides blended -> (2, n) float32, not limited: two mastered songs can add up past full scale.
    blend: slow (a recipe of numbers.BLENDS), xfade, filter, echo, cut or fade (None: the join's); bass: whether the low end changes hands in the middle."""
    if in_parts(p, blend):
        return parts.mix(p)
    with CORES.one():
        return desk.mix(p) if desk.moved(p, blend) and p["join"]["blend"] != "echo" else _mix(p, blend, bass)


def _mix(p, blend, bass):
    a, b, win, rings = p["a"], p["b"], handover(p, blend, bass), 0
    blend, (s, e) = _asked(p, blend, bass)[0], p["over"]
    if blend in N.BLENDS:
        a, b = _recipe(p, blend, win)
    elif blend == "filter":
        i, j = max(0, int(s * SR)), min(a.shape[1], int(e * SR))
        hz = _sweep(p, (i + np.arange(0, j - i, STEP)) / SR)
        a, b = a.copy(), b.copy()
        a[:, i:j], b[:, i:j] = _pass(a[:, i:j], "highpass", hz), _pass(b[:, i:j], "lowpass", hz)
    elif blend == "echo":
        a, rings = _echo(p)
    elif win:
        a, b = low_cut(a, *win, opens=False), low_cut(b, *win, opens=True)
    ga, gb = (g.astype(np.float32) for g in volumes(p, np.arange(a.shape[1]) / SR, blend))
    return a * ga + b * gb + rings


def _echo_rise(p, t):
    """How far the echo out has come at seconds t, 0..1: over its last bars before the line, and 0 past it. -> (that, a beat of the old song)"""
    (start, beat), s = _echo_start(p), p["over"][0]
    return np.where(t < s, np.clip((t - start) / (s - start), 0, 1), 0.0), beat


def _echo_start(p):
    """-> (the second it begins to come, a beat of the old song)"""
    old = p.get("beats", {}).get("a", ())
    beat = float(np.median(np.diff(old[-17:]))) if len(old) > 8 else p["beat"]
    beat *= 0.5 if beat > 1.0 else 2 if beat < 0.25 else 1
    return p["over"][0] - 4 * desk.echo(p["join"])["bars"] * beat, beat


def _echo(p):
    """The old song with its lows sinking over the last bars, and its echoes: so many beats apart, each quieter and duller, coming up
    under it and ringing on past the line -> (song, echoes)"""
    from ..mixfx import DEFAULT_Q_DB, ECHO_MOST, biquad, echo_q
    from scipy.signal import lfilter
    a, E = p["a"], desk.echo(p["join"])
    n, at = a.shape[1], int(p["over"][0] * SR)
    rise, beat = _echo_rise(p, np.arange(n) / SR)
    i = int(np.argmax(rise > 0)) if rise.any() else at
    send, low = rise, E["low"] * rise
    if p["join"].get("deck"):                                        # (how much of it, and how far its lows sink: as you moved them)
        c = desk.curves(p, np.arange(n) / SR)["v"]
        send, low = 2 * c["echo"] * (rise > 0), -N.DESK["kill"] * (1 - c["al"])
    dry = a.copy()
    # (the filter starts where it does nothing yet, and the song is gone where it ends)
    dry[:, i:at] = _filter(a[:, i:at], lambda g: biquad("lowshelf", SR, N.CUT_HZ[1], gain=g), np.round(low[i:at][::STEP], 2)) if at > i else dry[:, i:at]
    out, step, x = np.zeros_like(a), int(beat * E["beats"] * SR), (a * send * E["wet"]).astype(np.float32)[:, i:at]
    q = echo_q(E["feedback"])                                        # (long echoes die away too: mixfx.echo_q)
    c, d = biquad("lowpass", SR, E["dull"], q=q)
    for k in range(int(np.log(0.003) / np.log(1.122 * E["feedback"] if q == DEFAULT_Q_DB else ECHO_MOST)) + 1):      # (the filter lifts what is just under its corner each time round)
        if i + (k + 1) * step >= n:                                  # (past the end of what is made)
            break
        x = lfilter(c / d[0], d / d[0], x, axis=1).astype(np.float32) * (E["feedback"] if k else 1)
        lo = i + (k + 1) * step
        hi = min(n, lo + x.shape[1])
        if hi > lo:
            out[:, lo:hi] += x[:, :hi - lo]
    return dry, out
