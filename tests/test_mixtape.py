"""The Mixtape engine (digitalcrate/mixtape): scores, shifts, the order and what is left out, on made-up songs."""
import itertools
import json

import numpy as np
import pytest

from digitalcrate.mixtape import after, bridges, evaluate, groups, numbers as N, plan, stretch, suggest, swaps, timeline
from digitalcrate.mixtape.features import bar_beats, clean_bars, derive, tempo_of
from digitalcrate.mixtape.order import Search, shape_costs
from digitalcrate.mixtape.score import Limits, Table, meet, steps_apart
from digitalcrate.mixtape.shifts import SEMI, how

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def chords(major, a, b, step=2.0):
    """I IV V vi in a major key, from a to b seconds."""
    names = [NAMES[major % 12], NAMES[(major + 5) % 12], NAMES[(major + 7) % 12], NAMES[(major + 9) % 12] + "m"]
    t = np.arange(a, b - 0.01, step)
    return [[float(x), float(min(b, x + step)), names[i % 4]] for i, x in enumerate(t)]


def song(tid=1, bpm=120.0, key=0, end_key=None, secs=240.0, meter=4, energy=0.5, voice=None, first=0.0, bars=None, tuning=(0.0, 0.5), chs=None, seams=None, bass=None, style=None, level=None):
    """What measure() keeps of a song, and its features: a steady one, in a major key (another from halfway: end_key)."""
    n = int(secs)
    if bars is None:
        bars = np.arange(first, secs, 60 * meter / bpm) if bpm else []
    k = max(0, len(bars) - 1)
    d = dict(duration=secs, downs=[float(b) for b in bars], meter=meter, filed=None, secs=None, tuning=list(tuning), prepared=False, how="given",
             chords=chs if chs is not None else chords(key, 0, secs / 2) + chords(key if end_key is None else end_key, secs / 2, secs),
             curve=dict(db=[-14.0] * n, bass=[-18.0] * n if bass is None else [-18.0 if bass(t) else -60.0 for t in range(n)], low=[0.3] * n, bands=[[-14.0 - 4.8 + (level(t) if level else 0) for t in range(n)]] * 3, drive=[1.0] * n, energy=[energy] * n),
             beat=dict(alike=[1.0] * k, drums=[1.0] * k, voice=voice if voice is None else list(voice) if np.ndim(voice) else [voice] * k) if k > 16 else None,
             seams=None if seams is None else {"4": [seams] * len(bars), "8": [seams] * len(bars)})
    return d, dict(derive(d), id=tid, title=f"Song {tid}", style=style)


def crate(*specs):
    """{id: features} of songs given as (bpm, key) or dicts."""
    return {i: song(i, **(s if isinstance(s, dict) else dict(bpm=s[0], key=s[1])))[1] for i, s in enumerate(specs, 1)}


# ------------------------------------------------------------------ reading

def test_tempo_and_grid():
    bars = 0.5 + np.arange(60) * 2.0
    t = tempo_of(bars)
    assert t["bpm"] == 120 and t["grid"] == "steady" and t["trust"] > 0.95 and t["also"] is None
    assert tempo_of(np.arange(60) * 60 * 4 / 72)["also"] == 144
    assert tempo_of(np.arange(60) * 60 * 3 / 90, 3)["bpm"] == 90
    assert tempo_of(np.cumsum(np.random.default_rng(1).uniform(1, 3, 60)))["grid"] == "none"
    assert tempo_of(bars[:10])["grid"] == "none"
    slow = tempo_of(np.cumsum(np.linspace(2.0, 2.08, 80)))
    assert slow["grid"] == "loose" and slow["trust"] < t["trust"]


def test_an_odd_bar_is_not_a_change_of_tempo():
    """An extra half bar now and then: the tempo stays, and the bar keeps its own number of beats."""
    d = np.full(80, 2.0)
    d[7::13] = 3.0
    bars = np.r_[0, np.cumsum(d)]
    assert set(np.diff(bar_beats(bars))) == {4.0, 6.0}
    t = tempo_of(bars)
    assert t["bpm"] == 120 and t["wander"] < 0.1


def test_a_missed_and_a_doubled_bar_line_are_mended():
    t = np.arange(40) * 2.0
    assert np.allclose(clean_bars(np.delete(t, [12, 13])), t)
    assert np.allclose(clean_bars(np.sort(np.r_[t, 21.0])), t)


def test_the_key_is_read_at_both_ends_and_unsure_says_so():
    f = song(key=0, end_key=4)[1]
    assert (f["key"]["start"]["name"], f["key"]["end"]["name"]) == ("C", "E")
    assert f["key"]["start"]["sure"] > 0.9
    bare = song(chs=[])[1]
    assert bare["key"]["start"] is None and bare["ins"][0]["harmony"] == 0


def test_stretches_are_whole_phrases_each_in_its_half():
    f = song(bpm=120)[1]
    for r in f["ins"]:
        assert (r["bar"] - f["phase"]) % 4 == 0 and r["bars"] in N.LENGTHS and r["end"] <= 120
    for r in f["outs"]:
        assert (r["bar"] + r["bars"] - f["phase"]) % 4 == 0 and r["start"] >= 120
    assert f["ins"][0]["bar"] == 0 and f["voice_known"] is False and f["ins"][0]["voice"] is None


def test_a_song_without_a_beat_has_seconds_to_fade_over():
    f = song(bpm=None)[1]
    assert f["tempo"]["grid"] == "none" and f["bars"] == [] and f["ins"][0]["bar"] is None
    assert N.FADE_S[0] <= f["outs"][0]["end"] - f["outs"][0]["start"] <= N.FADE_S[1]


def test_your_corrections_beat_the_analysis():
    d, f = song(bpm=70)
    double, half = derive(d, dict(count=2)), derive(song(bpm=140)[0], dict(count=0.5))
    assert abs(double["tempo"]["bpm"] - 140) < 0.1 and abs(half["tempo"]["bpm"] - 70) < 0.1
    assert double["tempo"]["from"] == "you" and double["fixed"] == ["count"]
    moved = derive(d, dict(first=1.0))
    assert min(abs(b - 1.0) for b in moved["bars"]) < 0.002 and abs(moved["tempo"]["bpm"] - 70) < 0.1
    assert moved["bars"][moved["phase"] % 8 if moved["phase"] < len(moved["bars"]) else 0] == pytest.approx(1.0, abs=0.002)
    keyed = derive(d, dict(key="F#m"))
    assert keyed["key"]["start"]["name"] == keyed["key"]["end"]["name"] == "F#m" and keyed["key"]["end"]["sure"] == 1
    ends = derive(d, dict(key=dict(end="E")))
    assert ends["key"]["start"]["name"] == "C" and ends["key"]["end"]["name"] == "E"
    given = derive(song(bpm=None)[0], dict(bpm=100, first=0.3))
    assert given["tempo"]["grid"] == "steady" and given["tempo"]["bpm"] == 100 and given["bars"][0] == 0.3
    with pytest.raises(ValueError):
        derive(d, dict(key="H"))


def test_any_stretch_you_choose_is_measured():
    d, _ = song(end_key=4)
    d["beat"]["voice"] = [0.0] * 60 + [1.0] * (len(d["downs"]) - 61)
    f = derive(d)
    a, b = stretch(f, 8, 16), stretch(f, 88, 16, "end")
    assert (a["voice"], b["voice"]) == (0.0, 1.0) and (a["key"]["name"], b["key"]["name"]) == ("C", "E")
    assert (a["start"], a["end"]) == (16.0, 48.0)
    assert stretch(f, 10 ** 6, 16)["bars"] == 1                                  # held inside the song
    free = stretch(song(bpm=None)[1], 30, 12)
    assert (free["start"], free["end"], free["bar"]) == (30.0, 42.0, None)


