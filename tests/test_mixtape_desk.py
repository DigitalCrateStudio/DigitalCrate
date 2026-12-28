"""A join's controls and its takes (mixtape/desk.py): the usual one sounds as ever, every other begins and ends with one whole song."""
import json

import numpy as np
import pytest

from digitalcrate import config as C
from digitalcrate.mix.ssmap import _load
from digitalcrate.mixtape import choose, desk as D, numbers as N, parts as X, pictures, preview as P, web as W
from tests.test_mixtape_parts import HZ, heard, join, tones
from tests.test_mixtape_web import lib, sounds, state  # noqa: F401  (fixtures)

SR = C.SR
engine = pytest.mark.skipif(_load() is None, reason="no C++ compiler: the pitch-held engine can't be built")
WHOLE = ("slow", "xfade", "eq", "bassline", "filter", "fade", "loop")
NOISE = np.random.default_rng(2).normal(size=(2, 2, 40 * SR)).astype(np.float32) * 0.1


def whole(blend, bars=16, a=NOISE[0], b=NOISE[1], **own):
    """A join of whole songs from 4 to 36 s, as preview.sides() gives it."""
    echo = blend == "echo"
    return dict(a=a, b=b, secs=40.0, over=(20.0, 20.0) if echo else (4.0, 36.0), swap=None if blend in ("fade", "filter") or echo else (19.0, 21.0), turn=(16.0, 20.0), phrase=20.0, bars=bars,
                beat=0.5, beats=dict(a=np.arange(0, 36, 0.5)), join=dict(blend=blend, bass=blend in ("slow", "eq", "xfade", "bassline", "loop"), **own))


def rms(y, a, b):
    return float(np.sqrt((y[:, int(a * SR):int(b * SR)] ** 2).mean()))


# ------------------------------------------------------------------ the usual one, and the takes of whole songs

@pytest.mark.parametrize("blend", [*WHOLE, "echo"])
def test_the_usual_one_through_the_controls_sounds_as_it_always_did(blend):
    p = whole(blend)
    if blend != "echo":
        x, y = P.mix(p), D.mix(p)
        assert rms(x - y, 5, 35) < 10 ** (-55 / 20) * rms(x, 5, 35)
        old, new = P.volumes(p, np.linspace(0, 40, 400))
        c = D.curves(p, np.linspace(0, 40, 400))
        assert np.allclose(c["old"], old, atol=0.02) and np.allclose(c["new"], new, atol=0.02)
    assert not D.moved(p) and D.moved(whole(blend, take=1)) and D.moved(whole(blend, deck=dict(x=dict(at=0.1))))
    assert D.say(blend, 0) is None


@pytest.mark.parametrize("blend", WHOLE)
def test_every_take_begins_with_the_one_song_and_ends_with_the_other(blend):
    said, before = set(), None
    for take in (*range(1, 13), 411, D.MOST):
        c = D.curves(whole(blend, take=take))
        t, i = c["t"], (c["t"] > 4) & (c["t"] < 36)
        assert set(c["v"]) == set(D.controls(blend)) and all(np.isfinite(v).all() and v.min() >= 0 and v.max() <= 1 for v in c["v"].values()), take
        assert (c["old"][t <= 4] == 1).all() and (c["new"][t <= 4] == 0).all() and (c["old"][t >= 36] == 0).all() and (c["new"][t >= 36] == 1).all(), take
        assert all((v[t < 4] == (0 if k[1:] in ("hp", "lp") else 1)).all() for k, v in c["v"].items() if k[0] == "a"), take
        assert all((v[t >= 36] == (0 if k[1:] in ("hp", "lp") else 1)).all() for k, v in c["v"].items() if k[0] == "b"), take
        assert max(np.abs(np.diff(v[i])).max() for v in c["v"].values()) < 0.2, take         # (a step of 3 ms: nothing jumps)
        assert np.maximum(c["old"], c["new"])[i].min() > 0.45, take                              # there is always one of them
        now = {k: v[i][::200].round(2).tolist() for k, v in c["v"].items()}
        assert now != before or take > 12, take                                                             # never twice the same in a row
        before = now
        said.add(D.say(blend, take))
        assert D.say(blend, take) == D.say(blend, take) and D.say(blend, take)
    assert len(said) >= (4 if blend == "fade" else 5)


