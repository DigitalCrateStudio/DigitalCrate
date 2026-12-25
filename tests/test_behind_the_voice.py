"""Right behind the voice: where a voice stops (mix/voice.py) and the idea made of it (the behind move in static/mx-ideas.js)."""
import json

import numpy as np
import pytest

from digitalcrate.mix import voice as G
from test_stepgen import JSC, STATIC, js as run

js_only = pytest.mark.skipif(not JSC.exists(), reason="needs JavaScriptCore's jsc")
SR, BPM = 44100, 120.0      # (a beat is half a second)


def sung(spans, secs=8.0, room=0.0, breath=(), hz=220.0):
    """Notes sung over spans (s), a room ringing after each (room: seconds to -60 dB), quiet breaths."""
    t = np.arange(int(secs * SR)) / SR
    y = np.zeros(len(t))
    for a, b in spans:
        s = (t - a) % secs
        env = np.where(s < b - a, np.minimum(1, s / 0.02), 10 ** (-3 * (s - (b - a)) / room) * 0.35 if room else 0)
        y += 0.2 * env * sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, 7))
    noise = np.random.default_rng(1).normal(0, 1, len(t))
    for a, b in breath:
        y += 0.004 * noise * ((t >= a) & (t < b))
    return np.stack([y, y]).astype(np.float32)


# ------------------------------------------------------------------ what is left open

def test_a_phrase_ends_where_the_singing_does_and_not_the_room():
    for room in (0.0, 1.0, 2.5):
        g = G.read(sung([(0.5, 1.2), (1.4, 2.0), (4.0, 5.5)], room=room), SR, BPM)
        assert g["beats"] == 16 and len(g["phrases"]) == 2, room
        assert np.allclose(g["phrases"], [[1, 4], [8, 11]], atol=0.35), (room, g["phrases"])              # (a sixth of a second late at most)


def test_a_breath_is_not_singing_and_a_short_one_ends_no_phrase():
    g = G.read(sung([(0.5, 2.0), (4.0, 5.5)], breath=[(3.2, 3.8)]), SR, BPM)
    assert np.allclose(g["phrases"], [[1, 4], [8, 11]], atol=0.2)
    g = G.read(sung([(0.5, 2.0), (2.25, 3.5)]), SR, BPM)
    assert len(g["phrases"]) == 1


def test_a_phrase_over_the_loops_end_is_one():
    g = G.read(np.roll(sung([(2.0, 4.0)]), int(5 * SR), axis=1), SR, BPM)
    (a, b), = g["phrases"]
    assert a == pytest.approx(14, abs=0.2) and b == pytest.approx(18, abs=0.2)


def test_silence_and_one_word_in_a_long_loop():
    g = G.read(sung([(3.0, 3.5)], secs=16.0), SR, BPM)
    (a, b), = g["phrases"]
    assert g["beats"] == 32 and a == pytest.approx(6, abs=0.2) and b == pytest.approx(7, abs=0.2) and -30 < g["loud"] < 0
    assert G.read(np.zeros((2, SR * 8), np.float32), SR, BPM)["phrases"] == []


def test_it_is_kept_beside_its_render(tmp_path, monkeypatch):
    import soundfile as sf
    f = tmp_path / "loop.wav"
    sf.write(f, sung([(0.5, 2.0)]).T, SR)
    a = G.phrases(f, BPM)
    monkeypatch.setattr(G, "read", lambda *a, **k: pytest.fail("read again"))
    assert G.phrases(f, BPM) == a


# ------------------------------------------------------------------ the idea

VOICE = dict(beats=16, phrases=[[0, 5.5], [8, 13]], loud=-20)
HIT = dict(sample="x.wav", stem="oneshot", dur=0.4, n=4, steps=[4, 20], db=-3, shotSwing=0.1)


def behind(tmp_path, *asks):
    """The idea of each ask [part, options], or why there is none."""
    return run(tmp_path, f"const window=globalThis;load({str(STATIC / 'mx-ideas.js')!r});const {{IDEAS}}=window.MASHUP.ideas();Math.random=()=>{{throw Error('unseeded')}};"
               f"const J={json.dumps(asks)},was=JSON.stringify(J),r=J.map(([p,o])=>{{const r=IDEAS.ideas(p,o),i=r.ideas.find(i=>i.move==='behind');return i||r.short.behind||'not among the three'}});"
               "if(JSON.stringify(J)!==was)throw Error('changed');print(JSON.stringify(r))")


