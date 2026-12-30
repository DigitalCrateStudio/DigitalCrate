"""A Mixtape as a Live set (mixtape/liveset.py): read back from the .als and held against the timeline, on made-up songs."""
import gzip
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from digitalcrate import als, config as C
from digitalcrate.mixtape import desk as D, evaluate, liveset as L, numbers as N, parts as X, preview as P, timeline, web as W
from digitalcrate.mixtape.plan import judge
from digitalcrate.mixtape.timeline import Tempo
from tests.test_mixtape import crate
from tests.test_mixtape_parts import ready
from tests.test_mixtape_preview import clicks
from tests.test_mixtape_web import lib, sounds, state, taken, until  # noqa: F401

def _live_ok():
    try:
        als.devices_ok(); als.device("Utility")
        return True
    except (FileNotFoundError, OSError):
        return False


pytestmark = pytest.mark.skipif(not _live_ok(), reason="Ableton Live isn't installed: a set starts from its empty one")
V = lambda e, path, kind=float: (lambda v: v == "true" if kind is bool else kind(v))(e.find(path).get("Value"))  # noqa: E731


def hard():
    """A song whose beat 1 is late, one played by hand, one at half the tempo, and one without a beat."""
    d = 2.0 * (1 + 0.02 * np.sin(np.arange(130) / 9))
    return crate(dict(bpm=118, first=0.73), dict(bars=0.4 + np.r_[0, np.cumsum(d)][:-10], secs=245.0), dict(bpm=61.0, secs=250.0), dict(bpm=None, secs=200.0))


def noise(F):
    made = {t: (0.05 * np.random.default_rng(t).standard_normal((2, int((f["duration"] + 1) * P.SR)))).astype(np.float32) for t, f in F.items()}
    return lambda t, a, b: P._cut(made[t], int(round(a * P.SR)), int(round(b * P.SR)))


def written(F, tmp_path, get=None, order=None, name="Tape", **k):
    x = evaluate(F, order or list(F), **k)
    T = timeline(x, F)
    r = L.write(x, T, F, get or clicks(F), None, tmp_path, name)
    return x, T, r, ET.parse(gzip.open(Path(r["dest"]) / r["als"])).getroot().find("LiveSet")


def tracks(ls):
    return {V(t, "Name/UserName", str): t for t in ls.find("Tracks") if t.tag == "AudioTrack"}


def clips(t):
    return list(t.find("DeviceChain/MainSequencer/Sample/ArrangerAutomation/Events"))


def tempo_of(ls):
    m = ls.find("MainTrack")
    tid = m.find("DeviceChain/Mixer/Tempo/AutomationTarget").get("Id")
    ev = next(e for e in m.iter("AutomationEnvelope") if V(e, "EnvelopeTarget/PointeeId", str) == tid).findall("Automation/Events/FloatEvent")
    return [(float(e.get("Time")), float(e.get("Value"))) for e in ev]


def moves(t, device, param):
    """The automation of a device's parameter: [(beat, value)]."""
    d = next((d for d in t.find("DeviceChain/DeviceChain/Devices").iter() if d.find("UserName") is not None and d.find("On") is not None and V(d, "UserName", str) == device), None)
    if d is None:
        return None
    tid = d.find(param + "/AutomationTarget").get("Id")
    e = next(e for e in t.iter("AutomationEnvelope") if V(e, "EnvelopeTarget/PointeeId", str) == tid)
    return [(float(v.get("Time")), float(v.get("Value"))) for v in e.iter("FloatEvent")]


def heard_at(clip, sec):
    """The beat of the arrangement at which a second of the clip's file is played."""
    m = np.array([(float(w.get("SecTime")), float(w.get("BeatTime"))) for w in clip.find("WarpMarkers")])
    i = int(np.clip(np.searchsorted(m[:, 0], sec) - 1, 0, len(m) - 2))
    (s0, b0), (s1, b1) = m[i], m[i + 1]
    return V(clip, "CurrentStart") + b0 + (sec - s0) * (b1 - b0) / (s1 - s0) - V(clip, "Loop/LoopStart")


