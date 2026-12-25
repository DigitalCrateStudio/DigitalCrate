"""A join as sound (mixtape/preview.py): every beat where the timeline puts it, and no seam to hear, on made-up songs."""
import numpy as np
import pytest

from digitalcrate import config as C
from digitalcrate.mix.ssmap import _load
from digitalcrate.mixtape import evaluate, numbers as N, preview as P
from digitalcrate.mixtape.features import smooth_bars
from tests.test_mixtape import crate

SR = C.SR
engine = pytest.mark.skipif(_load() is None, reason="no C++ compiler: the pitch-held engine can't be built")


def click(hz):
    t = np.arange(int(0.03 * SR)) / SR
    return (np.sin(2 * np.pi * hz * t) * np.exp(-t * 250)).astype(np.float32)


def clicks(F, hz=dict(), tone=None):
    """get(track, a, b) of songs that are a click on every beat (track: its pitch), or a steady chord."""
    made = {}
    for t, f in F.items():
        n = int(f["duration"] * SR)
        y = np.zeros(n + SR, np.float32)
        if tone:
            x = np.arange(len(y)) / SR
            y += (0.1 * sum(np.sin(2 * np.pi * v * x) for v in tone)).astype(np.float32)
        else:
            c = click(hz.get(t, 1500))
            for b in np.arange(0, f["duration"], 60 / f["tempo"]["bpm"]):
                i = int(round(b * SR))
                y[i:i + len(c)] += 0.5 * c
        made[t] = np.stack([y, y])
    return lambda t, a, b: P._cut(made[t], int(round(a * SR)), int(round(b * SR)))


def late(y, beats, hz):
    """How late (ms) the click nearest each beat is, by its best match within 25 ms."""
    c, m, out = click(hz), y.mean(0), []
    for b in beats:
        i = int(round(b * SR))
        w = int(0.025 * SR)
        if i - w < 0 or i + w + len(c) > len(m):
            continue
        # (the match of its loudness, not its waves: the engine turns the phase)
        env = np.convolve(np.abs(m[i - w:i + w + len(c)]), np.ones(40) / 40, "same")
        ref = np.convolve(np.abs(c), np.ones(40) / 40, "same")
        k = np.correlate(env, ref, "valid")
        out.append((int(np.argmax(k)) - w) / SR * 1000)
    return np.array(out)


@engine
@pytest.mark.parametrize("pitch", ["held", "follows"])
@pytest.mark.parametrize("glide", [4, 8, 16])
@pytest.mark.parametrize("second", [121.0, 124.0, 129.0])
def test_every_beat_is_on_the_line(pitch, glide, second):
    F = crate((120, 0), (second, 0))
    p = P.sides(evaluate(F, [1, 2]), F, 1, 2, clicks(F, {1: 1500, 2: 2500}), glide=glide, pitch=pitch)
    a, b = late(p["a"], p["beats"]["a"][:-1], 1500), late(p["b"], p["beats"]["b"][:-1], 2500)
    assert len(a) > 60 and len(b) > 60
    assert np.abs(a).max() < 5 and np.abs(b).max() < 5
    s, e = p["over"]                                                 # and the two against each other where both play
    both = [k for k in p["beats"]["a"] if s + 0.1 < k < e - 0.1]
    assert len(both) > 50 and np.abs(late(p["a"], both, 1500) - late(p["b"], both, 2500)).max() < 5


@engine
def test_half_time_and_a_key_shift_stay_on_the_line():
    F = crate((88, 0), (172, 0))
    p = P.sides(evaluate(F, [1, 2]), F, 1, 2, clicks(F, {1: 1500, 2: 2500}))
    assert np.abs(late(p["a"], p["beats"]["a"][:-1], 1500)).max() < 5
    x = p["beats"]["b"]                                              # (the line counts two of its beats as one)
    assert np.abs(late(p["b"], np.r_[x[:-1], (x[:-1] + x[1:]) / 2], 2500)).max() < 5
    F = crate((120, 0), (124, 0))
    p = P.sides(evaluate(F, [1, 2], semis={2: 1}), F, 1, 2, clicks(F, {1: 1500, 2: 2500}))
    assert np.abs(late(p["b"], p["beats"]["b"][:-1], 2500 * 2 ** (1 / 12))).max() < 5