# ------------------------------------------------------------------ one join

def _round(names, secs=240.0, step=2.0):
    """These chords, one after the other, over and over."""
    return [[float(t), float(t + step), names[i % len(names)]] for i, t in enumerate(np.arange(0, secs, step))]


def test_a_minor_key_with_a_major_fifth_is_that_minor_key():
    """VI iv V V, the tonic hardly ever played: the fifth is what is heard most, and no major key has it."""
    names = lambda f: {f["key"]["whole"]["name"], f["key"]["start"]["name"], f["key"]["end"]["name"]}
    assert names(song(chs=_round(["E", "C#m", "D#", "D#"]))[1]) == {"Abm"}
    assert names(song(chs=_round(["F", "Dm", "E", "E"]))[1]) == {"Am"}
    # a chord heard now as major, now as minor says nothing of the kind, nor does one that passes
    assert names(song(chs=_round(["Fm", "F", "Fm", "Eb"]))[1]) == names(song(chs=_round(["Fm", "Fm", "Fm", "Eb"]))[1])
    assert names(song(chs=_round(["C", "Am", "F", "G"] * 3 + ["C", "E", "F", "G"]))[1]) == {"C"}


def test_a_minor_key_with_a_major_fifth_clashes_with_the_major_key_on_its_tonic():
    """A flat minor into F minor (the notes of A flat major): three notes apart, though E flat major would be one."""
    x = {1: song(1, chs=_round(["E", "C#m", "D#", "D#"]))[1], 2: song(2, chs=_round(["Fm", "Fm", "Eb", "Fm"]))[1]}
    key = next(w for w in evaluate(x, [1, 2], Limits(key=0))["joins"][0]["why"] if w["what"] == "key")
    assert key["cost"] > N.AGAINST and "three notes differ" in key["say"]


def test_keys_round_the_circle():
    assert [int(steps_apart(0, k)) for k in range(12)] == [0, 5, 2, 3, 4, 1, 6, 1, 4, 3, 2, 5]


def test_two_songs_meet_in_the_middle_inside_their_limits():
    a, b, c = (float(v) for v in meet(4.0, 0, 0, 4, 4))
    assert (a, b) == (2.0, -2.0) and 0 < c < 0.3
    a, b, c = (float(v) for v in meet(3.0, 0, 0, 0, 4))                          # the first stays: the other goes all the way
    assert (a, b) == (0.0, -3.0)
    assert not np.isfinite(meet(8.5, 0, 0, 4, 4)[2])


def test_a_join_says_what_it_is_and_why():
    F = crate((120, 0), (120, 0), (123, 7), (120, 1), (150, 0))
    easy, near, clash, far = (evaluate(F, [1, n], dict(key=0))["joins"][0] for n in (2, 3, 4, 5))
    assert easy["word"] == "Easy" and easy["on"] and easy["blend"] == "slow" and easy["bass"] and easy["tempo"]["pitch"] == "follows"
    assert near["tempo"]["pitch"] == "held" and near["tempo"]["meet"] == pytest.approx(121.5, abs=0.1)
    assert easy["cost"] < near["cost"] < clash["cost"] < far["cost"]
    assert clash["word"] == "Rough" and clash["why"][0]["what"] == "key" and "clash" in clash["why"][0]["say"]
    assert far["word"] == N.OFF and not far["on"] and far["blend"] == "echo" and "limit is 4%" in far["why"][0]["say"]
    for j in (easy, near, clash, far):
        costs = [w["cost"] for w in j["why"]]
        assert costs == sorted(costs, reverse=True) and sum(costs) == pytest.approx(j["cost"], abs=0.01)


def test_half_time_waltzes_voices_and_bare_drums():
    F = crate((85, 0), (170, 0), dict(bpm=85, meter=3), dict(bpm=85, voice=1.0), dict(bpm=85, voice=1.0), dict(bpm=85, voice=0.0),
              dict(bpm=85, key=6, chs=[]), dict(bpm=85, key=6))
    j = evaluate(F, [1, 2])["joins"][0]
    assert j["on"] and j["count"] == 0.5 and j["bars_b"] == 2 * j["bars"] and "half time" in " ".join(w["say"] for w in j["why"])
    assert not evaluate(F, [1, 3])["joins"][0]["on"]                              # 3 against 4
    both, one = evaluate(F, [4, 5])["joins"][0], evaluate(F, [4, 6])["joins"][0]
    assert both["cost"] > one["cost"] + 0.3 and both["bars"] == N.HELD_BARS and both["blend"] == "filter" and one["blend"] == "slow"
    assert evaluate(F, [1, 7])["joins"][0]["cost"] < evaluate(F, [1, 8], dict(key=0))["joins"][0]["cost"]


def test_tuning_counts_only_when_it_was_heard():
    F = crate(dict(tuning=(0, 0.5)), dict(tuning=(45, 0.5)), dict(tuning=(45, 0.01)))
    a, b = evaluate(F, [1, 2])["joins"][0], evaluate(F, [1, 3])["joins"][0]
    assert any(w["what"] == "tuning" for w in a["why"]) and not any(w["what"] == "tuning" for w in b["why"]) and a["cost"] > b["cost"]


def test_a_join_you_shaped_is_kept():
    F = crate((120, 0), (122, 0))
    j = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=70, into=8, bars=8, blend="filter", bpm=120)])["joins"][0]
    assert (j["out"], j["into"], j["bars"], j["blend"]) == (70, 8, 8, "filter")
    assert j["tempo"]["meet"] == pytest.approx(120, abs=0.05) and j["tempo"]["change_a"] == pytest.approx(0, abs=0.05)
    over = evaluate(F, [1, 2], dict(tempo=1), joins=[dict(a=1, b=2, out=70, into=8, bars=8, bpm=110)])["joins"][0]
    assert abs(over["tempo"]["change_a"]) <= 1.01 and any(w["what"] == "limit" for w in over["why"])
    cut = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=72, into=0, bars=8, blend="cut")])["joins"][0]
    assert not cut["on"] and cut["word"] == "Easy" and cut["chosen"] and cut["out_s"] == F[1]["bars"][72]


# ------------------------------------------------------------------ shifts

def test_no_shift_without_a_reason():
    r = evaluate(crate((120, 0), (121, 7), (120, 5), (122, 0)), [1, 2, 3, 4])
    assert all(s["semis"] == 0 and s["change"] == 0 and s["how"] == "as is" for s in r["songs"])


def test_a_key_shift_has_to_help_and_spoil_neither_end():
    r = evaluate(crate((120, 0), (120, 1), (120, 0)), [1, 2, 3])                  # a semitone off between two in C
    assert [s["semis"] for s in r["songs"]] == [0, -1, 0] and all(j["word"] == "Easy" for j in r["joins"])
    assert r["songs"][1]["key"]["start"]["name"] == "C" and r["songs"][1]["key"]["start_was"]["name"] == "C#"
    # it comes in a semitone off, and leaves right: a shift would only move the clash
    r = evaluate(crate((120, 0), dict(bpm=120, key=1, end_key=0), (120, 0)), [1, 2, 3], dict(keep=[1, 3]))
    assert r["songs"][1]["semis"] == 0
    assert evaluate(crate((120, 0), (120, 1)), [1, 2], dict(key=0))["songs"][1]["semis"] == 0
    assert evaluate(crate((120, 0), (120, 0)), [1, 2], semis={2: 2})["songs"][1]["semis"] == 2         # you said so