def test_every_bar_is_where_the_timeline_has_it(tmp_path):
    F = hard()
    x, T, r, ls = written(F, tmp_path, noise(F), joins=[dict(a=3, b=4, blend="fade")])
    points = tempo_of(ls)
    assert points[0][0] == -63072000 and points[1:] == [(pytest.approx(k), pytest.approx(v)) for k, _, v in T["tempo"]]
    line, start = Tempo(points[1:]), r["start_s"]
    every = [c for t in tracks(ls).values() for c in clips(t)]
    assert every and not any(V(c, "IsSongTempoLeader", bool) or V(c, "Loop/LoopOn", bool) or V(c, "AutoWarpPending", bool) for c in every)
    for t, s in zip(tracks(ls).values(), T["songs"]):
        cs = clips(t)
        assert V(cs[0], "CurrentStart") == pytest.approx(s["start"]["beat"], abs=1e-3) and V(cs[-1], "CurrentEnd") == pytest.approx(s["end"]["beat"], abs=1e-3)
        assert all(V(a, "CurrentEnd") == pytest.approx(V(b, "CurrentStart")) for a, b in zip(cs[:-1], cs[1:]))
        if F[s["track"]]["tempo"]["grid"] == "none":
            c, = cs
            assert not V(c, "IsWarped", bool) and V(c, "Loop/LoopStart") == pytest.approx(s["start"]["song"], abs=1e-3) and V(c, "Loop/LoopEnd") == pytest.approx(s["end"]["song"], abs=1e-3)
            continue
        bars = [m for m in s["markers"] if m[0] is not None]
        assert len(bars) > 40
        for c in cs:
            assert V(c, "IsWarped", bool) and V(c, "WarpMode", int) in (3, 6)
            m = [(float(w.get("SecTime")), float(w.get("BeatTime"))) for w in c.find("WarpMarkers")]
            assert len(m) >= 2 and all(a[0] < b[0] and a[1] < b[1] for a, b in zip(m[:-1], m[1:]))
            for bar, sec, beat, at in bars:
                if V(c, "CurrentStart") <= beat <= V(c, "CurrentEnd"):
                    assert abs(line.sec(heard_at(c, sec)) - start - at) < 0.0015 and at == pytest.approx(s["markers"][0][3] + line.sec(beat) - line.sec(s["markers"][0][2]), abs=0.001)
                    # (the clip counts the song's own beats, from its corrected beat 1)
                    assert heard_at(c, sec) - V(c, "CurrentStart") + V(c, "Loop/LoopStart") == pytest.approx(F[s["track"]]["beats"][bar] * s["count"], abs=0.01)
    steady, by_hand = (sum(len(c.find("WarpMarkers")) for c in clips(t)) for t in list(tracks(ls).values())[:2])
    assert steady <= 6 and by_hand > 40 and T["songs"][2]["count"] == 2
    assert [V(c, "WarpMode", int) for c in clips(list(tracks(ls).values())[1])] == [6, 3, 6]          # (its tempo is followed, so its middle is played as it is)


def test_a_song_is_only_stretched_where_it_bends(tmp_path):
    F = crate((120, 0), (124, 0), (124, 1))
    x, T, r, ls = written(F, tmp_path, semis={3: 1})
    a, b, c = ([(V(v, "WarpMode", int), V(v, "CurrentStart"), V(v, "CurrentEnd")) for v in clips(t)] for t in list(tracks(ls).values())[:3])
    j = T["joins"][0]
    assert [v[0] for v in a] == [3, 6] and a[1][1] == pytest.approx(j["start"]["beat"] - j["glide"]["a"] - 0.5)
    assert [v[0] for v in b] == [6, 3] and b[1][1] == pytest.approx(j["end"]["beat"] + j["glide"]["b"] - 0.5)
    assert [v[0] for v in c] == [6] and [V(v, "PitchCoarse", int) for v in clips(list(tracks(ls).values())[2])] == [1]


@pytest.mark.parametrize("blend", ["slow", "xfade", "bassline", "eq", "filter", "fade", "echo", "cut"], ids=lambda b: "blend-" + b[:3])
def test_fades_and_the_bass_are_the_apps(tmp_path, blend):
    F = crate((120, 0), (122, 0))
    x, T, r, ls = written(F, tmp_path, joins=[dict(a=1, b=2, blend=blend)])
    j, jt = x["joins"][0], T["joins"][0]
    assert j["blend"] == blend
    assert [(p["a"], p["b"], p["blend"]) for p in r["plain"]] == []
    p, line, zero = P.place(x, F, 1, 2), Tempo([(k, v) for k, _, v in T["tempo"]]), T["tempo"][0][1]
    k = np.linspace(jt["start"]["beat"] - 8, jt["end"]["beat"] + 8, 700)
    t = np.array([line.sec(v) for v in k]) + zero - p["at"]
    want = P.volumes(p, t, blend)
    for i, (tr, w) in enumerate(zip(tracks(ls).values(), want)):
        ev = np.array(moves(tr, "Echo cut" if blend == "echo" and not i else "Blend", "Gain"))
        got = np.interp(k, ev[:, 0], ev[:, 1])
        away = np.abs(t - p["over"][0]) > 0.02 if blend in ("cut", "echo") else np.ones(len(t), bool)
        assert np.abs(20 * np.log10(np.maximum(got, 0.01) / np.maximum(w, 0.01)))[away].max() < 0.15 and len(ev) < 40
    for tr, opens in zip(tracks(ls).values(), (False, True)):
        ev = moves(tr, "Blend filter", "Bands.0/ParameterA/Freq")
        turn = p["turn"] if blend in N.BLENDS else p["swap"]
        if blend in ("cut", "echo", "filter", "fade"):
            assert ev is None
            continue
        ev = np.array(ev)
        hz = np.interp(k, ev[:, 0], ev[:, 1])
        assert np.abs(np.log2(hz / P._slide(t, *turn, opens))).max() < 0.13 and hz[0] == (180 if opens else 10) and hz[-1] == (10 if opens else 180)


