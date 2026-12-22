"""Filing check: songs in the wrong genre family, and instruments filed as voices.

    digitalcrate filecheck              a dry run: prints what would change, and why; writes nothing
    digitalcrate filecheck --apply      makes those changes
    digitalcrate filecheck --undo       puts all of them back

Two parts, each moving only what is clear:

  Genres. A song's family is worked out when the library is built (genre.py), never stored. A song with no usable tag, by
  an artist with none, depends on the styles heard in its audio, and a song mined after the last `digitalcrate styles` has
  none. The check tags those songs (about 0.2 s each) and lists every song whose family differs from the page's.

  Voices. A song with no drums is mined whole, without separation, so only CLAP says whether a clip is a voice, and it
  takes solo instruments for singers. The check asks it the fuller question mining now asks (process.voice_scores) and
  moves clips that are clearly an instrument, unless words were heard in them.

It never touches a sample you moved (overrides, moved) or edited, nor an artist in the config's [genres]. Moves are made
as the browser's category menu makes them (recat.recategorise), so favorites, collections, sketches, saved mashups and
beats follow. Every change is noted in the file_check table, which is what --undo reads.

What is only likely is listed to look at, not changed: tags that disagree with how the artist's songs sound, voices in
instrument folders, and instruments in the vocal stems of separated songs. docs/plans/file-check.md has the measurements.
"""
import json
import re
import time
from collections import Counter, defaultdict

import numpy as np

from . import config as C

VOICES = ("Vocals", "Vocal Atmospheres")
LOOK_VOICE = 1.0     # voice_scores above this in an instrument folder: listed as perhaps a voice
LOOK_BLEED = -3.0    # the clip's own score below this in a separated song's Vocals: listed as perhaps an instrument
TAG_SONGS, TAG_SHARE = 5, 0.8   # an artist's songs that sound like another family than their tags say, to be listed
# what Whisper writes over music with no words: subtitle credits, not lyrics
CREDITS = re.compile(r"субтитр|продолжение следует|視\s*聴|字\s*幕|suscríbete|sous\s*-?\s*titrage|amara\.org|"
                     r"^\W*(thank you|amen|gracias|amém)\W*$", re.I)


def _ro():
    """The library database, read-only (a dry run writes nothing)."""
    from .drumcheck import _ro
    return _ro()


def _has(con, t):
    return con.execute("SELECT 1 FROM sqlite_master WHERE name=?", (t,)).fetchone() is not None


def sung(text):
    """Were words heard? (Whisper's subtitle credits don't count.)"""
    return bool((text or "").strip()) and not CREDITS.search(text)


# ------------------------------------------------------------------ genres

def shown():
    """{track id: family} as the page last built shows them ({} when there is no page, or it reads differently)."""
    from .genre import ORDER
    try:
        s = (C.LIB_ROOT / "Browser.html").read_text(errors="ignore")
        a = s.index('<script id="data" type="application/json">') + len('<script id="data" type="application/json">')
        rows = json.loads(s[a:s.index("</script>", a)].replace("<\\/", "</"))["samples"]
        got = {r[21]: r[20] for r in rows}  # (browser.py's row: 20 the family, 21 the song)
        return got if got and set(got.values()) <= set(ORDER) else {}
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return {}


