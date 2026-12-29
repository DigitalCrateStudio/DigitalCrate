"""Sample Chops on the server: sixteen bars of one song without its drums, cut into sixteen chops (one a key of
1 2 3 4, Q W E R, A S D F, Z X C V, in the song's order), and a lane of notes, two bars to begin with, that play them. This module
makes the sixteen bars' layers, finds where the chops begin, works out each chop's braces as the page does
(static/mx-schop.js scLines, scTimes, scLoopBuf and the voice in scHit, line for line) and renders the lane as audio
for the play strip and the Live set.

A Sample Chops part: {lines (the 8th-note line each chord-change chop begins on, sixteen of them, counted from the top
of the sixteen bars), song ({track, bar0, k, semis, artist, title}: the song and the first of its bars; the part has
no "track" of its own, so nothing reads it as a stem part), lay (its layers that sound: "other", "bass", "vocals"; the
drums never do), cutby ("chords": a chop from each chord change to the next; "eighths": sixteen 8th notes in a row),
bar8 (the bar those 8th notes begin on, 0 to 14), braces ({"chords": [...], "eighths": [...]}: sixteen sets of braces
a way of cutting, each {a, b, ls, le} in ms. a: Start, from the chop's own line. b: End, from the next line; none
while it sits on the next chop's Start. ls, le: the loop's two, from the chop's line; none while the loop ends on End
and is 200 ms long), way ("hold": from Start while the note lasts and no further than End; "shot": Start to End;
"loop": Start to the loop's end, then round from the loop's start; "pong": the same, going backward to the loop's
start and forward again), xfade (ms: the crossfade where a loop turns or jumps), adsr ({a, d, s, r}: attack, decay and
release in ms, sustain in percent), taps ([{s, j, len, d, v}]: a note on step s of the lane's sixteenths plays key j for
len steps, d semitones from where its chop is, -14 to 14, left out at 0, at strength v, 1 to 126, left out when full;
those past the lane's end are kept and don't play), sbpm (the song's own tempo here, 40 to 240: the sixteen bars are stretched to it, their pitch kept, and the
lane stays at the mixer's; none: the mixer's tempo), brbpm (the tempo the braces' ms were set at: at another they move
with the audio, so a chop stays where it is in the bars), n (the lane's bars: 1, 2, 4 or 8; none: 2)}, and, each only when set: trans and
ct (the song up or down by semitones, -12 to 12, and cents, -100 to 100, on top of song.semis, its shift to the mix's
key), coff ({"chords": [...], "eighths": [...]}: sixteen chops' own semitones a way of cutting, -7 to 7), pm ("tape":
a moved chop is played faster or slower; none: its length is kept, by a piece of the song made at that pitch), a note's
c ({ab, w}: the loops of the lane it plays on and its chance, as a slicer's step has them; it rests on the others), fill,
vary, drift and pseed (Fill every, Change chops, Density drift and their seed: lane_pass), shotSwing, shotTime,
shotDynamics and feelSeed (Feel, as a one-shot has it), hitGroove (the Master Groove its notes follow, 16 shares of a
16th; the page sends it, and the export gives it, only where the part's gh is 1 and the mix has its hits follow).
One voice: a new note sends the sounding one into its release.
"""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from math import ceil, floor, isfinite, pi

import numpy as np

from .. import config as C
from . import core
from .core import _cache_output
from .common import song_bars
from .groove import clean_groove
from .hits import groove_shift, write_loop
from .kinds import feel_offset_gain, is_schop, shot_feel
from .prep import library, TARGET_RMS
from .render import src_bars
from .slicetune import SKIP_LN, SKIP_SCAN, skip_cond_clean, skip_draw, skip_passes, skip_step_pass, skip_track
from .ssmap import ss_map

SC_V = 1           # bump when a Sample Chops render sounds different (its cache is keyed by it)
SC_KEYS = 16       # chops, one a key
SC_BARS = 16       # bars of the song
SC_LINES = SC_BARS * 8   # 8th-note lines across them
SC_LANE = 2        # bars of the lane, until it is made longer or shorter ...
SC_LANES = (1, 2, 4, 8)                  # ... to one of these
SC_GAP = 0.03      # s: Start at least this far from the next chop's Start and from End
SC_LOOP = 0.2      # s: the loop to begin with, the last of the chop
SC_STEMS = ("other", "bass", "vocals")   # (a song's layers that can sound; its drums and tops never do)
SC_HARMONY = ("other", "bass")           # (what the chord changes are heard on, whatever layers are switched off)
SC_WAYS = ("hold", "shot", "loop", "pong")
SC_ADSR = dict(a=2, d=300, s=100, r=20)  # (ms, ms, percent, ms)
SC_XFADE = 30      # ms
SC_BPM = (40, 240)   # the slowest and the fastest a song can be set to
SC_TRANS, SC_CT, SC_COFF, SC_NOTE = 12, 100, 7, 14   # how far a song (semitones, cents), a chop and a note of the lane (semitones) can be moved
SC_MOST = 48                             # semitones from the record a piece is made at, either way (all of the above and the mix's key come to 40 or so)
SC_HALVES = SC_BARS * 2                  # half bars across the sixteen: a moved chop's piece begins and ends on one