def level(y, secs=0.02):
    n = int(secs * SR)
    m = y[0][:len(y[0]) // n * n].reshape(-1, n)
    return 20 * np.log10(np.sqrt((m ** 2).mean(1)) + 1e-6)


@engine
def test_no_click_and_no_jump_where_processing_starts_and_ends():
    """A held chord shows any seam. Against the same with everything processed: no quieter, no louder, no rougher there."""
    F = crate((120, 0), (125, 0))
    st, get = evaluate(F, [1, 2]), clicks(F, tone=(220, 277.2, 329.6, 1318.5))
    p, w = P.sides(st, F, 1, 2, get), P.sides(st, F, 1, 2, get, whole=True)
    assert p["seams"]["a"] and p["seams"]["b"] and w["seams"] == dict(a=None, b=None)
    for k in "ab":
        at = p["seams"][k]
        i, j = int((at - 0.3) * SR), int((at + 0.3) * SR)
        near, ref = p[k][:, i:j], w[k][:, i:j]
        assert abs(level(near, 0.1) - np.median(level(p[k][:, i - SR:j + SR], 0.1))).max() < 0.7        # (dB, the chord's own beating too)
        assert np.abs(np.diff(near[0], 2)).max() < 1.3 * np.abs(np.diff(ref[0], 2)).max()               # a click is a corner, many times this
    # untouched means untouched: outside the seams it is the recording, sample for sample
    a = p["a"][0][:int((p["seams"]["a"] - 0.1) * SR)]
    y = get(1, 0, 240)[0]
    i = int(np.argmax(np.correlate(y[int(100 * SR):int(200 * SR)][::1][:SR * 100], a[:2000], "valid"))) + 100 * SR
    assert np.allclose(y[i:i + len(a)], a, atol=2e-3)


def test_a_steady_song_is_left_alone_and_a_followed_one_changes_pitch():
    F = crate((120, 0), (120, 0))
    get, st = clicks(F), evaluate(F, [1, 2])
    p, j = P.sides(st, F, 1, 2, get), st["joins"][0]
    i, n = int(round(p["over"][0] * SR)), 30 * SR
    assert np.array_equal(p["b"][:, i:i + n], get(2, j["into_s"], j["into_s"] + 30)) and p["seams"] == dict(a=None, b=None)
    F = crate((120, 0), (124, 0))
    st, get = evaluate(F, [1, 2]), clicks(F, tone=(440,))
    hz = lambda y: np.argmax(np.abs(np.fft.rfft(y * np.hanning(len(y)), 8 * len(y)))) * SR / (8 * len(y))
    p = P.sides(st, F, 1, 2, get, pitch="follows")
    m = int(np.mean(p["over"]) * SR)
    up = 1 + st["joins"][0]["tempo"]["change_a"] / 100
    assert hz(p["a"][0][m:m + SR]) == pytest.approx(440 * up, abs=0.5) and hz(p["a"][0][:SR]) == pytest.approx(440, abs=0.5)
    if _load() is not None:
        p = P.sides(st, F, 1, 2, get, pitch="held")
        assert hz(p["a"][0][m:m + SR]) == pytest.approx(440, abs=0.5)


def test_the_window_holds_the_glides_or_what_you_ask_for():
    F = crate((120, 0), (124, 0))
    st, get = evaluate(F, [1, 2]), clicks(F)
    n = {g: P.sides(st, F, 1, 2, get, glide=g, pitch="follows")["a"].shape[1] / SR for g in (4, 8, 16)}
    assert n[4] < n[8] < n[16]
    same = [P.sides(st, F, 1, 2, get, glide=g, span=20, pitch="follows") for g in (4, 16)]
    assert abs(same[0]["a"].shape[1] - same[1]["a"].shape[1]) < SR            # (the same bars, a little faster or slower between)
    p = P.sides(st, F, 1, 2, get, span=4.5, pitch="follows")
    assert p["over"][0] == pytest.approx(4.5) and p["a"].shape[1] / SR - p["over"][1] == pytest.approx(4.5, abs=0.01)


def test_blends():
    n, t = 20 * SR, np.arange(20 * SR) / SR
    bass, top = np.sin(2 * np.pi * 60 * t).astype(np.float32), np.sin(2 * np.pi * 2000 * t).astype(np.float32)
    one = np.stack([bass + top] * 2) * 0.3
    zero = np.zeros_like(one)
    j = dict(blend="xfade", bass=True)
    side = lambda a, b: dict(a=a, b=b, over=(5.0, 15.0), swap=(9.0, 11.0), beat=0.5, join=j)
    amp = lambda y, s, hz: 2 * abs(np.mean(y[0][int(s * SR):int((s + 0.5) * SR)] * np.exp(-2j * np.pi * hz * t[int(s * SR):int((s + 0.5) * SR)]))) / 0.3
    out, inn = P.mix(side(one, zero)), P.mix(side(zero, one))
    assert amp(out, 8, 60) > 0.7 and amp(out, 11.3, 60) < 0.03 and amp(inn, 8, 60) < 0.03 and amp(inn, 13, 60) > 0.9
    assert amp(out, 7.25, 2000) ** 2 + amp(inn, 7.25, 2000) ** 2 == pytest.approx(1, abs=0.03) and 0.2 < amp(inn, 7.25, 2000) < 0.6
    for blend in ("xfade", "filter", "cut", "fade"):
        out, inn = P.mix(side(one, zero), blend), P.mix(side(zero, one), blend)
        loud = lambda y, s: float(np.sqrt((y[:, int(s * SR):int((s + 1) * SR)] ** 2).mean()))      # (the low cut turns the phase of the lows)
        assert loud(out, 2) == pytest.approx(loud(one, 2), rel=0.01) and np.abs(out[:, 19 * SR:]).max() < 0.02           # one before, the other after
        assert loud(inn, 17) == pytest.approx(loud(one, 17), rel=0.01) and np.abs(inn[:, :4 * SR]).max() < 1e-3
        assert np.abs(np.diff(P.mix(side(one, one), blend)[0])).max() < 0.35 and out.shape == (2, n)
    dull = P.mix(side(one, zero), "filter")
    assert amp(dull, 9.7, 60) < 0.05 < amp(dull, 9.7, 2000)                                                           # it thins out from the bottom


def test_the_echo_out_sinks_and_rings_on():
    n, t = 24 * SR, np.arange(24 * SR) / SR
    bass, top = (0.2 * np.sin(2 * np.pi * hz * t).astype(np.float32) for hz in (60, 2000))
    zero = np.zeros((2, n), np.float32)
    side = lambda a, b: dict(a=np.stack([a, a]), b=b, over=(12.0, 12.0), beat=0.4, beats=dict(a=np.arange(0, 12.01, 0.5)), join=dict(blend="echo", bass=False))
    loud = lambda y, s, w=0.25: 20 * np.log10(np.sqrt((y[0, int(s * SR):int((s + w) * SR)] ** 2).mean()) / np.sqrt(0.02) + 1e-9)
    low, high = P.mix(side(bass, zero)), P.mix(side(top, zero))
    assert np.array_equal(high[:, :4 * SR - 10], np.stack([top, top])[:, :4 * SR - 10])              # nothing before its last 4 bars
    assert loud(high, 12.3) < -3 and loud(high, 14.5) < loud(high, 12.3) - 8 and loud(high, 20) < -50
    dry, rings = P._echo(side(bass, zero))
    assert loud(dry, 11.7) == pytest.approx(-6, abs=0.7) and abs(loud(dry, 6)) < 2 and np.abs(rings[:, :int(4.2 * SR)]).max() < 1e-3
    a, b = P.lows(side(bass, zero), np.array([3.0, 8.0, 11.99]))
    assert a == pytest.approx([1, 10 ** (-3 / 20), 10 ** (-6 / 20)], abs=0.01) and (b == 1).all()
    assert np.array_equal(P.mix(side(top * 0, np.stack([top, top])))[:, 13 * SR:], np.stack([top, top])[:, 13 * SR:])       # the new one is whole from the line


def test_the_filter_sweep_takes_its_time_in_the_middle():
    from digitalcrate.mixtape.blends import band_gains, sweep
    assert sweep(np.array([0, 0.25, 0.75, 1])) == pytest.approx([20, 200, 4000, 20000])
    old, new = band_gains("filter", 16, after=2)
    assert old.shape == new.shape == (18, 3) and old[2, 2] > 0.9 and old[6, 0] < 0.05 < 0.4 < old[6, 1] and new[13, 0] > 0.9 and (new[16:] == 1).all() and (old[16:] == 0).all()


def test_joins_off_the_beat_and_a_song_read_past_its_end():
    F = crate((120, 0), (160, 0), dict(bpm=None))
    F[3]["tempo"]["bpm"] = 100.0       # (only for the clicks below)
    get = clicks(F)
    F[3]["tempo"]["bpm"] = None
    st = evaluate(F, [1, 2, 3])
    for a, b in ((1, 2), (2, 3)):
        p = P.sides(st, F, a, b, get, around=4)
        y = P.mix(p)
        assert np.isfinite(y).all() and np.abs(y[:, :SR * 4]).max() > 0.1 and np.abs(y[:, -SR * 2:]).max() > 0.1 and p["seams"] == dict(a=None, b=None)


def test_bar_lines_heard_on_a_grid_are_smoothed():
    true = 0.31 + np.arange(100) * 1.9437
    heard = np.round(true / 0.02) * 0.02
    assert np.abs(heard - true).max() > 0.009 and np.abs(smooth_bars(heard) - true)[2:-2].max() < 0.004
    d = np.full(60, 2.0)
    d[30] = 3.0                                                      # an odd bar stays one
    odd = np.r_[0, np.cumsum(d)]
    assert np.abs(smooth_bars(odd) - odd).max() < 0.002


def test_a_part_of_a_file_is_the_same_as_that_part_of_all_of_it(tmp_path):
    import soundfile as sf
    from digitalcrate.audio import decode
    rng = np.random.default_rng(0)
    sf.write(tmp_path / "a.wav", rng.uniform(-0.5, 0.5, (48000 * 6, 2)), 48000)
    y = decode(tmp_path / "a.wav")
    assert np.allclose(P.read_part(tmp_path / "a.wav", 2.0, 3.5), y[:, 2 * SR:int(3.5 * SR)], atol=1e-4)
    z = P.read_part(tmp_path / "a.wav", -1.0, 7.0)
    assert z.shape[1] == 8 * SR and not z[:, :SR].any() and not z[:, -SR + 100:].any() and np.allclose(z[:, SR:3 * SR], y[:, :2 * SR], atol=1e-4)


def test_the_numbers_for_a_preview():
    assert N.GLIDE in (4, 8, 16) and N.AROUND == 4 and 0 < N.AS_IS <= N.FOLLOWS and N.AS_IS_MS < 5


def test_bar_lines_are_moved_onto_the_hits():
    """A tracker that is late by one amount in one song and early in another: both end up on the drum."""
    from digitalcrate.mixtape.features import derive, hits_off, measure
    n, rng = 120 * SR, np.random.default_rng(3)
    y = 0.01 * rng.normal(size=n).astype(np.float32)
    c = click(120) + 0.3 * click(4000)
    hits = np.arange(0.4, 119, 0.5)
    for h in hits:
        y[int(h * SR):int(h * SR) + len(c)] += 0.6 * c
    for off in (-0.028, 0.0, 0.021):
        bars = np.round((hits[::4] - off) / 0.02) * 0.02              # (as it is heard: on a 20 ms grid)
        f = derive(measure(np.stack([y, y]), bars))
        assert np.abs(np.array(f["bars"]) - hits[::4])[1:-1].max() < 0.006 and f["hits"] > 2
    late, clear = hits_off(0.1 * rng.normal(size=22050 * 60).astype(np.float32), np.arange(0, 58, 2.0))
    assert clear == 0 and not late.any()                             # nothing struck: nothing moved


# ------------------------------------------------------------------ long overlaps

@engine
@pytest.mark.parametrize("side", ["a", "b"])
def test_bars_that_go_round_stay_on_the_line_without_a_click(side):
    F = crate((120, 0), (123, 0))
    loop = {"side": side, "from": 88 if side == "a" else 4, "bars": 4, "times": 6}
    st = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=84 if side == "a" else 80, into=0, bars=28, loop=loop)])
    p = P.sides(st, F, 1, 2, clicks(F, {1: 1500, 2: 2500}))
    for k, hz in (("a", 1500), ("b", 2500)):
        x = p["beats"][k]
        x = x[np.r_[True, np.diff(x) > 0.01]]
        assert np.abs(late(p[k], x[:-1], hz)).max() < 5 and len(x) > 100
    # a chord whose waves don't come round with the bars: the worst a jump can meet. No corner sharper than the chord's own by much
    F2 = crate((120, 0), (120, 0))
    st = evaluate(F2, [1, 2], joins=[dict(a=1, b=2, out=84 if side == "a" else 80, into=0, bars=28, loop=loop)])
    y = P.sides(st, F2, 1, 2, clicks(F2, tone=(220.3, 277.1, 329.7)))[side][0]
    lo, hi = (int(v * SR) for v in P.sides(st, F2, 1, 2, clicks(F2, tone=(220.3,)))["over"])
    own = clicks(F2, tone=(220.3, 277.1, 329.7))(1, 0, 10)[0]
    assert np.abs(np.diff(y[lo + 200:hi - 200], 2)).max() < 3 * np.abs(np.diff(own, 2)).max()