def opts(seed=1, **k):
    return dict(dict(seed=seed, bpm=100, rings=0.3, loud=-14, voices=[VOICE]), **k)


def over(part, voices, long):
    bad = 0
    for s in part["steps"]:
        for x in np.arange(s, s + max(1, long * part.get("gate", {}).get(str(s), 1)), 0.1):
            bad += any((x - a * 4) % (v["beats"] * 4) < (b - a) * 4 - 1e-6 for v in voices for a, b in v["phrases"])
    return bad


OTHER = dict(beats=32, phrases=[[14, 15.5], [22, 23]], loud=-22)


@js_only
@pytest.mark.parametrize("voices", [[VOICE], [VOICE, OTHER]])
@pytest.mark.parametrize("rings", [0.1, 0.4, 0.9, 1.5])
def test_it_answers_in_the_pauses_of_every_voice_and_never_over_one(tmp_path, rings, voices):
    got = [i for i in behind(tmp_path, *[[HIT, opts(s, rings=rings, voices=voices)] for s in range(1, 25)]) if isinstance(i, dict)]
    assert len(got) > 10
    for i in got:
        assert not over(i["part"], voices, rings * 100 / 15), i["say"]
        assert all(s % 2 == 0 for s in i["part"]["steps"]) and i["differs"] >= 0.4 and i["name"] == "Right behind the voice"
        assert {k: v for k, v in i["part"].items() if k not in ("steps", "vel", "gate", "n")} == {k: v for k, v in HIT.items() if k not in ("steps", "n")}
        n = i["part"]["n"] // 4
        assert len({(s // 64, s % 64 > 40) for s in i["part"]["steps"]}) < 2 * n              # (a pause is left alone somewhere)


@js_only
def test_a_short_sound_answers_on_the_beat_and_a_drum_never(tmp_path):
    got = [i for i in behind(tmp_path, *[[HIT, opts(s, rings=0.12)] for s in range(1, 25)]) if isinstance(i, dict)]
    assert got and all(s % 4 == 0 for i in got for s in i["part"]["steps"])
    assert set(behind(tmp_path, *[[dict(HIT, cat="Percussion"), opts(s, rings=0.4)] for s in range(1, 5)])) == {"a drum does not answer a voice"}


@js_only
def test_it_is_a_little_under_the_voice(tmp_path):
    level = lambda **k: [max(i["part"].get("vel", {}).get(str(s), 1) for s in i["part"]["steps"]) for i in behind(tmp_path, *[[HIT, opts(s, **k)] for s in range(1, 9)]) if isinstance(i, dict)]
    assert set(level(loud=-14)) == {round(10 ** (-9 / 20), 2)} and set(level(loud=-23)) == {1} and set(level(loud=-40)) == {1} and set(level(loud=0)) == {0.35} and set(level(loud=None)) == {0.75}


@js_only
def test_what_you_set_stays_and_when_it_cant_it_says_why(tmp_path):
    part = dict(HIT, rseed=1, steps=[4, 20, 40], handVel={"4": 1})
    for i in behind(tmp_path, *[[part, opts(s, pins=[26])] for s in range(1, 9)]):
        assert not isinstance(i, dict) or 4 in i["part"]["steps"] and 26 not in i["part"]["steps"] and i["part"]["handVel"]["4"] == 1
    asks = [(HIT, dict(voices=[]), "no voice"), (HIT, dict(voices=[dict(VOICE, phrases=[[0, 7], [8, 15.5]])]), "never stops"), (dict(HIT, hold=True), {}, "held sound"), (dict(HIT, stem="pad"), {}, "a pad"),
            (HIT, dict(voices=[dict(VOICE, beats=12, phrases=[[0, 5]])]), "another length"), (dict(HIT, n=2, pr=[[0, 8, 3]], steps=[4]), {}, "another length"), (HIT, dict(rings=9), "nowhere free"), (dict(HIT, every=3), {}, "waits its turn")]
    for r, (*_, word) in zip(behind(tmp_path, *[[p, opts(**o)] for p, o, _ in asks]), asks):
        assert isinstance(r, str) and word in r, (word, r)