@pytest.mark.parametrize("blend", WHOLE)
def test_no_take_falls_into_a_hole_or_clicks(blend):
    plain, usual = max(np.abs(np.diff(NOISE[k], axis=1)).max() for k in (0, 1)), D.mix(whole(blend))
    for take in (1, 2, 3, 4, 5, 6):
        y = D.mix(whole(blend, take=take))
        lv = [20 * np.log10(rms(y, s, s + 1) / 0.1) for s in np.arange(4, 36)]
        assert min(lv) > -9 and max(lv) < 2.5, (take, min(lv), max(lv))
        assert np.abs(np.diff(y, axis=1)).max() < 1.8 * plain, take
        assert rms(y - usual, 0, 3.99) < 0.006 and rms(y - usual, 37, 40) < 0.006, take                  # (a low cut that is open turns the lowest a little)


def test_one_bass_at_a_time_in_every_take():
    t = np.linspace(4.5, 35.5, 2000)
    for blend in ("slow", "xfade", "eq", "bassline", "loop", "filter"):
        for take in range(1, 13):
            q = whole(blend, take=take)
            old, new = (lo * v for lo, v in zip(D.lows(q, t), D.volumes(q, t)))
            assert (np.minimum(old, new) > 0.5).mean() < 0.12 and (np.maximum(old, new) < 0.1).mean() < 0.12, (blend, take)


def test_a_take_stretches_with_the_join():
    for take in (1, 4):
        a, b = whole("bassline", take=take), whole("bassline", take=take)
        b.update(over=(4.0, 20.0), swap=(11.0, 13.0), secs=24.0, a=NOISE[0][:, :24 * SR], b=NOISE[1][:, :24 * SR])
        x, y = (D.curves(p, p["over"][0] + np.linspace(0.1, 0.9, 9) * (p["over"][1] - p["over"][0]))["v"]["x"] for p in (a, b))
        assert np.allclose(x, y, atol=0.03), take


# ------------------------------------------------------------------ what you move

def test_a_control_that_is_moved_moves_its_part_of_the_sound_and_no_more():
    t = np.arange(40 * SR) / SR
    f, zero = dict(low=50, mid=1000, high=9000), np.zeros((2, 40 * SR), np.float32)
    one = np.stack([sum(np.sin(2 * np.pi * v * t) for v in f.values())] * 2).astype(np.float32) * 0.2

    def db(y, s):
        w = slice(int(s * SR), int((s + 0.5) * SR))
        return {k: 20 * np.log10(2 * abs(np.mean(y[0][w] * np.exp(-2j * np.pi * v * t[w]))) / 0.2 + 1e-4) for k, v in f.items()}
    get = lambda deck, a=one, b=zero: D.mix(whole("eq", a=a, b=b, deck=deck))
    plain, less = get({}), get(dict(ah=dict(at=0.2)))
    was, now = db(plain, 10), db(less, 10)
    assert now["high"] < was["high"] - 7 and abs(now["mid"] - was["mid"]) < 1.5 and abs(now["low"] - was["low"]) < 0.5
    assert np.abs(less - plain)[:, :4 * SR - 200].max() < 1e-4                             # before it: untouched
    new = get(dict(bh=dict(at=0.2)), zero, one)
    assert db(new, 30)["high"] < -7 and abs(db(new, 37)["high"]) < 0.3                                # and after it whole again
    for at in (1, 0):
        c = D.curves(whole("slow", deck=dict(x=dict(at=at))), np.array([3.9, 20.0, 36.1]))
        assert c["old"][0] == 1 and c["new"][0] == 0 and c["old"][-1] == 0 and c["new"][-1] == 1
        assert (c["new"][1] > c["old"][1] + 0.5) == (at > 0) and c["v"]["x"][1] == at          # held there, and still all of the old song before it and all of the new one after


