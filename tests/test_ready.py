"""ready.py: one import makes all that any tool needs of a song, and a second run only what is missing. No models: each maker
that would load one is a stand-in that leaves what the real one leaves."""
import json

import numpy as np
import pytest
import soundfile as sf

from digitalcrate import config as C, db as DB, ingest as I, ready as R

SR = 44100
EVERY = ["mine", "stems", "groove", "chords", "tops", "pitch", "sections", "styles", "drums", "mixtape"]


@pytest.fixture
def lib(tmp_path, monkeypatch):
    """Three songs of a second in a folder; lib.did: what was made, in order; lib.fail: the steps that break."""
    root, music = tmp_path / "lib", tmp_path / "music"
    (root / "_data").mkdir(parents=True)
    music.mkdir()
    for k, v in dict(LIB_ROOT=root, DATA_DIR=root / "_data", DB_PATH=root / "_data" / "samples.sqlite", MUSIC_ROOT=music).items():
        monkeypatch.setattr(C, k, v)
    monkeypatch.setattr(DB, "DATA_DIR", C.DATA_DIR)
    monkeypatch.setattr(DB, "DB_PATH", C.DB_PATH)
    from digitalcrate.mix import core
    monkeypatch.setattr(core, "DIR", C.DATA_DIR / "stems")
    for n in (1, 2, 3):
        sf.write(music / f"{n}.wav", np.zeros((SR, 2)), SR)

    class Lib:
        did, fail, free, folder = [], set(), set(), music            # (free: songs without a steady 4/4)
    here = Lib()

    def step(name, leave):
        def make(con, row):
            here.did.append((name, row["id"]))
            if name in here.fail:
                con.execute("UPDATE tracks SET title='half done' WHERE id=?", (row["id"],))
                raise RuntimeError("no such luck")
            return leave(con, row)
        return make

    def meta(t, **x):
        f = C.DATA_DIR / "stems" / f"t{t}" / "meta.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        m = json.loads(f.read_text()) if f.exists() else dict(track=t, stems=["drums", "bass", "vocals", "other"], act={}, bars=[], separated=True)
        m.update(x)
        f.write_text(json.dumps(m))
        return f.parent

    def stems(con, row):
        if row["id"] in here.free:
            return R.NOTHING
        d = meta(row["id"])
        for k in ("drums", "bass", "vocals", "other"):
            sf.write(d / f"{k}.flac", np.full((SR, 2), 0.1), SR)

    def file(name):
        return lambda con, row: (C.DATA_DIR / "stems" / f"t{row['id']}" / name).write_bytes(b"") and None

    def table(q):
        return lambda con, row: (con.execute(q, (row["id"],)), con.commit()) and None

    def tops(con, row):
        file("tops.flac")(con, row)
        meta(row["id"], act={"tops": [1]})

    from digitalcrate.mix.groove import VERSION
    from digitalcrate.mix.render import CONTOUR_V
    from digitalcrate.mix.vclean import vclean_file
    leave = dict(stems=stems, tops=tops, groove=lambda c, r: meta(r["id"], groove=dict(v=VERSION)) and None, chords=lambda c, r: meta(r["id"], chords=["C"]) and None,
                 pitch=file(f"vocals-f0v{CONTOUR_V}.npy"), sections=table("INSERT INTO sections(track_id) VALUES (?)"), styles=table("INSERT INTO styles(track_id) VALUES (?)"),
                 drums=table("UPDATE tracks SET drums_done=1 WHERE id=?"), mixtape=table("INSERT INTO mixed VALUES (?)"),
                 clean=lambda c, r: vclean_file(r["id"]).write_bytes(b"") and None)
    con = DB.connect()
    con.execute("CREATE TABLE mixed (track_id INTEGER PRIMARY KEY)")
    con.commit()
    con.close()
    swap = lambda s: s._replace(make=step(s.name, leave[s.name]), can=lambda: True, **(dict(lacks=lambda c, r, m: not R._has(c, "mixed", r["id"])) if s.name == "mixtape" else {}))  # noqa: E731
    monkeypatch.setattr(R, "STEPS", tuple(swap(s) for s in R.STEPS))
    monkeypatch.setattr(R, "CLEAN", swap(R.CLEAN))

    def process_track(con, row, separate_mode, verbose, vocals, mashup=False):
        assert mashup
        here.did.append(("mine", row["id"]))
        if "mine" in here.fail:
            raise RuntimeError("no such luck")
        con.execute("UPDATE tracks SET status='done' WHERE id=?", (row["id"],))
        con.commit()
        return 1
    from digitalcrate import build, lyrics, notes, process, styles
    monkeypatch.setattr(process, "process_track", process_track)
    monkeypatch.setattr(process, "duplicate_of", lambda con, row: None)
    monkeypatch.setattr(styles, "tag_mined", lambda con, row: None)
    monkeypatch.setattr(notes, "run", lambda **k: here.did.append("notes"))
    monkeypatch.setattr(lyrics, "run", lambda **k: here.did.append("words"))
    monkeypatch.setattr(build, "build", lambda **k: here.did.append("page"))
    monkeypatch.setattr(R, "_free", lambda: None)
    return here