def _cl(lo, v, hi):
    return max(lo, min(hi, v))


def _rnd(x):
    """JavaScript's Math.round (halves go up)."""
    return int(floor(x + 0.5))


def _num(v):
    return v if type(v) in (int, float) and isfinite(v) else None


# ---- where the chops begin: the chord changes on the 8th-note grid
def chord_lines(harm, sr, bpm):
    """The sixteen 8th-note lines where the harmony changes most. harm: the song's sixteen bars at bpm, its bass and
    instruments, mono. Chroma an 8th note; a line's change is how far the two 8ths after it are from the two before
    it; a change counts more on a strong line of the bar (its first beat, then its third, the other beats, then the
    off-beats) and only where it is the strongest of its neighbours. The first line is always in; no two are within
    half a bar of each other (a quarter note, where the song has too few). -> sorted line numbers, 0..127"""
    import librosa
    rate, hop = 22050, 512
    h = librosa.resample(np.asarray(harm, np.float32), orig_sr=sr, target_sr=rate)
    ch = librosa.feature.chroma_cqt(y=h, sr=rate, hop_length=hop)
    e8 = 240.0 / bpm / 8
    fr = lambda t: int(round(t * rate / hop))
    cells = np.stack([ch[:, fr(i * e8):max(fr(i * e8) + 1, fr((i + 1) * e8))].mean(1) if fr(i * e8) < ch.shape[1] else np.zeros(12)
                      for i in range(SC_LINES)], 1)
    cells = cells / (np.linalg.norm(cells, axis=0, keepdims=True) + 1e-9)

    def change(i, w=2):
        a, b = cells[:, max(0, i - w):i].mean(1), cells[:, i:min(SC_LINES, i + w)].mean(1)
        return 1 - float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
    raw = [0.0] + [change(i) for i in range(1, SC_LINES)]
    weight = lambda i: 1.0 if i % 8 == 0 else 0.85 if i % 4 == 0 else 0.6 if i % 2 == 0 else 0.4
    peaks = sorted((i for i in range(1, SC_LINES) if raw[i] >= raw[i - 1] and raw[i] >= raw[min(SC_LINES - 1, i + 1)]),
                   key=lambda i: -raw[i] * weight(i))
    picked = [0]
    for gap in (4, 2, 1):
        for i in peaks + [i for i in range(1, SC_LINES) if gap == 1]:   # (a song with no changes left: any line a step from the others)
            if len(picked) >= SC_KEYS:
                break
            if all(abs(i - j) >= gap for j in picked):
                picked.append(i)
    return sorted(picked)


def clean_lines(v):
    """A part's chord-change lines as kept: sixteen different whole numbers in order, 0..127, or None."""
    if not isinstance(v, list) or len(v) != SC_KEYS:
        return None
    if any(type(x) is not int or not 0 <= x < SC_LINES for x in v) or any(b <= a for a, b in zip(v, v[1:])):
        return None
    return list(v)


# ---- the sixteen bars
def clean_song(v):
    """A part's song as its audio reads it: (track, first bar, the song's bars to one of the mixer's, semitones), or
    None."""
    if not isinstance(v, dict):
        return None
    try:
        track, bar0, k = int(v["track"]), float(v.get("bar0") or 0), float(v.get("k") or 1)
        semis = round(float(v.get("semis") or 0), 2) or 0.0
    except (KeyError, TypeError, ValueError):
        return None
    if not (isfinite(bar0) and isfinite(k) and isfinite(semis)) or bar0 < 0 or k <= 0:
        return None
    return track, bar0, k, semis


def chop_shifts(p):
    """What a part moves its song by, on top of its shift to the mix's key, and each chop beside that:
    (semitones, cents, [sixteen semitones], whether a moved chop changes speed)."""
    v = lambda x, most: _cl(-most, _rnd(_num(x) or 0), most)
    co = p.get("coff")
    co = co.get("eighths" if p.get("cutby") == "eighths" else "chords") if isinstance(co, dict) else None
    co = co if isinstance(co, list) else []
    coff = [v(co[j], SC_COFF) if j < len(co) else 0 for j in range(SC_KEYS)]
    return v(p.get("trans"), SC_TRANS), v(p.get("ct"), SC_CT), coff, p.get("pm") == "tape"


def moved_song(p):
    """A part's song at the pitch it plays at: its own shift with the part's semitones and cents."""
    song, (trans, ct, _, _) = p.get("song"), chop_shifts(p)
    s = clean_song(song)
    return dict(song, semis=round(s[3] + trans + ct / 100, 2)) if s and (trans or ct) else song


def _stem_bars(track, stem, bar0, n):
    """n of a song's bars of one stem as they are, two channels; None when the song has no such file."""
    f = core.DIR / f"t{int(track)}" / f"{stem}.flac"
    return _file_bars(str(f), f.stat().st_mtime_ns, tuple(library()[int(track)]["bars"]), bar0, n) if f.is_file() else None


