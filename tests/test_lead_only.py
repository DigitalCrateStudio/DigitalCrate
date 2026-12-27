"""Lead only: a Vocals track plays its song's clean vocals (the lead alone, its reverb off: mix/vclean.py) in place of its stem. Here a
made-up voice and a made-up "clean" one; no models. Without the field everything is as it was before there was one."""
import hashlib
import os
import time
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from conftest import SR
from test_fix_srv import server  # noqa: F401  (the app's own handler on a free port)
from test_kind_pins import _stem_part, BPM, lib, pin  # noqa: F401  (lib: two prepared songs at 100 bpm)

BAR = int(round(240 / BPM * SR))
KW = dict(track=1, stem="vocals", bar0=4, n=2, bpm=BPM)


def _tone(hz, gain, bars=24):
    t = np.arange(bars * BAR) / SR
    y = gain * np.sin(2 * np.pi * hz * t) * (0.6 + 0.4 * np.sin(2 * np.pi * t / 2.4 * 4))
    return np.stack([y, y]).astype(np.float32)


@pytest.fixture
def voice(lib, monkeypatch):  # noqa: F811
    """Song 1's voice: a lead (330 Hz) and a backing voice (495 Hz) in every bar. clean(y): its clean vocals are there."""
    stems, _ = lib
    d = stems.DIR / "t1"
    lead = _tone(330, 0.2)
    lead[:, 12 * BAR:16 * BAR] *= 0.001                       # (bars 12 to 15: only the backing voice sings)
    sf.write(str(d / "vocals.flac"), (lead + _tone(495, 0.15)).T, SR, format="FLAC", subtype="PCM_16")
    os.utime(d / "vocals.flac", (1_700_000_000,) * 2)
    for known in (stems._VC_BUSY, stems._VC_FAILED):
        known.clear()
    began = []
    monkeypatch.setattr(stems, "_vclean_go", lambda: began.append(1))

    def clean(y=lead):
        sf.write(str(stems.vclean_file(1)), y.T, SR, format="FLAC", subtype="PCM_16")
    stems.clean, stems.began = clean, began
    yield stems
    for known in (stems._VC_BUSY, stems._VC_FAILED):
        known.clear()


def play(stems, **kw):
    q = dict(KW, **kw)
    where = [q.pop(k) for k in ("track", "stem", "bar0", "n", "bpm")]
    return stems.render(*where, **q)


def sound(f):
    return sf.read(str(f), dtype="float32", always_2d=True)[0].T


def at(y, hz):
    """How much of hz is in y (its amplitude)."""
    t = np.arange(y.shape[1]) / SR
    return 2 * abs(np.mean(y[0] * np.exp(-2j * np.pi * hz * t)))


def rms(y):
    return float(np.sqrt(np.mean(y ** 2)))


# ---------------------------------------------------------------- without it: as before (recorded before the field was there)

def test_a_part_without_it_is_named_and_signed_as_before(voice):
    from digitalcrate.mix import strip as S
    for kw, name in ((dict(), "477d2916a5ac3397.wav"), (dict(semis=2, cond=1), "e90c4f10f9d5464b.wav"), (dict(cut=[[4, 1], [9, .5, True]], xf=30), "e23bca73301dc4e5.wav"),
                     (dict(pr=[[0, 8, 2]], tenv=40, back=True, fade=(1, 0)), "67f7a6e12e7097ba-b-t40-f1-0.wav")):
        pin(play(voice, **kw).name, name)                                                         # pin of current behavior
    pin(hashlib.sha1(S.part_sig(_stem_part(stem="vocals", cond=1, tune=dict(amt=1))).encode()).hexdigest()[:12], "44d02a8d1146")   # pin of current behavior
    pin(voice.shot_source("stem:1:vocals:4:2:1:0:0:0", "C", BPM).name, "477d2916a5ac3397.wav")                    # pin of current behavior


# ---------------------------------------------------------------- the lead

