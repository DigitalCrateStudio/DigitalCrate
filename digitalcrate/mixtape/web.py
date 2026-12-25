"""What the Mixtape page asks the server, one function per call: each takes the request (a dict) and gives an answer ready for
JSON. No HTTP here (serve.py has the route: CALLS). What can't be done is a ValueError in the user's words.

A state (what is saved, and what the page holds): v, name, songs [ids in order], aside [ids not placed], joins [{a, b, what you
set by hand}], semis {id: n}, limits {tempo, key, mode, bpm}, apart [[a, b]: never neighbors]. Whatever else is in it is handed back untouched.

A song that isn't read yet, or can't be, keeps its place: the songs before it and after it are judged as two runs, with no join
between them.
"""
import hashlib
import json
import os
import subprocess
import threading
import unicodedata
from collections import OrderedDict
from contextlib import closing
from pathlib import Path

import numpy as np

from .. import cachecap, config as C, keycheck
from . import numbers as N, pictures, preview as P, saved
from .features import DIR, _corrected, _file, _rows as bar_rows, ask_again, cached, features
from .plan import even_out, evaluate, judge, left_out, suggest as order_of
from .preview import SR
from .score import MODES
from .timeline import Tempo, timeline
from .work import Failed, Reader, Renders

MOST = 200             # songs in a Mixtape
PAGE = 1000            # songs in one answer of the song list
AROUND_S = (3.0, 8.0)  # seconds heard before the tempo starts to move, and after it rests: at least, at most ...
LONG_S = 75.0          # ... and as many of those as keep a preview to this
LEVEL = -20.0          # the loudness every preview plays at (as features measures it): low enough that few need turning down
CLICKS = {True: (2600, 0.42), False: (1500, 0.15)}     # Hz and level of the click on beat 1, and on the others
PEAK = -1.0            # dBTP no preview goes over
KEPT_MB = 160, 200      # sound kept in memory, so that another blend or another place is quick: joins, and stretches of songs as read
SPARE = 30.0           # seconds read of a song beyond what is asked for, either side: a join that is moved a little is still in it
CACHE_GB = 2.0         # previews kept (17 MB each)
GONE = "its file can't be found"
BLENDS = (*N.BLENDS, "xfade", "filter", "echo", "cut", "fade")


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
    if not isinstance(s, dict):
        raise ValueError("no Mixtape came with the request")
    songs, aside = _ids(s.get("songs") or []), _ids(s.get("aside") or [], "the songs not placed")
    every = songs + aside
    if len(every) > MOST:
        raise ValueError(f"a Mixtape holds up to {MOST} songs, and this one has {len(every)}")
    twice = [t for t in dict.fromkeys(every) if every.count(t) > 1]
    if twice:
        raise ValueError(f"{_name(twice[0])} is in the Mixtape twice")
    joins, semis, limits, apart = s.get("joins") or [], s.get("semis") or {}, s.get("limits") or {}, s.get("apart") or []
    if not isinstance(apart, list) or not all(isinstance(p, list) and len(p) == 2 for p in apart):
        raise ValueError("the songs kept apart should be a list of pairs")
    for p in apart:
        x, y = _ids(p, "a pair of songs kept apart")
        if x == y:
            raise ValueError(f"{_name(x)} can't be kept apart from itself")
    if not isinstance(joins, list) or not all(isinstance(j, dict) for j in joins) or not isinstance(semis, dict) or not isinstance(limits, dict):
        raise ValueError("this Mixtape can't be read: its joins, key shifts or limits are not in the form they should be")
    for j in joins:
        _ids([j.get("a"), j.get("b")], "a join")
        # (a number the songs have no room for is brought to the nearest that fits: plan.judge)
        for k, what, lo, hi in (("out", "where a join starts", -1e6, 1e6), ("into", "where a join comes in", -1e6, 1e6), ("bars", "the length of a join, in bars,", -1e6, 1e6),
                                ("swap", "the bar the bass changes on", -1e6, 1e6), ("bpm", "the tempo two songs meet at", 20, 400)):
            _number(j, k, what, lo, hi)
        if j.get("blend") not in (None, *BLENDS):
            raise ValueError(f"there is no blend called {j['blend']}")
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
    return dict(s, v=s.get("v", 1), name=s.get("name") or "", songs=songs, aside=aside, joins=joins, semis=semis, limits=limits, apart=apart)


