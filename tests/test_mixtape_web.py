"""What the Mixtape page asks the server (mixtape/web.py, work.py, saved.py), on made-up songs in a scratch library."""
import json
import sys
import threading
import time

import numpy as np
import pytest
import soundfile as sf

from digitalcrate import cachecap, config as C, db
from digitalcrate.mixtape import web as W, work
from tests.test_fix_srv import server  # noqa: F401
from tests.test_mixtape import song

FE = sys.modules["digitalcrate.mixtape.features"]
SECS = 128.0
SONGS = {1: ("Bára", "First", "Alpha", 120, 0), 2: ("Bára", "First", "Beta", 122, 7), 3: ("Coil Sisters", "Second", "Gamma", 121, 0),
         4: ("Coil Sisters", "Second", "Delta", 123, 7), 5: ("Dune", "", "Epsilon", 124, 2), 6: ("", "", "", 120, 0)}


def until(ok, secs=10):
    t = time.time()
    while not ok():
        assert time.time() - t < secs, "waited too long"
        time.sleep(0.01)


@pytest.fixture(scope="module")
def sounds(tmp_path_factory):
    """A click on every beat over a soft chord, per song."""
    d, sr = tmp_path_factory.mktemp("songs"), 22050
    t = np.arange(int(SECS * sr)) / sr
    for n, (*_, bpm, key) in SONGS.items():
        y = 0.08 * sum(np.sin(2 * np.pi * 220 * 2 ** ((key + k) / 12) * t) for k in (0, 4, 7))
        beat = t % (60 / bpm)
        sf.write(d / f"{n}.wav", y + 0.5 * np.sin(2 * np.pi * 1500 * beat) * np.exp(-beat * 200), sr)
    return d


@pytest.fixture
def lib(tmp_path, monkeypatch, sounds):
    """A library of the six songs: nothing read yet. lib.read(ids): as if they had been. lib.made: the songs read by the reader."""
    root, music = tmp_path / "lib", tmp_path / "music"
    music.mkdir()
    for k, v in dict(LIB_ROOT=root, DATA_DIR=root / "_data", DB_PATH=root / "_data" / "samples.sqlite", MUSIC_ROOT=music).items():
        monkeypatch.setattr(C, k, v)
    monkeypatch.setattr(db, "DATA_DIR", C.DATA_DIR)
    monkeypatch.setattr(db, "DB_PATH", C.DB_PATH)
    con = db.connect()
    for n, (artist, album, title, *_) in SONGS.items():
        (music / f"{n}.wav").hardlink_to(sounds / f"{n}.wav")
        con.execute("INSERT INTO tracks(id, path, artist, album, title, duration, policy) VALUES (?,?,?,?,?,?,?)",
                    (n, f"{n}.wav", artist or None, album, title or None, SECS, "reference" if n == 3 else "source"))
    con.commit()
    con.close()

    class Lib:
        made, slow = [], threading.Event()

        def read(self, *ids):
            FE.features(ids)
            self.made.clear()

        def file(self, n):
            return music / f"{n}.wav"
    here = Lib()
    here.made = []
    here.slow.set()

    def make(row, secs):
        here.slow.wait(10)
        here.made.append(row["id"])
        *_, bpm, key = SONGS[row["id"]]
        try:
            mtime = here.file(row["id"]).stat().st_mtime
        except OSError:
            raise FE.Unreadable("its file can't be read") from None
        d = dict(song(bpm=None if row["id"] == 5 else bpm, key=key, secs=SECS)[0], v=FE.VERSION, id=row["id"], mtime=mtime, ones=None)
        d["curve"]["bands"] = [[-20.0] * int(SECS), [-14.0] * int(SECS), [-26.0] * int(SECS)]
        if row["id"] == 4:                                  # (where it sings, and its parts)
            d.update(secs=[[0, 20, "intro"], [20, 60, "verse"], [60, 90, "verse"], [90, SECS, "inst"]])
            d["beat"]["voice"] = [float(10 <= b < 40) for b in range(len(d["beat"]["alike"]))]
        f = FE._file(row["id"])
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(d))
        return d
    monkeypatch.setattr(FE, "_make", make)
    monkeypatch.setattr(W, "RENDERS", work.Renders())
    monkeypatch.setattr(W, "READER", work.Reader(W._read, W.RENDERS.idle, W._more))
    monkeypatch.setattr(work, "AWAY", 0.02)
    monkeypatch.setattr(cachecap, "soon", lambda folder, cap: None)
    return here


def state(*songs, **k):
    return dict(dict(v=1, name="", songs=list(songs), aside=[], joins=[], semis={}, limits=dict(tempo=4, key=1, mode="meet", bpm=None), apart=[]), **k)


# ------------------------------------------------------------------ songs and reading

def test_every_cataloged_song_is_listed(lib):
    lib.read(1)
    r = W.songs({})
    assert [s["id"] for s in r["songs"]] == [1, 2, 4, 3, 5, 6] and r["total"] == 6
    assert r["songs"][0] == dict(id=1, artist="Bára", title="Alpha", album="First", secs=SECS, read=True, bpm=120.0, why=None, ref=False)
    assert [s["id"] for s in r["songs"] if s["ref"]] == [3] and not r["songs"][1]["read"]
    assert r["songs"][-1]["title"] == "6"                                         # (no title: the file's name)
    assert [s["id"] for s in W.songs(dict(q="bara BET"))["songs"]] == [2]          # every word, any case, accents or not
    r = W.songs(dict(offset="1", n="2"))
    assert [s["id"] for s in r["songs"]] == [2, 4] and r["total"] == 6
    assert [s["id"] for s in W.songs(dict(ids="5,1,99"))["songs"]] == [5, 1]
    with db.connect() as con:
        con.execute("UPDATE tracks SET title='Zeta' WHERE id=6")
    assert W.songs(dict(q="zeta"))["total"] == 1


def test_songs_are_listed_by_tempo_however_it_is_known(lib):
    """As the Mixtape read it; until then as the song was prepared, or as it is cataloged. A range lists those inside it."""
    lib.read(1, 5)
    meta = C.DATA_DIR / "stems" / "t2" / "meta.json"
    meta.parent.mkdir(parents=True)
    meta.write_text(json.dumps(dict(bpm=122.04, bars=list(range(40)))))
    with db.connect() as con:
        con.execute("UPDATE tracks SET bpm=121.3, tempo_ok=1 WHERE id=3")
        con.execute("UPDATE tracks SET bpm=99, tempo_ok=0 WHERE id=4")                  # (not sure of it: as good as none)
    r = W.songs({})
    assert {s["id"]: s["bpm"] for s in r["songs"]} == {1: 120.0, 2: 122.0, 3: 121.3, 4: None, 5: 0, 6: None} and r["unread"] == 0
    r = W.songs(dict(lo="121", hi="123"))
    assert [s["id"] for s in r["songs"]] == [2, 3] and r["total"] == 2 and r["unread"] == 2   # (one with no steady beat is in no range, and is not waited for)
    assert [s["id"] for s in W.songs(dict(lo="123", hi="121"))["songs"]] == [2, 3]           # either way round
    assert [s["id"] for s in W.songs(dict(lo="121.5"))["songs"]] == [2] and [s["id"] for s in W.songs(dict(hi="120", lo=""))["songs"]] == [1]
    r = W.songs(dict(lo="121", q="coil"))
    assert [s["id"] for s in r["songs"]] == [3] and r["unread"] == 1
    assert W.songs(dict(lo="100", hi="130", offset="1", n="1"))["songs"][0]["id"] == 2 and W.songs(dict(lo="100", hi="130", n="1"))["total"] == 3
    meta.write_text(json.dumps(dict(bpm=90, bars=list(range(40)))))                     # (prepared again: what was kept of it is not used)
    assert [s["id"] for s in W.songs(dict(hi="95"))["songs"]] == [2]
    with pytest.raises(ValueError, match="tempos"):
        W.songs(dict(lo="fast"))


def test_songs_are_read_in_the_order_asked_for_and_first_goes_ahead(lib):
    lib.read(1)
    lib.slow.clear()
    assert W.read(dict(ids=[1, 2, 3, 4])) == dict(left=3)                          # (1 is read)
    until(lambda: W.reading()["doing"] == 2)
    assert W.read(dict(ids=[6, 4], first=True)) == dict(left=4)
    lib.slow.set()
    until(lambda: not W.reading()["left"])
    r = W.reading()
    assert lib.made == [2, 6, 4, 3] and r["done"] == [2, 6, 4, 3] and r["doing"] is None and not r["failed"]
    assert W.read(dict(ids=[1, 2, 3, 4, 6])) == dict(left=0)


def test_reading_goes_on_past_a_file_that_is_gone_and_takes_it_when_it_is_back(lib):
    away = lib.file(2).rename(lib.file(2).with_suffix(".away"))
    W.read(dict(ids=[2, 77, 3]))
    until(lambda: not W.reading()["left"])
    r = W.reading()
    assert r["done"] == [3] and r["failed"] == {"2": W.GONE, "77": "it isn't in the library any more"}
    assert W.songs(dict(ids="2"))["songs"][0]["why"] == W.GONE
    assert W.plan(dict(state=state(2, 3)))["plan"]["failed"] == {"2": W.GONE}
    away.rename(lib.file(2))
    assert W.plan(dict(state=state(2, 3)))["plan"]["waiting"] == [2]
    W.read(dict(ids=[2]))
    until(lambda: 2 in W.reading()["done"])
    assert W.reading()["failed"].keys() == {"77"}


