"""The beat of a song in which none was found, set by you: a tempo, and where a first beat falls. Such a song often runs on an exact clock and
only has nothing to hear it by (a voice alone, free guitar). A song whose beat was found is never touched: beat1.py is for those.

    yours(t)                 {bpm, first, voice} or None. Kept in mixtape_songs' fix (beat1.py), where the Mixtape reads the same bpm and first
    laid(fix, secs)          its bar lines, even from the start of the song to its end. In 4/4
    apply(t, tk, bars, secs) what mining and Studio use in place of what was measured; for every other song exactly what came in
    line(taps), ask(...)     the tempo of your taps; and nearer, where the song itself says (see SURE)

CALLS, what the page asks (/api/song/...): beat (about it; keep it, or bpm null: take it back), tapped, stretch (a stretch to tap to or to
check), nobeat (the imported songs Studio leaves out for want of one). The clicks are the page's own: they can be moved while they sound. An error is a ValueError in the user's words.

What the song may say. On fifteen songs of a known tempo, tapped as a person taps (each tap 35 ms off, some left out), the taps alone were 0.3 to
1.2 s off by the end of the song. Asked which tempo near the taps its attacks agree with, eleven to thirteen of the fifteen came out right to 0.1 s,
and none wrong from 12 taps on. Where its attacks lie against the beat is another matter (a singer is late, a guitar early: up to a third
of a second), so the song only ever settles the tempo: the clicks stay where you put them. A tempo you type is never changed."""
import hashlib
import json
import sqlite3
import subprocess
import threading
from collections import OrderedDict
from contextlib import closing
from pathlib import Path

import numpy as np

from . import beat1, config as C, db

LEAST = 16                 # bars a song needs for Studio and the Mixtape
SLOW, FAST = 40.0, 250.0
SR, HOP = 22050, 128
FEW, SURE = 12, (1.07, 1.03)   # how far ahead of every other tempo within 6% the song's own has to be: with fewer taps than FEW, and with more
UNSURE = 0.02             # a beat whose length may be this much off is no answer yet: with a few taps left out it can come out at two thirds
SECS = dict(tap=75.0, start=14.0, middle=14.0, end=14.0)
OF_STEMS = ("stems", "groove", "chords", "tops", "pitch", "clean", "sections")


# ------------------------------------------------------------------ kept

def _of(fix):
    return dict(bpm=float(fix["bpm"]), first=float(fix.get("first") or 0.0), voice=bool(fix.get("voice"))) if fix.get("bpm") else None


def _fix(t):
    """The corrections to a song. Only read: a library that isn't there yet is not made by asking."""
    try:
        with closing(sqlite3.connect(f"{Path(db.DB_PATH).as_uri()}?mode=ro", uri=True, timeout=60)) as con:
            return beat1.fixes(con, [int(t)]).get(int(t), {})
    except (TypeError, sqlite3.OperationalError):
        return {}


def yours(t):
    """The beat you set, as Studio takes it: none for a song Studio found one in, though the Mixtape didn't (only: _where)"""
    f = _fix(t)
    return None if f.get("only") else _of(f)


def grid(t):
    """What the Mixtape lays its bars by; {}: a song whose beat was found."""
    f = _fix(t)
    return {k: f[k] for k in ("bpm", "first", "meter") if k in f} if f.get("bpm") else {}


def laid(fix, secs):
    """Bar lines from the first one that is in the song (one that would fall a moment before its start is at its start)."""
    bar = 240.0 / fix["bpm"]
    a = fix["first"] % bar
    if bar - a < 0.06:
        a -= bar
    return np.maximum(0.0, np.arange(a, secs, bar))


def apply(t, tk, bars, secs):
    """(tk, bars), with your beat in them if you set one: for any other song the very two that came in."""
    fix = yours(t)
    if not fix:
        return tk, bars
    if key := _fix(t).get("key"):
        from .audio import camelot
        from .songkeys import parse
        pc, minor = parse(key if isinstance(key, str) else next(iter(key.values())))
        scale = "minor" if minor else "major"
        tk = dict(tk, pc=pc, scale=scale, camelot=camelot(pc, scale))
    at = laid(fix, secs)
    beats = np.sort(np.concatenate([at + k * 60.0 / fix["bpm"] for k in range(4)]))
    return dict(tk, bpm=fix["bpm"], beats=beats[beats < secs], tempo_ok=True), at


