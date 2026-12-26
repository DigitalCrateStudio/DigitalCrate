"""Everything any tool needs of a song, made in one go when it is imported, so nothing in the app has to be prepared later.

    finish(con, row)        what a mined song still lacks, step by step (STEPS); called for each song as an import mines it
    end(ids, build)         what is done for all of them at once: words, notes, the browser page, then the cleaned vocals
    run(ids=None, ...)      both, for songs that may be anywhere on the way: only what is missing is made. None: every song
                            already imported (mined, or its stems kept). everything=False: samples only, of those not mined yet
    behind(con)             the songs already imported that lack something: [(row, [step names])], those you keep samples of first
    cost(songs)             the time and the disk that takes, before it starts

A step says whether a song lacks its part (cheap: a file, a row) and how to make it. A step that fails is said and tried
again next time; one that finds nothing to make (no steady 4/4: no stems to line up) is noted in song_steps, so the song
counts as ready. Stopping at any moment is safe: the next run goes on from what is on file. The song is separated once:
mining, the stems for Mashup, its sections and its drum hits all use the same four stems.
"""
import json
import os
import time
from collections import namedtuple
from functools import lru_cache
from importlib.util import find_spec

from . import config as C
from .db import connect

NOTHING = object()      # what a step returns that looked and found nothing to make for this song
Step = namedtuple("Step", "name say can lacks make")


# ------------------------------------------------------------------ what is on file

def _dir(t):
    return C.DATA_DIR / "stems" / f"t{int(t)}"


def meta(t):
    """What the steps ask of the song's Mashup meta; {}: its stems aren't kept."""
    f = _dir(t) / "meta.json"
    try:
        s = f.stat()
        return _meta(str(f), s.st_mtime_ns, s.st_size, s.st_ino)
    except (OSError, ValueError):
        return {}


@lru_cache(4096)
def _meta(f, *_):
    """(A file is read again only once it has changed: the Processing page asks about every song again and again, and reading
    them all takes most of a second. Its long lists are left out, so what is remembered is small.)"""
    with open(f) as h:
        m = json.load(h)
    out = {"stems": m["stems"], "act": dict.fromkeys(m.get("act") or {}, True)}
    if "groove" in m:
        out["groove"] = m["groove"] and {"v": m["groove"].get("v")}
    if "chords" in m:
        out["chords"] = True
    return out


def _newer(a, b):
    try:
        return a.stat().st_mtime_ns >= b.stat().st_mtime_ns
    except OSError:
        return False


def _has(con, table, t):
    return con.execute(f"SELECT 1 FROM {table} WHERE track_id=?", (t,)).fetchone() is not None


def _source(row):
    return (row["policy"] or "source") == "source"


# ------------------------------------------------------------------ the steps, in order: a later one uses an earlier one's

def _stems(con, row):
    from . import stems as SM
    return SM.prepare_track(con, row) or NOTHING


def _old_groove(m):
    from .mix.groove import VERSION
    return "groove" not in m or ((m["groove"] or {}).get("v") or 1) < VERSION if "drums" in m["stems"] else False


def _groove(con, row):
    from .mix.groove import make_groove
    return make_groove(row["id"])["groove"] or NOTHING


def _chords(con, row):
    from . import stems as SM
    return SM.make_chords(row["id"]) or NOTHING


def _tops(con, row):
    from . import stems as SM
    return SM.make_tops(row["id"]) or NOTHING


def _pitch(con, row):
    from .mix.render import contour
    contour(row["id"], "vocals")


def _no_pitch(t, m):
    from .mix.render import CONTOUR_V
    return "vocals" in m["stems"] and not _newer(_dir(t) / f"vocals-f0v{CONTOUR_V}.npy", _dir(t) / "vocals.flac")


def _can_sections():
    return find_spec("allin1") is not None  # (looked up, not loaded: the app asks this for a page, and it takes a gigabyte with it)


def _sections(con, row):
    from . import sections as SEC
    from . import stems as SM
    from .audio import decode
    y = decode(row["path"])
    secs = SEC.analyze(y, SM.filed(row["id"], row["path"], y.shape[1]), name=f"t{row['id']}")
    own = connect()
    try:
        SEC.save(own, row["id"], secs)
    finally:
        own.close()


