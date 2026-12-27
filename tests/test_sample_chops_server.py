"""Sample Chops on the server (mix/schop.py): the sixteen bars' layers, where the chops begin (the chord changes on the
8th-note grid), each chop's braces, a looping chop's audio, and the lane rendered as a loop for the play strip and the
Live set. The page's twins of the brace and loop maths are held to these in test_sample_chops_page.py."""
import json

import numpy as np
import pytest

from conftest import SR
from digitalcrate.mix import kinds as K
from digitalcrate.mix import schop as SC

BPM = 120
BAR = 2.0                      # (a bar at 120)
E8 = BAR / 8                   # (an 8th note: 250 ms)
STEP = BAR / 16                # (a 16th: the lane's step)
N16 = int(round(16 * BAR * SR))


def ramp_mix():
    """Sixteen bars whose every sample says where it is: seconds from the top on both channels."""
    t = (np.arange(N16) / SR).astype(np.float64)
    return np.stack([t, t])


def part(**kw):
    return dict(dict(stem="schop", song=dict(track=1, bar0=8, k=1, semis=0, artist="A", title="T"), lines=list(range(0, 128, 8)),
                     lay=["other", "bass", "vocals"], cutby="chords", bar8=0, braces=dict(chords=[], eighths=[]), way="hold",
                     xfade=30, adsr=dict(a=2, d=300, s=100, r=20), taps=[], n=2), **kw)


# ---------------------------------------------------------------- kinds
def test_sample_chops_is_its_own_kind_by_its_lines_and_by_its_role():
    p = part()
    assert K.kind_of(p) == K.SCHOP and K.is_schop(p) and not (K.is_skip(p) or K.is_rack(p) or K.is_shot(p))
    assert K.kind_of(dict(p, mute=True, db=-9)) == K.SCHOP
    assert K.role_kind("schop", {}) == K.SCHOP and K.track_name("schop", p) == "Sample Chops"
    assert not K.is_schop(dict(p, track=3))                    # (a song part is a stem part, whatever else it holds)
    assert not set(K.MIX_SETTINGS) & set(K.SCHOP_KEYS)


def test_the_play_strip_hears_a_part_with_a_note_in_its_lane():
    from digitalcrate.mix import strip as S
    quiet, plays = part(), part(taps=[dict(s=0, j=3, len=2)])
    assert not S.audible(quiet) and S.audible(plays) and not S.audible(dict(plays, mute=True))
    assert not S.audible(dict(plays, song=None))
    assert S.same_audio(plays, dict(plays, db=-6)) and S.part_sig(plays) != S.part_sig(dict(plays, db=-6))
    for change in (dict(taps=[dict(s=0, j=4, len=2)]), dict(way="pong"), dict(lay=["other"]), dict(cutby="eighths"),
                   dict(braces=dict(chords=[dict(a=12)])), dict(song=dict(track=2, bar0=8, k=1, semis=0)),
                   dict(adsr=dict(a=2, d=300, s=100, r=80))):
        assert not S.same_audio(plays, dict(plays, **change)), change
    assert S.same_audio(plays, dict(plays, braces=dict(chords=[dict(a=None), {}], eighths=[dict(a=40)])))   # (unmoved braces, and the other way's)
    assert not S.same_audio(plays, dict(stem="skip", loops=[dict(track=1, bar0=8, n=1)], seq=[0] * 16))


# ---------------------------------------------------------------- where the chops begin
def test_chord_changes_are_found_on_the_8th_note_grid():
    """A chord every bar and a half (12 8ths), each its own triad: the lines are those changes (line 0 first), sixteen
    of them in order, none within a quarter note of another."""
    t = np.arange(N16) / SR
    y = np.zeros(N16)
    changes = list(range(0, 128, 12))
    for i, line in enumerate(changes):
        a, b = int(line * E8 * SR), int(min(128, line + 12) * E8 * SR)
        root = 48 + (i * 5) % 12
        for semis in (0, 4, 7):
            y[a:b] += 0.2 * np.sin(2 * np.pi * 440 * 2 ** ((root + semis - 69) / 12) * t[a:b])
    lines = SC.chord_lines(y, SR, BPM)
    assert len(lines) == 16 and lines == sorted(set(lines)) and lines[0] == 0 and all(0 <= x < 128 for x in lines)
    assert set(changes) <= set(lines)
    assert min(b - a for a, b in zip(lines, lines[1:])) >= 2
    assert SC.clean_lines(lines) == lines
    assert SC.clean_lines(lines[:15]) is None and SC.clean_lines([0] * 16) is None and SC.clean_lines(None) is None