@pytest.mark.parametrize("mode", ["meet", "drift", "steady"])
@pytest.mark.parametrize("limit", [1.0, 4.0, 7.0])
def test_limits_are_walls(mode, limit):
    rng = np.random.default_rng(3)
    F = crate(*[(float(rng.uniform(100, 135)), int(rng.integers(12))) for _ in range(14)])
    r = suggest(F, dict(tempo=limit, key=1, mode=mode, keep=[4, 9]), everything=True)
    assert len(r["order"]) == 14
    for s in r["songs"]:
        assert abs(s["change"]) <= limit + 0.01 and abs(s["semis"]) <= 1
        assert s["track"] not in (4, 9) or (s["change"], s["semis"]) == (0, 0)
    for j in r["joins"]:
        for side in "ab":
            assert abs(j["tempo"][f"change_{side}"]) <= (0.01 if j[side] in (4, 9) else limit + 0.01)


def test_one_song_may_have_its_own_limit():
    F = crate((120, 0), (134, 0))
    assert not evaluate(F, [1, 2])["joins"][0]["on"]
    j = evaluate(F, [1, 2], dict(own={2: dict(tempo=8)}))["joins"][0]
    assert j["on"] and abs(j["tempo"]["change_a"]) <= 4.01 < abs(j["tempo"]["change_b"])


def test_drift_closes_the_distance_and_steady_has_one_tempo():
    F = crate((118, 0), (124, 0), (130, 0), (136, 0))
    lean = lambda r: max(abs(j["tempo"]["b"] - j["tempo"]["a"]) for j in r["joins"])
    assert lean(evaluate(F, [1, 2, 3, 4], dict(mode="drift"))) < lean(evaluate(F, [1, 2, 3, 4]))
    r = evaluate(crate((118, 0), (121, 0), (124, 0)), [1, 2, 3], dict(mode="steady"))
    assert {round(s["tempo"]["played"], 1) for s in r["songs"]} == {r["bpm"]}
    r = suggest(crate((118, 0), (121, 0), (140, 0)), dict(mode="steady", bpm=120))
    assert r["not_placed"][0]["track"] == 3 and "120.0" in r["not_placed"][0]["say"]


def test_a_semitone_and_six_percent_are_one_move():
    assert how(SEMI, 1)[0] == "tape" and how(0.0, 1)[0] == "tape+stretch" and how(2.0, 0)[0] == "stretch" and how(0.3, 0)[0] == "tape"


# ------------------------------------------------------------------ the order

def test_the_search_finds_the_best_order():
    rng = np.random.default_rng(5)
    for k in range(6):
        W = rng.uniform(0, 1, (7, 7))
        P = rng.uniform(0, 1, (7, 7)) if k % 2 else None
        s = Search(W, P)
        best = min(s.cost(list(p)) for p in itertools.permutations(range(7)))
        got = s.run(60)[0]
        assert got[0] == pytest.approx(best) and s.cost(got[1]) == pytest.approx(got[0])


def test_the_search_adds_its_moves_up_right():
    """Every step down must be the step it was reckoned to be: the cost never rises on the way."""
    rng = np.random.default_rng(6)
    W, P = rng.uniform(0, 1, (20, 20)), rng.uniform(0, 1, (20, 20))
    for s in (Search(W), Search(W, P)):
        o = rng.permutation(20)
        d = s.descend(o)
        assert sorted(d) == list(range(20)) and s.cost(d) < s.cost(o)
        assert all(s.cost(np.r_[d[:i], d[j], d[i + 1:j], d[i], d[j + 1:]]) >= s.cost(d) - 1e-9 for i in range(20) for j in range(i + 1, 20))


def test_the_same_songs_always_give_the_same_order():
    rng = np.random.default_rng(2)
    F = crate(*[(float(rng.uniform(112, 128)), int(rng.integers(12))) for _ in range(16)])
    a = json.dumps(suggest(F))
    for _ in range(3):
        ids = rng.permutation(list(F)).tolist()
        assert json.dumps(suggest({t: F[t] for t in ids})) == a


def test_it_beats_chance_and_tempo_alone():
    rng = np.random.default_rng(8)
    F = crate(*[(float(rng.uniform(112, 128)), int(rng.integers(12))) for _ in range(20)])
    ours = suggest(F, everything=True)["cost"]
    by_tempo = evaluate(F, sorted(F, key=lambda t: F[t]["tempo"]["bpm"]))["cost"]
    assert ours < by_tempo and ours < min(evaluate(F, rng.permutation(list(F)).tolist())["cost"] for _ in range(30))


def test_pins_and_locks_hold_and_the_dear_one_is_named():
    F = crate((118, 0), (119, 0), (120, 0), (121, 0), (122, 0), (123, 6))
    r = suggest(F, dict(key=0), first=4, last=1, places={2: 2}, locks=[(6, 3)])
    o = r["order"]
    assert o[0] == 4 and o[-1] == 1 and o[2] == 2 and o[o.index(6) + 1] == 3 and sorted(o) == [1, 2, 3, 4, 5, 6]
    assert [x["cost"] for x in r["asked"]] == sorted((x["cost"] for x in r["asked"]), reverse=True) and len(r["asked"]) == 4
    free = suggest(crate((120, 0), (120, 0), (120, 7), (120, 2)), dict(key=0), locks=[(1, 4)])
    assert free["asked"][0]["what"] == "lock" and free["asked"][0]["cost"] > 0
    for bad in (dict(first=1, last=1), dict(locks=[(1, 2), (1, 3)]), dict(locks=[(1, 2), (2, 1)]), dict(first=99), dict(first=1, places={2: 0})):
        with pytest.raises(ValueError):
            suggest(F, **bad)


def test_an_energy_shape():
    rng = np.random.default_rng(4)
    F = crate(*[dict(bpm=120, energy=float(e)) for e in rng.permutation(np.linspace(0.2, 0.9, 9))])
    e = lambda r: [F[t]["energy"] for t in r["order"]]
    assert e(suggest(F, shape="rise")) == sorted(f["energy"] for f in F.values())
    assert e(suggest(F, shape="fall")) == sorted((f["energy"] for f in F.values()), reverse=True)
    arc = e(suggest(F, shape="arc"))
    assert 4 <= int(np.argmax(arc)) <= 7
    assert shape_costs("flat", [1, 2, 3]) is None
    with pytest.raises(ValueError):
        suggest(F, shape="zigzag")


# ------------------------------------------------------------------ what does not fit

def test_a_song_that_cannot_fit_is_left_out_with_the_fact():
    F = crate((120, 0), (122, 0), (124, 0), (136.5, 0), dict(bpm=None), dict(bpm=121, meter=3))
    r = suggest(F)
    assert sorted(r["order"]) == [1, 2, 3] and not any(j["word"] == N.OFF for j in r["joins"])
    out = {x["track"]: x for x in r["not_placed"]}
    assert set(out) == {4, 5, 6} and out[4]["fact"] == "tempo" and out[4]["nearest"] == 3 and out[4]["limit"] == 4.0
    assert out[4]["needs"] == pytest.approx(4.9, abs=0.1) and "limit is 4%" in out[4]["say"] and "allow" in out[4]["can"]
    assert out[5]["fact"] == "beat" and out[6]["fact"] == "meter"
    assert 4 in suggest(F, dict(own={4: dict(tempo=8)}))["order"]
    assert 5 in suggest(F, off=[5])["order"]
    every = suggest(F, everything=True)
    assert sorted(every["order"]) == [1, 2, 3, 4, 5, 6] and every["not_placed"] == []


