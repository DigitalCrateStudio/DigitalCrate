"""The key check (keycheck.py): the key a song's chords are in around a sample, and changing and restoring keys."""
import json
import sqlite3

import pytest

from conftest import tables
from digitalcrate import config as C, keycheck as K


def song(*names, secs=2.0):
    return [[i * secs, (i + 1) * secs, n] for i, n in enumerate(names)]


C_MAJ = song(*["C", "F", "G", "Am"] * 8)            # 64 s in C
MOVES = C_MAJ + [[a + 64, b + 64, n] for a, b, n in song(*["E", "A", "B", "C♯m"] * 8)]   # then 64 s in E


def test_the_chords_around_a_sample_say_its_key():
    assert K.heard(C_MAJ, 20, 26)["major"] == 0
    assert K.heard(MOVES, 10, 14)["major"] == 0 and K.heard(MOVES, 100, 104)["major"] == 4     # the song has moved on
    assert K.heard(song("C", "G"), 0, 2) is None                                              # too little to go by
    assert K.heard(song(*["C", "F♯", "E♭", "A"] * 8), 20, 24) is None                          # no one key has them
    assert K.heard(song(*["Am", "F", "Am", "Em"] * 8), 20, 24)["minor"]


def test_chords_fresh_from_the_song_and_kept_ones_read_the_same(tmp_path, monkeypatch):
    """A mined song's chords come as tuples, the kept ones as lists."""
    from digitalcrate import pads
    monkeypatch.setattr(C, "DATA_DIR", tmp_path)
    (tmp_path / "s.wav").write_bytes(b"x")
    monkeypatch.setattr(pads, "chords", lambda y: [tuple(c) for c in C_MAJ])
    fresh = K.song_chords(1, str(tmp_path / "s.wav"), y=[0.0])
    monkeypatch.setattr(pads, "chords", lambda y: 1 / 0)                                      # (never asked again)
    kept = K.song_chords(1, str(tmp_path / "s.wav"))
    assert fresh == kept == C_MAJ and K.heard([tuple(c) for c in C_MAJ], 20, 26) == K.heard(kept, 20, 26)
    assert K.song_chords(2, str(tmp_path / "gone.wav")) is None
    (tmp_path / "odd.wav").write_bytes(b"x")
    assert K.song_chords(3, str(tmp_path / "odd.wav"), y=[0.0]) is None                       # chords that fail: the song is mined all the same


def test_a_new_sample_takes_the_chords_key_or_its_songs():
    assert K.mined(C_MAJ, 20, 26, (7, "major")) == (0, "major", "chords")
    assert K.mined(C_MAJ, 20, 26, (9, "minor")) == (9, "minor", "chords")                      # the same notes: the song's name for them
    assert K.mined([], 20, 26, (7, "major")) == K.mined(None, 20, 26, (7, "major")) == (7, "major", "track")


@pytest.fixture
def lib(tmp_path, monkeypatch):
    from digitalcrate import recat
    data = tmp_path / "_data"
    (data / K.DIR).mkdir(parents=True)
    db = data / "samples.sqlite"

    def con():
        c = sqlite3.connect(db)
        c.row_factory = sqlite3.Row
        return c
    c = con()
    c.executescript("""CREATE TABLE tracks (id INTEGER PRIMARY KEY, path TEXT, artist TEXT, title TEXT, key TEXT, scale TEXT);
      CREATE TABLE samples (id TEXT PRIMARY KEY, track_id INT, path TEXT, category TEXT, start REAL, dur REAL, key TEXT, scale TEXT,
        camelot TEXT, key_from TEXT, parent_id TEXT);
      CREATE TABLE sketches (name TEXT, state TEXT);
      INSERT INTO tracks VALUES (1, 'a.mp3', 'A', 'One', 'C', 'major'), (2, 'b.mp3', 'B', 'Two', 'C', 'major');""")
    for i, (key, scale, cam, cat, parent) in dict(fifth=("G", "major", "9B", "Vocals", None), right=("A", "minor", "8A", "Vocals", None),
                                                  kept=("G", "major", "9B", "Vocals", None), edit=("G", "major", "9B", "Vocals", "fifth"),
                                                  drum=("G", "major", "9B", "Percussion", None)).items():
        c.execute("INSERT INTO samples VALUES (?,1,?,?,20,6,?,?,?,'sample',?)", (i, f"Vocals/é {i}.wav", cat, key, scale, cam, parent))
    c.execute("INSERT INTO samples VALUES ('unread',2,'Vocals/u.wav','Vocals',20,6,'G','major','9B','sample',NULL)")
    c.execute("INSERT INTO sketches VALUES ('s', ?)", (json.dumps(dict(lanes=[dict(path="Vocals/é kept.wav")])),))
    tables(c, "key_check", "moved")
    c.commit(); c.close()
    monkeypatch.setattr(C, "DATA_DIR", data)
    monkeypatch.setattr(C, "MUSIC_ROOT", tmp_path)
    monkeypatch.setattr(K, "connect", con)
    (tmp_path / "a.mp3").write_bytes(b"x")
    (data / K.DIR / "1.json").write_text(json.dumps(dict(mtime=(tmp_path / "a.mp3").stat().st_mtime, chords=C_MAJ)))
    return con