@lru_cache(maxsize=len(SC_STEMS))   # (one song's: the next tempo of a drag is stretched from them at once)
def _file_bars(f, changed, bars, bar0, n):
    y = song_bars(f, bars, bar0, n, C.SR)[0]
    y = np.repeat(y, 2, 0) if y.shape[0] == 1 else y[:2]
    y.setflags(write=False)
    return y


def _to_length(y, semis, N):
    """Audio stretched to exactly N frames and shifted by semis (its tempo to the mixer's, its key to the mix's)."""
    if semis or abs(N / max(1, y.shape[1]) - 1) > 1e-4:
        z = ss_map(y, [0, y.shape[1]], [0, N], N, semis=float(semis))
        if z is None:   # (no compiler here: the same stretch through its Python binding, a layer at a time)
            from ..stretch import signalsmith
            z = signalsmith(y, float(semis), N / max(1, y.shape[1]))
        y = z
    return (y[:, :N] if y.shape[1] >= N else np.pad(y, ((0, 0), (0, N - y.shape[1])))).astype(np.float32)


def chops_layers(song, bpm):
    """The sixteen bars a part cuts, a cached file a layer (core.CACHE sc-<hash>-<stem>.wav, and sc-<hash>.json):
    sixteen of the mixer's bars of the song from its first bar (k of the song's to each), at bpm, shifted by the
    song's semitones. One gain for all the layers, so their balance stays the song's; together they are as loud as a
    stem's loop (prep.TARGET_RMS). The chord changes are found on them once a song (chord_lines), whatever the tempo.
    A song that is gone, or one with none of the layers: ValueError.
    -> {files: {stem: path}, lines: [sixteen], dur: seconds, level: the gain}"""
    s = clean_song(song)
    if s is None:
        raise ValueError("Sample Chops has no song to cut")
    track, bar0, k, semis = s
    if track not in library():
        raise ValueError("that song is not prepared any more")
    bpm = float(bpm)
    h = hashlib.sha1(json.dumps([SC_V, track, bar0, k, semis, round(bpm, 3)]).encode()).hexdigest()[:16]
    side = core.CACHE / f"sc-{h}.json"
    files = lambda stems: {st: core.CACHE / f"sc-{h}-{st}.wav" for st in SC_STEMS if st in stems}
    if side.exists():
        try:
            kept = json.loads(side.read_text())
            f = files(kept["stems"])
            if f and all(x.exists() for x in f.values()) and clean_lines(kept["lines"]):
                if "level" in kept:
                    return dict(files=f, lines=kept["lines"], dur=float(kept["dur"]), level=float(kept["level"]))   # (one from before there were pieces has none: made again, the same)
        except (OSError, ValueError, KeyError, TypeError):
            pass
    N = _rnd(SC_BARS * 240.0 / bpm * C.SR)
    raw = {st: _stem_bars(track, st, bar0, src_bars(SC_BARS, k)) for st in SC_STEMS}
    raw = {st: y for st, y in raw.items() if y is not None and y.shape[1] > 1}
    with ThreadPoolExecutor(len(SC_STEMS)) as ex:   # (the stretcher lets go of Python: the layers take as long as one)
        got = dict(zip(raw, ex.map(lambda y: _to_length(y, semis, N), raw.values())))
    if not got:
        raise ValueError("that song has no instruments, bass or vocals to cut")
    whole = sum(got.values())
    rms, peak = float(np.sqrt(np.mean(whole ** 2) + 1e-12)), float(np.abs(whole).max() + 1e-9)
    level = min(TARGET_RMS / rms, 0.9 / peak, 60.0)
    core.CACHE.mkdir(parents=True, exist_ok=True)
    found = core.CACHE / f"sc-{hashlib.sha1(json.dumps([SC_V, track, bar0, k]).encode()).hexdigest()[:16]}-lines.json"
    try:
        lines = clean_lines(json.loads(found.read_text()))
    except (OSError, ValueError):
        lines = None
    if not lines:
        lines = chord_lines(sum([got[st] for st in SC_HARMONY if st in got] or list(got.values())).mean(0), C.SR, bpm)
        with _cache_output(found) as tmp:
            tmp.write_text(json.dumps(lines))
    f = files(got)
    for st, out in f.items():
        with _cache_output(out) as tmp:
            write_loop(tmp, got[st] * level, "PCM_16")
    with _cache_output(side) as tmp:
        tmp.write_text(json.dumps(dict(stems=list(f), lines=lines, dur=N / C.SR, level=level)))
    return dict(files=f, lines=lines, dur=N / C.SR, level=level)


def _half(h, bpm):
    """The sample half bar h of the sixteen bars begins on at bpm."""
    return _rnd(h * 120.0 / bpm * C.SR)


