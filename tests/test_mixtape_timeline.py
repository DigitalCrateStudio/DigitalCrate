"""The Mixtape's timeline against sums done by hand, and reading and keeping a song's features, on made-up sound."""
import json
import sqlite3

import numpy as np
import pytest

from digitalcrate import config as C, keycheck
from digitalcrate.mixtape import evaluate, features, numbers as N, suggest, timeline
from digitalcrate.mixtape.timeline import Tempo
from tests.test_mixtape import chords, crate, song

FT = __import__("digitalcrate.mixtape.features", fromlist=["x"])


def at_bar(T, n, bar):
    """[bar, song second, beat, set second] of a bar of the n-th song."""
    return next(m for m in T["songs"][n]["markers"] if m[0] == bar)


def test_a_glide_takes_the_time_lives_does():
    t = Tempo([(0, 120), (16, 120), (48, 130), (80, 130)])
    n = 200000                       # the same added up beat by beat
    b = (np.arange(n) + 0.5) * 32 / n
    assert t.sec(48) - t.sec(16) == pytest.approx(float(np.sum(60 / (120 + 10 * b / 32)) * 32 / n), abs=1e-6)
    for x in (3.0, 20.0, 47.9, 60.0, 100.0, -4.0):
        assert t.beat(t.sec(x)) == pytest.approx(x, abs=1e-9)
    jump = Tempo([(0, 120), (8, 120), (8, 60), (16, 60)])
    assert jump.sec(8) == 4 and jump.sec(16) == 12 and jump.at(8) == 60


def test_two_songs_at_one_tempo_by_hand():
    F = crate((120, 0), (120, 0))
    r = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=96, into=8, bars=16)])
    T = timeline(r, F)
    # bar 96 of the first is at 192 s; bar 8 of the second comes in there, and it has 240 - 16 s left
    assert at_bar(T, 0, 96)[3] == 192 and at_bar(T, 1, 8)[3] == 192 and at_bar(T, 1, 8)[2] == 96 * 4
    assert T["length"] == pytest.approx(192 + 224) and T["songs"][0]["end"]["sec"] == pytest.approx(224)
    assert T["joins"][0]["end"]["sec"] == pytest.approx(224) and [t["at"] for t in T["tracklist"]] == [0.0, 208.0]


def test_a_join_between_two_tempos_by_hand():
    F = crate((120, 0), (124, 0))
    r = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=96, into=0, bars=16)])
    T, m = timeline(r, F), r["joins"][0]["tempo"]["meet"]
    assert m == pytest.approx((120 * 124) ** 0.5, abs=0.01)
    # 88 bars at 120, a glide over 8 bars, 16 at the meeting tempo, a glide over 8, the rest at 124
    glide = lambda a, b: 60 * 32 * np.log(b / a) / (b - a)
    start = 88 * 2 + glide(120, m)
    assert at_bar(T, 0, 96)[3] == pytest.approx(start, abs=1e-3) == at_bar(T, 1, 0)[3]
    assert at_bar(T, 1, 16)[3] == pytest.approx(start + 64 * 60 / m, abs=1e-3)
    assert at_bar(T, 1, 24)[3] == pytest.approx(start + 64 * 60 / m + glide(m, 124), abs=1e-3)
    assert at_bar(T, 1, 40)[3] - at_bar(T, 1, 32)[3] == pytest.approx(8 * 240 / 124, abs=1e-3)
    assert T["songs"][0]["most"] == pytest.approx(r["joins"][0]["tempo"]["change_a"], abs=0.1)


def test_the_two_songs_beat_together_all_through_a_join():
    F = crate((120, 0), (124, 0), (86, 0), (88, 0))
    T = timeline(evaluate(F, [1, 2]), F)
    a, b = ({round(m[2], 3): m[3] for m in s["markers"] if m[0] is not None} for s in T["songs"])
    both = set(a) & set(b)
    assert len(both) >= 9 and all(a[k] == b[k] for k in both)
    F = crate((88, 0), (172, 0))                                # one bar of the first is two of the second
    r = evaluate(F, [1, 2])
    T = timeline(r, F)
    assert r["joins"][0]["count"] == 0.5 and T["songs"][1]["count"] == 0.5
    x, i = r["joins"][0], r["joins"][0]["into"]
    assert at_bar(T, 1, i + 2)[2] - at_bar(T, 1, i)[2] == 4 and at_bar(T, 0, x["out"] + 1)[3] == at_bar(T, 1, i + 2)[3]