def test_a_pinned_song_is_placed_whatever_it_costs():
    r = suggest(crate((120, 0), (122, 0), (124, 0), (160, 0)), first=4)
    assert r["order"][0] == 4 and len(r["order"]) == 4 and r["joins"][0]["word"] == N.OFF


def test_two_crowds_that_do_not_mix():
    F = crate((90, 0), (91, 0), (92, 7), (124, 0), (125, 0), (126, 7), (127, 0))
    r = suggest(F)
    assert sorted(r["order"]) == [4, 5, 6, 7] and [x["track"] for x in r["not_placed"]] == [1, 2, 3]
    g = groups(F)
    assert [sorted(x["songs"]) for x in g["groups"]] == [[4, 5, 6, 7], [1, 2, 3]] and g["groups"][0]["tempo"] == [124, 127] and g["alone"] == []
    alone = groups(crate((120, 0), (121, 0), (150, 0)))["alone"]
    assert [x["track"] for x in alone] == [3] and "limit" in alone[0]["say"]


def test_songs_without_a_beat():
    quiet = [dict(bpm=None, key=k) for k in (0, 7, 2, 9)]
    r = suggest(crate(*quiet))
    assert len(r["order"]) == 4 and r["notes"] and all(j["blend"] == "fade" and j["secs"] > 0 for j in r["joins"])
    r = suggest(crate((120, 0), (121, 0), (122, 0), quiet[0]))
    assert [x["track"] for x in r["not_placed"]] == [4]
    assert groups(crate(*quiet, (120, 0), (121, 0)))["groups"][0]["say"].endswith("none with a steady beat")


def test_all_one_key_and_tempo_and_the_smallest_mixtapes():
    r = suggest(crate(*[(120, 0)] * 8))
    assert len(r["order"]) == 8 and r["words"]["Easy"] == 7 and all(s["how"] == "as is" for s in r["songs"])
    assert suggest({})["order"] == [] and evaluate({}, [])["songs"] == []
    one = suggest(crate((120, 0)))
    assert one["order"] == [1] and one["joins"] == [] and one["not_placed"] == []
    assert len(suggest(crate((120, 0), (121, 0)))["order"]) == 2
    assert len(suggest(crate((100, 0), (150, 0)))["order"]) == 1                  # neither goes with the other: one is said to be out


def test_bridges_swaps_and_what_comes_after():
    F = crate((118, 0), (128, 0), (123, 0), (123, 6), (90, 0))
    b = bridges(F, 1, 2, [3, 4, 5], dict(key=0))
    assert not b["now"]["on"] and [x["track"] for x in b["bridges"]] == [3] and b["say"] is None
    assert all(j["on"] for j in b["bridges"][0]["joins"])
    assert bridges(F, 1, 2, [5])["say"]
    s = swaps(F, [1, 4, 2], 1, [3, 4, 5], dict(key=0))
    assert s[0]["track"] == 3 and len(s[0]["joins"]) == 2
    n = after(F, 1, [2, 3, 4, 5], dict(key=0))
    assert n[0]["track"] == 3 and n[-1]["word"] == N.OFF and len(n) == 4


def test_an_order_you_made_is_never_changed():
    F = crate((120, 0), (160, 3), (121, 0))
    r = evaluate(F, [1, 2, 3])
    assert r["order"] == [1, 2, 3] and r["not_placed"] == [] and [j["word"] for j in r["joins"]] == [N.OFF] * 2
    with pytest.raises(ValueError):
        evaluate(F, [1, 1])
    with pytest.raises(ValueError):
        evaluate(F, [1, 7])


def test_answers_are_plain_json():
    F = crate((120, 0), (122, 1), dict(bpm=None), (150, 0))
    for x in (suggest(F, dict(mode="drift"), first=1), evaluate(F, [1, 2, 3, 4]), groups(F), bridges(F, 1, 2, [4]), after(F, 1, [2, 3])):
        assert json.loads(json.dumps(x, allow_nan=False)) is not None
    assert json.loads(json.dumps(F[1], allow_nan=False))["title"] == "Song 1"


def test_limits_are_checked():
    assert Limits(tempo=99, key=9).tempo == N.TEMPO_MOST and Limits(key=9).key == N.KEY_MOST
    assert Limits(keep=["3"]).of(3) == (0.0, 0) and plan._limits(Limits(tempo=2).json()).tempo == 2
    with pytest.raises(ValueError):
        Limits(mode="wobbly")
    assert Table([], Limits()).ids == []


# ------------------------------------------------------------------ how long two songs overlap

def test_an_overlap_is_as_long_as_it_should_be_in_seconds():
    n = lambda bpm, **kw: evaluate(crate((bpm, 0), (bpm, 0)), [1, 2], dict(key=0), **kw)["joins"][0]["bars"]
    assert (n(75), n(100), n(120), n(128), n(174)) == (16, 16, 16, 24, 32)
    for bars in (8, 16, 24, 32, 48):                                              # or as long as you say
        j = evaluate(crate((120, 0), (120, 0)), [1, 2], joins=[dict(a=1, b=2, bars=bars)])["joins"][0]
        assert j["bars"] == bars and j["out"] + bars <= 120 and j["loop"] is None
    clash = evaluate(crate((120, 0), (120, 1)), [1, 2], dict(key=0))["joins"][0]
    assert clash["bars"] == N.HELD_BARS
    costs = [evaluate(crate((120, 0), (120, 0)), [1, 2], joins=[dict(a=1, b=2, bars=b)])["joins"][0]["cost"] for b in (8, 16, 24)]
    assert costs == sorted(costs, reverse=True)


def sings(bars, clean):
    """A voice in every bar but the first `clean` ones."""
    return [0.0] * clean + [1.0] * (bars - clean)


def test_a_short_clean_intro_goes_round_and_says_so():
    F = crate(dict(voice=0.9), dict(voice=sings(119, 8), seams=0.95))
    j = evaluate(F, [1, 2])["joins"][0]
    L = j["loop"]
    assert j["bars"] == 16 and L["side"] == "b" and L["from"] + L["bars"] <= 8 and L["bars"] * (L["times"] - 1) + 8 == 16
    assert "times to make room" in " ".join(w["say"] for w in j["why"]) and j["voices"]["b"] == 0
    assert L["times"] <= N.LOOP_TIMES
    plain = evaluate(F, [1, 2], joins=[dict(a=1, b=2, bars=32, loop=False)])["joins"][0]
    assert plain["loop"] is None and plain["bars"] == 32
    # where the sound would jump, or where somebody sings in it, nothing goes round
    for kw in (dict(voice=sings(119, 8), seams=0.5), dict(voice=sings(119, 3), seams=0.95), dict(voice=1.0, seams=0.95), dict(voice=None, seams=0.95)):
        assert evaluate(crate(dict(voice=0.9), kw), [1, 2])["joins"][0]["loop"] is None
    short = evaluate(crate((120, 0), dict(secs=44)), [1, 2])["joins"][0]            # a short song has only so much
    assert short["bars"] == 8 and short["short"] == "b" and "all the room there is in the second" in " ".join(w["say"] for w in short["why"])