def _loop(x):
    try:
        ok = x["side"] in ("a", "b") and 0 <= _whole(x["from"]) and 1 <= _whole(x["bars"]) <= 32 and 1 <= _whole(x["times"]) <= 16
    except (TypeError, KeyError, ValueError, OverflowError):
        ok = False
    if not ok:
        raise ValueError("the bars a join repeats are not in the form they should be")


# ------------------------------------------------------------------ songs

COLS = "id, path, artist, album, title, duration, policy"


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


_FEATS, _READ, _PLANS, _LIST, _VIEWS = _Memo(2 * MOST), _Memo(20000), _Memo(8), _Memo(1), _Memo(40)


def _is_read(t, path):
    on = _stamp(t, path)
    if on is None:
        return False
    got = _READ.get(t, on)
    return _READ.put(t, on, cached(t, path) is not None) if got is None else got


def _know(ids):
    """What is on file of these songs, nothing is read -> (rows, features, waiting: [ids], failed: {id: why}, stamps)."""
    rows, feats, stamps, new = _rows(ids), {}, {}, []
    with _ro() as con:
        fixes = saved.fixes(con, ids)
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
    """Every cataloged song, or those with every word of q in the artist, album or title; or just ids (1,2,3), in that order."""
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
        words = _fold(req.get("q")).split()
        some = [r for r, text in _catalog() if all(w in text for w in words)]
        total, some = len(some), some[offset:offset + n]
    failed = READER.status()["failed"]
    out = []
    for r in some:
        read = _is_read(r["id"], r["path"])
        out.append(dict(id=r["id"], artist=r["artist"] or "", title=_title(r), album=r["album"] or "", secs=r["duration"], read=read,
                        why=_why(r["id"], r) if not read and str(r["id"]) in failed else None, ref=r["policy"] == "reference"))
    return dict(songs=out, total=total)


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
    t, f, _, _ = _counted(req)
    if req.get("moved") is None:
        saved.correct(t, beat1=None)
    else:
        saved.correct(t, beat1=round(_line(f, _moved(req, f)), 3))
    return dict(beat1=_counted(req)[1]["beat1"])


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


def _line(f, moved):
    """A second in the middle of the song that its beat 1 falls on, moved so."""
    b, n = f["bars"], f["tempo"]["meter"]
    i, k = len(b) // 2, (moved - f["beat1"]["moved"]) % n
    return b[i] + (b[i + 1] - b[i]) * k / n