def test_a_song_that_never_changes_still_gets_sixteen_lines():
    lines = SC.chord_lines(0.2 * np.sin(2 * np.pi * 220 * np.arange(N16) / SR), SR, BPM)
    assert len(lines) == 16 and lines[0] == 0 and lines == sorted(set(lines))


# ---------------------------------------------------------------- the braces
def test_a_chop_runs_from_its_line_to_the_next_chops_start_until_its_end_is_moved():
    p = part(lines=[0, 7, 16, 23, 35, 39, 48, 55, 67, 71, 80, 87, 99, 103, 115, 119])
    c = SC.chop_times(p, BPM)
    assert [round(x["a"] / E8) for x in c] == p["lines"]
    assert all(abs(c[j]["b"] - c[j + 1]["a"]) < 1e-9 for j in range(15)) and abs(c[15]["b"] - 32.0) < 1e-9
    assert all(abs(x["le"] - x["b"]) < 1e-9 and abs(x["le"] - x["ls"] - 0.2) < 1e-9 for x in c)   # (the loop: the chop's last 200 ms)
    # Start moved 40 ms late on key 2: the chop before it ends there too; its own End stays on the next Start
    c = SC.chop_times(dict(p, braces=dict(chords=[{}, dict(a=40)])), BPM)
    assert abs(c[1]["a"] - (7 * E8 + 0.04)) < 1e-9 and abs(c[0]["b"] - c[1]["a"]) < 1e-9 and abs(c[1]["b"] - 16 * E8) < 1e-9
    # End moved 50 ms early (from the next line): the next chop's Start does not follow it
    c = SC.chop_times(dict(p, braces=dict(chords=[dict(b=-50)])), BPM)
    assert abs(c[0]["b"] - (7 * E8 - 0.05)) < 1e-9 and abs(c[1]["a"] - 7 * E8) < 1e-9
    # the loop's braces are from the chop's line, kept inside Start and End
    c = SC.chop_times(dict(p, braces=dict(chords=[dict(ls=300, le=900)])), BPM)
    assert abs(c[0]["ls"] - 0.3) < 1e-9 and abs(c[0]["le"] - 0.9) < 1e-9
    c = SC.chop_times(dict(p, braces=dict(chords=[dict(ls=-500, le=99999)])), BPM)
    assert abs(c[0]["le"] - c[0]["b"]) < 1e-9 and abs(c[0]["ls"] - 0.005) < 1e-9
    # Start before the song is held at its top; End is never closer than 30 ms to Start
    c = SC.chop_times(dict(p, braces=dict(chords=[dict(a=-80, b=-99999)])), BPM)
    assert c[0]["a"] == 0 and abs(c[0]["b"] - 0.03) < 1e-9


def test_8th_notes_cut_sixteen_in_a_row_from_the_chosen_bar_with_their_own_braces():
    p = part(cutby="eighths", bar8=5, braces=dict(chords=[dict(a=40)], eighths=[{}, {}, dict(a=-20)]))
    c = SC.chop_times(p, BPM)
    assert [round(x["g"] / E8) for x in c] == list(range(40, 56))
    assert abs(c[0]["a"] - 40 * E8) < 1e-9 and abs(c[2]["a"] - (42 * E8 - 0.02)) < 1e-9 and abs(c[1]["b"] - c[2]["a"]) < 1e-9
    assert abs(c[15]["b"] - 56 * E8) < 1e-9
    assert [round(x["g"] / E8) for x in SC.chop_times(dict(p, bar8=99), BPM)][0] == 14 * 8   # (the last two bars at most)


# ---------------------------------------------------------------- a looping chop
def test_a_loop_plays_to_the_loops_end_then_round_from_its_start():
    mix = ramp_mix()
    buf, lead = SC.loop_audio(mix, SR, 1.0, 1.3, 1.5, 0, False)
    L = int(round(0.2 * SR))
    assert lead == int(round(0.5 * SR)) and buf.shape == (2, lead + L)
    assert np.allclose(buf[0, :lead], mix[0, SR:SR + lead]) and np.allclose(buf[0, lead:], mix[0, int(round(1.3 * SR)):int(round(1.5 * SR))])