def test_the_slow_blend():
    t = np.arange(44 * SR) / SR
    f = dict(low=50, mid=700, high=8000)
    one = np.stack([sum(np.sin(2 * np.pi * v * t) for v in f.values())] * 2).astype(np.float32) * 0.2
    zero = np.zeros_like(one)
    side = lambda a, b: dict(a=a, b=b, over=(4.0, 36.0), swap=(19.0, 21.0), turn=(16.0, 20.0), bars=16, beat=0.5, join=dict(blend="slow", bass=True))

    def db(y, s, hz):
        w = slice(int(s * SR), int((s + 0.5) * SR))
        return 20 * np.log10(2 * abs(np.mean(y[0][w] * np.exp(-2j * np.pi * hz * t[w]))) / 0.2 + 1e-4)
    a, b = P.mix(side(one, zero)), P.mix(side(zero, one))
    new, old = ({k: db(y, s, v) for k, v in f.items()} for y, s in ((b, 8), (a, 32)))
    assert new["low"] < -20 and -13 < new["mid"] < -10.5 and abs(new["mid"] - new["high"]) < 1       # nothing but the bass is taken from it
    assert old["low"] < -20 and -16 < old["mid"] < -9
    for s in np.arange(4, 36, 0.5):
        assert min(db(a, s, 50), db(b, s, 50)) < -10 or 16 <= s < 20                  # one bass at a time
        assert -4.5 < 10 * np.log10(sum(10 ** (db(y, s, 50) / 10) for y in (a, b))) < 1.5    # and always one
    for y, s, there in ((a, 1, True), (b, 1, False), (a, 38, False), (b, 38, True)):
        assert all((abs(db(y, s, v)) < 0.3) if there else db(y, s, v) < -70 for v in f.values())
    assert np.abs(np.diff(P.mix(side(one, one))[0], 2)).max() < 2.2 * np.abs(np.diff(one[0], 2)).max()                 # nothing clicks


