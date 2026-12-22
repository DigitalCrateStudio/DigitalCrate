"""Manual recategorisation: move/rename the file, update DB + favourites, and remember the override
so reprocessing never undoes it. Overrides are keyed by sample id, which is a stable hash of
(track, source, start, kind)."""
import json
import os
import shutil
from pathlib import Path

from . import config as C
from .db import connect

SUBTYPES = {
    "Vocals": ["Phrases", "Chops", "Choir & Group", "Spoken"],
    "Vocal Atmospheres": ["Loops", "Free", "One-Shots"],
    "Pads & Atmospheres": ["Loops", "Free", "One-Shots"],
    "Strings & Orchestral": ["Loops", "Free", "One-Shots"],
    "Chords & Keys": ["Loops", "Free", "One-Shots"],
    "Melodies & Leads": ["Loops", "Free", "One-Shots"],
    "Textures & Field": ["Loops", "Free", "One-Shots"],
    "Bass & Sub": ["Loops", "Free", "One-Shots"],
}
from .percussion import SUBTYPES as _PS
SUBTYPES["Percussion"] = _PS


def _db():
    con = connect()
    con.execute("""CREATE TABLE IF NOT EXISTS overrides (sample_id TEXT PRIMARY KEY, category TEXT, subtype TEXT,
                   old_category TEXT, old_subtype TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    return con


def overrides():
    return {r["sample_id"]: (r["category"], r["subtype"]) for r in _db().execute("SELECT * FROM overrides")}


def new_path(row, cat, sub):
    from .process import SUBTYPE_PREFIX
    old = Path(row["path"])
    if old.parts[0] == "Edits":
        return Path("Edits") / cat / old.name
    if cat == "Percussion":
        from .percussion import PREFIX
        base = Path("_Reference") if old.parts[0] == "_Reference" else Path()
        pref = PREFIX[sub] + (f"-Loop{row['bars']}" if row["kind"] == "loop" and row["bars"] else "")
        return base / cat / sub / (pref + "_" + old.name.split("_", 1)[1])
    base = Path("_Reference") if old.parts[0] == "_Reference" else Path()
    pref = SUBTYPE_PREFIX.get((cat, sub), SUBTYPE_PREFIX.get(cat, "Smp"))
    if row["kind"] == "loop" and row["bars"]:
        pref += f"-Loop{row['bars']}"
    return base / cat / sub / (pref + "_" + old.name.split("_", 1)[1])


# what keeps sample paths inside its JSON: sketches, saved mashups, favorite layers (the part, and the key that names what
# it plays), saved beats and the mixer's defaults
IN_JSON = (("sketches", "state"), ("stem_mixes", "state"), ("mash_layers", "part"), ("mash_layers", "key"),
           ("rack_beats", "state"), ("mash_defaults", "data"))


def _swap_in(con, table, col, old_rel, new_rel):
    """One path for another in a table's JSON column, whichever way the JSON spells letters like "é".
    -> [(rowid, the new JSON)]"""
    done = []
    for ascii_ in (True, False):
        a, b = (json.dumps(x, ensure_ascii=ascii_)[1:-1] for x in (old_rel, new_rel))
        for r in con.execute(f"SELECT rowid AS rid, {col} AS v FROM {table} WHERE instr({col}, ?) > 0", (a,)).fetchall():
            con.execute(f"UPDATE OR IGNORE {table} SET {col}=? WHERE rowid=?", (r["v"].replace(a, b), r["rid"]))
            done.append((r["rid"], r["v"].replace(a, b)))
    return done


def move_sample(con, row, cat, sub):
    """Move one sample's file + references. Returns new relative path."""
    old_rel, new_rel = row["path"], str(new_path(row, cat, sub))
    if new_rel != old_rel:
        src, dst = C.LIB_ROOT / old_rel, C.LIB_ROOT / new_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.exists():
            shutil.move(str(src), str(dst))
        # favourites: DB row + hardlink folder
        has = lambda t: con.execute("SELECT 1 FROM sqlite_master WHERE name=?", (t,)).fetchone()
        if has("favorites"):
            fav = con.execute("SELECT * FROM favorites WHERE path=?", (old_rel,)).fetchone()
            if fav:
                from .serve import _fav_target
                _fav_target(old_rel).unlink(missing_ok=True)   # old hardlink in Favorites/<old cat>/
                link = _fav_target(new_rel)
                link.parent.mkdir(parents=True, exist_ok=True)
                if not link.exists():
                    try:
                        os.link(dst, link)
                    except OSError:
                        shutil.copy2(dst, link)
                con.execute("UPDATE favorites SET path=? WHERE path=?", (new_rel, old_rel))
        for t in ("events", "edit_ratings", "embeddings", "collection_items", "trash"):
            if has(t):
                con.execute(f"UPDATE {t} SET path=? WHERE path=?", (new_rel, old_rel))
        if has("sample_notes"):  # its measured tuning (notes.py), keyed by path too
            con.execute("UPDATE OR REPLACE sample_notes SET path=? WHERE path=?", (new_rel, old_rel))
        for t, col in IN_JSON:
            if has(t):
                rows = _swap_in(con, t, col, old_rel, new_rel)
                if t == "rack_beats":  # (a kit is known by its samples' paths: beats.kit_sig)
                    from .beats import kit_sig
                    for rid, state in rows:
                        con.execute("UPDATE rack_beats SET kit=? WHERE rowid=?",
                                    (kit_sig(x.get("sample") for x in json.loads(state).get("pads") or []), rid))
        # anything else that remembered the old path (a sketch draft in the browser, a cached page) still finds it
        con.execute("CREATE TABLE IF NOT EXISTS moved (old TEXT PRIMARY KEY, new TEXT)")
        con.execute("UPDATE moved SET new=? WHERE new=?", (new_rel, old_rel))
        con.execute("INSERT OR REPLACE INTO moved VALUES (?,?)", (old_rel, new_rel))
    con.execute("UPDATE samples SET category=?, subtype=?, path=? WHERE id=?", (cat, sub, new_rel, row["id"]))
    return new_rel


def recategorise(sample_id, cat, sub):
    if cat not in SUBTYPES or sub not in SUBTYPES[cat]:
        raise ValueError(f"unknown category/subtype {cat} / {sub}")
    con = _db()
    row = con.execute("SELECT * FROM samples WHERE id=?", (sample_id,)).fetchone()
    if row is None:
        raise ValueError("no such sample")
    con.execute("""INSERT INTO overrides(sample_id, category, subtype, old_category, old_subtype) VALUES (?,?,?,?,?)
                   ON CONFLICT(sample_id) DO UPDATE SET category=excluded.category, subtype=excluded.subtype""",
                (sample_id, cat, sub, row["category"], row["subtype"]))
    new_rel = move_sample(con, row, cat, sub)
    con.commit()
    from . import stems
    stems.samples_changed()  # (the mixer's one-shot and pad pools)
    return dict(id=sample_id, category=cat, subtype=sub, path=new_rel)
