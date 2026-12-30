"""Joins made of the songs' parts (mixtape/parts.py, places.py): who sounds when, and that nothing of a song is lost, on made-up songs."""
import numpy as np
import pytest
import soundfile as sf

from digitalcrate import config as C
from digitalcrate.mix.ssmap import _load
from digitalcrate.mixtape import choose, evaluate, numbers as N, parts as X, pictures, places, preview as P
from digitalcrate.mixtape.plan import judge
from tests.test_mixtape import crate, song

SR = C.SR
engine = pytest.mark.skipif(_load() is None, reason="no C++ compiler: the pitch-held engine can't be built")
HZ = dict(a=dict(voice=700, music=440, bass=60, drums=3000), b=dict(voice=900, music=550, bass=75, drums=3700))   # a tone for every part of both


def ready(*specs):
    F = crate(*specs)
    for f in F.values():
        f["prepared"] = True
    return F


def tones(track, a, b):
    """The parts of song 1 or 2, a steady tone each."""
    t = np.arange(int(round(a * SR)), int(round(b * SR))) / SR
    return np.repeat(np.stack([0.1 * np.sin(2 * np.pi * HZ["ab"[track - 1]][p] * t) for p in X.PARTS]), 2, 0).astype(np.float32)


def heard(y, p, hz, bar):
    """How loud a tone is (1: as in the song) over the middle of a bar of the overlap."""
    at = [int(X.seconds(p, bar + x) * SR) for x in (0.2, 0.8)]
    x = y[0, at[0]:at[1]] * np.hanning(at[1] - at[0])
    f = np.abs(np.fft.rfft(x, 2 ** 18))
    k = int(hz * 2 ** 18 / SR)
    return float(f[k - 8:k + 9].max() / (0.1 * (at[1] - at[0]) / 4))


def join(blend, *specs, **own):
    F = ready(*(specs or ((120, 0), (120, 0))))
    st = judge(F, [1, 2], joins=[dict(a=1, b=2, blend=blend, **own)])
    assert st["joins"][0]["blend"] == blend, st["joins"][0]["why"]
    return F, st


# ------------------------------------------------------------------ the parts of a song