def test_back_and_forth_goes_backward_to_the_loops_start_and_forward_again():
    mix = ramp_mix()
    buf, lead = SC.loop_audio(mix, SR, 1.0, 1.3, 1.5, 0, True)
    L = int(round(0.2 * SR))
    body = mix[0, int(round(1.3 * SR)):int(round(1.5 * SR))]
    assert buf.shape == (2, lead + 2 * L)
    assert np.allclose(buf[0, lead:lead + L], body[::-1]) and np.allclose(buf[0, lead + L:], body)


def test_the_crossfade_carries_what_was_playing_on_while_the_next_comes_up():
    """At the jump the song carries on past the loop's end and goes down as the loop's start comes up, at equal power;
    a fade longer than half the loop is held to half of it."""
    mix = np.ones((2, N16))
    buf, lead = SC.loop_audio(mix, SR, 1.0, 1.3, 1.5, 40, False)
    X = int(round(0.04 * SR))
    f = np.arange(X) / X
    assert np.allclose(buf[0, lead:lead + X], np.sin(f * np.pi / 2) + np.cos(f * np.pi / 2))   # (both there, summed)
    assert np.allclose(buf[0, lead + X:], 1.0)
    ramp = ramp_mix()
    buf, lead = SC.loop_audio(ramp, SR, 1.0, 1.3, 1.5, 40, False)
    assert abs(buf[0, lead] - 1.5) < 1e-3 and abs(buf[0, lead + X] - (1.3 + 0.04)) < 1e-3   # (begins on what was playing, ends on the loop)
    buf, lead = SC.loop_audio(ramp, SR, 1.0, 1.3, 1.5, 500, False)
    half = int(round(0.2 * SR)) // 2
    assert abs(buf[0, lead + half] - (1.3 + half / SR)) < 1e-3
    back, lead = SC.loop_audio(ramp, SR, 1.0, 1.3, 1.5, 40, True)
    L = int(round(0.2 * SR))
    assert abs(back[0, lead] - 1.5) < 1e-3              # (the turn at the loop's end: forward carries on)
    assert abs(back[0, lead + L] - 1.3) < 1e-3          # (the turn at its start: backward carries on, from just before it)
    assert abs(back[0, lead + L + X] - (1.3 + 0.04)) < 1e-3


# ---------------------------------------------------------------- the lane
def lane(p, mix=None):
    return SC.lane_audio(ramp_mix() if mix is None else mix, SR, BPM, p)


def at(step, ms=0.0):
    return int(round((step * STEP + ms / 1000) * SR))


def test_a_note_plays_its_chop_from_start_and_is_let_go_at_its_end():
    """Hold: key 3's chop (from bar 3) on step 4 for two steps. Silence before it, the song from the chop's Start
    while it lasts, then the release (20 ms), then silence. Sustain at 100%: the level stays 1 after the 2 ms attack."""
    y = lane(part(taps=[dict(s=4, j=2, len=2)]))
    assert y.shape == (2, int(round(2 * BAR * SR))) and y.dtype == np.float32
    assert np.abs(y[:, :at(4)]).max() == 0
    assert abs(y[0, at(4, 50)] - (2 * BAR + 0.05)) < 1e-3                # (50 ms in: 50 ms past the chop's Start)
    assert abs(y[0, at(6, -1)] - (2 * BAR + 2 * STEP - 0.001)) < 1e-3   # (just before it is let go)
    assert abs(y[0, at(6, 10)] - 0.5 * (2 * BAR + 2 * STEP + 0.01)) < 2e-3   # (halfway down its release)
    assert np.abs(y[:, at(6, 21):]).max() == 0


