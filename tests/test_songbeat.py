"""The beat of a song in which none was found, set by you (digitalcrate/songbeat.py): made-up songs without drums, on a clock and off one."""
import json

import numpy as np
import pytest

from digitalcrate import beat1 as B1
from digitalcrate import songbeat as SB
from test_fix_srv import server  # noqa: F401 (a running server)

SR = 44100
RNG = np.random.default_rng


def sung(bpm, secs=120.0, first=0.4, late=0.18, clock=True, seed=1, stress=False):
    """Soft notes on some of the beats and halves of them, each `late` after its beat and not quite even; clock False: at any time at all;
    stress: on most beats and few halves."""
    rng, y = RNG(seed), np.zeros(int(secs * SR), np.float32)
    beat = 60 / bpm
    at = first + late + np.arange(int((secs - 2) / beat * 2)) * beat / 2
    at = at[rng.random(len(at)) < (np.where(np.arange(len(at)) % 2, 0.2, 0.8) if stress else 0.45)] if clock else np.sort(rng.uniform(0, secs - 2, len(at) // 2))
    for x in at + rng.normal(0, 0.02, len(at)):
        n = int(rng.uniform(0.2, 0.5) * SR)
        i = int(max(0, x) * SR)
        t = np.arange(n) / SR
        y[i:i + n] += (0.25 * np.sin(2 * np.pi * rng.choice([220, 262, 330, 392]) * t) * np.minimum(1, t / 0.015) * np.exp(-5 * t))[:len(y) - i].astype(np.float32)
    return np.stack([y, y])


def taps(bpm, n=16, start=20.4, off=0.02, seed=2):
    return (start + np.arange(n) * 60 / bpm + RNG(seed).normal(off, 0.03, n)).tolist()


def test_taps_forgive_what_hands_do():
    exact = (10 + np.arange(16) * 0.5).tolist()
    per, at, se, n = SB.line(exact)
    assert per == pytest.approx(0.5) and at % 0.5 == pytest.approx(0) and n == 16 and se < 0.001
    missed = exact[:5] + exact[6:9] + exact[10:]
    assert SB.line(missed)[0] == pytest.approx(0.5)
    assert SB.line(exact[:6] + [exact[5] + 0.06] + exact[6:])[0] == pytest.approx(0.5, abs=1e-3)          # (one tap was two)
    stray = exact[:7] + [exact[7] + 0.16] + exact[8:]
    assert SB.line(stray)[0] == pytest.approx(0.5, abs=1e-3) and SB.line(stray)[3] == 15
    assert SB.line([1, 1.9, 2.8, 3.7, 4.6] + exact)[0] == pytest.approx(0.5)                              # (begun again after a pause)
    for bad in ([1, 2, 3], [], [1.0, 1.05, 1.1, 1.15, 1.2]):
        with pytest.raises(ValueError):
            SB.line(bad)


@pytest.mark.parametrize("bpm", (80, 96.0, 100.72, 120))
def test_the_song_settles_a_tempo_and_nothing_else(bpm):
    from digitalcrate.audio import to_mono22
    y = sung(bpm)
    hands = taps(bpm)
    got = SB.tempo_of(hands, SB.attacks(to_mono22(y)))
    assert got["by"] == "song" and abs(got["bpm"] / bpm - 1) * 120 < 0.13 and got["taps"] >= 14
    beat = 60 / bpm
    away = (got["first"] - 20.4 + beat / 2) % beat - beat / 2
    assert (got["first"] - 20.42 + 2 * beat) % (4 * beat) == pytest.approx(2 * beat, abs=0.04)      # (the first tap is a one)
    assert abs(away - 0.02) < 0.04                              # (on your taps, though every note comes 180 ms after its beat)


def test_a_song_off_any_clock_leaves_your_taps_alone():
    from digitalcrate.audio import to_mono22
    e = SB.attacks(to_mono22(sung(90, clock=False)))
    for seed in range(4):
        hands = taps(90, seed=seed)
        got = SB.tempo_of(hands, e)
        assert got["by"] == "taps" and got["bpm"] == round(60 / SB.line(hands)[0], 1)


def test_a_song_that_shows_its_tempo_says_it_and_no_other_does():
    from digitalcrate.audio import to_mono22
    near = lambda a, b: min(abs(a / b * r - 1) for r in (1, 2, 0.5)) < 0.002
    said = lambda *a, **k: [x["bpm"] for x in SB.seems(SB.attacks(to_mono22(sung(*a, **k))))]
    for bpm in (78, 100.72):
        assert len(got := said(bpm, stress=True)) == 1 and near(got[0], bpm)
    for bpm, seed in ((104, 1), (104, 3), (118, 2), (78, 1)):                  # (as many notes between the beats as on them: two may fit, and the right one is there)
        got = said(bpm, seed=seed)
        assert 1 <= len(got) <= 2 and got == sorted(got) and any(near(x, bpm) for x in got), (bpm, got)
    for seed in range(4):
        assert said(90, clock=False, seed=seed) == []
    assert said(78, secs=30, stress=True) == []                                # (too short to be sure of anything)


def test_bars_are_even_and_start_in_the_song():
    b = SB.laid(dict(bpm=120, first=5.5), 60)
    assert b[0] == pytest.approx(1.5) and np.allclose(np.diff(b), 2) and b[-1] < 60
    assert SB.laid(dict(bpm=120, first=-0.02), 60)[:2] == pytest.approx([0, 1.98])       # (a hair before the start: the start)
    assert SB.laid(dict(bpm=120, first=0.0), 60)[0] == 0


@pytest.fixture
def lib(stems_scratch, tmp_path, monkeypatch):
    """A library of three songs on file, none with a beat; what would take a model is made up."""
    from digitalcrate import audio, config as C, db, keycheck, models, serve
    for m, k, v in ((db, "DB_PATH", tmp_path / "t.sqlite"), (C, "DB_PATH", tmp_path / "t.sqlite"), (db, "DATA_DIR", tmp_path), (C, "DATA_DIR", tmp_path), (C, "LIB_ROOT", tmp_path)):
        monkeypatch.setattr(m, k, v)
    monkeypatch.setattr(stems_scratch, "connect", db.connect)
    con = db.connect()
    songs = {1: sung(96), 2: sung(80, seed=5), 3: sung(120, secs=20)}
    for t, title in ((1, "Night Bus"), (2, "Paper Boats"), (3, "Short One")):
        (tmp_path / f"{t}.flac").write_bytes(b"song %d" % t)
        con.execute("INSERT INTO tracks(id,path,artist,title,status,tempo_ok,key,scale) VALUES(?,?,'Ada Quill',?,'done',0,'A','minor')", (t, str(tmp_path / f"{t}.flac"), title))
        con.execute("INSERT INTO song_steps VALUES(?,'stems')", (t,))
    con.commit()
    monkeypatch.setattr(keycheck, "song_file", lambda p: __import__("pathlib").Path(p))
    monkeypatch.setattr(audio, "decode", lambda p, *a, **k: songs[int(__import__("pathlib").Path(p).stem)])
    monkeypatch.setattr(models, "clap", lambda: type("C", (), {"embed_audio": staticmethod(lambda xs: np.ones((len(xs), 512), np.float32))})())
    apart = []
    monkeypatch.setattr(models, "separate", lambda y, *a, **k: apart.append(1) or dict(drums=y * 0.1, bass=y * 0.2, vocals=y * 0.5, other=y * 0.2))
    monkeypatch.setattr(stems_scratch, "make_tops", lambda *a, **k: None)
    monkeypatch.setattr(stems_scratch, "make_chords", lambda *a, **k: None)
    monkeypatch.setattr(stems_scratch, "contour", lambda *a, **k: None)
    jobs = []
    monkeypatch.setattr(serve, "start_job", lambda kind, args, target: jobs.append((kind, args, target)) or str(len(jobs)))
    monkeypatch.setattr("digitalcrate.batches.BATCH_DIR", tmp_path / "batches")
    SB._HEARD.clear()
    stems_scratch.apart, stems_scratch.jobs = apart, jobs
    yield stems_scratch
    SB._HEARD.clear()


def ready(lib, t):
    """What the job does for a song."""
    from digitalcrate import db
    con = db.connect()
    return lib.prepare_track(con, con.execute("SELECT * FROM tracks WHERE id=?", (t,)).fetchone())


def test_a_song_without_a_beat_comes_in_with_yours_and_goes_again(lib):
    from digitalcrate import db
    looked = lambda: {r[0] for r in db.connect().execute("SELECT track_id FROM song_steps WHERE step='stems'")}
    assert ready(lib, 1) is None and [s["title"] for s in SB.missing(db.connect())] == ["Night Bus", "Paper Boats", "Short One"]
    a = SB.about(dict(id="1"))
    assert (a["yours"], a["found"], a["used"], a["where"]) == (None, "Am", [], "all") and set(a["at"]) == {"tap", "start", "middle", "end"}
    got = SB.keep(dict(id=1, bpm=96, first=0.4))
    assert got["yours"] == dict(bpm=96.0, first=0.4, voice=False) and got["job"] == "1" and lib.jobs[0][0] == "ready" and "Night Bus" in lib.jobs[0][2]
    assert json.loads(open(lib.jobs[0][1][1]).read()) == [1] and looked() == {2, 3}
    m = ready(lib, 1)
    assert m["bpm"] == 96 and np.allclose(m["bars"], SB.laid(dict(bpm=96, first=0.4), 120)) and m["yours"]["bpm"] == 96 and m["stems"] == list(lib.STEMS)
    assert 1 in lib.library() and [s["track"] for s in SB.missing(db.connect())] == [2, 3] and len(lib.apart) == 1
    # another tempo: from the stems it has
    SB.keep(dict(id=1, bpm=96.5, first=0.4))
    assert 1 not in lib.library() and ready(lib, 1)["bpm"] == 96.5 and len(lib.apart) == 1
    # nothing changed: it stays as it is
    SB.keep(dict(id=1, bpm=96.5, first=0.4))
    assert 1 in lib.library()
    assert SB.keep(dict(id=1, bpm=None))["yours"] is None
    assert 1 not in lib.library() and looked() == {1, 2, 3} and ready(lib, 1) is None


def test_a_voice_alone_isnt_taken_apart_and_a_key_is_yours_to_say(lib):
    SB.keep(dict(id=2, bpm=80, first=0.4, voice=True, key="F#m"))
    m = ready(lib, 2)
    assert m["stems"] == ["vocals"] and not lib.apart and (m["pc"], m["scale"], m["camelot"]) == (6, "minor", "11A")


def test_what_cant_be_is_said(lib):
    for bad, say in ((dict(id=3, bpm=120, first=0), "9 bars"), (dict(id=1, bpm=20, first=0), "from 40 to 250"), (dict(id=1, bpm=True, first=0), "from 40"),
                     (dict(id=1, bpm=96, first=500), "inside the song"), (dict(id=1, bpm=96, first=float("nan")), "inside the song"), (dict(id=1, bpm=96, first=0, key="H"), "not a key"),
                     (dict(id=77, bpm=96, first=0), "not in the library"), (dict(bpm=96), "should be a song")):
        with pytest.raises(ValueError, match=say):
            SB.keep(bad)
    assert SB.yours(1) is None and not lib.jobs


def test_a_song_whose_beat_was_found_is_never_touched(lib):
    """The pins: the very same tempo and bars come out, and the panel is not for it."""
    tk, bars = dict(bpm=100.0, pc=0, scale="major", camelot="8B", tempo_ok=True), np.arange(20) * 2.4
    got = SB.apply(1, tk, bars, 60)
    assert got[0] is tk and got[1] is bars and SB.grid(1) == {}
    y = sung(100, secs=50)
    m = lib.prepare_track(None, dict(id=1, path="/nowhere.flac", artist="A", title="T", policy="source", genre=""),
                          have=dict(tk=tk, bars=bars, stems=dict.fromkeys(lib.STEMS, y)))
    assert "yours" not in m and m["bars"] == bars.round(4).tolist()
    for call in (SB.about, lambda r: SB.keep(dict(r, bpm=90, first=0))):
        with pytest.raises(ValueError, match="was found"):
            call(dict(id=1))


def test_what_only_the_mixtape_finds_unsteady_is_set_for_it_alone(lib, monkeypatch):
    from digitalcrate.mixtape import web
    bars = np.arange(20) * 2.4
    have = dict(tk=dict(bpm=100.0, pc=0, scale="major", camelot="8B", tempo_ok=True), bars=bars, stems=dict.fromkeys(lib.STEMS, sung(100, secs=50)))
    lib.prepare_track(None, dict(id=1, path="/nowhere.flac", artist="A", title="T", policy="source", genre=""), have=have)
    monkeypatch.setattr(web, "known", lambda t: dict(beat1=dict(moved=0)))
    with pytest.raises(ValueError, match="was found"):
        SB.about(dict(id=1))
    monkeypatch.setattr(web, "known", lambda t: dict(beat1=None))
    B1.correct(1, beat1=4.8)
    got = SB.keep(dict(id=1, bpm=96, first=0.4))
    assert got["where"] == "mixtape" and got["yours"]["bpm"] == 96 and got["job"] is None and SB.grid(1) == dict(bpm=96.0, first=0.4, meter=4)
    assert SB.yours(1) is None and lib.library()[1]["bars"] == bars.round(4).tolist() and lib.library()[1]["one"] == 0 and B1.secs() == {1: 4.8}
    assert SB.keep(dict(id=1, bpm=None))["yours"] is None and SB.grid(1) == {} and 1 in lib.library()


def test_over_the_wire(lib, server):  # noqa: F811
    ask = lambda *a: (lambda r: (r[0], json.loads(r[2])))(server(*a))
    assert [s["track"] for s in ask("GET", "/api/song/nobeat")[1]["songs"]] == [1, 2, 3]
    assert len(ask("POST", "/api/stems/library", {})[1]["nobeat"]) == 3
    r = ask("POST", "/api/song/tapped", dict(id=1, taps=taps(96)))[1]
    assert r["bpm"] == 96 and r["by"] == "song"
    s = ask("POST", "/api/song/stretch", dict(id=1, at="end"))[1]
    assert s["secs"] == pytest.approx(14, abs=0.1) and 100 < s["from"] < 107 and server("GET", "/" + s["url"])[2][:4] == b"RIFF"
    assert ask("POST", "/api/song/beat", dict(id=1, bpm=96, first=0.4))[1]["yours"]["bpm"] == 96
    assert ask("GET", "/api/song/beat?id=1")[1]["yours"]["first"] == 0.4
    r = ask("POST", "/api/song/tapped", dict(id=1, taps=taps(96), bpm=95.5))[1]                     # (typed: never changed)
    assert r["bpm"] == 95.5 and r["by"] == "typed" and abs(r["first"] - 20.42) < 0.06
    assert ask("POST", "/api/song/stretch", dict(id=1, at="x"))[0] == 400 and ask("POST", "/api/song/tapped", dict(id=1, taps=["a"]))[0] == 400


def test_the_mixtape_lays_the_same_bars(lib):
    from digitalcrate.mixtape.features import derive
    from test_mixtape import song
    B1.correct(1, bpm=100.0, first=0.3, meter=4)
    f = derive(song(bpm=None, meter=3)[0], SB.grid(1))
    n = len(f["bars"])
    assert f["tempo"]["bpm"] == 100 and f["tempo"]["from"] == "you" and f["bars"] == pytest.approx(SB.laid(SB.yours(1), 2.4 * n + 0.2)[:n].tolist(), abs=2e-3)


def test_a_beat_that_saved_mixes_rest_on_stays(lib):
    """A saved mix never sounds different by itself."""
    from digitalcrate import db
    SB.keep(dict(id=1, bpm=96, first=0.4))
    ready(lib, 1)
    lib.save_mix("Slow morning", dict(slots=dict(v=dict(stem="vocals", track=1, bar0=8, n=4))))
    lib.save_mix("Other", dict(slots=dict(v=dict(stem="vocals", track=2, bar0=8, n=4), o=dict(sample="stem:2:vocals:4:1"))))
    lib.save_mix("Chopped", dict(slots=dict(c=dict(loops=[dict(track=1, bar0=2)]), o=dict(sample="stem:1:vocals:4:1"))))
    assert SB._used(1) == SB.about(dict(id=1))["used"] == ["Chopped", "Slow morning"] and SB._used(2) == ["Other"] and SB._used(3) == []
    for change in (dict(bpm=97, first=0.4), dict(bpm=96, first=0.9), dict(bpm=96, first=0.4, voice=True), dict(bpm=96, first=0.4, key="Dm"), dict(bpm=None)):
        with pytest.raises(ValueError, match="“Chopped” and 1 more, and would sound different"):
            SB.keep(dict(id=1, **change))
    assert SB.yours(1) == dict(bpm=96.0, first=0.4, voice=False) and 1 in lib.library()
    SB.keep(dict(id=1, bpm=96, first=0.4))                       # (nothing new: fine)
    con = db.connect()
    con.execute("DELETE FROM stem_mixes")
    con.execute("INSERT INTO mash_layers(name, key, part) VALUES('Voice in the hall', 'k', ?)", (json.dumps(dict(track=1, stem="vocals", bar0=4)),))
    con.commit()
    assert SB._used(1) == ["Voice in the hall"]
    con.execute("DELETE FROM mash_layers")
    con.execute("INSERT INTO mixtapes(name, state) VALUES('Late', ?)", (json.dumps(dict(songs=[3, 1], aside=[2])),))
    con.commit()
    assert SB.about(dict(id=1))["tapes"] == ["Late"] and SB._tapes(2) == []
    with pytest.raises(ValueError, match="“Late”, and would"):
        SB.keep(dict(id=1, bpm=97, first=0.4))


def test_taps_that_dont_say_yet_give_no_tempo():
    """A middle gap of a beat and a half, with a few taps left out, would come out at two thirds of the tempo."""
    got = SB.tempo_of([0.008, 1.501, 2.256, 3.705], np.ones(20000, np.float32))
    assert got == dict(bpm=None, first=None, by="more", taps=got["taps"])