def test_the_parts_of_a_song_add_up_to_it_exactly(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DATA_DIR", tmp_path)
    rng, n = np.random.default_rng(3), SR * 4
    whole, d = rng.uniform(-0.5, 0.5, (n, 2)).astype(np.float32), tmp_path / "stems" / "t7"
    d.mkdir(parents=True)
    sf.write(tmp_path / "song.wav", whole, SR, subtype="FLOAT")
    for k in ("bass", "drums"):                                      # (nobody sings in it: there is no voice on file)
        sf.write(d / f"{k}.flac", rng.uniform(-0.2, 0.2, (n - 500, 2)), SR, subtype="PCM_16")
    y = X.read(7, tmp_path / "song.wav", 1.0, 3.0)
    assert y.shape == (8, 2 * SR) and not y[:2].any() and y[4:].any()
    assert np.allclose(y.reshape(4, 2, -1).sum(0), whole[SR:3 * SR].T, atol=1e-6)
    y = X.read(7, tmp_path / "song.wav", -1.0, 5.0)                  # past both ends: silence, and still all of it
    assert np.allclose(y.reshape(4, 2, -1).sum(0)[:, SR:5 * SR], whole.T, atol=1e-6) and not y[:, :SR].any()
    (d / "drums.flac").unlink()
    with pytest.raises(OSError):
        X.read(7, tmp_path / "song.wav", 1.0, 3.0)


# ------------------------------------------------------------------ which bar each part changes on

@pytest.mark.parametrize("blend", [None, *(k for k in N.STEMS if k != "stems")])       # (stems: tests/test_mixtape_ways.py)
@pytest.mark.parametrize("bars", [4, 8, 16, 32, 64])
@pytest.mark.parametrize("clash", [False, True])
def test_one_voice_and_one_bass_at_a_time_whatever_the_recipe(blend, bars, clash):
    H = X.lines(blend, bars, clash)
    p = dict(join=dict(hand=H, blend=blend), over=(10.0, 10.0 + 2 * bars), bars=bars, beat=0.5)
    t = np.linspace(8, 12 + 2 * bars, 4000)
    G = X.gains(p, t)
    for part in ("voice", "bass"):
        a, b = G[part]
        assert (np.minimum(a, b) < 0.72).all() and (np.minimum(a, b) > 0.05).mean() < 0.01      # (they cross in a hundredth of a second)
    for part in X.PARTS:
        a, b = G[part]
        assert (a[t < 10 - X.CUT_S] == 1).all() and (b[t > 10 + 2 * bars] == 1).all() and (b[t < 10 - X.CUT_S] == 0).all() and (a[t > 10 + 2 * bars] == 0).all()
        assert (a ** 2 + b ** 2 <= 1 + 1e-6).all()
    assert all(0 <= v <= bars for part in X.PARTS for v in H[part])


@pytest.mark.parametrize("beat", [0.727, 0.345])
def test_a_hit_ahead_of_its_line_is_not_cut_into_a_double_one(beat):
    """Two kits change on a line; the old one's downbeat is played ahead of it, the new one's on it, or ahead too: one of them is heard, from its start."""
    H = dict(of=8, voice=[2.0] * 4, music=[0.0, 4.0] * 2, bass=[6.0] * 4, drums=[4.0] * 4)
    p = dict(join=dict(hand=H, blend="stems"), over=(10.0, 10.0 + 32 * beat), bars=8, beat=beat)
    line, near = 10.0 + 16 * beat, min(0.05, beat / 8 - 0.001)
    hit = np.linspace(line - near, line + 0.03, 400)
    old, new = X.gains(p, hit)["drums"]
    assert not old.any() and (new == 1).all()
    old, new = X.gains(p, np.linspace(line - 4 * beat, line - beat / 4, 400))["drums"]      # and the sixteenth before is the old one's, whole
    assert (old == 1).all() and not new.any()
    H["drums"] = [0.0] * 4                                                                  # (at the start of the two there is nothing of the new one before it)
    assert (X.gains(p, np.array([9.95]))["drums"][0] == 1).all()


def test_a_voice_changes_where_no_line_is_cut_and_you_can_put_any_part_elsewhere():
    old, new = [1.0] * 10 + [0.0] * 7, [0.0] * 11 + [1.0] * 6
    assert X.lines("chords", 16)["voice"] == [12.0] * 4 and X.lines("chords", 16, voices=(old, new))["voice"][0] in (10.0, 11.0)
    H = X.lines("bassline", 16, voices=(old, new), yours=dict(voice=14, music=5, bass=9, drums=99))
    assert H["voice"] == [14.0] * 4 and X.at(H["music"]) == 5 and H["bass"] == [9.0] * 4 and X.at(H["drums"]) == 15
    H = X.lines("quiet", 8, yours=dict(drums=6))                     # the old one is gone as before: what you set is where the new one comes
    assert H["drums"] == [0.0, 0.0, 6.0, 6.0]


def test_where_the_chords_clash_weave_weighs_a_place_without_any():
    H = X.lines(None, 32, True)
    assert H["music"][1] <= H["drums"][0] < H["bass"][0] < H["voice"][0] <= H["music"][2] and H["bare"] == H["music"][1:3]
    assert "bare" not in X.lines(None, 32)
    p = dict(join=dict(hand=H, blend="stems"), over=(0.0, 64.0), bars=32, beat=0.5)
    old, new = X.gains(p, np.linspace(2 * H["bare"][0] + 0.02, 2 * H["bare"][1] - 0.02, 500))["music"]
    assert not old.any() and not new.any()
    # nobody of the first song sings any more: the new chords come with the new bass, not later
    H = X.lines(None, 32, True, voices=([1.0] * 12 + [0.0] * 21, [0.0] * 33))
    assert H["music"][2] == H["bass"][0]
    # and by hand they come where you put them
    H = X.lines(None, 32, True, yours=dict(music=14))
    assert X.at(H["music"]) == 14 and "bare" not in H


def test_a_part_that_is_left_out_is_gone_while_the_two_overlap_and_no_longer():
    plain = X.lines(None, 32)
    H = X.lines(None, 32, mute=["a music", "b voice"])
    assert H["music"][:2] == [0.0, 1.0] and H["music"][2:] == plain["music"][2:]         # (the old one's goes in a bar; the new one's comes as it did)
    assert H["voice"] == plain["voice"][:2] + [32.0, 32.0] and H["bass"] == plain["bass"] and H["drums"] == plain["drums"]
    p = dict(join=dict(hand=X.lines("quiet", 16, mute=X.MUTES), blend="quiet"), over=(10.0, 42.0), bars=16, beat=0.5)
    G = X.gains(p, np.array([9.9, 12.5, 25.0, 39.5, 42.1]))
    for part in X.PARTS:
        assert np.allclose(G[part][0], [1, 0, 0, 0, 0]) and np.allclose(G[part][1], [0, 0, 0, 0, 1]), part
    F, st = join("chords", bars=16, mute=["b music", "nothing"])
    j = st["joins"][0]
    assert j["mute"] == ["b music"] and j["bridge"] is None and j["by"] == "you"          # (nor do its bars go round)
    assert join("slow", mute=["a music"])[1]["joins"][0]["mute"] is None                  # (whole songs: there are no parts to leave out)
    assert join("quiet", mute=["b drums"])[1]["joins"][0]["mute"] == ["b drums"]


@engine
def test_nothing_is_heard_of_a_part_that_is_left_out():
    F, st = join("bassline", bars=16, mute=["b music", "a voice"])
    p = P.sides(st, F, 1, 2, tones)
    y = P.mix(p)
    assert heard(y, p, HZ["b"]["music"], 13) < 0.05 and heard(y, p, HZ["b"]["music"], 16) > 0.9
    assert heard(y, p, HZ["a"]["voice"], -1) > 0.9 and heard(y, p, HZ["a"]["voice"], 2) < 0.05 and heard(y, p, HZ["a"]["bass"], 2) > 0.85


@engine
def test_what_is_heard_is_what_the_lines_say():
    F, st = join("stems", bars=16, who="ABBA")
    p = P.sides(st, F, 1, 2, tones)
    y, H = P.mix(p), st["joins"][0]["hand"]
    assert p["a"].shape[0] == 8 and y.shape[0] == 2
    for part in ("voice", "bass"):
        at = int(H[part][0])
        assert heard(y, p, HZ["a"][part], at - 1) > 0.85 and heard(y, p, HZ["b"][part], at - 1) < 0.05, part
        assert heard(y, p, HZ["b"][part], at) > 0.85 and heard(y, p, HZ["a"][part], at) < 0.05, part
    mid = [heard(y, p, HZ[k]["music"], X.at(H["music"]) - 0.5) for k in "ab"]           # only the music is heard of both
    assert 0.5 < min(mid) and max(mid) < 0.9
    assert heard(y, p, HZ["a"]["music"], -1) > 0.9 and heard(y, p, HZ["b"]["music"], 16) > 0.9


@engine
def test_the_drums_are_narrowed_until_the_last_beat_before_the_bass_and_no_sooner():
    F, st = join("stems", bars=16, who="ABAB", drums=4, swap=8)
    rng = np.random.default_rng(1).standard_normal(SR * 300).astype(np.float32) * 0.1

    def noise(track, a, b):
        y = np.zeros((8, int(round((b - a) * SR))), np.float32)
        y[6:] = P._cut(rng[None], int(round(a * SR)), int(round(b * SR)))
        return y
    p = P.sides(st, F, 1, 2, noise)
    y, (s0, s1, last, line) = P.mix(p)[0], X.squeeze(p)
    assert X.seconds(p, 4) == s1 and line - last == pytest.approx(p["beat"], abs=1e-6) and s0 == p["over"][0]

    def share(a, b, lo, hi):                                         # how much of it lies between two frequencies, against the song itself
        cut = lambda z: z[int(a * SR):int(b * SR)]                   # noqa: E731
        f = [np.abs(np.fft.rfft(cut(z))) ** 2 for z in (y, p["a"][6] if b <= s1 else p["b"][6])]
        k = np.fft.rfftfreq(2 * (len(f[0]) - 1), 1 / SR)
        k = (k > lo) & (k < hi)
        return 10 * np.log10(f[0][k].sum() / f[1][k].sum())
    assert abs(share(s0 - 2, s0, 30, 100)) < 1 and share(s1 - 0.6, s1 - 0.1, 30, 100) < -12          # the low end goes as they change
    assert share(last - 0.5, last - 0.02, 5000, 15000) < -12 and share(last - 0.5, last - 0.02, 30, 100) < -30
    assert share(last + 0.05, line - 0.02, 5000, 15000) > -2 and share(last + 0.05, line - 0.02, 30, 100) < -4    # the highs are back, the kick is not
    assert abs(share(line + 0.05, line + 1, 30, 100)) < 1.5 and abs(share(line + 0.05, line + 1, 5000, 15000)) < 1
    st["joins"][0]["hand"]["drums"] = [7.0] * 4                      # no time for it: nothing is narrowed
    assert X.squeeze(P.place(st, F, 1, 2)) is None


@engine
def test_bars_of_the_new_song_go_round_under_the_old_voice():
    F, st = join("chords", bars=16)
    j = st["joins"][0]
    assert j["bridge"]["bars"] == N.ROUND_BARS and j["bridge"]["from"] >= j["into"]
    p = P.sides(st, F, 1, 2, tones)
    y = P.mix(p)
    assert p["round"].shape == y.shape and heard(y, p, HZ["a"]["voice"], 8) > 0.85
    assert heard(y, p, HZ["b"]["music"], 1) < heard(y, p, HZ["b"]["music"], 8) and heard(y, p, HZ["b"]["music"], 8) > 0.7 and heard(y, p, HZ["a"]["music"], 8) < 0.1
    t = np.linspace(p["over"][0], p["over"][1] - 0.01, 200)
    s = X.bridge_second(p, t)
    b = F[2]["bars"]
    assert s.min() >= b[j["bridge"]["from"]] and s.max() <= b[j["bridge"]["from"] + 4]


# ------------------------------------------------------------------ places in a song

def test_a_drop_a_stretch_without_drums_and_bars_that_go_round_are_found():
    f = song()[1]
    n = len(f["bars"]) - 1
    assert places.drops(f, "in") == [] and places.quiet(f, "out") == []
    R = f["rows"]
    R["drums"], R["deep"] = [1.0] * n, [1.0] * n
    for b in range(28, 32):
        R["drums"][b] = R["deep"][b] = 0.0
    for b in range(n - 20, n - 12):
        R["drums"][b] = 0.05
    assert places.drops(f, "in")[0][0] == 32 and places.full(f, "in") is not None
    assert places.quiet(f, "out") == [(n - 20, 8)] and places.quiet(f, "in") == [(28, 4)]
    g = song(seams=0.95, voice=0.0)[1]
    a = places.rounds(g, 4, False)
    assert a is not None and (a - g["phase"]) % 4 == 0 and places.rounds(song(seams=0.1)[1], 4, True) is None


# ------------------------------------------------------------------ what is offered, and what can't be made

def test_what_is_offered_for_songs_that_can_be_taken_apart():
    f = dict(old=True, new=True, meets=True, trust=1.0, sing=False, clash=False, strong=False, by_hand=False, jump=False, parts=True, drop=False, quiet=False,
             round=False, bridge=False)
    three = lambda **k: [x for x, _ in choose.styles(dict(f, **k))]  # noqa: E731
    assert three()[:2] == ["slow", "stems"] and three(parts=False) == ["slow", "filter", "cut"]
    assert three(sing=True)[0] == "stems" and three(clash=True, bridge=True)[:2] == ["stems", "chords"]
    assert three(meets=False)[0] == "quiet" and three(meets=False, parts=False)[0] == "echo" and three(jump=True, drop=True)[0] == "drop"
    for k in ({}, dict(sing=True), dict(clash=True), dict(meets=False), dict(jump=True, drop=True), dict(clash=True, round=True)):
        assert len(three(**k)) >= 3 and len(set(three(**k))) == len(three(**k))


def test_one_that_cannot_be_made_says_why_and_the_whole_songs_do_as_before():
    F = crate((120, 0), (122, 0))
    j = judge(F, [1, 2], joins=[dict(a=1, b=2, blend="stems")])["joins"][0]
    assert j["blend"] != "stems" and "prepared" in j["cant"]["stems"] and any("can't be made" in w["say"] for w in j["why"]) and j["hand"] is None
    assert {"bassline", "loop", "eq"}.isdisjoint(j["cant"])
    F = ready((90, 0), (128, 0))                                     # their beats can't meet: only what needs none
    j = judge(F, [1, 2], joins=[dict(a=1, b=2, blend="stems")])["joins"][0]
    assert "beats" in j["cant"]["stems"] and "quiet" not in j["cant"] and "echo" not in j["cant"]
    assert judge(F, [1, 2], joins=[dict(a=1, b=2, blend="quiet")])["joins"][0]["hand"]["of"] == 1


def test_who_moves_and_how_fast():
    F = crate((120, 0), (123, 0))
    one = lambda **k: judge(F, [1, 2], joins=[dict(a=1, b=2, **k)])  # noqa: E731
    t = one()["joins"][0]
    assert t["moves"] == "both" and t["glide"] is None and 120 < t["tempo"]["meet"] < 123
    assert one(moves="a")["joins"][0]["tempo"]["meet"] == pytest.approx(123, abs=0.02) and one(moves="b")["joins"][0]["tempo"]["meet"] == pytest.approx(120, abs=0.02)
    F = crate((120, 0), (127, 0))                                    # one alone would go past its limit
    j = one(moves="a")["joins"][0]
    assert j["moves"] == "both" and any("halfway" in w["say"] for w in j["why"])
    F = crate((120, 0), (123, 0))
    for glide in (0, 4, 16):
        p = P.place(one(glide=glide), F, 1, 2)
        s = p["over"][0]
        before = [round(np.interp(s - x, *zip(*p["line"])), 2) for x in (0.05, 0.9 * glide * 2)]
        meet = np.interp(s + 1, *zip(*p["line"]))
        assert (before[0] == pytest.approx(120, abs=0.05)) == (glide == 0) and (glide == 0 or before[1] < 120.4 < meet)


# ------------------------------------------------------------------ the picture

def test_the_picture_has_a_row_for_each_part(monkeypatch):
    monkeypatch.setattr(pictures, "peaks", lambda t, path: np.full((3, 240 * pictures.FINE), 128, np.uint8))
    monkeypatch.setattr(pictures, "part_peaks", lambda t, path: np.full((4, 240 * pictures.PART_FINE), 128, np.uint8))
    for blend in ("stems", "chords"):
        F, st = join(blend, bars=16, **(dict(who="ABAB") if blend == "stems" else {}))
        p = P.place(st, F, 1, 2)
        v = pictures.view(p, F, {1: "", 2: ""})
        H = st["joins"][0]["hand"]
        assert [x["part"] for x in v["lanes"]] == list(X.PARTS)
        for x in v["lanes"]:
            assert x["at"] == pytest.approx(float(X.seconds(p, X.at(H[x["part"]]))), abs=0.002) and len(x["a"]["peaks"]) == len(v["a"]["peaks"])
            t = np.linspace(*p["over"], 300)
            for k, q in zip("ab", (0, 1)):                           # the drawn level is the one the sound is made with
                want = X.gains(p, t)[x["part"]][q] if not (blend == "chords" and x["part"] == "music" and q) else X.bridge_level(p, t)
                off = np.abs(np.interp(t, *zip(*x[k]["level"])) - want)
                assert np.median(off) < 0.01 and (off > 0.05).mean() < 0.02, (blend, x["part"], k)
        assert bool(v["lanes"][3]["squeeze"]) == (blend == "stems")
    F = ready((90, 0), (128, 0))
    p = P.place(judge(F, [1, 2], joins=[dict(a=1, b=2, blend="quiet")]), F, 1, 2)
    L = pictures.view(p, F, {1: "", 2: ""})["lanes"][3]["b"]["level"]
    assert np.interp([X.own_line(p) - 0.05, X.own_line(p) + 0.05], *zip(*L)).tolist() == [0, 1]      # the new beat is there at once
    F = crate((120, 0), (122, 0))
    assert "lanes" not in pictures.view(P.place(evaluate(F, [1, 2]), F, 1, 2), F, {1: "", 2: ""})