def test_the_first_song_can_go_round_too_and_only_one_does():
    F = crate(dict(voice=sings(119, 8)[::-1], seams=0.95), dict(voice=sings(119, 8), seams=0.95))
    assert evaluate(F, [1, 2])["joins"][0]["loop"]["side"] == "b"                   # (the new song's sooner: nobody knows yet how long it is)
    F = crate(dict(voice=sings(119, 8)[::-1], seams=0.95), dict(voice=0.9))
    j = evaluate(F, [1, 2])["joins"][0]
    assert j["loop"]["side"] == "a" and j["out"] <= j["loop"]["from"] and j["bars"] == 16
    yours = dict(a=1, b=2, out=100, into=0, bars=24, loop={"side": "a", "from": 104, "bars": 4, "times": 3})
    got = evaluate(F, [1, 2], joins=[yours])["joins"][0]
    assert got["loop"] == yours["loop"] and (got["out"], got["into"], got["bars"]) == (100, 0, 24)


@pytest.mark.parametrize("own", [dict(bars=8), dict(bars=16), dict(bars=32), dict(bars=64), dict(out=40, into=8, bars=16)], ids=lambda o: "-".join(map(str, o.values())))
def test_a_loop_goes_round_where_the_join_is(own):
    """Its length alone chosen, the place is still the app's: the bars that go round are the first of the join there, not the first of the song."""
    F = crate((120, 0), (122, 0))
    x = evaluate(F, [1, 2], joins=[dict(a=1, b=2, blend="loop", **own)])
    j, T = x["joins"][0], timeline(x, F)
    L = j["loop"]
    assert (j["blend"], j["bars"], L["side"], L["bars"] * L["times"]) == ("loop", own["bars"], "a", own["bars"])
    assert L["from"] == j["out"] >= 40 and j["out"] == own.get("out", j["out"])
    # so the old song is heard up to the end of the join, its loop and nothing after it
    marks, join = T["songs"][0], T["joins"][0]
    assert marks["end"]["beat"] == pytest.approx(join["end"]["beat"]) and join["end"]["beat"] - join["start"]["beat"] == pytest.approx(4 * j["bars"])
    assert {m[0] for m in marks["markers"] if m[2] > join["start"]["beat"] + 0.1} <= set(range(L["from"], L["from"] + L["bars"] + 1))


def test_words_leave_room_for_what_the_limits_allow():
    """Leaning as far as the limit lets it, between songs that otherwise go together, is not Rough."""
    j = evaluate(crate((120, 0), (129.5, 0)), [1, 2], dict(key=0))["joins"][0]
    assert max(abs(j["tempo"]["change_a"]), abs(j["tempo"]["change_b"])) > 3.7 and j["word"] == "Easy"
    assert evaluate(crate((120, 0), (129.5, 7)), [1, 2], dict(key=0))["joins"][0]["word"] == "Works"
    assert evaluate(crate((120, 0), (120, 1)), [1, 2], dict(key=0))["joins"][0]["word"] == "Rough"


# ------------------------------------------------------------------ who has the bass

def bass_join(a=None, b=None, bars=32, **kw):
    """Song 1 from bar 80 into song 2 from bar 0, at 120: a bar is 2 seconds. a, b: whether there is bass at a second."""
    return evaluate(crate(dict(bass=a), dict(bass=b)), [1, 2], joins=[dict(a=1, b=2, out=80, into=0, bars=bars, **kw)])["joins"][0]


def test_the_old_song_keeps_its_bass_until_the_new_one_has_some():
    said = lambda j: [w["say"] for w in j["why"] if w["what"] == "bass"]
    j = bass_join()
    assert j["swap"] == 16 and not said(j)                                         # both have it: the usual line, and nothing to say
    j = bass_join(b=lambda t: t >= 48)                                             # the new one's comes in at its bar 24
    assert j["swap"] == 24 and "until bar 25" in said(j)[0]
    j = bass_join(b=lambda t: t >= 40)                                             # at bar 20: the next phrase line after it
    assert j["swap"] == 24
    j = bass_join(b=lambda t: t >= 70)
    assert j["swap"] is None and "leaves with it" in said(j)[0]
    assert bass_join(b=lambda t: 4 <= t < 30)["swap"] is None                      # it had some, and has none where it should take over
    assert abs(j["cost"] - bass_join()["cost"]) < 1e-6                             # (a fact, not a fault)
    assert bass_join(b=lambda t: t >= 48, swap=8)["swap"] == 8                     # you said so


def test_an_ending_without_bass_hands_it_over_sooner():
    j = bass_join(a=lambda t: t < 160 + 16)                                        # gone from bar 8 of the overlap
    assert j["swap"] == 8 and "the first has no bass" in " ".join(w["say"] for w in j["why"])
    assert bass_join(a=lambda t: t < 150)["swap"] == 0
    assert bass_join(a=lambda t: t < 150, b=lambda t: t >= 16)["swap"] == 8        # as soon as there is any
    assert bass_join(a=lambda t: t < 160 + 40)["swap"] == 16                       # (only lost after the usual line: no change)
    j = bass_join(a=lambda t: t < 100, b=lambda t: t > 100)
    assert j["swap"] == 16 and not any(w["what"] == "bass" for w in j["why"])      # nobody has any: nothing to say


def test_bars_that_go_round_count_as_they_are_heard():
    loop = {"side": "b", "from": 0, "bars": 8, "times": 3}
    assert bass_join(b=lambda t: t >= 16, loop=loop)["swap"] == 24                 # its bar 8 is heard at bar 24


# ------------------------------------------------------------------ do they suit each other

def look(angle, family, scale=(0.3, 0.6)):
    """A fingerprint so many degrees from the first one's."""
    import base64
    v = np.zeros(1280, np.float16)
    v[0], v[1] = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    return dict(print=base64.b64encode(v.tobytes()).decode(), family=family, scale=list(scale))


@pytest.fixture
def styled(monkeypatch):
    """The style hint on: it is off until it has passed by ear."""
    monkeypatch.setattr(N, "STYLE", 0.1)


def test_the_style_hint_is_off_for_now():
    F = crate(dict(style=look(0, "Jazz")), dict(style=look(85, "Pop")), dict(style=look(5, "Jazz")))
    far, near = (evaluate(F, [1, n])["joins"][0] for n in (2, 3))
    assert far["style"] == "far" and far["cost"] == near["cost"] and not any(w["what"] == "style" for w in far["why"])


def test_the_style_hint(styled):
    F = crate(dict(style=look(0, "Jazz")), dict(style=look(20, "Pop")), dict(style=look(60, "Pop")), dict(style=look(85, "Pop")),
              dict(style=look(85, "Jazz")), dict(style=look(85, None)), dict())
    j = {n: evaluate(F, [1, n])["joins"][0] for n in range(2, 8)}
    assert [j[n]["style"] for n in range(2, 8)] == ["close", "different", "far", "different", "different", None]
    assert [w["say"] for w in j[4]["why"] if w["what"] == "style"] == ["the styles are far apart"]
    assert all(not any(w["what"] == "style" for w in j[n]["why"]) for n in (2, 3, 5, 6, 7))
    assert j[4]["cost"] - j[3]["cost"] == pytest.approx(N.STYLE, abs=1e-3) and j[4]["word"] == "Easy"
    quiet = crate(dict(style=look(0, "Jazz")), dict(style=look(85, "Jazz")))       # the same family, but drums on one side only
    for r in quiet[2]["ins"]:
        r["drums"] = 0.0
    assert evaluate(quiet, [1, 2])["joins"][0]["style"] == "far"


