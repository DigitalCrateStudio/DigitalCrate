"""What the Mixtape page asks the server, one function per call: each takes the request (a dict) and gives an answer ready for
JSON. No HTTP here (serve.py has the route: CALLS). What can't be done is a ValueError in the user's words.

A state (what is saved, and what the page holds): v, name, songs [ids in order], aside [ids not placed], joins [{a, b, what you
set by hand}], semis {id: n}, limits {tempo, key, mode, bpm}, apart [[a, b]: never neighbors], pins {id: first, last or here}: where a
new order has to leave a song (here: at the place it has in songs). Whatever else is in it is handed back untouched.

A song that isn't read yet, or can't be, keeps its place: the songs before it and after it are judged as two runs, with no join
between them.
"""
import hashlib
import json
import os
import shutil
import subprocess
import threading
import time
import unicodedata
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import numpy as np

from .. import beat1 as B1, cachecap, config as C, keycheck, memguard, quiet, songbeat
from . import desk, liveset as L, numbers as N, parts, pictures, preview as P, saved, whole as H
from .features import DIR, _corrected, _file, _meta, _rows as bar_rows, _your_key, ask_again, cached, features, tempo_of
from .mend import mend
from .orders import about, fit, orders as orders_of
from .plan import bridges, even_out, evaluate, judge, left_out, suggest as order_of, swaps
from .preview import SR
from .score import MODES, lp
from .timeline import Tempo, timeline
from .weave import weave as weave_of
from .ways import named, now as as_now, ONE
from .work import CORES, Dropped, Failed, Pool, Reader, Renders

MOST = 200             # songs in a Mixtape
GOES = 5, 60, 12       # songs offered to go between two: at most; so many nearest in tempo are tried; and so many of the best heard out in the whole Mixtape
PAGE = 1000            # songs in one answer of the song list
AROUND_S = (3.0, 8.0)  # seconds heard before the tempo starts to move, and after it rests: at least, at most ...
LONG_S = 75.0          # ... and as many of those as keep a preview to this
LEVEL = -20.0          # the loudness every preview plays at (as features measures it): low enough that few need turning down
PEAK = -1.0            # dBTP no preview goes over
KEPT_MB = 640, 280     # sound kept in memory, so that another blend or another place is quick: joins (every way offered from one song into the next;
                       # never more than a 32nd of the memory there is), and stretches of songs as read
SPARE = 30.0           # seconds read of a song beyond what is asked for, either side: a join that is moved a little is still in it
IDLE = 300.0          # seconds without a Mixtape played or worked on after which the sound kept in memory is let go (it is read again when it is wanted)
CACHE_GB = 2.0         # previews kept (17 MB each)
GONE = "its file can't be found"
BLENDS = tuple(dict.fromkeys((*N.BLENDS, "xfade", "filter", "echo", "cut", "fade", *N.STEMS)))


# ------------------------------------------------------------------ what comes in

def _whole(x):
    if isinstance(x, bool) or not isinstance(x, (int, float, str)):
        raise ValueError
    n = int(x)
    if n != float(x):
        raise ValueError
    return n


def _ids(x, what="songs"):
    if not isinstance(x, (list, tuple)):
        raise ValueError(f"{what} should be a list of songs")
    try:
        return [_whole(t) for t in x]
    except (ValueError, OverflowError):
        raise ValueError(f"{what} has something in it that is not a song") from None


def _number(d, key, what, lo, hi):
    """d[key] when it is a number in range or not there; else the error."""
    v = d.get(key)
    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi):      # (nan is in no range)
        raise ValueError(f"{what} should be a number from {lo:g} to {hi:g}")
    return v


def _state(req):
    """The request's state, checked, with every field there."""
    s = req.get("state")
    _USED[0] = quiet.clock()
    if not isinstance(s, dict):
        raise ValueError("no Mixtape came with the request")
    songs, aside = _ids(s.get("songs") or []), _ids(s.get("aside") or [], "the songs not placed")
    every = songs + aside
    if len(every) > MOST:
        raise ValueError(f"a Mixtape holds up to {MOST} songs, and this one has {len(every)}")
    twice = [t for t in dict.fromkeys(every) if every.count(t) > 1]
    if twice:
        raise ValueError(f"{_name(twice[0])} is in the Mixtape twice")
    joins, semis, limits, apart, pins = s.get("joins") or [], s.get("semis") or {}, s.get("limits") or {}, s.get("apart") or [], s.get("pins") or {}
    if not isinstance(pins, dict) or any(p not in ("first", "last", "here") for p in pins.values()):
        raise ValueError("a song can be pinned first, last or here")
    _ids(list(pins), "the pins")
    for end in ("first", "last"):
        if len(two := [t for t, p in pins.items() if p == end and int(t) in every]) > 1:
            raise ValueError(f"{_name(int(two[0]))} and {_name(int(two[1]))} can't both be {end}")
    if not isinstance(apart, list) or not all(isinstance(p, list) and len(p) == 2 for p in apart):
        raise ValueError("the songs kept apart should be a list of pairs")
    for p in apart:
        x, y = _ids(p, "a pair of songs kept apart")
        if x == y:
            raise ValueError(f"{_name(x)} can't be kept apart from itself")
    if not isinstance(joins, list) or not all(isinstance(j, dict) for j in joins) or not isinstance(semis, dict) or not isinstance(limits, dict):
        raise ValueError("this Mixtape can't be read: its joins, key shifts or limits are not in the form they should be")
    joins = [as_now(j) for j in joins]
    for j in joins:
        _ids([j.get("a"), j.get("b")], "a join")
        # (a number the songs have no room for is brought to the nearest that fits: plan.judge)
        for k, what, lo, hi in (("out", "where a join starts", -1e6, 1e6), ("into", "where a join comes in", -1e6, 1e6), ("bars", "the length of a join, in bars,", -1e6, 1e6),
                                ("swap", "the bar the bass changes on", -1e6, 1e6), ("voice", "the bar the voice changes on", -1e6, 1e6),
                                ("music", "the bar the music changes on", -1e6, 1e6), ("drums", "the bar the drums change on", -1e6, 1e6),
                                ("glide", "how many bars the tempo moves over", 0, N.GLIDES[-1]), ("bpm", "the tempo two songs meet at", 20, 400), ("take", "the number of a take", 0, desk.MOST)):
            _number(j, k, what, lo, hi)
        if j.get("deck") is not None:
            j["deck"] = desk.checked(j["deck"])
        if j.get("blend") not in (None, *BLENDS):
            raise ValueError(f"there is no blend called {j['blend']}")
        if j.get("moves") not in (None, "both", "a", "b"):
            raise ValueError("what moves to the other's tempo should be a, b or both")
        if not isinstance(j.get("mute") or [], list) or any(x not in parts.MUTES for x in j.get("mute") or ()):
            raise ValueError("the parts left out of a join are not in the form they should be")
        if j.get("who") is not None and j["who"] != ONE and not named(j["who"]):
            raise ValueError("whose parts are heard in a join is not in the form it should be")
        if j.get("loop"):
            _loop(j["loop"])
    _ids(list(semis), "the key shifts")
    for t in semis:
        _number(semis, t, "a key shift", -N.KEY_MOST, N.KEY_MOST)
    _number(limits, "tempo", "the tempo limit", 0, N.TEMPO_MOST)
    _number(limits, "key", "the key limit", 0, N.KEY_MOST)
    _number(limits, "bpm", "the tempo of the whole Mixtape", 20, 400)
    if limits.get("mode") not in (None, *MODES):
        raise ValueError(f"there is no tempo mode called {limits['mode']}")
    return dict(s, v=s.get("v", 1), name=s.get("name") or "", songs=songs, aside=aside, joins=joins, semis=semis, limits=limits, apart=apart, **(dict(pins=pins) if pins else {}))


def _loop(x):
    try:
        ok = x["side"] in ("a", "b") and 0 <= _whole(x["from"]) and 1 <= _whole(x["bars"]) <= 32 and 1 <= _whole(x["times"]) <= 16
    except (TypeError, KeyError, ValueError, OverflowError):
        ok = False
    if not ok:
        raise ValueError("the bars a join repeats are not in the form they should be")


# ------------------------------------------------------------------ songs

COLS = "id, path, artist, album, title, duration, policy, bpm, tempo_ok"


def _ro():
    from ..drumcheck import _ro as ro
    return closing(ro())


def _rows(ids):
    ids, out = list(ids), {}
    with _ro() as con:
        for k in range(0, len(ids), 500):
            some = ids[k:k + 500]
            out.update((r["id"], dict(r)) for r in con.execute(f"SELECT {COLS} FROM tracks WHERE id IN ({','.join('?' * len(some))})", some))
    return out


def _title(r):
    return r["title"] or Path(r["path"]).stem


def _name(t):
    r = _rows([t]).get(t)
    return f"“{_title(r)}”" if r else f"song {t}"


def _stamp(t, path):
    """What the features on file of a song hang on; None: none on file, or the song's own file is gone."""
    try:
        a, b = _file(t).stat(), keycheck.song_file(path).stat()
    except OSError:
        return None
    try:
        m = (C.DATA_DIR / "stems" / f"t{t}" / "meta.json").stat().st_mtime_ns
    except OSError:
        m = None
    return str(C.DATA_DIR), a.st_mtime_ns, b.st_mtime_ns, b.st_size, m