def test_what_was_played_is_heard_where_it_was_played_and_then_the_take_goes_on():
    p, t = whole("slow", take=2, deck=dict(x=[[0.25, 0.8], [0.4, 0.2]])), 4 + 32 * np.array([0.1, 0.2501, 0.325, 0.3999, 0.9])
    c, plain = D.curves(p, t)["v"]["x"], D.curves(whole("slow", take=2), t)["v"]["x"]
    assert c[1:4] == pytest.approx([0.8, 0.5, 0.2], abs=0.02) and c[[0, 4]] == pytest.approx(plain[[0, 4]], abs=1e-6)
    held = D.curves(whole("slow", deck=dict(x=[[0, 0], [1, 0]])), np.array([20.0, 35.9999, 36.1]))   # kept back all the way: the new one still arrives
    assert held["new"][0] == 0 and held["old"][-1] == 0 and held["new"][-1] == 1


def test_moves_are_checked():
    assert D.checked(dict(x=dict(at=0.123456), al=dict(at=3, auto=[[0, 0], [1, 2]]), bh=dict(at=0, auto=None), bl=0.2)) == dict(x=dict(at=0.1235), al=dict(at=1, auto=[[0, 0], [1, 1]]), bh=dict(at=0))
    assert D.checked(dict(drums=[[0, 0.5], [2, -1]])) == dict(drums=[[0, 0.5], [1, 0]])
    for bad in ([], dict(z=1), dict(x="1"), dict(x=True), dict(x=dict(at=float("nan"))), dict(x=dict(at=1, auto=[[0, 1]])), dict(x=dict(at=1, to=2)), dict(x={}), dict(x=[]), dict(x=[[0, 1]]), dict(x=[[0.5, 1], [0.2, 1]]), dict(x=[[0, 1], [1]]), dict(x=[[0, None], [1, 1]]),
                dict(x=[[i / D.POINTS, 0.5] for i in range(D.POINTS + 1)])):
        with pytest.raises(ValueError, match="the moves of a join"):
            D.checked(bad)


# ------------------------------------------------------------------ songs taken apart, and the echo

@pytest.mark.parametrize("blend", [k for k in N.STEMS if k not in D.ONE_WAY])
def test_every_take_in_parts_has_one_voice_and_one_bass_and_leaves_no_part_behind(blend):
    said, places = set(), []
    for take in range(1, 9):
        for bars in (8, 16, 32):
            H = X.lines(blend, bars, take=take)
            p = dict(join=dict(hand=H, blend=blend, take=take), over=(10.0, 10.0 + 2 * bars), bars=bars, beat=0.5)
            t = np.linspace(8, 12 + 2 * bars, 3000)
            G = X.gains(p, t)
            for part in X.PARTS:
                a, b = G[part]
                assert (a[t < 10 - X.CUT_S] == 1).all() and (b[t > 10 + 2 * bars] == 1).all() and (b[t < 10 - X.CUT_S] == 0).all() and (a[t > 10 + 2 * bars] == 0).all(), (take, part)
                assert part not in ("voice", "bass") or (np.minimum(a, b) > 0.05).mean() < 0.02, (take, part)
        places.append(json.dumps(H))
        said.add(D.say(blend, take, True))
    assert len(set(places)) >= 3 and None not in said
    assert X.lines(blend, 16, take=0) == X.lines(blend, 16)


