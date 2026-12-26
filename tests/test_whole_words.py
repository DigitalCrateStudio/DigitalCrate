"""A Vocal Chopper of whole words (p.words): each sung through from its start, early by its lead, with an effect a word, notes chosen against the other tracks and
strengths of its own (mix/words.py, mix/vchop.py, static/slicetune.js, static/stepgen.js). What a chopper without it does is pinned in test_chopper_pins.py."""
import json
import random

import numpy as np
import pytest

from conftest import SR
from digitalcrate.mix import slicetune as T
from digitalcrate.mix import vchop as V
from digitalcrate.mix import words as W
from digitalcrate.mix.strip import _skip_sig
from test_slicer_variations import needs_jsc, run_js
from test_stepgen import js as run_stepgen
from test_vocal_chopper_server import BPM, chop_cases, sung_loop, vc  # noqa: F401  (vc: two sung loops)

STEP = 60 / BPM / 4      # s


def word(lead, long=0.4, hz=220.0, amp=0.3):
    """A sung word: an s for lead seconds, then its vowel."""
    t = np.arange(int((lead + long) * SR)) / SR
    s = np.random.default_rng(2).normal(0, 1, len(t))
    s = np.diff(np.r_[0, s]) * 0.02 * (t < lead)
    v = np.clip((t - lead) / 0.004, 0, 1) * np.minimum(1, np.maximum(0, (lead + long - t) / 0.03))
    y = s + amp * v * sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, 9)) / 2
    return np.stack([y, y]).astype(np.float32)


# ------------------------------------------------------------------ how a word is played

def test_a_word_is_felt_where_its_vowel_is():
    for lead in (0.0, 0.03, 0.07, 0.12, 0.18):
        got, level = W.word_feel(word(lead))
        assert got == pytest.approx(lead, abs=0.013), lead
    assert W.word_feel(np.zeros((2, 5000), np.float32)) == (0.0, 0.0) and W.word_feel(np.zeros((2, 0), np.float32)) == (0.0, 0.0)
    assert W.word_feel(word(0.05, amp=0.15))[1] < 0.6 * W.word_feel(word(0.05))[1]


def test_words_are_evened_and_a_strength_is_a_gain():
    assert W.word_gain(0.1, [0.1, 0.2, 0.2]) == 2 and W.word_gain(0.2, [0.1, 0.2, 0.4]) == 1 and W.word_gain(0.9, [0.1, 0.1, 0.9]) == 0.5 and W.word_gain(0, [0, 0]) == 1
    assert W.word_vel(None) == 1 and W.word_vel(80) == pytest.approx(0.8) and W.word_vel(80, 0) == 1 and W.word_vel(80, 100) == pytest.approx(0.6) and W.word_vel(1, 100) == 0.15


@needs_jsc
def test_the_page_and_the_server_play_words_alike(tmp_path):
    rnd = random.Random(8)
    cases = [dict(C, words=1) for C in chop_cases(60, rnd)]
    ys = [word(x, hz=h)[0] for x, h in ((0.0, 200), (0.05, 330), (0.11, 150), (0.17, 440))]
    out = json.loads(run_js(tmp_path, """print(JSON.stringify({
      passes:D.cases.map(C=>[0,1,2].map(k=>{const r=S.chopPass(C,k),n=S.chopPass(C,k+1);return [r.seq,r.fx,r.st,S.chopRuns(r.seq,r.fx,r.st),S.wordHits(S.chopRuns(r.seq,r.fx,r.st),S.chopRuns(n.seq,n.fx,n.st)[0]||null,C.seq.length,j=>j/100)]})),
      feel:D.ys.map(y=>S.wordFeel([Float32Array.from(y)],44100)),gain:D.gains.map(([a,b])=>S.wordGain(a,b)),vel:D.vels.map(([a,b])=>S.wordVel(a,b)),k:[S.WORD_CUT,S.WORD_END,S.WORD_LEAD]}))""",
                            cases=cases, ys=[y.tolist() for y in ys], gains=[[0.1, [0.1, 0.3, 0.2]], [0.5, [0.2, 0.2]], [0, []]], vels=[[60, 50], [None, 50], [127, 100], [90, 0]]))
    for C, got in zip(cases, out["passes"]):
        for k, (seq, fx, st, runs, hits) in enumerate(got):
            r, n = V.chop_pass(C, k), V.chop_pass(C, k + 1)
            mine = V.chop_runs(r["seq"], r["fx"], r["st"])
            assert (r["seq"], r["fx"], r["st"], mine) == (seq, fx, st, runs), C
            assert W.word_hits(mine, next(iter(V.chop_runs(n["seq"], n["fx"], n["st"])), None), len(seq), lambda j: j / 100) == hits
    for y, f in zip(ys, out["feel"]):
        a, b = W.word_feel(y)
        assert a == pytest.approx(f["lead"], abs=1e-9) and b == pytest.approx(f["level"], rel=1e-6)
    assert out["gain"] == [W.word_gain(0.1, [0.1, 0.3, 0.2]), W.word_gain(0.5, [0.2, 0.2]), 1] and out["vel"] == pytest.approx([W.word_vel(60), 1, W.word_vel(127, 100), 1])
    assert out["k"] == [W.WORD_CUT, W.WORD_END, W.WORD_LEAD]