def scan_genres(con, listen=None, progress=True):
    """(songs whose family changes, {track id: analyse()'s result} for songs with no styles yet, artists whose tags
    disagree with their sound). listen(path, duration): styles.analyse, or a stand-in."""
    from . import styles as ST
    from .genre import _norm, artist_consensus, family, from_tag, overrides
    songs = con.execute("""SELECT id, path, artist, title, genre, duration FROM tracks WHERE status != 'duplicate' AND id IN
                           (SELECT track_id FROM samples WHERE path NOT LIKE '\\_Reference/%' ESCAPE '\\') ORDER BY id""").fetchall()
    tagged = {r[0] for r in con.execute("SELECT track_id FROM styles")} if _has(con, "styles") else set()
    new = {}
    todo = [r for r in songs if r["id"] not in tagged]
    if todo and listen is None and not ST.MODEL.exists():
        print(f"{len(todo)} songs have no styles yet and the styles model isn't here: run `digitalcrate styles` first")
        todo = []
    for k, r in enumerate(todo, 1):
        if progress and k % 50 == 0:
            print(f"filecheck: {k}/{len(todo)}", flush=True)
        try:
            new[r["id"]] = (listen or ST.analyse)(r["path"], r["duration"])
        except Exception as e:
            print(f"  {r['path']}: {str(e)[:80]}")
    artist = {r["id"]: r["artist"] for r in songs}
    sty = ST.families(con, {t: (ST.tops(res[0]), artist[t]) for t, res in new.items() if res is not None})
    ov, cons, was = overrides(), artist_consensus(), shown()
    out = []
    for r in songs:
        a, tag = _norm(r["artist"]), from_tag(r["genre"])
        fam = family(r["artist"], r["genre"], ov, cons, r["id"], sty) or "Other"
        why = ("your [genres]" if a in ov else "its tag" if tag not in (None, "Other") else "the artist's tags" if a in cons
               else "how the artist sounds" if r["id"] in sty else "nothing to go on")
        if a not in ov and was.get(r["id"]) and was[r["id"]] != fam:
            out.append(dict(track=r["id"], artist=r["artist"] or "", title=r["title"] or "", now=was[r["id"]], to=fam,
                            why=why))
    return out, new, tags_to_look_at(con, ov)


def tags_to_look_at(con, ov):
    """[{artist, tags, sounds, songs, of}]: artists whose tags name one family while at least TAG_SHARE of their songs
    (and TAG_SONGS) sound like another. Which is right takes an ear."""
    from .genre import _norm, from_tag
    from .styles import family_of
    if not _has(con, "styles"):
        return []
    tags, heard, name = defaultdict(Counter), defaultdict(Counter), {}
    for r in con.execute("SELECT t.artist, t.genre, s.top FROM tracks t JOIN styles s ON s.track_id=t.id"):
        a, f, h = _norm(r["artist"]), from_tag(r["genre"]), family_of(json.loads(r["top"] or "[]"))
        if a and a not in ov and a not in ("various artists", "various", "unknown artist") and f and f != "Other" and h:
            tags[a][f] += 1
            heard[a][h] += 1
            name[a] = r["artist"]
    out = []
    for a in tags:
        (f, _), (h, n), of = tags[a].most_common(1)[0], heard[a].most_common(1)[0], sum(heard[a].values())
        if f != h and n >= TAG_SONGS and n >= TAG_SHARE * of:
            out.append(dict(artist=name[a], tags=f, sounds=h, songs=n, of=of))
    return sorted(out, key=lambda x: -x["songs"])


# ------------------------------------------------------------------ voices

def scan_voices(con, clap=None):
    """(moves, perhaps voices, perhaps instruments): the clips to move out of Vocals, and two lists to look at."""
    from .process import VOICE_MIN, VOICE_SONG, voice_scores
    from .recat import new_path
    rows = con.execute("""SELECT s.id, s.track_id, s.path, s.category, s.subtype, s.kind, s.bars, s.instrument, s.type_probs,
                          s.clap, t.artist, t.title, t.separated FROM samples s JOIN tracks t ON t.id=s.track_id
                          WHERE s.parent_id IS NULL AND s.category != 'Percussion' AND s.clap IS NOT NULL""").fetchall()
    if not rows:
        return [], [], []
    words = dict(con.execute("SELECT sample_id, text FROM words").fetchall()) if _has(con, "words") else {}
    yours = {r[0] for r in con.execute("SELECT sample_id FROM overrides")} if _has(con, "overrides") else set()
    if _has(con, "moved"):
        gone = {p for r in con.execute("SELECT old, new FROM moved") for p in r}
        yours |= {r["id"] for r in rows if r["path"] in gone}
    own = voice_scores(np.stack([np.frombuffer(r["clap"], np.float16) for r in rows]), clap, weight=0)
    song = defaultdict(list)
    for r, m in zip(rows, own):
        song[r["track_id"]].append(m)
    song = {t: float(np.mean(v)) for t, v in song.items()}
    moves, voices, bleed = [], [], []
    for r, m in zip(rows, own):
        if r["id"] in yours:
            continue
        score = float(m) + VOICE_SONG * song[r["track_id"]]
        d = dict(id=r["id"], path=r["path"], category=r["category"], subtype=r["subtype"], artist=r["artist"] or "",
                 title=r["title"] or "", score=round(score, 1))
        if r["category"] == "Vocals" and not sung(words.get(r["id"])):
            if r["separated"] and m < LOOK_BLEED:
                bleed.append(dict(d, score=round(float(m), 1)))
            elif not r["separated"] and score < VOICE_MIN:
                if str(new_path(r, r["category"], r["subtype"])) != r["path"]:
                    continue  # (not named as the app names it: undo couldn't give it its name back)
                to = _where(r)
                if to:
                    moves.append(dict(d, to_category=to[0], to_subtype=to[1], to_instrument=to[2]))
        elif r["category"] not in VOICES and not r["separated"] and score > LOOK_VOICE:
            voices.append(d)
    return (sorted(moves, key=lambda x: x["score"]), sorted(voices, key=lambda x: -x["score"]),
            sorted(bleed, key=lambda x: x["score"]))