def _styles(con, row):
    from .styles import tag_mined
    tag_mined(con, row)


def _drums(con, row):
    from .percussion import process_track
    process_track(con, row, verbose=False)


def _mixtape(con, row):
    from .mixtape import pictures
    from .mixtape.features import ask_again, features
    got, bad = features([row["id"]], con=con)
    if bad:
        print(f"    not for the Mixtape: {bad[row['id']]}", flush=True)
        return NOTHING
    ask_again(row)                                     # (which beat is beat 1, by a second listener)
    pictures.peaks(row["id"], row["path"])
    if got[row["id"]].get("prepared"):
        pictures.part_peaks(row["id"], row["path"])


def _no_mixtape(con, row):
    from .mixtape.features import DIR, cached
    d = cached(row["id"], row["path"])
    at = C.DATA_DIR / DIR / "peaks"
    return d is None or "ones" not in d and len(d["downs"]) > 16 or not (at / f"{row['id']}.npz").is_file() or bool(d["prepared"]) and not (at / f"{row['id']}-parts.npz").is_file()


def _clean(con, row):
    from .mix.vclean import vclean_make
    vclean_make(row["id"], asked=True)


def _unclean(t, m):
    from .mix.vclean import vclean_ready
    return "vocals" in m["stems"] and not vclean_ready(t)


yes = lambda: True  # noqa: E731
STEPS = (
    Step("stems", "stems", yes, lambda con, r, m: not m, _stems),
    Step("groove", "groove", yes, lambda con, r, m: bool(m) and _old_groove(m), _groove),
    Step("chords", "chords", lambda: find_spec("madmom") is not None, lambda con, r, m: bool(m) and "other" in m["stems"] and "chords" not in m, _chords),
    Step("tops", "hats and cymbals", yes, lambda con, r, m: bool(m) and "drums" in m["stems"] and not ("tops" in m.get("act", {}) and (_dir(r["id"]) / "tops.flac").is_file()), _tops),
    Step("pitch", "the vocals' pitch", yes, lambda con, r, m: bool(m) and _no_pitch(r["id"], m), _pitch),
    Step("sections", "sections", _can_sections, lambda con, r, m: not _has(con, "sections", r["id"]), _sections),
    Step("styles", "styles", yes, lambda con, r, m: not _has(con, "styles", r["id"]), _styles),
    Step("drums", "drum hits", yes, lambda con, r, m: _source(r) and not r["drums_done"], _drums),
    Step("mixtape", "tempo, key and waveform for the Mixtape", yes, lambda con, r, m: _no_mixtape(con, r), _mixtape))
# (the slowest by far, and nothing waits for it: after everything else, for every song)
CLEAN = Step("clean", "cleaned vocals", lambda: not os.environ.get("DIGITALCRATE_NO_VCLEAN"), lambda con, r, m: bool(m) and _unclean(r["id"], m), _clean)


def _row(con, t):
    return con.execute("SELECT * FROM tracks WHERE id=?", (int(t),)).fetchone()


def lacking(con, row, steps=None, looked=None):
    """The steps (of these; None: of all) this song lacks something of. looked: {(track, step)}, when they are known."""
    t, m = row["id"], meta(row["id"])
    if looked is None:
        looked = _looked(con)
    return [s for s in steps or (*STEPS, CLEAN) if (t, s.name) not in looked and s.can() and s.lacks(con, row, m)]


def _looked(con):
    return {(r[0], r[1]) for r in con.execute("SELECT track_id, step FROM song_steps")}


# ------------------------------------------------------------------ doing it

def finish(con, row, steps=None):
    """Make what this song lacks of these steps (None: all but the slow cleaning). -> how many were made"""
    from . import percussion
    made = 0
    _share()
    for s in steps or STEPS:
        row = _row(con, row["id"])          # (as the steps before left it)
        if not lacking(con, row, (s,)):
            continue
        t0 = time.time()
        try:
            got = s.make(con, row)
        except Exception as e:              # (one step's trouble must not cost the song the others, or the batch its other songs)
            con.rollback()
            print(f"    {s.say}: failed: {(str(e).strip().splitlines() or [type(e).__name__])[0][:140]}", flush=True)
            continue
        if got is NOTHING:
            con.execute("INSERT OR IGNORE INTO song_steps VALUES (?,?)", (row["id"], s.name))
            con.commit()
        else:
            made += 1
            print(f"    {s.say} ({time.time() - t0:.0f} s)", flush=True)
    percussion.AGAIN.clear()
    return made