def test_a_long_fade_is_on_the_beat_where_it_can_be(tmp_path):
    """Two songs whose beats meet: a fade of so many bars, both tied to the one tempo, the bass left as it is, and a take of it as well. A song without a beat
    runs on at its own speed, as before."""
    F = crate((120, 0), (124, 0), dict(bpm=None, secs=200.0))
    x, T, r, ls = written(F, tmp_path, noise(F), joins=[dict(a=1, b=2, blend="fade", bars=16, take=2), dict(a=2, b=3, blend="fade")])
    j, k = T["joins"]
    assert x["joins"][0]["on"] and x["joins"][0]["bars"] == 16 and j["end"]["beat"] - j["start"]["beat"] == pytest.approx(64) and not k["on"] and not r["plain"]
    a, b, c = list(tracks(ls).values())[:3]
    assert all(V(v, "IsWarped", bool) for t in (a, b) for v in clips(t)) and [V(v, "IsWarped", bool) for v in clips(c)] == [False]
    assert V(clips(a)[-1], "CurrentEnd") == pytest.approx(j["end"]["beat"], abs=1e-3) and V(clips(b)[0], "CurrentStart") == pytest.approx(j["start"]["beat"], abs=1e-3)
    assert V(clips(a)[-1], "WarpMode", int) == V(clips(b)[0], "WarpMode", int) == 6                    # (they meet between their tempos)
    assert moves(a, "Blend", "Gain")[-1][0] == pytest.approx(j["end"]["beat"], abs=0.05) and not moves(a, "Blend filter", "Bands.0/ParameterA/Freq")
    names = [V(v, "Name", str) for v in ls.iter("Locator")]
    assert names[1].endswith(", Long fade)") and "off the beat" not in names[1] and "off the beat, Long fade" in names[2]


def test_the_sweep_the_bands_and_the_echo_move_as_the_apps(tmp_path):
    F = crate((120, 0), (122, 0), (121, 0), (122, 0))
    x, T, r, ls = written(F, tmp_path, joins=[dict(a=1, b=2, blend="filter"), dict(a=2, b=3, blend="eq"), dict(a=3, b=4, blend="echo")])
    line, zero, t = Tempo([(k, v) for k, _, v in T["tempo"]]), T["tempo"][0][1], list(tracks(ls).values())
    at = lambda ev, k: np.interp(k, *np.array(ev).T)  # noqa: E731
    j = T["joins"][0]
    k = np.linspace(j["start"]["beat"], j["end"]["beat"], 50)
    p = P.place(x, F, 1, 2)
    want = np.clip(P._sweep(p, np.array([line.sec(v) for v in k]) + zero - p["at"]), 10, 22000)
    for tr, band, rest in ((t[0], "Bands.0", None), (t[1], "Bands.0", 22000)):
        ev = moves(tr, "Filter sweep", band + "/ParameterA/Freq")
        assert np.abs(np.log2(at(ev, k) / want))[1:-1].max() < 0.13 and (rest is None or at(ev, k[-1] + 5) == rest)
    assert [V(d, "Bands.0/ParameterA/Mode/Manual", int) for d in (next(d for d in v.iter("Eq8") if V(d, "UserName", str) == "Filter sweep") for v in t[:2])] == [1, 6]
    j = T["joins"][1]
    a, n = j["start"]["beat"], j["end"]["beat"] - j["start"]["beat"]
    old, new = (moves(v, "Blend EQ", "Bands.1/ParameterA/Gain") for v in t[1:3])
    assert at(old, a - 1) == 0 and at(old, a + n * 0.5) == pytest.approx(-10, abs=0.01) and at(new, a + 0.05 * n) == pytest.approx(-10, abs=0.01) and at(new, a + n * 0.5) == pytest.approx(0, abs=0.01) and at(new, a + n + 9) == 0
    j = T["joins"][2]
    p = P.place(x, F, 3, 4)
    rise, beat = P._echo_rise(p, np.array([p["over"][0] - 3.0]))
    k = line.beat(j["start"]["sec"] - 3.0 - zero)
    assert at(moves(t[2], "Echo send", "Gain"), k) == pytest.approx(0.35 * rise[0], abs=0.005) and at(moves(t[2], "Echo lows", "Bands.0/ParameterA/Gain"), k) == pytest.approx(-6 * rise[0], abs=0.05)
    assert moves(t[2], "Echo send", "Gain")[-1][1] == 0 and moves(t[2], "Echo cut", "Gain")[-1][1] == 0 and moves(t[2], "Blend", "Gain")[-1][1] == 1
    d = next(t[2].iter("Delay"))
    assert not V(d, "DelayLine_SyncL/Manual", bool) and V(d, "DelayLine_TimeL/Manual") == pytest.approx(beat / 2, abs=1e-4) and V(d, "DryWet/Manual") == 1
    # (its own filter is off: it would take the lows off every echo; they get duller after it, echo by echo, once the song has stopped)
    assert not V(d, "Filter_On/Manual", bool) and V(d, "Feedback/Manual") == pytest.approx(0.7)
    tone = moves(t[2], "Echo tone", "Bands.1/ParameterA/Freq")
    assert [round(line.sec(k) + 0.0 - line.sec(j["start"]["beat"]), 3) for k, _ in tone[1:]] == [pytest.approx(beat / 2 * v, abs=0.002) for v in (0.5, 1.5, 2.5)]
    assert [v for _, v in tone] == [3900, 3900, 2650, 2250]


