"""Pictures of songs and of joins, as numbers for the page to draw.

    view(p, feats, paths, trim)   a join: both songs' waveforms on the preview's clock, before the blend, and the blend as curves
    shape(f, bands)               a whole song, a column a bar
    peaks(track, path)            a song's waveform in three bands, worked out once and kept in _data/mixtape/peaks
    part_peaks(track, path)       the same of its parts (parts.PARTS), for a join that is made of them
    lines(T)                      a whole Mixtape: where its songs, joins and bars lie
    closer(track, path, f, ...)   a song's waveform by itself, for close up

Nothing about a join is worked out here: where everything lies is preview.place()'s, the blend's curves are preview.volumes(),
lows() and handover(), which the sound is made with. A waveform is the song's own, read off at the second of it that is heard.
"""
import subprocess
import threading

import numpy as np

from .. import config as C, keycheck
from ..sections import LABELS
from . import desk, numbers as N, parts as X, preview as P
from .features import DIR
from .timeline import Tempo
from .work import CORES, JOB, PICTURE, Pool

RATE = 50              # columns a second in a join's picture
FINE = 200             # ... and in what is kept of a song (a column is the highest of the four or so it covers)
SR = 20000             # Hz it is read at (FINE goes into it a whole number of times)
FULL = (0.5, 0.7, 0.45)      # the peak drawn at full height in the lows, mids and highs, for a song at web.LEVEL
LOUD = (1.0, 3.0, -3.0)       # dB against its song's loudness drawn at full height in a whole song's picture, the same three
COLUMN = 2             # seconds of a column where a song has no bars
PART_FULL = dict(voice=0.3, music=0.24, bass=0.24, drums=0.42)     # the peak of a part drawn at full height, for a song at web.LEVEL
PART_FINE = 100        # columns a second kept of a song's parts
CLOSER, FINEST = (100, 1000), 1000       # columns a second a song can be had at by itself, and the most that is kept of it
MAP = 0.005            # seconds a song's map onto the Mixtape may be off
BANDS = dict(mid=670.0, high=6000.0)     # Hz a picture calls the mids and the highs
CLOSE = 0.004          # how far a drawn curve may be from the real one (0..1)

_LOCKS, _LOCK = {}, threading.Lock()


# ------------------------------------------------------------------ a song's waveform

def peaks(tid, path):
    """The highest the song's lows, mids and highs reach, FINE times a second -> (3, n) uint8, the square root of 0..1."""
    return _kept(tid, path, f"{int(tid)}.npz", _measure)


def part_peaks(tid, path):
    """The highest each of its parts reaches, PART_FINE times a second -> (4, n) uint8, the square root of 0..1."""
    def measure(src):
        y = X.read(tid, src, 0.0, _length(src))
        h = C.SR // PART_FINE
        with CORES.one():
            y = np.abs(y[:, :y.shape[1] // h * h]).reshape(len(X.PARTS), 2, -1, h).max((1, 3))
            return np.round(255 * np.sqrt(np.clip(y, 0, 1))).astype(np.uint8)
    return _kept(tid, path, f"{int(tid)}-parts.npz", measure, C.DATA_DIR / "stems" / f"t{int(tid)}" / "meta.json")


def _length(src):
    import soundfile as sf
    try:
        return sf.info(str(src)).duration
    except Exception:                                  # (a kind of file soundfile can't open)
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)], capture_output=True, text=True, check=True).stdout)


def _kept(tid, path, name, measure, *also):
    st = [f.stat() for f in (keycheck.song_file(path), *also)]
    on, f = np.array([v for x in st for v in (x.st_mtime_ns, x.st_size)]), C.DATA_DIR / DIR / "peaks" / name
    with _LOCK:
        lock = _LOCKS.setdefault(str(f), threading.Lock())
    with lock:                                         # (two who ask at once: worked out once)
        try:
            with np.load(f) as d:
                if np.array_equal(d["on"], on):
                    return d["peaks"]
        except (OSError, ValueError, KeyError):
            pass
        was = JOB.set(JOB.get() or PICTURE)
        try:
            x = measure(keycheck.song_file(path))
        finally:
            JOB.reset(was)
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".part")
        with open(tmp, "wb") as o:
            np.savez(o, on=on, peaks=x)
        tmp.replace(f)
        return x


def _measure(src, fine=FINE):
    with CORES.one():
        return _measured(src, fine)


def _measured(src, fine):
    from scipy.signal import butter, sosfilt
    y = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "1", "-i", str(src), "-map", "0:a:0", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                                     capture_output=True, check=True).stdout, np.float32)
    h, lo, hi = SR // fine, N.CUT_HZ[1], N.SHELF_HZ
    y, out = np.pad(y, (0, -len(y) % h)), []
    for f, kind in ((lo, "low"), ((lo, hi), "band"), (hi, "high")):
        out.append(np.abs(sosfilt(butter(2, f, btype=kind, fs=SR, output="sos"), y)).reshape(-1, h).max(1))
    return np.round(255 * np.sqrt(np.clip(out, 0, 1))).astype(np.uint8)