def test_it_plays_the_lead_alone_in_time_and_as_loud(voice):
    voice.clean()
    a, b = sound(play(voice)), sound(play(voice, lead=True))
    assert a.shape == b.shape and at(a, 495) > 0.03 and at(b, 495) < 0.001 < at(b, 330)
    assert abs(20 * np.log10(rms(a) / rms(b))) < 1.5
    env = lambda y: np.convolve(np.abs(y[0]), np.ones(2205) / 2205, "same")   # noqa: E731
    want = env(_tone(330, 0.2)[:, 4 * BAR:6 * BAR])
    assert np.corrcoef(env(b), want)[0, 1] > 0.99                 # (the same bars, sample for sample in time)


@pytest.mark.parametrize("kw", [dict(cond=1), dict(cut=[[4, 1], [9, .5, True]], xf=30), dict(pr=[[0, 8, 2]]), dict(back=True), dict(tenv=60),
                                dict(fade=(1, 1)), dict(semis=2), dict(bpm=90), dict(k=2), dict(bar0=4.5), dict(legacy=True, k=1.25)])
def test_everything_else_about_the_part_is_done_to_the_lead(voice, kw):
    voice.clean()
    a, b = play(voice, **kw), play(voice, lead=True, **kw)
    assert a != b and sound(a).shape == sound(b).shape and b != play(voice, lead=True)
    shift = 2 ** (kw.get("semis", 0) / 12)
    assert at(sound(b), 495 * shift) < 0.12 * at(sound(a), 495 * shift) and rms(sound(b)) > 0.05


def test_tune_and_the_groove_take_the_lead_too(voice, monkeypatch):
    from digitalcrate.mix import render as R
    monkeypatch.setattr(R, "contour", lambda track, stem="vocals": (0.01, np.zeros(10)))
    monkeypatch.setattr(R, "_tuned", lambda y, *a, **k: y)
    monkeypatch.setattr(R, "song_map", lambda m, bar0, ns, L, k: (np.linspace(9.6, 14.4, L + 1), [True] * (L + 1)))
    monkeypatch.setattr(R, "_warped", lambda y, *a: y)
    voice.clean()
    for kw in (dict(tune=dict(amt=1, spd=0, key="C")), dict(groove=[0.0, 0.2] * 8)):
        a, b = play(voice, **kw), play(voice, lead=True, **kw)
        assert a != b and at(sound(a), 495) > 0.03 and at(sound(b), 495) < 0.001


