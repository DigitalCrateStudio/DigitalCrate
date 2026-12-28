"""Whole words in a vocal: where each begins, where its singing stops and where it has died away.

    whole_words(y, segs, notes, spans)   a chopper's: of the syllables found in its material (ableton._vsegs), those that start from quiet and die away,
                                         each from where it rises to where it is gone -> [[a, b, note, which of segs]] samples
    word_feel(y)                         how long after its start a word's vowel is felt, and how loud the word is (the page: slicetune.js wordFeel)
    word_gain(level, levels)             the gain that evens a word with the others (wordGain)
    word_vel(v, acc_amt)                 a word's strength as a gain (wordVel)
    word_hits(runs, nxt, lead_of)        when a pass's words start and stop (wordHits)
    word_bars(track, bar0, n, bars)      the bars of a song a words chopper's deal takes: near those drawn, with enough whole words (dice.pick, words)
    sample_words(rel)                    a library vocal's words, with their text where it was transcribed (lyrics.py), for cutting it shorter

A word sung softly into (an s, a breath of an h) starts well before it is felt: 16 to 140 ms, a different time for each. Played on the step it drags,
so a word is played that much early (its lead)."""
import json

import numpy as np

from .. import config as C
from . import core, dice
from .core import _cache_output

WORD_CUT = 0.04     # s: a word's fade where the next one cuts it off (a hard stop is heard as a click of the tongue)
WORD_END = 0.01     # s: its fade at its own end
WORD_LEAD = 0.2     # s: a word is played at most this early
WORD_LEVEL = 0.35   # s: how much of a word says how loud it is
WORD_FELT = 0.25        # s: the vowel is looked for in this much of it
WORD_MIN, WORD_MAX = 0.14, 0.85     # s: a chopper's words
WORD_HELD = 0.35         # s: a note held this steadily and as long is a held note


# ---------------------------------------------------------------- how a word is played (static/slicetune.js: keep them together)