def test_one_import_makes_everything_for_every_tool(lib, capsys):
    I.ingest(str(lib.folder))
    songs = [t for n, t in (x for x in lib.did if isinstance(x, tuple)) if n == "mine"]
    assert sorted(songs) == [1, 2, 3]
    # song by song, each whole before the next; then the library's own; the slow cleaning when all else can be used
    assert lib.did == [(n, t) for t in songs for n in EVERY] + ["notes", "words", "page"] + [("clean", t) for t in songs]
    out = capsys.readouterr().out
    assert "INGEST TRACKS 1,2,3" in out and out.rstrip().endswith("INGEST DONE")
    assert R.behind(DB.connect()) == []


def test_added_again_a_song_gets_only_what_it_lacks(lib):
    I.ingest(str(lib.folder))
    (C.DATA_DIR / "stems" / "t2" / "tops.flac").unlink()
    lib.did.clear()
    I.ingest(str(lib.folder))
    assert [x for x in lib.did if isinstance(x, tuple)] == [("tops", 2)]
    lib.did.clear()
    assert R.run() == [] and not lib.did                              # nothing is behind: nothing is done, not even the page


def test_songs_whose_stems_were_kept_before_are_brought_up_to_date(lib):
    con = DB.connect()
    I.catalogue([lib.folder / f"{n}.wav" for n in (1, 2, 3)])
    R.STEPS[0].make(con, R._row(con, 2))                              # prepared for Mashup, never mined
    assert R.imported(con) == [2]                                     # the songs that are only in the folder are not touched
    (row, names), = R.behind(con)
    assert row["id"] == 2 and names[0] == "samples" and "stems" not in names and "clean" in names
    lib.did.clear()
    assert R.run() == [2]
    assert [x for x in lib.did if isinstance(x, tuple)] == [(n, 2) for n in EVERY if n != "stems"] + [("clean", 2)]


def test_a_step_that_fails_costs_nothing_else_and_is_tried_again(lib, capsys):
    lib.fail = {"chords"}
    I.ingest(str(lib.folder / "1.wav"))
    assert [n for n, _ in (x for x in lib.did if isinstance(x, tuple))] == EVERY + ["clean"]
    assert "chords: failed: no such luck" in capsys.readouterr().out
    con = DB.connect()
    assert con.execute("SELECT title FROM tracks").fetchone()[0] != "half done"            # what it had begun to write is taken back
    assert [names for _, names in R.behind(con)] == [["chords"]]
    lib.fail = set()
    lib.did.clear()
    R.run()
    assert ("chords", 1) in lib.did and ("mine", 1) not in lib.did and not R.behind(con)


def test_a_song_without_a_steady_beat_is_ready_without_stems(lib):
    lib.free = {1}
    I.ingest(str(lib.folder / "1.wav"))
    assert [n for n, _ in (x for x in lib.did if isinstance(x, tuple))] == ["mine", "stems", "sections", "styles", "drums", "mixtape"]
    assert not R.behind(DB.connect())                                 # looked, and nothing to make: it isn't looked at for ever


def test_a_song_that_cannot_be_mined_stops_nobody(lib):
    lib.fail = {"mine"}
    I.ingest(str(lib.folder))
    assert [x for x in lib.did if isinstance(x, tuple)] == [("mine", t) for t in (1, 2, 3)] and lib.did[-1] == "page"