def test_a_song_that_breaks_the_reader_is_only_that_song(lib, monkeypatch):
    make = FE._make
    monkeypatch.setattr(FE, "_make", lambda row, secs: 1 / 0 if row["id"] == 1 else make(row, secs))
    W.read(dict(ids=[1, 2]))
    until(lambda: not W.reading()["left"])
    assert W.reading()["failed"] == {"1": "it could not be read"} and W.reading()["done"] == [2]


def test_reading_waits_while_the_jobs_are_paused(lib):
    from digitalcrate import memguard
    memguard.pause()
    W.read(dict(ids=[1]))
    time.sleep(0.1)
    assert W.reading() == dict(doing=None, left=1, done=[], failed={}, paused=True)
    memguard.resume()
    until(lambda: W.reading()["done"] == [1])


# ------------------------------------------------------------------ the order

def test_a_plan_leaves_the_order_and_unknown_fields_alone(lib):
    lib.read(1, 2, 3, 4)
    s = state(4, 1, 3, aside=[2], later=dict(x=[1]), joins=[dict(a=4, b=1, bars=8, by="you")])
    r = W.plan(dict(state=s))
    assert r["state"] == s and r["plan"]["order"] == [4, 1, 3]
    assert [(j["a"], j["b"]) for j in r["plan"]["joins"]] == [(4, 1), (1, 3)] and r["plan"]["joins"][0]["bars"] == 8
    assert not r["plan"]["waiting"] and not r["plan"]["failed"] and 200 < r["plan"]["length"] < 3 * SECS
    json.dumps(r)
    assert W.plan(dict(state=dict(s, joins=[dict(a=4, b=1, bars=4)])))["plan"]["joins"][0]["bars"] == 4      # (the shortest the slow blend can be)
    up = W.plan(dict(state=dict(s, semis={"1": 1})))["plan"]
    assert {g["track"]: g["semis"] for g in up["songs"]}[1] == 1


def test_no_join_either_side_of_a_song_that_is_not_read(lib):
    lib.read(1, 2, 3, 4)
    lib.file(6).unlink()
    p = W.plan(dict(state=state(1, 2, 5, 3, 6, 4)))["plan"]
    assert p["waiting"] == [5] and p["failed"] == {"6": W.GONE} and p["order"] == [1, 2, 3, 4]
    assert [(j["a"], j["b"]) for j in p["joins"]] == [(1, 2)] and sum(p["words"].values()) == 1
    assert p["length"] == pytest.approx(W.plan(dict(state=state(1, 2)))["plan"]["length"] + 3 * SECS, abs=0.1)
    one = W.plan(dict(state=state(1, 5, 4, limits=dict(mode="steady"))))["plan"]    # (one tempo, though they are two runs)
    assert one["bpm"] and {round(s["tempo"]["played"], 1) for s in one["songs"]} == {round(one["bpm"], 1)}
    assert W.plan(dict(state=state(5)))["plan"]["order"] == [] and W.plan(dict(state=state()))["plan"]["length"] == 0


def test_suggest_orders_what_is_read_and_puts_the_rest_aside(lib):
    lib.read(1, 2, 3, 4, 5)
    r = W.suggest(dict(state=state(4, 6, 1, aside=[2, 3, 5], keep="me")))
    s, p = r["state"], r["plan"]
    assert s["songs"][-1] == 6 and set(s["songs"]) == {1, 2, 3, 4, 6} and s["aside"] == [5] and s["keep"] == "me"      # 6 isn't read: after the rest
    assert [x["track"] for x in p["not_placed"]] == [5] and p["waiting"] == [6]
    again = W.plan(dict(state=s))["plan"]
    assert again["joins"] == p["joins"] and again["songs"] == p["songs"]
    held = W.suggest(dict(state=state(1, 2, 3, 4, semis={"2": 2})))["plan"]
    assert {g["track"]: g["semis"] for g in held["songs"]}[2] == 2
    none = W.suggest(dict(state=state(6, aside=[])))
    assert none["state"]["songs"] == [6] and none["plan"]["order"] == []


def test_songs_kept_apart_are_never_put_together(lib):
    lib.read(1, 2, 3, 4)
    s = state(1, 2, 3, 4, apart=[[2, 1], [3, 999]])                                   # (999 has left the library: its pair is kept)
    p = W.plan(dict(state=s))
    js = p["plan"]["joins"]
    assert p["state"]["apart"] == s["apart"] and [j["apart"] for j in js] == [True, False, False]
    assert js[0]["why"][0]["what"] == "apart" and js[0]["why"][0]["say"] == "you keep these two apart"
    assert js[0]["word"] == W.plan(dict(state=dict(s, apart=[])))["plan"]["joins"][0]["word"]
    for apart in ([[1, 2]], [[1, 2], [2, 3]], [[1, 2], [1, 3], [3, 4]]):
        r = W.suggest(dict(state=dict(s, apart=apart)))
        o = r["state"]["songs"]
        assert sorted(o) == [1, 2, 3, 4] and not any([*sorted(x)] in apart for x in zip(o[:-1], o[1:])) and r["state"]["apart"] == apart
    r = W.suggest(dict(state=state(1, 2, 3, apart=[[1, 3], [3, 2]])))
    assert r["state"]["aside"] == [3] and r["plan"]["not_placed"][0]["fact"] == "apart"
    assert r["plan"]["not_placed"][0]["say"] in ("you keep it apart from “Alpha” and “Beta”", "you keep it apart from “Beta” and “Alpha”")
    assert W.plan(dict(state=r["state"]))["plan"]["not_placed"] == r["plan"]["not_placed"]
    assert W.plan(dict(state=dict(r["state"], apart=[])))["plan"]["not_placed"] == []


@pytest.mark.parametrize("bad, say", [
    (state(1, 2, apart=[[1]]), "should be a list of pairs"), (state(1, 2, apart=[[1, 1]]), "“Alpha” can't be kept apart from itself"), (state(1, 2, apart=[[1, "x"]]), "not a song"),
    (None, "no Mixtape"), (state(1, 1), "“Alpha” is in the Mixtape twice"), (state(1, aside=[1]), "twice"), (state("x"), "not a song"), (state(1.5), "not a song"),
    (state(*range(1000, 1201)), "up to 200 songs, and this one has 201"), (state(1, 2, limits=dict(mode="fast")), "no tempo mode"),
    (state(1, 2, limits=dict(tempo="much")), "tempo limit should be a number from 0 to 15"), (state(1, 2, joins=[dict(a=1)]), "a join has"),
    (state(1, 2, joins=[dict(a=1, b=2, blend="spin")]), "no blend called spin"), (state(1, 2, joins=[dict(a=1, b=2, bars="long")]), "length of a join, in bars, should be a number"),
    (state(1, 2, semis={"1": 9}), "key shift should be a number from -3 to 3"), (state(1, 2, joins=[dict(a=1, b=2, loop=dict(side="c"))]), "repeats")])
def test_what_makes_no_sense_is_said_plainly(lib, bad, say):
    for call in (W.plan, W.suggest):
        with pytest.raises(ValueError, match=say):
            call(dict(state=bad))


# ------------------------------------------------------------------ beat 1

def test_beat_1_is_moved_for_the_song_and_not_for_one_mixtape(lib):
    lib.read(1, 2, 5)

    def one(s=None):
        p = W.plan(dict(state=s or state(1, 2, aside=[5])))["plan"]
        return {x["track"]: x["beat1"] for x in p["songs"] + p["songs_aside"]}
    assert one() == {1: dict(moved=0, by="found", sure=True), 2: dict(moved=0, by="found", sure=True), 5: None}
    before = W._know([2])[1][2]["bars"]
    j = W.plan(dict(state=state(1, 2)))["plan"]["joins"][0]
    shaped = state(1, 2, joins=[dict(a=1, b=2, out=j["out"], into=8, bars=16)])
    was = W.preview(dict(state=shaped, a=1, b=2, view=True))
    assert W.beat1(dict(id=2, moved=2)) == dict(beat1=dict(moved=2, by="you", sure=True), one=2)
    after = W._know([2])[1][2]["bars"]
    beat = 60 / 122
    assert np.allclose(np.array(after) - np.array(before[:len(after)]), 2 * beat, atol=0.01) and len(before) - len(after) in (0, 1)
    now = W.preview(dict(state=shaped, a=1, b=2, view=True))
    q = W.plan(dict(state=shaped))["plan"]["joins"][0]
    assert (q["out"], q["into"], q["bars"]) == (j["out"], 8, 16) and now["key"] != was["key"]      # (the same bars, two beats on)
    assert one(state(2))[2]["moved"] == 2
    f = FE._file(2)
    f.write_text(json.dumps(dict(json.loads(f.read_text()), read="again")))
    assert one()[2] == dict(moved=2, by="you", sure=True)
    assert W.beat1(dict(id=2, moved=3))["beat1"]["moved"] == 3 and W.beat1(dict(id=2, moved=1))["beat1"]["moved"] == 1
    assert W.beat1(dict(id=2, moved=0))["beat1"] == dict(moved=0, by="you", sure=True)
    assert W.beat1(dict(id=2, moved=None))["beat1"] == dict(moved=0, by="found", sure=True) and W._know([2])[1][2]["bars"] == before
    for bad, say in ((dict(id=2, moved=4), "0 to 3 beats"), (dict(id=2, moved="x"), "0 to 3 beats"), (dict(id=5, moved=1), "no steady beat"), (dict(id=3, moved=1), "not read yet"), (dict(moved=1), "not a song")):
        with pytest.raises(ValueError, match=say):
            W.beat1(bad)