def test_an_odd_bar_keeps_its_length():
    d = np.full(120, 2.0)
    d[20] = 3.0
    F = {1: song(1, bars=np.r_[0, np.cumsum(d)][:-1])[1], 2: song(2)[1]}
    T = timeline(evaluate(F, [1, 2]), F)
    assert at_bar(T, 0, 21)[3] - at_bar(T, 0, 20)[3] == pytest.approx(3.0, abs=1e-3) and abs(T["songs"][0]["most"]) < 0.1


def test_joins_off_the_beat():
    F = crate((120, 0), (160, 0), dict(bpm=None), (100, 0))
    r = evaluate(F, [1, 2, 3, 4])
    T = timeline(r, F)
    assert [j["on"] for j in T["joins"]] == [False] * 3
    cut = T["joins"][0]
    assert cut["start"]["sec"] == T["songs"][0]["end"]["sec"] == T["songs"][1]["start"]["sec"]
    for s in T["songs"]:                                       # nobody is moved: each runs at its own tempo
        assert abs(s["most"]) < 0.01 and s["end"]["sec"] - s["start"]["sec"] == pytest.approx(s["end"]["song"] - s["start"]["song"], abs=1e-2)
    fade = T["joins"][1]
    assert fade["end"]["sec"] - fade["start"]["sec"] == pytest.approx(r["joins"][1]["secs"], abs=1.6)      # (moved onto a bar line)
    assert T["songs"][3]["start"]["beat"] % 1 == pytest.approx(0, abs=1e-3)
    assert T["length"] == max(s["end"]["sec"] for s in T["songs"])


def test_what_comes_before_the_first_bar_line_is_heard():
    F = {1: song(1, first=1.3)[1]}
    T = timeline(evaluate(F, [1]), F)
    assert T["songs"][0]["start"]["song"] == 0 and T["songs"][0]["start"]["sec"] == 0 and T["length"] == pytest.approx(240)
    assert at_bar(T, 0, 0)[3] == pytest.approx(1.3) and at_bar(T, 0, 0)[2] % 4 == 0


def test_time_only_goes_forward_and_a_saved_state_is_enough():
    rng = np.random.default_rng(1)
    F = crate(*[(float(rng.uniform(112, 128)), int(rng.integers(12))) for _ in range(10)])
    for mode in ("meet", "drift", "steady"):
        r = suggest(F, dict(mode=mode, tempo=5))
        T = timeline(json.loads(json.dumps(r)), F)
        for s in T["songs"]:
            m = np.array([x[1:] for x in s["markers"]])
            assert (np.diff(m, axis=0) > 0).all() and abs(s["most"]) <= 5.3
        assert (np.diff([t["at"] for t in T["tracklist"]]) > 0).all() and T["problems"] == []
        if mode == "steady":
            assert {round(p[2], 1) for p in T["tempo"]} == {r["bpm"]}
        saved = dict(songs=[dict(track=s["track"], semis=s["semis"], change=s["change"]) for s in r["songs"]], joins=r["joins"], limits=r["limits"], bpm=r["bpm"])
        assert timeline(saved, F)["length"] == pytest.approx(T["length"], abs=0.05)
    assert timeline(suggest({}), {})["length"] == 0


def test_a_song_that_leaves_before_it_is_in_is_reported():
    F = crate((120, 0), (120, 0), (120, 0))
    T = timeline(evaluate(F, [1, 2, 3], joins=[dict(a=1, b=2, out=96, into=40, bars=16), dict(a=2, b=3, out=48, into=0, bars=8)]), F)
    assert T["problems"][0]["track"] == 2


# ------------------------------------------------------------------ from sound, and kept

def clicks(bpm=120.0, secs=100, first=0.25):
    """A kick on every beat, louder on the first of four, over a held chord."""
    n = int(secs * C.SR)
    y = 0.05 * sum(np.sin(2 * np.pi * f * np.arange(n) / C.SR) for f in (261.63, 329.63, 392.0))
    t = np.arange(int(0.08 * C.SR)) / C.SR
    for k, b in enumerate(np.arange(first, secs - 0.2, 60 / bpm)):
        i = int(b * C.SR)
        y[i:i + len(t)] += (0.8 if k % 4 == 0 else 0.4) * np.sin(2 * np.pi * 60 * t) * np.exp(-t * 40)
    return np.stack([y, y]).astype(np.float32)


