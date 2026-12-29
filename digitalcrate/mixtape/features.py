"""What a mix needs to know about a song, read once and kept in _data/mixtape/<track id>.json.

    features(ids, fixes=)    {track id: its features}; a song not read yet is read now (a few seconds each)
    measure(y, ...)          what the audio says, and all that is kept
    derive(measured, fix)    the features from that, with your corrections: no audio needed, so a correction shows at once
    stretch(f, bar, bars)    the key, voice and drums at bars you chose, as the suggested ones have them

A song is matched by its ENDS, not its averages: the tempo and key it leaves with, and those the next one comes in with.
So the tempo is measured over the first and the last bars as well as the whole, and the key is what the chords say
around each stretch that could be mixed over (keycheck.heard: the key columns on file are often wrong).

A song prepared for Mashup has its bars, its chords and its voice and drums bar by bar already: those are used. For any
other song the bars and chords are read here, and where the voice is stays unknown (None), and the reasons say so.
"""
import base64
import json

import numpy as np

from .. import config as C, keycheck
from ..audio import camelot, key_label, pc_of
from ..beat1 import nearest
from . import downbeat, numbers as N
from .steady import stumbles

VERSION = 6
DIR = "mixtape"


class Unreadable(Exception):
    """A song that can't be in a mix; the message says why, in the user's words."""


def _file(tid):
    return C.DATA_DIR / DIR / f"{int(tid)}.json"


def _meta(tid):
    """The song's Mashup meta, or None (read by itself: the whole library's takes seconds)."""
    try:
        m = json.loads((C.DATA_DIR / "stems" / f"t{int(tid)}" / "meta.json").read_text())
        return m if len(m.get("bars") or []) > 16 else None
    except (OSError, ValueError):
        return None


def cached(tid, path):
    """What was measured of this file as it is now, or None."""
    try:
        d = json.loads(_file(tid).read_text())
        ok = d["v"] == VERSION and d["mtime"] == keycheck.song_file(path).stat().st_mtime
    except (OSError, ValueError, KeyError):
        return None
    return d if ok and (d["prepared"] or _meta(tid) is None) else None   # (prepared since: there is more to know now)


def features(ids, con=None, fixes=None, fresh=False, only_cached=False, progress=None):
    """-> ({track id: features}, {track id: why it can't be used}). fixes: {track id: your corrections} (derive).
    only_cached: only what is on file, and nothing is written. progress(done, of, track id) before each new read. A path that is gone, a song too long: a reason, never an error."""
    from ..drumcheck import _ro
    own = con is None
    con = con or _ro()
    fixes = {int(t): x for t, x in (fixes or {}).items()}
    try:
        ids = list(dict.fromkeys(int(i) for i in ids))
        sections = con.execute("SELECT 1 FROM sqlite_master WHERE name='sections'").fetchone()
        rows = {t: con.execute("SELECT * FROM tracks WHERE id=?", (t,)).fetchone() for t in ids}
        look = _styles(con, ids, rows, keep=not only_cached)
        got = {t: cached(t, r["path"]) for t, r in rows.items() if r and not fresh}
        todo, out, bad = [t for t in ids if rows[t] and not got.get(t)], {}, {}
        for t in ids:
            r = rows[t]
            if r is None:
                bad[t] = "not in the library"
                continue
            d = got.get(t)
            if d is None and only_cached:
                bad[t] = "not read yet"
                continue
            if d is None:
                if progress:
                    progress(todo.index(t), len(todo), t)
                secs = con.execute("SELECT secs FROM sections WHERE track_id=?", (t,)).fetchone() if sections else None
                try:
                    d = _make(r, json.loads(secs[0]) if secs else None)
                except Unreadable as e:
                    bad[t] = str(e)
                    continue
            # (names come from the library as it is now, not from the file: a corrected title shows at once)
            out[t] = dict(derive(d, fixes.get(t)), id=t, artist=r["artist"] or "", title=r["title"] or "", style=look.get(t))
        return out, bad
    finally:
        if own:
            con.close()


def _styles(con, ids, rows, keep=True):
    """{track id: dict(print: the style fingerprint styles.py keeps, as text; family: its genre family or None; scale: how alike
    two songs are at the least similar quarter of this collection's pairs, and at the most similar third)} of the songs that
    have one. Raw likeness means nothing by itself: any two songs are somewhat alike."""
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name='styles'").fetchone():
        return {}
    from ..genre import from_tag, overrides
    from ..styles import family_of
    scale, out = _style_scale(con, keep), {}
    if scale is None:
        return {}
    ov = overrides()
    for t in ids:
        r = rows[t] and con.execute("SELECT top, emb FROM styles WHERE track_id=? AND emb IS NOT NULL", (t,)).fetchone()
        if not r:
            continue
        x = rows[t]
        tag = from_tag(x["genre"]) if "genre" in x.keys() else None
        fam = ov.get(" ".join((x["artist"] or "").lower().split())) or (tag if tag != "Other" else None) or family_of(json.loads(r["top"] or "[]"))
        out[t] = dict(print=base64.b64encode(r["emb"]).decode(), family=None if fam == "Other" else fam, scale=scale)
    return out


def _style_scale(con, keep=True, most=1500):
    """The likeness of random pairs of the collection at STYLE_FAR and STYLE_CLOSE, kept (keep) until songs are added. None: too
    few songs to say."""
    n, last = con.execute("SELECT COUNT(*), MAX(track_id) FROM styles WHERE emb IS NOT NULL").fetchone()
    if n < 40:
        return None
    f, key = C.DATA_DIR / DIR / "style_scale.json", [n, last, N.STYLE_FAR, N.STYLE_CLOSE]
    try:
        d = json.loads(f.read_text())
        if d["key"] == key:
            return d["scale"]
    except (OSError, ValueError, KeyError):
        pass
    every = [r[0] for r in con.execute("SELECT track_id FROM styles WHERE emb IS NOT NULL ORDER BY track_id")]
    pick = [every[i] for i in np.unique(np.linspace(0, n - 1, min(n, most)).astype(int))]
    E = np.stack([np.frombuffer(con.execute("SELECT emb FROM styles WHERE track_id=?", (t,)).fetchone()[0], np.float16).astype(np.float32) for t in pick])
    E /= np.linalg.norm(E, axis=1, keepdims=True) + 1e-9
    a, b = np.random.default_rng(0).integers(0, len(E), (2, 20000))
    scale = [round(float(v), 4) for v in np.quantile((E[a[a != b]] * E[b[a != b]]).sum(1), (N.STYLE_FAR, N.STYLE_CLOSE))]
    if not keep:
        return scale
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".part")
    tmp.write_text(json.dumps(dict(key=key, scale=scale)))
    tmp.replace(f)
    return scale


