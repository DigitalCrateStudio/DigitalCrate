"""A stretch of a song without a beat, taken as so many bars: a drone, a free piano, a voice alone. It is fitted to the mix's tempo as a whole and stays
free inside. It becomes a sample of the song (a loop with its bars and its own key), not a song with bars, so nothing else has to know of it: it plays
as any kept loop does (mix/loops.py bounce_render), the dice never deal it, and the Library's trash takes it back.

    fitted(secs, bpm)     how many bars it is best taken as, and how much longer it gets: (bars, times)
    make(y, a, b)         the stretch, its end running into its start so that it can go round
    key_of(y, pc, scale)  (pc, scale, clear): the key of the stretch itself; clear False: a drone or noise, which is never moved to a key

CALLS (/api/song/...): asbars (hear: as it will sound, a file; else keep it). Errors are ValueErrors in the user's words."""
import hashlib
import json

import numpy as np

from . import config as C, songbeat

BARS = (1, 2, 3, 4, 6, 8, 12, 16)
SHORT, LONG = 1.0, 60.0           # seconds a stretch may be
LEAST, MOST = 0.7, 1.4            # how much shorter and longer it may get: what the Other stem of a song is held to (mix/core.py STRETCH)
SEAM = 0.025                      # seconds over which its end runs into its start
CLEAR = 0.6                       # how well the notes of a stretch have to agree with a key for it to be moved


def fitted(secs, bpm):
    n = min(BARS, key=lambda n: abs(np.log(n * 240 / bpm / secs)))
    return n, n * 240 / bpm / secs


def make(y, a, b):
    """y (2, n) of the whole song, a and b in seconds -> the stretch, exactly b - a long."""
    i, n, x = int(round(a * C.SR)), int(round((b - a) * C.SR)), int(SEAM * C.SR)
    out, more = y[:, i:i + n].copy(), y[:, i + n:i + n + x]
    k = more.shape[1]
    if k == x:              # (what comes after it in the song fades out under its start)
        up = np.sin(np.linspace(0, np.pi / 2, x, dtype=np.float32))
        out[:, :x] = out[:, :x] * up + more * up[::-1]
    else:                   # (it ends with the song)
        up = np.linspace(0, 1, x, dtype=np.float32)
        out[:, :x] *= up
        out[:, -x:] *= up[::-1]
    return out