def test_two_listeners_that_differ_leave_beat_1_to_be_checked(lib, monkeypatch):
    lib.read(1, 2)
    beat, f = 60 / 122, FE._file(2)
    d = json.loads(f.read_text())
    heard = [round(20 + i * 4 * beat + 2 * beat - 20 % (4 * beat), 3) for i in range(30)]                # (its bars start at 0; this one hears them two beats on)
    f.write_text(json.dumps(dict(d, ones=dict(other=[heard[:15], heard[15:]], own=[[], [], []]))))
    one = lambda: W.plan(dict(state=state(1, 2)))["plan"]["songs"][1]["beat1"]
    assert one() == dict(moved=0, by="found", sure=False)                             # (told, and nothing moved: the switch is off)
    bars = W._know([2])[1][2]["bars"]
    monkeypatch.setattr(W.N, "BEAT1", dict(W.N.BEAT1, on=True))
    assert one() == dict(moved=0, by="found", sure=False) and W._know([2])[1][2]["bars"][0] == pytest.approx(bars[0] + 2 * beat, abs=0.02)
    W.beat1(dict(id=2, moved=2))                                                      # (you: back to where the first one had it)
    assert one() == dict(moved=2, by="you", sure=True) and W._know([2])[1][2]["bars"][0] == pytest.approx(bars[0], abs=0.02)
    monkeypatch.setattr(W.N, "BEAT1", dict(W.N.BEAT1, on=False))
    assert one() == dict(moved=0, by="you", sure=True)                                # (the same place, whatever the engine finds)


def test_the_same_passage_is_clicked_whichever_beat_is_the_first(lib):
    lib.read(1, 5)
    got = [W.listen(dict(id=1, moved=k)) for k in range(4)]
    assert len({g["url"] for g in got}) == 4 and len({tuple(t for t, _ in g["beats"]) for g in got}) == 1 and 12 <= got[0]["secs"] <= 15
    for k, g in enumerate(got):
        y, sr = sf.read(C.LIB_ROOT / g["url"])
        assert len(y) / sr == pytest.approx(g["secs"], abs=0.01) and np.abs(y).max() <= 1
        loud = [np.abs(np.fft.rfft(y[int(t * sr):int((t + 0.03) * sr), 0]))[int(2600 * 0.03)] for t, _ in g["beats"]]
        ones = [i for i, (_, c) in enumerate(g["beats"]) if c == 1]
        assert min(loud[i] for i in ones) > 3 * max(loud[i] for i in range(len(loud)) if i not in ones) and ones[0] == (k - 1) % 4
        assert [c for _, c in g["beats"]][ones[0]:ones[0] + 5] == [1, 2, 3, 4, 1]
    W.beat1(dict(id=1, moved=1))
    assert [W.listen(dict(id=1, moved=k)) for k in range(4)] == got                    # (counted from where it was found, not from where it is)
    with pytest.raises(ValueError, match="no steady beat"):
        W.listen(dict(id=5, moved=0))


def test_mashup_and_mixtape_say_the_same_about_beat_1(lib, monkeypatch, stems_scratch):
    """A song prepared for Mashup that Mixtape has read too, one only Mixtape has, and one only Mashup has."""
    from digitalcrate import beat1 as B1
    lib.read(1, 2)
    bars = W._know([1])[1][1]["bars"]
    for t in (1, 3):
        (stems_scratch.DIR / f"t{t}").mkdir(parents=True)
        (stems_scratch.DIR / f"t{t}" / "meta.json").write_text(json.dumps(dict(track=t, artist="", title="", bpm=120.0, bars=bars, stems=["drums"], level={}, act={})))
    monkeypatch.setattr(FE.downbeat, "settle", lambda *a, **k: (0, False))
    f = FE._file(1)
    f.write_text(json.dumps(dict(json.loads(f.read_text()), again=1)))
    assert B1.about(dict(id=1)) == dict(one=0, beat1=dict(moved=0, by="found", sure=False), meter=4)      # (Mashup alone doesn't know that it isn't sure)
    assert B1.about(dict(id=3))["beat1"]["sure"] is None
    yours = dict(moved=3, by="you", sure=True)
    heard = [B1.listen(dict(id=1, moved=k)) for k in range(4)]
    assert B1.move(dict(id=1, moved=3)) == dict(one=3, beat1=yours, meter=4) and W._know([1])[1][1]["beat1"] == yours
    assert heard == [B1.listen(dict(id=1, moved=k)) for k in range(4)] == [W.listen(dict(id=1, moved=k)) for k in range(4)]
    assert W.beat1(dict(id=1, moved=2))["one"] == stems_scratch.library()[1]["one"] == 2
    assert B1.move(dict(id=2, moved=1)) == dict(one=1, beat1=dict(moved=1, by="you", sure=True), meter=4) and 2 not in stems_scratch.library()
    assert B1.listen(dict(id=2, moved=1)) == W.listen(dict(id=2, moved=1))
    assert W.beat1(dict(id=3, moved=1)) == dict(one=1, beat1=dict(moved=1, by="you", sure=True))


def test_songs_read_before_there_was_a_second_opinion_get_one_when_there_is_time(lib, monkeypatch):
    lib.read(1, 2)
    f = FE._file(2)
    f.write_text(json.dumps({k: v for k, v in json.loads(f.read_text()).items() if k != "ones"}))
    asked = []
    monkeypatch.setattr(FE, "_ones", lambda y: (asked.append(1), dict(other=[[1.0]], own=[]))[1])
    W.plan(dict(state=state(1, 2)))
    W.plan(dict(state=state(2, 1)))
    until(lambda: json.loads(f.read_text()).get("ones") == dict(other=[[1.0]], own=[]))
    r = W.reading()
    assert asked == [1] and r["left"] == 0 and r["done"] == [] and W._know([2])[1][2]["asked"]


def unheard(*ids):
    """As songs read before there was a second opinion are on file."""
    for n in ids:
        f = FE._file(n)
        f.write_text(json.dumps({k: v for k, v in json.loads(f.read_text()).items() if k != "ones"}))


def test_the_plan_says_how_many_second_opinions_are_still_to_come(lib, monkeypatch):
    lib.read(1, 2, 3, 4)
    unheard(1, 2, 3)
    go, begun = threading.Semaphore(0), []
    monkeypatch.setattr(FE, "_ones", lambda y: (begun.append(1), go.acquire(timeout=10), dict(other=[[1.0]], own=[[1.0]]))[2])
    ask = lambda call=W.plan, **k: call(dict(state=state(1, 4, 2, aside=[3], **k)))["plan"]  # noqa: E731
    first = ask()
    assert first["asking"] == 3 and all(s["beat1"]["sure"] for s in first["songs"])   # (those left out count too, those that have it don't)
    until(lambda: begun == [1])
    assert ask()["asking"] == 3 and ask(W.suggest)["asking"] == 3                     # the one being heard is still to come
    for left in (2, 1, 0):
        go.release()
        until(lambda: ask()["asking"] == left)
    p = ask()
    assert [s["beat1"]["sure"] for s in p["songs"] + p["songs_aside"]] == [False, True, False, False] and len(begun) == 3
    assert W.plan(dict(state=state(4)))["plan"]["asking"] == 0 and W.plan(dict(state=state()))["plan"]["asking"] == 0
    assert W.suggest(dict(state=state(5)))["plan"]["asking"] == 0                     # (nothing read: nothing to ask)


def test_a_second_opinion_that_fails_is_not_waited_for(lib, monkeypatch):
    lib.read(1, 2)
    unheard(1, 2)
    tried = []

    def ones(y):
        tried.append(1)
        if len(tried) == 1:
            raise RuntimeError("no")
        return dict(other=[[1.0]], own=[[1.0]])
    monkeypatch.setattr(FE, "_ones", ones)
    s = dict(state=state(1, 2))
    assert W.plan(s)["plan"]["asking"] == 2
    until(lambda: W.plan(s)["plan"]["asking"] == 0)
    assert len(tried) == 2 and [f["asked"] for f in W._know([1, 2])[1].values()] == [False, True]
    assert W.plan(s)["plan"]["asking"] == 0 and len(tried) == 2                       # nor asked again


def test_an_opinion_that_comes_in_while_the_plan_is_made_is_in_the_next_one(lib, monkeypatch):
    lib.read(1, 2)
    unheard(2)
    go, know = threading.Event(), W._know
    monkeypatch.setattr(FE, "_ones", lambda y: (go.wait(10), dict(other=[[1.0]], own=[[1.0]]))[1])
    s = dict(state=state(1, 2))
    assert W.plan(s)["plan"]["asking"] == 1

    def slow(ids):
        got = know(ids)
        go.set()
        until(lambda: not W.READER.asking())
        return got
    monkeypatch.setattr(W, "_know", slow)
    p = W.plan(s)["plan"]
    assert p["asking"] == 1 and p["songs"][1]["beat1"]["sure"]                        # (it doesn't have it yet, so it says to ask again)
    monkeypatch.setattr(W, "_know", know)
    p = W.plan(s)["plan"]
    assert p["asking"] == 0 and not p["songs"][1]["beat1"]["sure"]