def _make(row, secs):
    from ..audio import decode
    src = keycheck.song_file(row["path"])
    if (row["duration"] or 0) > N.LONGEST:
        raise Unreadable(f"longer than {N.LONGEST // 60} minutes: too long to be one song of a mix")
    try:
        mtime = src.stat().st_mtime
        y = decode(src)
    except Exception:
        raise Unreadable("its file can't be read") from None
    if y.shape[1] < N.SHORTEST * C.SR:
        raise Unreadable(f"under {N.SHORTEST} seconds: too short to mix")
    m = _meta(row["id"])
    chs = _meta_chords(m) if m and m.get("chords") else keycheck.song_chords(row["id"], row["path"], y=y) or []
    if m:
        downs, meter, how = np.asarray(m["bars"], float), 4, "prepared"
    else:
        downs, meter, how = bar_lines(y, known_free=row["tempo_ok"] == 0)
    d = measure(y, downs, meter, chs, (pc_of(row["key"]), row["scale"]) if row["key"] else None, m, secs)
    if N.BEAT1["on"] and len(d["downs"]) > 16:      # (what it says places the song; otherwise it is asked when there is time: ask_again)
        d["ones"] = _ones(y)
    d.update(v=VERSION, id=int(row["id"]), mtime=mtime, prepared=m is not None, how=how)
    f = _file(row["id"])
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".part")
    tmp.write_text(json.dumps(d))
    tmp.replace(f)
    return d


def _ones(y):
    try:
        return downbeat.ones(y, C.SR)
    except Exception as e:                       # (it is a second opinion: a song is read without it)
        print(f"  no second opinion on beat 1: {e}", flush=True)
        return None


def ask_again(row):
    """Beat 1's second opinion for a song that was read without."""
    from ..audio import decode
    d = cached(row["id"], row["path"])
    if d is None or "ones" in d or len(d["downs"]) < 17:
        return
    d["ones"] = _ones(decode(keycheck.song_file(row["path"])))
    f = _file(row["id"])
    tmp = f.with_suffix(".part")
    tmp.write_text(json.dumps(d))
    tmp.replace(f)


def _meta_chords(m):
    """A prepared song's chord per bar as [[start, end, name], ...] (read from its stems: no drums or voice in the way)."""
    out, bars = [], m["bars"]
    for b, n in enumerate(m["chords"][:len(bars) - 1]):
        if not n:
            continue
        if out and out[-1][2] == n and out[-1][1] == bars[b]:
            out[-1][1] = bars[b + 1]
        else:
            out.append([bars[b], bars[b + 1], n])
    return out


# ------------------------------------------------------------------ the bar grid and the tempo

def bar_lines(y, known_free=False):
    """(bar starts, beats in a bar, which way): Beat This's downbeats where its beats are even, in 3 as well as 4 (mining
    keeps 4/4 only: nothing else loops with the rest; a waltz can still be mixed into a waltz). Else what mining falls
    back on, Essentia's beats, unless mining tried already and found no tempo (known_free)."""
    from ..analyze import SourceFeat, bars, beat_this, track_tempo_key
    try:
        beats, downs = beat_this(y)
    except Exception as e:
        print(f"  Beat This unavailable ({e})", flush=True)
        beats = downs = np.array([])
    if len(beats) > 16 and len(downs) > 8:
        ibi = np.diff(beats)
        per = [int(((beats >= a - 0.03) & (beats < b - 0.03)).sum()) for a, b in zip(downs[:-1], downs[1:])]
        meter = max(set(per), key=per.count)
        if meter in (3, 4) and per.count(meter) > 0.6 * len(per) and ibi.std() / ibi.mean() < 0.12:
            return downs, meter, "beat_this"
    if known_free:
        return np.array([]), 4, "none"
    tk = track_tempo_key(y)
    got, how = bars(tk, y, SourceFeat(y, hpss=False)) if tk["tempo_ok"] else (np.array([]), "none")
    return np.asarray(got, float), 4, how


def clean_bars(downs):
    """The bar starts with a missed one put back (a gap of a whole number of bars) and a doubled one dropped: phrases
    are counted in bars, so one missing line would put every later phrase off by a bar."""
    t = np.unique(np.asarray(downs, float))
    if len(t) < 9:
        return t
    bar = float(np.median(np.diff(t)))
    out = [t[0]]
    for x in t[1:]:
        gap = (x - out[-1]) / bar
        if gap < 0.6:
            continue
        n = int(round(gap))
        if 2 <= n <= 8 and abs(gap - n) < 0.08 * n:
            out += [out[-1] + (x - out[-1]) * k / n for k in range(1, n)]
        out.append(x)
    return np.asarray(out)


def bar_beats(bars, meter=4):
    """The beats before each bar line. Most bars have `meter`; one of another length (an extra half bar, common in songs
    that breathe with the singing) has as many as fit in it. Tempos are measured in beats, not bars: such a bar would
    otherwise read as the song slowing down, and be joined at the wrong tempo."""
    b = np.asarray(bars, float)
    if len(b) < 2:
        return np.zeros(len(b))
    d = np.diff(b)
    beat = np.array([np.median(d[max(0, i - 6):i + 7]) for i in range(len(d))]) / meter
    n = d / beat
    return np.r_[0.0, np.cumsum(np.where(np.abs(n / meter - 1) < 0.1, meter, np.maximum(1, np.round(n))))]


def smooth_bars(bars, meter=4):
    """The bar lines as a listener would tap them. Beat This hears on a 20 ms grid, so each line is up to 10 ms off; a song
    tied to them line by line would speed up and slow down by a percent every bar. Each is moved onto the straight line
    through its neighbors (by beats, so an odd bar stays odd), over fewer of them where the tempo really turns."""
    b = np.asarray(bars, float)
    if len(b) < 9:
        return b
    k = bar_beats(b, meter)

    def fit(w):
        out = np.empty(len(b))
        for i in range(len(b)):
            a, z = max(0, i - w), min(len(b), i + w + 1)
            x, d = k[a:z] - k[i], (np.arange(a, z) - i) / (w + 1)
            g = (1 - np.abs(d) ** 3) ** 3
            sx, s = (g * x).sum(), g.sum()
            den = s * (g * x * x).sum() - sx ** 2
            out[i] = ((g * x * x).sum() * (g * b[a:z]).sum() - sx * (g * x * b[a:z]).sum()) / den
        return out
    wide, near = fit(N.TAP[0]), fit(N.TAP[1])
    off = np.abs(near - wide) > N.TAP_OFF / 1000
    return np.maximum.accumulate(np.where(off, near, wide))