# ------------------------------------------------------------------ a join

def view(p, feats, paths, trim=0.0):
    """p: preview.place()'s. paths: {track: its file}. trim: dB the whole preview is turned up by. -> what the page draws, every time in
    seconds into the preview"""
    ids = [p["songs"][k]["track"] for k in "ab"]
    with Pool(2) as pool:                # (the first time each has to be read)
        waves = list(pool.map(lambda t: peaks(t, paths[t]), ids))
    t = _times(p)
    out = {k: _side(p, k, feats[i], w, trim) for k, i, w in zip("ab", ids, waves)}
    for what, curves in (("level", P.volumes(p, t)), ("bass", P.lows(p, t))):
        for k, y in zip("ab", curves):
            out[k][what] = _points(t, y)
    if not P.in_parts(p):                              # (the mids and highs only where something is done to them)
        for band, hz in BANDS.items():
            got = desk.tones(p, t, hz) if set(p["join"].get("controls") or ()) & {"am", "ah", "ahp", "alp"} else ()
            for k, y in zip("ab", got):
                if y.min() < 0.97:
                    out[k][band] = _points(t, y)
    # where each control stands along the overlap, and half a second past its ends
    out["desk"] = {k: _points(t, y) for k, y in _stands(p, t).items()}
    if P.in_parts(p):
        out["lanes"] = _lanes(p, ids, paths, trim, t)
    # (the line may count two of the first song's beats as one, for the sake of a song before it: here it is as that song counts)
    swap, T = P.handover(p), np.array(p["line"]) / [1, p["songs"]["a"]["count"]]
    tempo = [[0.0, _tempo(T, 0.0)], *(x for x in T if 0 < x[0] < p["secs"]), [p["secs"], _tempo(T, p["secs"])]]
    return dict(rate=RATE, **out, swap=swap and [_s(v) for v in swap], tempo=[[_s(s), round(float(v), 2)] for s, v in tempo])


def _stands(p, t):
    if P.in_parts(p):
        return {k: desk.stands(*g) for k, g in X.gains(p, t).items()}
    return desk.curves(p, t)["v"] if p["join"].get("controls") else {}