@engine
def test_the_drums_open_on_the_drop_whoever_has_them():
    rng, seen = np.random.default_rng(1).standard_normal(SR * 300).astype(np.float32) * 0.1, 0

    def noise(track, a, b):
        y = np.zeros((8, int(round((b - a) * SR))), np.float32)
        y[6:] = P._cut(rng[None], int(round(a * SR)), int(round(b * SR)))
        return y
    for who in ("BBBA", "ABAB", "BAAB", "AABB", "BBAB"):
        F, st = join("stems", bars=16, who=who)
        p = P.sides(st, F, 1, 2, noise)
        assert p["join"]["who"] == who
        got = X.squeeze(p)
        if not got:
            continue
        y, (_, s1, last, line), seen = P.mix(p)[0], got, seen + 1

        def share(a, b, lo, hi):
            f = [np.abs(np.fft.rfft(z[int(a * SR):int(b * SR)])) ** 2 for z in (y, p["b"][6])]
            k = np.fft.rfftfreq(2 * (len(f[0]) - 1), 1 / SR)
            return 10 * np.log10(f[0][(k > lo) & (k < hi)].sum() / f[1][(k > lo) & (k < hi)].sum())
        assert share(last - 0.5, last - 0.02, 5000, 15000) < -8 and share(last - 0.5, last - 0.02, 30, 100) < -20, who
        assert share(last + 0.05, line - 0.02, 5000, 15000) > -2 and share(last + 0.05, line - 0.02, 30, 100) < -4, who
        assert abs(share(line + 0.05, line + 1, 30, 100)) < 1.5, who
    assert seen >= 2


@engine
def test_the_faders_of_the_parts():
    F, st = join("stems", bars=16)
    p = P.sides(st, F, 1, 2, tones)
    at = int(st["joins"][0]["hand"]["voice"][0])
    plain = P.mix(p)
    p["join"] = dict(p["join"], deck=dict(voice=[[0, 0], [(at - 5) / 16, 0], [(at - 4) / 16, 1], [1, 1]]))           # the voice goes over four bars sooner
    y = P.mix(p)
    assert heard(plain, p, HZ["a"]["voice"], at - 2) > 0.85 and heard(y, p, HZ["a"]["voice"], at - 2) < 0.05 < 0.85 < heard(y, p, HZ["b"]["voice"], at - 2)
    assert all(heard(y, p, HZ[s][k], b) == pytest.approx(heard(plain, p, HZ[s][k], b), abs=0.02) for s in "ab" for k in ("music", "bass") for b in (2, at - 2))
    assert heard(y, p, HZ["a"]["voice"], -1) > 0.9 and heard(y, p, HZ["b"]["voice"], 16) > 0.9


def test_the_echo_has_other_beats():
    n, t = 40 * SR, np.arange(40 * SR) / SR
    tick = (np.sin(2 * np.pi * 2000 * t) * (np.abs(t - 19.7) < 0.01)).astype(np.float32) * 0.5
    p = lambda **own: whole("echo", a=np.stack([tick, tick]), b=np.zeros((2, n), np.float32), **own)
    for take in (1, 2, 3, 4):
        y, apart = np.abs(P.mix(p(take=take))[0]), D.echo(dict(blend="echo", take=take))["beats"] * 0.5
        first = 19.7 + apart * np.arange(1, 5)
        ring = [y[int((s - 0.02) * SR):int((s + 0.02) * SR)].max() for s in first if s > 20.02]
        between = [y[int((s + apart / 2 - 0.02) * SR):int((s + apart / 2 + 0.02) * SR)].max() for s in first if s > 20.02]
        assert min(ring[:2]) > 5 * max(between[:2]), take
    more, less = (rms(P.mix(p(deck=dict(echo=v))), 20, 24) for v in (dict(at=0.9), dict(at=0.1)))
    assert more > 1.5 * less