def test_both_songs_are_there_for_half_of_a_slow_blend():
    for bars in (16, 24, 32):
        assert 0.5 < P.together("slow", bars) < 0.62 and P.together("xfade", bars) == pytest.approx(0.41, abs=0.01)
    x = np.linspace(0, 1, 500)
    old, new = P.levels("slow", x, 24)
    assert (old ** 2 + new ** 2 <= 1.0001).all() and new[0] == 0 and old[-1] == 0 and abs(new[-1] - 1) < 1e-6
    assert (np.abs(np.diff(old)) < 0.03).all() and (np.abs(np.diff(new)) < 0.03).all()


def test_a_low_cut_that_live_can_make_moves_nothing_in_time():
    """Causal, so it turns the phase near its corner: the drums above it must stay where they are."""
    F = crate((120, 0),)
    y = clicks(F, {1: 1500})(1, 0, 20)
    cut = P.low_cut(y, 8, 12, opens=True)
    beats = np.arange(1, 19, 0.5)
    assert np.abs(late(cut, beats, 1500)).max() < 0.5
    assert np.array_equal(cut[:, :SR], P.low_cut(np.pad(y[:, :SR], ((0, 0), (0, 19 * SR))), 8, 12, opens=True)[:, :SR])   # nothing before its time


def test_the_bass_changes_hands_on_a_phrase_line():
    assert [P.swap_bar(n) for n in (8, 16, 24, 32, 48)] == [4, 8, 16, 16, 24]
    F = crate((120, 0), (120, 0))
    st = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=80, into=0, bars=32)])
    p = P.sides(st, F, 1, 2, clicks(F))
    assert p["turn"][1] - p["over"][0] == pytest.approx(32) and p["turn"][1] - p["turn"][0] == pytest.approx(4) and p["bars"] == 32