def _strikes(m, sr=22050):
    """How sharply the sound rises, a value a millisecond: all of it, its lows (the kick) and its highs (its click, the
    hats), each on its own scale -> (3, ms)."""
    from scipy.signal import butter, sosfiltfilt
    out, h = [], sr // 1000
    for band, kind in ((None, None), (150, "low"), ((2000, 9000), "band")):
        x = m if band is None else sosfiltfilt(butter(4, band, btype=kind, fs=sr, output="sos"), m)
        e = np.sqrt((x[:len(x) // h * h].reshape(-1, h).astype(np.float64) ** 2).mean(1))
        w = np.hanning(9)
        e = np.convolve(e, w / w.sum(), "same")
        d = np.maximum(0, np.diff(np.log(e + 1e-3 * e.max() + 1e-9), prepend=0.0))
        d[:5] = 0
        out.append(d)
    return np.array(out)


def hits_off(m, bars, meter=4, sr=22050):
    """How late the song's own hits are against its bar lines, in ms a bar, and how clearly that is heard (0: not at all).
    A beat tracker says where a beat is felt, 10 to 30 ms from where the drum is struck, and not by the same amount in every
    song: two songs matched on its lines would play as a flam. So the sound around every beat is laid on top of itself, over
    the bars around each bar, and the lines are moved to where it rises. m: the song in mono at sr."""
    b = np.asarray(bars, float)
    if len(b) < 17:
        return np.zeros(len(b)), 0.0
    k, R = bar_beats(b, meter), N.HIT_MS
    d, ms = _strikes(m, sr), sr / (sr // 1000)          # (ms: values a second)
    at = np.interp(np.arange(int(k[-1])), k, b)          # every beat
    i = np.round(at * ms).astype(int)
    ok = (i > R + 5) & (i < d.shape[1] - R - 5)
    row = np.zeros((len(at), 2 * R + 1))
    for x in d:
        got = x[np.clip(i[:, None] + np.arange(-R, R + 1), 0, d.shape[1] - 1)] * ok[:, None]
        row += got / (np.median(got.mean(0)) + 1e-9) / 3
    near = np.hanning(9)
    peak = lambda r: np.convolve(r, near / near.sum(), "same")
    whole = peak(row.mean(0))
    g, clear = int(whole.argmax()), float(whole.max() / (np.median(whole) + 1e-9))
    if clear < N.HIT_CLEAR or not N.HIT_MS * 0.05 < g < 2 * R * 0.975:
        return np.zeros(len(b)), 0.0
    c = np.r_[np.zeros((1, 2 * R + 1)), np.cumsum(row, 0)]
    w, out = N.TAP[0] * meter, np.full(len(b), float(g))
    for n, x in enumerate(k):
        a, z = int(max(0, x - w)), int(min(len(at), x + w))
        r = peak(c[z] - c[a])
        far = N.HIT_FAR if r[max(0, g - N.HIT_FAR):g + N.HIT_FAR + 1].max() > N.HIT_SURE * (np.median(r) + 1e-9) else N.HIT_NEAR
        lo, hi = max(0, g - far), min(2 * R, g + far)
        j = lo + int(r[lo:hi + 1].argmax())
        if r[j] > N.HIT_CLEAR * (np.median(r) + 1e-9) and lo < j < hi:
            out[n] = j
    out = np.convolve(np.pad(out, 4, mode="edge"), np.ones(9) / 9, "valid")      # (it moves slowly if at all)
    return (out - R) / ms * 1000, round(clear, 2)


def seams(m, bars, meter=4, sr=22050):
    """How well the song could jump back so many bars at each bar line, {bars: [0..1 a bar]}: how alike the beat before and the
    beat after that line are to those around the line that many bars later. 1: nobody could tell."""
    import librosa
    S = librosa.feature.melspectrogram(y=m, sr=sr, n_fft=1024, hop_length=256, n_mels=32, fmax=10000)
    L = 10 * np.log10(S + 1e-5 * S.max() + 1e-12)
    L -= L.mean(1, keepdims=True)
    fps, out = sr / 256, {}
    w = int(round(np.median(np.diff(bars)) / meter * fps))
    at = np.round(np.asarray(bars) * fps).astype(int)
    for n in N.LOOP_BARS:
        v = np.zeros(len(bars))
        for b in range(len(bars) - n):
            i, j = at[b], at[b + n]
            a = min(w, i)
            if j + w > L.shape[1] or a < 2:
                continue
            x, y = L[:, i - a:i + w], L[:, j - a:j + w]
            v[b] = max(0.0, float((x * y).sum() / (np.sqrt((x * x).sum() * (y * y).sum()) + 1e-9)))
        out[str(n)] = [round(float(q), 2) for q in v]
    return out


def tempo_of(bars, meter=4):
    """The tempo as the beat is counted, how much it wanders and how far to trust it. first and last, the tempo at both ends,
    are the whole song's until derive() has the stretches it is mixed over. grid: steady (made on a clock), loose (played by hand: it can be beat-matched, by following it), none."""
    none = dict(bpm=None, first=None, last=None, also=None, meter=None, grid="none", wander=None, trust=0.0)
    if len(bars) < 17:
        return none
    k, beats = 8, bar_beats(bars, meter)
    tau = (bars[k:] - bars[:-k]) / (beats[k:] - beats[:-k]) * meter      # (over 8 bars: one downbeat is only good to 20 ms)
    mid = float(np.median(tau))
    lo, hi = np.percentile(tau, (10, 90))
    wander = 100 * (hi - lo) / mid
    even = float(np.mean(np.abs(np.diff(bars) / mid - 1) < 0.06))     # the share of bars that are as long as the rest
    if wander > N.WANDERS or even < 0.6:
        return dict(none, wander=round(float(wander), 2))
    bpm = lambda t: round(60 * meter / float(np.median(t)), 2)
    whole = bpm(tau)
    steady = wander <= N.STEADY
    also = whole * 2 if whole < 95 else whole / 2 if whole > 130 else None    # the other way someone could count it
    return dict(bpm=whole, first=whole, last=whole, also=also and round(also, 2), meter=meter,
                grid="steady" if steady else "loose", wander=round(float(wander), 2),
                trust=round(float(np.clip(even * (1 - wander / (2 * N.WANDERS)), 0, 1)), 2))


def phrase_phase(bars, rows):
    """Which bar the 8-bar phrases are counted from (0..7): the one where the most changes, summed over the song.
    rows: a few numbers a bar (levels, the notes)."""
    n = len(bars) - 1
    if n < 3 * N.PHRASE:
        return 0
    X = (rows - rows.mean(0)) / (rows.std(0) + 1e-6)
    new = np.zeros(n)
    for b in range(1, n):   # two bars before against two bars after: a fill is not a change
        new[b] = np.linalg.norm(X[b:b + 2].mean(0) - X[max(0, b - 2):b].mean(0))
    at = np.array([new[p::N.PHRASE].mean() if p else new[N.PHRASE::N.PHRASE].mean() for p in range(N.PHRASE)])
    at[0] += 0.15 * at.std()     # (songs start on a phrase: anything else must be clear)
    at[4] += 0.05 * at.std()
    return int(np.argmax(at))


# ------------------------------------------------------------------ loudness and energy

def _k_weight(m, sr):
    """Roughly how loud it sounds: the lows taken down, the highs up a little (BS.1770's two filters)."""
    from scipy.signal import bilinear, lfilter
    b, a = bilinear([1, 0, 0], [1, 2 * np.pi * 38 / 0.5, (2 * np.pi * 38) ** 2], sr)
    out = lfilter(b, a, m)
    g, w = 10 ** (4 / 20), 2 * np.pi * 1700
    b, a = bilinear([g, 1.4 * np.sqrt(g) * w, w * w], [1, 1.4 * w, w * w], sr)
    return lfilter(b, a, out).astype(np.float32)


def curves(y, sr=C.SR):
    """Second by second -> dict(db: loudness, drive: how much is being struck, bass: its level in dB, bands: how loud
    its lows, mids and highs sound, low: the lows' share, energy: 0..1, how
    hard it pushes). Loudness alone says more about the mastering than the music, so the strikes count for most."""
    import librosa
    from ..audio import to_mono22
    m = to_mono22(y)
    n = max(1, int(np.ceil(len(m) / 22050)))
    sec = lambda x, per: np.array([x[int(i * per):max(int(i * per) + 1, int((i + 1) * per))].mean() if int(i * per) < len(x) else 0.0
                                   for i in range(n)])
    db = 10 * np.log10(sec(_k_weight(m, 22050) ** 2, 22050) + 1e-10)
    from scipy.signal import butter, sosfilt
    bass = 10 * np.log10(sec(sosfilt(butter(4, N.BASS_HZ, fs=22050, output="sos"), m) ** 2, 22050) + 1e-10)
    k = _k_weight(m, 22050)                                          # (as loud as each band sounds: they add up to db)
    band = lambda f, kind: 10 * np.log10(sec(sosfilt(butter(4, f, btype=kind, fs=22050, output="sos"), k) ** 2, 22050) + 1e-10)
    bands = band(N.CUT_HZ[1], "low"), band((N.CUT_HZ[1], N.SHELF_HZ), "band"), band(N.SHELF_HZ, "high")
    S = librosa.feature.melspectrogram(y=m, sr=22050, n_fft=1024, hop_length=512, n_mels=40, fmax=10000)
    fps = 22050 / 512
    L = 10 * np.log10(S + 1e-6 * S.max() + 1e-12)
    flux = np.maximum(0, np.diff(L, axis=1, prepend=L[:, :1])).mean(0)
    drive = sec(flux, fps)
    low = sec(S[:4].sum(0), fps) / (sec(S.sum(0), fps) + 1e-12)
    loud = np.clip((db + 34) / 24, 0, 1)
    e = np.where(db < -55, 0.0, 0.55 * np.clip((drive - 0.4) / 2.0, 0, 1) + 0.3 * loud + 0.15 * np.clip(low / 0.6, 0, 1))
    k = np.ones(5) / 5
    return dict(db=db, bass=bass, bands=bands, drive=drive, low=low, energy=np.convolve(np.pad(e, 2, mode="edge"), k, "valid"), flux=flux, fps=fps)


# ------------------------------------------------------------------ the key at a place in the song

def key_near(chs, a, b, dur, filed=None):
    """The key around a..b seconds, looking wider until the chords are clear -> dict(pc, scale, name, camelot, major: the
    major key with the same notes, from: here / near / song / guess / file, sure: 0..1), or None (no chords and none on file)."""
    home = _by_fifth(chs)
    for frm, lo, hi, around in (("here", a, b, keycheck.AROUND), ("near", a, b, 45.0), ("song", 0, dur, 0.0)):
        h = keycheck.heard(chs, lo, hi, around=around) if chs else None
        if home is not None:
            cover = _covers(chs, lo - around, hi + around, home)
            if cover is not None and cover[home] >= max(keycheck.LEAN[0], cover.max() - keycheck.CLEAR):
                clear = max(0.0, float(cover[home] - np.delete(cover, home).max()))
                return _key((home + 9) % 12, "minor", frm, N.SURE[frm] * (0.7 + 0.3 * min(1.0, clear / 0.2)))
        if h:
            pc, scale = keycheck.named(h, filed)
            sure = N.SURE[frm] * (0.7 + 0.3 * min(1.0, h["clear"] / 0.2))
            return _key(pc, scale, frm, sure)
    g = _between(chs, filed)
    return _key(*g, "guess", N.SURE["guess"]) if g else _key(*filed, "file", N.SURE["file"]) if filed else None   # (on file: right 6 times in 10)


def _covers(chs, lo, hi, home=None):
    """How well the chords of those seconds sit in each of the 12 major keys, 0..1, or None: too few of them. home: the one
    whose relative minor's major fifth counts as one of its chords (_by_fifth)."""
    from ..songkeys import _WEIGHT, parse
    got = [(parse(n), min(e, hi) - max(s, lo)) for s, e, n in chs if s < hi and e > lo]
    got = [(c, w) for c, w in got if c and w > 0]
    secs = sum(w for _, w in got)
    if secs < keycheck.MIN_SECS:
        return None
    fits = lambda c, k: N.FIFTH["counts"] if k == home and c == ((k + 4) % 12, False) else _WEIGHT.get(((c[0] - k) % 12, c[1]), 0.0)
    return np.array([sum(w * fits(c, k) for c, w in got) / secs for k in range(12)])


def _by_fifth(chs):
    """Is the song in a minor key whose fifth is a major chord (E over A minor)? No major key has it, so a song that keeps to
    that chord looks like one in the key of its fifth. -> the major key with that minor's notes, or None. Only where the
    rest of its chords are that key's too, and where the fifth isn't heard as minor as well: then it is the chord reader that wavers."""
    from ..songkeys import _WEIGHT, parse
    long, F = {}, N.FIFTH
    for s, e, n in chs or ():
        if c := parse(n):
            long[c] = long.get(c, 0.0) + e - s
    plain, best = _covers(chs or (), -np.inf, np.inf), None
    for k in range(12) if plain is not None else ():
        root, secs = (k + 4) % 12, sum(long.values())
        fifth, wavers = long.get((root, False), 0.0), long.get((root, True), 0.0)
        rest = sum(w for c, w in long.items() if ((c[0] - k) % 12, c[1]) in _WEIGHT and c != (root, True))
        if fifth < F["least"] * secs or wavers > F["wavers"] * fifth or rest < F["rest"] * secs:
            continue
        cover = _covers(chs, -np.inf, np.inf, k)
        if cover[k] >= keycheck.COVER and cover[k] >= np.delete(plain, k).max() + F["clear"] and (best is None or cover[k] > best[0]):
            best = cover[k], k
    return best and best[1]


def _between(chs, filed):
    """The chords fit two keys about as well (usually a fifth apart, with six of seven notes shared): the filed one if it
    is one of them, else the better. None when they fit no key."""
    from ..songkeys import _WEIGHT, parse
    got = [(parse(n), e - s) for s, e, n in chs]
    got = [(c, w) for c, w in got if c]
    secs = sum(w for _, w in got)
    if secs < keycheck.MIN_SECS:
        return None
    cover = np.array([sum(w * _WEIGHT.get(((c[0] - k) % 12, c[1]), 0.0) for c, w in got) / secs for k in range(12)])
    if cover.max() < keycheck.COVER:
        return None
    if filed and cover[keycheck.major_of(*filed)] > cover.max() - keycheck.CLEAR:
        return filed
    k = int(np.argmax(cover))
    minor = sum(w for c, w in got if c == ((k + 9) % 12, True)) > 1.25 * sum(w for c, w in got if c == (k, False))
    return ((k + 9) % 12, "minor") if minor else (k, "major")


def _key(pc, scale, frm, sure):
    return dict(pc=int(pc) % 12, scale=scale, name=key_label(int(pc) % 12, scale), camelot=camelot(int(pc) % 12, scale),
                major=int(keycheck.major_of(pc, scale)), **{"from": frm}, sure=round(float(sure), 2))


# ------------------------------------------------------------------ where it can be mixed

def _at(x, times, bars):
    """Per-bar values measured on one grid, read off at the middle of the bars of another."""
    i = np.clip(np.searchsorted(times, (bars[:-1] + bars[1:]) / 2, "right") - 1, 0, len(x) - 1)
    return np.asarray(x, float)[i]


def _beat_rows(cv, bars, meta):
    """Per bar, from the audio or the stems: alike, how much its beat is that of the bars around it (0..1); drums and
    voice (0..1; voice None when nobody listened for it)."""
    f, fps, n = cv["flux"], cv["fps"], len(bars) - 1
    pat = np.zeros((n, 16))                    # each bar's strikes on 16 steps: one that repeats is one to mix on
    for b in range(n):
        e = np.linspace(bars[b], bars[b + 1], 17) * fps
        for s in range(16):
            a, z = int(e[s]), max(int(e[s]) + 1, int(e[s + 1]))
            pat[b, s] = f[a:z].max() if a < len(f) else 0
    drive = pat.mean(1)
    pat -= pat.mean(1, keepdims=True)
    pat /= np.linalg.norm(pat, axis=1, keepdims=True) + 1e-6
    alike = np.array([max(0.0, float(pat[b] @ np.median(pat[max(0, b - 4):b + 5], axis=0))) for b in range(n)])
    alike = np.clip(alike / 0.8, 0, 1)
    drums, voice = alike * np.clip(drive / (np.percentile(drive, 75) + 1e-6), 0, 1), None
    if meta and meta.get("act"):
        t = np.asarray(meta["bars"][:-1], float)
        on = lambda k: (np.clip(_at(meta["act"][k], t, bars) / 0.35, 0, 1) if k in meta["stems"] and meta["act"].get(k)
                        else np.zeros(n))
        voice, drums = on("vocals"), on("drums")
    r2 = lambda x: [round(float(v), 2) for v in x]
    return dict(alike=r2(alike), drums=r2(drums), voice=None if voice is None else r2(voice))


def _rows(d, bars):
    """(level, low, drive, alike, drums, voice) of these bars: what was measured second by second and on the bars as first
    read, read off on the grid as corrected."""
    c, t = d["curve"], np.asarray(d["downs"][:-1], float)
    mean = lambda x: np.array([np.mean(x[int(a):max(int(a) + 1, int(np.ceil(b)))]) if int(a) < len(x) else x[-1]
                               for a, b in zip(bars[:-1], bars[1:])])
    r, flat = d["beat"], np.full(len(bars) - 1, 0.6)     # (a grid you gave a song that had none: its beat was never heard)
    return (mean(c["db"]), mean(c["low"]), mean(c["drive"]), _at(r["alike"], t, bars) if r else flat,
            _at(r["drums"], t, bars) if r else flat, _at(r["voice"], t, bars) if r and r["voice"] is not None else None)


def _sections(secs, a, b):
    from ..sections import of_sample
    return of_sample(secs, a, b) if secs else None


def _good(sung, alike, level, edge, secs):
    """How good a stretch is to mix over, 0..1. sung: 0..1; level: dB a bar against the song's body; edge: the bar where
    the change is heard, counted from a phrase line; secs: how long it is."""
    level = np.asarray(level, float)
    on = 1.0 if edge % 8 == 0 else 0.6 if edge % 4 == 0 else 0.0
    even = float(np.clip(1 - level.std() / 8, 0, 1))
    down = float(np.clip((-level.mean() - 3) / 15, 0, 1))        # (much quieter than the song: weak to mix on)
    g = N.GOOD
    return (g["voice"] * (1 - sung) + g["alike"] * alike + g["even"] * even + g["phrase"] * on + g["long"] * min(1.0, secs / N.LONG_S)
            - g["quiet"] * down)


def _pace(bars, a, n, meter):
    """The tempo of n bars from bar a."""
    z = min(len(bars) - 1, a + n)
    if z - a < 8:
        a = max(0, min(a, len(bars) - 9))
        z = min(len(bars) - 1, a + 8)
    t, k = bar_beats(bars[a:z + 1], meter), 4
    return round(float(np.median([60 * (t[i + k] - t[i]) / (bars[a + i + k] - bars[a + i]) for i in range(z - a - k + 1)])), 2)


def _wobble(bars, a, n, meter):
    """How far (%) the tempo strays from that inside those bars: a song matched there is off its own tempo by as much
    more, so it comes off the limit (score.Table)."""
    mid, z = _pace(bars, a, n, meter), min(len(bars) - 1, a + n)
    k, t = min(8, z - a), bar_beats(bars[a:z + 1], meter)
    v = np.array([60 * (t[i + k] - t[i]) / (bars[a + i + k] - bars[a + i]) for i in range(z - a - k + 1)])
    return round(float(100 * np.max(np.abs(v / mid - 1))), 2)


def regions(end, bars, phase, rows, dur, body, secs=None, meter=4, again=None):
    """The best stretches to mix over at one end ("in" or "out"), best first: whole phrases, near the end of the song
    they belong to, with an even beat and little voice. -> [dict(bar, bars, start, end, voice, drums, bass, level, good,
    section, bpm)]"""
    db, low, _, alike, drums, voice = rows
    n = len(bars) - 1
    near, half = min(N.WITHIN, dur / 3), dur / 2      # (each end keeps to its half: a song has come in before it goes out)
    got = []
    # (a song's last bars are often a tail or a fade: it ends, for a mix, at its last bar still near full level)
    live = np.flatnonzero(db > body - 16)
    if not len(live):
        return []
    first, last = int(live[0]), int(live[-1]) + 1
    bar = float(np.median(np.diff(bars)))
    odd = np.diff(bar_beats(bars, meter)) != meter
    lines = sorted({b for b in range(phase % 4, n + 1, 4)} | {first, last})
    for a in lines:
        for ln in lengths(bar):
            b = a + ln
            if b > last or a < first:
                continue
            skipped = bars[a] - bars[first] if end == "in" else bars[last] - bars[b]
            if (bars[a] > near + bars[first] or bars[b] > half) if end == "in" else (bars[b] < bars[last] - near or bars[a] < half):
                continue
            v = float(voice[a:b].mean()) if voice is not None else None
            lab = _sections(secs, bars[a], bars[b])
            sung = v if v is not None else N.SUNG.get(lab, N.VOICE_UNKNOWN)
            lev = db[a:b] - body
            good = _good(sung, float(alike[a:b].mean()), lev, (a if end == "in" else b) - phase, ln * bar) - N.SKIPPED * skipped / near - N.ODD * bool(odd[a:b].any())
            got.append(dict(bar=int(a), bars=int(ln), start=round(float(bars[a]), 3), end=round(float(bars[b]), 3),
                            voice=None if v is None else round(v, 2), drums=round(float(drums[a:b].mean()), 2),
                            bass=round(float(low[a:b].mean()), 2), level=round(float(lev.mean()), 1),
                            good=round(float(np.clip(good, 0, 1)), 3), section=lab, natural=int(ln), loop=None))
    for r in got:
        r["bpm"], r["wobble"] = _pace(bars, r["bar"], r["bars"], meter), _wobble(bars, r["bar"], r["bars"], meter)
        r["good"] = round(max(0.0, r["good"] - N.STRAYS * max(0.0, r["wobble"] - N.EVEN)), 3)
    calm = max(1.0, min([r["wobble"] for r in got], default=0.0) + 0.5)
    got = sorted((r for r in got if r["wobble"] <= calm), key=lambda r: (-r["good"], r["bar"]))
    out = []
    edge = lambda r: r["bar"] if end == "in" else r["bar"] + r["bars"]
    for r in got:      # (they must differ: in where the change is heard, or a good deal in length)
        if all(abs(edge(r) - edge(q)) >= 4 or r["bars"] * 1.5 < q["bars"] or r["bars"] > 1.5 * q["bars"] for q in out):
            out.append(r)
        if len(out) == N.KEEP:
            break
    # (the best places by themselves can all be a sparse intro: some more where the song is full when it has to carry the join,
    # the new one from the middle of it on, the old one up to there)
    half_ = lambda r: slice(r["bar"] + r["bars"] // 2, r["bar"] + r["bars"] + 4) if end == "in" else slice(max(0, r["bar"] - 4), r["bar"] + r["bars"] // 2 + 2)
    full = lambda r: r["good"] - 0.05 * max(0.0, -2 - float(np.mean(db[half_(r)]) - body))
    for r in sorted(got, key=lambda r: (-full(r), r["bar"])):
        if len(out) >= N.KEEP + N.FULL:
            break
        if all(edge(r) != edge(q) or r["bars"] != q["bars"] for q in out):
            out.append(r)
    return out + _looped(got, rows, again, bar)


def long_bars(bar):
    """How many bars two songs should overlap, where a bar takes so many seconds: LONG_S, in whole phrases."""
    n = N.PHRASE * int(round(N.LONG_S / bar / N.PHRASE))
    return int(np.clip(n, *N.LONG_BARS))


def lengths(bar):
    """The overlaps to look for in such a song: up to that."""
    return [n for n in N.LENGTHS if n <= long_bars(bar)]


def _looped(got, rows, again, bar):
    """The best short stretch made long by a few of its bars going round, as one more to choose from ([] or [it]): bars
    without a voice, on an even beat, that end the way they begin (never bars nobody checked for a voice). Its bars: with the rounds; natural: without; loop:
    dict(from, bars)."""
    want = lengths(bar)[-1]
    if not again or rows[5] is None:
        return []
    _, _, _, alike, drums, voice = rows
    best = None
    for r in got:
        if r["bars"] not in (8, 16) or r["bars"] >= want:
            continue
        for n in N.LOOP_BARS:
            if (want - r["bars"]) % n or (want - r["bars"]) // n + 1 > N.LOOP_TIMES:
                continue
            for a in range(r["bar"], r["bar"] + r["bars"] - n + 1, 4):
                k = slice(a, a + n)
                same = again[str(n)][a]
                if same < N.LOOP_SEAM or alike[k].mean() < N.LOOP_BEAT or drums[k].mean() < N.LOOP_BEAT / 2 or voice[k].max() > N.LOOP_VOICE:
                    continue
                # (it counts as the long stretch it becomes, less what going round costs)
                good = r["good"] + N.GOOD["long"] * (min(1.0, want * bar / N.LONG_S) - min(1.0, r["bars"] * bar / N.LONG_S))
                rank = (good - 0.3 * (1 - same) + (0.02 if n == N.LOOP_BARS[0] else 0), -a)
                if best is None or rank > best[0]:
                    best = rank, dict(r, bars=want, natural=r["bars"], good=round(min(1.0, good), 3), loop={"from": int(a), "bars": int(n)})
    return [best[1]] if best else []


def _free_region(end, db, dur, body):
    """The first or last seconds to fade over, for a song with no bars (or none that can be used at that end)."""
    live = np.flatnonzero(db > body - 25)
    a, b = (float(live[0]), min(dur, float(live[-1]) + 1)) if len(live) else (0.0, dur)
    ln = float(np.clip((b - a) / 8, *N.FADE_S))
    s = a if end == "in" else max(a, b - ln)
    lev = db[int(s):max(int(s) + 1, int(s + ln))]
    return dict(bar=None, bars=None, start=round(s, 3), end=round(s + ln, 3), voice=None, drums=0.0, bass=0.0,
                level=round(float(lev.mean() - body), 1), good=0.5, section=None, bpm=None, wobble=0.0, natural=None, loop=None)


def measure(y, downs, meter=4, chs=(), filed=None, meta=None, secs=None):
    """What a song's audio (2, n) at config.SR says, given its downbeats and chords, as kept on file. filed: its (pc,
    scale) in the library, which only says major or relative minor, and is the last resort. meta: its Mashup meta.
    secs: its sections."""
    from ..audio import to_mono22
    from ..notes import fine, tuning
    cv, dur = curves(y), y.shape[1] / C.SR
    bars = clean_bars(downs)
    bars = bars[bars < dur]
    late, clear = hits_off(to_mono22(y), smooth_bars(bars, meter), meter)
    again = seams(to_mono22(y), smooth_bars(bars, meter) + late / 1000, meter) if len(bars) > 16 else None
    mid = y.shape[1] // 2
    cents, clarity = tuning(fine(to_mono22(y[:, max(0, mid - 30 * C.SR):mid + 30 * C.SR])))
    r = lambda x, k: [round(float(v), k) for v in x]
    return dict(duration=round(dur, 2), downs=r(bars, 3), late=r(late, 1), hits=clear, seams=again, meter=int(meter), chords=[list(c) for c in chs],
                filed=list(filed) if filed else None, secs=secs, tuning=[round(cents, 1), round(clarity, 3)],
                curve=dict(db=r(cv["db"], 1), bass=r(cv["bass"], 1), bands=[r(b, 1) for b in cv["bands"]], low=r(cv["low"], 2), drive=r(cv["drive"], 2), energy=r(cv["energy"], 2)),
                beat=_beat_rows(cv, bars, meta) if len(bars) > 16 else None, prepared=meta is not None, how="given")


def _corrected(d, fix):
    """The bar starts with your corrections: count (2: it is twice as fast as it was read, 0.5: half), bpm (a song no
    beat was found in), first (the second a first beat falls on)."""
    bars, meter = smooth_bars(d["downs"], d["meter"]), d["meter"]
    if d.get("late") and len(d["late"]) == len(bars):
        bars = bars + np.asarray(d["late"]) / 1000
    if fix.get("bpm"):
        meter = int(fix.get("meter") or meter)
        bar = 60.0 * meter / float(fix["bpm"])
        bars = np.arange((fix.get("first") or 0.0) % bar, d["duration"], bar)
    if fix.get("count") == 2 and len(bars) > 1:
        bars = np.sort(np.r_[bars, (bars[:-1] + bars[1:]) / 2])
    elif fix.get("count") == 0.5:
        bars = bars[int(np.argmin(np.abs(bars - (fix.get("first") or bars[0])))) % 2::2] if len(bars) else bars
    if fix.get("first") is not None and len(bars) > 1:
        # (the whole grid slides by the least it can to put a bar line there, in bars, so a drifting song still fits)
        i, t = np.arange(len(bars), dtype=float), float(fix["first"])
        at = np.interp(t, bars, i)
        bars = np.interp(i + (at - round(at)), i, bars, left=np.nan, right=np.nan)
        bars = bars[np.isfinite(bars)]
    return bars, meter


def _your_key(k):
    from ..songkeys import parse
    got = parse(str(k).strip())
    if got is None:
        raise ValueError(f"not a key: {k}")
    return got[0], "minor" if got[1] else "major"


def derive(d, fix=None):
    """A song's features from what was measured, with your corrections, which beat the analysis: fix = dict(count=2 or
    0.5, bpm=, first= seconds, beat1= a second beat 1 falls on: the bars stay as many and as they are counted, key="Am" or
    dict(start=, end=)), any of them."""
    fix = {k: v for k, v in (fix or {}).items() if v is not None}
    dur, chs, secs, filed = d["duration"], d["chords"], d["secs"], tuple(d["filed"]) if d["filed"] else None
    db, e = np.asarray(d["curve"]["db"]), np.asarray(d["curve"]["energy"])
    body = float(10 * np.log10(np.mean(10 ** (db[db > db.max() - 20] / 10))))
    bars, meter = _corrected(d, fix)
    yours = bool(fix.get("bpm") or fix.get("count"))
    tempo = tempo_of(bars, meter)
    phase, ins, outs, rows, ours, one = 0, [], [], None, bars, None
    if tempo["grid"] != "none":
        # (your tempo or first beat makes other bars of it: the other listener's count is about the old ones)
        found, sure = downbeat.settle(bars, meter, d.get("ones"), [s for s, _, _ in secs or ()]) if not yours and fix.get("first") is None else (0, True)
        found = found if N.BEAT1["on"] else 0
        k = found if fix.get("beat1") is None else nearest(bars, meter, fix["beat1"])
        one = dict(moved=(k - found) % meter, by="found" if fix.get("beat1") is None else "you", sure=sure or fix.get("beat1") is not None)
        bars = downbeat.on(ours, k, meter, dur)
        rows = _rows(d, ours)
        phase = (int(np.argmin(np.abs(bars - fix["first"]))) % N.PHRASE if fix.get("first") is not None else
                 phrase_phase(ours, np.stack([rows[0], 20 * rows[1], 5 * rows[2], 5 * rows[4]]
                                             + ([] if rows[5] is None else [5 * rows[5]]), 1)))
        # (your count or tempo makes other bars of it: what was heard of going round is about the old ones)
        again = d.get("seams") if tempo["grid"] == "steady" and not yours and fix.get("first") is None and len(d["downs"]) == len(ours) else None
        if bars is not ours:              # (phrases and bars that can go round are as they were, a beat or two on)
            rows, again = _rows(d, bars), again and {n: v[:len(bars)] for n, v in again.items()}
        ins, outs = (regions(end, bars, phase, rows, dur, body, secs, meter, again) for end in ("in", "out"))
        if not ins or not outs:           # (a beat, but nowhere near an end to use it)
            tempo, one = dict(tempo, grid="none", trust=0.0, bpm=None, first=None, last=None, also=None, meter=None), None
    if tempo["grid"] == "none":
        ins, outs, bars, rows = [_free_region("in", db, dur, body)], [_free_region("out", db, dur, body)], np.array([]), None
    elif tempo["wander"] > N.EVEN:         # (a song that drifts is matched at the tempo it has where it is mixed)
        ins, outs = ([r for r in rs if abs(r["bpm"] / rs[0]["bpm"] - 1) < N.SAME_PACE / 100] for rs in (ins, outs))
        tempo.update(first=ins[0]["bpm"], last=outs[0]["bpm"])
    tempo["from"] = "none" if tempo["grid"] == "none" else "you" if yours else d["how"]
    if yours and tempo["grid"] != "none":
        tempo["trust"] = max(tempo["trust"], 0.9)
    yk = fix.get("key")
    yk = {k: _your_key(v) for k, v in (yk.items() if isinstance(yk, dict) else dict(start=yk, end=yk).items()) if v}
    deep, beat = None, None if rows is None else stumbles(rows, bars, d["prepared"])
    if rows is not None and d["curve"].get("bass"):         # (is there bass in this bar? against the song, and its own at its fullest)
        v = np.array(d["curve"]["bass"])
        v = np.array([np.max(v[int(a):max(int(a) + 1, int(np.ceil(b)))]) if int(a) < len(v) else -100.0 for a, b in zip(bars[:-1], bars[1:])])
        deep = [int(x) for x in v >= max(body - N.BASS_THERE[0], float(np.percentile(v, 90)) - N.BASS_THERE[1])]
    bands = None
    if rows is not None and d["curve"].get("bands"):        # (each bar's lows, mids and highs, in dB against the song's loudness)
        bands = [[round(float(10 * np.log10(np.mean(10 ** (x[int(a):max(int(a) + 1, int(np.ceil(b)))] / 10)) + 1e-10) - body), 1) if int(a) < len(x) else -90.0
                  for a, b in zip(bars[:-1], bars[1:])] for x in (np.array(v) for v in d["curve"]["bands"])]
    f = dict(id=d.get("id"), artist="", title="", duration=dur, tempo=tempo, bars=[round(float(b), 3) for b in bars],
             beats=[round(float(b), 1) for b in bar_beats(bars, tempo["meter"] or 4)], phase=phase, loudness=round(body, 1), tuning=dict(cents=d["tuning"][0], clarity=d["tuning"][1]),
             hits=d.get("hits", 0.0), voice_known=bool(d["beat"] and d["beat"]["voice"] is not None and rows is not None), prepared=d["prepared"],
             curve=dict(step=1.0, db=d["curve"]["db"], energy=d["curve"]["energy"]), chords=chs, filed=filed, secs=secs,
             beat1=one, asked="ones" in d or one is None, style=None, yours=dict(yk), fixed=sorted(fix), rows=None if rows is None else dict(
                 level=[round(float(v - body), 1) for v in rows[0]], low=[round(float(v), 2) for v in rows[1]],
                 seams=again, deep=deep, bands=bands, alike=[round(float(v), 2) for v in rows[3]], drums=[round(float(v), 2) for v in rows[4]],
                 stumble=[round(float(v), 2) for v in beat[0]], beat=[round(float(v), 2) for v in beat[1]],
                 voice=None if rows[5] is None else [round(float(v), 2) for v in rows[5]]))
    for end, rs in (("start", ins), ("end", outs)):
        for r in rs:
            _sounds(f, r, end)
    span = lambda a, b: round(float(np.mean(e[max(0, int(a)):max(int(a) + 1, int(b))])), 3)
    live = e[db > body - 25]
    whole = _key(*yk["start"], "you", 1.0) if len(yk) == 2 and yk["start"] == yk["end"] else key_near(chs, 0, dur, dur, filed)
    f.update(ins=ins, outs=outs, key=dict(whole=whole, start=ins[0]["key"], end=outs[0]["key"]),
             energy=round(float(live.mean()) if len(live) else 0.0, 3), energy_in=span(ins[0]["start"], ins[0]["end"] + 45),
             energy_out=span(outs[0]["start"] - 45, outs[0]["end"]))
    return f


def _sounds(f, r, end):
    """Adds to a stretch what is heard in it: its key, and the share of it with a chord playing."""
    a, b = r["start"], r["end"]
    r["key"] = _key(*f["yours"][end], "you", 1.0) if f["yours"].get(end) else key_near(f["chords"], a, b, f["duration"], f["filed"])
    r["harmony"] = round(min(1.0, sum(max(0.0, min(e, b) - max(s, a)) for s, e, _ in f["chords"]) / max(1e-6, b - a)), 2)
    return r


def stretch(f, bar, bars, end="start"):
    """Any bars of a song as a stretch to mix over, measured as the suggested ones are. For a song without a grid, bar and
    bars are seconds. end: whose key correction holds there ("start" or "end")."""
    dur = f["duration"]
    if f["tempo"]["grid"] == "none":
        a = float(np.clip(float(bar), 0, max(0.0, dur - 1)))
        r = dict(_free_region("in", np.asarray(f["curve"]["db"]), dur, f["loudness"]), start=round(a, 3),
                 end=round(min(dur, a + max(1.0, float(bars))), 3))
        lev = f["curve"]["db"][int(a):int(r["end"]) + 1]
        return _sounds(f, dict(r, level=round(float(np.mean(lev)) - f["loudness"], 1)), end)
    n, R = len(f["bars"]) - 1, f["rows"]
    a = int(np.clip(int(bar), 0, n - 1))
    b = int(np.clip(a + max(1, int(bars)), a + 1, n))
    mean = lambda k: float(np.mean(R[k][a:b]))
    v = None if R["voice"] is None else mean("voice")
    good = _good(N.VOICE_UNKNOWN if v is None else v, mean("alike"), R["level"][a:b], ((a if end == "start" else b) - f["phase"]), f["bars"][b] - f["bars"][a])
    return _sounds(f, dict(bar=a, bars=b - a, start=f["bars"][a], end=f["bars"][b], voice=None if v is None else round(v, 2),
                           drums=round(mean("drums"), 2), bass=round(mean("low"), 2), level=round(mean("level"), 1),
                           natural=b - a, loop=None, good=round(float(np.clip(good, 0, 1)), 3), section=_sections(f["secs"], f["bars"][a], f["bars"][b]),
                           bpm=_pace(f["bars"], a, b - a, f["tempo"]["meter"]) if f["tempo"]["wander"] > N.EVEN else f["tempo"]["bpm"],
                           wobble=_wobble(f["bars"], a, b - a, f["tempo"]["meter"])), end)