def test_hold_stops_at_the_chops_end_and_one_shot_plays_to_it_whatever_the_notes_length():
    short = part(lines=[0, 1] + list(range(8, 120, 8)))             # (key 1's chop: one 8th, 250 ms)
    y = lane(dict(short, taps=[dict(s=0, j=0, len=16)]))
    assert abs(y[0, at(0, 240)] - 0.24) < 1e-3 and np.abs(y[:, at(0, 271):]).max() == 0
    y = lane(dict(part(), way="shot", taps=[dict(s=0, j=1, len=1)]))   # (a bar-long chop, a one-step note)
    assert abs(y[0, at(8)] - (BAR + 8 * STEP)) < 1e-3 and abs(y[0, at(15, 100)] - (BAR + 15 * STEP + 0.1)) < 1e-3
    assert np.abs(y[:, at(16, 21):]).max() == 0


def test_one_voice_a_new_note_sends_the_sounding_one_into_its_release():
    y = lane(part(taps=[dict(s=0, j=0, len=8), dict(s=2, j=4, len=2)]))
    assert abs(y[0, at(1)] - STEP) < 1e-3
    assert abs(y[0, at(2, 30)] - (4 * BAR + 0.03)) < 1e-3          # (30 ms on: only the new note)
    assert np.abs(y[:, at(4, 21):]).max() == 0


def test_the_envelope_shapes_a_note_and_a_tail_past_the_cycle_comes_round():
    ones = np.ones((2, N16))
    y = lane(part(adsr=dict(a=100, d=200, s=50, r=100), taps=[dict(s=0, j=0, len=8)]), ones)
    assert abs(y[0, at(0, 50)] - 0.5) < 1e-3 and abs(y[0, at(0, 200)] - 0.75) < 1e-3 and abs(y[0, at(0, 400)] - 0.5) < 1e-3
    assert abs(y[0, at(8, 50)] - 0.25) < 1e-3 and np.abs(y[:, at(8, 101):]).max() == 0
    y = lane(part(adsr=dict(a=2, d=300, s=100, r=100), taps=[dict(s=31, j=0, len=1)]), ones)
    assert abs(y[0, at(31, 50)] - 1) < 1e-3 and abs(y[0, at(0, 50)] - 0.5) < 1e-3   # (its release, at the top of the cycle)


def test_a_looping_note_goes_round_until_it_is_let_go():
    p = part(way="loop", xfade=0, braces=dict(chords=[dict(ls=300, le=500)]), taps=[dict(s=0, j=0, len=16)])
    y = lane(p)
    assert abs(y[0, at(0, 450)] - 0.45) < 1e-3
    assert abs(y[0, at(0, 550)] - 0.35) < 1e-3 and abs(y[0, at(0, 750)] - 0.35) < 1e-3   # (round again from the loop's start)
    y = lane(dict(p, way="pong"))
    assert abs(y[0, at(0, 550)] - 0.45) < 1e-3 and abs(y[0, at(0, 650)] - 0.35) < 1e-3 and abs(y[0, at(0, 750)] - 0.35) < 1e-3


def test_only_one_note_a_step_and_only_notes_inside_the_lane():
    assert SC.clean_taps([dict(s=0, j=1, len=2), dict(s=0, j=5, len=1), dict(s=40, j=0, len=1), dict(s=3, j=16, len=1),
                          dict(s=30, j=2, len=9), "x", dict(s=1.5, j=0, len=1)]) == [(0, 5, 1), (30, 2, 2)]
    assert np.abs(lane(part())).max() == 0


def test_at_another_tempo_every_brace_is_as_far_along_the_bars():
    p = part(brbpm=120, braces=dict(chords=[dict(a=40, b=-60, ls=300, le=500), {}, dict(a=-25)]))
    at = SC.chop_times(p, 120)
    for bpm in (60, 97.5, 180):
        for was, now in zip(at, SC.chop_times(p, bpm)):
            assert all(abs(now[k] * bpm - was[k] * 120) < 1e-6 for k in ("a", "b", "ls", "le", "g"))
    assert SC.sample_bpm(p, 101) == 101 and SC.sample_bpm(dict(p, sbpm=90), 101) == 90 and SC.sample_bpm(dict(p, sbpm=900), 101) == 240