class _Memo:
    """The last few answers, each good for as long as what it hangs on is the same."""

    def __init__(self, most):
        self.most, self.d, self.lock = most, OrderedDict(), threading.Lock()

    def get(self, key, on):
        with self.lock:
            got = self.d.get(key)
            if got is None or got[0] != on:
                return None
            self.d.move_to_end(key)
            return got[1]

    def put(self, key, on, v):
        with self.lock:
            self.d[key] = on, v
            self.d.move_to_end(key)
            while len(self.d) > self.most:
                self.d.popitem(last=False)
        return v


_FEATS, _READ, _PLANS, _LIST, _VIEWS, _TEMPO = _Memo(2 * MOST), _Memo(20000), _Memo(8), _Memo(1), _Memo(40), _Memo(20000)


def _is_read(t, path):
    on = _stamp(t, path)
    if on is None:
        return False
    got = _READ.get(t, on)
    return _READ.put(t, on, cached(t, path) is not None) if got is None else got


def _counts():
    """{track: 2 or 0.5} of the songs whose tempo you doubled or halved, and {track: bpm} of those whose beat you set"""
    with _ro() as con:
        every = B1.fixes(con).items()
    return {t: f["count"] for t, f in every if f.get("count")}, {t: float(f["bpm"]) for t, f in every if f.get("bpm")}


def _tempo(r, counts):
    """The tempo a song is listed by, to a tenth, and nothing is read for it: as the Mixtape read it (0: it has no steady beat), else as
    the song was prepared, else as it is cataloged; doubled or halved where you said so. None: not known yet."""
    t, meta = r["id"], C.DATA_DIR / "stems" / f"t{r['id']}" / "meta.json"
    counts, yours = counts
    if t in yours:
        return round(yours[t] * counts.get(t, 1), 1)
    try:
        on = _stamp(t, r["path"]) or meta.stat().st_mtime_ns
    except OSError:
        on = None
    got = on and _TEMPO.get(t, on)
    if on and got is None:
        d = cached(t, r["path"]) if isinstance(on, tuple) else None
        got = _TEMPO.put(t, on, (tempo_of(*_corrected(d, {}))["bpm"] or 0,) if d else ((_meta(t) or {}).get("bpm") or None,))
    bpm = got[0] if got and got[0] is not None else r["bpm"] if r["tempo_ok"] else None
    return bpm and round(float(bpm) * counts.get(t, 1), 1)


def _know(ids):
    """What is on file of these songs, nothing is read -> (rows, features, waiting: [ids], failed: {id: why}, stamps)."""
    rows, feats, stamps, new = _rows(ids), {}, {}, []
    with _ro() as con:
        fixes = B1.fixes(con, ids)
    for t in ids:
        on = rows.get(t) and _stamp(t, rows[t]["path"])
        if on:
            stamps[t] = on = (*on, rows[t]["artist"], rows[t]["title"], json.dumps(fixes.get(t)), N.BEAT1["on"])
            got = _FEATS.get(t, on)
            if got is None:
                new.append(t)
            else:
                feats[t] = got
    if new:
        got, _ = features(new, only_cached=True, fixes=fixes)
        for t, f in got.items():
            feats[t] = _FEATS.put(t, stamps[t], f)
    waiting, failed = [], {}
    for t in ids:
        if t in feats:
            continue
        why = _why(t, rows.get(t))
        if why:
            failed[t] = why
        else:
            waiting.append(t)
    return rows, {t: feats[t] for t in ids if t in feats}, waiting, failed, stamps


def _why(t, row):
    """Why a song that isn't read can't be, as far as is known."""
    if row is None:
        return "it isn't in the library any more"
    if not keycheck.song_file(row["path"]).is_file():
        return GONE
    why = READER.why(t)
    return None if why == GONE else why                                # (it is back)


def _read(t):
    row = _rows([t]).get(t)
    if row is None or not keycheck.song_file(row["path"]).is_file():
        return _why(t, row)
    why = features([t])[1].get(t)
    if why is None:
        try:
            pictures.peaks(t, row["path"])                             # (ready for the first picture it is in)
        except Exception as e:
            print(f"mixtape: no picture of song {t}: {e}", flush=True)
    return why


def _more(t):
    row = _rows([t]).get(t)
    if row and keycheck.song_file(row["path"]).is_file():
        ask_again(row)


RENDERS = Renders()
READER = Reader(_read, RENDERS.idle, _more)


def _fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c)).casefold()


def _catalog():
    """Every cataloged song by artist, album and title: [(row, the text a search looks in)]. Kept until the database is written to."""
    on = [str(C.DB_PATH)]
    for f in (C.DB_PATH, C.DB_PATH.with_name(C.DB_PATH.name + "-wal")):
        try:
            on.append((f.stat().st_mtime_ns, f.stat().st_size))
        except OSError:
            on.append(None)
    got = _LIST.get("all", on)
    if got is None:
        with _ro() as con:
            rows = [dict(r) for r in con.execute(f"SELECT {COLS} FROM tracks")]
        keyed = []
        for r in rows:
            a, b, c = _fold(r["artist"]), _fold(r["album"]), _fold(_title(r))
            keyed.append(((not a, a, not b, b, c, r["id"]), r, f"{a}\n{b}\n{c}"))
        got = _LIST.put("all", on, [(r, text) for _, r, text in sorted(keyed, key=lambda x: x[0])])
    return got


def songs(req):
    """Every cataloged song, or those with every word of q in the artist, album or title; or just ids (1,2,3), in that order. With lo or
    hi (bpm, either one or both), only those whose tempo (_tempo) is in that range: unread is how many more are left out as theirs isn't known yet."""
    unread, counts = 0, _counts()
    if req.get("ids") is not None:
        ids = list(dict.fromkeys(_ids([x for x in str(req["ids"]).split(",") if x.strip()])))
        rows = _rows(ids)
        some = [rows[t] for t in ids if t in rows]
        total = len(some)
    else:
        try:
            offset, n = max(0, int(req.get("offset") or 0)), min(PAGE, max(1, int(req.get("n") or 200)))
        except ValueError:
            raise ValueError("offset and n should be whole numbers") from None
        try:
            lo, hi = (float(req.get(k) or 0) for k in ("lo", "hi"))
        except ValueError:
            raise ValueError("lo and hi should be tempos, in bpm") from None
        words = _fold(req.get("q")).split()
        some = [r for r, text in _catalog() if all(w in text for w in words)]
        if lo or hi:
            lo, hi = sorted((lo, hi)) if lo and hi else (lo, hi or float("inf"))
            bpm = [_tempo(r, counts) for r in some]
            unread = sum(b is None for b in bpm)
            some = [r for r, b in zip(some, bpm) if b and lo <= b <= hi]
        total, some = len(some), some[offset:offset + n]
    failed = READER.status()["failed"]
    out = []
    for r in some:
        read = _is_read(r["id"], r["path"])
        out.append(dict(id=r["id"], artist=r["artist"] or "", title=_title(r), album=r["album"] or "", secs=r["duration"], read=read, bpm=_tempo(r, counts),
                        why=_why(r["id"], r) if not read and str(r["id"]) in failed else None, ref=r["policy"] == "reference"))
    return dict(songs=out, total=total, unread=unread)


def read(req):
    """Queue songs to be read (first: ahead of the rest); those read already are left out."""
    ids = list(dict.fromkeys(_ids(req.get("ids"))))
    rows = _rows(ids)
    if ids and not rows:
        raise ValueError("none of these songs are in the library")
    for t in ids:
        if t not in rows:
            READER.fail(t, _why(t, None))
    return dict(left=READER.ask([t for t in ids if t in rows and not _is_read(t, rows[t]["path"])], bool(req.get("first"))))


def beat1(req):
    """Move a song's beat 1 on by so many beats from where it was found, for every Mixtape. moved 0: it is right as it is; None: as found."""
    if _only_prepared(req):
        got = B1.move(req)
        return dict(beat1=got["beat1"], one=got["one"])
    t, f, _, _ = _counted(req)
    if req.get("moved") is None:
        B1.correct(t, beat1=None)
    else:
        B1.correct(t, beat1=round(B1.line(f["bars"], _moved(req, f) - f["beat1"]["moved"], f["tempo"]["meter"]), 3))
    m = _prepared(t)
    got = _counted(req)[1]["beat1"]
    return dict(beat1=got, one=m.get("one", 0) if m else got["moved"])


def key(req):
    """The key of a song, as you say it is ("Am", "D♭"), for every Mixtape; None: as found. -> {key: yours or None, was: what you had said before}"""
    t, = _ids([req.get("id")], "this")
    if known(t) is None:
        raise ValueError(f"{_name(t)} is not read yet")
    k = req.get("key")
    for x in k.values() if isinstance(k, dict) else [] if k is None else [k]:      # (one, or {start, end}: another at either end)
        _your_key(x)
    with _ro() as con:
        was = B1.fixes(con, [t]).get(t, {}).get("key")
    B1.correct(t, key=k)
    return dict(key=k, was=was)


