"""A kept sample whose own embedding is still to come (edit.store, later) is one the whole app can read: every reader of the library's embeddings runs
with one in it, and once it is filled in, what the server had kept of the library is read again. On a small library of made-up songs."""
import json

import numpy as np
import pytest

from digitalcrate import build, db, edit, later, live, quiet, search, takes, taste, ytscout
from digitalcrate import config as C
from digitalcrate.db import connect
from digitalcrate.reco import items
from digitalcrate.reco.models import taste as T

CATS = (("Chords & Keys", "Loops", "loop"), ("Vocals", "Phrases", "phrase"), ("Percussion", "Kick", "oneshot"), ("Pads & Atmospheres", "Free", "free"))


def unit(rng):
    v = rng.standard_normal(512).astype(np.float32)
    return (v / np.linalg.norm(v)).astype(np.float16)


@pytest.fixture
def lib(tmp_path, monkeypatch):
    data = tmp_path / "_data"
    data.mkdir()
    for k, v in (("LIB_ROOT", tmp_path), ("DATA_DIR", data), ("DB_PATH", data / "samples.sqlite")):
        monkeypatch.setattr(C, k, v)
        if hasattr(db, k):
            monkeypatch.setattr(db, k, v)
    for m, k in ((search, "_M"), (build, "_LOADED"), (taste, "_LIB"), (T, "_LIB"), (items, "_CACHE")):
        monkeypatch.setattr(m, k, {})
    con, rng = connect(), np.random.default_rng(3)
    for t in range(1, 7):
        con.execute("INSERT INTO tracks(id,path,artist,title,bpm,tempo_ok,status) VALUES(?,?,?,?,120,1,'done')", (t, f"{t}.wav", "Ada Quill", f"Song {t}"))
        for k, (cat, sub, kind) in enumerate(CATS * 3):
            con.execute("""INSERT INTO samples(id,track_id,source,category,subtype,kind,start,dur,bpm,bars,key,scale,camelot,key_strength,key_from,note,chroma,centroid,flatness,
                           pratio,dominance,drum_leak,loudness,quality,clap,type_probs,mood_sims,path,env,tags) VALUES(?,?,'other',?,?,?,?,4,120,2,'C','minor','5A',.8,'track','C',?,1500,.1,
                           .5,.5,.1,-14,.8,?,'{}',?,?,?,'[]')""", (f"s{t}{k:02d}", t, cat, sub, kind, 4.0 * k, json.dumps(rng.random(12).round(3).tolist()), unit(rng).tobytes(),
                                                                json.dumps({"dark": .5, "bright": .2}), f"{t}-{k}.wav", json.dumps([50] * 64)))
    con.commit()
    return con


def readers(con):
    """{name: (run it, how it sees the kept sample's embedding, or None: it leaves edits out)}"""
    def at(paths, E, path):
        return np.asarray(E[list(paths).index(path)], np.float32)

    def table():
        d = build.cached(con)
        return [r["path"] for r in d["rows"]], d["emb"]
    return {
        "search": lambda p: (lambda m: at(m["paths"], m["E"], p))(search.matrix()),
        "partners": lambda p: at(*table(), p),
        "goes well with": lambda p: build.partners_for(con.execute("SELECT id FROM samples WHERE path=?", (p,)).fetchone()[0]) and None,
        "taste": lambda p: (lambda m: at(m["paths"], m["E"], p))(taste._library(con)),
        "taste model": lambda p: (lambda m: at(m["paths"], m["E"], p))(T.library(con)),
        "items": lambda p: items.Items(con).clap([("sample", p)])[0][0],
        "takes": lambda p: takes.groups(con) and None,
        "the map": lambda p: search._rough(search.matrix()) is None,
        "new rows for an open page": lambda p: p in {s[1] for s in live._new_rows(con, 0)["samples"]} or pytest.fail("not among the new rows"),
        "the scout's taste": lambda p: ytscout._taste_vec(con, "guided") is None,
    }


def test_each_reader_runs_with_one_kept_and_reads_it_again_when_it_is_filled_in(lib, monkeypatch):
    con = lib
    parent = dict(con.execute("SELECT s.*, t.artist, t.title FROM samples s JOIN tracks t ON t.id=s.track_id WHERE s.category='Chords & Keys' LIMIT 1").fetchone())
    monkeypatch.setattr(edit, "heard", lambda y: pytest.fail("the model was loaded"))
    row = edit.store(parent, parent["path"], np.random.default_rng(1).standard_normal((2, C.SR)).astype(np.float32) * .1, dict(semis=0.0), "Knock",
                     override=dict(kind="loop", bpm=120, bars=1, tag="from a mix"), prefix="Mix", later=True)
    assert con.execute("SELECT COUNT(*) FROM samples WHERE clap IS NULL OR length(clap)!=1024").fetchone()[0] == 0
    con.execute("INSERT INTO favorites(path, sample_id, label) VALUES(?,?,'kept')", (row["path"], row["id"]))
    con.commit()
    unity = lambda v: v / np.linalg.norm(v)
    was = unity(np.frombuffer(parent["clap"], np.float16).astype(np.float32))
    for name, see in readers(con).items():
        v = see(row["path"])
        assert not isinstance(v, np.ndarray) or np.allclose(unity(v), was, atol=2e-3), name
    own = unit(np.random.default_rng(9))
    monkeypatch.setattr(edit, "heard", lambda y: (own.tobytes(), '{"dark": 0.1}'))
    assert later.finish() == 1
    for name, see in readers(con).items():
        v = see(row["path"])
        assert not isinstance(v, np.ndarray) or np.allclose(unity(v), unity(own.astype(np.float32)), atol=2e-3), name + " still has the borrowed one"


def test_a_parent_without_one_is_no_reason_for_a_hole(lib, monkeypatch):
    con = lib
    con.execute("UPDATE samples SET clap=NULL WHERE id='s100'")
    con.commit()
    parent = dict(con.execute("SELECT s.*, t.artist, t.title FROM samples s JOIN tracks t ON t.id=s.track_id WHERE s.id='s100'").fetchone())
    monkeypatch.setattr(edit, "heard", lambda y: (unit(np.random.default_rng(2)).tobytes(), "{}"))
    row = edit.store(parent, parent["path"], np.zeros((2, 4410), np.float32), dict(semis=0.0), later=True)
    assert con.execute("SELECT length(clap) FROM samples WHERE id=?", (row["id"],)).fetchone()[0] == 1024 and not later.due()


def test_after_a_restart_it_is_finished_in_the_next_silence(lib, monkeypatch):
    parent = dict(lib.execute("SELECT s.*, t.artist, t.title FROM samples s JOIN tracks t ON t.id=s.track_id LIMIT 1").fetchone())
    edit.store(parent, parent["path"], np.zeros((2, 4410), np.float32), dict(semis=0.0), later=True)
    ran, turns = [], iter([False, False, True])

    class Done(BaseException):
        pass

    def run(cmd, env=None):
        ran.append(cmd[-1])
        raise Done
    monkeypatch.setattr(quiet, "may", lambda: next(turns))       # (it plays, it plays, then silence)
    monkeypatch.setattr(quiet, "run", run)
    monkeypatch.setattr(later.memguard, "fits", lambda gb: True)
    with pytest.raises(Done):
        later.keep_finishing(look=0)                              # nothing but the library says there is something to do
    assert ran == ["digitalcrate.later"]