def test_an_effect_is_drawn_once_a_word_and_a_repeat_says_it_whole():
    C = dict(seq=[0, 0, 0, 0, 1, 1, -1, -1, -1, 2, 2, 2, 2, -1, -1, -1], count=3, words=1, cond=T.skip_conds([{"fx": "reverse", "fw": 0.5}] * 16, 16), seed=3)
    seen = set()
    for k in range(40):
        r = V.chop_pass(C, k)
        runs = V.chop_runs(r["seq"], r["fx"], r["st"])
        assert [x[:3] for x in runs] == [[0, 4, 0], [4, 2, 1], [9, 4, 2]]
        seen |= {bool(x[3]) for x in runs}
    assert seen == {True, False}
    old = [V.chop_runs(r["seq"], r["fx"]) for r in (V.chop_pass(dict(C, words=0), k) for k in range(40))]
    assert max(map(len, old)) > 6                                                 # (without words a held step draws its own: the word starts over)
    r = V.chop_pass(dict(C, cond=T.skip_conds([{"fx": "repeat", "fw": 1}] * 16, 16)), 0)
    assert V.chop_runs(r["seq"], r["fx"], r["st"]) == [[0, 4, 0, None], [4, 2, 1, None], [6, 2, 1, None], [9, 4, 2, None], [13, 3, 2, None]]


def test_drift_and_vary_move_a_word_and_not_a_step_of_it():
    C = dict(seq=[0, 0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 3, 0, 0, 0, 0], count=4, words=1, drift=50, vary=80, seed=11)
    other = 0
    for k in range(30):
        r = V.chop_pass(C, k)
        for a, b in ((0, 3), (3, 6), (6, 9), (9, 12), (12, 16)):
            assert len(set(r["seq"][a:b])) == 1
        other += r["seq"] != C["seq"]
    assert other > 20


# ------------------------------------------------------------------ its material

def test_a_material_of_words_proposes_whole_ones_and_the_waveform_is_the_same(vc):  # noqa: F811
    _, part, _, _ = vc
    a, b = V.material(part["loops"], 1, 16, BPM), V.material(part["loops"], 1, 16, BPM, words=True)
    assert all(a[k] == b[k] for k in a if k not in ("chops", "notes", "lprop")) and len(b["chops"]) == V.VC_PROPOSE and [len(x) for x in b["lprop"]] == [4, 4]
    assert V.material(part["loops"], 1, 16, BPM) == a and V.material(part["loops"], 1, 16, BPM, words=True) == b
    import soundfile as sf
    y = sf.read(b["file"], dtype="float32")[0].mean(1)
    lev = lambda s, n: 20 * np.log10(np.sqrt(np.mean(y[max(0, s):max(1, s + n)] ** 2)) + 1e-6)
    for s, e, _, note in sum(b["lprop"], []):
        s, e = int(s * len(y)), int(e * len(y))
        assert lev(s, 88) < lev(s + 3000, 2000) - 15 and lev(e - 88, 88) < lev(s + 3000, 2000) - 12           # (from quiet, to quiet)
        assert any(abs(note - n) < 0.6 for n in (57, 60, 62, 64, 67, 69, 71, 72))


def test_a_voice_that_never_stops_has_no_whole_words():
    y = np.concatenate([sung_loop([60, 62, 64, 65], on=(0, 4))[:, :0]] + [word(0, 1.0, hz)[:, 3000:-6000] for hz in (220, 247, 262, 294)], axis=1)
    N = y.shape[1]
    assert W.whole_words(y, [[int(i * N / 4), int((i + 1) * N / 4)] for i in range(4)], [57, 59, 60, 62], [[0, N]])[1:-1] == []


# ------------------------------------------------------------------ its render

def words_part(part, **k):
    m = V.material(part["loops"], 1, 16, BPM, words=True)
    return dict(part, chops=m["chops"], words=1, key="C", **k), m


