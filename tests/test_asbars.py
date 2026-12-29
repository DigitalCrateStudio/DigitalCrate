"""A stretch of a song without a beat, taken as so many bars (digitalcrate/asbars.py)."""
import json
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from digitalcrate import asbars as AB
from digitalcrate import songbeat as SB
from test_beat1 import live_clips
from test_songbeat import SR, lib, ready, sung  # noqa: F401 (a library of songs without a beat)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    from digitalcrate import edit
    monkeypatch.setattr(edit, "heard", lambda y: (np.ones(512, np.float16).tobytes(), "{}"))


def notes(*hz, secs=8.0):
    t = np.arange(int(secs * SR)) / SR
    y = sum(np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t) for f in hz) * 0.1
    return np.stack([y, y]).astype(np.float32)


def test_the_bars_that_need_the_least_stretching():
    assert AB.fitted(8.0, 120) == (4, 1.0) and AB.fitted(9.0, 120)[0] == 4 and AB.fitted(11.5, 120)[0] == 6
    for secs in (1, 2.3, 7, 19, 33):
        for bpm in (60, 87, 140):
            n, times = AB.fitted(secs, bpm)
            assert n in AB.BARS and (times <= AB.MOST or n == 1)


def test_it_goes_round_without_a_seam():
    y = notes(220.5, secs=12)
    x = AB.make(y, 2.0, 7.37)
    assert x.shape == (2, round(5.37 * SR))
    jump = np.abs(np.diff(np.concatenate([x[0, -200:], x[0, :200]]))).max()
    assert jump < 1.2 * np.abs(np.diff(y[0])).max()                                  # (no click where it starts again)
    end = AB.make(y, 6.0, 12.0)                                                      # (nothing comes after it in the song: it fades)
    assert abs(end[0, -1]) < 1e-3 and abs(end[0, 0]) < 1e-3


def test_only_a_clear_key_counts():
    assert AB.key_of(notes(220, 261.63, 329.63, 246.94, 293.66))[:3] == (9, "minor", True)
    assert not AB.key_of(notes(110))[2]                                              # (a drone)
    assert not AB.key_of(np.random.default_rng(1).normal(0, 0.1, (2, 8 * SR)).astype(np.float32))[2]


def test_heard_then_kept_as_a_loop_of_the_song(lib):  # noqa: F811
    import soundfile as sf
    from digitalcrate import config as C, db
    ask = {"id": 1, "from": 10.0, "to": 18.5, "bars": 4, "bpm": 120}
    h = AB.asbars(dict(ask, hear=True))
    y, sr = sf.read(str(C.LIB_ROOT / h["url"]))
    assert len(y) == round(8.0 * sr) and h["times"] == pytest.approx(8 / 8.5, abs=1e-3) and "row" not in h
    assert not db.connect().execute("SELECT count(*) FROM samples").fetchone()[0]    # (hearing it keeps nothing)
    k = AB.asbars(ask)
    s = dict(db.connect().execute("SELECT * FROM samples").fetchone())
    assert (s["track_id"], s["kind"], s["bars"]) == (1, "loop", 4) and s["bpm"] == pytest.approx(4 * 240 / 8.5, abs=0.01) and s["dur"] == pytest.approx(8.5, abs=0.001)
    assert json.loads(s["ops"])["asbars"] == {"song": 1, "from": 10.0, "to": 18.5} and k["title"] == "Night Bus, 0:10" and (C.LIB_ROOT / s["path"]).is_file()
    # it plays in the mix at any tempo, exactly its bars long, and the song is still one without a beat
    for bpm in (100, 140):
        y, sr = sf.read(str(lib.bounce_render(k["row"]["path"], bpm)))
        assert len(y) == round(4 * 240 / bpm * sr)
    assert 1 not in lib.library() and 1 in [x["track"] for x in SB.missing(db.connect())]