def test_a_long_echo_dies_away_and_the_others_are_as_they_were(monkeypatch):
    """At a feedback of 80% the filter's lift gives way (mixfx.echo_q), so that no pitch of it stays; up to 70% every take is what it was, to the bit."""
    from digitalcrate import mixfx
    hit = NOISE[0] * (np.abs(np.arange(40 * SR) / SR - 19) < 1)
    made = lambda take: P.mix(whole("echo", a=hit, b=np.zeros_like(hit), take=take))  # noqa: E731
    back = {take: D.echo(dict(blend="echo", take=take))["feedback"] for take in (0, 1, 3, 4, 6, 9, 7, 8)}
    assert back[7] == back[8] == 0.8 and max(back[k] for k in (0, 1, 3, 4, 6, 9)) == 0.7
    now = {k: made(k) for k in back}
    for k in (7, 8):                                                     # (a quarter and half a beat apart: 160 and 80 of them until the end)
        level = [rms(now[k], s, s + 2) for s in range(20, 40, 2)]
        assert all(b < a for a, b in zip(level, level[1:])) and level[-1] < 0.1 * level[0], (k, level)
    monkeypatch.setattr(mixfx, "echo_q", lambda v: mixfx.DEFAULT_Q_DB)
    assert {k: np.array_equal(now[k], made(k)) for k in back} == {k: v < 0.77 for k, v in back.items()}


# ------------------------------------------------------------------ what the page is told

def test_the_page_is_told_the_echos_filter():
    from digitalcrate.mixfx import DEFAULT_Q_DB, echo_q
    q = {take: D.live(whole("echo", take=take))[0]["echo"]["q"] for take in (0, 1, 7)}
    assert q[0] == q[1] == DEFAULT_Q_DB and q[7] == echo_q(0.8) < DEFAULT_Q_DB


def test_a_join_says_its_take_and_its_controls():
    j = join("eq", take=3, deck=dict(ah=dict(at=0.2), drums=dict(at=0.3)))[1]["joins"][0]
    assert (j["take"], j["deck"], j["controls"], j["takes"]) == (3, dict(ah=dict(at=0.2)), ["al", "am", "ah", "x", "bl", "bm", "bh"], True) and j["does"] == D.say("eq", 3) and j["by"] == "you"
    j = join("chords", take=3, deck=dict(ah=dict(at=0.2), drums=dict(at=0.3)))[1]["joins"][0]
    assert (j["take"], j["deck"], j["controls"]) == (3, dict(drums=dict(at=0.3)), list(X.PARTS)) and j["does"] == D.say("chords", 3, True)
    j = join("stems", take=3, deck=dict(drums=dict(at=0.3)))[1]["joins"][0]
    assert (j["take"], j["deck"], j["takes"], j["does"]) == (0, dict(drums=dict(at=0.3)), False, None)       # (it has its ways instead)
    j = join("cut", take=3, deck=dict(x=dict(at=0.2)))[1]["joins"][0]
    assert (j["take"], j["deck"], j["controls"], j["takes"], j["does"]) == (0, None, [], False, None)
    j = join("slow")[1]["joins"][0]
    assert (j["take"], j["deck"], j["does"]) == (0, None, None)
    assert all(D.controls(k) or k == "cut" for k in D.SHOWN) and set(D.OTHER) | {"drop", "stems"} == set(N.STEMS)
    assert all(D.say(k, 1, k in N.STEMS) for k in choose.PLAIN if k not in D.ONE_WAY)


def test_a_take_has_a_sound_and_a_picture_of_its_own(lib):  # noqa: F811
    lib.read(1, 2)
    ask = lambda **k: W.preview(dict(state=state(1, 2, joins=[dict(a=1, b=2, blend="eq", **k)]), a=1, b=2, view=True))
    seen = [ask(), ask(take=1), ask(take=2), ask(deck=dict(bh=dict(at=0.3))), ask(deck=dict(bh=dict(at=0.4)))]
    assert len({r["key"] for r in seen}) == 5
    for r in seen:
        assert set(r["view"]["desk"]) == set(D.controls("eq")) and json.loads(json.dumps(r["view"])) == r["view"]
        assert all(q[0][0] <= r["over"][0] and q[-1][0] >= r["over"][1] and all(0 <= v <= 1 for _, v in q) for q in r["view"]["desk"].values())
    with pytest.raises(ValueError, match="the moves of a join"):
        ask(deck=dict(nothing=1))
    with pytest.raises(ValueError, match="the number of a take"):
        ask(take=-1)