def test_the_vowel_lands_on_the_step_and_the_first_word_comes_early(vc, tmp_path, monkeypatch):  # noqa: F811
    import soundfile as sf
    _, part, wavs, _ = vc
    y = np.zeros((2, int(4 * 0.5 * SR)), np.float32)
    leads = (0.04, 0.1, 0.0, 0.15)
    for i, x in enumerate(leads):
        w = word(x, 0.25, 220 * 2 ** (i / 6))
        y[:, int((i * 0.5 + 0.02) * SR):][:, :w.shape[1]] = w
    wavs[1] = y
    monkeypatch.setattr(V.core, "CACHE", tmp_path / "other")
    p, m = words_part(dict(part, loops=part["loops"][:1]), tune=dict(off=True, amt=1, spd=0))
    assert len(m["chops"]) == 4
    p["seq"] = [0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3]
    pl = V.chop_plan(p, BPM, None, "C")
    assert all(-0.02 <= h["lead"] - x <= 0.045 for h, x in zip(pl["hits"], leads))
    V.vchop_loop(p, BPM, tmp_path / "w.wav", key="C")
    z = sf.read(tmp_path / "w.wav", dtype="float32")[0].mean(1)
    band = W._band(np.r_[z, z])
    for i in range(1, 5):
        at = int(i * 0.5 * SR / 44)
        near = band[at - 150:at + 200]
        assert abs(int(np.argmax(near > 0.5 * near.max())) - 150) < 14, i           # (ms: the vowel, on its beat)
    assert len(z) == int(round(2 * SR)) and np.abs(z[-int(0.03 * SR):]).max() > 0.02   # (what comes before the bar line is at the loop's end)
    old = dict(p, words=None)
    V.vchop_loop(old, BPM, tmp_path / "o.wav", key="C")
    band = W._band(np.tile(sf.read(tmp_path / "o.wav", dtype="float32")[0].mean(1), 2))
    late = band[int(1.5 * SR / 44):int(1.5 * SR / 44) + 400]
    assert np.argmax(late > 0.5 * late.max()) > 120                                  # (as it was: a seventh of a second after it)


def test_a_word_cut_by_the_next_falls_away_and_a_whole_one_rings_out(vc, tmp_path):  # noqa: F811
    _, part, _, _ = vc
    p, m = words_part(part, seq=[0, 1, 1, 1, 1, 1, -1, -1] + [-1] * 8)
    pl = V.chop_plan(p, BPM, None, "C")
    seen = []
    real = V.chop_hit
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(V, "chop_hit", lambda *a, **k: seen.append((a[1], a[0].shape[1], k["out"])) or real(*a, **k))
        V.vchop_loop(p, BPM, tmp_path / "w.wav", key="C")
    (d0, n0, f0), (d1, n1, f1) = seen
    assert d0 < n0 and f0 == W.WORD_CUT and d1 >= n1 and f1 == W.WORD_END
    assert pl["hits"][0]["after"] == pl["hits"][1]["lead"] and d0 == pytest.approx((STEP - pl["hits"][1]["lead"] + pl["hits"][0]["lead"]) * SR, abs=2)


def test_a_reversed_word_ends_where_the_next_begins(vc, tmp_path):  # noqa: F811
    import soundfile as sf
    _, part, _, _ = vc
    p, _ = words_part(part, seq=[0] * 6 + [1] * 4 + [-1] * 6, cond=[{"fx": "reverse"}] + [None] * 15)
    h = V.chop_plan(p, BPM, None, "C")["hits"]
    assert h[0]["late"] and h[0]["lead"] == 0 and h[0]["startBeat"] == 0
    V.vchop_loop(p, BPM, tmp_path / "r.wav", key="C")
    z = sf.read(tmp_path / "r.wav", dtype="float32")[0].mean(1)
    n = V.chop_audio({}, *[V.chop_plan(p, BPM, None, "C")[k] for k in ("mat", "f0", "hop")], h[0]["A"], h[0]["B"], h[0]["note"], "move").shape[1]
    end = int(h[0]["endBeat"] * 0.5 * SR)
    assert np.abs(z[:end - n - 50]).max() < 1e-6 and np.abs(z[end - n + 3000:end]).max() > 0.05


def test_its_notes_and_strengths_are_its_own(vc, tmp_path):  # noqa: F811
    stems, part, _, _ = vc
    seq = [0, 0, 0, -1, 1, 1, 1, -1, 2, 2, -1, -1, 3, 3, 3, -1]
    note, vel = [None] * 16, [None] * 16
    note[0], note[4], vel[0], vel[4] = 62, 65, 120, 60
    p, _ = words_part(part, seq=seq, wnote=note, wvel=vel, ctgt=[60, 64, 67, 71, 74], acc=[1] * 16)
    h = V.chop_plan(p, BPM, None, "C")["hits"]
    assert [x["note"]["tgt"] for x in h] == [62, 65, 67, 71] and [x["vel"] for x in h] == pytest.approx([120, 60, 100, 100])
    assert [x["note"]["tgt"] for x in V.chop_plan(dict(p, trans=2), BPM, None, "C")["hits"]][:2] == [64, 67]        # (Transpose moves it, in the key)
    assert V.chop_plan(p, BPM, None, "Db")["hits"][0]["note"]["tgt"] in (61, 63)                                      # (another key: that key's note)
    assert [x["vel"] for x in V.chop_plan(dict(p, accAmt=100), BPM, None, "C")["hits"]][:2] == pytest.approx([140, 20])
    melody = V.chop_plan(dict(p, pitch=[{"n": 4, "g": 0}] + [None] * 15), BPM, None, "C")["hits"]
    assert melody[0]["note"]["tgt"] % 12 == 4 and melody[1]["note"]["tgt"] == 65                                       # (a drawn note wins)
    names = {stems.skip_render(q, BPM, key="C").name for q in (p, dict(p, wnote=None), dict(p, wvel=None), dict(p, words=None))}
    assert len(names) == 4
    plain = {k: v for k, v in p.items() if k not in ("words", "wnote", "wvel")}
    assert stems.skip_render(dict(plain, wnote=note, wvel=vel), BPM, key="C") == stems.skip_render(plain, BPM, key="C") and _skip_sig(dict(plain, wnote=note)) == _skip_sig(plain) != _skip_sig(p)
    assert "wnote" not in V.chopper_fields(dict(p, wnote=note[:8])) and "wvel" not in V.chopper_fields(dict(p, wvel=["x"] * 16))