def key_of(y, pc=0, scale="minor"):
    import librosa
    from .analyze import sample_key
    from .audio import to_mono22
    chroma = librosa.feature.chroma_cqt(y=to_mono22(y), sr=C.SR // 2, hop_length=1024, norm=None).mean(1)
    chroma = chroma / (chroma.max() + 1e-9)
    if chroma.std() < 0.05 * chroma.max() or np.sort(chroma)[::-1][2] < 0.12 * chroma.max():       # (all notes alike: noise; one or two notes: a drone)
        return pc, scale, False, chroma
    p, s, r, how = sample_key(chroma, pc, scale)
    return p, s, how == "sample" and r >= CLEAR, chroma


def _shift(pc, scale, key):
    """Semitones to the mix's key, the short way, as conform.plan does it for a library loop."""
    from .conform import parse_key
    if not key:
        return 0
    tpc, tsc = parse_key(key)
    if scale != tsc:
        tpc = (tpc + 9) % 12 if scale == "minor" else (tpc + 3) % 12
    return (tpc - pc + 6) % 12 - 6


def _asked(req):
    num = lambda k, lo, hi, say: songbeat._num(req, k, lo, hi, say)
    t, r = songbeat._row(req)
    if songbeat._found(t) or songbeat.yours(t):
        raise ValueError(f"“{songbeat._name(r)}” has a beat: its bars can be used in Studio")
    secs = songbeat._song(t, r)[1]
    a = num("from", 0, secs, "the stretch should start inside the song")
    b = num("to", a, secs + 0.05, "the stretch should end inside the song")
    b = min(b, secs)
    if not SHORT <= b - a + 1e-6 <= LONG + 1e-6:
        raise ValueError(f"a stretch is {SHORT:g} to {LONG:g} seconds long")
    bpm = num("bpm", songbeat.SLOW, songbeat.FAST, "the mix has no tempo to fit it to")
    n = req.get("bars")
    if n not in BARS or isinstance(n, bool):
        raise ValueError(f"a stretch can be {', '.join(map(str, BARS[:-1]))} or {BARS[-1]} bars")
    times = n * 240 / bpm / (b - a)
    if not LEAST - 1e-6 <= times <= MOST + 1e-6:
        best = fitted(b - a, bpm)[0]
        raise ValueError(f"as {n} bar{'s' * (n != 1)} it would be {abs(times - 1) * 100:.0f}% {'longer' if times > 1 else 'shorter'}, which is too far"
                         + (f": try {best}" if best != n else ": choose a longer or a shorter stretch"))
    return t, r, a, b, bpm, n, times


def asbars(req):
    """{id, from, to, bars, bpm, key: the mix's, its: its own key as you say it is ("": it has none, so it isn't moved), hear, name}
    -> {bars, times: how much longer, key: its own or null, semis: moved by, url (hear) or row (kept)}"""
    import soundfile as sf
    from .audio import PITCHES, camelot, decode, key_label
    from . import keycheck
    from .songkeys import parse
    t, r, a, b, bpm, n, times = _asked(req)
    f = keycheck.song_file(r["path"])
    pc0 = PITCHES.index(r["key"]) if r["key"] in PITCHES else 0
    name = hashlib.sha1(json.dumps([str(f), f.stat().st_mtime_ns, round(a, 3), round(b, 3), n, round(bpm, 3), req.get("key") or "", req.get("its"), 2]).encode()).hexdigest()[:16]
    out, facts = songbeat._file(name, "asbars"), songbeat._file(name, "asbars").with_suffix(".json")
    if req.get("hear") is True and out.is_file() and facts.is_file():
        return json.loads(facts.read_text())
    y = make(decode(f), a, b)
    peak = float(np.abs(y).max())
    if peak < 1e-4:
        raise ValueError("nothing can be heard in this stretch")
    y *= 0.891 / peak
    pc, scale, clear, chroma = key_of(y, pc0, r["scale"] or "minor")
    if (its := req.get("its")) is not None:
        said = parse(its) if its else (pc, scale == "minor")
        if said is None:
            raise ValueError(f"not a key: {its}")
        pc, scale, clear = said[0], "minor" if said[1] else "major", bool(its)
    semis = _shift(pc, scale, req.get("key")) if clear else 0
    said = dict(bars=n, times=round(times, 4), key=key_label(pc, scale) if clear else None, semis=semis)
    if req.get("hear") is True:
        from . import beat1, cachecap
        from .mix import core
        from .stretch import signalsmith
        N = int(round(n * 240 / bpm * C.SR))
        z = signalsmith(y, float(semis), N / y.shape[1])
        z = z[:, :N] if z.shape[1] >= N else np.pad(z, ((0, 0), (0, N - z.shape[1])))
        out.parent.mkdir(parents=True, exist_ok=True)
        with core._cache_output(out) as tmp:
            sf.write(str(tmp), z.T, C.SR, subtype="PCM_16", format="WAV")
        said["url"] = out.relative_to(C.LIB_ROOT).as_posix()
        facts.write_text(json.dumps(said))
        cachecap.soon(out.parent, beat1.KEEP_GB * 2 ** 30)
        return said
    from .db import connect
    from .edit import store
    from .serve import _slicer_parent, set_fav
    from .taste import log_event
    con = connect()
    parent = dict(dict(clap=None, mood_sims=None), **_slicer_parent(con, t, "other", None))      # (a song with no sample of its own: the sound model is asked at once)
    parent.update(key=PITCHES[pc], scale=scale, camelot=camelot(pc, scale), key_from="sample" if clear else "none",
                  chroma=json.dumps(np.round(chroma, 3).tolist()), note=None, start=0.0)
    at = f"{int(a) // 60}:{int(a) % 60:02d}"
    row = store(parent, parent["path"], y, dict(start=round(a, 3), end=round(b, 3)), str(req.get("name") or f"{songbeat._name(r)} {at}")[:80],
                override=dict(kind="loop", bpm=round(n * 240 / (b - a), 3), bars=n, tag="as bars", category="Chords & Keys", ops=dict(asbars=dict(song=t, **{"from": round(a, 3), "to": round(b, 3)}))),
                prefix="Bars", later=True)
    log_event(row["path"], "star", 1, row["id"])
    set_fav(row["path"], True, row["id"], f"{n} bars of {r['artist']} — {songbeat._name(r)}, from {at}")
    return dict(said, row=row, track=t, artist=r["artist"] or "", title=f"{songbeat._name(r)}, {at}")


CALLS = {("POST", "asbars"): asbars}