def test_all_of_it_lies_in_its_own_folder_and_nothing_is_written_over(tmp_path, monkeypatch):
    F = crate((120, 0), (122, 0), (121, 0))
    k = dict(joins=[dict(a=1, b=2, blend="filter"), dict(a=2, b=3, blend="slow")])
    monkeypatch.setattr(L, "FAR", 0.5)                                 # (a stretch of 1% counts as far: there is something to compare)
    F[3] = crate((120, 0), (122, 0), (122, 0))[3]
    x, T, r, ls = written(F, tmp_path, **k)
    dest = Path(r["dest"])
    assert dest == tmp_path / "Tape" and r["als"] == "Tape.als"
    was = {f: f.read_bytes() for f in dest.rglob("*") if f.is_file()}
    for ref in ls.iter("FileRef"):
        rel = V(ref, "RelativePath", str)
        if rel and any(rel.startswith(d) for d in ("Songs", "As heard")):
            assert V(ref, "RelativePathType", int) == 1 and Path(V(ref, "Path", str)) == dest / rel and (dest / rel).is_file()
    assert {Path(V(c, "SampleRef/FileRef/Path", str)) for t in tracks(ls).values() for c in clips(t)} == {f for f in was if f.suffix == ".flac"}
    assert [f.name for f in sorted((dest / "Songs").iterdir())] == ["01 Song 1.flac", "02 Song 2.flac", "03 Song 3.flac"]
    t = tracks(ls)
    assert list(t) == ["1 Song 1", "2 Song 2", "3 Song 3", "Interludes", "As heard"] and not clips(t["Interludes"])
    assert not V(t["As heard"], "DeviceChain/Mixer/Speaker/Manual", bool) and V(t["Interludes"], "DeviceChain/Mixer/Speaker/Manual", bool)
    c, = clips(t["As heard"])
    line, y = Tempo(tempo_of(ls)[1:]), sf.info(dest / "As heard" / "01 to 02.flac")
    assert not V(c, "IsWarped", bool) and line.sec(V(c, "CurrentEnd")) - line.sec(V(c, "CurrentStart")) == pytest.approx(y.duration, abs=0.002)
    assert V(c, "CurrentStart") < T["joins"][0]["start"]["beat"] and V(c, "CurrentEnd") > T["joins"][0]["end"]["beat"]
    assert [V(v, "Name", str) for v in ls.iter("Locator")] == ["1 Song 1"] + [f"{n + 2} Song {n + 2} ({j['word']}, {w})" for n, (j, w) in enumerate(zip(x["joins"], ("Filter sweep", "Slow blend")))]
    ids = [e.get("Id") for e in ls.iter() if "Id" in e.attrib and als.pointee(e.tag)]
    assert len(ids) == len(set(ids)) and max(map(int, ids)) < V(ls, "NextPointeeId", int)
    again = written(F, tmp_path, **k)[2]
    assert Path(again["dest"]) == tmp_path / "Tape 2" and again["als"] == "Tape 2.als" and [f.name for f in (tmp_path / "Tape 2").glob("*.als")] == ["Tape 2.als"]
    assert all(f.read_bytes() == b for f, b in was.items())


def test_a_song_over_full_scale_is_not_cut_off_and_is_as_loud(tmp_path):
    F = crate((120, 0), (120, 0))
    get = clicks(F, tone=(220,))
    loud = lambda t, a, b: get(t, a, b) * (13.7 if t == 1 else 5.0)  # noqa: E731
    x, T, r, ls = written(F, tmp_path, loud)
    top = np.abs(loud(1, 0, 10)).max()
    assert top > 1.3
    for (t, g), s, k in zip(tracks(ls).items(), x["songs"], (1, 2)):
        y = sf.read(Path(r["dest"]) / "Songs" / f"0{k} Song {k}.flac", always_2d=True)[0]
        assert np.abs(y).max() < 32767 / 32768 and sf.info(Path(r["dest"]) / "Songs" / f"0{k} Song {k}.flac").subtype == "PCM_16"
        c = clips(g)[0]
        want = loud(k, 0, 5).T * 10 ** (s["gain"] / 20)
        assert np.abs(y[:len(want)] * V(c, "SampleVolume") - want).max() < 1e-4
    # nothing goes over -1 dB: a Utility on the Main track turns it down
    d = ls.find("MainTrack/DeviceChain/DeviceChain/Devices")[0]
    assert V(d, "UserName", str) == "Mixtape level" and V(d, "Gain/Manual") == pytest.approx(10 ** (r["turned_down"] / 20), abs=0.01) and r["turned_down"] < -3