def piece_halves(c, fade, release, bpm):
    """The half bars a moved chop needs of the song: those that hold its Start to its End with the Fade and the Release
    after it, and one more either side (so its braces can be dragged a little on the same piece). c: chop_times'. The
    page asks for the same (mx-schop-pitch.js)."""
    hb = 120.0 / bpm
    h0 = _cl(0, floor(c["a"] / hb + 1e-6) - 1, SC_HALVES - 1)
    return h0, _cl(h0 + 1, ceil((c["b"] + fade / 1000 + release) / hb - 1e-6) + 1, SC_HALVES)


def chop_piece(song, bpm, lay, h0, h1, semis):
    """Half bars h0 to h1 of the sixteen, the layers of lay together, as chops_layers has them but semis from the record:
    one pass from the song's file, at the gain of its layers. A cached file (core.CACHE sc-<hash>.wav); its first sample
    is _half(h0)."""
    m, (track, bar0, k, own), bpm = chops_layers(song, bpm), clean_song(song), float(bpm)
    lay, semis = clean_lay(lay, m["files"]), round(float(semis), 2) or 0.0
    h = hashlib.sha1(json.dumps([SC_V, "piece", track, bar0, k, own, round(bpm, 3), lay, h0, h1, semis]).encode()).hexdigest()[:16]
    out = core.CACHE / f"sc-{h}.wav"
    if out.exists():
        return out
    N = _rnd(SC_BARS * 240.0 / bpm * C.SR)
    a, b = _half(h0, bpm), min(N, _half(h1, bpm))
    raw = [_stem_bars(track, st, bar0, src_bars(SC_BARS, k)) for st in lay]
    M = min(y.shape[1] for y in raw)
    y = sum(y[:, _rnd(a / N * M):_rnd(b / N * M)] for y in raw)
    with _cache_output(out) as tmp:
        write_loop(tmp, _to_length(y, semis, b - a) * m["level"], "PCM_16")
    return out


def chop_pieces(song, bpm, lay, pieces):
    """Several of them, as the page asks for them. -> [{url (relative to the library), h0}] in the order asked"""
    ok = lambda x: isinstance(x, (list, tuple)) and len(x) == 3 and all(type(v) is int for v in x[:2]) and 0 <= x[0] < x[1] <= SC_HALVES \
        and _num(x[2]) is not None and abs(x[2]) <= SC_MOST
    if not isinstance(pieces, list) or len(pieces) > 4 * SC_KEYS or not all(map(ok, pieces)):
        raise ValueError("those are not half bars of Sample Chops")
    chops_layers(song, bpm)          # (their gain, once)
    with ThreadPoolExecutor(4) as ex:
        files = list(ex.map(lambda x: chop_piece(song, bpm, lay, *x), pieces))
    return [dict(url=str(f.relative_to(C.LIB_ROOT)), h0=x[0]) for f, x in zip(files, pieces)]


def chops_material(song, bpm):
    """What the page needs to play a part: its layers' files (relative to the library), how long they are and the
    chord-change lines found on them (a part that has its lines keeps its own).
    -> {urls: {stem: url}, dur, lines}"""
    m = chops_layers(song, bpm)
    return dict(urls={st: str(f.relative_to(C.LIB_ROOT)) for st, f in m["files"].items()}, dur=m["dur"], lines=m["lines"])


def clean_lay(v, have=SC_STEMS):
    """A part's layers that sound, in the layers' own order: the ones it names that the song has; all of the song's
    when it names none of them (one always sounds)."""
    on = [st for st in SC_STEMS if st in have and isinstance(v, list) and st in v]
    return on or [st for st in SC_STEMS if st in have]


def sample_bpm(p, bpm):
    """The tempo a part's song is stretched to: its own, or the mixer's (bpm)."""
    v = _num(p.get("sbpm"))
    return float(_cl(SC_BPM[0], v, SC_BPM[1]) if v else bpm)


def chops_mix(p, bpm):
    """The sixteen bars a part plays in a mix at bpm: its layers that are switched on, summed. -> (2, N) float32"""
    import soundfile as sf
    m = chops_layers(moved_song(p), sample_bpm(p, bpm))
    return sum(sf.read(str(m["files"][st]), dtype="float32", always_2d=True)[0].T for st in clean_lay(p.get("lay"), m["files"]))


# ---- the page's twins (mx-schop.js scLines, scTimes, scLoopBuf): keep them together
def chop_lines(p):
    """[(the 8th-note line a key's chop begins on, the 8ths to the next line)], sixteen (mx-schop.js scLines)."""
    if p.get("cutby") == "eighths":
        w = _cl(0, int(_num(p.get("bar8")) or 0), SC_BARS - 2)
        return [(w * 8 + i, 1) for i in range(SC_KEYS)]
    lines = clean_lines(p.get("lines")) or list(range(0, SC_LINES, 8))
    return [(x, (lines[i + 1] if i + 1 < SC_KEYS else SC_LINES) - x) for i, x in enumerate(lines)]