def count(req):
    """A song counted at double (2) or half (0.5) the tempo it was read at, for every Mixtape; None: as found. -> {count: yours or None, was, bpm: its
    tempo now}. Its bars become twice or half as many, so what was shaped on them by hand (joins with it) no longer means the same place."""
    t, f, _, _ = _counted(req)
    n = req.get("count")
    if isinstance(n, bool) or n not in (None, 2, 0.5):
        raise ValueError("a song can be counted at double or half its tempo")
    with _ro() as con:
        was = B1.fixes(con, [t]).get(t, {}).get("count")
    if n is not None and not 40 <= f["tempo"]["bpm"] / (was or 1) * n <= 250:
        raise ValueError(f"{_name(t)} would be at {f['tempo']['bpm'] / (was or 1) * n:.0f} bpm, which is no tempo to count at")
    B1.correct(t, count=n)
    return dict(count=n, was=was, bpm=known(t)["tempo"]["bpm"])


def known(t):
    """A song's features if it is read, else None."""
    return _know([t])[1].get(t)


def _prepared(t):
    from .. import stems
    return stems.library().get(t)


def _only_prepared(req):
    """Whether Mixtape hasn't read this song, and Mashup knows its bars."""
    t, = _ids([req.get("id")], "this")
    return known(t) is None and _prepared(t) is not None


def _counted(req):
    """(track, its features, its row, its stamp) of a song that is read and has bars; else the error."""
    t, = _ids([req.get("id")], "this")
    rows, feats, _, failed, stamps = _know([t])
    if t not in feats:
        raise ValueError(f"{_name(t)}: {failed.get(t) or 'it is not read yet'}")
    if not feats[t]["beat1"]:
        raise ValueError(f"{_name(t)} has no steady beat, so it has no beat 1 to move")
    return t, feats[t], rows[t], stamps[t]


def _moved(req, f):
    n = f["tempo"]["meter"]
    try:
        k = _whole(req.get("moved"))
    except (ValueError, OverflowError):
        k = -1
    if not 0 <= k < n:
        raise ValueError(f"beat 1 can be moved on by 0 to {n - 1} beats")
    return k


def listen(req):
    """The passage of a song where its beat is clearest, with a click on every beat, higher and louder on beat 1 moved so."""
    import soundfile as sf
    from ..mix.core import _cache_output
    if _only_prepared(req):
        return B1.listen(req)
    t, f, row, stamp = _counted(req)
    moved = _moved(req, f)
    a, beats = _passage(t, row["path"], songbeat.grid(t))
    n, start = f["tempo"]["meter"], max(0.0, beats[0] - 0.12)
    per = float(np.median(np.diff(beats)))
    b = np.asarray(f["bars"])
    # (counted from the bar line nearest the passage, not across the song: one played by hand would drift off the count)
    i = int(np.clip(np.searchsorted(b, beats[0]) - 1, 0, len(b) - 2))
    one = b[i] + (b[i + 1] - b[i]) * ((moved - f["beat1"]["moved"]) % n) / n
    first = int(round((one - beats[0]) / per)) % n
    count = [(j - first) % n + 1 for j in range(len(beats))]
    out = _folder() / f"{_digest([_MADE_BY, t, str(stamp[1:4]), a, [round(x, 3) for x in beats], first])}.wav"
    secs = beats[-1] + per - 0.03 - start
    if not out.exists():
        y = B1.clicked(_sound({t: row["path"]}, {t: stamp})(t, start, start + secs), SR, [x - start for x in beats], count, f["loudness"])
        out.parent.mkdir(parents=True, exist_ok=True)
        with _cache_output(out) as tmp:
            sf.write(tmp, y.T, SR, subtype="PCM_16")
        cachecap.soon(out.parent, CACHE_GB * 2 ** 30)
    return dict(url=out.relative_to(C.LIB_ROOT).as_posix(), secs=round(secs, 3), beats=[[round(x - start, 3), c] for x, c in zip(beats, count)])


def _passage(t, path, yours=None):
    """(its first bar, the seconds of its beats): some 13 s from the middle three fifths of the song where every bar is struck, and struck
    alike. By the bars as they were first read (yours: as you laid them, in a song without any), so it is the same whatever was moved since."""
    d = cached(t, path)
    bars, meter = _corrected(d, yours or {})
    level, _, drive, alike, drums, _ = bar_rows(d, bars)
    n, per = len(bars) - 1, float(np.median(np.diff(bars)))
    long_ = max(2, int(round(13 / per)))
    good = alike * (drums if d["prepared"] else np.minimum(1, drive / (np.percentile(drive, 75) + 1e-6))) + np.clip((level - level.max()) / 40, -1, 0)
    at = range(int(0.2 * n), max(int(0.2 * n) + 1, int(0.8 * n) - long_))
    a = max(at, key=lambda i: (round(float(good[i:i + long_].mean()), 4), -i))
    k = np.arange(1, meter * long_ + 1) / meter + a                    # (from a second beat: the first thing heard is no beat 1 as it stands)
    return a, [round(float(x), 4) for x in np.interp(k, np.arange(len(bars)), bars)]


def shapes(req):
    """Small pictures of whole songs, for those of ids that are read."""
    ids = list(dict.fromkeys(_ids([x for x in str(req.get("ids") or "").split(",") if x.strip()])))
    rows, feats, *_ = _know(ids)

    def bands(t):
        d = feats[t]["rows"] is None and cached(t, rows[t]["path"])
        return d["curve"].get("bands") if d else None
    return dict(shapes={str(t): pictures.shape(f, bands(t)) for t, f in feats.items()})


def reading(req=None):
    return dict(READER.status(), paused=memguard.paused())


# ------------------------------------------------------------------ the order

def _limits(state):
    return {k: v for k, v in state["limits"].items() if v is not None}


def _between(joins, songs):
    return [j for j in joins if int(j["a"]) in songs and int(j["b"]) in songs]


class _Judged:
    """A state as it is: the runs of songs that are read, each judged and laid out, and the plan they make together."""

    def __init__(self, state, known):
        self.rows, self.feats, waiting, failed, self.stamps = known
        songs, limits, joins, semis = state["songs"], _limits(state), state["joins"], state["semis"]
        runs, at = [[]], 0.0
        for t in songs:
            if t in self.feats:
                runs[-1].append(t)
            else:
                runs += [t], []                                        # (a run of its own, with nothing to judge)
        ids = [t for t in songs if t in self.feats]
        whole = limits
        if limits.get("mode") == "steady" and not limits.get("bpm") and len(ids) < len(songs) and ids:     # (one tempo for all the runs)
            whole = dict(limits, bpm=evaluate(self.feats, ids, limits)["bpm"])
        p = evaluate(self.feats, [], limits)
        self.runs = []                                                 # [(the run judged, its timeline, the second it starts at)]
        for r in runs:
            if r and r[0] not in self.feats:
                at += (self.rows[r[0]]["duration"] or 0.0) if r[0] in waiting else 0.0
            elif r:
                x = judge(self.feats, r, whole, _between(joins, r), semis, state["apart"])
                for k in ("order", "songs", "joins", "notes"):
                    p[k] += x[k]
                p["words"] = {w: n + x["words"][w] for w, n in p["words"].items()}
                p["cost"], p["bpm"] = round(p["cost"] + x["cost"], 3), x["bpm"] or p["bpm"]
                line = timeline(x, self.feats)
                self.runs.append((x, line, at))
                p["notes"] += [y["say"] for y in line["problems"]]
                at += line["length"]
        aside = [t for t in state["aside"] if t in self.feats]
        whole = dict(whole, bpm=p["bpm"]) if p["bpm"] else whole
        p["songs_aside"] = [evaluate(self.feats, [t], whole, (), semis)["songs"][0] for t in aside]
        p["not_placed"] = left_out(self.feats, ids, aside, whole, _between(joins, self.feats), semis, state["apart"])
        even_out(p["songs"])                                           # (the runs' own songs: one level for all of them)
        self.plan = dict(p, waiting=waiting, failed={str(t): w for t, w in failed.items()}, length=round(at, 2))


def _judge(state, known=None):
    known = known or _know(state["songs"] + state["aside"])
    on = known[4], known[2], known[3]
    key = json.dumps([state[k] for k in ("songs", "aside", "joins", "semis", "limits", "apart")], sort_keys=True)
    got = _PLANS.get(key, on)
    if got is None:
        with CORES.one():
            got = _PLANS.get(key, on) or _PLANS.put(key, on, _Judged(state, known))
    return got


def _asked(J, before):
    """J's plan, how well it fits (orders.fit), and asking: how many of its songs are still to get their second opinion about beat 1 (one that couldn't be had is not
    waited for). before: those that were being asked when J's features were looked up; one that came in since is in the next plan."""
    todo = {t for t, f in J.feats.items() if not f["asked"]}
    return dict(J.plan, fit=fit(J.plan["joins"]), asking=len(todo & (before | READER.later(sorted(todo)))))


def plan(req):
    """The order as it is: nothing is moved or dropped."""
    state, before = _state(req), READER.asking()
    return dict(state=state, plan=_asked(_judge(state), before))