def test_words_go_to_live_as_they_play(vc, tmp_path):  # noqa: F811
    import soundfile as sf
    from digitalcrate import ableton
    from digitalcrate.mix import slicer_live as SL
    _, part, _, _ = vc
    p, _ = words_part(part, seq=[0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 0, 0, 0, 0], wvel=[90] + [None] * 15)
    (tmp_path / "parts").mkdir()
    reg = dict(pads=[], keys={})
    try:
        ableton._simpler_templates()
    except FileNotFoundError:
        pytest.skip("needs Ableton Live installed (its Simpler is the template)")
    notes, beats = SL.build(p, BPM, tmp_path / "parts", reg, tmp_path, key="C")
    pl = V.chop_plan(p, BPM, None, "C")
    assert beats == 4 and [n[0] for n in notes] == pytest.approx([h["startBeat"] % 4 for h in pl["hits"]]) and notes[0][0] > 3.9 and notes[0][3] == 90
    assert [n[2] for n in notes] == pytest.approx([(h["endBeat"] - h["startBeat"]) * 0.98 for h in pl["hits"]])
    cache = {}
    for h, x in zip(pl["hits"], [0, 1, 2]):
        y = sf.read(reg["pads"][x]["file"], dtype="float32", always_2d=True)[0].T
        assert np.allclose(y, V.chop_audio(cache, pl["mat"], pl["f0"], pl["hop"], h["A"], h["B"], h["note"], pl["mode"]) * h["even"], atol=1e-6)
    dev = reg["pads"][0]["device"]()
    assert dev.find("VolumeAndPan/Envelope/ReleaseTime/Manual").get("Value") == "40"


# ------------------------------------------------------------------ its pattern and its notes (the page's)

@needs_jsc
def test_generate_makes_phrases_of_whole_words(tmp_path):
    r = json.loads(json.dumps(run_stepgen(tmp_path, """const L=[2.9,5.2,2.7,2.6,2.2],o=(seed,density,x)=>G.words({lens:L,steps:32,res:16,density,seed,...x});
    print(JSON.stringify({a:Array.from({length:60},(_,i)=>[0,.25,.5,.75,1].map(d=>o(i+1,d))),same:[o(5,.5),o(5,.5)],eight:G.words({lens:L,steps:128,res:16,seed:3}),fine:G.words({lens:L.map(x=>x*2),steps:64,res:32,seed:4}),coarse:G.words({lens:[1.4,2.6],steps:16,res:8,seed:4}),
    held:o(7,.5,{run:[1,2]}),none:G.words({lens:[],steps:16,res:16,seed:1})}))""")))
    starts = lambda p: [s for s, x in enumerate(p["nst"]) if x]
    for ds in r["a"]:
        S = [set(starts(p)) for p in ds]
        assert S[0] == set() and S[1] < S[2] < S[3] < S[4] and 6 <= len(S[2]) <= 8 and len(S[4]) >= 11
        for p in ds:
            assert len(p["seq"]) == 32 and all((p["seq"][s] >= 0) >= bool(x) and (p["wvel"][s] is not None) == bool(x) for s, x in enumerate(p["nst"]))
            assert not any(s + 1 in S_ and s + 2 in S_ for S_ in [set(starts(p))] for s in S_)                    # (no run of 16ths)
        half = ds[2]
        for s in starts(half):
            n = next((k for k in range(1, 33 - s) if s + k == 32 or half["nst"][s + k] or half["seq"][s + k] != half["seq"][s]), 0)
            nxt = next((x for x in starts(half) if x > s), 32)
            assert n >= min(nxt - s, [3, 6, 3, 3, 3][half["seq"][s]])                                             # (as long as it is, or until the next)
        assert half["seq"][27:] == [-1] * 5 or sum(x < 0 for x in half["seq"]) >= 6                                # (room)
    assert r["same"][0] == r["same"][1] and len({json.dumps(x[2]["seq"]) for x in r["a"]}) > 30
    assert 24 <= sum(r["eight"]["nst"]) <= 32 and all(s % 2 == 0 for s in starts(r["fine"])) and sum(r["coarse"]["nst"]) >= 4 and r["none"]["seq"] == [-1] * 16
    assert all(r["held"]["seq"][s + 2] != r["held"]["seq"][s] or r["held"]["nst"][s + 2] or r["held"]["nst"][s + 1] for s in starts(r["held"]) if s < 30)