def test_bars_that_go_round_are_clips_end_to_end(tmp_path):
    F = crate((120, 0), (120, 0))
    x = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=90, into=0, bars=16)])
    x["joins"][0]["loop"] = dict(side="a", **{"from": 98}, bars=4, times=3)
    T = timeline(x, F)
    assert len(T["songs"][0]["parts"]) == 3
    c = L.laid(x, T, F)["songs"][0]["clips"]
    assert [round(v["end"] - v["start"]) for v in c] == [102 * 4, 16, 16] and [v["from"] for v in c] == [0, pytest.approx(98 * 4 - 0.02), pytest.approx(98 * 4 - 0.02)]
    assert all(a["end"] == pytest.approx(b["start"]) for a, b in zip(c[:-1], c[1:])) and c[1]["start"] == pytest.approx(102 * 4 - 0.02)     # (10 ms before the beat)
    assert L.laid(x, T, F)["joins"][0]["why"] is None


def test_through_the_server(taken, monkeypatch):  # noqa: F811
    """The answer says which joins sound different in Live; one made of parts is there in its parts; stopping it leaves nothing."""
    W.SET.clear()
    s = dict(state=state(1, 2, name="One: two", joins=[dict(a=1, b=2, blend="stems", bars=16)]), reveal=False)
    plain = []
    r = W.live_set(dict(s, look=True))
    assert r["plain"] == plain and r["folder"] == str(C.MIXTAPES_DIR) and r["mb"] > 10 and not W.SET and not C.MIXTAPES_DIR.exists()          # (nothing is made)
    r = W.live_set(s)
    assert r["of"] == 3 and r["made"] is None
    with pytest.raises(ValueError, match="already"):
        W.live_set(s)
    until(lambda: W.SET["made"] or W.SET["fault"], 60)
    r = W.live_set({})
    assert r["fault"] is None and r["done"] == 3 and Path(r["made"]["dest"]) == C.MIXTAPES_DIR / "One- two"
    assert r["made"]["plain"] == plain and not (C.MIXTAPES_DIR / "One- two" / "As heard").exists()
    assert {f.name for f in (C.MIXTAPES_DIR / "One- two" / "Parts").iterdir()} >= {f"{n:02d} Bára - {t} - {v}.flac" for n, t in ((1, "Alpha"), (2, "Beta")) for v in ("Voice", "Music", "Bass", "Drums")}
    json.dumps(r)
    write = L._file

    def stopping(f, y):
        W.live_set(dict(stop=True))
        return write(f, y)
    monkeypatch.setattr(L, "_file", stopping)
    W.live_set(s)
    until(lambda: W.SET["fault"], 60)
    assert W.SET["fault"] == "stopped" and [p.name for p in C.MIXTAPES_DIR.iterdir()] == ["One- two"]
    with pytest.raises(ValueError, match="two songs"):
        W.live_set(dict(state=state(1)))



HAND = [[round(float(u), 4), round(float(0.5 + 0.4 * np.sin(9 * u) + 0.01 * np.sin(700 * u)), 4)] for u in np.linspace(0.1, 0.8, 900)]      # (a move played in: 900 points, and a hand that trembles)


@pytest.mark.parametrize("own", [dict(take=1), dict(take=2), dict(take=4), dict(take=5), dict(deck=dict(x=HAND)), dict(take=3, deck=dict(al=dict(at=0.3), am=HAND, bhp=HAND, ah=dict(at=0.0)))], ids=lambda o: "-".join(o) + str(o.get("take", "")))
@pytest.mark.parametrize("blend", ["xfade", "eq", "filter", "bassline"])
def test_a_take_and_what_you_moved_are_in_the_set_as_the_desk_has_them(tmp_path, blend, own):
    F = crate((120, 0), (122, 0))
    x = evaluate(F, [1, 2], joins=[dict(a=1, b=2, blend=blend, **own)])
    T, j = timeline(x, F), x["joins"][0]
    assert j["blend"] == blend and (j["take"] or j["deck"])
    S, p = L.laid(x, T, F), P.place(x, F, 1, 2, T=T)
    c, line, zero = D.curves(p), Tempo([(k, v) for k, _, v in T["tempo"]]), T["tempo"][0][1]
    i = np.flatnonzero((c["t"] > p["over"][0] + 0.05) & (c["t"] < p["over"][1] - 0.05))[::20]
    k = np.array([line.beat(v + p["at"] - zero) for v in c["t"][i]])
    for side, s, loud in zip("ab", S["songs"], (c["old"], c["new"])):
        ev = np.array(s["blend"]["gain"])
        assert np.abs(20 * np.log10(np.maximum(np.interp(k, *ev.T), 0.01) / np.maximum(loud[i], 0.01))).max() < (0.6 if "x" in own.get("deck", {}) else 0.15) and len(ev) < 90, len(ev)
        devs, _ = L._moving(s)
        for name in ("l", "m", "h", "hp", "lp"):
            v = c["v"].get(side + name)
            ev = s["blend"]["hp"] if name == "l" else s[dict(m="mid", h="high").get(name, name)]
            if v is None or (v[i] == (0 if name in ("hp", "lp") else 1)).all():
                continue
            if name in "mh":
                assert np.abs(np.interp(k, *np.array(ev).T) + 24 * (1 - v[i])).max() < 0.6
            else:
                want = np.clip(D.hertz(name, v[i]), 10, 22000)
                for e in [ev] if name == "l" else ev[:c["stages"]]:
                    assert np.abs(np.log2(np.interp(k, *np.array(e).T) / want))[(want > 10) & (want < 22000)].max() < (0.35 if "deck" in own else 0.13)
            assert len(ev if name in "lmh" else ev[0]) < 140, (name, len(ev if name in "lmh" else ev[0]))
        assert all(V(d, f"Bands.{q}/ParameterA/Gain/Manual") >= -15 for d in devs if d.tag == "Eq8" for q in range(8))


