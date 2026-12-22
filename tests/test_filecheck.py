"""The filing check (filecheck.py) and the rules mining shares with it: families from styles, never a guess; solo
instruments that CLAP takes for voices; a dry run that writes nothing; moves that undo exactly."""
import json
import sqlite3
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from digitalcrate import config as C
from digitalcrate import db as DB
from digitalcrate import filecheck as F
from digitalcrate import genre, lyrics, process, styles

SOUL, FOLK, UNSURE = [["Funk / Soul---Neo Soul", 0.4]], [["Folk, World, & Country---Folk", 0.4]], [["Rock---Punk", 0.05]]


class Clap:
    """Stands in for CLAP: axis 0 is every voice prompt, axis 1 every instrument prompt."""
    def __init__(self):
        import torch
        self.model = SimpleNamespace(logit_scale_a=torch.tensor(np.log(20.0)))

    def embed_text(self, prompts):
        return np.array([[0, 1, 0] if p in process.SOLO_PROMPTS else [1, 0, 0] for p in prompts], np.float32)


VOICE, SOLO = np.array([1, 0, 0], np.float32), np.array([0.2, 1, 0], np.float32)


# ---------------------------------------------------------------- the rules

def _styled(con, songs):
    for i, (artist, tag, top) in enumerate(songs, 1):
        con.execute("INSERT INTO tracks (id, path, artist, genre) VALUES (?,?,?,?)", (i, f"{i}.wav", artist, tag))
        if top is not None:
            con.execute("INSERT INTO styles (track_id, top) VALUES (?,?)", (i, json.dumps(top)))
    con.commit()


def test_an_unsure_song_takes_its_artists_family_only_when_they_agree(lib):
    con = styles._db(DB.connect())
    _styled(con, [("Ann", None, SOUL), ("Ann", None, SOUL), ("Ann", None, UNSURE),         # 2 of 3: soul
                  ("Bob", None, SOUL), ("Bob", None, FOLK), ("Bob", None, UNSURE),         # split
                  ("Cy", None, SOUL), ("Cy", None, UNSURE)]                               # one song is not enough
            + [("Dee", None, FOLK)] * 2 + [("Dee", None, UNSURE)] * 9)                    # 2 of 11
    fam = styles.families(con)
    assert fam[3] == "Soul & R&B"
    assert 6 not in fam and 8 not in fam and 11 not in fam
    assert fam[1] == fam[2] == "Soul & R&B" and fam[7] == "Soul & R&B" and fam[9] == "Folk"
    assert styles.families(con, {99: (UNSURE, "ann")})[99] == "Soul & R&B"   # (not in the table yet)


def test_a_song_nothing_speaks_for_is_other_not_a_guess(lib):
    con = styles._db(DB.connect())
    _styled(con, [("Eve", None, None), ("Eve", "Folk", None), ("Fay", None, None), ("Gil", None, SOUL)])
    rows = [dict(track_id=i, artist=a, genre=None) for i, a in ((1, "Eve"), (3, "Fay"), (4, "Gil"))]
    assert genre.assign(rows, None) == ["Folk", "Other", "Soul & R&B"]


def test_a_word_that_only_starts_like_mass_is_not_sacred():
    assert genre.from_tag("Massive") == "Other"
    assert genre.from_tag("Mass") == genre.from_tag("Masses") == "Choral & Sacred"
    assert genre.from_tag("Samba") == "World"


def test_mining_tags_a_song_once_and_never_fails(lib, monkeypatch):
    con = DB.connect()
    row = dict(id=1, path="a.wav", duration=100)
    calls = []
    monkeypatch.setattr(styles, "_OFF", [])
    monkeypatch.setattr(styles, "_session", lambda: None)
    monkeypatch.setattr(styles, "classes", lambda: ["Jazz---Bop", "Rock---Punk"])
    monkeypatch.setattr(styles, "analyse", lambda p, d: calls.append(p) or (np.array([0.9, 0.1]), np.ones(4)))
    styles.tag_mined(con, row)
    styles.tag_mined(con, row)
    assert calls == ["a.wav"]
    assert json.loads(con.execute("SELECT top FROM styles").fetchone()[0])[0] == ["Jazz---Bop", 0.9]

    def offline():
        calls.append("tried")
        raise OSError("offline")
    monkeypatch.setattr(styles, "_session", offline)
    for i in (2, 3):
        styles.tag_mined(con, dict(row, id=i))   # (no model: said once, then left to `digitalcrate styles`)
    assert calls == ["a.wav", "tried"]