@pytest.fixture
def library(tmp_path, monkeypatch):
    data = tmp_path / "_data"
    data.mkdir()
    con = sqlite3.connect(data / "samples.sqlite")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE tracks (id INTEGER PRIMARY KEY, path TEXT, artist TEXT, title TEXT, duration REAL, tempo_ok INT, key TEXT, scale TEXT)")
    con.executemany("INSERT INTO tracks VALUES (?,?,?,?,?,?,?,?)", [
        (1, "a.wav", "A", "One", 100, 1, "C", "major"), (2, "gone.wav", "B", "Two", 100, 1, None, None), (3, "long.wav", "B", "Three", 9999, 1, None, None)])
    con.commit()
    monkeypatch.setattr(C, "DATA_DIR", data)
    monkeypatch.setattr(C, "MUSIC_ROOT", tmp_path)
    (tmp_path / "a.wav").write_bytes(b"x")
    reads = []
    from digitalcrate import audio
    monkeypatch.setattr(audio, "decode", lambda p, sr=C.SR: reads.append(p) or clicks())
    monkeypatch.setattr(FT, "bar_lines", lambda y, known_free=False: (0.25 + np.arange(49) * 2.0, 4, "beat_this"))
    monkeypatch.setattr(keycheck, "song_chords", lambda tid, path, y=None: chords(0, 0, 100))
    return con, reads, data, tmp_path


def test_a_song_is_read_once_and_again_when_its_file_changes(library):
    import os
    con, reads, data, root = library
    F, bad = features([1, 2, 3, 9], con)
    assert set(F) == {1} and set(bad) == {2, 3, 9} and "30 minutes" in bad[3] and "can't be read" in bad[2]
    f = F[1]
    assert f["tempo"]["bpm"] == 120 and f["tempo"]["from"] == "beat_this" and f["key"]["start"]["name"] == "C" and f["title"] == "One"
    assert f["ins"][0]["drums"] > 0.5 and (data / "mixtape" / "1.json").exists() and [p.name for p in data.iterdir() if p.is_dir()] == ["mixtape"]
    con.execute("UPDATE tracks SET title='Uno'")
    again, _ = features([1], con, fixes={1: dict(count=0.5)})
    assert len(reads) == 1 and again[1]["title"] == "Uno" and again[1]["tempo"]["bpm"] == pytest.approx(60, abs=0.1)
    os.utime(root / "a.wav", (1, 1))
    assert features([1], con, only_cached=True) == ({}, {1: "not read yet"})
    features([1], con)
    assert len(reads) == 2


def test_a_broken_file_on_disk_is_read_again(library):
    con, reads, data, _ = library
    (data / "mixtape").mkdir()
    (data / "mixtape" / "1.json").write_text("{half")
    assert 1 in features([1], con)[0] and len(reads) == 1


def test_the_command_line(library, monkeypatch, capsys):
    from digitalcrate.mixtape import __main__ as M
    F = crate((120, 0), (122, 0), (150, 0))
    monkeypatch.setattr(M, "features", lambda ids, progress=None: ({t: F[t] for t in dict.fromkeys(ids) if t in F}, {t: "not in the library" for t in ids if t not in F}))
    M.main(["1", "2", "3", "9"])
    out = capsys.readouterr()
    assert "Not placed (1)" in out.out and "Easy" in out.out and "song 9 left out" in out.err
    M.main(["1", "2", "3", "--json", "--first", "2"])
    d = json.loads(capsys.readouterr().out)
    assert d["plan"]["order"][0] == 2 and d["timeline"]["length"] > 0
    M.main(["1", "2", "3", "--groups"])
    M.main(["3", "--bridge", "1", "2"])
    with pytest.raises(SystemExit):
        M.main(["1", "2", "--lock", "1,2", "--lock", "2,1"])


def test_the_numbers_are_in_order():
    assert list(N.FIFTHS) == sorted(N.FIFTHS) and list(N.SEMIS) == sorted(N.SEMIS) and N.CUT > N.WORDS[1][0] and N.KEY <= N.KEY_MOST


# ------------------------------------------------------------------ bars that go round