@needs_jsc
def test_words_take_notes_that_rub_against_nothing(tmp_path):
    A = [0] * 12
    A[9], A[4] = 1, 0.5                                                            # (an A, its fifth over it)
    F = [0] * 12
    F[5], F[9], F[0] = 1, 0.8, 0.8
    seq = [0, 0, 0, 0, 1, 1, -1, 2, 2, -1, 3, 3, 3, 3, 4, 4]
    q = dict(seq=seq, nst=None, res=16, dur=[4, 2, 2, 4, 2], sung=[63.2, 64.9, 60.4, None, 66.1], key="Am")
    out = json.loads(run_js(tmp_path, "print(JSON.stringify([D.A,D.F,[],[D.A]].map((u,i)=>S.wordNotes({...D.q,under:i===3?D.A:u}))))", q=q, A=[A], F=[F]))
    names = lambda w: [w[s] for s in (0, 4, 7, 10, 14)]
    a, f, none, _ = map(names, out)
    assert a[3] is None and all(x % 12 in (9, 0, 4) for x in (a[0], a[1]))                 # (on a beat: the chord heard there, A minor)
    assert all(x % 12 != 5 for x in a if x is not None)                                    # (no F over an E)
    assert all(x % 12 in (5, 9, 0) for x in (f[0], f[1])) and none[0] % 12 in (9, 0, 4)     # (F major; nothing heard: the key's own chord)
    assert all(abs(x - s) <= 6.5 for w in (a, f, none) for x, s in zip(w, q["sung"]) if x is not None)
    G = [0] * 12
    G[7] = 1
    far = json.loads(run_js(tmp_path, "print(JSON.stringify(S.wordNotes({seq:[0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3],res:16,dur:[4,4,4,4],sung:[59.1,62.1,57.2,57.1],under:[D.G],key:'C'})))", G=G))
    assert all(abs(far[s] - x) <= 6.5 for s, x in ((0, 59.1), (4, 62.1), (8, 57.2), (12, 57.1)))
    assert [s for s, x in enumerate(out[0]) if x is not None] == [0, 4, 7, 14]
    assert json.loads(run_js(tmp_path, "print(JSON.stringify(S.wordNotes({...D.q,key:null,under:[]})))", q=q)) == [None] * 16


def test_what_the_others_hold_a_beat_at_a_time(twelve_songs):
    stems = twelve_songs
    part = lambda t, stem, **k: dict(stem=stem, track=t, bar0=0, n=2, k=1, off=0, **k)
    state = dict(bpm=100, key="C", slots={"o": part(1, "other", db=-6), "b": part(2, "bass"), "d": part(3, "drums"), "v": dict(part(4, "vocals"), mute=True)})
    u = stems.under(state, "x", 2)
    assert len(u) == 8 and all(len(r) == 12 for r in u) and max(map(max, u)) == 1
    alone = stems.under(state, "b", 2)
    assert {i for i, v in enumerate(alone[0]) if v} < {i for i, v in enumerate(u[0]) if v} and max(alone[0]) == 1
    assert stems.under(dict(state, slots={"d": part(3, "drums")}), None, 2) == [] and len(stems.under(state, None, 99)) == 32


# ------------------------------------------------------------------ Explore

@needs_jsc
def test_explores_ideas_for_words(tmp_path):
    from test_stepgen import STATIC
    A = [0] * 12
    A[9], A[4] = 1, 0.5
    r = json.loads(run_js(tmp_path, f"""const window=globalThis;load({str(STATIC / 'stepgen.js')!r});load({str(STATIC / 'mx-ideas.js')!r});const {{IDEAS}}=window.MASHUP.ideas();Math.random=()=>{{throw Error('unseeded')}};
    const lens=[2.9,5,2.7,2.6,2.2],sung=[66.4,64.9,60,59.1,63.9],o={{bpm:100,lens,sung,under:[D.A],key:'Am'}},out=[];
    for(let seed=1;seed<=12;seed++){{const p={{from:'vocals',loops:[{{track:1}}],words:1,n:2,res:16,db:-3,chops:lens.map((_,i)=>[i/5,i/5+.1]),...STEPGEN.words({{lens,steps:32,res:16,seed}})}};
     p.wnote=S.wordNotes({{seq:p.seq,nst:p.nst,res:16,dur:lens,sung,under:[D.A],key:'Am'}});const was=JSON.stringify(p),r=IDEAS.ideas(p,{{seed,...o}}),q=IDEAS.ideas({{...p,tune:{{off:true}}}},{{seed,...o}});if(JSON.stringify(p)!==was)throw Error('changed');
     out.push({{p,r,again:JSON.stringify(IDEAS.ideas(p,{{seed,...o}}))===JSON.stringify(r),off:q.short.line||'',rub:r.ideas.map(i=>{{const E=S.wordEvents(i.part.seq,i.part.nst,16,lens);E.forEach(e=>e.t=(i.part.wnote||[])[e.s]??null);return Math.max(...E.filter(e=>e.t!=null).map((e,k)=>S.wordRub(e.t,S.heldUnder([D.A],e.b,e.d),[])))}})}})}}
    print(JSON.stringify(out))""", A=A))
    for x in r:
        assert x["again"] and [i["move"] for i in x["r"]["ideas"]].count("line") == 1 and "Tune is off" in x["off"] and max(x["rub"]) < 0.36
        for i in x["r"]["ideas"]:
            q, n = i["part"], i["part"]["n"] * 16
            assert i["differs"] >= 0.4 and all(len(q[k]) == n for k in ("seq", "nst", "wnote", "wvel") if k in q) and {k: v for k, v in q.items() if k not in ("n", "seq", "nst", "wnote", "wvel")} == {k: v for k, v in x["p"].items() if k not in ("n", "seq", "nst", "wnote", "wvel")}
            if i["move"] == "line":
                v = [a for a in q["wvel"] if a]
                assert n == 128 and max(v) - min(v) > 40 and [bool(sum(q["nst"][k * 16:k * 16 + 16])) for k in range(8)][-1] is False
                assert q["seq"][:32] == x["p"]["seq"] and (q["wnote"][:32] != q["wnote"][64:96]) == ("said higher" in i["say"])
            else:
                assert n == 32 and q["seq"][:16] == x["p"]["seq"][:16] and [s for s, a in enumerate(q["nst"]) if a] == [s for s, a in enumerate(x["p"]["nst"]) if a]


