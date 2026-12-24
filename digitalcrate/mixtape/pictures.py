"""Pictures of songs and of joins, as numbers for the page to draw.

    view(p, feats, paths, trim)   a join: both songs' waveforms on the preview's clock, before the blend, and the blend as curves
    shape(f, bands)               a whole song, a column a bar
    peaks(track, path)            a song's waveform in three bands, worked out once and kept in _data/mixtape/peaks

Nothing about a join is worked out here: where everything lies is preview.place()'s, the blend's curves are preview.volumes(),
lows() and handover(), which the sound is made with. A waveform is the song's own, read off at the second of it that is heard.
"""
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .. import config as C, keycheck
from ..sections import LABELS
from . import numbers as N, preview as P
from .features import DIR

RATE = 50              # columns a second in a join's picture
FINE = 200             # ... and in what is kept of a song (a column is the highest of the four or so it covers)
SR = 20000             # Hz it is read at (FINE goes into it a whole number of times)
FULL = (0.5, 0.7, 0.45)      # the peak drawn at full height in the lows, mids and highs, for a song at web.LEVEL
LOUD = (1.0, 3.0, -3.0)       # dB against its song's loudness drawn at full height in a whole song's picture, the same three
COLUMN = 2             # seconds of a column where a song has no bars
CLOSE = 0.004          # how far a drawn curve may be from the real one (0..1)

_LOCKS, _LOCK = {}, threading.Lock()


# ------------------------------------------------------------------ a song's waveform

def peaks(tid, path):
    """The highest the song's lows, mids and highs reach, FINE times a second -> (3, n) uint8, the square root of 0..1."""
    st = keycheck.song_file(path).stat()
    on, f = np.array([st.st_mtime_ns, st.st_size]), C.DATA_DIR / DIR / "peaks" / f"{int(tid)}.npz"
    with _LOCK:
        lock = _LOCKS.setdefault(str(f), threading.Lock())
    with lock:                                         # (two who ask at once: worked out once)
        try:
            with np.load(f) as d:
                if np.array_equal(d["on"], on):
                    return d["peaks"]
        except (OSError, ValueError, KeyError):
            pass
        x = _measure(keycheck.song_file(path))
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".part")
        with open(tmp, "wb") as o:
            np.savez(o, on=on, peaks=x)
        tmp.replace(f)
        return x


def _measure(src):
    from scipy.signal import butter, sosfilt
    y = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(src), "-map", "0:a:0", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                                     capture_output=True, check=True).stdout, np.float32)
    h, lo, hi = SR // FINE, N.CUT_HZ[1], N.SHELF_HZ
    y, out = np.pad(y, (0, -len(y) % h)), []
    for f, kind in ((lo, "low"), ((lo, hi), "band"), (hi, "high")):
        out.append(np.abs(sosfilt(butter(2, f, btype=kind, fs=SR, output="sos"), y)).reshape(-1, h).max(1))
    return np.round(255 * np.sqrt(np.clip(out, 0, 1))).astype(np.uint8)


# ------------------------------------------------------------------ a join

def view(p, feats, paths, trim=0.0):
    """p: preview.place()'s. paths: {track: its file}. trim: dB the whole preview is turned up by. -> what the page draws, every time in
    seconds into the preview"""
    ids = [p["songs"][k]["track"] for k in "ab"]
    with ThreadPoolExecutor(2) as pool:                # (the first time each has to be read)
        waves = list(pool.map(lambda t: peaks(t, paths[t]), ids))
    t = _times(p)
    out = {k: _side(p, k, feats[i], w, trim) for k, i, w in zip("ab", ids, waves)}
    for what, curves in (("level", P.volumes(p, t)), ("bass", P.lows(p, t))):
        for k, y in zip("ab", curves):
            out[k][what] = _points(t, y)
    # (the line may count two of the first song's beats as one, for the sake of a song before it: here it is as that song counts)
    swap, T = P.handover(p), np.array(p["line"]) / [1, p["songs"]["a"]["count"]]
    tempo = [[0.0, _tempo(T, 0.0)], *(x for x in T if 0 < x[0] < p["secs"]), [p["secs"], _tempo(T, p["secs"])]]
    return dict(rate=RATE, **out, swap=swap and [_s(v) for v in swap], tempo=[[_s(s), round(float(v), 2)] for s, v in tempo])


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
        voice=None if voice is None else [[a, b] for a, b, _ in _runs(t, voice, dur)])
