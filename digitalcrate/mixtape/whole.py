"""The whole Mixtape as sound, in pieces: every join with what lies around it, and what is left of a long song by itself. A piece is made
as a preview is (preview.sides), so what you hear here is what you heard there. Two pieces that follow one another are the same song at
the place where they meet. There each may be some ms off the clock (preview.onto: ALONE_MS), so a piece starts LEAD seconds early and goes on for LAP
past its end: the next one is moved to where the two are most alike (meet), and takes over in FADE seconds. mixtape.js does the same as it plays.

    pieces(x, T, feats, clip)     where they lie: [dict(at, end: seconds of the Mixtape, join: which, or None; song: which)]
    sound(x, T, feats, piece, get)    one of them -> (2, n) float32, from its lead to LAP past its end
    near(x, T, got, t, secs)      a short stretch from second t on, to be heard while its piece is made; nearby() its sound, laid out as a piece's
    meet(a, b)                    where b takes over from a: (samples into b, how alike they are)
    tame(y, most)                 no peak over that, by turning down a moment around it
    write(out, files)             the pieces' files as one, a little at a time; louder(f, out, gain): and that much louder
"""
import numpy as np

from . import numbers as N, preview as P
from .preview import SR
from .timeline import Tempo

FADE = 0.03            # seconds over which one piece takes over from the other
LEAD, LAP = 0.032, 0.15        # seconds a piece has of what comes before it, and after
NEAR, PAD = 4.0, 0.8   # the least seconds of a short stretch, and what is worked out around it so that filters and tame() have come to rest
SOLO = 25.0            # seconds a song is by itself between two joins from which that is a piece of its own


def pieces(x, T, reach):
    """x: the Mixtape as judged; T: its timeline; reach: [(start, end)], the seconds the preview of every join covers."""
    line, zero, js, out = Tempo([(k, v) for k, _, v in T["tempo"]]), T["tempo"][0][1], T["joins"], []

    def on_a_bar(n, t):
        """The place near second t to go from one piece to the next: half a beat before a bar line of song n, where little happens."""
        marks = [m for m in T["songs"][n]["markers"] if m[0] is not None]
        if not marks:
            return t
        m = min(marks, key=lambda m: abs(m[3] - t))
        return line.sec(m[2] - 0.5) + zero
    at = 0.0
    for n, j in enumerate(js):
        if n + 1 == len(js):
            lo, hi = reach[n][1], T["length"]
        else:
            lo, hi = reach[n][1], reach[n + 1][0]
        if not n and reach[0][0] > SOLO:
            end = on_a_bar(0, reach[0][0])
            out.append(dict(at=0.0, end=end, join=None, song=0))
            at = end
        if hi - lo >= SOLO:
            end = on_a_bar(n + 1, lo)
            out.append(dict(at=at, end=end, join=n, song=n))
            at = end if n + 1 == len(js) else on_a_bar(n + 1, hi)
            out.append(dict(at=end, end=T["length"] if n + 1 == len(js) else at, join=None, song=n + 1))
        else:
            end = T["length"] if n + 1 == len(js) else on_a_bar(n + 1, (j["end"]["sec"] + js[n + 1]["start"]["sec"]) / 2)
            out.append(dict(at=at, end=end, join=n, song=n))
            at = end
    return out


def lead(piece):
    """The seconds a piece starts early."""
    return min(LEAD, piece["at"])