def test_a_loop_with_too_few_whole_words_gives_its_best_cuts_and_never_nothing():
    gap = np.zeros((2, int(0.2 * SR)), np.float32)
    y = np.concatenate([gap] + [np.concatenate([word(0.02, 0.35, 200 + 20 * i), gap], 1) for i in range(5)], 1)
    from digitalcrate import retune
    from digitalcrate.ableton import _vsegs
    from scipy.signal import resample_poly
    segs = [list(s) for s in _vsegs(y, 10 ** 6, 0.08, retune.fast_track(resample_poly(y.mean(0), 1, 2).astype(np.float32)))]
    every = W.loop_words(y, segs, [60] * len(segs), [[0, y.shape[1]]])
    assert len(every) == 5 and all(w[4] == 1 for w in every) and [w[:4] for w in every] == W.whole_words(y, segs, [60] * len(segs), [[0, y.shape[1]]])
    t = np.arange(4 * SR) / SR                                                      # a voice that only dips between its words
    env = np.interp(t % 0.8, [0, 0.05, 0.6, 0.8], [0.18, 1, 0.8, 0.18])
    z = np.stack([0.2 * env * sum(np.sin(2 * np.pi * 220 * k * t) / k for k in range(1, 9))] * 2).astype(np.float32)
    segs = [[int((0.8 * i + 0.03) * SR), int((0.8 * i + 0.7) * SR)] for i in range(5)]
    got = W.loop_words(z, segs, [57] * 5, [[0, z.shape[1]]])
    assert W.whole_words(z, segs[1:4], [57] * 3, [[0, z.shape[1]]]) == [] and len(got) >= 3 and all(w[4] < 1 for w in got[1:-1])
    assert all(abs((w[0] / SR + 0.4) % 0.8 - 0.4) < 0.06 for w in got[1:-1])        # (from dip to dip)
    flat = np.stack([0.2 * np.sin(2 * np.pi * 440 * t)] * 2).astype(np.float32)
    assert [w[:2] for w in W.loop_words(flat, segs, [69] * 5, [[0, flat.shape[1]]])] == segs
    assert W.loop_words(flat, [], [], [[0, flat.shape[1]]]) == []


# ------------------------------------------------------------------ the page's calls

def test_the_calls_the_page_makes(vc, tmp_path, monkeypatch):  # noqa: F811
    import soundfile as sf
    from test_fix_int import post as served
    from digitalcrate import config as C
    from digitalcrate.mix import core
    _, part, _, _ = vc
    ask = next(gen := served.__wrapped__(tmp_path) if hasattr(served, "__wrapped__") else served.__pytest_wrapped__.obj(tmp_path))
    try:
        body = dict(loops=part["loops"], n=1, res=16, bpm=BPM)
        (_, old), (_, new) = ask("/api/stems/vchop", body), ask("/api/stems/vchop", dict(body, words=1))
        assert old["chops"] != new["chops"] and old["url"] == new["url"] and "clean" not in new
        assert ask("/api/stems/under", dict(state=dict(bpm=BPM, key="C", slots={}), slot="x", bars=4)) == (200, dict(bars=0, beats=[]))
        skip = dict(part, chops=new["chops"], words=1, seq=[0, 0, 0, 0] + [-1] * 4 + [1, 1, 1, 1] + [-1] * 4, key="C")
        code, r = ask("/api/stems/voice", dict(what="skip", skip=skip, bpm=BPM))
        assert code == 200 and set(r) >= {"beats", "phrases", "loud"} and r["beats"] == 4
        monkeypatch.setattr(core, "CACHE", C.LIB_ROOT / "_data" / "cache")
        (C.LIB_ROOT / "Vocals").mkdir(parents=True, exist_ok=True)
        gap = np.zeros((2, 9000), np.float32)
        sf.write(C.LIB_ROOT / "Vocals" / "a.wav", np.concatenate([gap, word(0.03), gap, word(0.05, 0.6), gap], 1).T, SR)
        code, r = ask("/api/stems/words", dict(sample="Vocals/a.wav"))
        assert code == 200 and len(r["words"]) == 2 and r["text"] is None and 0 < r["words"][0]["a"] < r["words"][0]["b"] <= r["words"][0]["tail"] < r["words"][1]["a"] < 1
        assert ask("/api/stems/words", dict(sample="Vocals/a.wav"))[1] == r
        for bad in ("../x.wav", "Vocals/none.wav", ""):
            code, r = ask("/api/stems/words", dict(sample=bad))
            assert code >= 400 and "can't be found" in json.dumps(r)
    finally:
        gen.close()