@pytest.mark.parametrize("own", [dict(take=1), dict(take=6), dict(deck=dict(echo=dict(at=0.8), al=HAND))], ids=["take1", "take6", "moved"])
def test_an_echo_out_is_the_apps_take_and_moves(tmp_path, own):
    F = crate((120, 0), (122, 0))
    x, T, r, ls = written(F, tmp_path, joins=[dict(a=1, b=2, blend="echo", **own)])
    t, j, p, E = list(tracks(ls).values())[0], T["joins"][0], P.place(x, F, 1, 2, T=T), D.echo(x["joins"][0])
    line, zero, c = Tempo([(k, v) for k, _, v in T["tempo"]]), T["tempo"][0][1], D.curves(p)
    start, beat = P._echo_start(p)
    i = np.flatnonzero((c["t"] > start + 0.05) & (c["t"] < p["over"][0] - 0.05))[::20]
    k = np.array([line.beat(v + p["at"] - zero) for v in c["t"][i]])
    at = lambda ev: np.interp(k, *np.array(ev).T)  # noqa: E731
    assert np.abs(at(moves(t, "Echo send", "Gain")) - 2 * c["v"]["echo"][i] * E["wet"]).max() < 0.02 and moves(t, "Echo send", "Gain")[-1][1] == 0
    lows = [b for b in range(8) if V(next(d for d in t.iter("Eq8") if V(d, "UserName", str) == "Echo lows"), f"Bands.{b}/ParameterA/IsOn/Manual", bool)]
    assert np.abs(sum(at(moves(t, "Echo lows", f"Bands.{b}/ParameterA/Gain")) for b in lows) + 24 * (1 - c["v"]["al"][i])).max() < 0.6 and len(lows) == (2 if "deck" in own else 1)
    d = next(t.iter("Delay"))
    assert V(d, "DelayLine_TimeR/Manual") == pytest.approx(beat * E["beats"], abs=1e-4) and V(d, "Feedback/Manual") == pytest.approx(E["feedback"])


# ------------------------------------------------------------------ joins made of the songs' parts

def in_parts(F):
    """(get, by_part) of songs of noise: a part of its own each, which add up to the song."""
    made = {t: (0.03 * np.random.default_rng(t).standard_normal((8, int((f["duration"] + 1) * P.SR)))).astype(np.float32) for t, f in F.items()}
    cut = lambda y, a, b: P._cut(y, int(round(a * P.SR)), int(round(b * P.SR)))  # noqa: E731
    return lambda t, a, b: cut(made[t], a, b).reshape(4, 2, -1).sum(0), lambda t, a, b: cut(made[t], a, b)


def set_of(F, tmp_path, joins, name="Tape", order=None, **k):
    get, by = in_parts(F)
    x = judge(F, order or list(F), joins=joins, **k)
    T = timeline(x, F)
    r = L.write(x, T, F, get, by, tmp_path, name)
    return x, T, r, ET.parse(gzip.open(Path(r["dest"]) / r["als"])).getroot().find("LiveSet")


def sound_at(ls, r, names, beat, secs=0.02):
    """What some tracks' clips play from a beat on, as their files have it (at the song's own speed), all of them together."""
    out = np.zeros((int(secs * P.SR), 2))
    for name in names:
        for c in clips(tracks(ls)[name]):
            if V(c, "CurrentStart") <= beat < V(c, "CurrentEnd"):
                m = np.array([(float(w.get("BeatTime")), float(w.get("SecTime"))) for w in c.find("WarpMarkers")])
                b = beat - V(c, "CurrentStart") + V(c, "Loop/LoopStart")
                i = int(np.clip(np.searchsorted(m[:, 0], b) - 1, 0, len(m) - 2))
                at = m[i, 1] + (b - m[i, 0]) * (m[i + 1, 1] - m[i, 1]) / (m[i + 1, 0] - m[i, 0])
                y = sf.read(Path(r["dest"]) / V(c, "SampleRef/FileRef/RelativePath", str), start=int(round(at * P.SR)), frames=len(out), always_2d=True)[0]
                out[:len(y)] += y * V(c, "SampleVolume")
    return out


KINDS = [("stems", dict(who="one")), ("stems", dict(who="BAAB")), ("stems", dict(who="AABB")), ("stems", dict(deck=dict(voice=HAND, drums=dict(at=0.3)))), ("loop", dict(out=90, into=0)), ("bassline", {}), ("chords", {}), ("quiet", {}), ("drop", {})]