def test_a_key_you_correct_holds_for_the_song_in_every_mixtape_and_can_be_taken_back(lib):
    lib.read(1, 2)
    names = lambda: [W.plan(dict(state=state(1, 2)))["plan"]["songs"][0]["key"][k]["name"] for k in ("start_was", "end_was")]  # noqa: E731
    found = names()
    W.beat1(dict(id=1, moved=1))
    assert W.key(dict(id=1, key="F#m")) == dict(key="F#m", was=None) and names() == ["F#m", "F#m"]
    s = W.plan(dict(state=state(1, 2)))["plan"]["songs"][0]
    assert not s["key"]["unsure"] and "key" in s["fixed"] and s["beat1"]["moved"] == 1       # (beside what else you said of it)
    assert W.key(dict(id=1, key="Am"))["was"] == "F#m" and W.key(dict(id=1, key=None)) == dict(key=None, was="Am")
    assert names() == found and "key" not in W.plan(dict(state=state(1, 2)))["plan"]["songs"][0]["fixed"]
    for bad in (dict(id=1, key="H"), dict(id=3, key="Am"), dict(id="x", key="Am")):         # (no key; not read yet; no song)
        with pytest.raises(ValueError):
            W.key(bad)


def test_a_song_counted_at_half_or_double_its_tempo_is_so_in_every_mixtape(lib):
    lib.read(1, 2, 5)
    s = dict(state=state(1, 2))
    tempo = lambda: W.plan(s)["plan"]["songs"][0]["tempo"]["bpm"]                            # noqa: E731
    bpm, was = tempo(), W.preview(dict(s, a=1, b=2, view=True))["key"]
    assert W.count(dict(id=1, count=0.5)) == dict(count=0.5, was=None, bpm=pytest.approx(bpm / 2, abs=0.01)) and tempo() == pytest.approx(bpm / 2, abs=0.01)
    assert [x["bpm"] for x in W.songs(dict(ids="1,2"))["songs"]] == [60.0, 122.0]             # (listed so, and found so)
    assert [x["id"] for x in W.songs(dict(lo=55, hi=65))["songs"]] == [1]
    p = W.plan(s)["plan"]
    assert p["joins"][0]["on"] and "count" in p["songs"][0]["fixed"] and W.preview(dict(s, a=1, b=2, view=True))["key"] != was
    W.beat1(dict(id=1, moved=2))                                                             # (it is counted on another beat now)
    assert W.count(dict(id=1, count=2))["was"] == 0.5 and tempo() == pytest.approx(2 * bpm, abs=0.02)
    assert W.count(dict(id=1, count=None)) == dict(count=None, was=2, bpm=bpm) and "beat1" in W.plan(s)["plan"]["songs"][0]["fixed"]
    for bad, say in ((dict(id=1, count=3), "double or half"), (dict(id=1, count=True), "double or half"), (dict(id=3, count=2), "not read yet"), (dict(id=5, count=2), "no steady beat")):
        with pytest.raises(ValueError, match=say):
            W.count(bad)


def test_a_song_at_half_its_tempo_is_joined_by_its_parts_at_the_same_places(taken):
    s = state(1, 2, joins=[dict(a=1, b=2, blend="stems", bars=16)])
    W.count(dict(id=1, count=0.5))
    r = W.preview(dict(state=s, a=1, b=2))
    j = W.plan(dict(state=s))["plan"]["joins"][0]
    y, sr = sf.read(C.LIB_ROOT / r["url"])
    a, b = r["over"]
    at = a + j["voice"] / j["bars"] * (b - a)

    def there(hz, t):
        x = y[int((t - 0.8) * sr):int((t + 0.8) * sr), 0]
        return np.abs(np.fft.rfft(x * np.hanning(len(x)), 2 ** 17))[int((hz - 12) * 2 ** 17 / sr):int((hz + 12) * 2 ** 17 / sr)].max() / len(x)
    assert j["count"] == 0.5 and there(600, at - 1.5) > 10 * there(700, at - 1.5) and there(700, at + 1.5) > 10 * there(600, at + 1.5)


# ------------------------------------------------------------------ pins, another song, one more

def test_pinned_songs_stay_where_they_are_pinned(lib):
    lib.read(1, 2, 3, 4)
    free = W.suggest(dict(state=state(1, 2, 3, 4)))
    for pins in ({"4": "first"}, {"2": "last"}, {"3": "here"}, {"1": "here", "2": "first"}, {"4": "here", "3": "last"}, {"2": "first", "1": "last", "3": "here"}):
        s = state(1, 2, 3, 4, pins=pins)
        r = W.suggest(dict(state=s))
        o, where = r["state"]["songs"], {p: int(t) for t, p in pins.items()}
        assert sorted(o) == [1, 2, 3, 4] and r["state"]["pins"] == pins and all(a["what"] == "pin" for a in r["plan"]["asked"]) and len(r["plan"]["asked"]) == len(pins)
        assert o[0] == where.get("first", o[0]) and o[-1] == where.get("last", o[-1])
        if pins in ({"3": "here"}, {"2": "first", "1": "last", "3": "here"}):
            assert o[2] == 3
        for x in W.orders(dict(state=s))["orders"]:
            assert x["songs"][0] == where.get("first", x["songs"][0]) and x["songs"][-1] == where.get("last", x["songs"][-1])
            assert "here" not in where or x["songs"].index(where["here"]) == o.index(where["here"])
    assert W.suggest(dict(state=state(1, 2, 3, 4, pins={"999": "first", "6": "here"})))["state"]["songs"] == free["state"]["songs"]      # (gone, and not in it: they wait)
    kept = W.suggest(dict(state=state(1, 2, 3, 4, pins={"4": "first", "3": "last"}), keep=1))["state"]["songs"]
    assert kept[0] == 1 and kept[-1] == 3                                                     # (what plays already comes first)
    aside = W.suggest(dict(state=state(1, 2, aside=[3, 5], pins={"3": "first"})))["state"]
    assert aside["songs"][0] == 3 and aside["aside"] == [5]
    for bad, say in (({"1": "first", "2": "first"}, "“Alpha” and “Beta” can't both be first"), ({"1": 3}, "first, last or here"), ([1], "first, last or here")):
        with pytest.raises(ValueError, match=say):
            W.plan(dict(state=state(1, 2, pins=bad)))
    assert "pins" not in W.plan(dict(state=state(1, 2)))["state"]


def test_a_song_is_swapped_for_one_that_goes_with_its_neighbors(lib):
    lib.read(1, 2, 3, 5)
    s = state(1, 2, 3)
    r = W.swap(dict(state=s, id=2))
    assert not r["offers"] and r["say"] and r["now"]["fit"] == W.plan(dict(state=s))["plan"]["fit"] and [(j["a"], j["b"]) for j in r["now"]["joins"]] == [(1, 2), (2, 3)]
    assert r["more"] == 0 and not lib.made                                                    # (4 and 6: their tempo isn't known; nobody is read for this)
    lib.read(4)
    r = W.swap(dict(state=s, id=2))
    o, = r["offers"]
    assert (o["track"], o["source"], o["title"], o["songs"], o["aside"]) == (4, "read", "Delta", [1, 4, 3], [2]) and r["say"] is None
    p = W.plan(dict(state=dict(s, songs=o["songs"], aside=o["aside"])))["plan"]
    assert o["fit"] == p["fit"] and [(j["word"], j["blend"], j["bars"]) for j in o["joins"]] == [(j["word"], j["blend"], j["bars"]) for j in p["joins"]]
    assert all(j["key"] and j["tempo"] for j in o["joins"])
    assert W.preview(dict(state=dict(s, songs=o["songs"], aside=o["aside"]), a=1, b=4, view=True))["key"]        # (heard before it is taken)
    aside = W.swap(dict(state=state(1, 2, 3, aside=[4]), id=2))["offers"]
    assert [(x["track"], x["source"], x["aside"]) for x in aside] == [(4, "aside", [2])]
    assert not W.swap(dict(state=state(1, 2, 3, apart=[[4, 3]]), id=2))["offers"]
    assert W.swap(dict(state=state(1, 2, 3, apart=[[4, 2]]), id=2))["offers"]
    assert not W.swap(dict(state=state(1, 2, 3, limits=dict(tempo=0.1, key=0)), id=2))["offers"]
    hand = [dict(a=1, b=4, blend="filter", bars=8)]                                           # (a join shaped when the two were neighbors)
    assert W.swap(dict(state=state(1, 2, 3, joins=hand), id=2))["offers"][0]["joins"][0]["blend"] == "filter"
    end = W.swap(dict(state=s, id=3))["offers"]
    assert end and end[0]["songs"] == [1, 2, 4] and len(end[0]["joins"]) == 1
    half = W.swap(dict(state=state(1, 2, 6), id=2))
    assert half["notes"] == ["“6” isn't read yet, so only the other side was judged"] and half["offers"]
    for bad, say in ((dict(state=s, id=4), "not in the order"), (dict(state=state(1), id=1), "no song beside it")):
        with pytest.raises(ValueError, match=say):
            W.swap(bad)


def test_a_bridge_makes_two_good_joins_of_a_rough_one(lib, monkeypatch):
    make = FE._make

    def far(row, secs):                                                                       # (Beta and Delta are out of Alpha's reach, Gamma is between them)
        d = make(row, secs)
        d = dict(song(bpm={1: 120, 2: 133, 3: 126, 4: 134}.get(row["id"], 100), key=0, secs=SECS)[0], v=FE.VERSION, id=row["id"], mtime=d["mtime"], ones=None)
        FE._file(row["id"]).write_text(json.dumps(d))
        return d
    monkeypatch.setattr(FE, "_make", far)
    lib.read(1, 2, 4)
    s = state(1, 2)
    r = W.bridge(dict(state=s, a=1, b=2))
    assert r["now"]["joins"][0]["word"] == "Off the beat" and not r["offers"] and r["say"] == "no song that is read goes well with both of these"
    con = db.connect()
    con.execute("UPDATE tracks SET bpm=126, tempo_ok=1 WHERE id=3")
    con.commit()
    con.close()
    assert W.bridge(dict(state=s, a=1, b=2))["more"] == 1 and not lib.made                    # (one more might, once it is read)
    lib.read(3)
    r = W.bridge(dict(state=s, a=1, b=2))
    o, = r["offers"]
    assert (o["track"], o["songs"], o["aside"], r["more"]) == (3, [1, 3, 2], [], 0) and o["fit"] > r["now"]["fit"] and all(j["word"] in ("Easy", "Works") for j in o["joins"])
    assert not W.bridge(dict(state=state(1, 2, apart=[[1, 3]]), a=1, b=2))["offers"]
    good = W.bridge(dict(state=state(1, 3), a=1, b=3))
    assert not good["offers"] and good["say"] == "this join works as it is"
    for bad, say in ((dict(state=s, a=2, b=1), "not neighbors"), (dict(state=state(1, 6), a=1, b=6), "read first")):
        with pytest.raises(ValueError, match=say):
            W.bridge(bad)