def _where(r):
    """(category, subtype, instrument) for a clip that is no voice, as mining files it: the likeliest instrument, and
    for a held sound the pad check on its audio. None when the file can't be read."""
    from .process import INST_CATEGORY, KIND_SUBTYPE, UNVOICED, instrument_of
    inst = instrument_of(json.loads(r["type_probs"] or "{}"), UNVOICED)
    cat, sub = INST_CATEGORY[inst], KIND_SUBTYPE[r["kind"]]
    if not (C.LIB_ROOT / r["path"]).exists():
        return None
    if cat == "Pads & Atmospheres":
        try:
            import soundfile as sf
            from . import pads
            y, sr = sf.read(str(C.LIB_ROOT / r["path"]), dtype="float32", always_2d=True)
            cat, sub = pads.where(dict(subtype=sub, instrument=inst, kind=r["kind"]), pads.analyze(y.T, sr))
        except Exception as e:
            print(f"  {r['path']}: {str(e)[:80]}")
            return None
    return cat, sub, inst


# ------------------------------------------------------------------ report

def report(genres, new, tags, moves, voices, bleed, examples=20):
    pick = lambda xs: xs[::max(1, len(xs) // examples)][:examples]
    who = lambda r: f"{r['artist']} - {r['title']}"
    L = ["Filing check", "", f"Genres: {len(genres)} songs change family"
         + (f"; {len(new)} mined songs had no styles yet" if new else "")]
    for (a, b), n in Counter((g["now"], g["to"]) for g in genres).most_common():
        L.append(f"    {a} -> {b}: {n}")
    L += [f"      {who(g)}: {g['now']} -> {g['to']} ({g['why']})" for g in pick(genres)]
    L += ["", f"Voices: {len(moves)} clips filed as Vocals are an instrument"]
    for b, n in Counter(m["to_category"] for m in moves).most_common():
        L.append(f"    Vocals -> {b}: {n}")
    L += [f"      {who(m)} ({m['id']}): -> {m['to_category']} / {m['to_subtype']}" for m in pick(moves)]
    L += ["", "To look at yourself (not changed; --out writes the whole lists):"]
    L.append(f"  {len(tags)} artists whose tags and sound disagree. If the sound is right, add a line under [genres]:")
    L += [f'      "{t["artist"]}" = "{t["sounds"]}"   (tagged {t["tags"]}; {t["songs"]} of {t["of"]} songs)' for t in tags[:examples]]
    L.append(f"  {len(voices)} clips in instrument folders that may be voices:")
    L += [f"      {who(v)} ({v['id']}, {v['category']})" for v in pick(voices)]
    L.append(f"  {len(bleed)} Vocals from separated songs that may be an instrument in the vocal stem:")
    L += [f"      {who(v)} ({v['id']}, {v['subtype']})" for v in pick(bleed)]
    return "\n".join(L)


# ------------------------------------------------------------------ apply and undo

def _db():
    from .recat import _db
    con = _db()
    con.execute("CREATE TABLE IF NOT EXISTS file_check (kind TEXT, id TEXT, data TEXT, ts REAL, PRIMARY KEY (kind, id))")
    con.commit()
    return con


def _note(con, kind, id_, data):
    con.execute("INSERT OR REPLACE INTO file_check VALUES (?,?,?,?)", (kind, str(id_), json.dumps(data), time.time()))


def apply(moves=(), new=None):
    """Move each clip in `moves`, and keep the styles in `new`. Each is noted before it is made, so a run that stops
    midway can be undone. A clip you moved, or anything else changed, since the dry run is skipped."""
    from . import styles as ST
    from .recat import recategorise
    con = _db()
    done = dict(styles=0, moved=0, skipped=0)
    for tid, res in (new or {}).items():
        ST._db(con)
        if con.execute("SELECT 1 FROM styles WHERE track_id=?", (tid,)).fetchone():
            continue
        _note(con, "styles", tid, {})
        ST.save(con, tid, res)
        done["styles"] += 1
    for m in moves:
        s = con.execute("SELECT path, category, subtype, instrument FROM samples WHERE id=?", (m["id"],)).fetchone()
        if not s or s["path"] != m["path"] or not (C.LIB_ROOT / m["path"]).exists() or \
                con.execute("SELECT 1 FROM overrides WHERE sample_id=?", (m["id"],)).fetchone():
            done["skipped"] += 1
            continue
        _note(con, "voice", m["id"], dict(path=s["path"], category=s["category"], subtype=s["subtype"],
                                          instrument=s["instrument"], to=[m["to_category"], m["to_subtype"]]))
        con.commit()
        recategorise(m["id"], m["to_category"], m["to_subtype"])
        con.execute("UPDATE samples SET instrument=? WHERE id=?", (m["to_instrument"], m["id"]))
        con.commit()
        done["moved"] += 1
    return done


def undo():
    """Put back everything apply changed. A clip you moved or deleted since is left as you have it."""
    from .recat import recategorise
    con = _db()
    res = dict(undone=0, styles=0, kept=0)
    for r in con.execute("SELECT * FROM file_check ORDER BY ts DESC, rowid DESC").fetchall():
        d = json.loads(r["data"])
        if r["kind"] == "styles":
            con.execute("DELETE FROM styles WHERE track_id=?", (int(r["id"]),))
            res["styles"] += 1
        else:
            s = con.execute("SELECT path, category, subtype FROM samples WHERE id=?", (r["id"],)).fetchone()
            if s and [s["category"], s["subtype"]] == d["to"]:
                back = recategorise(r["id"], d["category"], d["subtype"])["path"]
                con.execute("UPDATE samples SET instrument=? WHERE id=?", (d["instrument"], r["id"]))
                con.execute("DELETE FROM overrides WHERE sample_id=?", (r["id"],))
                con.execute("DELETE FROM moved WHERE old IN (?,?) AND new=?", (s["path"], back, back))
                res["undone"] += 1
            elif not s or s["path"] != d["path"]:  # (still at its old path: the run stopped before moving it)
                res["kept"] += 1
        con.execute("DELETE FROM file_check WHERE kind=? AND id=?", (r["kind"], r["id"]))
        con.commit()
    return res


def _busy():
    """A job that writes to the library, or None (moving files under one is asking for trouble)."""
    from .serve import activity
    j = next((j for j in activity() if j["running"]), None)
    return j and (j["kind"] if j["kind"] != "terminal" else f"a job in a terminal ({j['target'].strip()[-60:]})")


AFTER = "Close and reopen the app if it is open, then run `digitalcrate build` so the page shows it."


def main(apply_=False, undo_=False, out=None):
    if apply_ or undo_:
        b = _busy()
        if b:
            raise SystemExit(f"{b} is running; try again when it's done")
    if undo_:
        r = undo()
        print(f"TASK DONE {r['undone']} clips put back, {r['styles']} songs' styles taken out, {r['kept']} left as you "
              f"have them\n{AFTER}", flush=True)
        return r
    print("TASK checking how songs and voices are filed", flush=True)
    con = _ro()
    genres, new, tags = scan_genres(con)
    moves, voices, bleed = scan_voices(con)
    con.close()
    print(report(genres, new, tags, moves, voices, bleed))
    if out:
        from pathlib import Path
        Path(out).write_text(json.dumps(dict(genres=genres, moves=moves, tags=tags, voices=voices, instruments=bleed),
                                        indent=1, ensure_ascii=False))
        print(f"(everything: {out})")
    if not apply_:
        print("TASK DONE dry run: nothing was changed (--apply makes the changes)", flush=True)
        return dict(genres=genres, moves=moves)
    r = apply(moves, new)
    print(f"TASK DONE {r['moved']} clips moved, {r['styles']} songs tagged with styles, {r['skipped']} skipped. "
          f"`digitalcrate filecheck --undo` puts it all back.\n{AFTER}", flush=True)
    return r
