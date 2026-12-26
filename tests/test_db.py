"""The library's database (db.py): every table and column is made in one place, for a new library and an older one."""
import re
import sqlite3
from pathlib import Path

import pytest

from digitalcrate import db as DB

SRC = Path(DB.__file__).parent


@pytest.fixture
def lib(tmp_path, monkeypatch):
    monkeypatch.setattr(DB, "DATA_DIR", tmp_path)
    monkeypatch.setattr(DB, "DB_PATH", tmp_path / "library.sqlite")
    return tmp_path / "library.sqlite"


def _layout(con):
    names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    return {n: {r[1]: r[2] for r in con.execute(f"PRAGMA table_info({n})")} for n in names}


def test_no_other_module_makes_a_table_or_a_column():
    makes = re.compile(r"CREATE (TEMP )?(TABLE|INDEX)|ALTER TABLE")
    assert [str(f.relative_to(SRC)) for f in sorted(SRC.rglob("*.py")) if makes.search(f.read_text())] == ["db.py"]


def test_every_late_column_is_there_from_the_first_connection(lib):
    got = _layout(DB.connect())
    for table, cols in DB.COLUMNS.items():
        for c in cols.split(","):
            name, kind = c.split()
            assert got[table][name] == kind, (table, name)


def test_an_older_library_gets_what_it_lacks_and_keeps_what_it_has(lib):
    con = sqlite3.connect(lib)
    con.execute("CREATE TABLE tracks (id INTEGER PRIMARY KEY, path TEXT UNIQUE, title TEXT, pads_done INTEGER)")
    con.execute("CREATE TABLE samples (id TEXT PRIMARY KEY, track_id INTEGER, category TEXT, path TEXT, grain REAL)")
    con.execute("CREATE TABLE styles (track_id INTEGER PRIMARY KEY, top TEXT, probs BLOB, emb BLOB, created_at TEXT)")
    con.execute("INSERT INTO tracks VALUES (1, 'a.wav', 'A', 1)")
    con.execute("INSERT INTO samples VALUES ('s', 1, 'Vocals', 's.wav', 0.2)")
    con.commit()
    con.close()
    con = DB.connect()
    r = con.execute("SELECT s.grain, s.recut, s.via, t.pads_done, t.drums_done FROM samples s JOIN tracks t ON t.id=s.track_id").fetchone()
    assert tuple(r) == (0.2, None, None, 1, None)
    assert con.execute("SELECT COUNT(*) FROM sections").fetchone()[0] == 0
    before = _layout(con)
    con.close()
    assert _layout(DB.connect()) == before                                      # opening it again changes nothing


def test_two_that_open_an_older_library_at_once(lib):
    """The other one added the column between this one's look and its ALTER: no error."""
    con = DB.connect()

    class Late:
        def execute(self, q, *a):
            return iter(()) if q.startswith("PRAGMA table_info") else con.execute(q, *a)
    DB._columns(Late())