# ------------------------------------------------------------------ heard

def line(taps):
    """Taps (seconds of the song) -> (a beat's length, a second a first beat falls on, how sure the length is: its standard error, how many counted).
    A tap left out, one too many or a stray one is forgiven; after three seconds without any, only those that follow count."""
    t = np.sort(np.asarray(taps, float))
    gaps = np.flatnonzero(np.diff(t) > 3.0)
    t = t[gaps[-1] + 1:] if len(gaps) else t
    if len(t) < 4:
        raise ValueError("a few more taps: at least four in a row")
    d = np.diff(t)
    per = float(np.median(d[d > 0.2])) if (d > 0.2).any() else 0.0
    if not per:
        raise ValueError("these taps are too close together to be a beat")
    t = t[np.r_[True, d > 0.45 * per]]
    d = np.diff(t)
    per = float(np.median(d))
    k = np.r_[0, np.cumsum(np.maximum(1, np.round(d / per)))]
    on = np.ones(len(t), bool)
    for _ in range(4):
        b, a = np.polyfit(k[on], t[on], 1)
        off = np.abs(t - (a + b * k))
        now = off < 3 * max(0.02, 1.4826 * float(np.median(off[on])))
        if (now == on).all() or now.sum() < 4:
            break
        on = now
    x, off = k[on], (t - (a + b * k))[on]
    s = max(0.015, float(np.sqrt((off ** 2).sum() / max(1, on.sum() - 2))))
    mid = float(x.mean())                       # (the first tap is a one; so is every fourth from it, and in their middle the taps say most surely where)
    return float(b), float(a + b * 4 * round(mid / 4)), s / float(np.sqrt(((x - mid) ** 2).sum())), int(on.sum())


def attacks(mono):
    """How much starts at every moment of a song (at SR / HOP a second), its loudest no more than a few others, a little blurred."""
    import librosa
    e = librosa.onset.onset_strength(y=mono, sr=SR, hop_length=HOP, n_fft=1024, lag=4, max_size=3)
    e = np.minimum(e / (np.percentile(e, 95) + 1e-9), 1.5)
    n = int(0.07 * SR / HOP) | 1
    w = np.hanning(n + 2)[1:-1]
    return np.convolve(e, w / w.sum(), "same").astype(np.float32)


def _where_in(e, per):
    """(how much starts on the beats of this length, where in the beat): wherever the song's attacks lie most."""
    rate = SR / HOP
    ph = np.arange(0, per, 0.02)
    at = (ph[:, None] + np.arange(int(len(e) / rate / per))[None] * per) * rate
    v = e[np.clip(at.astype(int), 0, len(e) - 1)].mean(1)
    return float(v.max()), float(ph[int(v.argmax())])


def _agrees(e, per):
    return _where_in(e, per)[0]


def ask(e, per, se):
    """The beat's length near `per` that the song's attacks agree with best, and how far ahead it is of all others up to 6% away (over 1: ahead)."""
    secs = len(e) * HOP / SR
    near = min(0.04, max(0.006, 3.5 * se / per))
    tried = per * (1 + np.arange(-0.06 - near, 0.06 + near, 0.05 / secs))
    v = np.array([_agrees(e, p) for p in tried])
    ours = np.flatnonzero(np.abs(tried / per - 1) <= near)
    p = tried[ours[int(v[ours].argmax())]]
    fine = p * (1 + np.arange(-0.06, 0.061, 0.01) / secs)
    u = [_agrees(e, x) for x in fine]
    p = float(fine[int(np.argmax(u))])
    far = np.abs(tried / p - 1) * secs > 0.6
    return p, max(u) / float(v[far].max())


def _whole(bpm, secs):
    """A whole number that can't be told from it by the end of the song, or else it to two places."""
    return float(round(bpm)) if abs(round(bpm) / bpm - 1) * secs < 0.12 else round(float(bpm), 2)