@pytest.mark.parametrize("blend, own", KINDS, ids=[f"{k}{i}" for i, (k, _) in enumerate(KINDS)])
def test_a_join_of_parts_is_there_in_its_parts(tmp_path, blend, own):
    F = ready((120, 0), (124, 0))
    x, T, r, ls = set_of(F, tmp_path, [dict(a=1, b=2, blend=blend, bars=16, **own)])
    j, jt = x["joins"][0], T["joins"][0]
    if j["blend"] != blend:
        pytest.skip(f"these two songs have no {blend}")
    assert j["hand"] and r["plain"] == [] and not (Path(r["dest"]) / "As heard").exists()
    # a group for each song, folded: the song and its four parts, and the bars that go round
    groups = {V(g, "Name/UserName", str): g for g in ls.find("Tracks") if g.tag == "GroupTrack"}
    assert list(groups) == ["1 Song 1", "2 Song 2"] and not any(V(g, "TrackUnfolded", bool) for g in groups.values())
    t, four = tracks(ls), ("Voice", "Music", "Bass", "Drums")
    want = ["1 Song", *(f"1 {v}" for v in four), "2 Song", *(["2 Music, going round"] if j["bridge"] else []), *(f"2 {v}" for v in four), "Interludes", "As heard"]
    assert list(t) == want and all(V(t[f"{n} {v}"], "TrackGroupId", str) == groups[f"{n} Song {n}"].get("Id") for n in (1, 2) for v in ("Song", *four))
    # each beat of a song is there once: whole, or in all of its parts. And the two are the same sound at the same place
    line, q_ = Tempo(tempo_of(ls)[1:]), P.place(x, F, 1, 2, T=T)
    for n, s in enumerate(T["songs"], 1):
        span = lambda v: [(V(c, "CurrentStart"), V(c, "CurrentEnd")) for c in clips(t[f"{n} {v}"])]  # noqa: B023
        there = lambda v, k: sum(a <= k < z for a, z in span(v))  # noqa: B023
        k = np.arange(s["start"]["beat"] + 0.3, s["end"]["beat"] - 0.1, 0.5)
        assert all(there("Song", b) + there(v, b) == 1 for v in four for b in k) and min(np.diff(sum((sorted(span(v)) for v in four), []), axis=1)) > 0
        # (in its parts for no longer than something is done to one of them: apart, they lose what they share)
        t_ = np.array([line.sec(b) for b in k]) + T["tempo"][0][1] - q_["at"]
        G = X.gains(q_, t_)
        done = np.any([G[v][n - 1] < 0.97 for v in X.PARTS], 0) & (k >= jt["start"]["beat"]) & (k < jt["end"]["beat"])
        assert all(there("Voice", b) for b, d in zip(k, done) if d) and 0 < sum(there("Song", b) for b in k) < len(k)
        assert sum(there("Voice", b) for b in k) * 0.5 <= jt["end"]["beat"] - jt["start"]["beat"] + 2
        over = [(a, z) for a, z in span("Voice") if any(abs(z - v) < 0.02 for v, _ in span("Song")) or any(abs(a - v) < 0.02 for _, v in span("Song"))]
        for a, z in over:
            beat = a if any(abs(a - v) < 0.02 for _, v in span("Song")) else z - 1e-6
            c = next(c for c in clips(t[f"{n} Song"]) if min(abs(V(c, "CurrentStart") - beat), abs(V(c, "CurrentEnd") - beat)) < 0.02)
            late = 60 * abs(max(V(c, "CurrentStart"), a) - min(V(c, "CurrentEnd"), z)) / line.at(beat)
            assert late == pytest.approx(L.OVER_S, abs=2e-4)                                          # (there together for as long as Live's fades)
            b = max(V(c, "CurrentStart"), a) + 2e-4
            one, wide = sound_at(ls, r, [f"{n} Song"], b, 0.003), sound_at(ls, r, [f"{n} {v}" for v in four], b - 2 / P.SR * line.at(b) / 60, 0.003 + 4 / P.SR)
            parts_ = min((wide[i:i + len(one)] for i in range(5)), key=lambda y: np.abs(y * (one * y).sum() / (y ** 2).sum() - one).max())      # noqa: B023  (to a sample or two)
            up = (one * parts_).sum() / (one ** 2).sum()                                             # (what stretching them apart takes away and Complex adds)
            assert np.abs(one).max() > 0.01 and np.abs(one * up - parts_).max() < 6e-4 and 0.94 < up < 1.34
        assert {V(c, "WarpMode", int) for v in four for c in clips(t[f"{n} {v}"]) if V(c, "IsWarped", bool)} <= {3, 4}
    # every part goes by its own line, and the drums' filters by theirs
    p, zero = P.place(x, F, 1, 2, T=T), T["tempo"][0][1]
    at = np.linspace(p["over"][0] + 0.03, p["over"][1] - 0.03, 900)
    k, G = np.array([line.beat(v + p["at"] - zero) for v in at]), X.gains(p, at)
    by_hand = isinstance((j["deck"] or {}).get("voice"), list)
    for part, name in zip(X.PARTS, four):
        for q in (0, 1):
            tr = t[f"{q + 1} {name}"]
            ev = moves(tr, "Blend", "Gain")
            off = np.abs(20 * np.log10(np.maximum(np.interp(k, *np.array(ev).T), 0.01) / np.maximum(G[part][q], 0.01)))
            off = off[np.abs(np.gradient(G[part][q], at)) < 5]                        # (what changes on a line does so in a hundredth of a second)
            assert off.max() < (0.7 if by_hand and part == "voice" else 0.3) and len(ev) < 90, (part, q, off.max())
            f = X.filters(p, at, part, bool(q))
            for i, (kind, open_) in enumerate((("highpass", 15), ("lowpass", 21000))):
                if kind not in f or np.allclose(f[kind], open_):
                    continue
                ev = moves(tr, "Filter sweep", f"Bands.{0 if i == 0 or 'highpass' not in f else 2}/ParameterA/Freq")
                hz, shut = np.interp(k, *np.array(ev).T), (f[kind] > 21) if i == 0 else (f[kind] < 19000)
                assert np.median(np.abs(np.log2(hz / f[kind]))[shut]) < 0.1, (part, q, kind)
            up = X.lift(p, at) if part == "drums" else None
            if up is not None:
                assert np.abs(20 * np.log10(np.interp(k, *np.array(moves(tr, "Lift", "Gain")).T)) - up).max() < 0.4 and up.max() > 7