def word_feel(y, sr=None):
    """y: a word's own audio (channels, n), before Tune. The vowel's band (350 to 1800 Hz, two one-pole filters a side) in steps of 4 ms: the word is
    felt where it first comes to half the level of its loudest within WORD_FELT. -> (lead s, level: RMS of its first WORD_LEVEL)"""
    from scipy.signal import lfilter
    sr = sr or C.SR
    m = np.asarray(y, np.float64)
    m = (m if m.ndim == 1 else m.mean(0))[:int(WORD_LEVEL * sr)]
    if not len(m):
        return 0.0, 0.0
    level = float(np.sqrt(np.mean(m ** 2)))
    hp, lp, h = np.exp(-2 * np.pi * 350 / sr), 1 - np.exp(-2 * np.pi * 1800 / sr), max(1, int(np.floor(0.004 * sr + 0.5)))
    z = m
    for _ in range(2):
        z = lfilter([hp, -hp], [1, -hp], z)
        z = lfilter([lp], [1, lp - 1], z)
    k = min(len(z) // h, int(WORD_FELT / 0.004))
    if k < 3:
        return 0.0, level
    e = (z[:k * h] ** 2).reshape(k, h).mean(1)
    e = np.convolve(np.r_[e[0], e, e[-1]], [0.25, 0.5, 0.25], "valid")
    top = float(e.max())
    return (min(WORD_LEAD, int(np.argmax(e >= 0.25 * top)) * h / sr) if top > 0 else 0.0), level


def word_gain(level, levels):
    z = sorted(x for x in levels if x > 0)
    if not z or level <= 0:
        return 1.0
    n = len(z) >> 1
    return float(min(2.0, max(0.5, (z[n] if len(z) % 2 else (z[n - 1] + z[n]) / 2) / level)))


def word_vel(v, acc_amt=50):
    """v: 1 to 127, 100 as it is, or None; acc_amt: the Accent, 50 as written, 0 all alike, 100 twice as far apart."""
    return 1.0 if v is None else min(1.6, max(0.15, 1 + (float(v) - 100) / 100 * float(acc_amt) / 50))


def word_hits(runs, nxt, cyc, lead_of):
    """runs: a pass's hits (chop_runs); nxt: the next pass's first hit, or None; lead_of(j): chop j's lead (s). A reversed word swells to its end, so it
    isn't played early: it ends where the next begins. -> [dict(s0, L, j, f, lead, after: the lead of the word that starts where this one ends, or None)]"""
    from .slicetune import skip_fx_of
    early = lambda r: 0.0 if skip_fx_of(r[3], "reverse") else lead_of(r[2])
    out = []
    for i, r in enumerate(runs):
        n = runs[i + 1] if i + 1 < len(runs) else nxt
        at = r[0] + r[1] - (0 if i + 1 < len(runs) else cyc)
        out.append(dict(s0=r[0], L=r[1], j=r[2], f=r[3], lead=early(r), after=early(n) if n and n[0] == at else None))
    return out


# ---------------------------------------------------------------- where words are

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


def whole_words(y, segs, notes, spans, rise=0.1, fall=0.125, longest=WORD_MAX):
    """y (2, n); segs: [[a, b]] samples, notes: each one's or None; spans: [[a, b]] samples: the stretches of y that belong together (a chopper's
    bits: between two of them a silence was cut out). A word is kept when it starts under rise of its own peak (20 dB), or right at a cut silence, and
    has died away under fall of it (18 dB) within longest (s)."""
    e, out = _band(y.mean(0)), []
    if not len(e) or not segs:
        return out
    ts, loud, hiss = lambda s: int(s / 44), np.percentile(e, 97), _hiss(y.mean(0))
    for k, ((a, b), note) in enumerate(zip(segs, notes)):
        if note is None:
            continue
        lo, hi = next(((u, v) for u, v in spans if u - 9 <= a < v), (0, y.shape[1]))
        w = e[ts(a):ts(min(b + int(0.15 * C.SR), hi))][:350]
        if len(w) < 120 or w.max() < 0.35 * loud:
            continue
        pk, s = w.max(), ts(a)
        back = np.flatnonzero(e[max(ts(lo), s - 150) + 1:s + 1] < rise * pk)         # back to where it rises from
        on = np.flatnonzero(e[s:s + 80] < rise * pk)                                # or on to it, out of another's tail
        if len(back):
            s0 = max(ts(lo), s - 150) + 1 + int(back[-1])
        elif len(on):
            s0 = s + int(on[-1])
        elif s - ts(lo) < 40:
            s0 = ts(lo)
        else:
            continue
        if a - lo < 0.04 * C.SR and e[s0] > max(0.35, rise) * pk:                   # (its beginning was cut off with the silence)
            continue
        s0 = _consonant(e, hiss, s0, ts(lo), pk)
        t = s0 + int(np.argmax(e[s0:s0 + 350]))
        off = np.flatnonzero(e[t:min(t + int(longest * 1000) - 50, ts(hi) - 1)] < fall * pk)
        end = t + int(off[0]) + 25 if len(off) else ts(hi) if ts(hi) - t < 800 else None
        if end is not None and WORD_MIN <= (end - s0) * 44 / C.SR <= longest:
            out.append([s0 * 44, min(end * 44, hi), note, k])
    seen, uniq = set(), []
    for w in out:              # (two syllables of one word find the same one)
        if w[0] not in seen:
            seen.add(w[0])
            uniq.append(w)
    return uniq


WORDS_LOOSER = ((0.2, 0.2, 1.1), (0.4, 0.35, 1.5))    # rise, fall, longest: words out of a voice that sings on, where a loop has too few whole ones
WORDS_LOOP = 3


def loop_words(y, segs, notes, spans):
    """A loop's whole words; where it has fewer than WORDS_LOOP, the best cuts there are are added to them (from dip to dip: the voice sings on through),
    and with none at all its syllables as they are, so a chopper always has something to sing. -> [[a, b, note, which of segs, how clean 0..1]]"""
    out = [[*w, 1.0] for w in whole_words(y, segs, notes, spans)]
    for clean, tier in zip((0.5, 0.25), WORDS_LOOSER):
        if len(out) >= WORDS_LOOP:
            break
        for w in whole_words(y, segs, notes, spans, *tier):
            if all(min(w[1], o[1]) - max(w[0], o[0]) < 0.2 * min(w[1] - w[0], o[1] - o[0]) for o in out):
                out.append([*w, clean])
    return sorted(out) or [[a, b, note, k, 0.1] for k, ((a, b), note) in enumerate(zip(segs, notes))]


# ---------------------------------------------------------------- which bars of a song have them (a chopper's deal: dice.pick with words)

SONG_WORDS_V = 1
SONG_CHUNK = 40000 * 44  # samples: a song is read in stretches of 40 s, side by side
WORDS_ENOUGH = 5          # whole words in a loop's bars: no need to look further
WORDS_NEAR = 24           # bars either way looked at before the whole song is


def _peaks(e, f0, hop, loud):
    """A song's whole words at a glance, without the material's syllables: where the voice rises 20 dB to a peak and has died away 18 dB after it, sung
    all through. e: _band() of it, from second 0 of f0. -> [[start s, end s, note, held s]]"""
    from scipy.signal import find_peaks
    d, out = 20 * np.log10(np.maximum(e, 1e-6)), []
    for p in find_peaks(d, height=20 * np.log10(max(0.35 * loud, 1e-6)), prominence=18, distance=60)[0]:
        lo, hi = max(0, p - 700), min(len(e), p + int(WORD_MAX * 1000))
        a, b = np.flatnonzero(e[lo:p] < 0.1 * e[p]), np.flatnonzero(e[p:hi] < 0.125 * e[p])
        if not len(a) or not len(b):
            continue
        a, b = (lo + int(a[-1])) / 1000, (p + int(b[0]) + 25) / 1000
        z = f0[int(a / hop):int(b / hop) + 1]
        z = z[z > 0]
        if WORD_MIN <= b - a <= WORD_MAX and len(z) * hop > 0.4 * (b - a):
            mi = 69 + 12 * np.log2(z / 440)
            out.append([round(a, 3), round(b, 3), round(float(np.median(mi)), 1), round(_held(mi) * hop, 2)])
    return out


def _held(mi):
    """How many frames the longest note in a pitch line (MIDI) stays within a semitone."""
    best = i = 0
    for k in range(1, len(mi) + 1):
        while np.ptp(mi[i:k]) > 1.0:
            i += 1
        best = max(best, k - i)
    return best


def held_in(f0, hop, a, b):
    """How long (s) the longest note held in f0 (Hz a frame of hop s, 0 unvoiced) is between a and b."""
    z = np.asarray(f0[int(a / hop):int(b / hop) + 1], float)
    z = z[z > 0]
    return _held(69 + 12 * np.log2(z / 440)) * hop


def song_words(track, a=None, b=None):
    """The whole words of a song's vocals (the clean ones where it has them), in seconds of the song: [[start, end, note, held s]]; kept, by the file.
    a, b: only between these seconds, quickly, when the song's are not known yet. None while its pitch isn't tracked."""
    import hashlib
    import soundfile as sf
    from concurrent.futures import ThreadPoolExecutor
    from .render import contour, contour_ready
    from .vclean import vclean_file, vclean_ready
    from ..soundready import ready
    ready()                                                             # (it is read on several threads, also in a job)
    if not contour_ready(track):
        return None
    f = vclean_file(track) if vclean_ready(track) else core.DIR / f"t{int(track)}" / "vocals.flac"
    keep = core.CACHE / f"songwords-{hashlib.sha1(json.dumps([SONG_WORDS_V, int(track), f.name, f.stat().st_mtime]).encode()).hexdigest()[:16]}.json"
    try:
        got = json.loads(keep.read_text())
        return got if a is None else [w for w in got if w[0] >= a and w[1] <= b]
    except (OSError, ValueError):
        pass
    hop, f0 = contour(track)
    info = sf.info(str(f))
    if info.samplerate != C.SR:
        return None
    i = 0 if a is None else int(max(0, a - 0.5) * 1000) * 44
    end = info.frames if a is None else min(info.frames, int((b + 0.5) * C.SR))

    def level(at, pad=200 * 44):   # (a stretch of it, and a little more either side so its filter has settled)
        lo = max(i, at - pad)
        e = _band(sf.read(str(f), start=lo, stop=min(end, at + SONG_CHUNK + pad), dtype="float32", always_2d=True)[0].mean(1))
        return e[(at - lo) // 44:][:-(-min(SONG_CHUNK, end - at) // 44)]
    with ThreadPoolExecutor(4) as pool:
        e = np.concatenate([np.zeros(0), *pool.map(level, range(i, end, SONG_CHUNK))])
    if not len(e):
        return []
    t = i / C.SR
    got = [[round(w[0] * 44 / 44.1 + t, 3), round(w[1] * 44 / 44.1 + t, 3), *w[2:]] for w in _peaks(e, np.asarray(f0, float)[int(t / hop):], hop, np.percentile(e, 97))]
    if a is not None:
        return [w for w in got if w[0] >= a and w[1] <= b]
    core.CACHE.mkdir(parents=True, exist_ok=True)
    with _cache_output(keep) as tmp:
        tmp.write_text(json.dumps(got))
    return got


def _worth(ws):
    """What a loop's words are worth to a chopper: how many (six are plenty), how many different notes, the held ones."""
    return min(len(ws), 6) + 0.7 * min(len({round(w[2]) for w in ws}), 4) + min(sum(w[3] >= WORD_HELD for w in ws), 2)


def word_bars(track, bar0, n, bars):
    """Where in a song a chopper's loop of n bars best starts: at bar0 when it has WORDS_ENOUGH whole words there; else where it has most (_worth) within WORDS_NEAR
    bars of it, when that is WORDS_ENOUGH; else where the whole song has most, a near place before a far one. bars: the song's bar lines (s).
    -> (bar0, whole words there), words None when they can't be told yet"""
    nb, n = len(bars) - 1, max(1, min(int(n), len(bars) - 1))
    at = lambda b: float(np.interp(b, np.arange(nb + 1), bars))
    enough = lambda ws: len(ws) >= WORDS_ENOUGH and len({round(w[2]) for w in ws}) >= 3
    here = song_words(track, at(bar0), at(bar0 + n))
    if here is None or enough(here):
        return bar0, None if here is None else len(here)
    part = float(bar0) % 1

    def best(lo, hi):
        ws, top = song_words(track, *((at(lo), at(hi + n)) if lo > part or hi < nb - n else ())), None
        for b in np.arange(lo, hi + 1e-6):
            a, e = at(b), at(b + n)
            got = [w for w in ws if w[0] >= a and w[1] <= e]
            v = _worth(got) - 0.03 * abs(b - bar0) + (0.3 if abs((b - part) % 4) < 1e-6 else 0)
            if top is None or v > top[0] + 1e-9:
                top = (v, float(b) if part else int(b), got)
        return top
    near = best(max(part, bar0 - WORDS_NEAR), min(nb - n, bar0 + WORDS_NEAR))
    if near and enough(near[2]):
        return near[1], len(near[2])
    top = best(part, nb - n)
    if not top:
        return bar0, len(here)
    if len(top[2]) < WORDS_LOOP:
        _wordless(track, n, len(top[2]))
    return top[1], len(top[2])


def _wordless(track=None, n=None, count=None):
    """The songs found to have fewer than WORDS_LOOP whole words in any n bars -> {(track, n)}; with a track: one more, kept until its vocals change."""
    keep = core.CACHE / f"songwords-few{SONG_WORDS_V}.json"
    try:
        got = json.loads(keep.read_text())
    except (OSError, ValueError):
        got = {}
    of = lambda t: [round((core.DIR / f"t{int(t)}" / "vocals.flac").stat().st_mtime, 3), vclean_ready(t)]
    from .vclean import vclean_ready
    if track is not None:
        got.setdefault(str(int(track)), {})
        got[str(int(track))] = dict({k: v for k, v in got[str(int(track))].items() if v[:2] == of(track)}, **{str(int(n)): [*of(track), count]})
        core.CACHE.mkdir(parents=True, exist_ok=True)
        with _cache_output(keep) as tmp:
            tmp.write_text(json.dumps(got))
    out = set()
    for t, by in got.items():
        try:
            now = of(t)
        except OSError:
            continue
        out |= {(int(t), int(k)) for k, v in by.items() if v[:2] == now}
    return out


dice.WORDS.update(bars=lambda *a: word_bars(*a), few=lambda: _wordless())


# ---------------------------------------------------------------- a library vocal's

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