def test_how_well_bars_could_go_round_is_heard():
    from digitalcrate.mixtape.features import seams
    sr, rng = 22050, np.random.default_rng(1)
    beat = np.zeros(sr * 2, np.float32)                                              # one bar: the same every time, or new every time
    for k in range(4):
        beat[k * sr // 2:k * sr // 2 + 2000] = np.sin(np.arange(2000) * (0.02 if k % 2 == 0 else 0.4)) * np.exp(-np.arange(2000) / 400)
    same = np.tile(beat, 24) + 0.01 * rng.normal(size=sr * 48).astype(np.float32)
    other = np.concatenate([np.sin(2 * np.pi * rng.uniform(200, 4000) * np.arange(sr // 2) / sr) for _ in range(96)]).astype(np.float32)
    bars = np.arange(24) * 2.0
    assert min(seams(same, bars)["8"][1:14]) > 0.8 > 0.6 > np.median(seams(other, bars)["8"][1:14])


def test_the_bass_stays_where_it_is_until_there_is_another():
    from tests.test_mixtape import bass_join
    low = clicks(crate((120, 0), (120, 0)), tone=(50,))
    F = crate(dict(bass=None), dict(bass=lambda t: t >= 48))
    F2 = crate(dict(bass=None), dict(bass=lambda t: t >= 90))
    rms = lambda y, s: float(np.sqrt((y[:, int(s * SR):int((s + 1) * SR)] ** 2).mean()))
    for G, there in ((F, 24), (F2, None)):
        st = evaluate(G, [1, 2], joins=[dict(a=1, b=2, out=80, into=0, bars=32)])
        assert st["joins"][0]["swap"] == there
        for blend in ("slow", "xfade"):
            p = P.sides(st, G, 1, 2, low, span=2)
            s = p["over"][0]
            old = P.mix(dict(p, b=np.zeros_like(p["b"])), blend)
            assert rms(old, s + 38) > 0.25 * rms(p["a"], s + 38)                   # past the usual line, and still there
            if there:
                assert (p["turn"][1] - s, p["swap"][1] - s) == pytest.approx((48, 48)) and rms(old, s + 52) < 0.03 * rms(p["a"], s + 52)
            else:
                assert p["turn"] is None and p["swap"] is None and rms(old, s + 52) > 0.1 * rms(p["a"], s + 52)
    assert bass_join()["swap"] == 16


@pytest.mark.parametrize("blend", ["slow", "xfade"])
def test_how_loud_a_join_is_can_be_told_before_it_is_made(blend):
    """What score.py reckons from the bars against the sound itself: two noises, the second quiet for its first 16 bars."""
    from tests.test_mixtape import quiet
    F = crate((120, 0), dict(level=quiet(32)))
    rng = np.random.default_rng(0)
    y = {t: rng.normal(size=(2, 240 * SR)).astype(np.float32) * 0.1 for t in F}
    y[2][:, :32 * SR] *= 10 ** (-10 / 20)
    for t in F:                       # (white noise is nearly all highs)
        F[t]["rows"]["bands"] = [[-60.0] * 119, [-60.0] * 119, [0.0 if t == 1 or i >= 16 else -10.0 for i in range(119)]]
    st = evaluate(F, [1, 2], joins=[dict(a=1, b=2, out=96, into=0, bars=16, blend=blend)])
    p = P.sides(st, F, 1, 2, lambda t, a, b: P._cut(y[t], int(round(a * SR)), int(round(b * SR))), span=8)
    z, s = P.mix(p), p["over"][0]
    lv = [10 * np.log10((z[:, int((s + 2 * i) * SR):int((s + 2 * i + 2) * SR)] ** 2).mean() / 0.01) for i in range(20)]
    real = max(min(-v for v in lv[i:i + 3]) for i in range(18))
    assert st["joins"][0]["dip"]["level"] == pytest.approx(real, abs=0.7) and real > 6