def test_tune_follows_the_leads_own_pitch(voice, monkeypatch):
    """The full voice's pitch is the backing voice's here (as a stand-in tracker hears it); with lead on, the lead's own is tracked once, beside its
    file, and has nothing where the lead is silent. Until it is there the lead plays untuned."""
    from digitalcrate import retune, serve
    from digitalcrate.mix import render as R
    tracked, used = [], []

    def track(m, sr=SR // 2, hop=256):
        heard = [at(np.stack([np.repeat(m[:sr * 4], 2)] * 2), hz) for hz in (330, 495)]
        tracked.append(495 if heard[1] > 0.01 else 330)
        return hop / sr, np.full(len(m) // hop + 1, tracked[-1], np.float32)
    monkeypatch.setattr(retune, "fast_track", track)
    monkeypatch.setattr(R, "_tuned", lambda y, tune, src_at, shift_at, hop, f0: used.append(int(f0[int(4 * 2.4 / hop) + 5])) or y)
    ask = lambda **kw: serve.stem_loop(dict(KW, tune=dict(amt=1, spd=0, key="C"), **kw))   # noqa: E731

    def wait():
        for _ in range(200):
            if not R._CONTOUR_BUSY:
                return
            time.sleep(0.02)
        raise AssertionError("never tracked")
    f, _, more = ask(lead=True)
    assert more == dict(lead_pending=True, tune_pending=True)                # (the voice as it is, by its own pitch)
    wait()
    assert tracked == [495] and ask()[2] == {}
    before = {p.name: p.read_bytes() for p in (voice.DIR / "t1").glob("*f0v*")}
    voice.clean()
    g, _, more = ask(lead=True)
    assert g == play(voice, lead=True) and more == dict(tune_pending=True)
    wait()
    h, _, more = ask(lead=True)
    assert h not in (f, g) and more == {} and tracked == [495, 330] and used == [495, 330]
    assert sorted(before) == ["vocals-f0v1.npy"] and before["vocals-f0v1.npy"] == (voice.DIR / "t1" / "vocals-f0v1.npy").read_bytes()
    hop, f0 = voice.contour(1, "vocals-clean2")
    sec = lambda b: int(b * 2.4 / hop)                                       # noqa: E731
    assert (f0[sec(0) + 9:sec(11.9)] == 330).all() and not f0[sec(12.1):sec(15.9)].any() and tracked == [495, 330]
    assert (voice.contour(1)[1] == 495).all()                                # (the full voice's: as ever, all through)


def test_a_word_is_not_blown_up_to_a_line_and_nothing_is_said_to_be_nothing(voice):
    voice.clean()
    b = sound(play(voice, bar0=12, lead=True))
    assert voice.lead_quiet(1, 12, 2) and not voice.lead_quiet(1, 4, 2) and rms(b) < 0.1 * rms(sound(play(voice, bar0=12)))
    assert voice.lead_quiet(1, 0, 4, cut=[[12, 1], [13, 1, True]]) and not voice.lead_quiet(1, 0, 4, cut=[[12, 1], [4, 1]])
    y = _tone(330, 0.2)
    y[:, 4 * BAR + BAR // 8:6 * BAR] = 0                            # (a word in two bars)
    voice.clean(y)
    os.utime(voice.vclean_file(1), (1_800_000_000,) * 2)
    for f in voice.core.CACHE.glob("*.wav"):
        f.unlink()
    a, b = sound(play(voice)), sound(play(voice, lead=True))
    k = BAR // 8
    assert 20 * np.log10(rms(b[:, :k]) / rms(a[:, :k])) < 6.1


def test_it_is_asked_for_and_the_voice_plays_as_it_is_until_it_is_there(voice):
    from digitalcrate import serve
    ask = lambda **kw: serve.stem_loop(dict(KW, **kw))              # noqa: E731
    plain, _, more = ask()
    assert more == {} and not voice.began
    f, _, more = ask(lead=True)
    assert f == plain and more == dict(lead_pending=True) and voice.began == [1] and voice.vclean_pending([dict(track=1)])
    voice.clean()
    g, _, more = ask(lead=True)
    assert g != plain and more == {} and at(sound(g), 495) < 0.001  # (nothing was kept under the lead's name before)
    assert ask(lead=True, bar0=12)[2] == dict(lead_quiet=True)
    assert ask()[0] == plain


def test_a_song_whose_lead_cannot_be_made_says_so(voice):
    from digitalcrate import serve
    voice._VC_FAILED.add(1)
    f, _, more = serve.stem_loop(dict(KW, lead=True))
    assert f == play(voice) and more == dict(lead_failed=True) and not voice.began
    voice._VC_FAILED.clear()
    voice.clean(_tone(330, 0.2, bars=20))                           # (one that isn't as long as its stem is not in time with it)
    f, _, more = serve.stem_loop(dict(KW, lead=True))
    assert f == play(voice) and more == dict(lead_failed=True)


def test_only_a_vocals_track_has_one(voice):
    from digitalcrate import serve
    voice.clean()
    for stem in ("other", "bass", "drums"):
        assert play(voice, stem=stem, lead=True) == play(voice, stem=stem)
        assert serve.stem_loop(dict(KW, stem=stem, lead=True))[2] == {} and not voice.began
    assert play(voice, track=2, lead=True) == play(voice, track=2)  # (nor a song without one)


def test_the_page_is_told(voice, server, tmp_path, monkeypatch):  # noqa: F811
    """What render, shadow and peaks answer over the wire: nothing new to a request without lead."""
    import json
    from digitalcrate.mix import breath
    monkeypatch.setattr(voice.C, "LIB_ROOT", tmp_path)
    monkeypatch.setattr(breath, "shadow", lambda y, sr: y)

    def ask(what, **kw):
        code, _, body = server("POST", f"/api/stems/{what}", dict(KW, **kw))
        assert code == 200, body
        return json.loads(body)
    plain = {w: ask(w) for w in ("render", "shadow", "peaks")}
    assert set(plain["render"]) == {"url", "sub", "whole"} and set(plain["shadow"]) == {"url"}
    for w in ("render", "shadow"):
        assert ask(w, lead=True) == dict(plain[w], lead_pending=True)
    assert ask("peaks", lead=True) == dict(pending=True)
    assert ask("cleaned", loops=[dict(track=1)])["pending"] is True
    voice.clean()
    assert ask("cleaned", loops=[dict(track=1)])["pending"] is False
    for w in ("render", "shadow", "peaks"):
        got = ask(w, lead=True)
        assert set(got) == set(plain[w]) and got["url"] != plain[w]["url"] and ask(w) == plain[w]
    assert ask("render", lead=True, bar0=12)["lead_quiet"] is True


# ---------------------------------------------------------------- the same everywhere

def test_the_strip_hears_a_change_of_it_as_a_change_of_source(voice):
    from digitalcrate.mix import strip as S
    a, b = _stem_part(stem="vocals"), _stem_part(stem="vocals", lead=True)
    assert not S.same_audio(a, b) and S.same_audio(b, dict(b, db=-9)) and S.same_audio(a, dict(a, lead=False))
    assert S.part_sig(a) == S.part_sig(dict(a, lead=False)) != S.part_sig(b)
    for other in (dict(stem="other"), dict(bounce="Loops/x.wav")):  # (there it does nothing)
        assert S.same_audio(dict(a, **other), dict(b, **other)) and S.part_sig(dict(a, **other)) == S.part_sig(dict(b, **other))


def test_a_one_shot_made_of_it_keeps_it(voice):
    voice.clean()
    name = "stem:1:vocals:4:2:1:0:0:0"
    assert voice.shot_source(name + ":::1", "C", BPM) == play(voice, lead=True)
    assert voice.shot_source(name, "C", BPM) == voice.shot_source(name + "::", "C", BPM) == play(voice)


def test_its_picture_is_the_leads(voice):
    before = voice.peaks(1, "vocals")["path"].read_bytes()
    with pytest.raises(ValueError):
        voice.peaks(1, "vocals", lead=True)
    voice.clean()
    p = voice.peaks(1, "vocals", lead=True)
    got = np.frombuffer(p["path"].read_bytes(), np.uint8)
    assert p["n"] == len(got) == len(before) and got[:p["rate"] * 28].max() > 200 and got[p["rate"] * 30:p["rate"] * 38].max() < 5
    assert voice.peaks(1, "vocals")["path"].read_bytes() == before


def test_the_live_set_plays_it_and_says_where_it_has_none_yet(voice, tmp_path, monkeypatch):
    from digitalcrate import als
    try:
        als.template()
    except FileNotFoundError:
        pytest.skip("needs Ableton Live installed (its empty set is the starting point)")
    monkeypatch.setattr(voice.C, "ABLETON_SAMPLES", tmp_path / "ableton")
    monkeypatch.setattr(voice.C, "MASHUPS_DIR", tmp_path / "ableton" / "Mashups")
    sec = lambda **kw: dict(slots=dict(v=_stem_part(stem="vocals", artist="A1", title="T1", **kw)), order=["v"])  # noqa: E731
    got = {}
    for name, there, kw in (("as it is", False, {}), ("to come", False, dict(lead=True)), ("lead", True, dict(lead=True))):
        if there:
            voice.clean()
        r = voice.export(name, BPM, "C", [sec(**kw)], reveal=False, effects="dry")
        got[name] = r, *Path(r["dest"]).rglob("*.wav")
    assert "lead" not in got["as it is"][0] and "A1" in got["to come"][0]["lead"]["note"] and "lead" not in got["lead"][0]
    assert got["to come"][1].name == got["as it is"][1].name and " lead " in got["lead"][1].name
    assert at(sound(got["lead"][1]), 495) < 0.001 < 0.03 < at(sound(got["to come"][1]), 495)