def _share():
    """From here on the drums of a song are split once for its Tops and its drum hits."""
    from . import percussion
    if percussion.AGAIN is None:
        percussion.AGAIN = {}


def _free():
    """Let go of the models mining loaded: the cleaning runs in a process of its own, and waits while memory is low."""
    import gc
    import sys
    m, p = sys.modules.get(f"{__package__}.models"), sys.modules.get(f"{__package__}.percussion")
    if m:
        m._demucs = m._clap = None
        m._rof.clear()
        m._sep.clear()
    if p:
        p._sep = None
    gc.collect()
    if m and m.DEVICE == "mps":
        m.torch.mps.empty_cache()


def end(ids, build=True):
    """The rest of an import: what is done over the library, the browser page, and the vocals' cleaning."""
    from tqdm import tqdm
    from .memguard import yield_if_paused
    print("notes and tuning…", flush=True)
    _try("notes", lambda: __import__(f"{__package__}.notes", fromlist=["run"]).run(quiet=True))
    print("WORDS: transcribing new vocal samples…", flush=True)
    _try("words", lambda: __import__(f"{__package__}.lyrics", fromlist=["run"]).run())
    if build:
        _page()
    con = connect()
    todo = [r for r in (_row(con, t) for t in ids) if r is not None and lacking(con, r, (CLEAN,))]
    if todo:
        _free()
        print(f"cleaning the vocals of {len(todo)} songs for the Vocal Chopper; everything else is ready", flush=True)
        for r in tqdm(todo, desc="vocals"):
            yield_if_paused()
            tqdm.write(f"NOW {r['artist']} - {r['title']}")
            finish(con, r, (CLEAN,))
    con.close()


def _page():
    print("BUILDING the browser page…", flush=True)
    from .build import build as page
    page()
    print("BUILD DONE", flush=True)


def _try(what, go):
    try:
        go()
    except Exception as e:                  # (an optional model missing, or no way to fetch it now)
        print(f"    {what}: failed: {str(e)[:140]}", flush=True)


def imported(con):
    """The ids of the songs already imported: mined, or prepared for Mashup. Never a reference-only artist's."""
    kept = {int(f.parent.name[1:]) for f in (C.DATA_DIR / "stems").glob("t*/meta.json")}
    return [r["id"] for r in con.execute("SELECT id, status FROM tracks WHERE COALESCE(policy,'source') != 'reference' "
                                         "AND status NOT IN ('duplicate','skipped') ORDER BY artist, album, path")
            if r["status"] == "done" or r["id"] in kept]


def behind(con):
    looked, out = _looked(con), []
    yours = {r[0] for r in con.execute("SELECT DISTINCT s.track_id FROM favorites f JOIN samples s ON s.path = f.path")}
    for t in sorted(imported(con), key=lambda t: t not in yours):
        r = _row(con, t)
        names = (["samples"] if r["status"] != "done" else []) + [s.name for s in lacking(con, r, looked=looked)]
        if names:
            out.append((r, names))
    return out


# What a minute of music takes: seconds of work, and MB kept. The sizes are those of a real library. The seconds of samples, drums and the
# Mixtape were measured on four-minute songs (an M4 with 16 GB, in use meanwhile); the rest are estimates, the cleaning's from an M4 Pro
# (a figure is no reason to load a model: whether sections can be made is only looked up, here)
made = lambda s: find_spec("allin1") is not None if s.name == "sections" else s.can()  # noqa: E731
COST = dict(samples=(25, 8.5), stems=(22, 14.7), groove=(1, 0), chords=(1, 0), tops=(5, 4.2), pitch=(3, 0), sections=(10, 0), styles=(1, 0),
            drums=(3, 1.1), mixtape=(5, 0.1), clean=(90, 4.3))