def test_what_is_wrong_with_a_join_is_answered_with_what_to_change(lib):
    lib.read(1, 2)
    s = state(1, 2, joins=[dict(a=1, b=2, blend="slow")])
    got = W.fix(dict(state=s, a=1, b=2, what="chords"))
    assert got["set"] == dict(blend="echo") and got["say"] and s["joins"] == [dict(a=1, b=2, blend="slow")]
    for bad in (dict(what="ugly", a=1, b=2), dict(what="busy", a=2, b=1)):
        with pytest.raises(ValueError):
            W.fix(dict(state=s, **bad))


# ------------------------------------------------------------------ previews

def test_a_preview_is_the_join_and_is_made_once(lib, monkeypatch):
    lib.read(1, 2, 3, 4)
    s, made, sides = state(1, 2, 3), [], W.P.sides
    monkeypatch.setattr(W.P, "sides", lambda *a, **k: (made.append(a[2:4]), time.sleep(0.2), sides(*a, **k))[2])
    got = []
    ts = [threading.Thread(target=lambda: got.append(W.preview(dict(state=s, a=1, b=2, ahead=early)))) for early in (True, False, False)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    r = got[0]
    assert got == [r] * 3 and made == [(1, 2)]                                      # three asks, one render
    y, sr = sf.read(C.LIB_ROOT / r["url"])
    assert sr == 44100 and abs(len(y) / sr - r["secs"]) < 0.01
    j = W.plan(dict(state=s))["plan"]["joins"][0]
    assert r["over"][1] - r["over"][0] == pytest.approx(j["bars"] * 240 / j["tempo"]["meet"], abs=0.05)
    glide = 8 * 240 / 120.5                                                         # (8 bars), and as much before it as leaves 75 s
    assert r["secs"] == pytest.approx(75, abs=0.1) and r["over"][0] - glide == pytest.approx((75 - (r["over"][1] - r["over"][0]) - 2 * glide) / 2, abs=0.2)
    assert 20 * np.log10(np.abs(y).max()) <= W.PEAK + 0.1
    assert W.preview(dict(state=s, a=1, b=2)) == r and made == [(1, 2)]              # kept


def test_the_key_changes_with_the_sound_and_only_then(lib, monkeypatch):
    lib.read(1, 2, 3, 4)
    monkeypatch.setattr(W, "_render", lambda f, *a: (f.parent.mkdir(exist_ok=True, parents=True), f.write_bytes(b"x")))
    key = lambda s, a=1, b=2: W.preview(dict(state=s, a=a, b=b))["key"]
    k = key(state(1, 2))
    assert k == key(state(1, 2, aside=[3], name="other")) and k == key(state(3, 1, 2, 4))      # (long songs: the joins around are far off)
    assert k == key(state(1, 2, joins=[dict(a=3, b=4, bars=8)]))
    others = [key(state(1, 2, joins=[dict(a=1, b=2, **x)])) for x in (dict(bars=8), dict(blend="cut"), dict(blend="filter"), dict(bass=False))]
    others += [key(state(1, 2, semis={"2": 1})), key(state(1, 2, limits=dict(mode="steady", bpm=118)))]
    assert len({k, *others}) == 7
    lib.file(2).write_bytes(lib.file(2).read_bytes() + b"00")                         # (another file: read again first)
    lib.read(2)
    assert key(state(1, 2)) != k


def test_the_picture_comes_without_the_sound_and_is_the_same(lib, monkeypatch):
    lib.read(1, 2, 4)
    ask = dict(state=state(1, 4), a=1, b=4)
    monkeypatch.setattr(W.RENDERS, "get", lambda *a, **k: pytest.fail("rendered"))
    seen = W.preview(dict(ask, view=True))
    v = seen["view"]
    assert set(seen) == {"view", "secs", "from", "over", "key"} and json.loads(json.dumps(v)) == v
    assert len(v["a"]["peaks"]) == len(v["b"]["peaks"]) == int(np.ceil(round(seen["secs"] * v["rate"], 2)))
    assert (v["a"]["from"], v["b"]["from"], v["b"]["to"]) == (0, pytest.approx(seen["over"][0], abs=0.001), pytest.approx(seen["secs"], abs=0.001))
    assert all(p == [0, 0, 0] for p in v["b"]["peaks"][:int(seen["over"][0] * v["rate"]) - 1])
    assert v["a"]["voice"] is None and v["a"]["parts"] == []                          # not known
    first = v["b"]["bars"][0]
    at = {n: t for t, n in v["b"]["bars"]}
    assert first[1] == 1 and v["b"]["voice"][0][0] == pytest.approx(at[11], abs=0.03) and v["b"]["parts"][0]["name"] == "Intro"
    assert [x["name"] for x in v["b"]["parts"]][:2] == ["Intro", "Verse"] and v["b"]["parts"][1]["from"] == v["b"]["parts"][0]["to"]
    assert v["tempo"][0][1] == pytest.approx(120, abs=0.1) and v["tempo"][-1] == [seen["secs"], pytest.approx(123, abs=0.1)]


@pytest.mark.parametrize("blend", ["slow", "xfade", "filter", "fade", "cut"])
@pytest.mark.parametrize("who", ["a", "b"])
def test_the_picture_is_of_the_sound(lib, blend, who):
    """One song silent, the other two steady tones (80 Hz and 1 kHz) and a tick on every bar line, every third louder: the levels,
    the bass and the bar lines drawn are those measured in the file."""
    from scipy.signal import butter, sosfiltfilt
    lib.read(1, 4)
    n, sr = (1, 4)["ab".index(who)], 44100
    bar, t = 240 / SONGS[n][3], np.arange(int(SECS * sr)) / sr
    tick = np.sin(2 * np.pi * 7000 * (t % bar)) * np.exp(-(t % bar) * 300) * np.where((t // bar).astype(int) % 3 == 0, 0.24, 0.12)
    for k in (1, 4):
        lib.file(k).unlink()
        sf.write(lib.file(k), 0.08 * np.sin(2 * np.pi * 80 * t) + 0.08 * np.sin(2 * np.pi * 1000 * t) + tick if k == n else 0 * t, sr)
    lib.read(1, 4)
    r = W.preview(dict(state=state(1, 4, joins=[dict(a=1, b=4, blend=blend, bass=True)]), a=1, b=4))
    y, v = sf.read(C.LIB_ROOT / r["url"])[0][:, 0], r["view"][who]
    clock = np.arange(len(y)) / sr

    def heard(f):                                                                    # (a tone's level, against where it plays alone)
        x = np.abs(sosfiltfilt(butter(2, f, btype="band", fs=sr, output="sos"), y))
        x = np.sqrt(np.convolve(x ** 2, np.ones(sr // 20) / (sr // 20), "same"))
        return x / np.median(x[sr:3 * sr] if who == "a" else x[-3 * sr:-sr])
    draw = lambda what: np.interp(clock, *np.array(v[what]).T)
    s, e = r["over"]
    look = (clock > 0.2) & (clock < r["secs"] - 0.2) & (np.abs(clock - s) > 0.1)
    assert np.abs(heard((60, 100)) - draw("level") * draw("bass"))[look].max() < 0.09
    if blend != "filter":                                                            # (there the filter takes the tone as well)
        assert np.abs(heard((900, 1100)) - draw("level"))[look].max() < 0.09
    if blend in ("slow", "xfade", "fade"):
        z, (p, q) = draw("bass"), r["view"]["swap"]
        moves = clock[(z > 0.1) & (z < 0.9)]
        assert p - 0.01 <= moves.min() and moves.max() <= q + 0.01
    else:
        assert r["view"]["swap"] is None
    high = np.abs(sosfiltfilt(butter(4, 5000, btype="high", fs=sr, output="sos"), y))
    col = np.array(v["peaks"])[:, 2]
    size = {}
    for at, k in v["bars"]:
        i = int(at * sr)
        if np.interp(at, clock, draw("level")) < 0.3 or not 0.1 < at < r["secs"] - 0.1 or min(abs(at - s), abs(at - e)) < 0.1 or blend == "filter" and s < at < e:
            continue
        near = high[i - sr // 20:i + sr // 20]
        assert abs(int(np.argmax(near > 0.3 * near.max())) - sr // 20) < 0.006 * sr
        size[k] = near.max() / np.interp(at, clock, draw("level"))
        c = int(at * 50)
        assert col[c - 1:c + 2].max() > 3 * np.median(col[c - 20:c + 20]) + 5
    third = [x for k, x in size.items() if k % 3 == 1]                                # (the numbers drawn start at 1)
    assert len(size) > 2 and third and min(third) > 1.25 * max(x for k, x in size.items() if k % 3 != 1)


def test_songs_have_small_pictures_of_their_own(lib):
    lib.read(1, 4, 5)
    r = W.shapes(dict(ids="1,4,5,6,99"))["shapes"]
    assert set(r) == {"1", "4", "5"}                                                  # (6 is not read)
    one, four, free = r["1"], r["4"], r["5"]
    assert one["bars"] == len(one["bands"]) == len(one["at"]) and one["at"][:2] == [0, 2] and one["voice"] is None and one["parts"] == []
    assert all(0 <= v <= 255 for b in one["bands"] for v in b) and one["bands"][0][1] > one["bands"][0][2] > 0
    assert [(p["name"], p["from"]) for p in four["parts"]] == [("Intro", 0), ("Verse", 20), ("Instrumental break", 90)]
    assert four["voice"] == [[pytest.approx(four["at"][10], abs=0.06), pytest.approx(four["at"][40], abs=0.06)]]
    assert free["bars"] == 0 and free["at"][:3] == [0, 2, 4] and len(free["bands"]) == len(free["at"]) == SECS / 2 and free["bands"][0][1] > 0


def test_songs_aside_are_told_what_keeps_them_out(lib):
    lib.read(1, 2, 3, 4, 5)
    p = W.plan(dict(state=state(1, 2, 3, aside=[5, 4, 6])))["plan"]
    assert [(s["track"], s["duration"]) for s in p["songs_aside"]] == [(5, SECS), (4, SECS)] and p["songs_aside"][1]["tempo"]["bpm"] == pytest.approx(123, abs=0.1)
    assert [(x["track"], x["fact"]) for x in p["not_placed"]] == [(5, "beat")] and p["waiting"] == [6]      # (4 would go in)
    tight = W.plan(dict(state=state(1, aside=[4], limits=dict(tempo=0.5, key=1))))["plan"]["not_placed"]
    assert tight[0]["fact"] == "tempo" and tight[0]["limit"] == 0.5
    first = W.suggest(dict(state=state(1, 2, 3, 4, 5)))
    assert W.plan(dict(state=first["state"]))["plan"]["not_placed"] == first["plan"]["not_placed"]


def test_a_join_is_heard_the_same_after_one_at_half_time(lib, monkeypatch):
    """(what counts a song's beats by two for the sake of another before it must not make its glides twice as long)"""
    slow = FE._make

    def make(row, secs):
        d = slow(row, secs)
        if row["id"] == 5:
            d = dict(song(bpm=61, secs=SECS)[0], v=FE.VERSION, id=5, mtime=d["mtime"])
            FE._file(5).write_text(json.dumps(d))
        return d
    monkeypatch.setattr(FE, "_make", make)
    lib.read(1, 2, 5)
    whole = state(5, 1, 2)
    assert W.plan(dict(state=whole))["plan"]["joins"][0]["count"] == 0.5
    one, two = (W.preview(dict(state=s, a=1, b=2, view=True)) for s in (state(1, 2), whole))
    assert two["secs"] == pytest.approx(one["secs"], abs=0.01) and two["over"] == pytest.approx(one["over"], abs=0.01) and one["secs"] <= 75.01
    assert np.array(two["view"]["tempo"]) == pytest.approx(np.array(one["view"]["tempo"]), abs=0.02)


def test_a_join_of_two_prepared_songs_is_made_of_their_parts(lib, monkeypatch):
    """The stems on file are heard where the lines say; another line is another sound, and new stems too."""
    make = FE._make

    def prepared(row, secs):
        d = dict(make(row, secs), prepared=True)
        FE._file(row["id"]).write_text(json.dumps(d))
        return d
    monkeypatch.setattr(FE, "_make", prepared)
    t = np.arange(int(SECS * 44100)) / 44100
    for n in (1, 2):
        d = C.DATA_DIR / "stems" / f"t{n}"
        d.mkdir(parents=True)
        y = 0.05 * np.sin(2 * np.pi * 330 * t)
        for k, hz in (("vocals", 500 + 100 * n), ("bass", 50 + 10 * n), ("drums", 3000 + 500 * n)):
            x = 0.05 * np.sin(2 * np.pi * hz * t)
            y += x
            sf.write(d / f"{k}.flac", x, 44100, subtype="PCM_16")
        lib.file(n).unlink()                                         # (a link to the one all the tests read)
        sf.write(lib.file(n), np.stack([y, y], 1), 44100)            # the song is its parts (in stereo: a mono file is read 3 dB down)
        (d / "meta.json").write_text("{}")
    lib.read(1, 2)
    one = lambda **x: dict(state=state(1, 2, joins=[dict(dict(a=1, b=2, blend="stems", bars=16), **x)]), a=1, b=2)  # noqa: E731
    j = W.plan(one())["plan"]["joins"][0]
    assert j["blend"] == "stems" and j["hand"]["voice"] == [j["voice"]] * 4 and not j["cant"]
    r = W.preview(one())
    y, sr = sf.read(C.LIB_ROOT / r["url"])
    s, e = r["over"]

    def there(hz, bar):
        x = y[int((s + (bar + 0.2) * (e - s) / 16) * sr):int((s + (bar + 0.8) * (e - s) / 16) * sr), 0]
        return np.abs(np.fft.rfft(x * np.hanning(len(x)), 2 ** 17))[int((hz - 12) * 2 ** 17 / sr):int((hz + 12) * 2 ** 17 / sr)].max() / len(x)
    v = int(j["voice"])
    assert there(600, v - 1) > 10 * there(700, v - 1) and there(700, v) > 10 * there(600, v)
    assert [x["part"] for x in r["view"]["lanes"]] == ["voice", "music", "bass", "drums"] and r["view"]["lanes"][0]["at"] == pytest.approx(s + v * (e - s) / 16, abs=0.01)
    keys = {r["key"], W.preview(dict(one(voice=5), view=True))["key"], W.preview(dict(one(drums=5), view=True))["key"], W.preview(dict(one(glide=16), view=True))["key"]}
    assert len(keys) == 4
    (C.DATA_DIR / "stems" / "t1" / "meta.json").write_text('{"again": 1}')
    lib.read(1)
    assert W.preview(dict(one(), view=True))["key"] not in keys
    assert W.preview(dict(one(who=j["ways"][1]), view=True))["key"] not in keys and W.plan(one(who=j["ways"][1]))["plan"]["joins"][0]["who"] == j["ways"][1]
    for bad in (dict(voice="x"), dict(moves="c"), dict(glide=99), dict(who="AAAA"), dict(who=["b voice"]), dict(blend="chords", mute="b music"), dict(blend="chords", mute=["b horns"])):
        with pytest.raises(ValueError):
            W.plan(one(**bad))


@pytest.fixture
def taken(lib, monkeypatch):
    """The first two songs, prepared (their parts on file), and read."""
    make, t = FE._make, np.arange(int(SECS * 44100)) / 44100

    def prepared(row, secs):
        d = dict(make(row, secs), prepared=True)
        FE._file(row["id"]).write_text(json.dumps(d))
        return d
    monkeypatch.setattr(FE, "_make", prepared)
    for n in (1, 2):
        d = C.DATA_DIR / "stems" / f"t{n}"
        d.mkdir(parents=True)
        y = 0.05 * np.sin(2 * np.pi * (310 + 20 * n) * t)
        for k, hz in (("vocals", 500 + 100 * n), ("bass", 50 + 10 * n), ("drums", 3000 + 500 * n)):
            x = 0.05 * np.sin(2 * np.pi * hz * t)
            y += x
            sf.write(d / f"{k}.flac", x, 44100, subtype="PCM_16")
        lib.file(n).unlink()
        sf.write(lib.file(n), np.stack([y, y], 1), 44100)
        (d / "meta.json").write_text("{}")
    lib.read(1, 2)
    monkeypatch.setattr(C, "MIXTAPES_DIR", C.LIB_ROOT.parent / "out")
    W.OUT.clear()
    return lib


def test_a_woven_mixtape_is_played_through_and_saved_as_audio(taken, server):  # noqa: F811
    def post(path, body):
        code, _, data = server("POST", "/api/mixtape/" + path, body)
        return code, json.loads(data)
    code, r = post("weave", dict(state=state(1, 2, name="One: two", joins=[dict(a=1, b=2, blend="cut"), dict(a=5, b=6, bars=8)])))
    assert code == 200 and r["woven"] == 1 and not r["left"]
    st, j = r["state"], r["plan"]["joins"][0]
    assert j["blend"] == "stems" and j["who"] == j["ways"][0] and [(x["a"], x["b"]) for x in st["joins"]] == [(5, 6), (1, 2)]              # (one of songs apart is kept)
    code, w = post("whole", dict(state=st))
    P = w["pieces"]
    assert code == 200 and P[0]["at"] == 0 and P[-1]["end"] == pytest.approx(w["length"], abs=0.001) and w["joins"][0]["a"] == 1
    one = W.whole(dict(state=st, piece=0, key=P[0]["key"]))
    y, sr = sf.read(C.LIB_ROOT / one["url"], always_2d=True)
    assert len(y) / sr == pytest.approx(min(w["length"], P[0]["end"] + w["lap"]), abs=0.01)
    s, e = w["joins"][0]["from"], w["joins"][0]["to"]

    def there(y, hz, bar):
        a, b = (int((s + (bar + v) * (e - s) / j["bars"]) * sr) for v in (0.2, 0.8))
        return np.abs(np.fft.rfft(y[a:b, 0] * np.hanning(b - a), 2 ** 17))[int((hz - 12) * 2 ** 17 / sr):int((hz + 12) * 2 ** 17 / sr)].max() / (b - a)
    v = int(j["voice"])
    assert there(y, 600, v - 1) > 10 * there(y, 700, v - 1) and there(y, 700, min(v, j["bars"] - 1)) > 10 * there(y, 600, min(v, j["bars"] - 1))
    for bad in (dict(piece=99), dict(piece=0, key="another"), dict(piece=True)):
        assert post("whole", dict(state=st, **bad))[0] == 400
    # as a file: under its name, and another one beside it the next time
    for name in ("One- two.wav", "One- two 2.wav"):
        code, r = post("render", dict(state=st, reveal=False))
        assert code == 200 and r["of"] == len(P)
        until(lambda: W.OUT["path"] or W.OUT["fault"], 120)
        assert W.OUT["name"] == name and W.OUT["done"] == len(P), W.OUT
    got = sf.info(C.MIXTAPES_DIR / "One- two.wav")
    assert got.duration == pytest.approx(w["length"], abs=0.05) and got.subtype == "PCM_24" and got.channels == 2
    z = sf.read(C.MIXTAPES_DIR / "One- two.wav", always_2d=True)[0]
    assert np.abs(z).max() == pytest.approx(10 ** (W.PEAK / 20), rel=0.02)
    assert there(z, 600, v - 1) > 10 * there(z, 700, v - 1)
    assert sorted(p.name for p in C.MIXTAPES_DIR.iterdir()) == ["One- two 2.wav", "One- two.wav"]              # (nothing half made is left)


def test_saving_as_audio_can_be_stopped_and_says_what_went_wrong(taken, monkeypatch):
    st, go = state(1, 2, name="x"), threading.Event()
    make = W._make
    monkeypatch.setattr(W, "_make", lambda *a, **k: go.wait(20) and make(*a, **k))
    W.render(dict(state=st, reveal=False))
    with pytest.raises(ValueError, match="already"):
        W.render(dict(state=st))
    assert W.render(dict(stop=True))["path"] is None
    go.set()
    until(lambda: W.OUT["fault"], 60)
    assert W.OUT["fault"] == "stopped" and not list(C.MIXTAPES_DIR.iterdir())
    monkeypatch.setattr(W, "_make", lambda *a, **k: (_ for _ in ()).throw(ValueError("a file can't be read")))
    W.render(dict(state=st, reveal=False))
    until(lambda: W.OUT["fault"], 20)
    assert W.OUT["fault"] == "a file can't be read" and not list(C.MIXTAPES_DIR.iterdir())
    for bad in (state(1), state(1, 3)):                              # one song; one that isn't read
        with pytest.raises(ValueError):
            W.whole(dict(state=bad))
        with pytest.raises(ValueError):
            W.render(dict(state=bad))


def test_a_song_that_is_not_read_yet_is_left_out_of_the_weaving(taken):
    r = W.weave(dict(state=state(1, 2, 3)))
    assert r["woven"] == 1 and not r["left"] and r["plan"]["waiting"] == [3]


def test_what_is_read_is_played_while_the_rest_is_still_being_read(taken):
    st = W.weave(dict(state=state(1, 2, 3)))["state"]
    w, two = W.whole(dict(state=st)), W.whole(dict(state=dict(st, songs=[1, 2])))
    assert w["songs"] == 2 and w == two                                # (the same pieces, so nothing is made again later)
    got = W.whole(dict(state=st, piece=0, key=w["pieces"][0]["key"], songs=2))
    assert (C.LIB_ROOT / got["url"]).exists()
    with pytest.raises(ValueError):                                    # a file of it has every song or is not made
        W.render(dict(state=st))
    for bad in (True, -1, "2"):
        with pytest.raises(ValueError, match="whole number"):
            W.whole(dict(state=st, songs=bad))


def test_songs_woven_already_stay_where_they_are_when_more_are_read(taken):
    st = W.weave(dict(state=state(2, 1, 4)))["state"]
    was = [j for j in st["joins"] if (j["a"], j["b"]) == (2, 1)]
    assert was and st["songs"] == [2, 1, 4]
    taken.read(4)
    s = W.suggest(dict(state=st, keep=2))["state"]
    assert s["songs"][:2] == [2, 1]
    r = W.weave(dict(state=s, keep=2))
    assert [j for j in r["state"]["joins"] if (j["a"], j["b"]) == (2, 1)] == was and r["woven"] >= 1
    for bad in (True, -1, 9, "2"):
        for f in (W.suggest, W.weave):
            with pytest.raises(ValueError, match="keep in place"):
                f(dict(state=s, keep=bad))
    with pytest.raises(ValueError, match="keep in place"):             # one that is not read has no place yet
        W.weave(dict(state=state(1, 2, 3), keep=3))


def test_joins_off_the_beat_have_a_preview_too(lib):
    lib.read(1, 2, 5)
    for s in (state(1, 5), state(1, 2, joins=[dict(a=1, b=2, blend="echo")]), state(1, 2, joins=[dict(a=1, b=2, blend="cut")])):
        r = W.preview(dict(state=s, a=s["songs"][0], b=s["songs"][1]))
        lead = 8 + (4 * 2 if s["joins"] and s["joins"][0]["blend"] == "echo" else 0)                    # (the echoes come up over 4 bars)
        assert r["over"][0] == pytest.approx(lead, abs=0.01) and r["secs"] == pytest.approx(8 + lead + r["over"][1] - r["over"][0], abs=0.1)
        assert np.abs(sf.read(C.LIB_ROOT / r["url"])[0]).max() > 0.01


def test_another_blend_only_blends_again_and_another_place_reads_nothing(lib, monkeypatch):
    lib.read(1, 2)
    reads, sides = [], []
    read, make = W.P.read_part, W.P.sides
    monkeypatch.setattr(W, "_SIDES", W._Kept(160))
    monkeypatch.setattr(W, "_PARTS", W._Kept(200))
    monkeypatch.setattr(W.P, "read_part", lambda *a: (reads.append(a), read(*a))[1])
    monkeypatch.setattr(W.P, "sides", lambda *a, **k: (sides.append(1), make(*a, **k))[1])
    ask = lambda **k: W.preview(dict(state=state(1, 2, joins=[dict(a=1, b=2, **k)] if k else []), a=1, b=2))
    first = ask()
    assert len(sides) == 1 and len(reads) == 2
    keys = {first["key"], *(ask(**k)["key"] for k in (dict(blend="xfade"), dict(swap=4), dict(bass=False), dict(blend="filter")))}
    assert len(keys) == 5 and len(sides) == 1
    j = W.plan(dict(state=state(1, 2)))["plan"]["joins"][0]
    ask(out=j["out"] - 4, into=j["into"] + 4)
    assert len(sides) == 2 and len(reads) == 2
    (C.LIB_ROOT / first["url"]).rename(C.LIB_ROOT / "before.wav")
    again = ask()
    assert (C.LIB_ROOT / again["url"]).read_bytes() == (C.LIB_ROOT / "before.wav").read_bytes()         # (from what is kept: the very same file)


def test_what_is_kept_is_bounded():
    K = W._Kept(1)
    for n in range(8):
        K.put(n, np.full((2, 50000), n / 10, np.float32))
    assert list(K.d) == [3, 4, 5, 6, 7] and K.find(lambda k: k == 2) is None
    assert K.find(lambda k: k == 3)[1][0][0, 0] == round(0.3 * 16384) and list(K.d)[-1] == 3
    assert np.abs(K.put("x", np.full((2, 10), 1.5, np.float32))[0] - 1.5).max() < 1e-4                  # over full scale, not clipped


def test_a_join_you_shaped_waits_for_its_songs_to_meet_again(lib):
    lib.read(1, 2, 3)
    s = state(1, 2, 3, joins=[dict(a=1, b=2, bars=8, blend="filter")])
    r = W.plan(dict(state=s))["plan"]["joins"][0]
    assert (r["by"], r["bars"], r["blend"]) == ("you", 8, "filter") and r["suggested"]["bars"] != 8
    apart = W.plan(dict(state=dict(s, songs=[1, 3, 2])))
    assert apart["state"]["joins"] == s["joins"] and {j["by"] for j in apart["plan"]["joins"]} == {"suggested"}
    assert W.suggest(dict(state=dict(s, songs=[3], aside=[1, 2])))["state"]["joins"] == s["joins"]
    assert W.plan(dict(state=dict(apart["state"], songs=[1, 2, 3])))["plan"]["joins"][0] == r
    wild = W.plan(dict(state=state(1, 2, joins=[dict(a=1, b=2, out=9999, into=-4, bars=500, swap=77)])))["plan"]["joins"][0]
    assert wild["into"] == 0 and wild["bars"] % 4 == 0 and wild["bars"] > 48 and wild["swap"] == wild["bars"]


def test_a_preview_that_cannot_be_made_says_why(lib):
    lib.read(1, 2, 3)
    for ab, say in (((1, 3), "not next to each other"), ((2, 1), "not next to each other"), ((3, 4), "“Delta” can't be played: it is not read yet"), ((1, None), "a join has")):
        with pytest.raises(ValueError, match=say):
            W.preview(dict(state=state(1, 2, 3, 4), a=ab[0], b=ab[1]))
    W.preview(dict(state=state(1, 2), a=1, b=2))
    keep = lib.file(2).rename(lib.file(2).with_suffix(".away"))
    with pytest.raises(ValueError, match="“Beta” can't be played: its file can't be found"):
        W.preview(dict(state=state(1, 2), a=1, b=2))
    keep.rename(lib.file(2))
    lib.file(3).unlink()
    lib.file(3).write_bytes(b"not a sound")
    lib.read(3)
    with pytest.raises(ValueError, match="“Beta” and “Gamma” could not be made: a file can't be read"):
        W.preview(dict(state=state(2, 3), a=2, b=3))
    assert not W.RENDERS._jobs                                                        # (and it can be asked for again)


def test_what_is_wanted_now_goes_before_what_is_prepared_ahead():
    R, ran, gate = work.Renders(), [], {k: threading.Event() for k in "abcdef"}
    assert 1 < R.AHEAD < R.MOST                                                      # (there is always room for one that is wanted now)
    R.MOST, R.AHEAD = 2, 1
    make = lambda k: lambda: (ran.append(k), gate[k].wait(5))
    ask = lambda k, now: threading.Thread(target=R.get, args=(k, make(k), now), daemon=True).start()
    ask("a", False)
    until(lambda: ran == ["a"])
    ask("b", False)
    ask("c", False)
    time.sleep(0.05)
    assert ran == ["a"]                                                              # so many at a time ahead (one here) ...
    ask("d", True)
    until(lambda: ran == ["a", "d"])                                                 # ... so there is room for one wanted now
    ask("e", True)
    until(lambda: len(R._jobs) == 5)
    ask("c", True)                                                                   # (prepared ahead, and now wanted)
    until(lambda: R._jobs["c"]["now"])
    assert ran == ["a", "d"]                                                         # never more than two
    gate["d"].set()
    until(lambda: ran == ["a", "d", "c"])                                            # the last one asked for is the one waited for
    gate["c"].set()
    until(lambda: ran == ["a", "d", "c", "e"])
    [g.set() for g in gate.values()]
    until(lambda: not R._jobs)
    assert ran[-1] == "b" and len(ran) == 5


def test_reading_waits_for_a_preview_someone_wants():
    R, gate, read = work.Renders(), threading.Event(), []
    threading.Thread(target=R.get, args=("k", gate.wait), daemon=True).start()
    until(lambda: R._jobs)
    r = work.Reader(lambda t: read.append(t), R.idle)
    r.ask([1])
    time.sleep(0.1)
    assert not read
    gate.set()
    until(lambda: read == [1])


# ------------------------------------------------------------------ saved ones, and the whole way through the server

def test_saved_mixtapes_through_the_server(lib, server):  # noqa: F811
    def ask(path, body=None):
        code, _, data = server("GET" if body is None else "POST", "/api/mixtape/" + path, body)
        return code, json.loads(data)
    s = state(1, 2, name="Late", future=dict(deep=[1, None, "é"]))
    s["joins"] = [dict(a=1, b=2, blend="cut", mystery=3)]
    code, r = ask("save", dict(name="Late", state=s, expected=None))
    at = r["updated_at"]
    assert code == 200 and ask("open", dict(name="Late")) == (200, dict(state=s, updated_at=at))
    old = dict(s, joins=[dict(a=1, b=2, blend="weave", bars=16, take=2)])                     # (a kind there is no more: as one of those there are)
    ask("save", dict(name="Old", state=old))
    assert ask("open", dict(name="Old"))[1]["state"]["joins"] == [dict(a=1, b=2, blend="stems", bars=16, who="ABAB")] and ask("delete", dict(name="Old"))[0] == 200
    code, r = ask("save", dict(name="Late", state=s, expected=None))
    assert code == 409 and r["changed"] is True and "already" in r["error"] and r["updated_at"] == at
    code, r = ask("save", dict(name="Late", state=dict(s, songs=[2]), expected=at))
    assert code == 200 and r["updated_at"] > at
    code, r = ask("save", dict(name="Late", state=s, expected=at))                    # (another window has saved since)
    assert code == 409 and r["changed"] and ask("open", dict(name="Late"))[1]["state"]["songs"] == [2]
    ask("save", dict(name="Early", state=state(4, 777)))                              # (a song that has left the library is no reason not to save)
    assert [(m["name"], m["songs"]) for m in ask("list")[1]["mixtapes"]] == [("Early", 2), ("Late", 1)]
    assert ask("delete", dict(name="Late")) == (200, dict(ok=True)) and ask("open", dict(name="Late"))[0] == 400
    assert ask("save", dict(name="Late", state=s, expected=None))[0] == 200            # undone
    assert ask("save", dict(name=" ", state=s)) == (400, dict(error="a Mixtape needs a name"))
    assert ask("save", dict(name="x", state=state(1, 1)))[0] == 400


def test_pairs_marked_and_unmarked_are_noted_once(lib):
    def noted():
        with db.connect() as con:
            return [tuple(r) for r in con.execute("SELECT a, b, apart FROM mixtape_apart ORDER BY rowid")]
    save = lambda name, at=None, **k: W.save(dict(name=name, state=state(1, 2, 3, **k), expected=at))["updated_at"]
    at = save("One", apart=[[2, 1]])
    assert noted() == [(1, 2, 1)]
    at = save("One", at, apart=[[1, 2], [3, 1]])
    assert noted() == [(1, 2, 1), (1, 3, 1)]
    save("Copy", apart=[[1, 2], [1, 3]])                                              # (nothing new in it)
    at = save("One", at, apart=[[3, 1]])
    save("One", at, apart=[[1, 3]])
    save("Other")                                                                     # (has the songs, not the mark: that says nothing)
    assert noted() == [(1, 2, 1), (1, 3, 1), (1, 2, 0)]
    W.delete(dict(name="One"))
    save("One", apart=[[1, 3]])
    assert len(noted()) == 3 and W.open_(dict(name="One"))["state"]["apart"] == [[1, 3]]


def test_from_picking_songs_to_hearing_a_join_through_the_server(lib, server):  # noqa: F811
    def ask(path, body=None):
        code, _, data = server("GET" if body is None else "POST", "/api/mixtape/" + path, body)
        return code, json.loads(data)
    assert ask("songs?q=coil%20sisters&n=1")[1]["total"] == 2
    assert ask("songs?n=many") == (400, dict(error="offset and n should be whole numbers"))
    assert ask("read", dict(ids=[1, 2, 3], first=False))[0] == 200
    until(lambda: ask("read")[1]["left"] == 0)
    assert sorted(ask("read")[1]["done"]) == [1, 2, 3]
    code, r = ask("suggest", dict(state=state(aside=[1, 2, 3])))
    assert code == 200 and sorted(r["state"]["songs"]) == [1, 2, 3]
    assert ask("plan", dict(state=r["state"]))[1]["plan"]["joins"] == r["plan"]["joins"]
    a, b = r["state"]["songs"][:2]
    code, p = ask("preview", dict(state=r["state"], a=a, b=b))
    assert code == 200 and set(p) == {"url", "secs", "from", "over", "key", "view"} and p["url"] == f"_data/mixtape/previews/{p['key']}.wav"
    assert ask("preview", dict(state=r["state"], a=b, b=a)) == (400, dict(error="those two songs are not next to each other in this Mixtape"))
    assert ask("read", dict(ids=[900])) == (400, dict(error="none of these songs are in the library"))
    assert ask("read", dict(ids="all"))[0] == 400 and ask("nothing")[0] == 404 and ask("nothing", {})[0] == 404
    assert server("POST", "/api/mixtape/list", {}, Origin="https://evil.example")[0] == 403


def test_the_page_is_told_plainly_when_the_app_itself_fails(lib, server, monkeypatch):  # noqa: F811
    monkeypatch.setitem(W.CALLS, ("POST", "plan"), lambda req: {}["x"])
    code, _, body = server("POST", "/api/mixtape/plan", dict(state=state()))
    assert code == 500 and json.loads(body)["error"] == "something went wrong in the app (KeyError)"


# ------------------------------------------------------------------ sound kept in memory

def test_the_sound_kept_in_memory_is_let_go_when_nobody_uses_the_mixtape(monkeypatch):
    from digitalcrate import quiet as Q

    class Clock:
        t = 1000.0
    monkeypatch.setattr(Q, "clock", lambda: Clock.t)
    monkeypatch.setattr(Q, "_ON", {})
    monkeypatch.setattr(W, "IDLE", 0.1)                             # (it looks every fifth of that; the clock is set by hand)
    monkeypatch.setattr(W, "_IDLE", [None])
    monkeypatch.setattr(W, "_USED", [1000.0])
    monkeypatch.setattr(W, "_SIDES", W._Kept(8))
    monkeypatch.setattr(W, "_PARTS", W._Kept(8))
    y = np.zeros((2, 1000), np.float32)
    W._SIDES.put("a", y, y)
    W._PARTS.put((1, "on", 0, 1000), y)
    kept = lambda: len(W._SIDES.d) + len(W._PARTS.d)                # noqa: E731
    time.sleep(0.15)
    assert kept() == 2                                              # no time has passed
    Q.playing("p", True, "mixtape")
    Clock.t += 20
    time.sleep(0.15)
    assert kept() == 2 and W._USED[0] == Clock.t                    # it plays: nothing is asked for, and it is in use
    Q.playing("p", False)
    Q.playing("p", True, "mashup")                                  # something else plays: nobody uses the Mixtape
    Clock.t += 1
    until(lambda: kept() == 0 and W._IDLE[0] is None, 5)
    W._PARTS.put((1, "on", 0, 1000), y)                             # and wanted again: kept again, and watched again
    assert kept() == 1 and W._IDLE[0] is not None
    Clock.t += 1
    until(lambda: kept() == 0, 5)


def test_every_change_counts_as_use(monkeypatch):
    from digitalcrate import quiet as Q
    monkeypatch.setattr(W, "_USED", [0.0])
    monkeypatch.setattr(Q, "clock", lambda: 77.0)
    W._state(dict(state=state()))
    assert W._USED == [77.0]