def _kept(req, state, feats):
    """keep: so many songs from the start of the list stay where they are, as do the joins between them -> those songs"""
    n = req.get("keep") or 0
    if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= len(state["songs"]) or any(t not in feats for t in state["songs"][:n]):
        raise ValueError("the songs to keep in place should be the first of the list, and read")
    return state["songs"][:n]


def _pins(state, head, feats):
    """The state's pins as the search takes them -> dict(first, last, places). Those kept (head) come before them. A pin waits
    while its song isn't in the Mixtape or isn't read; one pinned here, also while it is among those not placed."""
    first, last, places = None, None, {t: i for i, t in enumerate(head)}
    for t, p in ((int(t), p) for t, p in (state.get("pins") or {}).items()):
        if t not in feats or t in places:
            continue
        if p == "last":
            last = t
        elif p == "first":
            first = None if head else t
        elif t in state["songs"]:
            places[t] = state["songs"].index(t)
    if first is not None:                                              # (the one pinned here at the first place goes next to it)
        for t in sorted((t for t in places if places[t] == 0), key=str):
            places[t] = 1
    return dict(first=first, last=last, places=places)


def suggest(req):
    """A new order for the songs, those aside included. Those that aren't read come after it, as they were. keep: _kept. Pinned songs stay where they are pinned;
    asked: what each pin costs the joins."""
    state, before = _state(req), READER.asking()
    known = _know(state["songs"] + state["aside"])
    feats = known[1]
    pins = _pins(state, _kept(req, state, feats), feats)
    if not feats:
        return dict(state=state, plan=_asked(_judge(state, known), before))
    with CORES.one():
        got = order_of(feats, _limits(state), **pins, joins=_between(state["joins"], feats), semis=state["semis"], apart=state["apart"])
    left = {x["track"] for x in got["not_placed"]}
    order = got["order"] + [t for t in state["songs"] if t not in feats]
    state = dict(state, songs=order, aside=[t for t in state["aside"] + state["songs"] if t in left or t not in feats and t not in order])
    p = _asked(_judge(state, _know(state["songs"] + state["aside"])), before)
    told = {x["track"] for x in p["not_placed"]}
    return dict(state=state, plan=dict(p, not_placed=p["not_placed"] + [x for x in got["not_placed"] if x["track"] not in told], asked=got["asked"], notes=got["notes"] + p["notes"]))


_ORDERS = _Memo(4)


def orders(req):
    """Several orders for the songs, those aside included, best first (orders.py): what suggest gives, and other mixes. n: how many, 1 to 12; 1 is quick. keep:
    _kept. now: how well the order as it is fits. Nothing is changed: songs and aside are what the state would have in them."""
    n = 6 if req.get("n") is None else req["n"]
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 12:
        raise ValueError("how many orders to look for should be a whole number, up to 12")
    state = _state(req)
    known = _know(state["songs"] + state["aside"])
    feats, head = known[1], _kept(req, state, known[1])
    now = about(_judge(state, known).plan)
    if len(feats) < 2:
        return dict(orders=[], now=now, notes=["there have to be two songs, read, to put in an order"])
    key, on = json.dumps([n, len(head)] + [state[k] for k in ("songs", "aside", "joins", "semis", "limits", "apart")] + [state.get("pins")], sort_keys=True), (known[4], known[2], known[3])
    with CORES.one():
        got = _ORDERS.get(key, on) or _ORDERS.put(key, on, orders_of(feats, _limits(state), now=[t for t in state["songs"] if t in feats], n=n, **_pins(state, head, feats),
                                                                    joins=_between(state["joins"], feats), semis=state["semis"], apart=state["apart"]))
    waits, left, out = [t for t in state["songs"] if t not in feats], {x["track"] for x in got["not_placed"]}, []
    for x in got["orders"]:
        songs = x["order"] + waits
        out.append(dict({k: v for k, v in x.items() if k != "order"}, songs=songs, aside=[t for t in state["aside"] + state["songs"] if t not in songs]))
    return dict(orders=out, now=now, not_placed=got["not_placed"], notes=got["notes"] + ([f"{len(left)} song{'' if len(left) == 1 else 's'} left out of all of them"] if left else []))


# ------------------------------------------------------------------ one song more, or another

def _reach(bpm, ends, cap):
    """How far (%) a song's tempo is from those it has to meet, at the least it can be counted; None: too far for the limit (cap), both moving."""
    far = [min(abs(lp(bpm * k / e)) for k in (1, 2, 0.5)) for e in ends]
    return None if any(x > 2 * cap for x in far) else sum(far)


def _pool(state, a, b):
    """(ids read already that could go between a and b, the nearest in tempo first; how many more aren't read, but are known to be at a tempo that fits)"""
    here, cap, counts = {*state["songs"], *state["aside"]}, lp(1 + float(_limits(state).get("tempo", N.TEMPO)) / 100), _counts()
    ends = [e for e in (a and a["tempo"]["last"], b and b["tempo"]["first"]) if e]
    out, more = [], 0
    for r, _ in _catalog():
        t = r["id"]
        if t in here or not (bpm := _tempo(r, counts)):
            continue
        x = _reach(bpm, ends, cap)
        if x is None:
            continue
        if _is_read(t, r["path"]):
            out.append((x, t))
        else:
            more += 1
    return [t for _, t in sorted(out)][:GOES[1]], more


def _apart(state, t, *others):
    return any(t in p and set(p) & set(others) for p in ([int(x) for x in p] for p in state["apart"]))


def _tell(j):
    """A join in a line: its word, the flaw to know of if there is one worth a word, and what is said of its keys and its tempo."""
    say = {x["what"]: x["say"] for x in j["why"]}
    return dict(a=j["a"], b=j["b"], word=j["word"], flaw=next((x["say"] for x in j["why"] if x["size"] in ("big", "some") and x["what"] != "place"), None), key=say.get("key"), tempo=say.get("tempo"),
                blend=j["blend"], bars=j["bars"], secs=j["secs"])


def _offer(state, find, put, a, b):
    """The songs find() ranks (Not placed first, then those read already), as they would be in the whole Mixtape: put(id) -> (songs, aside)."""
    rows, feats, *_ = known_ = _know(state["songs"] + state["aside"])
    here, (read, more) = [t for t in state["aside"] if t in feats], _pool(state, feats.get(a), feats.get(b))
    ok = lambda t: not _apart(state, t, a, b)                          # noqa: E731
    out = []
    for whose, ids in (("aside", here), ("read", read)):
        ids = [t for t in ids if ok(t)]
        if not ids or len(out) >= GOES[0]:
            continue
        r2, f2, *_ = _know(ids)
        with CORES.one():
            best = [x for x in find({**feats, **f2}, ids) if x["word"] in ("Easy", "Works")][:GOES[2]]
        got = []
        for x in best:
            t = x["track"]
            songs, aside = put(t)
            J = _Judged(dict(state, songs=songs, aside=[]), ({**rows, **r2}, {**feats, **f2}, *known_[2:])).plan
            js = [j for j in J["joins"] if t in (j["a"], j["b"])]
            if any(j["word"] not in ("Easy", "Works") for j in js):    # (its neighbors have joins of their own, which leave it less room)
                continue
            s = next(s for s in J["songs"] if s["track"] == t)
            r = r2[t]
            got.append(dict(track=t, artist=r["artist"] or "", title=_title(r), secs=r["duration"], ref=r["policy"] == "reference", source=whose, bpm=s["tempo"]["bpm"], semis=s["semis"],
                            fit=fit(J["joins"]), joins=[_tell(j) for j in js], songs=songs, aside=aside))
        out += sorted(got, key=lambda x: (-x["fit"], x["track"]))
    return out[:GOES[0]], more


def _neighbors(state, i):
    """(the song before place i, the one after it), None where there is none that is read; what to say about those that aren't"""
    songs, notes, out = state["songs"], [], []
    feats = _know([t for t in songs[max(0, i - 1):i + 2]])[1]
    for k in (i - 1, i + 1):
        t = songs[k] if 0 <= k < len(songs) else None
        if t is not None and t not in feats:
            notes.append(f"{_name(t)} isn't read yet, so only the other side was judged")
            t = None
        out.append(t)
    return (*out, notes)


def swap(req):
    """Songs that could take the place of one (id) between the neighbors it has, which stay as they are: from Not placed, then from all that are read already.
    -> {now: {fit, joins}, offers: [{track, artist, title, secs, bpm, semis, ref, source: aside or read, fit: the whole Mixtape's with it, joins: its two, songs, aside: to
    put into the state}], more: how many songs not read yet are at a tempo that fits, say: why there is none, notes}. Nothing is changed or read."""
    state = _state(req)
    t, = _ids([req.get("id")], "this")
    if t not in state["songs"]:
        raise ValueError(f"{_name(t)} is not in the order")
    i = state["songs"].index(t)
    a, b, notes = _neighbors(state, i)
    if a is None and b is None:
        raise ValueError("there is no song beside it, read, that another would have to go with")
    put = lambda x: ([x if u == t else u for u in state["songs"]], [u for u in state["aside"] if u != x] + [t])      # noqa: E731
    find = lambda feats, ids: swaps(feats, [u for u in (a, t, b) if u is not None], 0 if a is None else 1, ids, _limits(state), state["semis"], 10 ** 6, state["joins"])     # noqa: E731
    offers, more = _offer(state, find, put, a, b)
    p = _judge(state).plan
    return dict(now=dict(fit=fit(p["joins"]), joins=[_tell(j) for j in p["joins"] if t in (j["a"], j["b"])]), offers=offers, more=more, notes=notes,
                say=None if offers else "no song that is read goes well with both its neighbors" if a and b else "no song that is read goes well there")


