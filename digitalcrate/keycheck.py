"""Key check: samples filed in a key their song isn't playing.

    digitalcrate keycheck              a dry run: prints what would change; changes no key
    digitalcrate keycheck --apply      makes those changes (--from FILE: the ones a dry run's --out wrote)
    digitalcrate keycheck --undo       puts all of them back

A sample's key was read from its own 12-note chroma, in which every note's overtones count too: a fifth above it, a third
above that. Many samples came out a fifth too high. What the song plays around the sample says it better: the chords from
16 s before it to 16 s after (pads.chords, about a second a song, kept in _data/songchords), and the key they belong to.

Two opinions must agree: the chords lean to one key, and clearly more of the notes the sample itself plays (transcribed) are
in it than in the key on file. Where its notes fit both keys, nothing says the one on file is wrong for it, and it stays (by
ear, new keys for those won no more often than they lost). A key and its relative minor have the same notes: never changed.
Nor are edits, drums, a sample a saved sketch, mashup, layer or beat uses (it is moved from the key on file, so it would
sound different), or file names (Live sets point at them). Every change is noted in the key_check table, which --undo reads.
"""
import bisect
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np

from . import config as C
from .audio import PITCHES, camelot, pc_of

AROUND = 16.0      # seconds of the song either side of the sample that vote
MIN_SECS = 8.0     # less chord time than this in there: no opinion
COVER, CLEAR = 0.6, 0.08   # how well the chords must sit in the key, and by how much better than in the next, to be sure
LEAN = 0.5, 0.03           # ... and to lean to it
FOR = 0.05                 # how much more of the sample's own notes must be in the new key than in the old
DIR = "songchords"


def song_file(path):
    p = Path(path)
    return p if p.is_absolute() else C.MUSIC_ROOT / p


def song_chords(tid, path, y=None):
    """[[start, end, name], ...] of a song (y: its audio, when it is loaded already), worked out once and kept. None when
    its file can't be read."""
    f, src = C.DATA_DIR / DIR / f"{tid}.json", song_file(path)
    try:
        mt = src.stat().st_mtime
    except OSError:
        return None
    try:
        d = json.loads(f.read_text())
        if d["mtime"] == mt:
            return d["chords"]
    except (OSError, ValueError, KeyError):
        pass
    from .audio import decode
    from .pads import chords
    try:
        got = [list(c) for c in chords(decode(src) if y is None else y)]
    except Exception as e:
        print(f"  could not read {src.name}: {e}", flush=True)
        return None
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".part")
    tmp.write_text(json.dumps(dict(mtime=mt, chords=got)))
    tmp.replace(f)
    return got


def heard(chs, a, b, around=AROUND):
    """The key the song's chords are in around a..b seconds. -> dict(major: the major key's pitch class (its relative
    minor has the same notes), minor: whether the minor's own chord is played clearly more than the major's, cover,
    clear, sure), or None when there are too few chords, or they lean to no one key."""
    from .songkeys import _WEIGHT, parse
    lo, hi = a - around, b + around
    got = [(parse(n), min(e, hi) - max(s, lo)) for s, e, n in chs[max(0, bisect.bisect_left(chs, lo, key=lambda c: c[0]) - 1):] if s < hi and e > lo]
    got = [(c, w) for c, w in got if c and w > 0]
    secs = sum(w for _, w in got)
    if secs < min(MIN_SECS, b - a + around):
        return None
    cover = np.array([sum(w * _WEIGHT.get(((c[0] - k) % 12, c[1]), 0.0) for c, w in got) / secs for k in range(12)])
    k, nxt = np.argsort(-cover)[:2]
    clear = cover[k] - cover[nxt]
    if cover[k] < LEAN[0] or clear < LEAN[1]:
        return None
    major, minor = (sum(w for c, w in got if c == t) for t in ((int(k), False), ((int(k) + 9) % 12, True)))
    return dict(major=int(k), minor=bool(minor > 1.25 * major), cover=float(cover[k]), clear=float(clear),
                sure=bool(cover[k] >= COVER and clear >= CLEAR))


def major_of(pc, scale):
    """The major key with the same notes."""
    return (pc + (3 if scale == "minor" else 0)) % 12


def named(h, song):
    """heard()'s key by name -> (pitch class, scale). Its major and relative minor have the same notes: the song's own key
    (pc, scale), when it is one of the two, says which."""
    if song and major_of(*song) == h["major"]:
        return song[0] % 12, song[1]
    return ((h["major"] + 9) % 12, "minor") if h["minor"] else (h["major"], "major")