CLEAR, NEARLY = 1.25, 0.85             # for seems(): so far ahead of all others; and what comes this close is offered too
KIN = (2 / 3, 3 / 2, 3 / 4, 4 / 3)      # what a tempo can be taken for when as much happens between its beats as on them


def seems(e):
    """[{bpm, first}, ...]: the tempo a song shows by itself, without a tap; two, the slower first, where another one a third or a quarter away
    fits nearly as well; []: none is clear (CLEAR of every other from 62 to 124). Of 27 songs of a known tempo 23 got one, or two with the right one
    among them; of 40 made-up ones on no clock, none did."""
    secs = len(e) * HOP / SR
    if secs < 40:
        return []
    mean = float(e.mean())
    much = lambda p: (_agrees(e, p) - mean) * np.sqrt(secs / p)         # (by how many beats it rests on: of few, some always fall well by chance)
    tried = 60 / np.exp(np.arange(np.log(62), np.log(124.5), 0.05 / secs))
    v = np.array([much(p) for p in tried])
    p = float(tried[int(v.argmax())])
    away = lambda r: np.abs(tried / p * r - 1) * secs
    if v.max() < CLEAR * v[np.all([away(1) > 0.6, *(away(r) > 1.2 for r in (1 / 2, 2, *KIN))], axis=0)].max():
        return []

    def nearest(p, by):
        x = p * (1 + np.arange(-by, by + 0.001, 0.01) / secs)
        u = [much(q) for q in x]
        return float(x[int(np.argmax(u))]), max(u)
    p, best = nearest(p, 0.06)
    kin = [(q, u) for q, u in (nearest(p * r, 0.12) for r in KIN) if 60 <= 60 / q <= 160 and u > NEARLY * best]
    if len(kin) > 1:
        return []
    bpm = sorted(_whole(60 / q, secs) for q in (p, *(q for q, _ in kin)))
    return [dict(bpm=b, first=round(_where_in(e, 60 / b)[1], 3)) for b in bpm]


def tempo_of(taps, e):
    """-> {bpm, first, by, taps}. by "song": your taps, and the song agrees with this tempo more than with any other near them; "taps": it doesn't say;
    "more": your taps don't say yet, so go on (no tempo)."""
    per, at, se, n = line(taps)
    if se / per > UNSURE:
        return dict(bpm=None, first=None, by="more", taps=n)
    if not SLOW <= 60 / per <= FAST:
        raise ValueError(f"that is {60 / per:.0f} bpm, which is no tempo to count at")
    secs = len(e) * HOP / SR
    p, lead = ask(e, per, se)
    by = "song" if lead >= SURE[n >= FEW] else "taps"
    if by == "song":
        bpm = _whole(60 / p, secs)
    else:
        bpm = round(60 / per, 1)
    return dict(bpm=round(float(bpm), 2), first=round(at, 3), by=by, taps=n)


# ------------------------------------------------------------------ one song

_HEARD, _LOCK = OrderedDict(), threading.Lock()


def _row(req):
    try:
        t = int(req.get("id"))
    except (TypeError, ValueError):
        raise ValueError("this should be a song") from None
    with closing(db.connect()) as con:
        r = con.execute("SELECT * FROM tracks WHERE id=?", (t,)).fetchone()
    if r is None:
        raise ValueError("this song is not in the library")
    return t, dict(r)


def _name(r):
    return r["title"] or Path(r["path"]).stem