def bridge(req):
    """Songs that make two good joins of a rough one, between a and b, which are neighbors: as swap answers. now: that join."""
    state = _state(req)
    a, b = _ids([req.get("a"), req.get("b")], "a join")
    if (a, b) not in zip(state["songs"], state["songs"][1:]):
        raise ValueError("these two songs are not neighbors")
    p = _judge(state).plan
    now = next((j for j in p["joins"] if (j["a"], j["b"]) == (a, b)), None)
    if now is None:
        raise ValueError("both songs have to be read first")
    head = dict(now=dict(fit=fit(p["joins"]), joins=[_tell(now)]), notes=[])
    if now["on"] and now["word"] in ("Easy", "Works"):
        return dict(head, offers=[], more=0, say="this join works as it is")
    i = state["songs"].index(b)
    put = lambda x: (state["songs"][:i] + [x] + state["songs"][i:], [u for u in state["aside"] if u != x])       # noqa: E731
    find = lambda feats, ids: bridges(feats, a, b, ids, _limits(state), state["semis"], 10 ** 6, state["joins"])["bridges"]       # noqa: E731
    offers, more = _offer(state, find, put, a, b)
    return dict(head, offers=offers, more=more, say=None if offers else "no song that is read goes well with both of these")


def weave(req):
    """Every join of the order as one of a woven Mixtape (weave.py), and what became of it: woven: how many joins are; left: [{a, b, say}] those that
    can't be. A join whose song isn't read yet is left as it is. keep: _kept; the joins among them count as woven."""
    state, before = _state(req), READER.asking()
    known = _know(state["songs"] + state["aside"])
    feats, runs, made, left = known[1], [[]], [], []
    head = _kept(req, state, feats)
    given = {(int(j["a"]), int(j["b"])) for j in state["joins"] if j.get("blend") == "stems"}
    keep = [ab for ab in zip(head, head[1:]) if ab in given]
    for t in state["songs"]:
        runs = runs[:-1] + [runs[-1] + [t]] if t in feats else runs + [[]]
    for r in runs:
        if len(r) > 1:
            with CORES.one():
                got, no = weave_of(feats, r, _limits(state), state["semis"], _between(state["joins"], r), keep)
            made, left = made + got, left + no
    done = {(j["a"], j["b"]) for j in made}
    state = dict(state, joins=[j for j in state["joins"] if (int(j["a"]), int(j["b"])) not in done] + made)
    return dict(state=state, plan=_asked(_judge(state, known), before), woven=len(made) + len(keep), left=left)


def fix(req):
    """What to change about the join a -> b, by what is wrong with it (mend.py): {set: its fields, or None, say}. Nothing is changed here."""
    state = _state(req)
    a, b = _ids([req.get("a"), req.get("b")], "a join")
    J = _judge(state)
    j = next((j for j in J.plan["joins"] if (j["a"], j["b"]) == (a, b)), None)
    if j is None:
        raise ValueError("those two songs have no join in this Mixtape")
    return mend(j, req.get("what"), J.feats)


# ------------------------------------------------------------------ one join as sound

_SOUNDS = ("on", "blend", "bass", "swap", "out", "into", "bars", "bars_b", "loop", "secs", "out_s", "into_s", "count", "hand", "bridge", "glide", "take", "deck")


def _made_by():
    """What makes the sound, as text: another version of it makes another preview."""
    here = Path(__file__).parent
    files = [here / f for f in ("numbers.py", "blends.py", "timeline.py", "preview.py", "parts.py", "desk.py", "whole.py", "web.py")] + [here.parent / "mix" / "ssmap.py"]
    return hashlib.sha1(b"".join(f.read_bytes() for f in files)).hexdigest()


_MADE_BY = _made_by()


def _digest(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:20]


def _clip(J, run, n):
    """Where the preview of a run's join n lies on its timeline, and what decides how it sounds: dict(start, end, over, key, trim: the dB
    that bring it to LEVEL)."""
    x, T, _ = run
    j, jt, feats = x["joins"][n], T["joins"][n], J.feats
    sa, sb = x["songs"][n], x["songs"][n + 1]
    fa, fb = feats[sa["track"]], feats[sb["track"]]
    line = Tempo([(k, v) for k, _, v in T["tempo"]])
    zero = T["tempo"][0][1]
    k0, k1, t0, t1 = jt["start"]["beat"], jt["end"]["beat"], jt["start"]["sec"], jt["end"]["sec"]
    at = lambda k: line.sec(k) + zero
    came, goes = (T["joins"][n - 1] if n else None), (T["joins"][n + 1] if n + 1 < len(T["joins"]) else None)
    lo = came["end" if came["on"] else "start"]["beat"] if came else 0.0
    hi = goes["start"]["beat"] if goes else T["songs"][n + 1]["end"]["beat"]
    start, end = t0, t1
    if j["blend"] == "echo":                                           # (its echoes come up over the last bars)
        start = at(k0 - T["songs"][n]["bar"] * desk.echo(j)["bars"]) if fa["bars"] else t0 - 8
    if jt["on"]:                                                       # (from before the tempo moves, where it does: timeline.py's glides)
        meets = j["tempo"]["meet"]
        moves = lambda own: 100 * abs(meets / own - 1) > N.AS_IS
        if moves(j["tempo"]["a"]):
            start = at(k0 - jt["glide"]["a"])
        if moves(j["tempo"]["b"] * j["count"]):
            end = at(k1 + jt["glide"]["b"])
    more = float(np.clip((LONG_S - (end - start)) / 2, *AROUND_S))
    A, B = T["songs"][n], T["songs"][n + 1]
    start, end = max(start - more, A["start"]["sec"]), min(end + more, B["end"]["sec"])
    # what else can be heard here: the join on the other side of either song, where the tempo moves for it too, or the song drifts
    drifts = lambda f: (f["tempo"]["wander"] or 0) > N.EVEN
    most = max([N.GLIDE] + [i["glide"] for i in x["joins"][max(0, n - 1):n + 2] if i["glide"]])
    clear = (k0 - lo >= 2 * most * A["bar"] and (not came or start >= at(lo + came["glide"]["b"])),
             hi - k1 >= 2 * most * B["bar"] and (not goes or end <= at(hi - goes["glide"]["a"])))
    near = [None if ok and not drifts(f) else [round(room / y["bar"], 1), i and [i[k] for k in _SOUNDS], i and i["tempo"]["meet"]]
            for ok, room, y, f, i in ((clear[0], k0 - lo, A, fa, x["joins"][n - 1] if came else None), (clear[1], hi - k1, B, fb, x["joins"][n + 1] if goes else None))]
    loud = [round(s["loudness"] + s["gain"], 1) for s in (sa, sb)]
    side = lambda s, f: [s["track"], s["semis"], s["change"], str(keycheck.song_file(J.rows[s["track"]]["path"])), J.stamps[s["track"]][2:5 if j["hand"] else 4], _digest([f["bars"], f["beats"]])]
    key = _digest([_MADE_BY, side(sa, fa), side(sb, fb), [j[k] for k in _SOUNDS], j["tempo"], x["bpm"], near,
                   round(loud[0] - loud[1], 1), round(jt["bpm"], 1) if j["blend"] == "echo" and not fa["bars"] else None])
    return dict(start=start, end=end, over=(t0, t1), key=key, trim=LEVEL - max(loud))


_USED = [0.0]          # when a Mixtape was last asked about (_state): every change, every sound
_IDLE = [None]         # the thread that watches for it to be left alone, while anything is kept


def _left_alone():
    """Lets go of what _Kept holds once no Mixtape has been played or worked on for IDLE seconds. It ends with the last of it."""
    others = tuple(k for k in quiet.KINDS if k != "mixtape")
    while True:
        time.sleep(min(30.0, IDLE / 5))
        if quiet.now(but=others):
            _USED[0] = quiet.clock()
        with _KEEPS:
            if quiet.clock() - _USED[0] >= IDLE:
                for k in (_SIDES, _PARTS, _LIVE):
                    k.empty()
            if not _SIDES.d and not _PARTS.d and not _LIVE.d:
                _IDLE[0] = None
                return


_KEEPS = threading.Lock()