def listen(req):
    """The passage of a song where its beat is clearest, with a click on every beat, higher and louder on beat 1 moved so."""
    import soundfile as sf
    from ..mix.core import _cache_output
    t, f, row, stamp = _counted(req)
    moved = _moved(req, f)
    a, beats = _passage(t, row["path"])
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
        y = _sound({t: row["path"]}, {t: stamp})(t, start, start + secs) * np.float32(10 ** ((LEVEL - f["loudness"]) / 20))
        fade = int(0.05 * SR)
        y[:, :fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        y[:, -fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
        s = np.arange(int(0.035 * SR)) / SR
        for x, c in zip(beats, count):
            hz, amp = CLICKS[c == 1]
            i = int(round((x - start) * SR))
            z = (amp * np.sin(2 * np.pi * hz * s) * np.exp(-140 * s)).astype(np.float32)[:y.shape[1] - i]
            y[:, i:i + len(z)] += z
        y *= min(1.0, 10 ** (PEAK / 20) / float(np.abs(y).max() + 1e-9))
        out.parent.mkdir(parents=True, exist_ok=True)
        with _cache_output(out) as tmp:
            sf.write(tmp, y.T, SR, subtype="PCM_16")
        cachecap.soon(out.parent, CACHE_GB * 2 ** 30)
    return dict(url=out.relative_to(C.LIB_ROOT).as_posix(), secs=round(secs, 3), beats=[[round(x - start, 3), c] for x, c in zip(beats, count)])


def _passage(t, path):
    """(its first bar, the seconds of its beats): some 13 s from the middle three fifths of the song where every bar is struck, and struck
    alike. By the bars as they were first read, so it is the same whatever was moved since."""
    d = cached(t, path)
    bars, meter = _corrected(d, {})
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
    from .. import memguard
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
    return _PLANS.get(key, on) or _PLANS.put(key, on, _Judged(state, known))


def _asked(J, before):
    """J's plan, and asking: how many of its songs are still to get their second opinion about beat 1 (one that couldn't be had is not
    waited for). before: those that were being asked when J's features were looked up; one that came in since is in the next plan."""
    todo = {t for t, f in J.feats.items() if not f["asked"]}
    return dict(J.plan, asking=len(todo & (before | READER.later(sorted(todo)))))


def plan(req):
    """The order as it is: nothing is moved or dropped."""
    state, before = _state(req), READER.asking()
    return dict(state=state, plan=_asked(_judge(state), before))


def suggest(req):
    """A new order for the songs, those aside included. Those that aren't read come after it, as they were."""
    state, before = _state(req), READER.asking()
    known = _know(state["songs"] + state["aside"])
    feats = known[1]
    if not feats:
        return dict(state=state, plan=_asked(_judge(state, known), before))
    got = order_of(feats, _limits(state), joins=_between(state["joins"], feats), semis=state["semis"], apart=state["apart"])
    left = {x["track"] for x in got["not_placed"]}
    order = got["order"] + [t for t in state["songs"] if t not in feats]
    state = dict(state, songs=order, aside=[t for t in state["aside"] + state["songs"] if t in left or t not in feats and t not in order])
    p = _asked(_judge(state, _know(state["songs"] + state["aside"])), before)
    told = {x["track"] for x in p["not_placed"]}
    return dict(state=state, plan=dict(p, not_placed=p["not_placed"] + [x for x in got["not_placed"] if x["track"] not in told], asked=got["asked"], notes=got["notes"] + p["notes"]))


# ------------------------------------------------------------------ one join as sound

_SOUNDS = ("on", "blend", "bass", "swap", "out", "into", "bars", "bars_b", "loop", "secs", "out_s", "into_s", "count")


def _made_by():
    """What makes the sound, as text: another version of it makes another preview."""
    here = Path(__file__).parent
    files = [here / f for f in ("numbers.py", "blends.py", "timeline.py", "preview.py", "web.py")] + [here.parent / "mix" / "ssmap.py"]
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
        start = at(k0 - T["songs"][n]["bar"] * N.ECHO["bars"]) if fa["bars"] else t0 - 8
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
    clear = (k0 - lo >= 2 * N.GLIDE * A["bar"] and (not came or start >= at(lo + came["glide"]["b"])),
             hi - k1 >= 2 * N.GLIDE * B["bar"] and (not goes or end <= at(hi - goes["glide"]["a"])))
    near = [None if ok and not drifts(f) else [round(room / y["bar"], 1), i and [i[k] for k in _SOUNDS], i and i["tempo"]["meet"]]
            for ok, room, y, f, i in ((clear[0], k0 - lo, A, fa, x["joins"][n - 1] if came else None), (clear[1], hi - k1, B, fb, x["joins"][n + 1] if goes else None))]
    loud = [round(s["loudness"] + s["gain"], 1) for s in (sa, sb)]
    side = lambda s, f: [s["track"], s["semis"], s["change"], str(keycheck.song_file(J.rows[s["track"]]["path"])), J.stamps[s["track"]][2:4], _digest([f["bars"], f["beats"]])]
    key = _digest([_MADE_BY, side(sa, fa), side(sb, fb), [j[k] for k in _SOUNDS], j["tempo"], x["bpm"], near,
                   round(loud[0] - loud[1], 1), round(jt["bpm"], 1) if j["blend"] == "echo" and not fa["bars"] else None])
    return dict(start=start, end=end, over=(t0, t1), key=key, trim=LEVEL - max(loud))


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
        return [y.astype(np.float32) / 16384 for y in ys]

    def find(self, ok):
        """(key, its sounds, still in 16 bits) of the last one whose key is ok, or None."""
        with self.lock:
            key = next((k for k in reversed(self.d) if ok(k)), None)
            if key is None:
                return None
            self.d.move_to_end(key)
            return key, self.d[key]


_SIDES, _PARTS = (_Kept(mb) for mb in KEPT_MB)


def _sound(paths, stamps):
    """(track, from, to) -> that stretch of a song, from what is kept of it, else read with some to spare."""
    def get(t, a, b):
        i, n, on = int(round(a * SR)), int(round((b - a) * SR)), str(stamps[t][:4])
        got = _PARTS.find(lambda k: k[:2] == (t, on) and k[2] <= i and i + n <= k[3])
        if got:
            (_, _, lo, _), (y,) = got
            return y[:, i - lo:i - lo + n].astype(np.float32) / 16384
        spare = int(SPARE * SR)
        y = P.read_part(keycheck.song_file(paths[t]), (i - spare) / SR, (i + n + spare) / SR)
        y, = _PARTS.put((t, on, i - spare, i - spare + y.shape[1]), y)
        return y[:, spare:spare + n]
    return get


def _sides(state, feats, a, b, span, paths, stamps):
    """preview.sides(), its sound kept: another blend at the same place only has to be blended again."""
    p = P.place(state, feats, a, b, span=span)
    key = _digest([[x["track"], str(stamps[x["track"]][:4]), x["semis"], x["gain"], np.round(x["S"], 4).tolist(), np.round(x["X"] - p["at"], 4).tolist(),
                    x["rests"] and round(x["rests"] - p["at"], 4), x["pieces"], p["heard"][k], round(p["secs"], 4)] for k, x in p["songs"].items()]
                  + [p["join"]["tempo"].get("pitch")])
    got = _SIDES.find(lambda k: k == key)
    if got:
        ys = [y.astype(np.float32) / 16384 for y in got[1]]
    else:
        p = P.sides(state, feats, a, b, _sound(paths, stamps), span=span)
        ys = _SIDES.put(key, p["a"], p["b"])
    return dict(p, a=ys[0], b=ys[1])


def _folder():
    return C.DATA_DIR / DIR / "previews"


def preview(req):
    """One join as a sound file, and as a picture. ahead: no hurry. view: the picture alone, without waiting for the sound."""
    state = _state(req)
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
    s, (t0, t1), e = c["start"], c["over"], c["end"]
    span = t0 - s, e - t1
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


def _render(f, p, trim):
    """The join blended as the engine says, at LEVEL and under PEAK, into f. p: preview.sides()'s."""
    import soundfile as sf
    from ..master import _true_peak
    from ..mix.core import _cache_output
    if f.exists():
        return
    y = P.mix(p) * np.float32(10 ** (trim / 20))
    n = int(0.02 * SR)
    y[:, :n] *= np.linspace(0, 1, n, dtype=np.float32)                 # (it starts and stops in the middle of a song)
    y[:, -n:] *= np.linspace(1, 0, n, dtype=np.float32)
    if np.abs(y).max() > 10 ** ((PEAK - 4) / 20):                      # (between samples it is a few dB more at the most)
        y = y * 10 ** (min(0.0, PEAK - _true_peak(y, 10 * SR)) / 20)
    f.parent.mkdir(parents=True, exist_ok=True)
    with _cache_output(f) as tmp:
        sf.write(tmp, y.T, SR, subtype="PCM_16")
    cachecap.soon(f.parent, CACHE_GB * 2 ** 30)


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
    return got


def save(req):
    """Kept as it came. saved.Changed: another one is there under that name."""
    name = _called(req)
    _state(req)
    return dict(updated_at=saved.save(name, req["state"], req.get("expected") or None))


def delete(req):
    saved.delete(_called(req))
    return dict(ok=True)


CALLS = {("GET", "songs"): songs, ("GET", "read"): reading, ("GET", "shapes"): shapes, ("POST", "beat1"): beat1, ("POST", "listen"): listen, ("GET", "list"): saved_list, ("POST", "read"): read, ("POST", "suggest"): suggest,
         ("POST", "plan"): plan, ("POST", "preview"): preview, ("POST", "open"): open_, ("POST", "save"): save, ("POST", "delete"): delete}