def mined(chs, a, b, song):
    """The key to file a new sample under: what the song plays around a..b seconds, else the song's own key.
    -> (pitch class, scale, "chords" or "track")"""
    h = heard(chs, a, b) if chs else None
    return (*named(h, song), "chords") if h and h["sure"] else (*song, "track")


def backs(path, old, new):
    """How much more of the sample's own notes are in the major key `new` than in `old` (-1..1), None when it has none to
    speak of. The notes are transcribed (midi.py keeps them): a transcription names what is played, not its overtones."""
    from .midi import transcribe
    try:
        notes = transcribe(path)["notes"]
    except Exception:
        return None
    w = np.zeros(12)
    for a, b, pitch, vel in notes:
        w[pitch % 12] += (b - a) * (0.5 + vel / 254)
    if w.sum() < 1:
        return None
    share = lambda k: w[[(k + i) % 12 for i in (0, 2, 4, 5, 7, 9, 11)]].sum() / w.sum()
    return float(share(new) - share(old))


# ------------------------------------------------------------------ what would change

def _wavs(x, out):
    """Every sample path inside a piece of saved JSON."""
    if isinstance(x, dict):
        for k, v in x.items():
            _wavs(k, out), _wavs(v, out)
    elif isinstance(x, list):
        for v in x:
            _wavs(v, out)
    elif isinstance(x, str) and x.endswith(".wav"):
        out.add(x)
    return out


def used(con):
    """The samples saved sketches, mashups, layers and beats hold: they are moved from their key on file."""
    from .recat import IN_JSON
    out = set()
    for table, col in IN_JSON:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone():
            continue
        for (v,) in con.execute(f"SELECT {col} FROM {table}"):
            try:
                _wavs(json.loads(v), out)
            except (TypeError, ValueError):
                continue
    return out


def scan(con, read=True, progress=True, listen=backs):
    """Every sample whose key should change. read: work out the chords of songs that have none yet. listen: the second
    opinion (backs). -> (changes, counts of the rest by reason)"""
    songs = {r["id"]: r for r in con.execute("SELECT id, path, artist, title, key, scale FROM tracks")}
    rows = {}
    for r in con.execute("SELECT id, track_id, path, category, start, dur, key, scale, camelot, key_from, parent_id FROM samples "
                         "WHERE key_from != 'none' AND category != 'Percussion' ORDER BY track_id, start"):
        rows.setdefault(r["track_id"], []).append(r)
    keep, out, rest, t0 = used(con), [], Counter(), time.time()
    for n, (tid, rs) in enumerate(rows.items()):
        if progress and n and n % 100 == 0:
            print(f"  {n}/{len(rows)} songs, {len(out)} keys to change ({time.time() - t0:.0f} s)", flush=True)
        song = songs.get(tid)
        f = C.DATA_DIR / DIR / f"{tid}.json"
        chs = song_chords(tid, song["path"]) if song and (read or f.exists()) else None
        for r in rs:
            if r["parent_id"]:
                rest["your edits"] += 1
                continue
            if chs is None:
                rest["song not read"] += 1
                continue
            h = heard(chs, r["start"] or 0.0, (r["start"] or 0.0) + (r["dur"] or 0.0))
            if h is None:
                rest["no clear key in the chords"] += 1
            elif h["major"] == major_of(pc_of(r["key"]), r["scale"]):
                rest["right already"] += 1
            elif r["path"] in keep:
                rest["used in a saved sketch, mix, layer or beat"] += 1
            else:
                pc, scale = named(h, (pc_of(song["key"]), song["scale"]) if song["key"] else None)
                out.append(dict(id=r["id"], path=r["path"], category=r["category"], artist=song["artist"], title=song["title"],
                                key=r["key"], scale=r["scale"], camelot=r["camelot"], key_from=r["key_from"],
                                to_key=PITCHES[pc], to_scale=scale, cover=round(h["cover"], 2), clear=round(h["clear"], 2),
                                sure=h["sure"]))
    keep, t0 = [], time.time()
    for n, c in enumerate(out):
        if progress and n and n % 500 == 0:
            print(f"  second opinion: {n}/{len(out)} ({time.time() - t0:.0f} s)", flush=True)
        d = listen(c["path"], major_of(pc_of(c["key"]), c["scale"]), major_of(pc_of(c["to_key"]), c["to_scale"]))
        if d is not None and d >= FOR:
            keep.append(dict(c, notes=round(d, 2)))
        else:
            rest["too few notes of its own to tell" if d is None else "its own notes back the key on file" if d <= -FOR else
                 "its own notes fit both keys"] += 1
    return keep, rest


def _name(key, scale):
    return f"{key}{'m' if scale == 'minor' else ''}"


STEPS = {7: "a fifth too high", 5: "a fifth too low", 2: "a whole step too high", 10: "a whole step too low",
         1: "a semitone too high", 11: "a semitone too low"}