def test_samples_only_leaves_the_rest_alone(lib, monkeypatch):
    from digitalcrate import process
    monkeypatch.setattr(process, "run", lambda *a, **k: lib.did.append(k.get("after")))
    I.ingest(str(lib.folder), rebuild=False, everything=False)
    assert lib.did == [None]


@pytest.fixture
def mined(lib, monkeypatch):
    """lib, with samples-only mining allowed (process_track without the stems)."""
    from digitalcrate import process

    def cut(con, row, separate_mode, verbose, vocals, mashup=False):
        lib.did.append(("mine", row["id"], mashup))
        con.execute("UPDATE tracks SET status='done' WHERE id=?", (row["id"],))
        con.commit()
        return 1
    monkeypatch.setattr(process, "process_track", cut)
    return lib


def test_samples_only_cuts_what_is_not_cut_yet_and_no_more(mined, capsys):
    I.ingest(str(mined.folder / "1.wav"), everything=False)
    assert mined.did == [("mine", 1, False), "page"]
    mined.did.clear()
    I.ingest(str(mined.folder), everything=False)                     # one is there already: it isn't cut again
    assert mined.did == [("mine", 2, False), ("mine", 3, False), "page"]
    mined.did.clear()
    I.ingest(str(mined.folder), everything=False)
    assert not mined.did and capsys.readouterr().out.rstrip().endswith("INGEST DONE")
    (row, names), *_ = R.behind(DB.connect())                         # and the rest can be made later
    assert "samples" not in names and {"stems", "drums"} <= set(names)


def test_what_it_costs_is_said_before_it_starts(mined):
    I.ingest(str(mined.folder), everything=False)
    con = DB.connect()
    con.execute("UPDATE tracks SET duration=60*id*2")                 # 2, 4 and 6 minutes
    con.execute("INSERT INTO samples (id, track_id, path) VALUES ('x', 3, 'V/x.wav')")
    con.execute("INSERT INTO favorites (path) VALUES ('V/x.wav')")
    con.commit()
    left = R.behind(con)
    assert [r["id"] for r, _ in left] == [3, 1, 2]                    # the song you keep a sample of first
    assert R.cost([(240, ["sections"])]) == dict(songs=1, secs=4 * R.COST["sections"][0], clean=0, gb=0)
    assert R.cost([(240, ["stems"])]) == R.cost([(240, ["stems", *R.OF_STEMS])])         # what is made of the stems is still to come too
    assert R.cost([(None, ["samples"])]) == R.cost([(R.TYPICAL * 60, ["samples"])])
    (every,) = R.offers(left)
    assert every["n"] == 3 and every["all"] and every["clean"] == 12 * R.COST["clean"][0]
    assert [(o["n"], o["all"]) for o in R.offers(left * 20)] == [(10, False), (50, False), (60, True)] and R.offers([]) == []
    of = lambda names, **k: R.cost([(60, names)], **k)["secs"]              # noqa: E731
    assert of(["samples"]) - of(["samples"], vocals="demucs") == R.ROFORMER and of(["samples", "stems"]) - of(["samples"]) < of(["stems"])  # (separated once)
    b = R.both([240, 240])
    assert b["samples"]["clean"] == 0 and b["samples"]["gb"] < b["all"]["gb"] and b["samples"]["secs"] < b["all"]["secs"] and b["all"]["songs"] == 2
    assert set(R.COST) == {"samples", "clean", *(s.name for s in R.STEPS)}


def test_only_so_many_are_brought_up_to_date(mined):
    I.ingest(str(mined.folder), everything=False)
    mined.did.clear()
    R.run([2, 1], limit=1)
    assert {t for _, t in (x for x in mined.did if isinstance(x, tuple))} == {2}
    assert {r["id"] for r, _ in R.behind(DB.connect())} == {1, 3}


@pytest.fixture
def jobs(mined, monkeypatch):
    """The server's jobs, written down and not started."""
    from digitalcrate import batches, serve
    monkeypatch.setattr(batches, "BATCH_DIR", C.DATA_DIR / "batches")
    monkeypatch.setattr(batches, "coverage", lambda: {})
    got = []
    monkeypatch.setattr(serve, "start_job", lambda kind, args, target: got.append((kind, args, target)) or "1")
    return got