def test_bars_that_go_round_by_hand():
    F = crate((120, 0), (120, 0))
    j = dict(a=1, b=2, out=80, into=0, bars=32, loop={"side": "b", "from": 4, "bars": 4, "times": 5})
    T = timeline(evaluate(F, [1, 2], joins=[j]), F)
    b = T["songs"][1]
    # bars 0 to 8, then 4 to 8 four times more: bar 8 follows at bar 24 of the overlap, and the song is 16 bars longer
    m = b["markers"]
    assert len(b["parts"]) == 5 and [m[a][0] for a, _ in b["parts"]] == [0, 4, 4, 4, 4] and [m[z][0] for _, z in b["parts"][:4]] == [8] * 4
    assert all(m[z][2:] == m[z + 1][2:] for _, z in b["parts"][:4])                # each picks up on the beat the last ends on
    assert next(x[3] for x in m if x[0] == 9) == 160 + (9 + 16) * 2 and T["length"] == pytest.approx(160 + 240 + 32)
    assert T["joins"][0]["end"]["sec"] == 160 + 64 and T["problems"] == [] and abs(b["most"]) < 0.01
    assert len(T["songs"][0]["parts"]) == 1

    j = dict(a=1, b=2, out=88, into=0, bars=32, loop={"side": "a", "from": 88, "bars": 8, "times": 4})
    T = timeline(evaluate(F, [1, 2], joins=[j]), F)
    a = T["songs"][0]
    assert len(a["parts"]) == 4 and a["end"]["bar"] == 96 and a["end"]["sec"] == 88 * 2 + 64 == T["joins"][0]["end"]["sec"]


def test_going_round_while_the_tempo_moves_and_with_a_join_at_each_end():
    F = crate((120, 0), (124, 0), (121, 0))
    js = [dict(a=1, b=2, out=80, into=0, bars=32, loop={"side": "b", "from": 0, "bars": 8, "times": 3}),
          dict(a=2, b=3, out=100, into=8, bars=16, loop={"side": "a", "from": 100, "bars": 4, "times": 4})]
    r = evaluate(F, [1, 2, 3], joins=js)
    T = timeline(json.loads(json.dumps(r)), F)
    b = T["songs"][1]
    assert len(b["parts"]) == 3 + 3 and T["problems"] == []
    assert (np.diff([x[3] for x in b["markers"]]) >= 0).all() and T["joins"][1]["end"]["beat"] - T["joins"][1]["start"]["beat"] == 64
    assert next(x for x in b["markers"] if x[0] == 100)[3] == T["joins"][1]["start"]["sec"] == T["songs"][2]["start"]["sec"]
    assert b["end"]["sec"] == T["joins"][1]["end"]["sec"] and abs(b["most"]) < 1.7


def test_a_glide_is_eight_of_the_songs_own_bars_whatever_came_before():
    F = crate((124, 0), (126, 0), (62, 0), (128, 0))
    for order in ([1, 2], [3, 1, 2], [4, 3, 1, 2], [1, 2, 3, 4]):
        T = timeline(evaluate(F, order), F)
        for n, j in enumerate(T["joins"]):
            for side, s, k in (("a", T["songs"][n], j["start"]["beat"]), ("b", T["songs"][n + 1], j["end"]["beat"])):
                f = F[s["track"]]
                assert j["glide"][side] == pytest.approx(8 * s["bar"]) and s["bar"] == 4 * s["count"]
                line = Tempo([(b, v) for b, _, v in T["tempo"]])
                far = k - j["glide"][side] if side == "a" else k + j["glide"][side]
                assert line.at(far) / s["count"] == pytest.approx(f["tempo"]["bpm"], abs=0.01)      # (its own tempo there, on its way before)
                assert abs(line.sec(far) - line.sec(k)) == pytest.approx(8 * 240 / f["tempo"]["bpm"], rel=0.03)
    assert any(s["count"] != 1 for s in T["songs"])
    waltz = {1: song(1, bpm=120, meter=3)[1], 2: song(2, bpm=123, meter=3)[1]}
    assert timeline(evaluate(waltz, [1, 2]), waltz)["joins"][0]["glide"] == dict(a=24, b=24)