@needs_jsc
def test_an_idea_for_words_leaves_what_is_pinned(tmp_path):
    from test_stepgen import STATIC
    r = json.loads(run_js(tmp_path, f"""const window=globalThis;load({str(STATIC / 'stepgen.js')!r});load({str(STATIC / 'mx-ideas.js')!r});const {{IDEAS}}=window.MASHUP.ideas();
    const lens=[2.9,5,2.7,2.6,2.2],sung=[66.4,64.9,60,59.1,63.9],out=[];
    for(let seed=1;seed<=8;seed++){{const p={{from:'vocals',loops:[{{track:1}}],words:1,n:2,res:16,chops:lens.map((_,i)=>[i/5,i/5+.1]),...STEPGEN.words({{lens,steps:32,res:16,seed}})}};
     p.wnote=S.wordNotes({{seq:p.seq,nst:p.nst,res:16,dur:lens,sung,under:[],key:'Am'}});const on=p.nst.map((x,s)=>x?s:-1).filter(s=>s>=0),pins=[on[1]];
     IDEAS.ideas(p,{{seed,bpm:100,lens,sung,under:[],key:'Am',pins}}).ideas.forEach(i=>pins.forEach(s=>{{for(let k=0;k<i.part.seq.length;k+=32)out.push(['seq','nst','wnote','wvel'].every(f=>i.part[f][s+k]===p[f][s]))}}))}}
    print(JSON.stringify(out))"""))
    assert len(r) >= 24 and all(r)


def test_a_saved_start_keeps_no_words_notes(twelve_songs):
    from digitalcrate import layers
    kept = layers.save_kind_default("chopper", dict(db=-3, density=0.4, words=1, wnote=[60], wvel=[90]))
    assert kept == dict(db=-3, density=0.4)


# ------------------------------------------------------------------ the bars a deal takes them from

@pytest.fixture
def song(tmp_path, monkeypatch):
    """A song of 40 bars (2 s each) that sings on without a pause but for six whole words in bars 21 to 23."""
    import soundfile as sf
    from digitalcrate.mix import core
    monkeypatch.setattr(core, "DIR", tmp_path / "stems")
    monkeypatch.setattr(core, "CACHE", tmp_path / "stems" / "cache")
    d = tmp_path / "stems" / "t7"
    d.mkdir(parents=True)
    bars, hop = [2.0 * i for i in range(41)], 256 / 22050
    t = np.arange(80 * SR) / SR
    mono = 0.2 * (0.8 + 0.2 * np.sin(2 * np.pi * 0.7 * t)) * sum(np.sin(2 * np.pi * 220 * k * t) / k for k in range(1, 6))
    f0 = np.full(int(80 / hop), 220.0)
    mono[int(41.9 * SR):int(47.5 * SR)] = 0
    f0[int(41.9 / hop):int(47.5 / hop)] = 0
    for i in range(6):
        at, hz = 42.1 + 0.9 * i, 220 * 2 ** ((0, 3, 5, 7, 3, 0)[i] / 12)
        w = word(0.02, 0.5, hz)[0]
        mono[int(at * SR):int(at * SR) + len(w)] += w
        f0[int((at + 0.02) / hop):int((at + 0.5) / hop)] = hz
    sf.write(d / "vocals.flac", np.stack([mono, mono]).T.astype(np.float32), SR)
    np.save(d / "vocals-f0v1.npy", f0)
    return bars, core


def test_a_deal_moves_to_bars_with_enough_whole_words(song, monkeypatch):
    bars, core = song
    every = W.song_words(7)
    assert len(every) == 6 and all(abs(w[0] - (42.1 + 0.9 * i)) < 0.05 and 0.45 < w[1] - w[0] < 0.62 for i, w in enumerate(every)) and all(w[3] >= W.WORD_HELD for w in every)
    assert W.song_words(7, 42.5, 45) == every[1:3] and W.song_words(7) == every
    assert W.word_bars(7, 21, 3, bars) == (21, 6)                                  # (enough there: it stays)
    for was in (8, 30, 37):
        b, n = W.word_bars(7, was, 4, bars)
        assert n == 6 and b <= 21 and b + 4 >= 24                                  # (all six inside)
    b, n = W.word_bars(7, 8.25, 4, bars)
    assert n == 6 and b % 1 == 0.25                                                # (a song with its own beat 1 keeps to it)
    for f in core.CACHE.glob("songwords*"):
        f.unlink()
    monkeypatch.setattr(W, "WORDS_NEAR", 8)
    assert W.word_bars(7, 14, 4, bars)[1] == 6 and not list(core.CACHE.glob("songwords-*"))    # (found near by: the whole song isn't read)
    assert W._wordless() == set()
    assert W.word_bars(7, 0, 1, bars)[1] == 3 or (7, 1) in W._wordless()