def test_style_never_outweighs_a_clash(styled):
    far, near = look(85, "Pop"), look(5, "Jazz")
    F = crate(dict(style=look(0, "Jazz")), dict(style=far), dict(style=near, key=6), dict(style=near, bpm=129.0, key=0))
    r = {n: evaluate(F, [1, n], dict(key=0))["joins"][0]["cost"] for n in (2, 3, 4)}
    assert r[2] < r[4] < r[3] and N.STYLE < min(N.FIFTHS[2:]) / 3
    assert after(F, 1, [2, 3], dict(key=0))[0]["track"] == 2


# ------------------------------------------------------------------ thin in the middle

def quiet(until, by=-10.0, start=0):
    """A song's level by the second: so many dB down before `until`."""
    return lambda t: by if start <= t < until else 0.0


def thin(j):
    return [w for w in j["why"] if w["what"] == "thin"]


def test_a_dip_must_last_and_be_under_both_sides():
    from digitalcrate.mixtape.blends import worst_dip
    lv = np.zeros(16)
    lv[6:8] = -12                                                                   # a break of two bars is music
    assert worst_dip(lv, np.array(0.0), np.array(0.0))[0] == 0
    lv[6:10] = -12
    d, at = worst_dip(lv, np.array(0.0), np.array(0.0))
    assert d == 12 and 6 <= at < 10
    assert worst_dip(lv, np.array(0.0), np.array(-12.0))[0] == 0                    # into a song that quiet, it is no hole


def test_two_full_songs_make_no_hole():
    j = evaluate(crate((120, 0), (120, 0)), [1, 2])["joins"][0]
    assert j["dip"]["level"] < 2.5 and not thin(j) and j["into"] == 0                # nor is the intro skipped


def test_the_new_songs_full_part_lands_as_the_old_one_leaves():
    F = crate((120, 0), dict(level=quiet(32)))                                      # 16 quiet bars, then all of it
    j = evaluate(F, [1, 2])["joins"][0]
    there = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=j["out"], into=0, bars=j["bars"])])["joins"][0]
    assert 0 < j["into"] <= 12 and j["dip"]["level"] < 4 and there["dip"]["level"] > 6
    assert thin(there)[0]["say"] == "thin in the middle: the second is still in its quiet intro" and there["dip"]["who"] == "b"
    assert there["cost"] > j["cost"] + 0.3 and sum(w["cost"] for w in there["why"]) == pytest.approx(there["cost"], abs=0.01)


def test_a_quiet_passage_in_both_songs_is_not_a_fault():
    F = crate(dict(level=lambda t: -10.0 if t > 130 else 0.0), dict(level=quiet(120)))
    j = evaluate(F, [1, 2])["joins"][0]
    assert not thin(j) and j["dip"]["level"] < 3


def test_where_nothing_avoids_it_it_is_said_and_it_weighs():
    F = crate(dict(level=lambda t: -14.0 if 120 < t else 0.0), (120, 0), dict(level=lambda t: -14.0 if t < 110 else 0.0))
    ends = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=60, into=0, bars=16)])["joins"][0]     # out of a song that has gone quiet
    assert thin(ends) == [] or ends["dip"]["who"] == "a"
    j = evaluate(F, [2, 3], joins=[dict(a=2, b=3, out=100, into=40, bars=16)])["joins"][0]
    assert thin(j) and thin(j)[0]["cost"] > 0.4 and thin(j)[0]["size"] in ("some", "big")
    better = evaluate(F, [2, 3], joins=[dict(a=2, b=3, out=100, into=48, bars=16)])["joins"][0]
    assert better["dip"]["level"] < j["dip"]["level"]


def test_without_the_bands_nothing_is_claimed():
    F = crate((120, 0), (120, 0))
    F[2]["rows"]["bands"] = None
    j = evaluate(F, [1, 2])["joins"][0]
    assert j["dip"] is None and not thin(j)


def test_the_highs_have_a_hole_of_their_own():
    F = crate((120, 0), (120, 0))
    R = F[2]["rows"]["bands"]
    R[2] = [-40.0 if i < 24 else v for i, v in enumerate(R[2])]
    j = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=96, into=0, bars=16)])["joins"][0]
    assert j["dip"]["highs"] and j["dip"]["high"] > 10 and thin(j)[0]["say"].startswith("dull in the middle")


# ------------------------------------------------------------------ chords and voices at once

def test_which_chords_rub():
    from digitalcrate.mixtape.clutter import CLASH, NONE, up
    c = lambda n: NAMES.index(n.rstrip("m")) + 12 * n.endswith("m")
    rub = lambda a, b: CLASH[c(a), c(b)]
    assert rub("C", "C") == rub("C", "Am") == rub("C", "G") == rub("C", "Em") == 0               # one key, a note in common
    assert 0 < rub("F", "Gm") < rub("C", "Cm") < rub("C", "Bb".replace("Bb", "A#m")) <= 1
    assert rub("C", "C#") == rub("C", "F#") == rub("B", "C") == 1 and (CLASH == CLASH.T).all()
    assert (CLASH[NONE] == 0).all() and up(np.array([11, 23, NONE]), 2).tolist() == [1, 13, NONE]


def test_chords_that_clash_are_found_said_and_kept_away_from():
    """The second song starts on chords a semitone off for 24 bars, then goes with the first; its key is said to be the same all along."""
    def second(bad):
        chs = chords(1, 0, bad, 2.0) + chords(0, bad, 240, 2.0) if bad else chords(0, 0, 240, 2.0)
        f = song(2, 120, 0, chs=chs)[1]
        for r in f["ins"]:
            r["key"] = dict(f["key"]["end"])
        return f
    one = song(1, 120, 0)[1]
    fine, bad = (evaluate({1: one, 2: second(b)}, [1, 2], dict(key=0))["joins"][0] for b in (0, 48.0))
    assert fine["clutter"] is None and fine["cost"] < bad["cost"]
    at = [w for w in evaluate({1: one, 2: second(48.0)}, [1, 2], dict(key=0), joins=[dict(a=1, b=2, out=80, into=8, bars=16, blend="slow")])["joins"][0]["why"] if w["what"] == "clutter"]
    assert at and "chords clash" in at[0]["say"] and 0.1 < at[0]["cost"] <= 0.12                 # (a light touch: it chooses between places as good)
    past = evaluate({1: one, 2: second(24.0)}, [1, 2], dict(key=0))["joins"][0]
    assert past["into"] > fine["into"] and past["cost"] < bad["cost"]                             # (12 bars of it: it comes in later, past them)
    assert evaluate({1: one, 2: second(48.0)}, [1, 2])["joins"][0]["cost"] <= bad["cost"]


def test_two_voices_at_once_are_pointed_out():
    n = 120
    sings = lambda a, z: [float(a <= i < z) for i in range(n)]
    F = crate(dict(bpm=120, voice=sings(90, 100)), dict(bpm=120, voice=sings(4, 14)))
    j = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=88, into=0, bars=16)])["joins"][0]
    assert 4 <= j["clutter"]["from"] <= 7 and 8 < j["clutter"]["to"] <= 12 and 0.1 < j["clutter"]["share"] < 0.6
    assert j["clutter"]["what"] == "voices"
    assert "clutter" not in {w["what"] for w in j["why"]}                                        # (what two voices cost is in the place)