def _song(t, r):
    """(its name on disk, its length, its attacks, where it can be heard, how loud each second is, its waveform): read once (a few seconds), and once for all who wait."""
    from . import keycheck
    f = keycheck.song_file(r["path"])
    try:
        s = f.stat()
    except OSError:
        raise ValueError(f"the file of “{_name(r)}” can't be found") from None
    key = hashlib.sha1(json.dumps([str(f), s.st_mtime_ns, s.st_size, 1]).encode()).hexdigest()[:16]
    with _LOCK:
        got = _HEARD.get(key)
        if got is None:
            from .audio import decode, to_mono22
            try:
                y = decode(f)
            except subprocess.CalledProcessError:
                raise ValueError(f"“{_name(r)}” can't be read") from None
            mono = to_mono22(y)
            n = max(1, len(mono) // SR)
            db_ = 20 * np.log10(np.sqrt((mono[:n * SR].reshape(n, -1) ** 2).mean(1)) + 1e-9) if len(mono) >= SR else np.zeros(1)
            live = np.flatnonzero(db_ > db_.max() - 30)
            got = _HEARD[key] = (key, len(mono) / SR, attacks(mono), (float(live[0]), float(live[-1] + 1)), db_, _shape(mono))
            _write(key, y, got)
            while len(_HEARD) > 4:
                _HEARD.popitem(last=False)
        elif not all(_file(key, k).is_file() for k in SECS):
            from .audio import decode
            _write(key, decode(f), got)
        _HEARD.move_to_end(key)
        return got


def _file(key, what):
    return C.DATA_DIR / "beat1" / f"{key}-{what}.wav"


def _shape(mono, n=900):
    """Its waveform for a picture: n heights of 0 to 100."""
    k = max(1, len(mono) // n)
    x = np.abs(mono[:len(mono) // k * k].reshape(-1, k)).max(1)[:n]
    return (100 * x / (x.max() + 1e-9)).round().astype(int).tolist()


def stretches(secs, live, loud):
    """{what: (from, to)}: the loudest stretch to tap to, and the start, the middle and the end of what can be heard."""
    a, b = live
    at = {"start": a, "middle": max(a, (a + b - SECS["middle"]) / 2), "end": max(a, b - SECS["end"])}
    n = int(min(SECS["tap"], b - a))
    k = np.convolve(loud, np.ones(max(1, n)), "valid")
    span = np.arange(int(a), max(int(a) + 1, int(b) - n + 1))
    span = span[span < len(k)]
    at["tap"] = float(span[int(k[span].argmax())]) if len(span) else a
    return {k: (round(x, 3), round(min(secs, x + SECS[k]), 3)) for k, x in at.items()}


def _write(key, y, got):
    import soundfile as sf
    from . import cachecap
    from .mix import core
    for what, (a, b) in stretches(got[1], got[3], got[4]).items():
        z = y[:, int(a * C.SR):int(b * C.SR)].mean(0)
        z = z * min(0.7 / (float(np.abs(z).max()) + 1e-9), 10 ** ((beat1.LEVEL + 3) / 20) / (float(np.sqrt((z ** 2).mean())) + 1e-9))
        out = _file(key, what)
        out.parent.mkdir(parents=True, exist_ok=True)
        with core._cache_output(out) as tmp:
            sf.write(str(tmp), z, C.SR, subtype="PCM_16", format="WAV")
    cachecap.soon(out.parent, beat1.KEEP_GB * 2 ** 30)


def _found(t):
    """Whether Studio has this song with a beat that was found, not set by you."""
    from . import stems
    m = stems.library().get(t)
    return m is not None and not m.get("yours")


def _where(t, r):
    """What a beat of yours is for: "all", a song without one; "mixtape", one Studio has a beat of and the Mixtape finds too unsteady to use (Studio keeps
    its own). A song both have a beat of is not touched."""
    if not _found(t):
        return "all"
    from .mixtape import web
    f = web.known(t)
    if _fix(t).get("only") or f and not f["beat1"]:
        return "mixtape"
    raise ValueError(f"the beat of “{_name(r)}” was found: Beat 1 is where its bars can be moved")


def about(req):
    """-> {title, secs, yours: {bpm, first, voice} or null, key: as you said it is or null, found: its key on file or null, at: its
    stretches, where: _where(), used: the saved mixes with loops of it, by name (its beat stays while there are any), tapes: the saved Mixtapes, seems: seems(),
    wave: its waveform}"""
    t, r = _row(req)
    where, fix = _where(t, r), _fix(t)
    _, secs, e, live, loud, wave = _song(t, r)
    return dict(id=t, title=_name(r), artist=r["artist"] or "", secs=round(secs, 2), yours=_of(fix), key=fix.get("key") if isinstance(fix.get("key"), str) else None,
                found=f"{r['key']}{'m' if r['scale'] == 'minor' else ''}" if r["key"] else None, at=stretches(secs, live, loud), used=_used(t) if where == "all" else [], tapes=_tapes(t), where=where, wave=wave, seems=[] if fix.get("bpm") else seems(e))


def _has(x, t):
    """Whether a loop of this song is anywhere in a saved state: a part, a piece of a sampler, or a sample cut from its stems."""
    if isinstance(x, dict):
        return x.get("track") == t or any(_has(v, t) for v in x.values())
    return any(_has(v, t) for v in x) if isinstance(x, list) else isinstance(x, str) and x.startswith(f"stem:{t}:")


def _states(sql):
    with closing(db.connect()) as con:
        try:
            for name, state in con.execute(sql).fetchall():
                try:
                    yield name, json.loads(state)
                except (TypeError, ValueError):
                    pass
        except sqlite3.OperationalError as e:
            if "no such table" not in str(e):      # (none was ever saved)
                raise


def _used(t):
    """The saved mixes and kept layers with a loop of this song. Its bars are counted there by their number, so with other bars they would sound different."""
    return [n for n, s in _states("SELECT name, state FROM stem_mixes ORDER BY name") if _has(s, t)] + \
        [n or "a kept layer" for n, s in _states("SELECT name, part FROM mash_layers ORDER BY name") if _has(s, t)]


def _tapes(t):
    return [n for n, s in _states("SELECT name, state FROM mixtapes ORDER BY name") if t in (s.get("songs") or [])]


def _listed(names):
    return f"“{names[0]}”" + (f" and {len(names) - 1} more" if len(names) > 1 else "")


def _changes(t, req):
    was = _fix(t)
    now = dict(bpm=round(float(req["bpm"]), 3), first=round(float(req.get("first") or 0), 3))
    if not was.get("only"):
        now.update(voice=req.get("voice") is True or None, key=req.get("key") or None)
    return any(was.get(k) != v for k, v in now.items())


def tapped(req):
    """{id, taps: [seconds of the song]} -> tempo_of(). With bpm, a tempo you typed: it stays, and the taps only say where a one falls"""
    t, r = _row(req)
    taps = req.get("taps")
    if not isinstance(taps, list) or len(taps) > 2000 or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 <= x < 36000 for x in taps):
        raise ValueError("the taps should be a list of seconds")
    if req.get("bpm") is not None:
        bpm = _num(req, "bpm", SLOW, FAST, f"a tempo is a number from {SLOW:g} to {FAST:g}")
        taps = np.asarray(taps[-32:], float)
        if not len(taps):
            raise ValueError("no taps came with it")
        off = (taps - taps[0]) * bpm / 60
        return dict(bpm=bpm, first=round(float(taps[0] + np.median(off - np.round(off)) * 60 / bpm), 3), by="typed", taps=len(taps))
    return tempo_of(taps, _song(t, r)[2])


def stretch(req):
    """{id, at: tap, start, middle or end} -> {url, from: the second of the song it starts at, secs}"""
    t, r = _row(req)
    what = req.get("at")
    if what not in SECS:
        raise ValueError("a stretch is tap, start, middle or end")
    key, secs, _, live, loud, _ = _song(t, r)
    a, b = stretches(secs, live, loud)[what]
    return dict(url=_file(key, what).relative_to(C.LIB_ROOT).as_posix(), secs=round(b - a, 3), **{"from": a})


def _num(req, k, lo, hi, say):
    v = req.get(k)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        raise ValueError(say)
    return float(v)


def keep(req):
    """{id, bpm, first, voice, key}: the song's beat from now on; bpm null: as it was found. -> about(), and job: what makes it ready for Studio
    (null: the song isn't imported, only the Mixtape has it)"""
    from .songkeys import parse
    t, r = _row(req)
    where = _where(t, r)
    if fix_ := _fix(t).get("bpm"):
        rest = (_used(t) if where == "all" else []) + _tapes(t)
        if rest and (req.get("bpm") is None or _changes(t, req)):
            raise ValueError(f"“{_name(r)}” is in {_listed(rest)}, and would sound different there. Its beat stays at {fix_:g} bpm")
    if req.get("bpm") is None:
        beat1.correct(t, bpm=None, first=None, voice=None, meter=None, only=None, beat1=None, count=None, **({} if where == "mixtape" else dict(key=None)))
        if where == "mixtape":
            return dict(about(req), job=None)
        _aside(t)
        with closing(db.connect()) as con:
            con.execute("INSERT OR IGNORE INTO song_steps VALUES (?, 'stems')", (t,))
            con.commit()
        return dict(about(req), job=None)
    bpm = round(_num(req, "bpm", SLOW, FAST, f"a tempo is a number from {SLOW:g} to {FAST:g}"), 3)
    secs = _song(t, r)[1]
    first = round(_num(req, "first", -10, secs, "beat 1 should fall inside the song"), 3)
    key, voice = req.get("key") or None, req.get("voice") is True
    if key is not None and parse(str(key).strip()) is None:
        raise ValueError(f"not a key: {key}")
    n = len(laid(dict(bpm=bpm, first=first), secs)) - 1
    if n < LEAST:
        raise ValueError(f"at this tempo the song has {n} bars, and it takes {LEAST} to use one")
    if where == "mixtape":
        beat1.correct(t, bpm=bpm, first=first, meter=4, only=True, count=None)      # (its beat 1 in Studio stays: the two count from bars of their own)
        return dict(about(req), job=None)
    changed = _changes(t, req)
    beat1.correct(t, bpm=bpm, first=first, voice=voice or None, meter=4, key=key, beat1=None, count=None)
    if changed:
        _aside(t)
    with closing(db.connect()) as con:
        con.execute(f"DELETE FROM song_steps WHERE track_id=? AND step IN ({','.join('?' * len(OF_STEMS))})", (t, *OF_STEMS))
        con.commit()
    return dict(about(req), job=_ready(t, r) if r["status"] == "done" else None)


def _aside(t):
    """Its stems stay on disk, but Studio doesn't have it until it is prepared again (from them: seconds, not minutes)."""
    from .mix import core
    f = core.DIR / f"t{t}" / "meta.json"
    if f.is_file():
        f.replace(f.with_name("meta.was.json"))


def _ready(t, r):
    from .batches import save_batch
    from .serve import start_job
    return start_job("ready", ["--ids-file", str(save_batch(dict(mode="ready", ids=[t]))), "--no-build"], f"“{_name(r)}”, with the beat you set")


def parts(t, y):
    """The stems of a song whose beat you set, without separating it: those kept from before, or a voice alone as it is. None: it has to be separated."""
    import soundfile as sf
    from .mix import core
    fix = yours(t)
    if fix and fix["voice"]:
        none = np.zeros_like(y)
        return dict(drums=none, bass=none, vocals=y, other=none)
    files = {k: core.DIR / f"t{t}" / f"{k}.flac" for k in core.STEMS}
    was = core.DIR / f"t{t}" / "meta.was.json"
    if fix and was.is_file() and all(f.is_file() for f in files.values()) and not (json.loads(was.read_text()).get("yours") or {}).get("voice"):
        got = {k: sf.read(str(f), dtype="float32", always_2d=True)[0].T for k, f in files.items()}
        if all(abs(v.shape[1] - y.shape[1]) < C.SR for v in got.values()):
            return got
    return None


def missing(con):
    """The imported songs Studio leaves out because no beat was found in them: [{track, artist, title}]"""
    from . import stems
    lib = stems.library()
    try:
        rows = con.execute("SELECT id, artist, title, path FROM tracks WHERE status='done' AND COALESCE(policy,'source') != 'reference' AND "
                           "(COALESCE(tempo_ok,0)=0 OR id IN (SELECT track_id FROM song_steps WHERE step='stems')) ORDER BY artist, title").fetchall()
    except sqlite3.OperationalError:      # (no library yet)
        return []
    return [dict(track=r["id"], artist=r["artist"] or "", title=_name(dict(r))) for r in rows if r["id"] not in lib]


CALLS = {("GET", "beat"): about, ("GET", "nobeat"): lambda req: dict(songs=missing(db.connect())), ("POST", "beat"): keep, ("POST", "tapped"): tapped, ("POST", "stretch"): stretch}
