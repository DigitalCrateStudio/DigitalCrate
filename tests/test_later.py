"""A sample kept while a mix plays is there at once, without the sound model; what the model hears in it follows later (digitalcrate/later.py)."""
import json

import numpy as np
import pytest
import soundfile as sf

from digitalcrate import config as C
from digitalcrate import db, edit, later
from digitalcrate.db import connect


@pytest.fixture
def parent(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "LIB_ROOT", tmp_path)
    monkeypatch.setattr(C, "DATA_DIR", tmp_path / "_data")
    monkeypatch.setattr(C, "DB_PATH", tmp_path / "_data" / "samples.sqlite")
    monkeypatch.setattr(db, "DB_PATH", C.DB_PATH)
    monkeypatch.setattr(db, "DATA_DIR", C.DATA_DIR)
    (tmp_path / "_data").mkdir()
    con = connect()
    con.execute("INSERT INTO tracks(id,path,artist,title) VALUES(1,'a.wav','Ada Quill','Night Bus Home')")
    con.execute("INSERT INTO samples(id,track_id,source,category,subtype,kind,start,dur,bpm,bars,key,scale,camelot,key_strength,key_from,chroma,clap,mood_sims,path)"
                " VALUES('p1',1,'other','Chords & Keys','Loops','loop',0,4,120,2,'C','minor','5A',.9,'track',?,?,?,'p.wav')",
                (json.dumps([1.0] + [0.0] * 11), np.ones(512, np.float16).tobytes(), '{"dark": 0.5}'))
    con.commit()
    return dict(con.execute("SELECT s.*, t.artist, t.title FROM samples s JOIN tracks t ON t.id=s.track_id").fetchone())


def test_it_is_there_at_once_and_finished_later(parent, monkeypatch):
    y = np.random.default_rng(1).standard_normal((2, C.SR * 2)).astype(np.float32) * .1
    monkeypatch.setattr(edit, "heard", lambda y: pytest.fail("the model was loaded"))
    row = edit.store(parent, "p.wav", y, dict(semis=0.0), "Knock", override=dict(kind="loop", bpm=120, bars=1, tag="from a mix"), prefix="Mix", later=True)
    con = connect()
    get = lambda: con.execute("SELECT clap, mood_sims, ops FROM samples WHERE id=?", (row["id"],)).fetchone()
    assert get()["clap"] == parent["clap"] and get()["mood_sims"] == parent["mood_sims"] and later.due()
    assert row["ops"] == "from a mix · Knock" and sf.info(str(C.LIB_ROOT / row["path"])).frames == C.SR * 2
    seen = []
    monkeypatch.setattr(edit, "heard", lambda y: seen.append(y.shape) or (b"\1\2", '{"dark": 0.1}'))
    assert later.finish() == 1 and seen == [(2, C.SR * 2)]
    assert tuple(get())[:2] == (b"\1\2", '{"dark": 0.1}') and "later" not in json.loads(get()["ops"]) and json.loads(get()["ops"])["name"] == "Knock"
    assert not later.due() and later.finish() == 0


def test_one_whose_file_is_gone_is_not_tried_for_ever(parent, monkeypatch):
    row = edit.store(parent, "p.wav", np.zeros((2, 4410), np.float32), dict(semis=0.0), later=True)
    (C.LIB_ROOT / row["path"]).unlink()
    monkeypatch.setattr(edit, "heard", lambda y: pytest.fail("nothing to hear"))
    assert later.finish() == 1 and not later.due()


def test_without_a_library_there_is_nothing_due(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DB_PATH", tmp_path / "none.sqlite")
    assert not later.due() and not (tmp_path / "none.sqlite").exists()