def chop_times(p, bpm):
    """Each key's braces in seconds from the top of the sixteen bars: [{a, b, ls, le, g}] (mx-schop.js scTimes).
    bpm: the song's tempo (sample_bpm). Start is kept from before the song; End after Start and inside the bars; the
    loop's two inside them. What was set in ms was set at brbpm: it is as far along the bars at any other tempo."""
    at = _num(p.get("brbpm"))
    r = at / bpm if at and at > 0 else 1.0
    e8 = 240.0 / bpm / 8
    dur = SC_LINES * e8
    lines = chop_lines(p)
    br = (p.get("braces") or {}).get("eighths" if p.get("cutby") == "eighths" else "chords")
    br = br if isinstance(br, list) else []
    o = [br[j] if j < len(br) and isinstance(br[j], dict) else {} for j in range(SC_KEYS)]
    starts = [max(0.0, e * e8 + (_num(o[j].get("a")) or 0) / 1000 * r) for j, (e, _) in enumerate(lines)]
    out = []
    for j, (e, n) in enumerate(lines):
        g = e * e8
        g_end = g + n * e8
        a = starts[j]
        nxt = starts[j + 1] if j + 1 < SC_KEYS else g_end
        ob, ols, ole = _num(o[j].get("b")), _num(o[j].get("ls")), _num(o[j].get("le"))
        b = _cl(a + SC_GAP, nxt if ob is None else g_end + ob / 1000 * r, dur)
        le = b if ole is None else _cl(a + 0.02, g + ole / 1000 * r, b)
        ls = _cl(a + 0.005, le - SC_LOOP * r if ols is None else g + ols / 1000 * r, le - 0.01)
        out.append(dict(a=a, b=b, ls=ls, le=le, g=g))
    return out


def _span(mix, i0, i1):
    """mix[:, i0:i1], silent outside the audio."""
    n = mix.shape[1]
    out = np.zeros((mix.shape[0], max(0, i1 - i0)), mix.dtype)
    a, b = max(0, i0), min(n, i1)
    if b > a:
        out[:, a - i0:b - i0] = mix[:, a:b]
    return out