def _lanes(p, ids, paths, trim, t):
    """Each part of both songs: {part, a, b: dict(peaks: a column each, level: how loud the join makes it, as points), at: the second it
    changes hands, squeeze: (from, to) where the drums are narrowed, or None}"""
    H, G, out, around = p["join"]["hand"], X.gains(p, t), [], p["join"].get("bridge")
    if around:                                         # (the new song's bars that go round, in the place of its own music)
        G["music"] = G["music"][0], np.maximum(G["music"][1], X.bridge_level(p, t))
    with Pool(2) as pool:
        waves = list(pool.map(lambda i: part_peaks(i, paths[i]), ids))
    at = np.arange(int(np.ceil(round(p["secs"] * RATE, 2)))) / RATE
    for n, part in enumerate(X.PARTS):
        lane = dict(part=part, at=_s(X.seconds(p, X.at(H[part]))))
        for q, k in enumerate("ab"):
            lo, hi = p["heard"][k]
            s = P.song_second(p, k, at)
            if around and q and part == "music":
                s = np.where((at >= p["over"][0]) & (at < p["over"][1]), X.bridge_second(p, at), s)
            i, on, top, w = np.floor(s * PART_FINE).astype(int), (at + 1 / RATE > lo) & (at < hi), np.zeros(len(at)), waves[q][n]
            for j in range(PART_FINE // RATE):
                ok = on & (i + j >= 0) & (i + j < len(w))
                top[ok] = np.maximum(top[ok], w[(i + j)[ok]])
            top = (top / 255) ** 2 * p["songs"][k]["gain"] * 10 ** (trim / 20) / PART_FULL[part]
            lane[k] = dict(peaks=np.round(255 * np.minimum(1, top)).astype(int).tolist(), level=_points(t, G[part][q]))
        out.append(lane)
    got = X.squeeze(p)
    out[-1]["squeeze"] = got and [_s(got[0]), _s(got[-1])]
    return out


def _s(v):
    return round(float(v), 3)


def _tempo(T, t):
    return float(np.interp(t, T[:, 0], T[:, 1]))


def _side(p, k, f, wave, trim):
    lo, hi = p["heard"][k]
    at = np.arange(int(np.ceil(round(p["secs"] * RATE, 2)))) / RATE
    i = np.floor(P.song_second(p, k, at) * FINE).astype(int)
    on = (at + 1 / RATE > lo) & (at < hi)
    top = np.zeros((3, len(at)))
    for n in range(FINE // RATE):
        j = i + n
        ok = on & (j >= 0) & (j < wave.shape[1])
        top[:, ok] = np.maximum(top[:, ok], wave[:, j[ok]])
    top = (top / 255) ** 2 * p["songs"][k]["gain"] * 10 ** (trim / 20) / np.array(FULL)[:, None]
    heard = lambda v: _runs(np.arange(lo, hi, 0.02), lambda t: v(P.song_second(p, k, t)), hi)
    voice = _voice(f)
    return dict(peaks=np.round(255 * np.minimum(1, top)).astype(int).T.tolist(), **{"from": _s(max(0, lo)), "to": _s(min(p["secs"], hi))},
                bars=[[_s(s), int(n) + 1] for s, n in p["lines"][k]], beats=[_s(s) for s in p["beats"][k]],
                parts=[{"from": a, "to": b, "name": x} for a, b, x in heard(lambda s: _parts(f, s))],
                voice=None if voice is None else [[a, b] for a, b, _ in heard(voice)])


def _runs(t, what, end):
    """[(from, to, value)] where what(t) stays the same; nothing where it is None."""
    v, out = what(t), []
    for s, x in zip(t, v):
        if out and out[-1][2] == x:
            continue
        if out:
            out[-1][1] = _s(s)
        out.append([_s(s), _s(end), x])
    return [r for r in out if r[2] is not None and r[1] > r[0]]


def _parts(f, s):
    """The name of the part of the song at each of these seconds of it, or None."""
    out = np.full(len(s), None, object)
    for a, b, x in f["secs"] or []:
        out[(s >= a) & (s < b)] = LABELS.get(x, x).capitalize()
    return out


def _voice(f):
    """f(seconds of the song) -> True where somebody sings, None where not; or None: not known."""
    if not f["voice_known"]:
        return None
    b, v = np.array(f["bars"]), np.array(f["rows"]["voice"]) > N.SINGING
    return lambda s: np.where((s >= b[0]) & (s < b[-1]) & v[np.clip(np.searchsorted(b, s, "right") - 1, 0, len(v) - 1)], True, None)


def _times(p):
    """The seconds a blend's curves are read at: close together where they move."""
    (s, e), win = p["over"], P.handover(p)
    t = [np.linspace(s, e, 400), np.array([0.0, s - 0.005, s, s + 0.005, e, p["secs"]])] + ([np.linspace(*win, 60)] if win else [])
    if P.in_parts(p):                                  # (the parts change on a line: both sides of each)
        t += [float(X.seconds(p, b)) + np.array([-X.CUT_S, -X.CUT_S / 2, 0.0]) for v in X.PARTS for b in p["join"]["hand"][v]]
        if p.get("bars") is None:
            t += [X.own_line(p) + np.array([-X.CUT_S, 0.0])]
    if desk.moved(p) or p["join"]["blend"] == "echo":  # (a take may climb in steps, and what was played by hand goes anywhere)
        t += [np.linspace(P._echo_start(p)[0] if p["join"]["blend"] == "echo" else s, e, 2400)]
    return np.unique(np.clip(np.concatenate(t), 0, p["secs"]))


def _points(t, y):
    """The fewest of these points whose straight lines stay within CLOSE of all of them."""
    keep, todo = {0, len(t) - 1}, [(0, len(t) - 1)]
    while todo:
        i, j = todo.pop()
        if j - i < 2:
            continue
        off = np.abs(y[i:j + 1] - np.interp(t[i:j + 1], [t[i], t[j]], [y[i], y[j]]))
        k = int(off.argmax())
        if off[k] > CLOSE:
            keep.add(i + k)
            todo += [(i, i + k), (i + k, j)]
    return [[_s(t[i]), round(float(y[i]), 3)] for i in sorted(keep)]


# ------------------------------------------------------------------ a whole song

def shape(f, bands=None):
    """bands: its lows, mids and highs in dB, second by second (features' curve): for a song without bars."""
    dur = f["duration"]
    if f["rows"] is not None:
        at, db = f["bars"][:-1], f["rows"].get("bands")
    else:
        at, db = [float(s) for s in range(0, int(np.ceil(dur)), COLUMN)], None
        if bands:
            x = 10 ** (np.array(bands) / 10)
            db = [[10 * np.log10(np.mean(b[int(s):int(s) + COLUMN]) + 1e-10) - f["loudness"] if s < len(b) else -90.0 for s in at] for b in x]
    cols = [] if not db else np.round(255 * np.minimum(1, 10 ** ((np.array(db) - np.array(LOUD)[:, None]) / 20))).astype(int).T.tolist()
    t, voice = np.arange(0, dur, 0.05), _voice(f)
    return dict(secs=dur, bars=len(at) if f["rows"] is not None else 0, bands=cols, at=at, parts=[
        {"from": a, "to": b, "name": x} for a, b, x in _runs(t, lambda s: _parts(f, s), dur)],
        voice=None if voice is None else [[a, b] for a, b, _ in _runs(t, voice, dur)], rows=_rows(f))


def _rows(f):
    """How much there is of a song's voice, music, bass and drums in every bar, 0..99, for a picture of a whole woven Mixtape; None: not known."""
    R = f["rows"]
    if R is None or not f.get("prepared") or not R.get("bands") or R.get("voice") is None:
        return None
    mid = 10 ** ((np.array(R["bands"][1], float) - LOUD[1]) / 20)
    row = lambda x: np.round(99 * np.clip(np.array(x, float), 0, 1)).astype(int).tolist()
    return dict(voice=row(R["voice"]), music=row(mid), bass=row(R.get("deep") or np.ones(len(mid))), drums=row(R["drums"]))


# ------------------------------------------------------------------ all of it, close up

def lines(T):
    """T: timeline.timeline()'s. -> songs [{track, from, to, map: [[second, second of the song]]}]: straight between the points, two at one second where the
    song jumps (bars that go round); joins [{a, b, from, to}]; bars: every bar line, as the ear counts them"""
    line, zero, songs, bars = Tempo([(k, v) for k, _, v in T["tempo"]]), T["tempo"][0][1], [], []
    for n, s in enumerate(T["songs"]):
        S, X, pieces = P.beats_of(s, line, zero)
        at = []
        for s0, s1, v0 in pieces:
            i = np.flatnonzero((S >= v0 - 1e-6) & (S <= v0 + s1 - s0 + 1e-6))
            at += _straight(X[i], S[i] - v0 + s0)
        songs.append(dict(track=s["track"], **{"from": s["start"]["sec"], "to": s["end"]["sec"]}, map=[[round(float(a), 3), round(float(b), 3)] for a, b in at]))
        # (the bars are the old song's until the new one comes in, and then its)
        end = T["joins"][n]["start"]["sec"] - 0.05 if n < len(T["joins"]) else np.inf
        own = [m for m in s["markers"] if m[0] is not None and m[3] < end]
        every = max(1, int(round(1 / s["count"]))) if s["count"] < 1 else 1               # (a song at half the line's count: its bars are two of the ear's)
        for m in own:
            if m[0] % every == 0 and (not bars or m[3] > bars[-1] + 0.05):               # (where bars go round, one line is the last of them and the first)
                bars.append(round(m[3], 3))
    return dict(songs=songs, joins=[{"a": j["a"], "b": j["b"], "from": j["start"]["sec"], "to": j["end"]["sec"]} for j in T["joins"]], bars=bars)


def _straight(t, y):
    """The fewest of these points whose straight lines stay within MAP of all of them: [(t, y)]"""
    keep, todo = {0, len(t) - 1}, [(0, len(t) - 1)]
    while todo:
        i, j = todo.pop()
        if j - i < 2:
            continue
        off = np.abs(y[i:j + 1] - np.interp(t[i:j + 1], [t[i], t[j]], [y[i], y[j]]))
        k = int(off.argmax())
        if off[k] > MAP:
            keep.add(i + k)
            todo += [(i, i + k), (i + k, j)]
    return [(t[i], y[i]) for i in sorted(keep)]


def closer(tid, path, f, rate=100, lo=0.0, hi=1e6):
    """-> dict(rate, secs, from: the second of the song it begins at, bands: [low, mid, high]: base64 of a byte a column: its height for a song at web.LEVEL,
    as in a join's picture)"""
    import base64
    from .web import LEVEL
    if rate <= 100:
        w, fine = peaks(tid, path), FINE
    else:
        w, fine = _kept(tid, path, f"{int(tid)}-fine.npz", lambda src: _measure(src, FINEST)), FINEST
    k = fine // rate
    n = w.shape[1] // k
    i, j = max(0, min(n, int(np.floor(lo * rate)))), max(0, min(n, int(np.ceil(min(hi, 1e5) * rate))))
    w = w[:, i * k:max(i, j) * k].reshape(3, -1, k).max(2)
    top = (w / 255) ** 2 * 10 ** ((LEVEL - f["loudness"]) / 20) / np.array(FULL)[:, None]
    return {"rate": rate, "secs": round(f["duration"], 3), "from": round(i / rate, 3), "bands": [base64.b64encode(np.round(255 * np.minimum(1, b)).astype(np.uint8).tobytes()).decode() for b in top]}