def test_a_song_between_two_joins_of_parts(tmp_path):
    """Too short a middle, and it stays in its parts; a join of whole songs at its other end is on the group, for whatever of it is there."""
    F = ready((120, 0), (120, 0), (120, 0))
    three = lambda out, blend="stems": [dict(a=1, b=2, blend="stems", out=60, into=0, bars=16), dict(a=2, b=3, blend=blend, out=out, into=0, bars=16)]  # noqa: E731
    x, T, r, ls = set_of(F, tmp_path, three(20, "bassline"))
    assert "2 Song" not in tracks(ls) and len(clips(tracks(ls)["2 Voice"])) == 1 and not (Path(r["dest"]) / "Songs" / "02 Song 2.flac").exists()
    x, T, r, ls = set_of(F, tmp_path, three(60), "Long")
    c, = clips(tracks(ls)["2 Song"])
    assert len(clips(tracks(ls)["2 Voice"])) == 2 and V(c, "CurrentStart") > T["joins"][0]["end"]["beat"] - 4 and V(c, "CurrentEnd") < T["joins"][1]["end"]["beat"] - 16
    assert sorted(f.name for f in (Path(r["dest"]) / "Parts").glob("02*")) == sorted(f"02 Song 2 - {v}{k}.flac" for v in ("Voice", "Music", "Bass", "Drums") for k in ("", " 2"))
    x, T, r, ls = set_of(F, tmp_path, [three(60)[0], dict(a=2, b=3, blend="eq", bars=16)], "Mixed")
    g = [g for g in ls.find("Tracks") if g.tag == "GroupTrack"]
    assert [V(v, "Name/UserName", str) for v in g] == ["1 Song 1", "2 Song 2"] and "3 Song 3" in tracks(ls)
    assert moves(g[1], "Blend", "Gain")[-1][1] == 0 and moves(g[1], "Blend EQ", "Bands.0/ParameterA/Gain") and moves(tracks(ls)["2 Song"], "Blend", "Gain") is None
    assert not g[0].find("DeviceChain/DeviceChain/Devices")


def test_parts_that_share_something_are_made_up_for():
    """Four parts stretched one by one: what two of them share no longer adds up in step. As much louder as that takes, on average, less what Live's
    Complex adds itself; nothing where they are not stretched."""
    n = 8 * P.SR
    v = np.random.default_rng(1).standard_normal((3, 2, n)) * 0.05
    clip = lambda mode: dict(start=0.0, end=16.0, mode=mode, markers=[(0.0, 0.0), (8.0, 16.0)], **{"from": 0.0})  # noqa: E731
    apart = np.concatenate([v[0], v[1], v[2], np.zeros((2, n))])
    leaky = np.concatenate([v[0], v[1] + 0.4 * v[0], v[2], np.zeros((2, n))])
    whole = {p: dict(gain=[(0.0, 1.0)]) for p in X.PARTS}
    assert L._shared(apart, [clip("complex")], whole) == pytest.approx(-L.ADDS, abs=0.05) and L._shared(leaky, [clip("repitch")], whole) == 0
    want = 10 * np.log10(((1.4 ** 2) + 2) / (1 + 1.16 + 1))
    assert L._shared(leaky, [clip("complex")], whole) == pytest.approx(want - L.ADDS, abs=0.05)
    gone = dict(whole, voice=dict(gain=[(0.0, 0.0)]))                        # (the one that shares isn't heard: nothing to make up for)
    assert L._shared(leaky, [clip("complex")], gone) == pytest.approx(-L.ADDS, abs=0.05)
