"""Beat 1 of a song, one answer for Mashup and Mixtape. The bar lines on file are sometimes a beat or two off; you can say where beat 1
is, and that is kept once a song. The bar lines themselves never move, nor does anything counted from them (a saved loop's bar0).

    mixtape_songs (track, fix, updated_at)   your corrections. fix: {beat1: a second that a first beat falls on}, a place in the recording
                                             and not a count, so it holds when the song is read again. (The name is from when only
                                             Mixtape read it.)
    fixes(con, ids), correct(track, ...)     read and kept
    secs()                                   {track: that second} of every corrected song
    one(bars, sec)                           0..3: how many beats after its bar lines beat 1 falls. A loop on beat 1 starts at a whole
                                             bar + one / 4
    counted(m)                               the same of a song of library(): {moved, by, sure}, as far as Mashup knows by itself

CALLS: what the page asks about one song (/api/song/...), prepared for Mashup or read by Mixtape: about(), move(), listen(). An error is a
ValueError in the user's words."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np

from . import cachecap, config as C, db

BEATS = 4              # a prepared song is in 4/4
CLICKS = {True: (2600, 0.42), False: (1500, 0.15)}     # Hz and level of the click on beat 1, and on the others
LEVEL = -20.0          # the loudness it plays at, LUFS
PEAK = -1.0            # dBTP it never goes over
SECS = 13              # about how much of the song is heard
KEEP_GB = 0.2
_MADE_BY = 1           # (up by one when a passage would sound different)


# ------------------------------------------------------------------ kept

def fixes(con, ids=None):
    """{track: your corrections} of those of ids (None: every song) that have any. con: a connection, which may be to a library without the table."""
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name='mixtape_songs'").fetchone():
        return {}
    if ids is None:
        return {r[0]: json.loads(r[1]) for r in con.execute("SELECT track, fix FROM mixtape_songs")}
    ids, out = list(ids), {}
    for k in range(0, len(ids), 500):
        some = ids[k:k + 500]
        out.update((r[0], json.loads(r[1])) for r in con.execute(f"SELECT track, fix FROM mixtape_songs WHERE track IN ({','.join('?' * len(some))})", some))
    return out


def correct(track, **fix):
    """Keep a correction to a song (None: take it back), beside the others it has."""
    with closing(db.connect()) as con:
        con.execute("CREATE TABLE IF NOT EXISTS mixtape_songs (track INTEGER PRIMARY KEY, fix TEXT, updated_at TEXT)")
        had = fixes(con, [track]).get(track, {})
        now = {k: v for k, v in dict(had, **fix).items() if v is not None}
        if now:
            con.execute("INSERT OR REPLACE INTO mixtape_songs(track, fix, updated_at) VALUES (?,?,strftime('%Y-%m-%d %H:%M:%f','now'))", (track, json.dumps(now)))
        else:
            con.execute("DELETE FROM mixtape_songs WHERE track=?", (track,))
        con.commit()


def secs():
    """{track: the second you said beat 1 falls on}. Read afresh (0.2 ms): a correction counts from the next request on."""
    try:
        with closing(sqlite3.connect(f"{Path(db.DB_PATH).as_uri()}?mode=ro", uri=True, timeout=60)) as con:
            return {t: float(f["beat1"]) for t, f in fixes(con).items() if f.get("beat1") is not None}
    except sqlite3.OperationalError:       # (no library yet)
        return {}


# ------------------------------------------------------------------ counted

def nearest(bars, meter, sec):
    """How many beats on from these bar lines the first beat at (or near) this second is."""
    b = np.asarray(bars, float)
    i = int(np.clip(np.searchsorted(b, sec + 0.05) - 1, 0, len(b) - 2))
    return int(round((sec - b[i]) / (b[i + 1] - b[i]) * meter)) % meter


def one(bars, sec):
    return nearest(bars, BEATS, sec) if len(bars) > 1 else 0


def line(bars, beats, meter=BEATS):
    """A second in the middle of the song, this many beats after a bar line."""
    i = len(bars) // 2
    return bars[i] + (bars[i + 1] - bars[i]) * (beats % meter) / meter


def counted(m):
    """sure: None where you haven't said (what was heard against the bar lines is Mixtape's to know: about())."""
    yours = "one" in m
    return dict(moved=m.get("one", 0), by="you" if yours else "found", sure=True if yours else None)


# ------------------------------------------------------------------ heard

def clicked(y, sr, beats, count, loudness):
    """y: a passage of a song (2, n), its beats (seconds in it) and what each counts as. -> it at an even loudness, a click on every beat,
    higher and louder on beat 1."""
    y = y * np.float32(10 ** ((LEVEL - loudness) / 20))
    fade = int(0.05 * sr)
    y[:, :fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    y[:, -fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    s = np.arange(int(0.035 * sr)) / sr
    for x, c in zip(beats, count):
        hz, amp = CLICKS[c == 1]
        i = int(round(x * sr))
        z = (amp * np.sin(2 * np.pi * hz * s) * np.exp(-140 * s)).astype(np.float32)[:y.shape[1] - i]
        y[:, i:i + len(z)] += z
    y *= min(1.0, 10 ** (PEAK / 20) / float(np.abs(y).max() + 1e-9))
    return y


def _loudness(y, sr):
    from scipy.signal import sosfilt
    from .master import _kweight_sos
    return max(-50.0, -0.691 + 10 * float(np.log10((sosfilt(_kweight_sos(sr), y, axis=1) ** 2).mean(1).sum() + 1e-12)))


def passage(m):
    """(its first bar, how many): SECS or so from the middle three fifths of a prepared song where the drums play throughout, every bar like
    the one before it."""
    bars = np.asarray(m["bars"], float)
    n = len(bars) - 1
    long_ = min(n - 1, max(2, int(round(SECS / float(np.median(np.diff(bars)))))))
    on = m["act"].get("drums") if "drums" in m["stems"] else None
    good = np.asarray(on if on is not None else np.mean([m["act"][s] for s in m["stems"]], 0), float)[:n]
    if m.get("onsets"):
        t, s = np.asarray(m["onsets"], float).T
        slot = np.round(np.interp(t, bars, np.arange(n + 1)) * 16).astype(int)
        hit = np.zeros(16 * n)
        ok = (slot >= 0) & (slot < 16 * n)
        np.maximum.at(hit, slot[ok], s[ok])
        hit = hit.reshape(n, 16)
        hit /= np.linalg.norm(hit, axis=1, keepdims=True) + 1e-9
        good = good * np.r_[0, (hit[1:] * hit[:-1]).sum(1)]
    at = range(int(0.2 * n), max(int(0.2 * n) + 1, int(0.8 * n) - long_))
    return max(at, key=lambda i: (round(float(good[i:i + long_].mean()), 4), -i)), long_


def _prepared(req):
    """(track, the song in library(), or None when it isn't prepared)"""
    from . import stems
    try:
        t = int(req.get("id"))
    except (TypeError, ValueError):
        raise ValueError("this should be a song") from None
    return t, stems.library().get(t)


def _moved(req):
    k = req.get("moved")
    if isinstance(k, bool) or not isinstance(k, (int, float)) or k not in range(BEATS):
        raise ValueError(f"beat 1 can be moved on by 0 to {BEATS - 1} beats")
    return int(k)


def _mixtape(t):
    """The song as Mixtape reads it, or None: not read, or it has no steady beat there."""
    from .mixtape import web
    f = web.known(t)
    return f if f and f["beat1"] else None


def about(req):
    """-> {one, beat1: {moved, by, sure}, meter}. sure False: another listener heard beat 1 somewhere else; None: nobody has listened."""
    t, m = _prepared(req)
    f = _mixtape(t)
    if m is None:
        if not f:
            raise ValueError("this song is neither prepared for Mashup nor read by Mixtape")
        return dict(one=f["beat1"]["moved"], beat1=f["beat1"], meter=f["tempo"]["meter"])
    b = counted(m)
    return dict(one=b["moved"], beat1=dict(b, sure=f["beat1"]["sure"]) if f and not b["sure"] else b, meter=BEATS)


def move(req):
    """Beat 1 is `moved` beats after the bar lines on file. 0: it is right as it is; None: as found."""
    t, m = _prepared(req)
    if m is None:                                    # (only Mixtape has it)
        from .mixtape import web
        web.beat1(req)
        return about(req)
    correct(t, beat1=None if req.get("moved") is None else round(line(m["bars"], _moved(req)), 3))
    return about(req)


def listen(req):
    """The passage of a song where its beat is clearest, with a click on every beat, higher and louder on beat 1 moved so."""
    from .mixtape import web
    t, m = _prepared(req)
    if m is None:
        return web.listen(req)
    moved, f = _moved(req), _mixtape(t)
    if f and f["tempo"]["meter"] == BEATS:           # (the passage it plays there: the same in both places)
        found = one(m["bars"], line(f["bars"], -f["beat1"]["moved"]))   # (where Mixtape counts from, in beats after the lines on file)
        return web.listen(dict(req, moved=(moved - found) % BEATS))
    return _own(t, m, moved)


def _own(t, m, moved):
    """listen() from the stems, for a song Mixtape hasn't read."""
    import hashlib
    import soundfile as sf
    from .mix import core
    folder = core.DIR / f"t{t}"
    files = [folder / f"{s}.flac" for s in core.STEMS]
    if not all(f.is_file() for f in files):
        raise ValueError(f"the stems of {m['title'] or 'this song'} can't be found")
    a, long_ = passage(m)
    bars = np.asarray(m["bars"], float)
    k = np.arange(1, BEATS * long_ + 1) / BEATS + a          # (from a second beat: the first thing heard is no beat 1 as it stands)
    beats = [round(float(x), 4) for x in np.interp(k, np.arange(len(bars)), bars)]
    count = [(j + 1 - moved) % BEATS + 1 for j in range(len(beats))]
    start = max(0.0, beats[0] - 0.12)
    long_s = beats[-1] + float(np.median(np.diff(beats))) - 0.03 - start
    at = [round(x - start, 3) for x in beats]
    name = json.dumps([_MADE_BY, t, [f.stat().st_mtime_ns for f in files], beats, moved])
    out = C.DATA_DIR / "beat1" / f"{hashlib.sha1(name.encode()).hexdigest()[:16]}.wav"
    if not out.exists():
        y = 0
        for f in files:
            sr = sf.info(str(f)).samplerate
            y = y + sf.read(str(f), start=int(round(start * sr)), frames=int(round(long_s * sr)), dtype="float32", always_2d=True)[0].T
        out.parent.mkdir(parents=True, exist_ok=True)
        with core._cache_output(out) as tmp:
            sf.write(str(tmp), clicked(y, sr, at, count, _loudness(y, sr)).T, sr, subtype="PCM_16", format="WAV")
        cachecap.soon(out.parent, KEEP_GB * 2 ** 30)
    return dict(url=out.relative_to(C.LIB_ROOT).as_posix(), secs=round(long_s, 3), beats=[list(x) for x in zip(at, count)])


CALLS = {("GET", "beat1"): about, ("POST", "beat1"): move, ("POST", "listen"): listen}