def meet(a, b):
    """a: what follows the end of a piece, b: the next one from its start, [2, n] both -> (the sample of b that sounds as a's first does, how alike
    they are there, 0..1)"""
    from scipy.signal import correlate
    m = 2 * int(LEAD * SR)
    x, y = a.sum(0).astype(float), b.sum(0).astype(float)
    n = min(len(x), len(y) - m)
    if n < int(FADE * SR) or not x.any():
        return min(m // 2, max(0, b.shape[1] - 1)), 0.0
    x, y = x[:n], y[:n + m]
    power = np.cumsum(np.r_[0.0, y ** 2])
    r = correlate(y, x, "valid", "fft") / np.sqrt((x ** 2).sum() * (power[n:] - power[:-n]) + 1e-9)
    k = int(np.argmax(r - 0.05 * np.abs(np.arange(len(r)) / (m / 2) - 1)))          # (of two as alike, the one nearer the clock)
    return k, float(np.clip(r[k], 0, 1))


def over(n, r):
    """(old, new): what each is turned to over the n samples in which one takes over, as loud all the way where they are that much alike."""
    w = np.linspace(0, 1, n, dtype=np.float32)
    even = np.sqrt((1 - w) ** 2 + w ** 2 + 2 * r * w * (1 - w))
    return (1 - w) / even, w / even


def sound(x, T, feats, piece, get, early=None, lap=LAP):
    t0, t1 = piece["at"] - (lead(piece) if early is None else early), min(piece["end"] + lap, T["length"])
    if piece["join"] is not None:
        j = T["joins"][piece["join"]]
        return P.mix(P.sides(x, feats, j["a"], j["b"], get, span=(j["start"]["sec"] - t0, t1 - j["end"]["sec"]), T=T))
    s, line = T["songs"][piece["song"]], Tempo([(k, v) for k, _, v in T["tempo"]])
    S, X, turns = P.beats_of(s, line, T["tempo"][0][1])
    y, _ = P.onto(P.rounds(lambda a, b: get(s["track"], a, b), turns), S, X, t0, t1, "out", True, s["semis"], False, t1)
    return y * np.float32(10 ** (float(next(v.get("gain") or 0 for v in x["songs"] if v["track"] == s["track"])) / 20))


def near(x, T, got, t, secs):
    """got: pieces(). -> dict(at, end, join, song): what to make for the seconds from t on. It ends where its piece does; so close to the end of one
    it is taken from the next, where only the song they share is heard, else it starts a little before t."""
    t = float(np.clip(t, 0, T["length"] - 0.05))
    k = next((i for i, p in enumerate(got) if t < p["end"]), len(got) - 1)
    p, at = got[k], t
    if p["end"] - t < NEAR and k + 1 < len(got):
        if p["join"] is None or t > T["joins"][p["join"]]["end"]["sec"] + 0.1:
            p = got[k + 1]
        else:
            at = max(p["at"], p["end"] - NEAR)
    return dict(at=at, end=min(p["end"], max(at + NEAR, t + secs)), join=p["join"], song=p["song"])


def nearby(x, T, feats, q, get):
    """The sound of near()'s stretch, tamed later: (2, n) from its lead - PAD to LAP + PAD past its end (nearer at the ends of the Mixtape), and the samples to cut
    off the front."""
    t0, t1 = q["at"] - lead(q), min(q["end"] + LAP, T["length"])
    u0, u1 = max(0.0, t0 - PAD), min(t1 + PAD, T["length"])
    n = q["join"]
    if n is not None:
        j, e = T["joins"][n], x["joins"][n]
        s, z = j["start"]["sec"], j["end"]["sec"]
        if u0 >= z and j["on"] or u1 <= s:                                    # (one song alone after all)
            n, q = None, dict(q, join=None, song=n + (u0 >= z))
        else:
            # (what goes by the bars and echoes before it is made from where those begin)
            back = s - 30 if e["blend"] == "echo" or e.get("bridge") or e["hand"] and not j["on"] else u0
            a0, a1 = max(0.0, min(u0, back, max(s, z - 0.5) if z > s else s)), max(u1, min(s + 0.5, T["length"]), z + 0.05 if back < u0 else 0)
            y = P.mix(P.sides(x, feats, j["a"], j["b"], get, span=(s - a0, a1 - z), T=T))
            i = int(round((u0 - a0) * SR))
            return y[:, i:i + int(round((u1 - u0) * SR))], int(round((t0 - u0) * SR))
    y = sound(x, T, feats, dict(q, at=u0, end=u1), get, 0.0, 0.0)
    return y, int(round((t0 - u0) * SR))


def tame(y, most):
    """y with no peak over most (dBTP), turned down as smoothly as can be for a moment around each that is."""
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    from scipy.signal import resample_poly
    top, step = 10 ** (most / 20), 441
    if np.abs(y).max(initial=0.0) <= top * 10 ** (-3 / 20):              # (between samples it is a few dB more at the most)
        return y
    n = -(-y.shape[1] // step)
    # (only where it is loud: elsewhere nothing comes near)
    loud = maximum_filter1d(np.pad(np.abs(y).max(0), (0, n * step - y.shape[1])), 65, mode="constant").reshape(n, step).max(1) > top * 10 ** (-3 / 20)
    peak = np.zeros(n)
    peak[loud] = [np.abs(resample_poly(y[:, max(0, i * step - 32):(i + 1) * step + 32], 4, 1, axis=1)).max(initial=0.0) for i in np.flatnonzero(loud)]
    if peak.max() <= top:
        return y
    w = int(0.5 * SR / step)
    down = uniform_filter1d(maximum_filter1d(np.maximum(0, np.log(np.maximum(peak, 1e-9) / top)), 2 * w + 1, mode="nearest"), 2 * (w // 2) + 1, mode="nearest")
    return y * np.exp(-np.interp(np.arange(y.shape[1]), (np.arange(n) + 0.5) * step, down)).astype(np.float32)


def write(out, files):
    """files: (a piece's file, its lead, the seconds from there to where the next one takes over), one after the other -> out, a 24-bit WAV; and its
    true peak, dBTP."""
    import soundfile as sf
    from ..master import _true_peak
    n, tail, top = int(FADE * SR), None, -200.0
    with sf.SoundFile(out, "w", SR, 2, "PCM_24", format="WAV") as o:
        for f, early, secs in files:
            with sf.SoundFile(f) as s:
                at = int(round(early * SR))
                left = int(round(secs * SR))
                if tail is not None:
                    at, r = meet(tail.T, s.read(len(tail) + 2 * at, dtype="float32", always_2d=True).T)
                    old, new = over(n, r)
                s.seek(at)
                while left > 0:
                    y = s.read(min(left, 30 * SR), dtype="float32", always_2d=True)
                    if not len(y):
                        break
                    left -= len(y)
                    if tail is not None:
                        m = min(n, len(tail), len(y))
                        y[:m] = tail[:m] * old[:m, None] + y[:m] * new[:m, None]
                        tail = None
                    top = max(top, _true_peak(y.T, 10 * SR))
                    o.write(y)
                tail = s.read(int(LAP * SR) - 2 * int(LEAD * SR), dtype="float32", always_2d=True)
    return top


def louder(f, out, gain):
    """f, that much louder -> out"""
    import soundfile as sf
    with sf.SoundFile(f) as s, sf.SoundFile(out, "w", s.samplerate, 2, "PCM_24", format="WAV") as o:
        for y in s.blocks(30 * SR, dtype="float32", always_2d=True):
            o.write(y * np.float32(gain))
