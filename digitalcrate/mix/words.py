"""The words of a vocal sample: where each begins, where its singing stops and where it has died away, for cutting it shorter.

    sample_words(rel)      a library vocal's words, with their text where it was transcribed (lyrics.py)
    words_of(y, voice, text)  the same of any audio"""
import json

import numpy as np

from .. import config as C
from . import core
from .core import _cache_output


def _band(y, lo=350, hi=1800):
    """The level of the voice's band, a value a ms."""
    from scipy.ndimage import gaussian_filter1d
    from scipy.signal import butter, sosfiltfilt
    y = np.asarray(y, np.float32)
    if len(y) < 200:
        return np.zeros(0)
    z = sosfiltfilt(butter(2, [lo, hi], btype="bandpass", fs=C.SR, output="sos").astype(np.float32), y)
    n = -(-len(z) // 44)
    z = np.pad(z, (0, n * 44 - len(z))).reshape(n, 44).astype(np.float64)
    return np.sqrt(gaussian_filter1d((z ** 2).mean(1), 8))


def _hiss(y):
    """The level where an s, a t or a breath is (3 to 12 kHz), a value a ms."""
    return _band(y, 3000, 12000)


def _consonant(e, hiss, s, lo, pk):
    """s (ms), where a word's vowel rises from, or the start of the consonant it is sung into: the hiss right before it, unless that is the end of the word
    before (it never falls quiet between them)."""
    a = max(lo, s - 170)
    if s - a < 10:
        return s
    top = a + int(np.argmax(hiss[a:s + 10]))
    ref = hiss[top]
    if ref < 0.06 * pk:
        return s
    quiet = hiss[a:s + 1] < 0.2 * ref
    q = np.flatnonzero(quiet[:top - a + 1])
    if not len(q) or quiet[top - a:].sum() > 60:           # (a t's closure is shorter)
        return s
    q = a + int(q[-1])
    return q if q < s and e[q:s + 1].max() < 0.35 * pk else s


SAMPLE_WORDS_V = 1


def _text(rel):
    """(what is sung in a sample, [[word, start s, end s]]) as it was transcribed, or (None, [])."""
    con = core._db()
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name='words'").fetchone():
        return None, []
    r = con.execute("SELECT w.text, w.words FROM words w JOIN samples s ON s.id=w.sample_id WHERE s.path=?", (rel,)).fetchone()
    try:
        ws = [[str(w).strip(), float(a), float(b)] for w, a, b in json.loads(r[1] or "[]")] if r else []
    except (TypeError, ValueError):
        ws = []
    return (r[0] or None) if r else None, sorted((w for w in ws if w[0] and w[2] > w[1]), key=lambda w: w[1])


def words_of(y, voice, text=()):
    """y (2, n): a vocal; voice: (seconds a frame, Hz a frame, 0 unvoiced); text: [[word, start, end]] when it is known. A known word is a word; else a
    stretch of singing between two dips is. -> [dict(a, b, tail (s), note, held (s), into, out, text)]"""
    from ..ableton import _vsegs
    n, e = y.shape[1], _band(y.mean(0))
    if not len(e):
        return []
    hop, f0 = voice
    f0 = np.asarray(f0, float)
    if text:
        base = [[int(a * 1000), int(b * 1000), w] for w, a, b in text if a * 1000 < len(e) - 30]
    else:
        base = []
        for a, b in _vsegs(y, 10 ** 6, 0.08, voice) if np.any(f0 > 0) else []:
            a, b = a // 44, b // 44
            if base and a - base[-1][1] < 60 and e[base[-1][1] - 30:a + 30].min() > 0.35 * min(e[base[-1][0]:base[-1][1]].max(), e[a:b].max()):
                base[-1][1] = b            # (sung on without a dip: one word)
            else:
                base.append([a, b, None])
    loud, hiss, out = np.percentile(e, 97), _hiss(y.mean(0)), []
    for i, (a, b, w) in enumerate(base):
        lo = max(0, a - 200, (base[i - 1][0] + base[i - 1][1]) // 2 if i else 0)
        hi = min(len(e), (base[i + 1][0] + base[i + 1][1]) // 2 if i + 1 < len(base) else len(e))
        b = max(b, a + 40)
        peak = a + int(np.argmax(e[a:min(b + 100, hi)])) if min(b + 100, hi) > a else a
        pk = e[peak]
        if pk < 0.1 * loud:
            continue
        s = lo + int(np.argmin(e[lo:max(lo + 1, min(peak, a + 80))]))                 # the quietest place just before it
        rise = np.flatnonzero(e[s:peak + 1] < max(0.1 * pk, 1.05 * e[s]))            # and the last one still as quiet
        s = max(0, s + (int(rise[-1]) if len(rise) else 0) - 10)
        s = _consonant(e, hiss, s, lo, pk)
        nx = base[i + 1][0] + 80 if i + 1 < len(base) else hi
        t = max(peak, b - 150)
        q = t + int(np.argmin(e[t:max(t + 1, min(nx, hi))]))                           # the quietest before the next
        off = np.flatnonzero(e[t:q + 1] < 0.25 * pk)
        gone = np.flatnonzero(e[t:q + 1] < 0.056 * pk)
        end, tail = t + int(off[0]) if len(off) else q, t + int(gone[0]) + 15 if len(gone) else q
        z = f0[int(s / 1000 / hop):max(int(s / 1000 / hop) + 1, int(np.ceil(end / 1000 / hop)))]
        mi = np.where(z > 0, 69 + 12 * np.log2(np.maximum(z, 1) / 440), np.nan)
        got = mi[~np.isnan(mi)]
        held = 0
        for back in range(1, len(got) + 1):                                          # how long its last note is held
            if np.ptp(got[-back:]) > 1.0:
                break
            held = back
        ms = lambda x: round(min(x * 44, n) / C.SR, 4)
        out.append(dict(a=ms(s), b=ms(end), tail=ms(max(tail, end)), note=round(float(np.median(got)), 2) if len(got) > 2 else None, held=round(held * hop, 2),
                        into=bool(e[s] < 0.18 * pk), out=bool(e[min(tail, len(e) - 1)] < 0.18 * pk or tail >= len(e) - 40), text=w))
    return out


def sample_words(rel):
    """A vocal in the library -> {secs, words: words_of() with a, b and tail as fractions of the file (as a one-shot's trim is), text: all of it}. Kept in
    the Mashup's cache, by the file and its transcription."""
    import hashlib
    import soundfile as sf
    from ..ableton import _file_contour
    f = (C.LIB_ROOT / str(rel)).resolve()
    if C.LIB_ROOT.resolve() not in f.parents or not f.is_file():
        raise ValueError("that sample can't be found")
    text, ws = _text(str(rel))
    h = hashlib.sha1(json.dumps([SAMPLE_WORDS_V, str(rel), f.stat().st_mtime, ws]).encode()).hexdigest()[:16]
    keep = core.CACHE / f"words-{h}.json"
    try:
        return json.loads(keep.read_text())
    except (OSError, ValueError):
        pass
    y, sr = sf.read(str(f), dtype="float32", always_2d=True)
    if sr != C.SR:
        from scipy.signal import resample_poly
        y = resample_poly(y, C.SR, sr, axis=0)
    y = y.T.astype(np.float32)
    secs = y.shape[1] / C.SR
    words = words_of(y, _file_contour(str(rel)), ws)
    for w in words:
        w.update({k: round(w[k] / secs, 5) for k in ("a", "b", "tail")})
    out = dict(secs=round(secs, 3), words=words, text=text)
    core.CACHE.mkdir(parents=True, exist_ok=True)
    with _cache_output(keep) as tmp:
        tmp.write_text(json.dumps(out))
    return out
