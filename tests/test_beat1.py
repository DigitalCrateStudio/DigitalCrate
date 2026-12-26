"""Beat 1 of a song in Mashup: your correction is an offset (one: beats after its bar lines), never a new set of bars."""
import gzip
import hashlib
import json

import numpy as np
import pytest

from digitalcrate import beat1 as B1
from test_fix_srv import server  # noqa: F401 (a running server)

SR = 44100
BPM, NB = 100.0, 24
BAR = 240.0 / BPM
BEAT = int(BAR / 4 * SR)


def beats_song(stems, tid, one, bpm=BPM, tone=220.0):
    """24 bars on every stem, a click on every beat; beat 1's, `one` beats after the bar lines, is high and the others low. The chord
    changes on beat 1, every bar."""
    import soundfile as sf
    d = stems.DIR / f"t{tid}"
    d.mkdir(parents=True, exist_ok=True)
    bar = 240.0 / bpm
    y, t = np.zeros(int(NB * bar * SR) + SR), np.arange(int(0.05 * SR)) / SR
    for b in range(NB * 4):
        i = int(round(b * bar / 4 * SR))
        y[i:i + len(t)] += 0.8 * np.sin(2 * np.pi * (3000 if b % 4 == one else 700) * t) * np.exp(-60 * t)
    y = y[:int(NB * bar * SR)].astype(np.float32)
    for k in stems.STEMS:
        sf.write(str(d / f"{k}.flac"), np.stack([y, y]).T, SR, format="FLAC", subtype="PCM_16")
    np.save(d / "emb.npy", np.eye(4, 512, tid, dtype=np.float16))
    ch = np.zeros((NB, 12))
    ch[np.arange(NB), np.arange(NB) % 4 * 2] = 1
    meta = dict(track=tid, artist=f"A{tid}", title=f"T{tid}", bpm=bpm, pc=0, scale="major", camelot="8B", bars=[round(b * bar, 4) for b in range(NB + 1)],
                act={k: [0.5 + 0.5 * (b >= 8) for b in range(NB)] for k in stems.STEMS}, chroma=ch.tolist(), chords=["C", "D", "E", "F#"] * (NB // 4), stems=list(stems.STEMS), separated=False,
                onsets=[[round(b * bar / 4, 4), 1.0] for b in range(NB * 4)], level={k: -20.0 for k in stems.STEMS})
    (d / "meta.json").write_text(json.dumps(meta))
    return meta


@pytest.fixture
def lib(stems_scratch, tmp_path, monkeypatch):
    """stems on a scratch library whose one database is both Mashup's and the corrections'."""
    from digitalcrate import config as C, db
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.sqlite")
    monkeypatch.setattr(C, "DB_PATH", tmp_path / "t.sqlite")
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(C, "DATA_DIR", tmp_path)
    monkeypatch.setattr(C, "LIB_ROOT", tmp_path)
    monkeypatch.setattr(stems_scratch, "connect", db.connect)
    stems_scratch.connect().close()
    return stems_scratch


def read(f):
    import soundfile as sf
    y, sr = sf.read(str(f), dtype="float32", always_2d=True)
    assert sr == SR
    return y[:, 0]


def high(y, at, w=0.03):
    """Whether the click at frame `at` is beat 1's."""
    z = y[at:at + int(w * SR)] * np.hanning(int(w * SR))
    f = np.fft.rfftfreq(len(z), 1 / SR)
    s = np.abs(np.fft.rfft(z))
    return s[(f > 2700) & (f < 3300)].sum() > 2 * s[(f > 400) & (f < 1000)].sum()


def counts(y, beat=BEAT):
    """Which of the loop's beats are beat 1."""
    return [i for i in range(int(round(len(y) / beat))) if high(y, i * beat)]


def deal(stems, stem="drums", track=1, slots=None, **kw):
    return stems.pick(stem, dict(bpm=BPM, key=None, slots=slots or {}), n=kw.pop("n", 2), rng=np.random.default_rng(0), track=track, **kw)


# ------------------------------------------------------------------ the offset

@pytest.mark.parametrize("one", [1, 2, 3])
def test_a_correction_is_an_offset_that_counts_at_once(lib, one):
    beats_song(lib, 1, one)
    beats_song(lib, 2, 0)
    f = lib.DIR / "t1" / "meta.json"
    before, was = f.read_bytes(), lib.library()
    assert "one" not in was[1] and lib.library() is was
    got = B1.move(dict(id=1, moved=one))
    assert got == dict(one=one, beat1=dict(moved=one, by="you", sure=True), meter=4)
    now = lib.library()
    assert now[1]["one"] == one and now[1]["bars"] is was[1]["bars"] and now[2] is was[2] and lib.library() is now    # (nothing read again)
    assert B1.move(dict(id=1, moved=0)) == dict(one=0, beat1=dict(moved=0, by="you", sure=True), meter=4)             # (right as it is)
    assert B1.move(dict(id=1, moved=None)) == B1.about(dict(id="1")) == dict(one=0, beat1=dict(moved=0, by="found", sure=None), meter=4)
    assert "one" not in lib.library()[1] and f.read_bytes() == before
    B1.correct(1, beat1=5 * BAR + one * BAR / 4 + 0.03)                                         # (a second, a little off the beat)
    assert lib.library()[1]["one"] == one


def test_what_cant_be_moved_says_so(lib):
    beats_song(lib, 1, 1)
    for bad, say in ((dict(id=1, moved=4), "0 to 3 beats"), (dict(id=1, moved=True), "0 to 3 beats"), (dict(id=1, moved=1.5), "0 to 3 beats"), (dict(moved=1), "should be a song"),
                     (dict(id=9, moved=1), "not read|any more|library")):
        with pytest.raises(ValueError, match=say):
            B1.move(bad)
    with pytest.raises(ValueError, match="neither"):
        B1.about(dict(id=9))
    assert B1.secs() == {}


# ------------------------------------------------------------------ what is picked

@pytest.mark.parametrize("one", [1, 2, 3])
def test_what_is_picked_starts_on_beat_1(lib, one):
    beats_song(lib, 1, one)
    beats_song(lib, 2, 0)
    assert isinstance(deal(lib)["bar0"], int)
    B1.move(dict(id=1, moved=one))
    under = {"o": dict(stem="other", track=2, bar0=8, n=2, k=1)}
    for stem in ("drums", "bass", "vocals"):
        for n in (1, 2, 4, 8, 16):
            for slots in ({}, under):
                p = deal(lib, stem, n=n, slots=slots)
                assert p["bar0"] % 1 == one / 4 and p["bar0"] + n <= NB and p["bars"] == NB
                assert counts(read(lib.render(1, stem, p["bar0"], n, BPM))) == [4 * i for i in range(n)]
    assert deal(lib, "bass", track=2, slots={"o": dict(stem="other", track=1, bar0=8 + one / 4, n=2, k=1)})["bar0"] % 1 == 0
    assert deal(lib, n=NB)["bar0"] == 0                                                         # (as long as the song: no room for it)
    state = dict(bpm=BPM, key=None, slots=dict(under, d=dict(stem="drums", track=1, bar0=8, n=2, k=1)))
    takes = lib.alts(state, "d")
    assert takes[0]["bar0"] == 8 and len(takes) > 2 and all(x["bar0"] % 1 == one / 4 for x in takes[1:])    # (the old place, then the new)
    fits = {x["track"]: x["bar0"] for x in lib.top_fits("bass", dict(bpm=BPM, key=None, slots={}), slot="b", n=2)}
    assert fits[1] % 1 == one / 4 and fits[2] % 1 == 0


def test_a_part_between_two_bars_is_read_from_both_by_share(lib):
    from digitalcrate.mix import keys
    beats_song(lib, 1, 1)
    m = lib.library()[1]
    a, b = keys._chroma(m, 7, 1, 0)[0], keys._chroma(m, 8, 1, 0)[0]
    for f in (0.25, 0.5, 0.75):
        want = (1 - f) * a + f * b
        assert np.allclose(keys._chroma(m, 7 + f, 1, 0)[0], want / np.linalg.norm(want))
        tgt = lib.stem_target(dict(bpm=BPM, key="C", slots={"o": dict(stem="other", track=1, bar0=3, n=1, k=1)}), 1, "b")
        whole = [lib.part_fit(m, x, 1, 0, 1, tgt) for x in (7, 8)]
        assert lib.part_fit(m, 7 + f, 1, 0, 1, tgt) == pytest.approx((1 - f) * whole[0] + f * whole[1])
        x, _, _ = lib.features("drums", m, 7 + f, 1, dict(bpm=BPM, slots={}), lib.library(), {}, None)
        assert x[0] == pytest.approx(0.5 + 0.5 * f)
    # a loop you put between two bars yourself, in a song you haven't corrected, is read as it always was
    assert keys.read_from(m, 7.75) == 7 and keys.read_from(dict(m, one=3), 7.75) == 7.75


def test_a_whole_mix_of_a_corrected_song_can_be_asked_about(lib):
    beats_song(lib, 1, 3)
    beats_song(lib, 2, 0, bpm=104.0)
    B1.move(dict(id=1, moved=3))
    slots = {"d": dict(stem="drums", track=1, bar0=8.75, n=2, k=1), "b": dict(stem="bass", track=1, bar0=4, n=2, k=1), "o": dict(stem="other", track=1, bar0=9.75, n=2, k=2),
             "v": dict(stem="vocals", track=2, bar0=4, n=4, k=0.5)}
    state = dict(bpm=BPM, key="C", slots=slots)
    info = lib.info(state)
    assert 0 <= info["fit"] <= 1 and set(info["slots"]) == set(slots)
    for sid in slots:
        assert lib.alts(state, sid) and lib.pick(slots[sid]["stem"], state, slot=sid, rng=np.random.default_rng(1), n=2)
    assert lib.pitch_options(state, "o", 0, 8)["options"] and lib.log("like", state) == 4
    shot = dict(stem="oneshot", sample="stem:1:other:8.75:2:1:0:0:0", steps=[0], n=1)
    state["slots"]["s"] = shot
    assert lib.pitch_options(state, "s", 0, 4)["chord"] and lib.info(state)


# numbers for songs you haven't corrected, as they were before there was a beat 1 to set (tests/conftest.py's twelve songs)
PINNED = "ffc20be9798fbe99"


def picks(stems):
    out = []
    for k, bar0 in enumerate((0, 4, 6.5, 8.25)):
        state = dict(bpm=100 + k, key=None, slots={s: dict(stem=s, track=t, bar0=bar0, n=4, k=1, off=0) for s, t in (("other", 1 + k), ("bass", 5 + k), ("vocals", 9))})
        info = stems.info(state)
        out.append([info["fit"], info["key"], {s: x["semis"] for s, x in info["slots"].items()}])
        for stem in ("drums", "bass", "other", "vocals"):
            p = stems.pick(stem, state, rng=np.random.default_rng(k), n=(1, 2, 4, 8)[k])
            out.append([p["track"], p["bar0"], p["n"], p["semis"], p["score"], p["why"], p["of"]])
        out += [[x["bar0"], x.get("score")] for s in state["slots"] for x in stems.alts(state, s)]
        out += [[x["track"], x["bar0"], x["fitp"], x["score"]] for x in stems.top_fits("bass", state, slot="x", n=4)]
    return out


def test_songs_you_havent_corrected_are_picked_as_before(twelve_songs):
    from digitalcrate.reco import live
    live.set_setting("voices", "old")                                               # (as before: vocals from any song's stem, sung in or not)
    got = json.dumps(picks(twelve_songs))
    assert hashlib.sha1(got.encode()).hexdigest()[:16] == PINNED, got[:400]


# ------------------------------------------------------------------ what is heard

def live_clips(path):
    from xml.etree import ElementTree as ET
    root = ET.fromstring(gzip.open(path).read())
    return [c for c in root.iter("AudioClip")]


@pytest.mark.parametrize("one", [1, 2, 3])
def test_a_loop_on_beat_1_is_on_it_wherever_it_plays(lib, one, tmp_path, monkeypatch):
    from digitalcrate import ableton, als, config as C
    from digitalcrate.mix import loops, vchop
    beats_song(lib, 1, one)
    before = {s: lib.render(1, s, 8, 2, BPM).read_bytes() for s in ("drums", "vocals")}
    B1.move(dict(id=1, moved=one))
    assert all(lib.render(1, s, 8, 2, BPM).read_bytes() == y for s, y in before.items())        # (a loop on the old lines: as it was)
    at = 8 + one / 4
    plain = read(lib.render(1, "drums", at, 2, BPM))
    whole = read(lib.DIR / "t1" / "drums.flac")
    a = int(at * BAR * SR)
    lags = range(-40, 41)
    assert lags[int(np.argmax([plain[1000:4 * BEAT] @ whole[a + 1000 + i:a + 4 * BEAT + i] for i in lags]))] == 0      # (the song from that very frame)
    assert counts(read(lib.render(1, "drums", 8, 2, BPM))) == [one, 4 + one] and counts(plain) == [0, 4]
    for bpm in (88.0, 118.0):
        assert counts(read(lib.render(1, "drums", at, 2, bpm)), int(60 / bpm * SR)) == [0, 4]
    # pieces from any beat; one from the middle of a bar, as ever
    assert counts(read(lib.render(1, "drums", at, 2, BPM, cut=[[at, 1], [at + 4, 1]]))) == [0, 4]
    assert lib.clean_cut([[at, 1], [3.5, 0.5], [NB - 0.75, 4]], NB) == ((at, 1.0, False, 1.0, 1), (3.5, 0.5, False, 1.0, 1), (NB - 0.75, 0.5, False, 1.0, 1))
    assert lib.clean_cut(lib.parse_cut(lib.cut_key(lib.clean_cut([[at, 1]], NB))), NB) == ((at, 1.0, False, 1.0, 1),)
    # a slicer layer, a chopper's loop, a pad rack's bars
    layer = dict(track=1, bar0=at, n=1, k=1, semis=0)
    skip = dict(stem="skip", **{"from": "drums"}, n=1, res=16, seq=[0] * 16, loops=[layer, dict(layer, bar0=at + 1)])
    loops.skip_loop(skip, BPM, tmp_path / "skip.wav")
    assert counts(read(tmp_path / "skip.wav")) == [0]
    y, bar = vchop._vocal_bars(1, at, 2)
    assert counts(y[0]) == [0, 4] and bar == pytest.approx(BAR) and vchop._song_start(1, at, 2) == pytest.approx(at * BAR)
    rel, s, *_ = ableton.stem_part(1, at, 2)
    assert s == pytest.approx(at * BAR) and counts(read(C.LIB_ROOT / rel)) == [0, 4]
    # the Live set: two tracks of the one song, one on beat 1 and one on the old lines
    try:
        als.template()
    except FileNotFoundError:
        return      # (Live isn't installed, as on GitHub: its empty set is what an export starts from)
    dest = tmp_path / "live"
    monkeypatch.setattr(C, "MASHUPS", dest, raising=False)
    slots = {"d": dict(stem="drums", track=1, bar0=at, n=2, k=1), "v": dict(stem="vocals", track=1, bar0=8, n=2, k=1)}
    res = lib.export("Unit beat", BPM, "C", [dict(label="A", name="A", order=["d", "v"], roles={"d": "drums", "v": "vocals"}, slots=slots)], reveal=False,
                     effects="dry", to=str(dest / "Unit beat"))
    folder = next(p.parent for p in dest.rglob("*.als"))
    parts = {f.name.split(" - ")[0]: f for f in folder.rglob("*.wav")}
    assert counts(read(parts["Drums"])) == [0, 4] and counts(read(parts["Vocals"])) == [one, 4 + one] and res["clips"] == 2
    assert " b9-10 " in parts["Drums"].name and " b9-10 " in parts["Vocals"].name                # (counted from beat 1)
    clips = live_clips(next(folder.rglob("*.als")))
    assert len(clips) == 2 and all(float(c.find("Loop/LoopStart").get("Value")) == 0 and float(c.find("Loop/LoopEnd").get("Value")) == 8 for c in clips)


@pytest.mark.parametrize("one", [1, 2, 3])
def test_a_loop_on_beat_1_warped_to_the_groove_is_still_on_it(lib, one):
    from digitalcrate.mix.groove import make_groove
    beats_song(lib, 1, one)
    make_groove(1)
    f = lib.render(1, "drums", 8 + one / 4, 2, 104.0, groove=[0.0] * 16)
    assert counts(read(f), int(60 / 104 * SR)) == [0, 4] and f != lib.render(1, "drums", 8, 2, 104.0, groove=[0.0] * 16)


def test_a_saved_mix_is_opened_with_its_places_as_they_were(lib):
    beats_song(lib, 1, 1)
    state = dict(bpm=BPM, key=None, slots={"d": dict(stem="drums", track=1, bar0=8, n=2, k=1), "b": dict(stem="bass", track=1, bar0=8.25, n=2, k=1)})
    lib.save_mix("Unit", state)
    B1.move(dict(id=1, moved=1))
    got, = lib.mixes("Unit")
    slots = got["state"]["slots"]
    assert (slots["d"]["bar0"], slots["b"]["bar0"]) == (8, 8.25)


def test_the_groove_of_a_corrected_song_is_left_as_it_is(lib):
    """A mix saves which track leads, not its numbers: turned, it would change mixes already saved."""
    beats_song(lib, 1, 1)
    f = lib.DIR / "t1" / "meta.json"
    prof = [round(0.01 * i, 3) for i in range(16)]
    f.write_text(json.dumps(dict(json.loads(f.read_text()), groove=dict(prof=prof, swing=0.1, conf=0.9, bars=24, lag=0.0, v=2))))
    state = dict(bpm=BPM, key=None, groove="", slots={"d": dict(stem="drums", track=1, bar0=4, n=1, k=1)})
    was = lib.info(state)["groove"]
    B1.move(dict(id=1, moved=1))
    assert lib.info(state)["groove"] == was and was["prof"] == prof


# ------------------------------------------------------------------ the panel's calls

@pytest.mark.parametrize("one", [0, 1, 2, 3])
def test_a_song_mixtape_never_read_is_heard_with_its_clicks(lib, one):
    from digitalcrate import config as C
    beats_song(lib, 1, one)
    got = B1.listen(dict(id=1, moved=one))
    y = read(C.LIB_ROOT / got["url"])
    assert 11 < got["secs"] < 16 and len(y) == pytest.approx(got["secs"] * SR, abs=2) and np.abs(y).max() < 0.9
    ones = [t for t, c in got["beats"] if c == 1]
    assert np.allclose(np.diff(ones), BAR, atol=0.002) and [c for _, c in got["beats"]][:5] in ([2, 3, 4, 1, 2], [1, 2, 3, 4, 1], [4, 1, 2, 3, 4], [3, 4, 1, 2, 3])
    start = None
    for t, c in got["beats"]:                                                                   # (the song's own high click under ours, on beat 1 alone)
        z = y[int(t * SR):int((t + 0.03) * SR)] * np.hanning(int((t + 0.03) * SR) - int(t * SR))
        s, f = np.abs(np.fft.rfft(z)), np.fft.rfftfreq(len(z), 1 / SR)
        assert (s[(f > 2900) & (f < 3150)].sum() > s[(f > 600) & (f < 800)].sum()) == (c == 1)
        start = t if start is None else start
    assert start == pytest.approx(0.12, abs=0.002)
    assert B1.listen(dict(id=1, moved=one)) == got and B1.listen(dict(id=1, moved=(one + 1) % 4))["url"] != got["url"]
    (lib.DIR / "t1" / "bass.flac").unlink()
    with pytest.raises(ValueError, match="can't be found"):
        B1.listen(dict(id=1, moved=(one + 2) % 4))


def test_the_calls_over_http_old_addresses_too(lib, server):  # noqa: F811
    beats_song(lib, 1, 2)
    ask = lambda how, path, body=None: (lambda r: (r[0], json.loads(r[2])))(server(how, path, body))
    listed = lambda: {s["track"]: (s["one"], s["beat1"]) for s in ask("POST", "/api/stems/library", {})[1]["songs"]}
    none = dict(moved=0, by="found", sure=None)
    assert listed() == {1: (0, none)} and ask("GET", "/api/song/beat1?id=1") == (200, dict(one=0, beat1=none, meter=4))
    yours = dict(moved=2, by="you", sure=True)
    assert ask("POST", "/api/song/beat1", dict(id=1, moved=2)) == (200, dict(one=2, beat1=yours, meter=4)) and listed() == {1: (2, yours)}
    code, part = ask("POST", "/api/stems/pick", dict(stem="drums", track=1, n=2, state=dict(bpm=BPM, key=None, slots={})))
    assert code == 200 and part["part"]["bar0"] % 1 == 0.5
    a, b = (ask("POST", p, dict(id=1, moved=2)) for p in ("/api/song/beat1/listen", "/api/mixtape/beat1/listen"))
    assert a == b and a[0] == 200 and a[1]["url"].endswith(".wav")
    assert ask("POST", "/api/mixtape/beat1", dict(id=1, moved=3)) == (200, dict(one=3, beat1=dict(yours, moved=3))) and listed()[1][0] == 3
    assert ask("POST", "/api/song/beat1", dict(id=1, moved=7))[0] == 400 and ask("GET", "/api/song/nothing")[0] == 404