LISTEN = lambda path, old, new: 0.1     # the notes agree


def keys(con):
    return {r["id"]: (r["key"], r["scale"], r["camelot"], r["key_from"]) for r in con().execute("SELECT * FROM samples")}


def test_only_what_is_clear_and_unused_changes_and_comes_back(lib):
    before = keys(lib)
    changes, rest = K.scan(lib(), progress=False, listen=LISTEN)
    assert [(c["id"], c["to_key"], c["to_scale"]) for c in changes] == [("fifth", "C", "major")]
    assert rest == {"right already": 1, "used in a saved sketch, mix, layer or beat": 1, "your edits": 1, "song not read": 1}
    assert "a fifth too high: 1" in K.report(changes, rest)
    assert keys(lib) == before                                              # looking changes nothing
    assert K.apply(changes) == {"changed": 1}
    after = keys(lib)
    assert after["fifth"] == ("C", "major", "8B", "chords") and {k: v for k, v in after.items() if k != "fifth"} == {k: v for k, v in before.items() if k != "fifth"}
    assert K.apply(changes) == {"skipped": 1}                               # what the dry run saw is gone
    assert K.scan(lib(), progress=False, listen=LISTEN)[0] == []
    assert K.undo() == {"undone": 1} and keys(lib) == before
    assert K.undo() == {}


def test_the_samples_own_notes_have_a_say(lib, monkeypatch):
    look = lambda d: [c["id"] for c in K.scan(lib(), progress=False, listen=lambda *a: d)[0]]
    assert look(0.1) == ["fifth"] and look(0.0) == look(None) == look(-0.1) == []
    assert K.scan(lib(), progress=False, listen=lambda *a: 0.0)[1]["its own notes fit both keys"] == 1


def test_notes_say_which_key_they_are_in(monkeypatch):
    from digitalcrate import midi
    play = lambda *pitches: dict(notes=[[i, i + 1, p, 100] for i, p in enumerate(pitches)])
    monkeypatch.setattr(midi, "transcribe", lambda path: play(60, 65, 69, 65))        # C F A F: C's fourth, not G's seventh
    assert K.backs("x.wav", 7, 0) == pytest.approx(0.5) and K.backs("x.wav", 0, 7) == pytest.approx(-0.5)
    monkeypatch.setattr(midi, "transcribe", lambda path: dict(notes=[]))
    assert K.backs("x.wav", 7, 0) is None


def test_a_saved_list_can_be_applied(lib, monkeypatch, tmp_path):
    from digitalcrate import backup, filecheck
    f = tmp_path / "list.json"
    f.write_text(json.dumps(K.scan(lib(), progress=False, listen=LISTEN)[0]))
    monkeypatch.setattr(filecheck, "_busy", lambda: None)
    monkeypatch.setattr(backup, "backup", lambda *a, **k: tmp_path)
    assert K.main(apply_=True, from_=str(f)) == {"changed": 1} and keys(lib)["fifth"][0] == "C"


def test_a_list_from_elsewhere_still_leaves_what_saved_work_uses(lib):
    before = keys(lib)
    row = dict(id="kept", key="G", scale="major", to_key="C", to_scale="major")
    assert K.apply([row]) == {"in use": 1} and keys(lib) == before


def test_undo_leaves_a_key_set_since(lib):
    K.apply(K.scan(lib(), progress=False, listen=LISTEN)[0])
    c = lib(); c.execute("UPDATE samples SET key='D', camelot='10B' WHERE id='fifth'"); c.commit()
    assert K.undo() == {"kept": 1} and keys(lib)["fifth"][0] == "D"


def test_nothing_changes_without_a_backup(lib, monkeypatch, tmp_path):
    from digitalcrate import backup, filecheck
    before = keys(lib)
    monkeypatch.setattr(filecheck, "_busy", lambda: None)
    monkeypatch.setattr(backup, "backup", lambda *a, **k: None)
    f = tmp_path / "list.json"
    f.write_text(json.dumps(K.scan(lib(), progress=False, listen=LISTEN)[0]))
    with pytest.raises(SystemExit, match="backup"):
        K.main(apply_=True, from_=str(f))
    assert keys(lib) == before