class _Kept:
    """Sounds by key, the least lately used gone first past so many MB. In 16 bits, with room for peaks over full scale; what comes
    back the first time has been through that too, so the same join always gives the same file."""

    def __init__(self, mb):
        self.most, self.d, self.lock = mb * 2 ** 20, OrderedDict(), threading.Lock()

    def put(self, key, *ys):
        ys = [np.round(np.clip(y, -1.99, 1.99) * 16384).astype(np.int16) for y in ys]
        with self.lock:
            self.d[key] = ys
            self.d.move_to_end(key)
            while len(self.d) > 1 and sum(y.nbytes for v in self.d.values() for y in v) > self.most:
                self.d.popitem(last=False)
        with _KEEPS:
            if _IDLE[0] is None:
                _IDLE[0] = threading.Thread(target=_left_alone, daemon=True, name="mixtape-idle")
                _IDLE[0].start()
        return [y.astype(np.float32) / 16384 for y in ys]

    def empty(self):
        with self.lock:
            self.d.clear()

    def find(self, ok):
        """(key, its sounds, still in 16 bits) of the last one whose key is ok, or None."""
        with self.lock:
            key = next((k for k in reversed(self.d) if ok(k)), None)
            if key is None:
                return None
            self.d.move_to_end(key)
            return key, self.d[key]