def _probs(**kw):
    return np.array([kw.get(k, 0.0) for k in process.TYPE_KEYS])


def test_a_solo_instrument_is_not_a_voice():
    s = process.voice_scores([VOICE, SOLO], Clap())
    assert s[0] > 0 > s[1]
    alone, among = process.voice_scores([SOLO], Clap()), process.voice_scores([SOLO, VOICE, VOICE], Clap())
    assert alone[0] < among[0]   # (the song's other clips count)
    c = dict(source="mix", group="long", kind="free")
    p = _probs(vocal_female=0.6, texture=0.2, chords_keys=0.15)
    assert process.classify(dict(c), p, False, voice=2.0) == ("Vocals", "Phrases")
    assert process.classify(dict(c), p, False) == ("Vocals", "Phrases")
    d = dict(c)
    assert process.classify(d, p, False, voice=-9.0) == ("Chords & Keys", "Free")   # (not the texture it isn't)
    assert d["instrument"] == "chords_keys"
    # a separated song's vocal stem is the separation's word, whatever the score
    v = dict(source="vocals", group="vocal_phrase", kind="phrase")
    assert process.classify(v, p, True, voice=-9.0) == ("Vocals", "Phrases")


def test_subtitle_credits_are_not_words():
    assert F.sung("under the bridge") and not F.sung("") and not F.sung(None)
    assert not F.sung("Субтитры сделал") and not F.sung("Thank you.")
    assert F.sung("thank you for the days")


# ---------------------------------------------------------------- the library

@pytest.fixture
def lib(tmp_path, monkeypatch):
    root = tmp_path / "lib"
    (root / "_data").mkdir(parents=True)
    for m in (C, DB):
        monkeypatch.setattr(m, "DATA_DIR", root / "_data")
        monkeypatch.setattr(m, "DB_PATH", root / "_data" / "samples.sqlite")
    monkeypatch.setattr(C, "LIB_ROOT", root)
    monkeypatch.setattr(C, "_cfg", {"genres": {"Mine": "Jazz"}})
    from digitalcrate import serve
    monkeypatch.setattr(serve, "FAV_DIR", root / "Favorites")
    DB.connect().close()
    return root


def _put(con, root, sid, track, emb, cat="Vocals", sub="Phrases", pref="VoxPhrase", **kw):
    rel = f"{cat}/{sub}/{pref}_free_É-B_0m01s_{sid}.wav"
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    sf.write(root / rel, np.zeros((4410, 2), np.float32), C.SR)
    p = dict(vocal_female=0.6, chords_keys=0.3)
    con.execute("""INSERT INTO samples (id, track_id, source, category, subtype, kind, instrument, path, clap, type_probs)
                   VALUES (?,?,'mix',?,?,'free','vocal_female',?,?,?)""",
                (sid, track, cat, sub, rel, np.asarray(emb, np.float16).tobytes(), json.dumps(p)))
    return rel


@pytest.fixture
def filed(lib):
    """Song 1 is a solo piano, 2 a singer, 3 separated; 4 and 5 for the genres."""
    con = styles._db(DB.connect())
    for i, artist, sep in ((1, "Piano", 0), (2, "Singer", 0), (3, "Band", 1), (4, "New", 0), (5, "Mine", 0)):
        con.execute("INSERT INTO tracks (id, path, artist, title, separated, status) VALUES (?,?,?,'T',?,'done')",
                    (i, f"{i}.wav", artist, sep))
    for sid in ("bbb001", "bbb002", "bbb003", "bbb004"):
        _put(con, lib, sid, 1, SOLO)
    _put(con, lib, "ccc001", 2, VOICE)
    _put(con, lib, "ccc002", 2, VOICE, "Chords & Keys", "Free", "Keys")
    _put(con, lib, "ddd001", 3, SOLO)
    _put(con, lib, "eee001", 4, VOICE, "Chords & Keys", "Free", "Keys")
    _put(con, lib, "eee002", 5, VOICE)
    con.execute("INSERT INTO overrides (sample_id, category, subtype) VALUES ('bbb002', 'Vocals', 'Phrases')")   # yours
    lyrics._db(con).execute("INSERT INTO words (sample_id, text) VALUES ('bbb003', 'come back to me')")
    p4 = con.execute("SELECT path FROM samples WHERE id='bbb004'").fetchone()[0]
    con.execute("CREATE TABLE IF NOT EXISTS moved (old TEXT PRIMARY KEY, new TEXT)")
    con.execute("INSERT INTO moved VALUES ('somewhere/else.wav', ?)", (p4,))
    con.commit()
    return lib