def test_a_stretch_without_a_key_stays_at_its_pitch(lib, monkeypatch):  # noqa: F811
    from digitalcrate import audio
    from digitalcrate.conform import lookup, plan
    monkeypatch.setattr(audio, "decode", lambda *a, **k: notes(110, secs=120))
    k = AB.asbars({"id": 1, "from": 10, "to": 18, "bars": 4, "bpm": 120, "key": "D#m"})
    assert k["key"] is None and k["semis"] == 0 and plan(*lookup(k["row"]["path"]), "D#m")[0] == 0
    monkeypatch.setattr(audio, "decode", lambda *a, **k: notes(220, 261.63, 329.63, 246.94, 293.66, secs=120))
    k = AB.asbars({"id": 1, "from": 20, "to": 28, "bars": 4, "bpm": 120, "key": "Bm"})
    assert AB.asbars({"id": 1, "from": 20, "to": 28, "bars": 4, "bpm": 120, "key": "Bm", "its": "", "hear": True})["semis"] == 0      # (you say it has none)
    said = AB.asbars({"id": 1, "from": 20, "to": 28, "bars": 4, "bpm": 120, "key": "Bm", "its": "G", "hear": True})                   # (or another one: as D major, five down)
    assert said["key"] == "G" and said["semis"] == -5
    with pytest.raises(ValueError, match="not a key"):
        AB.asbars({"id": 1, "from": 20, "to": 28, "bars": 4, "bpm": 120, "its": "H"})
    assert k["key"] == "Am" and k["semis"] == 2 == plan(*lookup(k["row"]["path"]), "Bm")[0]             # (heard as it will play)


def test_what_cant_be_is_said(lib):  # noqa: F811
    ok = {"id": 1, "from": 10, "to": 18, "bars": 4, "bpm": 120}
    for bad, say in (({"to": 10.5}, "1 to 60 seconds"), ({"to": 90}, "1 to 60 seconds"), ({"from": 200}, "start inside"), ({"to": 500}, "end inside"), ({"bars": 5}, "1, 2, 3, 4, 6, 8, 12 or 16"),
                     ({"bars": 8}, "100% longer, which is too far: try 4"), ({"bars": 1}, "75% shorter"), ({"bpm": None}, "no tempo"), ({"from": float("nan")}, "start inside")):
        with pytest.raises(ValueError, match=say):
            AB.asbars({**ok, **bad})
    SB.keep(dict(id=1, bpm=96, first=0.4))
    with pytest.raises(ValueError, match="has a beat"):
        AB.asbars(ok)


def test_a_mix_with_one_does_all_that_a_mix_does(lib, tmp_path, monkeypatch):  # noqa: F811
    """Its song isn't among the prepared ones: the fit, the dice, a saved mix, the play strip and the Live set have to do without."""
    from digitalcrate import als, config as C
    k = AB.asbars({"id": 1, "from": 10, "to": 20, "bars": 4, "bpm": 96})
    SB.keep(dict(id=2, bpm=80, first=0.4))
    ready(lib, 2)
    assert 1 not in lib.library() and 2 in lib.library()
    slots = {"x": dict(stem="other", track=1, bar0=0, n=4, k=1, bounce=k["row"]["path"]), "o": dict(stem="other", track=2, bar0=4, n=4, k=1)}
    state = dict(bpm=90, key="Am", slots=slots)
    assert "slots" in lib.info(state)
    assert lib.pick("bass", state, n=4)["track"] == 2 and lib.top_fits("bass", state, n=4) is not None
    assert lib.pick("other", state, slot="x", n=4) is not None                                  # (the die on that very track)
    lib.log("like", state, "other")
    lib.save_mix("With a drone", dict(state, order=["x", "o"]))
    assert "With a drone" in json.dumps(lib.mixes())
    try:
        als.template()
    except FileNotFoundError:
        return      # (Live isn't installed, as on GitHub)
    monkeypatch.setattr(C, "MASHUPS", tmp_path / "live", raising=False)
    slots["x"].update(artist="Ada Quill", title="Night Bus, 0:10")
    A = dict(label="A", name="A", order=["x", "o"], roles={"x": "other", "o": "other"}, slots=slots)
    B = dict(A, label="B", name="B", order=["x"], slots={"x": slots["x"]})
    for layout in ("session", "both", "strip"):
        to = tmp_path / "live" / layout
        res = lib.export("With a drone", 90, "Am", [A, B], reveal=False, effects="dry", layout=layout, to=str(to))
        clips = [c for c in live_clips(next(to.parent.rglob("*.als"))) if "Night Bus" in ET.tostring(c, encoding="unicode")]
        assert res["clips"] >= 3 and len(clips) >= (1 if layout == "strip" else 2) and all(float(c.find("Loop/LoopEnd").get("Value")) == 16 for c in clips), layout
        assert any("Ada Quill - Night Bus" in f.name for f in to.parent.rglob("*.wav"))