_LIVE, _HOW = _Kept(160), {}          # the join the page mixes itself, and the one before it (live)
_SIDES, _PARTS = _Kept(min(KEPT_MB[0], memguard.ram() // 2 ** 25)), _Kept(KEPT_MB[1])


def _sound(paths, stamps, taken=False):
    """(track, from, to) -> that stretch of a song, from what is kept of it, else read with some to spare. taken: in its parts (parts.read)."""
    def get(t, a, b):
        i, n, on = int(round(a * SR)), int(round((b - a) * SR)), str((stamps[t][:5], taken))
        got = _PARTS.find(lambda k: k[:2] == (t, on) and k[2] <= i and i + n <= k[3])
        if got:
            (_, _, lo, _), (y,) = got
            return y[:, i - lo:i - lo + n].astype(np.float32) / 16384
        spare = int(SPARE * SR)
        path, lo, hi = keycheck.song_file(paths[t]), (i - spare) / SR, (i + n + spare) / SR
        y = parts.read(t, path, lo, hi) if taken else P.read_part(path, lo, hi)
        y, = _PARTS.put((t, on, i - spare, i - spare + y.shape[1]), y)
        return y[:, spare:spare + n]
    return get


def _sides(state, feats, a, b, span, paths, stamps):
    """preview.sides(), its sound kept: another blend at the same place only has to be blended again."""
    p = P.place(state, feats, a, b, span=span)
    taken = P.in_parts(p)
    key = _digest([[x["track"], str(stamps[x["track"]][:4]), x["semis"], x["gain"], np.round(x["S"], 4).tolist(), np.round(x["X"] - p["at"], 4).tolist(),
                    x["rests"] and round(x["rests"] - p["at"], 4), x["pieces"], p["heard"][k], round(p["secs"], 4)] for k, x in p["songs"].items()]
                  + [p["join"]["tempo"].get("pitch")] + ([p["join"]["bridge"], [str(stamps[t][4]) for t in (a, b)]] if taken else []))
    got = _SIDES.find(lambda k: k == key)
    if got:
        ys = [y.astype(np.float32) / 16384 for y in got[1]]
    else:
        p = P.sides(state, feats, a, b, _sound(paths, stamps, taken), span=span)
        ys = _SIDES.put(key, p["a"], p["b"], *([] if p["round"] is None else [p["round"]]))
    return dict(p, a=ys[0], b=ys[1], round=ys[2] if len(ys) > 2 else None)


def _folder():
    return C.DATA_DIR / DIR / "previews"


def _one(state, req):
    """The join a request is about -> (a, b, the state judged, its run, its _clip, its file, the seconds before and after its overlap)"""
    a, b = _ids([req.get("a"), req.get("b")], "a join")
    if (a, b) not in zip(state["songs"][:-1], state["songs"][1:]):
        raise ValueError("those two songs are not next to each other in this Mixtape")
    known = _know(state["songs"] + state["aside"])
    J = _judge(state, known)
    for t in (a, b):
        if t not in J.feats:
            raise ValueError(f"{_name(t)} can't be played: {known[3].get(t) or 'it is not read yet'}")
    run, n = next((r, i) for r in J.runs for i, j in enumerate(r[0]["joins"]) if (j["a"], j["b"]) == (a, b))
    c = _clip(J, run, n)
    f = _folder() / f"{c['key']}.wav"
    return a, b, J, run, c, f, (c["over"][0] - c["start"], c["end"] - c["over"][1])


def preview(req):
    """One join as a sound file, and as a picture. ahead: no hurry. view: the picture alone, without waiting for the sound."""
    a, b, J, run, c, f, span = _one(_state(req), req)
    s, e = c["start"], c["end"]
    out = dict(secs=round(e - s, 3), over=[round(t - s, 3) for t in c["over"]], key=c["key"], **{"from": round(run[2] + s, 2)})
    try:
        if not req.get("view"):
            out["url"] = f.relative_to(C.LIB_ROOT).as_posix()
            try:
                os.utime(f)                                            # (used now: not the next to go)
            except OSError:
                RENDERS.get(c["key"], lambda: _render(f, _sides(run[0], J.feats, a, b, span, {t: J.rows[t]["path"] for t in (a, b)}, J.stamps), c["trim"]), now=not req.get("ahead"))
        on = J.stamps[a], J.stamps[b]
        out["view"] = _VIEWS.get(c["key"], on) or _VIEWS.put(c["key"], on, pictures.view(
            P.place(run[0], J.feats, a, b, span=span), J.feats, {t: J.rows[t]["path"] for t in (a, b)}, c["trim"]))
    except (Failed, subprocess.CalledProcessError, OSError) as x:
        why = x.args[0] if isinstance(x, Failed) else x
        raise ValueError(f"the join of {_name(a)} and {_name(b)} could not be made: " + (
            "a file can't be read" if isinstance(why, (subprocess.CalledProcessError, OSError)) else "something went wrong")) from x
    return out


def live(req):
    """A join for the page to mix itself, whatever is moved meanwhile (desk.live) -> dict(how, id: ask for its sound by it (sound), gain (dB): what
    makes it as loud as the file that plays)"""
    state = _state(req)
    a, b, J, run, c, f, span = _one(state, req)
    state["joins"] = [{k: v for k, v in j.items() if k != "deck"} if (j["a"], j["b"]) == (a, b) else j for j in state["joins"]]
    key = _one(state, req)[4]["key"]
    if not _LIVE.find(lambda k: k == key):
        def make():
            p = _sides(run[0], J.feats, a, b, span, {t: J.rows[t]["path"] for t in (a, b)}, J.stamps)
            how, base, y = desk.live(p)
            _HOW[key] = how, list(base), np.stack(list(base.values())).astype("<f4")
            while len(_HOW) > 6:
                _HOW.pop(next(iter(_HOW)), None)
            _LIVE.put(key, y)
        try:
            RENDERS.get("live-" + key, make, now=True)
        except Failed as x:
            raise ValueError(f"the join of {_name(a)} and {_name(b)} could not be made ready to be moved by hand") from x
    how, names, _ = _HOW[key]
    return dict(how=how, names=names, id=key, gain=c["trim"] + _turned_down(f, key, c, how))


def _turned_down(f, key, c, how):
    """How many dB a preview was turned down to stay under PEAK (_finish): its own sound outside the overlap against the song's."""
    import soundfile as sf
    n, over, got = how["n"], [int((t - c["start"]) * SR) for t in c["over"]], _LIVE.find(lambda k: k == key)
    lo, hi = max(((SR // 10, over[0] - SR // 10), (over[1] + SR // 10, n - SR // 10)), key=lambda x: x[1] - x[0])
    lo = max(lo, hi - 8 * SR)
    if not got or hi - lo < SR // 2 or how["blend"] == "echo":
        return 0.0
    try:
        with sf.SoundFile(f) as s:
            s.seek(lo)
            y = s.read(hi - lo, dtype="float32")
    except (OSError, RuntimeError):                                    # (not made yet)
        return 0.0
    half, old = (len(got[1][0]) // 4 * 2 if not how["taken"] else 8), hi <= over[0]
    x = got[1][0][slice(0, half) if old else slice(half, 2 * half), lo:hi].reshape(half // 2, 2, -1).astype(np.float32).sum(0) / 16384
    rms = lambda v: float(np.sqrt((v ** 2).mean())) + 1e-6
    return float(np.clip(20 * np.log10(rms(y) / rms(x)) - c["trim"], -12, 0)) if rms(x) > 1e-3 else 0.0


def sound(req):
    """The sound of a live() join, by its id: from, n: samples -> 16 bits, 16384 is full scale, a channel after the other; curves: 1: where everything stands instead, float32."""
    key, _USED[0] = str(req.get("id") or ""), quiet.clock()
    got = _LIVE.find(lambda k: k == key)
    if not got or key not in _HOW:
        raise ValueError("that sound is not there any more")
    if req.get("curves"):
        return _HOW[key][2].tobytes()
    at, n = (int(req[k]) if str(req.get(k, "")).isdigit() else -1 for k in ("from", "n"))
    if at < 0 or not 0 < n <= 2 ** 20:
        raise ValueError("which part of the sound is not said")
    return got[1][0][:, at:at + n].astype("<i2").tobytes()


def _render(f, p, trim):
    """The join blended as the engine says, at LEVEL and under PEAK, into f. p: preview.sides()'s."""
    if f.exists():
        return
    y = P.mix(p)
    with CORES.one():
        _finish(f, y, trim)


def _finish(f, y, trim):
    import soundfile as sf
    from ..master import _true_peak
    from ..mix.core import _cache_output
    y = y * np.float32(10 ** (trim / 20))
    n = int(0.02 * SR)
    y[:, :n] *= np.linspace(0, 1, n, dtype=np.float32)                 # (it starts and stops in the middle of a song)
    y[:, -n:] *= np.linspace(1, 0, n, dtype=np.float32)
    if np.abs(y).max() > 10 ** ((PEAK - 4) / 20):                      # (between samples it is a few dB more at the most)
        y = y * 10 ** (min(0.0, PEAK - _true_peak(y, 10 * SR)) / 20)
    f.parent.mkdir(parents=True, exist_ok=True)
    with _cache_output(f) as tmp:
        sf.write(tmp, y.T, SR, subtype="PCM_16")
    cachecap.soon(f.parent, CACHE_GB * 2 ** 30)


# ------------------------------------------------------------------ all of it as sound (whole.py)

def _laid(state, first=None):
    """first: only so many songs from the start; 0: as many as are read. -> (the state judged, the run that is, [ids])"""
    songs = state["songs"]
    known = _know(songs + state["aside"])
    if first is not None:                                              # (the rest is still being read: what is there can be heard)
        n = first or next((i for i, t in enumerate(songs) if t in known[2]), len(songs))
        if n > 1:
            songs = songs[:n]
            state = dict(state, songs=songs)
    J = _judge(state, known)
    for t in songs:
        if t not in J.feats:
            raise ValueError(f"{_name(t)} can't be played: {known[3].get(t) or 'it is not read yet'}")
    return J, J.runs[0]


def _pieces(state, first=None):
    """first: as in _laid. -> (the state judged, its run and timeline, [piece: with its key], the dB that bring it to LEVEL)"""
    if len(state["songs"]) < 2:
        raise ValueError("a Mixtape needs two songs to be played through")
    J, run = _laid(state, first)
    x, T, _ = run
    at = [_clip(J, run, n) for n in range(len(x["joins"]))]
    trim = LEVEL - max(s["loudness"] + s["gain"] for s in x["songs"])
    got = H.pieces(x, T, [(c["start"], c["end"]) for c in at])
    for p in got:
        n, t0, t1 = p["join"], p["at"] - 2, p["end"] + 2
        near = [p["song"]] if n is None else [n, n + 1]
        rel = lambda rows, k: [[round(float(v) - (p["at"] if i == k else 0), 3) for i, v in enumerate(r) if v is not None] for r in rows if t0 - 20 <= r[k] <= t1 + 20]
        p["key"] = "whole-" + _digest([_MADE_BY, round(p["end"] - p["at"], 3), round(trim, 1), rel([[s, v] for _, s, v in T["tempo"]], 0),
                                       [[s["track"], s["semis"], round(x["songs"][i]["gain"], 2), str(keycheck.song_file(J.rows[s["track"]]["path"])), str(J.stamps[s["track"]]),
                                         rel([[m[3], m[1]] for m in s["markers"]], 0)] for i in near for s in [T["songs"][i]]],
                                       None if n is None else [[x["joins"][n][k] for k in _SOUNDS], x["joins"][n]["tempo"], T["joins"][n]["glide"], round(T["joins"][n]["start"]["sec"] - p["at"], 3)]])
    return J, run, got, trim


def _make(J, run, p, trim, now=True):
    """The file of a piece, made if it isn't there."""
    f, (x, T, _) = _folder() / f"{p['key']}.wav", run
    try:
        os.utime(f)
        return f
    except OSError:
        pass

    def make():
        import soundfile as sf
        from ..mix.core import _cache_output
        if f.exists():
            return
        taken = p["join"] is not None and bool(x["joins"][p["join"]]["hand"])
        get = lambda t, a, b: parts.read(t, keycheck.song_file(J.rows[t]["path"]), a, b) if taken else P.read_part(keycheck.song_file(J.rows[t]["path"]), a, b)
        y = H.sound(x, T, J.feats, p, get)
        f.parent.mkdir(parents=True, exist_ok=True)
        with CORES.one(), _cache_output(f) as tmp:
            sf.write(tmp, H.tame(y * np.float32(10 ** (trim / 20)), PEAK).T, SR, subtype="PCM_24")
        cachecap.soon(f.parent, CACHE_GB * 2 ** 30)
    try:
        RENDERS.get(p["key"], make, now=now)
    except Failed as e:
        who = " and ".join(_name(t) for t in ([x["songs"][p["song"]]["track"]] if p["join"] is None else [x["joins"][p["join"]][k] for k in "ab"]))
        raise ValueError(f"{who} could not be made into sound: " + ("a file can't be read" if isinstance(e.args[0], (subprocess.CalledProcessError, OSError)) else "something went wrong")) from e
    return f


# Short stretches: _NEAR: the files of the last few; _REST: the one asked for last where the pointer only rests
NEAR_KEPT, NEAR_S = 40, (1.0, 30.0)
_NEAR, _REST, _NEAR_LOCK = OrderedDict(), [None], threading.Lock()


def _near(J, run, got, trim, t, secs, ahead):
    """A short stretch from second t on, at once: cut from its piece where that is made, else worked out by itself (whole.near)."""
    import soundfile as sf
    x, T, _ = run
    q = H.near(x, T, got, t, secs)
    n = next(i for i, p in enumerate(got) if (p["join"], p["song"]) == (q["join"], q["song"]) and p["at"] - 1e-6 <= q["at"] < p["end"] or p["at"] >= q["at"])
    home, early = got[n], H.lead(q)
    f = _folder() / f"{home['key']}.wav"
    made = q["at"] >= home["at"] and f.is_file()
    key = "near-" + _digest([home["key"], round(q["at"] - home["at"], 4), round(q["end"] - q["at"], 4), made])
    out, need = _folder() / f"{key}.wav", int(round((q["end"] - q["at"] + early + H.LAP) * SR))

    def make():
        if out.exists():
            return
        if ahead and _REST[0] != key:
            raise Dropped
        if made:
            with sf.SoundFile(f) as s:
                s.seek(int(round((q["at"] - early - (home["at"] - H.lead(home))) * SR)))
                y = s.read(need, dtype="float32", always_2d=True).T
        else:
            taken = q["join"] is not None and bool(x["joins"][q["join"]]["hand"])
            y, cut = H.nearby(x, T, J.feats, q, _sound({t: r["path"] for t, r in J.rows.items()}, J.stamps, taken))
            with CORES.one():
                y = H.tame(y * np.float32(10 ** (trim / 20)), PEAK)[:, cut:cut + need]
        out.parent.mkdir(parents=True, exist_ok=True)
        sf.write(out.with_suffix(".part"), y.T, SR, subtype="PCM_24", format="WAV")
        out.with_suffix(".part").replace(out)
        with _NEAR_LOCK:
            _NEAR[key] = out
            old = [_NEAR.popitem(last=False)[1] for _ in range(len(_NEAR) - NEAR_KEPT)]
        for o in old:
            o.unlink(missing_ok=True)
    if ahead:
        _REST[0] = key
    try:
        RENDERS.get(key, make, now=not ahead)
    except Failed as e:
        if isinstance(e.args[0], Dropped):
            return dict(dropped=True)
        raise ValueError("this place could not be made into sound: " + ("a file can't be read" if isinstance(e.args[0], (subprocess.CalledProcessError, OSError)) else "something went wrong")) from e
    return dict(at=round(q["at"], 6), end=round(q["end"], 6), lead=early, key=key, url=out.relative_to(C.LIB_ROOT).as_posix(), exact=made)


def whole(req):
    """Where the pieces of the whole Mixtape lie, in seconds, and its joins; and with piece: that one as a file. While songs
    are still being read it goes as far as the first of them. songs: how many that is, to be sent along with piece. from, secs: a short
    stretch from any second on instead (_near)."""
    first = _first(req)
    t, secs = req.get("from"), req.get("secs", 10)
    if t is not None and any(isinstance(v, bool) or not isinstance(v, (int, float)) or not np.isfinite(v) for v in (t, secs)):
        raise ValueError("from where, and for how long, should be seconds")
    J, run, got, trim = _pieces(_state(req), first)
    if t is not None:
        return _near(J, run, got, trim, float(t), float(np.clip(secs, *NEAR_S)), bool(req.get("ahead")))
    n = req.get("piece")
    if n is None:
        T = run[1]
        return dict(songs=len(run[0]["songs"]), length=T["length"], fade=H.FADE, lap=H.LAP, pieces=[dict(at=round(p["at"], 4), end=round(p["end"], 4), lead=H.lead(p), key=p["key"]) for p in got],
                    joins=[{"a": j["a"], "b": j["b"], "from": j["start"]["sec"], "to": j["end"]["sec"]} for j in T["joins"]])
    if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n < len(got):
        raise ValueError("there is no such piece of this Mixtape")
    p = got[n]
    if req.get("key") not in (None, p["key"]):
        raise ValueError("the Mixtape has changed since it began to play")
    return dict(key=p["key"], url=_make(J, run, p, trim, not req.get("ahead")).relative_to(C.LIB_ROOT).as_posix())


def _first(req):
    first = req.get("songs") or 0
    if isinstance(first, bool) or not isinstance(first, int) or first < 0:
        raise ValueError("how many songs of the Mixtape are played should be a whole number")
    return first


def lines(req):
    """Where every song, join and bar line of the Mixtape lies, in its seconds, without any sound. songs: as in whole."""
    state = _state(req)
    if not state["songs"]:
        return dict(length=0.0, songs=[], joins=[], bars=[], tempo=[])
    J, (x, T, _) = _laid(state, _first(req))
    top = max(s["loudness"] + s["gain"] for s in x["songs"])
    return dict(pictures.lines(T), length=T["length"], tempo=[[round(s, 3), round(v, 2)] for _, s, v in T["tempo"]],
                loud=[round(10 ** ((s["loudness"] + s["gain"] - top) / 20), 3) for s in x["songs"]])


def waves(req):
    """The waveforms of songs, close up, each on its own seconds: ids=1,2. rate: columns a second, 100, or 1000 for a few bars. from, to: only those seconds
    of the song. A song that can't be drawn is left out."""
    ids = list(dict.fromkeys(_ids([v for v in str(req.get("ids") or "").split(",") if v.strip()])))[:12]
    try:
        rate, lo, hi = int(req.get("rate") or 100), float(req.get("from") or 0), float(req.get("to") or 1e6)
    except ValueError:
        raise ValueError("rate, from and to should be numbers") from None
    if rate not in pictures.CLOSER or not (np.isfinite(lo) and np.isfinite(hi)):
        raise ValueError("a waveform comes at 100 or 1000 columns a second")
    rows, feats, *_ = _know(ids)

    def one(t):
        try:
            return pictures.closer(t, rows[t]["path"], feats[t], rate, lo, hi)
        except (subprocess.CalledProcessError, OSError, ValueError) as e:
            print(f"mixtape: no waveform of song {t}: {e}", flush=True)
    with Pool(2) as pool:
        got = list(pool.map(one, feats))
    return dict(waves={str(t): w for t, w in zip(feats, got) if w})


# One at a time is saved as audio. OUT: how far that one is: {id, done, of (pieces), path, name, fault, stop}
OUT, _OUT = {}, threading.Lock()


def render(req):
    """GET: how far it is. POST: state: save this Mixtape as audio; stop: leave off."""
    if req.get("state") is None:
        if req.get("stop") and OUT:
            OUT["stop"] = True
        return {k: v for k, v in OUT.items() if k != "stop"}
    state = _state(req)
    made = _pieces(state)
    from ..export import _safe
    folder, name = C.MIXTAPES_DIR, _safe(state["name"].strip() or "Mixtape")
    folder.mkdir(parents=True, exist_ok=True)
    need = made[1][1]["length"] * SR * 6 * 2
    if shutil.disk_usage(folder).free < need + 2 ** 30:
        raise ValueError(f"there is too little room on the disk: it needs {need / 2 ** 30:.1f} GB while it is made")
    with _OUT:
        if OUT and OUT["path"] is None and OUT["fault"] is None:
            raise ValueError("a Mixtape is being saved as audio already")
        OUT.clear()
        OUT.update(id=os.urandom(4).hex(), done=0, of=len(made[2]), path=None, name=None, fault=None, stop=False)
    threading.Thread(target=_save_audio, args=(made, folder, name, req.get("reveal", True)), daemon=True, name="mixtape-audio").start()
    return render({})


def _save_audio(made, folder, name, reveal):
    J, run, got, trim = made
    rough = folder / f".{name}.part"

    pool = ThreadPoolExecutor(RENDERS.AHEAD)                           # (they are made side by side, and written one after the other)

    def one(p):
        if OUT["stop"]:
            raise InterruptedError
        f = _make(J, run, p, trim, now=False)
        with _OUT:
            OUT["done"] += 1
        return f

    def files():
        for p, f in [(p, pool.submit(one, p)) for p in got]:
            f = f.result()
            if OUT["stop"]:
                raise InterruptedError
            yield f, H.lead(p), p["end"] - p["at"]
    try:
        top = H.write(rough, files())
        f, n = folder / f"{name}.wav", 2
        while f.exists():
            f, n = folder / f"{name} {n}.wav", n + 1
        last = folder / f".{name}.wav"
        H.louder(rough, last, 10 ** ((PEAK - top) / 20))
        last.replace(f)
        OUT.update(path=str(f), name=f.name)
        if reveal:
            subprocess.Popen(["open", "-R", str(f)])
    except InterruptedError:
        OUT["fault"] = "stopped"
    except Exception as e:
        if not isinstance(e, ValueError):
            import traceback
            traceback.print_exc()
        OUT["fault"] = str(e) if isinstance(e, ValueError) else "the disk is full" if isinstance(e, OSError) and e.errno == 28 else "something went wrong"
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
        for x in (rough, folder / f".{name}.wav"):
            x.unlink(missing_ok=True)


# ------------------------------------------------------------------ as a Live set (liveset.py)

SET, _SET = {}, threading.Lock()


def live_set(req):
    """GET: how far it is. POST: state: write this Mixtape as a Live set (look: only say what it would come to); stop: leave off. made: what
    liveset.write says of it."""
    if req.get("state") is None:
        if req.get("stop") and SET:
            SET["stop"] = True
        return {k: v for k, v in SET.items() if k != "stop"}
    from .. import als
    state = _state(req)
    if len(state["songs"]) < 2:
        raise ValueError("a Mixtape needs two songs to be a Live set")
    J, run = _laid(state)
    try:
        als.devices_ok()
    except FileNotFoundError as e:
        raise ValueError(str(e)) from None
    if req.get("look"):
        return dict(L.look(run[0]), folder=str(C.MIXTAPES_DIR))
    need, near = L.room(run[0]), next(d for d in (C.MIXTAPES_DIR, *C.MIXTAPES_DIR.parents) if d.exists())
    if shutil.disk_usage(near).free < need + 2 ** 30:
        raise ValueError(f"there is too little room on the disk: it can take {need / 2 ** 30:.1f} GB")
    with _SET:
        if SET and SET["made"] is None and SET["fault"] is None:
            raise ValueError("a Mixtape is being written as a Live set already")
        SET.clear()
        SET.update(id=os.urandom(4).hex(), done=0, of=len(run[0]["songs"]) + len(run[0]["joins"]), made=None, fault=None, stop=False)
    threading.Thread(target=_save_set, args=(J, run, state["name"], req.get("reveal", True)), daemon=True, name="mixtape-live").start()
    return live_set({})


def _save_set(J, run, name, reveal):
    path = lambda t: keycheck.song_file(J.rows[t]["path"])

    def said(done, of):
        SET.update(done=done, of=of)
        if SET["stop"]:
            raise InterruptedError
    try:
        got = L.write(run[0], run[1], J.feats, lambda t, a, b: P.read_part(path(t), a, b), lambda t, a, b: parts.read(t, path(t), a, b), C.MIXTAPES_DIR, name, said)
        SET.update(made=got, done=SET["of"])
        if reveal:
            subprocess.Popen(["open", "-R", str(Path(got["dest"]) / got["als"])])
    except InterruptedError:
        SET["fault"] = "stopped"
    except Exception as e:
        import traceback
        traceback.print_exc()
        SET["fault"] = "a song's file can't be read" if isinstance(e, subprocess.CalledProcessError) else "the disk is full" if isinstance(e, OSError) and e.errno == 28 else "something went wrong"


# ------------------------------------------------------------------ saved ones

def _called(req):
    name = req.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("a Mixtape needs a name")
    if len(name) > 200:
        raise ValueError("that name is too long: 200 letters at the most")
    return name


def saved_list(req=None):
    return dict(mixtapes=saved.saved())


def open_(req):
    name = _called(req)
    got = saved.load(name)
    if got is None:
        raise ValueError(f"there is no Mixtape called “{name}”")
    return dict(got, state=dict(got["state"], joins=[as_now(j) for j in got["state"].get("joins") or []]))


def save(req):
    """Kept as it came. saved.Changed: another one is there under that name."""
    name = _called(req)
    _state(req)
    return dict(updated_at=saved.save(name, req["state"], req.get("expected") or None))


def delete(req):
    saved.delete(_called(req))
    return dict(ok=True)


CALLS = {("GET", "songs"): songs, ("GET", "read"): reading, ("GET", "shapes"): shapes, ("POST", "beat1"): beat1, ("POST", "listen"): listen, ("POST", "key"): key, ("POST", "count"): count, ("POST", "swap"): swap, ("POST", "bridge"): bridge, ("POST", "fix"): fix, ("GET", "list"): saved_list, ("POST", "read"): read, ("POST", "suggest"): suggest, ("POST", "orders"): orders,
         ("POST", "plan"): plan, ("POST", "preview"): preview, ("POST", "live"): live, ("GET", "live"): sound, ("POST", "weave"): weave, ("POST", "whole"): whole, ("POST", "timeline"): lines, ("GET", "waves"): waves, ("GET", "render"): render, ("POST", "render"): render, ("GET", "set"): live_set, ("POST", "set"): live_set, ("POST", "open"): open_, ("POST", "save"): save, ("POST", "delete"): delete}