def _dump(con):
    names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name != 'file_check'")]
    return {n: sorted(map(repr, map(tuple, con.execute(f"SELECT * FROM {n}")))) for n in names}


def _files(root):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*.wav"))


def test_only_clear_and_untouched_clips_move(filed):
    before = _dump(DB.connect())
    con = F._ro()
    moves, voices, bleed = F.scan_voices(con, Clap())
    with pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM samples")
    con.close()
    assert [m["id"] for m in moves] == ["bbb001"]   # (002 yours, 003 sung, 004 moved before)
    assert (moves[0]["to_category"], moves[0]["to_subtype"]) == ("Chords & Keys", "Free")
    assert {v["id"] for v in voices} == {"ccc002", "eee001"} and [b["id"] for b in bleed] == ["ddd001"]
    assert _dump(DB.connect()) == before


def _listen(path, duration):
    p = np.zeros(400)
    p[styles.classes().index("Funk / Soul---Neo Soul")] = 0.5
    return p, np.ones(1280)


def test_genres_that_change_are_listed_and_yours_are_not(filed, monkeypatch):
    monkeypatch.setattr(styles, "classes", lambda: ["Funk / Soul---Neo Soul"] + [f"Rock---{i}" for i in range(399)])
    monkeypatch.setattr(F, "shown", lambda: {4: "Choral & Sacred", 5: "Choral & Sacred", 1: "Soul & R&B"})
    con = F._ro()
    out, new, tags = F.scan_genres(con, _listen, progress=False)
    assert [(g["artist"], g["now"], g["to"]) for g in out] == [("New", "Choral & Sacred", "Soul & R&B")]
    assert set(new) == {1, 2, 3, 4, 5} and tags == []
    con.close()
    assert not DB.connect().execute("SELECT 1 FROM styles").fetchone()   # (a dry run keeps nothing)


def test_the_page_says_what_a_song_was(lib):
    assert F.shown() == {}
    row = [0] * 22
    row[20], row[21] = "Folk", 7
    page = '<script id="data" type="application/json">' + json.dumps({"samples": [row]}) + "</script>"
    (lib / "Browser.html").write_text(page)
    assert F.shown() == {7: "Folk"}
    (lib / "Browser.html").write_text(page.replace("Folk", "Something"))
    assert F.shown() == {}   # (another layout: better nothing than nonsense)


def test_artists_whose_tags_disagree_are_listed_not_changed(lib):
    con = styles._db(DB.connect())
    _styled(con, [("Hal", "Soundtrack", SOUL)] * 5 + [("Ida", "Soundtrack", SOUL)] * 4 + [("Mine", "Folk", SOUL)] * 6)
    assert F.tags_to_look_at(con, genre.overrides()) == [
        dict(artist="Hal", tags="Soundtrack", sounds="Soul & R&B", songs=5, of=5)]