def loop_audio(mix, sr, a, ls, le, fade, back):
    """A looping chop's audio (mx-schop.js scLoopBuf): Start to the loop's end once, then the round, which a voice
    plays over and over: the loop from its start (loop), or backward to its start and forward again (back and forth).
    Where it turns or jumps, what was playing carries on for the fade and goes down while what comes next comes up
    (equal power; at most half the loop). -> ((ch, lead + round) array, lead in samples)"""
    A = _rnd(a * sr)
    LS = max(A, _rnd(ls * sr))
    LE = max(LS + 64, _rnd(le * sr))
    L, lead = LE - LS, LE - A
    X = max(0, min(_rnd(fade / 1000 * sr), L // 2))
    out = np.zeros((mix.shape[0], lead + (2 * L if back else L)), np.float64)
    out[:, :lead] = _span(mix, A, LE)
    body = _span(mix, LS, LE).astype(np.float64)
    f = np.arange(X) / X if X else np.zeros(0)
    up, dn = np.sin(f * pi / 2), np.cos(f * pi / 2)
    if back:
        out[:, lead:lead + L] = body[:, ::-1]
        out[:, lead + L:] = body
        out[:, lead:lead + X] = out[:, lead:lead + X] * up + _span(mix, LE, LE + X) * dn                    # (the turn at the loop's end: forward carries on)
        out[:, lead + L:lead + L + X] = out[:, lead + L:lead + L + X] * up + _span(mix, LS - X, LS)[:, ::-1] * dn   # (the turn at its start: backward carries on)
    else:
        out[:, lead:] = body
        out[:, lead:lead + X] = out[:, lead:lead + X] * up + _span(mix, LE, LE + X) * dn
    return out, lead


def clean_adsr(v):
    """A part's envelope in seconds and a 0..1 sustain, as the page's voice has it: {a, dc, s, r}."""
    v = v if isinstance(v, dict) else {}
    ms = lambda k: _cl(0, _num(v.get(k)) if _num(v.get(k)) is not None else SC_ADSR[k], 2000)
    s = _num(v.get("s"))
    return dict(a=max(0.001, ms("a") / 1000), dc=max(0.001, ms("d") / 1000), s=_cl(0, SC_ADSR["s"] if s is None else s, 100) / 100, r=max(0.004, ms("r") / 1000))


def lane_bars(p):
    """How many bars a part's lane has."""
    n = p.get("n")
    return n if type(n) is int and n in SC_LANES else SC_LANE


def clean_taps(v, bars=SC_LANE):
    """A lane's notes in order, one a step (the later of two on one step, as the page's scWrite keeps it), without those
    past its end: [(step, key, steps long)], with a fourth, its semitones from its chop's, where a note has some, a
    fifth, its strength (1 to 126 of 127), where it isn't full, and a sixth, its rule {ab, w}, where it has one."""
    steps, at = 16 * bars, {}
    for n in v if isinstance(v, list) else []:
        if not isinstance(n, dict):
            continue
        s, j, ln = n.get("s"), n.get("j"), n.get("len")
        if type(s) is int and type(j) is int and 0 <= s < steps and 0 <= j < SC_KEYS:
            d = _cl(-SC_NOTE, _rnd(_num(n.get("d")) or 0), SC_NOTE)
            vel = _num(n.get("v"))
            vel = 127 if vel is None else _cl(1, _rnd(vel), 127)
            c = {k: x for k, x in (skip_cond_clean(n.get("c")) or {}).items() if k in ("ab", "w")}
            at[s] = (s, j, max(1, min(int(ln) if type(ln) in (int, float) and isfinite(ln) else 1, steps - s)), *([d, vel, c] if c else [d, vel] if vel < 127 else [d] if d else []))
    return [at[s] for s in sorted(at)]


def _env_at(d, e):
    """The envelope's level d seconds into a voice that has not been let go (mx-schop.js scEnvAt)."""
    a, dc, s = e["a"], e["dc"], e["s"]
    return np.where(d <= 0, 0.0, np.where(d < a, d / a, np.where(d < a + dc, 1 - (1 - s) * (d - a) / dc, s)))


def _at_rate(y, pos, back=None):
    """y read at the positions pos, on straight lines between its samples, silent outside it. back: the sample that
    comes after its last one (a loop's start)."""
    i = np.floor(pos).astype(np.int64)
    f, n = pos - i, y.shape[1]
    j = i + 1 if back is None else np.where(i + 1 < n, i + 1, back)
    get = lambda q: np.where((q >= 0) & (q < n), y[:, np.clip(q, 0, n - 1)], 0.0)  # noqa: E731
    return get(i) * (1 - f) + get(j) * f


def chop_audio(mix, sr, chop, way, fade, n, loops=None, rate=1.0):
    """n samples of a chop from its Start, before any envelope: hold and shot play the song on (whoever asks ends them at
    End), the loops go round. rate: how fast it is played (a chop moved as tape is). -> (ch, n) float64"""
    if way in ("loop", "pong"):
        key = (way, chop["a"], chop["ls"], chop["le"], fade)
        buf, lead = loops[key] if loops is not None and key in loops else loop_audio(mix, sr, chop["a"], chop["ls"], chop["le"], fade, way == "pong")
        if loops is not None:
            loops[key] = (buf, lead)
        i = np.arange(n) if rate == 1 else np.arange(n) * rate
        rnd_len = buf.shape[1] - lead
        i = np.where(i < lead, i, lead + (i - lead) % rnd_len)
        return buf[:, i] if rate == 1 else _at_rate(buf, i, lead)
    A = _rnd(chop["a"] * sr)
    if rate == 1:
        return _span(mix, A, A + n).astype(np.float64)
    return _at_rate(_span(mix, A, A + int(ceil(n * rate)) + 2).astype(np.float64), np.arange(n) * rate)


def voice_audio(mix, sr, chop, way, fade, env, off, loops=None, rate=1.0):
    """One voice from its Start: its sound (chop_audio) for `off` seconds under the envelope, then its release.
    -> (ch, samples) float64"""
    n_off = max(0, _rnd(off * sr))
    n = n_off + _rnd(env["r"] * sr)
    y = chop_audio(mix, sr, chop, way, fade, n, loops, rate)
    t = np.arange(n) / sr
    level = float(_env_at(np.float64(n_off / sr), env))
    g = np.where(np.arange(n) < n_off, _env_at(t, env), level * np.clip(1 - (t - n_off / sr) / env["r"], 0, 1))
    return y * g


def chop_ways(p):
    """How a part plays its chops: (its way, the loops' crossfade in ms, its envelope: clean_adsr)."""
    return p.get("way") if p.get("way") in SC_WAYS else "hold", _cl(0, _num(p.get("xfade")) if _num(p.get("xfade")) is not None else SC_XFADE, 200), clean_adsr(p.get("adsr"))


def as_tape(p, move):
    """Whether a chop that sounds move semitones from the song is played faster or slower for it (else its length is kept:
    a piece of the song at its pitch). The one place that decides it."""
    return bool(move) and chop_shifts(p)[3]


def chop_rate(p, move):
    """How fast a chop is played that sounds move semitones from the song: 1, or those semitones as tape."""
    return 2 ** (move / 12) if as_tape(p, move) else 1.0


def lane_whole(p):
    """The lane's notes with all they have: [(step, key, steps long, semitones from its chop's, strength, rule or None)]."""
    return [(*n, *(0, 127, None)[len(n) - 3:]) for n in clean_taps(p.get("taps"), lane_bars(p))]


def lane_passes(p):
    """How many times round the lane the strip and the Live set hold, as one loop."""
    return skip_passes([n[5] for n in lane_whole(p)], skip_track(p), 16 * lane_bars(p))


def lane_pass(p, k):
    """The notes that play the k-th time round (from 0), as lane_whole has them without their rules. Change chops (vary):
    a note may take the chop of another of the lane's, with that one's semitones, and keeps its step, length, strength and
    rule: above 0 the lane's own chops dealt out again each time, below 0 one that stays until the next change. Density
    drift takes notes out, the softest first, never adds any. A note off its loops, or whose chance misses, rests."""
    N, t = lane_whole(p), skip_track(p)
    n, seed, vary = len(N), t["seed"], t["vary"]
    out, pr = list(N), (vary / 100) ** 2
    if vary > 0:
        dealt = sorted(range(n), key=lambda i: (skip_draw(seed, k, i, SKIP_LN["perm"]), i))
        takes = [i for i, x in enumerate(N) if pr >= 1 or skip_draw(seed, k, x[0], SKIP_LN["vary"]) < pr]
        for i, q in zip(takes, dealt):
            out[i] = (N[i][0], N[q][1], N[i][2], N[q][3], *N[i][4:])
    elif vary < 0:
        for i, x in enumerate(N):
            m = next((m for m in range(k, max(0, k - SKIP_SCAN), -1) if skip_draw(seed, m, x[0], SKIP_LN["vary"]) < pr), None)
            if m is not None:
                q = int(floor(skip_draw(seed, m, x[0], SKIP_LN["pick"]) * n))
                out[i] = (x[0], N[q][1], x[2], N[q][3], *x[4:])
    rest = set()
    if t["drift"] and n:
        weak = sorted(N, key=lambda x: (-(1 - x[4] / 127 + 0.3 * skip_draw(seed, 0, x[0], SKIP_LN["rank"])), -x[0]))
        rest = {x[0] for x in weak[:_rnd(skip_draw(seed, k, 0, SKIP_LN["drift"]) * t["drift"] / 100 * n)]}
    return [x[:5] for x in out if x[0] not in rest and skip_step_pass(x[5], seed, k, x[0], t["fill"])["plays"]]


def lane_groove(p):
    """The Master Groove a part's notes follow (16 shares of a 16th), or None."""
    g = clean_groove(p.get("hitGroove"))
    return g if g and any(g) else None


def lane_hits(p, bpm, passes=None, pass_offset=0):
    """The notes of so many times round the lane (lane_passes when not said) as they sound: [(step, counted on from the
    first time round, key, semitones from the song: the chop's own and the note's, seconds until it is let go, strength 1 to
    127, seconds it comes after its step, gain)]. It is let go at the first of the note's end, the chop's End (hold; shot
    stops only there) and the next note that plays, which sends it into its release. A note begins, and its end lies, where
    Feel and the groove put their lines (kinds.feel_offset_gain). bpm: the mixer's."""
    steps, sl, P = 16 * lane_bars(p), 240.0 / bpm / 16, passes or lane_passes(p)
    chops, way, coff, groove = chop_times(p, sample_bpm(p, bpm)), chop_ways(p)[0], chop_shifts(p)[2], lane_groove(p)
    line = [feel_offset_gain(p, s, sl, groove_shift(groove, s, sl)) for s in range(steps)]
    N = [(k * steps + x[0], *x[1:]) for k in range(P) for x in lane_pass(p, k + pass_offset)]
    out = []
    for i, (s, j, ln, d, vel) in enumerate(N):
        move = coff[j] + d
        c, r, (o, gain) = chops[j], chop_rate(p, move), line[s % steps]
        nxt = N[i + 1][0] if i + 1 < len(N) else N[0][0] + P * steps
        offs = [(nxt - s) * sl + (line[nxt % steps][0] - o)]
        if way in ("hold", "shot"):
            offs.append((c["b"] - c["a"]) / r)
        if way != "shot":
            offs.append(ln * sl + (line[(s + ln) % steps][0] - o))
        out.append((s, j, move, min(offs), vel, o, gain))
    return out


def lane_notes(p, bpm):
    """lane_hits without its last two: (step, key, semitones, seconds until it is let go, strength)."""
    return [h[:5] for h in lane_hits(p, bpm)]


def moved_chops(p, bpm, hits=None):
    """The chops of a part's lane that are moved with their length kept, each from a piece of the song at its own pitch:
    {(key, semitones from the song): ((2, n) float32, the sample of the sixteen bars it begins on)}. bpm: the mixer's.
    hits: lane_hits', when at hand."""
    import soundfile as sf
    keys = sorted({(j, move) for _, j, move, *_ in (hits if hits is not None else lane_hits(p, bpm)) if move and not as_tape(p, move)})
    if not keys:
        return {}
    at, song, (_, fade, env) = sample_bpm(p, bpm), moved_song(p), chop_ways(p)
    own, times = clean_song(song)[3], chop_times(p, at)
    halves = {j: piece_halves(times[j], fade, env["r"], at) for j, _ in keys}
    chops_layers(song, at)
    with ThreadPoolExecutor(4) as ex:
        files = list(ex.map(lambda x: chop_piece(song, at, p.get("lay"), *halves[x[0]], _cl(-SC_MOST, own + x[1], SC_MOST)), keys))
    return {x: (sf.read(str(f), dtype="float32", always_2d=True)[0].T, _half(halves[x[0]][0], at)) for x, f in zip(keys, files)}


def moved_times(c, at, sr):
    """A chop's braces (chop_times) in seconds from sample at of the sixteen bars, where its piece begins."""
    return {k: v - at / sr for k, v in c.items()}


def lane_audio(mix, sr, bpm, p, moved=None, passes=None, pass_offset=0):
    """The lane as audio, as often round as its rules take (lane_passes, or as said): each note a voice from its step
    (lane_hits). What sounds past the end comes round to the start. bpm: the mixer's; mix: the sixteen bars at the song's
    (chops_mix), (ch, N); moved: the chops that play a piece of their own (moved_chops). -> (ch, samples) float32"""
    P = passes or lane_passes(p)
    steps, sl = 16 * lane_bars(p) * P, 240.0 / bpm / 16
    total = _rnd(steps * sl * sr)
    out = np.zeros((mix.shape[0], total), np.float64)
    (way, fade, env), chops, loops = chop_ways(p), chop_times(p, sample_bpm(p, bpm)), {}
    for s, j, move, off, vel, late, gain in lane_hits(p, bpm, P, pass_offset):
        src, c, kept = mix, chops[j], loops.setdefault(None, {})
        if moved and (j, move) in moved:
            src, at = moved[j, move]
            c, kept = moved_times(c, at, sr), loops.setdefault((j, move), {})
        y = voice_audio(src, sr, c, way, fade, env, off, kept, chop_rate(p, move))
        if vel < 127 or gain != 1:
            y = y * (vel / 127 * gain)
        at = _rnd((s * sl + late) * sr) % total
        while y.shape[1]:
            k = min(y.shape[1], total - at)
            out[:, at:at + k] += y[:, :k]
            y, at = y[:, k:], 0
    return out.astype(np.float32)


# ---- the lane as a loop
def chops_play(p):
    """Whether a part has something to play: a song and a note in its lane (the page's scPlays)."""
    return is_schop(p) and clean_song(p.get("song")) is not None and bool(clean_taps(p.get("taps"), lane_bars(p)))


def chops_fields(p):
    """What a part plays, as its render's cache key and the play strip's "same audio" read it: its song, the layers
    it names, the way it is cut with that way's braces, how a chop plays, the lane's notes and the song's own
    tempo; then, each only when it has it, its pitch, its lane's bars (not two) and its feel and variations (a part from
    before is known as it was)."""
    trans, ct, coff, tape = chop_shifts(p)
    taps, bars = clean_taps(p.get("taps"), lane_bars(p)), lane_bars(p)
    tape = tape and (any(coff) or any(any(n[3:4]) for n in taps))
    t, feel, groove = skip_track(p), shot_feel(p), lane_groove(p)
    drawn = t["vary"] or t["drift"] or any(0 < n[5].get("w", 1) < 1 for n in taps if len(n) > 5)
    human = [["feel", t["fill"], t["vary"], t["drift"], t["seed"] if drawn else 1, feel, groove]] if t["fill"] or t["vary"] or t["drift"] or drawn or feel or groove else []
    pitch = [["pitch", trans, ct, coff, tape]] if trans or ct or any(coff) or tape else []
    eighths = p.get("cutby") == "eighths"
    br = (p.get("braces") or {}).get("eighths" if eighths else "chords")
    br = [[_num((x or {}).get(f) if isinstance(x, dict) else None) for f in ("a", "b", "ls", "le")] for x in (br if isinstance(br, list) else [])][:SC_KEYS]
    while br and not any(v for v in br[-1]):   # (braces nobody moved: the same audio as none)
        br.pop()
    return [clean_song(p.get("song")), clean_lay(p.get("lay")),
            ["eighths", _cl(0, int(_num(p.get("bar8")) or 0), SC_BARS - 2)] if eighths else ["chords", clean_lines(p.get("lines"))],
            br, p.get("way") if p.get("way") in SC_WAYS else "hold", _cl(0, _num(p.get("xfade")) if _num(p.get("xfade")) is not None else SC_XFADE, 200),
            clean_adsr(p.get("adsr")), taps, sample_bpm(p, 0), _num(p.get("brbpm")), *pitch, *([["bars", bars]] if bars != SC_LANE else []), *human]


def schop_loop(p, bpm, out, passes=None, pass_offset=0):
    """A Sample Chops lane as one loop at bpm (the play strip plays it; the Live set gets it as a clip), as often round as
    its rules take or as said, from that pass on: written to out as a WAV. -> its length in beats"""
    P = passes or lane_passes(p)
    write_loop(out, lane_audio(chops_mix(p, bpm), C.SR, float(bpm), p, moved_chops(p, bpm, lane_hits(p, bpm, P, pass_offset)), P, pass_offset), "FLOAT")
    return lane_bars(p) * 4 * P


def schop_render(p, bpm):
    """schop_loop, cached (core.CACHE sc-<hash>.wav). -> the file"""
    h = hashlib.sha1(json.dumps([SC_V, chops_fields(p), round(float(bpm), 3)], sort_keys=True, default=str).encode()).hexdigest()[:16]
    out = core.CACHE / f"sc-{h}.wav"
    if out.exists():
        return out
    core.CACHE.mkdir(parents=True, exist_ok=True)
    with _cache_output(out) as tmp:
        schop_loop(p, bpm, tmp)
    return out