def test_a_song_without_whole_words_is_remembered_until_its_vocals_change(song):
    import os
    import soundfile as sf
    bars, core = song
    d = core.DIR / "t7"
    y = sf.read(d / "vocals.flac")[0]
    y[int(41.9 * SR):int(47.5 * SR)] = 0
    sf.write(d / "vocals.flac", y, SR)
    os.utime(d / "vocals-f0v1.npy", (4e9, 4e9))
    assert W.word_bars(7, 8, 4, bars)[1] == 0 and W._wordless() == {(7, 4)}
    os.utime(d / "vocals.flac", (3e9, 3e9))
    assert W._wordless() == set()
    (d / "vocals-f0v1.npy").unlink()
    assert W.word_bars(7, 8, 4, bars) == (8, None)                                 # (its pitch isn't tracked: as drawn, at once)


def test_the_dice_uses_them_for_words_only(twelve_songs, monkeypatch):
    stems, seen = twelve_songs, []
    monkeypatch.setattr(W, "word_bars", lambda t, b, n, bars: (seen.append((t, b, n)), (b + 1, 6))[1])
    state = dict(bpm=100, key="C", slots={})
    ask = lambda **k: stems.pick("vocals", state, n=4, free_tempo=True, slot="v", rng=np.random.default_rng(5), **k)
    a, rec = ask(), {}
    assert seen == []
    b = ask(words=True, rec=rec)
    assert seen == [(a["track"], a["bar0"], 4)] and (b["track"], b["bar0"]) == (a["track"], a["bar0"] + 1)
    assert json.dumps(b["bar0"]) in json.dumps(rec, default=str)
    monkeypatch.setattr(W, "_wordless", lambda: {(a["track"], 4)})
    assert ask(words=True)["track"] != a["track"]
    monkeypatch.setattr(W, "_wordless", lambda: {(t, 4) for t in stems.library()})
    assert ask(words=True)["track"] == a["track"]                                   # (all of them: then as ever)

    known = set()
    monkeypatch.setattr(W, "_wordless", lambda: set(known))
    monkeypatch.setattr(W, "word_bars", lambda t, b, n, bars: (seen.append(t), known.add((t, 4)) if t == a["track"] else None, (b, 6))[2])
    seen.clear()
    rec = {}
    c = ask(words=True, rec=rec)
    assert len(seen) == 2 and seen[0] == a["track"] != seen[1] == c["track"]           # (none in the song drawn: another, and the record is of that draw)
    assert json.dumps(rec["probs"] if "probs" in rec else rec, default=str)
    known.clear()
    seen.clear()
    monkeypatch.setattr(W, "word_bars", lambda t, b, n, bars: (seen.append(t), known.add((t, 4)), (b, 0))[2])
    assert ask(words=True) and len(seen) == 4                                       # (at most three times more)

    def broken(*a):
        raise RuntimeError("no")
    monkeypatch.setattr(W, "word_bars", broken)
    assert ask(words=True)["bar0"] == a["bar0"]


def test_the_cleanest_words_that_are_enough_are_proposed(vc, monkeypatch):  # noqa: F811
    _, part, _, _ = vc
    m = V.material(part["loops"], 1, 16, BPM)
    syl = [[round(a * m["M"]), round(b * m["M"]), n] for lp in m["lprop"] for a, b, _, n in lp]
    clean = lambda k: 1.0 if k < 6 else 0.5
    monkeypatch.setattr(V, "loop_words", lambda y, segs, notes, spans: [[*s, n, k, clean(min(range(len(syl)), key=lambda i: abs(syl[i][0] - s[0])))] for k, (s, n) in enumerate(zip(segs, notes))])
    monkeypatch.setattr(V, "VC_WORDS_V", 99)
    got = V.material(part["loops"], 1, 16, BPM, words=True)
    whole = [[round(a / m["M"], 6), round(b / m["M"], 6)] for a, b, _ in syl[:6]]
    assert len(got["chops"]) == 5 and all(c in whole for c in got["chops"])
    assert max(w[2] for w in got["lprop"][1][2:]) < min(w[2] for w in got["lprop"][0])     # (a loose one scores lower)


def test_no_voice_of_a_chopper_is_left_without_a_word():
    lp = lambda at, *sc: [[at + 40 * i, at + 40 * i + 20, s, 60, 1] for i, s in enumerate(sc)]
    many, few = lp(0, 9, 8, 7, 6, 5, 4), lp(500, -9, -8)
    five = [[0, 20], [40, 60], [80, 100], [120, 140], [160, 180]]
    fair = V._every_loop(five, [many, few])
    assert fair == [[0, 20], [40, 60], [80, 100], [500, 520], [540, 560]]
    assert V._every_loop(five, [many, few[:1]]) == [[0, 20], [40, 60], [80, 100], [120, 140], [500, 520]]
    assert V._every_loop(five, [many, []]) == five and V._every_loop([], [[], []]) == []
    assert V._every_loop(fair, [many, few]) == fair                                  # (fair already: as it is)