def test_apply_moves_everything_that_points_at_a_clip_and_undo_restores_it(filed, monkeypatch):
    from digitalcrate import beats, layers, serve
    monkeypatch.setattr(styles, "classes", lambda: ["Funk / Soul---Neo Soul"] + [f"Rock---{i}" for i in range(399)])
    con = DB.connect()
    p = con.execute("SELECT path FROM samples WHERE id='bbb001'").fetchone()[0]
    con.execute("INSERT INTO favorites (path, sample_id) VALUES (?, 'bbb001')", (p,))
    con.execute("CREATE TABLE IF NOT EXISTS collection_items (collection TEXT, path TEXT, sample_id TEXT, added_at REAL)")
    con.execute("INSERT INTO collection_items VALUES ('c', ?, 'bbb001', 0)", (p,))
    con.execute("CREATE TABLE IF NOT EXISTS stem_mixes (name TEXT PRIMARY KEY, state TEXT, updated_at TEXT)")
    con.execute("INSERT INTO sketches (name, state) VALUES ('s', ?)", (json.dumps({"lanes": [{"path": p}]}),))
    con.execute("INSERT INTO stem_mixes VALUES ('m', ?, '')", (json.dumps({"slots": {"vox": {"sample": p}}}, ensure_ascii=False),))
    con.commit()
    layers.save("vox", dict(sample=p))
    beats.save("b", dict(pads=[dict(sample=p, steps=[0])]))
    link = serve._fav_target(p)
    link.parent.mkdir(parents=True)
    link.hardlink_to(filed / p)
    before, files = _dump(con), _files(filed)

    ro = F._ro()
    moves, _, _ = F.scan_voices(ro, Clap())
    ro.close()
    got = F.apply(moves + [dict(moves[0], id="bbb002")], {4: _listen("", 0), 5: None})
    assert got == dict(styles=2, moved=1, skipped=1)
    con = DB.connect()
    new, inst = con.execute("SELECT path, instrument FROM samples WHERE id='bbb001'").fetchone()
    assert new.startswith("Chords & Keys/Free/Keys_") and (filed / new).exists() and not (filed / p).exists()
    assert inst == "chords_keys"
    assert con.execute("SELECT path FROM favorites").fetchone()[0] == new and serve._fav_target(new).exists()
    assert con.execute("SELECT path FROM collection_items").fetchone()[0] == new
    assert json.loads(con.execute("SELECT state FROM sketches").fetchone()[0])["lanes"][0]["path"] == new
    assert json.loads(con.execute("SELECT state FROM stem_mixes").fetchone()[0])["slots"]["vox"]["sample"] == new
    key, part = con.execute("SELECT key, part FROM mash_layers").fetchone()
    assert key == layers.layer_key("vox", dict(sample=new)) and json.loads(part)["sample"] == new
    assert con.execute("SELECT kit FROM rack_beats").fetchone()[0] == beats.kit_sig([new])
    assert F.scan_voices(F._ro(), Clap())[0] == []   # (nothing left to do)

    assert F.undo() == dict(undone=1, styles=2, kept=0)
    con = DB.connect()
    assert _dump(con) == before and _files(filed) == files
    assert not con.execute("SELECT 1 FROM file_check").fetchone()


def test_a_clip_you_moved_since_stays_and_a_stopped_run_undoes(filed, monkeypatch):
    from digitalcrate import recat
    moves = F.scan_voices(F._ro(), Clap())[0]
    F.apply(moves)
    recat.recategorise("bbb001", "Melodies & Leads", "Free")
    assert F.undo() == dict(undone=0, styles=0, kept=1)
    con = DB.connect()
    assert con.execute("SELECT category FROM samples WHERE id='bbb001'").fetchone()[0] == "Melodies & Leads"
    # stopped between the note and the move: undo has nothing to move, and forgets it
    c1 = _put(con, filed, "fff001", 1, SOLO)
    con.commit()
    m = dict(moves[0], id="fff001", path=c1)
    with monkeypatch.context() as mp:
        mp.setattr(recat, "recategorise", lambda *a: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            F.apply([m])
    assert F.undo() == dict(undone=0, styles=0, kept=0)
    assert con.execute("SELECT path, category FROM samples WHERE id='fff001'").fetchone()[:] == (c1, "Vocals")
    assert not con.execute("SELECT 1 FROM file_check").fetchone()


def test_nothing_is_changed_while_a_job_runs(filed, monkeypatch):
    monkeypatch.setattr(F, "_busy", lambda: "process")
    before = _dump(DB.connect())
    for kw in (dict(apply_=True), dict(undo_=True)):
        with pytest.raises(SystemExit, match="process is running"):
            F.main(**kw)
    assert _dump(DB.connect()) == before