def test_style_fingerprints_come_from_the_library(library):
    con, reads, data, _ = library
    assert features([1], con)[0][1]["style"] is None                               # no such table
    con.execute("CREATE TABLE styles (track_id INTEGER PRIMARY KEY, top TEXT, probs BLOB, emb BLOB)")
    rng = np.random.default_rng(0)
    put = lambda t: con.execute("INSERT INTO styles VALUES (?, ?, NULL, ?)", (t, '[["Jazz---Bop", 0.8]]', rng.normal(size=1280).astype(np.float16).tobytes()))
    put(1)
    assert features([1], con)[0][1]["style"] is None                               # too few songs to say what is far
    for t in range(2, 80):
        put(t)
    s = features([1], con)[0][1]["style"]
    assert s["family"] == "Jazz" and len(s["scale"]) == 2 and s["scale"][0] < s["scale"][1]
    assert json.loads(json.dumps(s)) == s and s == features([1], con)[0][1]["style"] and len(reads) == 1


def test_reading_only_what_is_on_file_writes_nothing(library):
    con, reads, data, _ = library
    con.execute("CREATE TABLE styles (track_id INTEGER PRIMARY KEY, top TEXT, probs BLOB, emb BLOB)")
    for t in range(80):
        con.execute("INSERT INTO styles VALUES (?, '[]', NULL, ?)", (t, np.random.default_rng(t).normal(size=1280).astype(np.float16).tobytes()))
    assert features([1], con, only_cached=True) == ({}, {1: "not read yet"})
    assert not (data / "mixtape").exists() and not reads


def test_whose_beat_1_it_is():
    from digitalcrate.beat1 import nearest
    from digitalcrate.mixtape.downbeat import falls, on, settle
    bars = 0.5 + 2.0 * np.arange(60)
    at = lambda k, n=20: bars[5:5 + n] + 0.5 * k
    assert falls(bars, 4, np.r_[at(1), at(1.5), at(0, 3)]).tolist() == [3, 20, 0, 0]
    said = lambda other, own=(), starts=(): settle(bars, 4, dict(other=[other, other + 40], own=own), starts)
    ours, not_ours = [at(0, 8)] * 3, [at(0, 8), at(0, 8), np.r_[at(0, 5), at(2, 5)]]
    assert settle(bars, 4, None) == (0, True)                                        # not asked yet: nothing against it
    assert said(at(0), ours) == (0, True) and said(at(0), [at(2, 8), at(2, 8), at(0, 8)]) == (0, True) and said(at(0), [at(2, 8)] * 3) == (0, False)
    assert said(at(2), not_ours) == (2, False)                                       # another one, sure of it, and ours not sure of its own
    assert said(at(2), ours) == (0, False)                                           # (ours is as sure: it stays, to be checked)
    assert said(at(2), not_ours, at(0, 8)) == (0, False) and said(at(2), not_ours, at(2, 8)) == (2, False)      # (the song's parts settle it)
    assert settle(bars, 4, dict(other=[at(2), []], own=not_ours)) == settle(bars, 4, dict(other=[at(2), at(1)], own=not_ours)) == (0, False)      # both passages must say it
    split = np.r_[at(2, 12), at(0, 10)]
    assert said(split, ours) == (0, True) and said(split, not_ours) == (0, False) and said(at(2, 5), not_ours) == (0, False)      # it can't say
    assert np.allclose(on(bars, 3, 4, 200), bars + 1.5) and len(on(bars, 3, 4, 119.0)) == 59
    odd = np.r_[bars[:30], bars[30:] + 1.0]                                          # (a bar of six beats: a beat on is a beat on there too)
    assert np.allclose(on(odd, 1, 4, 500) - odd, 0.5)
    assert [nearest(bars, 4, 40.5 + 0.5 * k) for k in range(5)] == [0, 1, 2, 3, 0]


def test_a_song_whose_beat_1_moves_keeps_its_phrases_and_its_loops():
    from digitalcrate.mixtape.features import derive
    d, f = song(1, 120, voice=0.0, seams=0.95)
    g = derive(d, dict(beat1=100.5))                                                 # (its bars are 2 s, from 0: a beat on)
    assert g["beat1"] == dict(moved=1, by="you", sure=True) and g["phase"] == f["phase"] and np.allclose(np.array(g["bars"]), np.array(f["bars"][:len(g["bars"])]) + 0.5)
    assert g["rows"]["seams"] and any(r["loop"] for r in f["ins"]) == any(r["loop"] for r in g["ins"])
    assert [(r["bar"], r["bars"]) for r in g["ins"]] == [(r["bar"], r["bars"]) for r in f["ins"]]
    assert derive(song(1, None)[0])["beat1"] is None
