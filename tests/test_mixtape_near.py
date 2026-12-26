"""Play from anywhere in a Mixtape (whole.near, web._near), where everything in it lies (web.lines), and its songs close up (web.waves)."""
import base64
import json
import threading
import time

import numpy as np
import pytest
import soundfile as sf

from digitalcrate import config as C
from digitalcrate.mixtape import evaluate, numbers as N, timeline, web as W, whole as H, work
from tests.test_mixtape import crate
from tests.test_mixtape_parts import ready, tones
from tests.test_mixtape_preview import clicks, engine
from test_mixtape_web import lib, sounds, state, taken  # noqa: F401 (a library of six songs; two with their parts)

SR = C.SR


def pieces(x, T, reach=20.0):
    return H.pieces(x, T, [(max(0.0, j["start"]["sec"] - reach), min(T["length"], j["end"]["sec"] + reach)) for j in T["joins"]])


def stretch(x, T, F, got, t, get, secs=6.0):
    q = H.near(x, T, got, t, secs)
    y, cut = H.nearby(x, T, F, q, get)
    n = int(round((q["end"] - q["at"] + H.lead(q) + H.LAP) * SR))
    return q, y[:, cut:cut + n]


def spectrum(y):
    """How loud each stretch of 10 Hz is, over half a second."""
    n = SR // 2
    return np.abs(np.fft.rfft(y[0, :n] * np.hanning(n)))[: 4000 // 2]


@engine
@pytest.mark.parametrize("blend", ["slow", "xfade", "filter", "echo", "cut", "fade", "eq", "bassline"], ids="as {}".format)          # (an id "slow" would leave it out: conftest)
def test_from_anywhere_it_is_what_the_piece_has_there(blend):
    """Before the join, at its start, inside it, at its end, after it: the same sound at the same second, but for the engine's phase."""
    F = crate((120, 0), (123, 0))
    x = evaluate(F, [1, 2], joins=[dict(a=1, b=2, blend=blend)])
    T = timeline(x, F)
    # (each song tones of its own: the same ones in both would add up by their phase)
    songs = {t: clicks({t: F[t]}, tone=v) for t, v in ((1, (110, 440, 1760)), (2, (150, 590, 2100)))}
    get = lambda t, a, b: songs[t](t, a, b)             # noqa: E731
    j, got = T["joins"][0], pieces(x, T)
    p = next(q for q in got if q["join"] == 0)
    whole = H.sound(x, T, F, p, get)
    s, e = j["start"]["sec"], j["end"]["sec"]
    for t in (p["at"] + 0.5, s - 3, s - 0.2, s + 0.01, (s + e) / 2, e - 1, e + 0.3, e + 5):
        q, y = stretch(x, T, F, got, t, get)
        assert q["at"] <= t < q["end"] and t - q["at"] <= H.NEAR and q["end"] - q["at"] >= H.NEAR - 1e-6
        i = int(round((q["at"] - H.lead(q) - p["at"] + H.lead(p)) * SR))
        if q["join"] != 0 or i < 0:
            continue
        assert y.shape[1] == int(round((q["end"] - q["at"] + H.lead(q) + H.LAP) * SR))
        for k in (0, y.shape[1] // 2):
            a, b = spectrum(y[:, k:]), spectrum(whole[:, i + k:])
            assert np.abs(a - b).max() < 0.12 * b.max(), (t - s, k)


@engine
@pytest.mark.parametrize("blend", sorted(N.STEMS))
def test_from_anywhere_in_a_join_made_of_parts(blend):
    F = ready((120, 0), (122, 0))
    x = evaluate(F, [1, 2], joins=[dict(a=1, b=2, blend=blend, bars=16)])
    if x["joins"][0]["blend"] != blend:
        pytest.skip("not to be made of these two")
    T = timeline(x, F)
    got = pieces(x, T)
    p = next(q for q in got if q["join"] == 0)
    whole = H.sound(x, T, F, p, tones)
    s, e = (T["joins"][0][k]["sec"] for k in ("start", "end"))
    for t in (s - 2, s + 1, (s + e) / 2, e - 2):
        q, y = stretch(x, T, F, got, t, tones)
        i = int(round((q["at"] - H.lead(q) - p["at"] + H.lead(p)) * SR))
        a, b = spectrum(y), spectrum(whole[:, i:])
        assert np.abs(a - b).max() < 0.12 * b.max(), t - s


def test_a_stretch_near_the_end_of_a_piece_is_long_enough():
    T = dict(length=100.0, joins=[dict(start=dict(sec=40.0), end=dict(sec=50.0))])
    got = [dict(at=0.0, end=35.0, join=None, song=0), dict(at=35.0, end=55.0, join=0, song=0), dict(at=55.0, end=100.0, join=None, song=1)]
    near = lambda t, secs=10: H.near(None, T, got, t, secs)          # noqa: E731
    assert near(10) == dict(at=10, end=20, join=None, song=0)
    assert near(34) == dict(at=34, end=44, join=0, song=0)           # one song alone: the next piece has it too
    assert near(54) == dict(at=54, end=64, join=None, song=1)
    assert near(45) == dict(at=45, end=55, join=0, song=0)
    got[1]["end"], got[2]["at"] = 51.0, 51.0
    assert near(49) == dict(at=47, end=51, join=0, song=0)           # both sound there: from a little before
    assert near(99.5) == dict(at=96, end=100, join=None, song=1) or near(99.5)["end"] == 100
    assert near(-5)["at"] == 0 and near(500)["end"] == 100


def test_taming_looks_only_where_it_is_loud():
    rng = np.random.default_rng(1)
    y = (0.05 * rng.normal(size=(2, SR * 4))).astype(np.float32)
    assert H.tame(y, -1.0) is y
    y[:, SR:SR + 2000] *= 12
    z = H.tame(y, -1.0)
    from digitalcrate.master import _true_peak
    assert _true_peak(z, SR) <= -0.9 and np.array_equal(z[:, 3 * SR:], y[:, 3 * SR:]) and np.abs(z[:, SR:SR + 2000]).max() > 0.6


# ------------------------------------------------------------------ what the page asks

def test_the_page_plays_from_anywhere(taken):  # noqa: F811
    st = state(1, 2)
    w = W.whole(dict(state=st))
    ask = lambda t, **k: W.whole(dict(state=st, **{"from": t}, **k))           # noqa: E731
    r = ask(20.0, secs=5)
    y, sr = sf.read(C.LIB_ROOT / r["url"], always_2d=True)
    assert r["at"] == 20 and r["end"] == 25 and not r["exact"] and sr == SR and len(y) == round((5 + r["lead"] + w["lap"]) * SR)
    assert ask(20.0, secs=5)["key"] == r["key"]
    k = next(i for i, p in enumerate(w["pieces"]) if p["at"] <= 20 < p["end"])
    one = W.whole(dict(state=st, piece=k))
    r = ask(20.0, secs=5)                                                      # its piece is made: cut from that, sample for sample
    z, (y, _) = sf.read(C.LIB_ROOT / one["url"], always_2d=True)[0], sf.read(C.LIB_ROOT / r["url"], always_2d=True)
    p = w["pieces"][k]
    i = round((20 - r["lead"] - p["at"] + p["lead"]) * SR)
    assert r["exact"] and any(np.array_equal(y, z[i + d:i + d + len(y)]) for d in (-1, 0, 1))
    end = ask(w["length"] + 9)
    assert end["end"] == pytest.approx(w["length"], abs=1e-3)
    for bad in (dict(state=st, **{"from": "x"}), dict(state=st, **{"from": True}), dict(state=st, secs=None, **{"from": 3}), dict(state=st, **{"from": float("nan")})):
        with pytest.raises(ValueError):
            W.whole(bad)


def test_only_the_last_few_stretches_are_kept(taken, monkeypatch):  # noqa: F811
    monkeypatch.setattr(W, "NEAR_KEPT", 2)
    W._NEAR.clear()
    got = [W.whole(dict(state=state(1, 2), secs=4, **{"from": 5.0 + k})) for k in range(4)]
    assert [(C.LIB_ROOT / r["url"]).is_file() for r in got] == [False, False, True, True]


def test_where_the_pointer_no_longer_rests_nothing_is_made(taken, monkeypatch):  # noqa: F811
    go, made = threading.Event(), []
    monkeypatch.setattr(work.Renders, "AHEAD", 1)
    real = H.nearby

    def slow(x, T, F, q, get):
        made.append(q["at"])
        go.wait(10)
        return real(x, T, F, q, get)
    monkeypatch.setattr(H, "nearby", slow)
    out = {}
    ask = lambda t: threading.Thread(target=lambda: out.__setitem__(t, W.whole(dict(state=state(1, 2), secs=4, ahead=True, **{"from": t}))))      # noqa: E731
    some = [ask(t) for t in (5.0, 9.0, 13.0, 17.0)]
    for th in some:
        th.start()
        time.sleep(0.15)
    go.set()
    [th.join(20) for th in some]
    assert made == [5.0, 17.0] and out[9.0] == out[13.0] == dict(dropped=True) and out[17.0]["url"]


def test_where_everything_lies(lib):  # noqa: F811
    lib.read(1, 2, 4)
    st = state(1, 2, 4, limits=dict(tempo=8, key=1, mode="meet", bpm=None))
    r, w = W.lines(dict(state=st)), W.whole(dict(state=st))
    assert set(r) == {"length", "songs", "joins", "bars", "tempo", "loud"} and r["length"] == w["length"] and r["joins"] == w["joins"]
    assert [s["track"] for s in r["songs"]] == [1, 2, 4] and len(r["loud"]) == 3 and max(r["loud"]) == 1
    J, run = W._laid(W._state(dict(state=st)))
    for n, s in enumerate(r["songs"]):
        m = np.array(s["map"])
        assert (np.diff(m[:, 0]) >= 0).all() and m[0, 0] == pytest.approx(s["from"], abs=2e-3) and m[-1, 0] == pytest.approx(s["to"], abs=2e-3)
        for _, sec, _, at in run[1]["songs"][n]["markers"]:
            assert abs(np.interp(at, m[:, 0], m[:, 1]) - sec) < 0.0065
    assert (np.diff(r["bars"]) > 1).all() and (np.diff(r["bars"]) < 3).all()
    assert W.lines(dict(state=state())) == dict(length=0.0, songs=[], joins=[], bars=[], tempo=[])
    assert len(W.lines(dict(state=state(1)))["songs"]) == 1                    # (one song: it lies there too)
    assert [s["track"] for s in W.lines(dict(state=state(1, 2, 3, 4)))["songs"]] == [1, 2]           # as far as it is read
    assert json.dumps(r)


def test_bars_that_go_round_are_a_jump_in_the_map():
    F = crate((120, 0), (120, 0))
    x = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=60, into=0, bars=16, loop=dict(side="a", **{"from": 60}, bars=4, times=4))])
    T = timeline(x, F)
    from digitalcrate.mixtape import pictures
    m = pictures.lines(T)["songs"][0]["map"]
    jumps = [(a, b) for a, b in zip(m, m[1:]) if a[0] == b[0]]
    assert len(T["songs"][0]["parts"]) > 1 and len(jumps) == len(T["songs"][0]["parts"]) - 1 and all(b[1] < a[1] for a, b in jumps)
    b = pictures.lines(T)["bars"]
    assert min(np.diff(b)) > 1.9


def test_a_song_close_up(lib):  # noqa: F811
    lib.read(1, 2)
    r = W.waves(dict(ids="1,2,3,99"))["waves"]
    assert set(r) == {"1", "2"}
    bands = lambda w: np.stack([np.frombuffer(base64.b64decode(b), np.uint8) for b in w["bands"]])                # noqa: E731
    a = bands(r["1"])
    assert r["1"]["rate"] == 100 and r["1"]["from"] == 0 and abs(a.shape[1] - 100 * r["1"]["secs"]) <= 1 and a.max() > 20
    f = W.waves({"ids": "1", "rate": "1000", "from": "10", "to": "12"})["waves"]["1"]
    b = bands(f)
    assert b.shape == (3, 2000) and f["from"] == 10
    assert np.abs(b.reshape(3, 200, 10).max(2).astype(int) - a[:, 1000:1200]).max() <= 2                          # the same heights, finer
    assert bands(W.waves({"ids": "1", "from": "1e5"})["waves"]["1"]).shape == (3, 0)
    for bad in (dict(ids="1", rate="7"), {"ids": "1", "from": "x"}, {"ids": "1", "to": "nan"}):
        with pytest.raises(ValueError):
            W.waves(bad)