def test_the_page_and_the_command_line_import_the_same_way(jobs, lib, monkeypatch):
    from digitalcrate import __main__ as M, serve
    assert serve.samples_only({}) is False and serve.samples_only(dict(make="all")) is False and serve.samples_only(dict(make="samples")) is True
    with pytest.raises(ValueError):
        serve.samples_only(dict(make="stems"))
    for x in ("", "  ", None, "--reprocess"):
        with pytest.raises(ValueError):
            serve.start_ingest(x)
    serve.start_ingest("a folder")
    serve.start_ingest(str(lib.folder), True)
    assert [a for _, a, _ in jobs] == [["a folder"], [str(lib.folder), "--samples-only"]] and jobs[1][2].endswith("samples only")
    monkeypatch.setattr(M, "_slot", lambda cmd: None)
    monkeypatch.setattr("sys.argv", ["digitalcrate", "ingest", *jobs[1][1]])
    M.main()
    assert [x[0] for x in lib.did if isinstance(x, tuple)] == ["mine"] * 3
    ids = C.DATA_DIR / "ids.json"
    ids.write_text("[1, 2]")
    lib.did.clear()
    monkeypatch.setattr("sys.argv", ["digitalcrate", "process", "--ids-file", str(ids), "--samples-only"])
    M.main()
    assert not lib.did                                                # (after a pause: those are cut already)


def test_bringing_songs_up_to_date_never_starts_without_saying_how_many(jobs, lib, monkeypatch):
    from digitalcrate import serve
    I.ingest(str(lib.folder), everything=False)
    for n in (None, 0, -1, True, "many", 2.5):
        with pytest.raises(ValueError):
            serve.start_ready(n)
    assert not jobs
    serve.start_ready(2)
    serve.start_ready("all")
    (kind, (flag, some), said), (_, (_, every), _) = jobs
    assert kind == "ready" and flag == "--ids-file" and len(json.loads(open(some).read())) == 2 and said.startswith("2 of")
    monkeypatch.setattr(R, "free_gb", lambda: 1.0)
    with pytest.raises(ValueError, match="1 GB are free"):
        serve.start_ready("all")
    assert len(jobs) == 2


def test_the_stems_on_file_are_used_instead_of_separating_again(lib):
    from digitalcrate.mix.prep import filed
    con = DB.connect()
    I.catalogue([lib.folder / "1.wav"])
    row = R._row(con, 1)
    assert filed(1, row["path"], SR) is None
    R.STEPS[0].make(con, row)
    got = filed(1, row["path"], SR)
    assert sorted(got) == ["bass", "drums", "other", "vocals"] and all(y.shape == (2, SR) and abs(y.mean() - 0.1) < 1e-3 for y in got.values())
    assert filed(1, row["path"], SR + 5) is None                      # of another length: another file
    import os
    import time
    os.utime(row["path"], (time.time() + 60,) * 2)
    assert filed(1, row["path"], SR) is None                          # the song's file is newer than its stems


def test_the_drums_are_split_once_for_the_tops_and_the_drum_hits(monkeypatch):
    from digitalcrate import percussion as P
    did = []
    monkeypatch.setattr(P, "_split", lambda d: did.append(1) or dict(kick=d))
    a, b = (np.full((2, 100), v, np.float32) for v in (0.1, 0.2))
    monkeypatch.setattr(P, "AGAIN", None)
    P.drumsep(a), P.drumsep(a)
    assert len(did) == 2                                              # by itself nothing is held in memory
    monkeypatch.setattr(P, "AGAIN", {})
    did.clear()
    assert P.drumsep(a)["kick"] is a and P.drumsep(a.copy())["kick"] is a and len(did) == 1 and not P.AGAIN
    P.drumsep(a), P.drumsep(b)
    assert len(did) == 3 and len(P.AGAIN) == 1                        # another song's: only the last is held
    monkeypatch.setattr(P, "AGAIN_MAX", 0)
    P.drumsep(b)
    assert len(did) == 4                                              # too long a song to hold


def test_every_step_is_asked_for_something_real():
    """Each step's name is one a user reads, and none is asked for when its model isn't there."""
    assert [s.name for s in R.STEPS] == EVERY[1:] and all(s.say and callable(s.can) for s in (*R.STEPS, R.CLEAN))
    assert not R.CLEAN.can()                                          # (the tests' songs are never run through the models)