# ---------------------------------------------------------------- the sixteen bars and the lane's loop
@pytest.fixture
def song(tmp_path, monkeypatch, stems_scratch):
    """A song of three layers at 100 bpm standing in for its stem files: its instruments twice as loud as its bass,
    no vocals file. -> what was read"""
    read = []
    bar = 240 / 100

    def bars(track, stem, bar0, n):
        read.append((track, stem, bar0, n))
        if stem == "vocals":
            return None
        t = np.arange(int(round(n * bar * SR))) / SR
        y = (0.2 if stem == "other" else 0.1) * np.sin(2 * np.pi * (330 if stem == "other" else 55) * t)
        return np.stack([y, y]).astype(np.float32)
    monkeypatch.setattr(SC, "_stem_bars", bars)
    monkeypatch.setattr(SC, "library", lambda: {1: dict(bars=list(np.arange(0, 60) * bar), bpm=100, stems=["other", "bass"])})
    monkeypatch.setattr(SC.core, "CACHE", tmp_path / "cache")
    return read


def test_the_layers_are_the_songs_sixteen_bars_at_the_mixers_tempo_with_one_gain(song):
    import soundfile as sf
    m = SC.chops_layers(dict(track=1, bar0=8, k=1, semis=0), BPM)
    assert list(m["files"]) == ["other", "bass"] and abs(m["dur"] - 32.0) < 1e-6 and len(m["lines"]) == 16
    assert {(s, b, n) for _, s, b, n in song} == {("other", 8.0, 16), ("bass", 8.0, 16), ("vocals", 8.0, 16)}
    ys = {st: sf.read(str(f), dtype="float32", always_2d=True)[0].T for st, f in m["files"].items()}
    assert all(y.shape == (2, N16) for y in ys.values())
    rms = lambda y: float(np.sqrt(np.mean(y ** 2)))
    assert abs(rms(ys["other"]) / rms(ys["bass"]) - 2) < 0.1          # (their balance is the song's)
    assert abs(rms(ys["other"] + ys["bass"]) - SC.TARGET_RMS) < 0.01   # (together as loud as a stem's loop)
    del song[:]
    again = SC.chops_layers(dict(track=1, bar0=8, k=1, semis=0), BPM)
    assert again["files"] == m["files"] and again["lines"] == m["lines"] and not song   # (kept: not made twice)
    other = SC.chops_layers(dict(track=1, bar0=8, k=1, semis=0), 100)
    assert set(other["files"].values()).isdisjoint(m["files"].values()) and abs(other["dur"] - 38.4) < 1e-6
    half = SC.chops_layers(dict(track=1, bar0=8, k=0.5, semis=0), BPM)
    assert song[-1][3] == 8 and abs(half["dur"] - 32.0) < 1e-6        # (a song at half the tempo: eight of its bars)


def test_without_a_compiler_the_layers_are_stretched_all_the_same(song, monkeypatch):
    """A Mac without Apple's command line tools has no ss_map: the stretch's Python binding takes over, also for bars
    that are kept (read-only)."""
    bars = SC._stem_bars

    def kept(*a):
        y = bars(*a)
        if y is not None:
            y.setflags(write=False)
        return y
    monkeypatch.setattr(SC, "_stem_bars", kept)
    monkeypatch.setattr(SC, "ss_map", lambda *a, **k: None)
    m = SC.chops_layers(dict(track=1, bar0=8, k=1, semis=2), BPM)
    assert list(m["files"]) == ["other", "bass"] and abs(m["dur"] - 32.0) < 1e-6


def test_a_song_that_is_gone_or_has_no_layers_says_so(song, monkeypatch):
    with pytest.raises(ValueError, match="not prepared"):
        SC.chops_layers(dict(track=9, bar0=0, k=1), BPM)
    with pytest.raises(ValueError, match="no song"):
        SC.chops_layers(None, BPM)
    monkeypatch.setattr(SC, "_stem_bars", lambda *a: None)
    with pytest.raises(ValueError, match="no instruments"):
        SC.chops_layers(dict(track=1, bar0=0, k=1), BPM)