def report(changes, rest, examples=20):
    off = Counter(STEPS.get((major_of(pc_of(c["key"]), c["scale"]) - major_of(pc_of(c["to_key"]), c["to_scale"])) % 12, "further off")
                  for c in changes)
    L = ["Key check", "", f"{len(changes)} samples of {len({(c['artist'], c['title']) for c in changes})} songs are filed in "
         "another key than their song's chords are in"]
    L += [f"    {w}: {n}" for w, n in off.most_common()]
    L += ["  by category:"] + [f"    {w}: {n}" for w, n in Counter(c["category"] for c in changes).most_common()]
    L += ["  for example:"] + [f"    {c['artist']} - {c['title']} ({c['id']}): {_name(c['key'], c['scale'])} -> "
                               f"{_name(c['to_key'], c['to_scale'])}" for c in changes[::max(1, len(changes) // examples)][:examples]]
    if rest:
        L += ["", "Left as they are:"] + [f"    {w}: {n}" for w, n in rest.most_common()]
    return "\n".join(L)


# ------------------------------------------------------------------ apply and undo

def _db():
    from .recat import _db
    con = _db()
    con.execute("CREATE TABLE IF NOT EXISTS key_check (id TEXT PRIMARY KEY, key TEXT, scale TEXT, camelot TEXT, key_from TEXT, "
                "to_key TEXT, to_scale TEXT, ts REAL)")
    con.commit()
    return con


def apply(changes):
    """Make them all at once, each noted first. One whose key isn't what the dry run saw is skipped, and so is one saved work
    uses (looked up here too: the list may be an old one, or another copy's). A second run keeps the first note, so undo
    goes back to the key from before any check."""
    con, done, now = _db(), Counter(), time.time()
    keep = used(con)
    with con:
        for c in changes:
            r = con.execute("SELECT path, key, scale, camelot, key_from FROM samples WHERE id=?", (c["id"],)).fetchone()
            if r is not None and r["path"] in keep:
                done["in use"] += 1
                continue
            if r is None or (r["key"], r["scale"]) != (c["key"], c["scale"]):
                done["skipped"] += 1
                continue
            con.execute("INSERT INTO key_check VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET to_key=excluded.to_key, "
                        "to_scale=excluded.to_scale, ts=excluded.ts",
                        (c["id"], r["key"], r["scale"], r["camelot"], r["key_from"], c["to_key"], c["to_scale"], now))
            con.execute("UPDATE samples SET key=?, scale=?, camelot=?, key_from='chords' WHERE id=?",
                        (c["to_key"], c["to_scale"], camelot(pc_of(c["to_key"]), c["to_scale"]), c["id"]))
            done["changed"] += 1
    con.close()
    return done


def undo():
    """Every key back as it was. One changed again since (another key than the check gave it) is left as it is."""
    con, done = _db(), Counter()
    with con:
        for r in con.execute("SELECT * FROM key_check").fetchall():
            n = con.execute("UPDATE samples SET key=?, scale=?, camelot=?, key_from=? WHERE id=? AND key=? AND scale=?",
                            (r["key"], r["scale"], r["camelot"], r["key_from"], r["id"], r["to_key"], r["to_scale"])).rowcount
            done["undone" if n else "kept"] += 1
        con.execute("DELETE FROM key_check")
    con.close()
    return done


def main(apply_=False, undo_=False, out=None, from_=None):
    from .filecheck import AFTER, _busy, _ro
    if apply_ or undo_:
        b = _busy()
        if b:
            raise SystemExit(f"{b} is running; try again when it's done")
    if undo_:
        r = undo()
        print(f"TASK DONE {r['undone']} keys put back, {r['kept']} left as you have them\n{AFTER}", flush=True)
        return r
    print("TASK checking samples' keys against their songs' chords", flush=True)
    if from_:
        changes, rest = json.loads(Path(from_).read_text()), Counter()
    else:
        con = _ro()
        changes, rest = scan(con)
        con.close()
    print(report(changes, rest))
    if out:
        Path(out).write_text(json.dumps(changes, indent=1, ensure_ascii=False))
        print(f"(everything: {out})")
    if not apply_:
        print("TASK DONE dry run: no key was changed (--apply makes the changes)", flush=True)
        return changes
    from .backup import backup
    if changes and backup() is None:
        raise SystemExit("no backup could be made, so nothing was changed")
    r = apply(changes)
    print(f"TASK DONE {r['changed']} keys changed, {r['in use']} left because saved work uses them, {r['skipped']} skipped. `digitalcrate keycheck --undo` puts them back.\n{AFTER}",
          flush=True)
    return r