# ------------------------------------------------------------------ a beat that holds

def test_a_beat_that_falls_apart_as_it_takes_over_costs():
    k = np.ones(120)
    k[10:22] = 0.05
    F = crate((120, 0), (120, 0), (120, 0))
    d = song(3)[0]
    d["beat"]["alike"] = k[:len(d["beat"]["alike"])].tolist()
    F[3] = dict(derive(d), id=3, title="Song 3", style=None)
    assert F[3]["rows"]["stumble"][14] == 1 and F[3]["rows"]["stumble"][40] == 0 and F[3]["rows"]["beat"][14] == 1
    said = lambda b, into: {w["what"]: w for w in evaluate(F, [1, b], joins=[dict(a=1, b=b, out=88, into=into, bars=16)])["joins"][0]["why"]}.get("beat")
    assert said(3, 0)["say"] == "the second's beat falls apart as it takes over" and said(3, 0)["cost"] > 0.2 and said(2, 0) is None and said(3, 24) is None
    out = {w["what"]: w for w in evaluate(F, [3, 1], joins=[dict(a=3, b=1, out=8, into=0, bars=16)])["joins"][0]["why"]}
    assert out["beat"]["say"] == "the first's beat falls apart before it has left"
    from digitalcrate.mixtape import steady
    s, g = np.ones(24), np.ones(24)
    both = steady.heard((s, g), (s, g), np.r_[np.ones(16), np.zeros(8)], np.r_[np.ones(16) * 0.5, np.ones(8)])[0]
    assert (both[:16] == 0).all() and (steady.heard((s, g * 0), (s, g * 0), g, g)[0] == 0).all()  # both alike; and no drums: nothing to hold


# ------------------------------------------------------------------ the kinds of transition, and your own

def test_three_kinds_are_offered_by_the_rule():
    from digitalcrate.mixtape.choose import styles
    f = dict(old=True, new=True, meets=True, trust=0.9, sing=False, clash=False, by_hand=False, jump=False, strong=False)
    first = lambda **k: [x for x, _ in styles(dict(f, **k))]
    assert first() == ["slow", "filter", "cut"] and first(clash=True) == first(sing=True) == ["slow", "filter", "echo"] and first(clash=True, strong=True)[0] == "filter"
    assert first(meets=False) == ["echo", "cut", "fade"] and first(old=False, new=False)[0] == first(new=False)[0] == "fade"
    assert first(trust=0.2)[0] == "echo" and first(by_hand=True)[0] == "slow" and first(jump=True)[:2] == ["slow", "cut"]
    F = crate((120, 0), (122, 0), (90, 0), dict(bpm=None), (60, 6), (75, 0))
    j = evaluate(F, [1, 2])["joins"][0]
    assert [s["blend"] for s in j["styles"]] == ["slow", "filter", "cut"] and j["blend"] == "slow" and j["styles"][0]["bars"] == j["bars"]
    assert j["styles"][1]["bars"] == 16 and j["styles"][2] == dict(blend="cut", bars=None, word="Easy", say=j["styles"][2]["say"]) and not j["chosen"]
    asked = evaluate(F, [1, 2], joins=[dict(a=1, b=2, blend="fade")])["joins"][0]
    assert asked["blend"] == "fade" and [s["blend"] for s in asked["styles"]] == ["slow", "filter", "cut", "fade"]      # (yours, after the three)
    assert asked["on"] and asked["chosen"] and asked["tempo"]["meet"]
    # (songs that can't be matched stay off the beat whatever you choose)
    apart = evaluate(F, [1, 3], joins=[dict(a=1, b=3, blend="cut")])["joins"][0]
    assert apart["word"] == N.OFF and apart["chosen"] and not evaluate(F, [1, 3])["joins"][0]["chosen"]
    row = evaluate(F, [1, 3, 2, 3 + 3])["joins"]
    assert [x["blend"] for x in row if not x["on"]][:2] == ["echo", "cut"]                       # (not the same effect twice running)


def test_a_long_fade_is_on_the_beat_where_the_two_can_meet():
    """It used to go by the clock whatever the songs were: two beats ran side by side, though 106 and 109.3 are easily brought together."""
    from digitalcrate.mixtape.plan import judge
    from digitalcrate.mixtape.timeline import timeline
    F = crate((106, 0), (109.3, 0), (90, 0), dict(bpm=None))
    fade = lambda a, b, **x: judge(F, [a, b], joins=[dict(a=a, b=b, blend="fade", **x)])["joins"][0]      # noqa: E731
    j = fade(1, 2)
    assert j["blend"] == "fade" and j["on"] and j["word"] != N.OFF and j["bars"] >= 16 and j["secs"] is None
    assert 106 <= j["tempo"]["meet"] <= 109.3 and j["room"]["bars"]
    assert fade(1, 2, bars=32)["bars"] == 32 and fade(1, 2, out=60, into=8, bars=24)["out"] == 60      # (shaped like any other on the beat)
    st = evaluate(F, [1, 2], joins=[dict(a=1, b=2, blend="fade")])
    T = timeline(st, F)
    s, e = (T["joins"][0][k]["sec"] for k in ("start", "end"))
    old, new = (np.array([m[3] for m in x["markers"] if m[0] is not None and s - 0.01 <= m[3] <= e + 0.01]) for x in T["songs"])
    assert len(new) >= 16 and all(np.abs(old - v).min() < 0.005 for v in new)                          # every bar line on one of the other's
    for a, b in ((1, 3), (1, 4)):                                                                      # too far apart; no beat: by the clock, as ever
        x = fade(a, b)
        assert not x["on"] and x["bars"] is None and x["secs"] >= N.FADE_S[0] and x["word"] == N.OFF


def test_a_join_shaped_in_part_keeps_the_rest_and_fits_the_songs():
    from digitalcrate.mixtape.plan import judge
    F = crate((120, 0), (122, 0), (121, 0))
    plain = judge(F, [1, 2, 3])["joins"]
    j = plain[0]
    assert j["by"] == "suggested" and j["suggested"] == {k: j[k] for k in ("out", "into", "bars", "blend", "swap")}
    assert j["room"]["out"][0] <= j["out"] <= j["room"]["out"][1] and j["room"]["bars"][0] == 4 <= j["bars"] <= j["room"]["bars"][1]
    first = lambda *js: judge(F, [1, 2, 3], joins=[dict(a=1, b=2, **x) for x in js])["joins"][0]
    x = first(dict(out=60))
    assert (x["out"], x["into"], x["bars"], x["by"]) == (60, j["into"], j["bars"], "you") and x["suggested"] == j["suggested"]
    x = first(dict(bars=8))
    assert (x["out"] + 8, x["into"], x["bars"]) == (j["out"] + j["bars"], j["into"], 8)
    assert first(dict(bars=13))["bars"] == 13 and first(dict(bars=-3))["bars"] == 4
    most = first(dict(bars=10 ** 6))
    assert most["bars"] % 4 == 0 and most["bars"] > 64 and most["out"] >= 0      # (as long as both songs last)
    n = len(F[1]["bars"]) - 1
    x = first(dict(out=10 ** 6, into=-50))
    assert (x["out"] + x["bars"], x["into"]) == (n, 0)
    x = first(dict(into=10 ** 6))
    nxt = judge(F, [1, 2, 3], joins=[dict(a=1, b=2, into=10 ** 6)])["joins"][1]
    assert x["into"] + x["bars_b"] == nxt["out"] - N.STAY == x["room"]["into"][1] + x["bars_b"]     # as far as the next join lets it
    assert first(dict(swap=99))["swap"] == j["bars"] and first(dict(swap=None))["swap"] is None
    both = judge(F, [1, 2, 3], joins=[dict(a=1, b=2, into=60, bars=16), dict(a=2, b=3, out=20, into=0)])["joins"]
    assert both[0]["into"] == 60 and both[1]["out"] == 60 + 16 + N.STAY                             # (the later one gives way)
    apart = judge(F, [1, 3, 2], joins=[dict(a=1, b=2, out=60)])["joins"]
    assert all(x["by"] == "suggested" for x in apart)
    free = crate((120, 0), dict(bpm=None), (90, 0))
    for x in judge(free, [1, 2, 3], joins=[dict(a=1, b=2, out=5000, into=5000), dict(a=2, b=3, bars=8, out=-1)])["joins"]:
        assert not x["on"] and x["by"] == "you" and x["room"]["bars"] is None