def test_the_lane_is_rendered_as_a_two_bar_loop_of_the_layers_that_are_on(song, tmp_path):
    import soundfile as sf
    p = part(taps=[dict(s=0, j=0, len=4), dict(s=8, j=3, len=4)])
    out = tmp_path / "lane.wav"
    assert SC.schop_loop(p, BPM, out) == 8
    y, sr = sf.read(str(out), dtype="float32", always_2d=True)
    assert sr == SR and y.shape == (int(round(2 * BAR * SR)), 2)
    e = lambda a, b: float(np.sqrt(np.mean(y[at(a):at(b)] ** 2)))
    assert e(0, 4) > 0.02 and e(8, 12) > 0.02 and e(5, 8) < 1e-5 and e(13, 32) < 1e-5
    bass = tmp_path / "bass.wav"
    SC.schop_loop(dict(p, lay=["bass"]), BPM, bass)
    yb = sf.read(str(bass), dtype="float32", always_2d=True)[0]
    assert 0 < float(np.sqrt(np.mean(yb[at(0):at(4)] ** 2))) < e(0, 4) * 0.7   # (its instruments off: quieter)
    f = SC.schop_render(p, BPM)
    assert f.name.startswith("sc-") and f.suffix == ".wav" and SC.schop_render(dict(p, db=-9, mute=True), BPM) == f
    assert SC.schop_render(dict(p, way="loop"), BPM) != f and SC.schop_render(p, 100) != f
    assert json.dumps(SC.chops_fields(p), default=str)               # (a cache key: it can be written down)
    assert SC.chops_play(p) and not SC.chops_play(part()) and not SC.chops_play(dict(p, song={}))


def test_a_songs_own_tempo_stretches_it_whole_and_leaves_the_lane_and_the_pitch(song, tmp_path):
    import soundfile as sf
    p = part(way="shot", cutby="eighths", brbpm=BPM, taps=[dict(s=0, j=0, len=4), dict(s=16, j=0, len=4)])
    own = dict(p, sbpm=BPM / 2)
    assert SC.chops_mix(own, BPM).shape[1] == 2 * N16
    a, b = SC.schop_render(p, BPM), SC.schop_render(own, BPM)
    ya, yb = (sf.read(str(f), dtype="float32", always_2d=True)[0][:, 0] for f in (a, b))
    assert a != b and len(ya) == len(yb) == int(round(2 * BAR * SR))   # the lane is the mix's still
    heard = lambda y: float((np.abs(y[:at(16)]) > 0.02).mean())  # noqa: E731
    assert 1.8 < heard(yb) / heard(ya) < 2.2                                 # the same chop, twice as long
    top = lambda y: int(np.argmax(np.abs(np.fft.rfft(y[1000:9192] * np.hanning(8192)))))  # noqa: E731
    assert top(ya) == top(yb)                                          # and as high


def test_the_live_set_gets_the_lane_as_an_audio_clip_and_leaves_out_a_part_with_no_notes(song, tmp_path, monkeypatch, stems_scratch):
    import soundfile as sf
    from test_units import _live_set, _mash_env
    stems, _, _ = _mash_env(stems_scratch, tmp_path, monkeypatch)
    played = part(taps=[dict(s=0, j=0, len=4), dict(s=8, j=3, len=4)])
    A = dict(label="A", order=["chops", "idle"], roles=dict(chops="schop", idle="schop"), slots=dict(chops=played, idle=part()))
    B = dict(label="B", order=["chops"], roles=dict(chops="schop"), slots=dict(chops=dict(played, way="loop", db=-6)))
    path = tmp_path / "Chops.als"
    stems.export("Chops", BPM, "C", [A, B], reveal=False, effects="dry", to=path)
    tracks = list(_live_set(path).find("Tracks"))
    audio = [t for t in tracks if t.tag == "AudioTrack"]
    assert len(audio) == 1 and not [t for t in tracks if t.tag == "MidiTrack"]   # (the part with no notes: no track)
    assert audio[0].find("Name/EffectiveName").get("Value").startswith("Sample Chops")
    clips = list(audio[0].iter("AudioClip"))
    assert len(clips) == 2 and all(float(c.find("Loop/LoopEnd").get("Value")) == 8 for c in clips)   # (two bars each)
    names = [c.find("SampleRef/FileRef/Path").get("Value").split("/")[-1] for c in clips]
    assert len(set(names)) == 2                                                    # (each snapshot its own loop)
    for name in names:
        f = next(path.parent.rglob(name))
        y, sr = sf.read(str(f), dtype="float32", always_2d=True)
        assert sr == SR and y.shape == (int(round(2 * BAR * SR)), 2) and float(np.abs(y).max()) > 0.02