ROFORMER = 40          # seconds more, where the vocals are separated by it and not by demucs
KEEPING = 2            # seconds to keep the stems the mining has just separated
OF_STEMS = ("groove", "chords", "tops", "pitch", "clean")     # (made of a song's stems: a song without them lacks these as well)
TYPICAL = 4.0          # minutes: a song nothing is known of yet
FULL_GB = 5            # so much of the disk is left free


def cost(songs, vocals="roformer"):
    """songs: [(its seconds or None, the names of what it lacks)] -> dict(songs, secs: until every tool can use them, clean: the seconds after
    that to clean their vocals, gb). vocals: the engine that separates them (a mining run's is the quicker demucs)"""
    secs = clean = mb = 0.0
    after = {s.name for s in (*STEPS, CLEAN) if s.name in OF_STEMS and made(s)}
    for dur, names in songs:
        names = {*names, *after} if "stems" in names else names
        m = dur / 60 if dur else TYPICAL
        secs += m * sum(COST[n][0] for n in names if n != "clean")
        if "samples" in names:           # (its stems are those the mining separates)
            secs += m * ((ROFORMER if vocals == "roformer" else 0) - (COST["stems"][0] - KEEPING) * ("stems" in names))
        clean += m * COST["clean"][0] * ("clean" in names)
        mb += m * sum(COST[n][1] for n in names)
    return dict(songs=len(songs), secs=round(secs), clean=round(clean), gb=round(mb / 1000, 2))


def both(durations, vocals="roformer"):
    """What songs not imported yet cost, by what is made of them: every tool, or samples only."""
    every = ["samples", *(s.name for s in (*STEPS, CLEAN) if made(s))]
    return {k: cost([(d, names) for d in durations], vocals) for k, names in (("all", every), ("samples", ["samples"]))}


def free_gb():
    import shutil
    return round(shutil.disk_usage(C.DATA_DIR if C.DATA_DIR.exists() else C.LIB_ROOT.parent).free / 1e9, 1)


SOME = (10, 50)        # how many songs can be brought up to date at a time, or all of them


def offers(left):
    """left: behind(). -> [dict(n, all, ...cost)]: so many songs, from the first of them"""
    songs = [(r["duration"], names) for r, names in left]
    return [dict(cost(songs[:n]), n=n, all=n == len(songs)) for n in (*(n for n in SOME if n < len(songs)), len(songs)) if n]


def said(c):
    """A cost in words."""
    t = lambda s: f"{max(1, round(s / 60))} min" if s < 5400 else f"{s / 3600:.0f} hours" if s < 48 * 3600 else f"{s / 86400:.0f} days"
    return f"about {t(c['secs'] + c['clean'])} and {c['gb']:.1f} GB"


def room(gb):
    """Refuses what the disk has no room for."""
    if gb + FULL_GB > free_gb():
        raise ValueError(f"that needs about {gb:.0f} GB and {free_gb():.0f} GB are free: take fewer songs")


def run(ids=None, vocals="roformer", separate="always", build=True, limit=None, everything=True):
    """Bring these songs all the way, from wherever they are. everything=False: only the samples of those that have none yet. -> the ids"""
    from tqdm import tqdm
    from .memguard import yield_if_paused
    from .process import run as mine
    con = connect()
    ids = [r["id"] for r, _ in behind(con)][:limit] if ids is None else [int(t) for t in ids][:limit]
    if not ids:
        print("every song is ready for every tool", flush=True)
        return ids
    state = {t: r["status"] for t in ids if (r := _row(con, t)) is not None}
    new, had = [t for t in state if state[t] != "done"], [t for t in state if state[t] == "done"]
    if not everything:
        if new:
            mine(f"id IN ({','.join(map(str, new))})", (), separate, None, True, vocals=vocals)
        else:
            print("their samples are cut already", flush=True)
        if build and new:
            _page()
        return ids
    if new:
        _share()                            # (mining makes the Tops)
        mine(f"id IN ({','.join(map(str, new))})", (), separate, None, True, vocals=vocals, mashup=True, after=finish)
    had = [r for r in (_row(con, t) for t in had) if lacking(con, r, STEPS)]
    for r in tqdm(had, desc="songs", disable=not had):
        yield_if_paused()
        tqdm.write(f"NOW {r['artist']} - {r['title']}")
        finish(con, r)
    con.close()
    end(ids, build)
    return ids