def test_a_join_grows_from_either_end_as_far_as_both_songs_go():
    from digitalcrate.mixtape.plan import judge
    F = crate((120, 0), (122, 0), (121, 0))
    n = [len(F[t]["bars"]) - 1 for t in (1, 2, 3)]
    one = lambda order=(1, 2), at=0, **x: judge(F, list(order), joins=[dict(a=1, b=2, **x)])["joins"][at]
    # slid, so that it lies late in the old song: it was offered no more than what is left of that, wherever it might begin
    j = one(out=n[0] - 24, into=10, bars=24)
    r = j["room"]
    assert (j["out"], j["into"], j["bars"]) == (n[0] - 24, 10, 24) and r["end"] == [4, 24] and r["stop"]["end"] == "a"
    assert r["start"] == [4, min(n[0], n[1] - 10)] and r["bars"] == r["start"] and r["start"][1] > 64
    # its start earlier: the old song's end of it and the bar the new one comes in at stay
    for m in (28, 48, 72, r["start"][1]):
        x = one(out=n[0] - m, into=10, bars=m)
        assert (x["out"], x["into"], x["bars"], x["bars_b"]) == (n[0] - m, 10, m, m), m
    # its end later: the start stays; and then the new song is what runs out
    j = one(out=20, into=n[1] - 40, bars=16)
    assert j["room"]["end"] == [4, 40] and j["room"]["stop"] == dict(start="a", end="b")
    x = one(out=20, into=n[1] - 40, bars=40)
    assert (x["out"], x["into"], x["bars"]) == (20, n[1] - 40, 40)
    # the joins either side are in the way, not the songs
    js = [dict(a=1, b=2, out=n[0] - 16, into=0, bars=16), dict(a=2, b=3, out=60, into=0, bars=16)]
    p, q = judge(F, [1, 2, 3], joins=js)["joins"]
    assert p["room"]["start"][1] == 60 - N.STAY and p["room"]["stop"]["start"] == "after"
    assert q["room"]["start"][1] == 60 + 16 - (16 + N.STAY) and q["room"]["stop"]["start"] == "before"
    # bars that go round do so in fours
    assert one(out=n[0] - 40, into=0, bars=30, blend="loop")["bars"] in (28, 32)


# ------------------------------------------------------------------ songs kept apart

def test_no_order_puts_two_songs_together_that_you_keep_apart():
    r = np.random.default_rng(5)
    touching = lambda o, apart: [x for x in zip(o[:-1], o[1:]) if set(x) in [set(p) for p in apart]]
    for n, k, extra in ((8, 8, {}), (8, 12, dict(everything=True)), (14, 20, dict(first=3, last=9)), (95, 200, {})):
        F = many(n, n)
        apart = [[int(v) for v in r.choice(np.arange(1, n + 1), 2, replace=False)] for _ in range(k)]
        a = suggest(F, apart=apart, **extra)
        assert not touching(a["order"], apart) and sorted(a["order"] + [x["track"] for x in a["not_placed"]]) == sorted(F)
        assert a == suggest(F, apart=[p[::-1] for p in apart[::-1]], **extra) and len(a["order"]) > 0.6 * n
    F = crate((120, 0), (121, 0), (122, 0))
    free = suggest(F)["order"]
    assert suggest(F, apart=[]) == suggest(F) and suggest(F, apart=[[free[0], free[2]]])["order"] == free      # (they weren't neighbors)
    split = suggest(F, apart=[free[:2], free[1:]])
    assert len(split["order"]) == 2 and [(x["track"], x["fact"], sorted(x["apart"])) for x in split["not_placed"]] == [(free[1], "apart", sorted((free[0], free[2])))]
    alone = suggest(F, first=1, last=2, apart=[[1, 2], [1, 3]])
    assert not touching(alone["order"], [[1, 2], [1, 3]])
    with pytest.raises(ValueError, match="locked to"):
        suggest(F, locks=[[1, 2]], apart=[[2, 1]])


# ------------------------------------------------------------------ long lists

def many(n, seed=0):
    r = np.random.default_rng(seed)
    return crate(*(dict(bpm=float(r.uniform(112, 128)), key=int(r.integers(12)), energy=float(r.uniform(0.3, 0.7))) for _ in range(n)))


def test_only_the_joins_of_an_order_are_scored_and_the_same_as_among_all():
    F = many(12)
    F[13] = song(13, bpm=None)[1]
    order, joins = [5, 3, 13, 1, 9, 2, 12, 7], [dict(a=3, b=5, bars=8), dict(a=1, b=9, bars=16)]
    S = [F[t] for t in sorted(order)]
    at = {f["id"]: i for i, f in enumerate(S)}
    near = [(at[a], at[b]) for a, b in zip(order[:-1], order[1:])]
    some, every = Table(S, Limits(), joins, near), Table(S, Limits(), joins)
    for a, b in near:
        assert np.array_equal(some.on[a, b], every.on[a, b]) and np.array_equal(some.off[a, b], every.off[a, b])
        assert some.join(a, b) == every.join(a, b)
    assert set(some.shaped) == {(at[1], at[9])} and np.isinf(some.on[near[0][::-1]]).all()


def test_a_long_list_is_searched_in_parts_as_well_as_whole(monkeypatch):
    from digitalcrate.mixtape import order as O
    r = np.random.default_rng(3)
    p = r.uniform(size=(100, 3))
    W = np.sqrt(((p[:, None] - p[None]) ** 2).sum(2)) + 0.3 * r.uniform(size=(100, 100))
    np.fill_diagonal(W, 0)
    cost, best = Search(W).run()[0]
    assert sorted(best) == list(range(100)) and cost == pytest.approx(Search(W).cost(best)) and Search(W).run()[0] == (cost, best)
    monkeypatch.setattr(O, "FULL", 1000)
    assert cost < 1.03 * Search(W).run()[0][0]


def test_pins_and_locks_hold_in_a_long_list():
    F = many(95)
    r = suggest(F, first=50, last=3, places={20: 40}, locks=[[7, 80], [80, 11]])
    o = r["order"]
    assert len(o) == 95 and o[0] == 50 and o[-1] == 3 and o[40] == 20 and o[o.index(7):o.index(7) + 3] == [7, 80, 11]
