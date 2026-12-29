"""Sample Chops at another pitch (mix/schop.py): the song by semitones and cents, a chop by its own, its length kept (from
a piece of the song made at that pitch) or as tape; and the Live set's Drum Rack of chops (mix/slicer_live.py)."""
import numpy as np
import pytest

from conftest import SR
from digitalcrate.mix import schop as SC
from digitalcrate.mix import strip as S
from test_sample_chops_pins import OLD, song  # noqa: F401  (its fixture: a chord a bar at 100 bpm, kept bit for bit where nothing moves)

BPM = 100
BAR = 2.4
STEP = BAR / 16
P = dict(OLD, lines=list(range(0, 128, 8)), braces=dict(chords=[], eighths=[]), adsr=dict(a=2, d=300, s=100, r=20))
coff = lambda **k: dict(chords=[k.get(f"c{j}", 0) for j in range(16)])  # noqa: E731


def lane(p, bpm=BPM):
    import soundfile as sf
    return sf.read(str(SC.schop_render(p, bpm)), dtype="float32", always_2d=True)[0].T


def tone(y, a, secs=0.5):
    """The strongest frequency of y from a seconds on."""
    x = y[0, int(a * SR):int((a + secs) * SR)]
    return float(np.fft.rfftfreq(1 << 18, 1 / SR)[np.argmax(np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 18)))])


rms = lambda y: float(np.sqrt(np.mean(np.square(y, dtype=np.float64))))  # noqa: E731
semis = lambda a, b: 12 * np.log2(a / b)  # noqa: E731


# ---------------------------------------------------------------- what is kept
def test_a_pitch_is_kept_only_when_it_is_set_and_inside_its_range():
    assert SC.chop_shifts(P) == (0, 0, [0] * 16, False)
    got = SC.chop_shifts(dict(P, trans=40, ct=-300, coff=dict(chords=[9, "x", None, -2.6]), pm="tape"))
    assert got == (12, -100, [7, 0, 0, -3] + [0] * 12, True)
    was = SC.chops_fields(P)
    for same in (dict(trans=0, ct=0), dict(coff=dict(chords=[0] * 16)), dict(coff=dict(eighths=[5])), dict(pm="tape"), dict(coff=3, trans="x")):
        assert SC.chops_fields(dict(P, **same)) == was and S.part_sig(dict(P, **same)) == S.part_sig(P), same
    keys = {S.part_sig(dict(P, **x)) for x in ({}, dict(trans=1), dict(ct=1), dict(coff=coff(c0=5)), dict(coff=coff(c1=5)), dict(coff=coff(c0=5), pm="tape"))}
    assert len(keys) == 6


def test_the_song_moves_by_its_semitones_and_cents_on_top_of_the_mixs_key(song):
    p = dict(P, song=dict(P["song"], semis=-2), trans=3, ct=50)
    assert SC.moved_song(p)["semis"] == 1.5 and SC.moved_song(P) is P["song"]
    assert SC.chops_layers(SC.moved_song(p), BPM)["files"] == SC.chops_layers(dict(P["song"], semis=1.5), BPM)["files"]
    up = dict(P, lay=["bass"], trans=3, ct=50, taps=[dict(s=0, j=1, len=16)])
    assert abs(semis(tone(lane(up), 0.2), tone(lane(dict(up, trans=0, ct=0)), 0.2)) - 3.5) < 0.1


# ---------------------------------------------------------------- the pieces
def test_a_piece_holds_its_chop_with_a_half_bar_either_side():
    hb = 1.2
    c = dict(a=2 * hb, b=4 * hb, ls=3 * hb, le=4 * hb)
    assert SC.piece_halves(c, 0, 0, BPM) == (1, 5)                  # (from one half bar before Start to one after End)
    assert SC.piece_halves(c, 30, 0.02, BPM) == (1, 6)              # (the Fade and the Release run into the next)
    assert SC.piece_halves(dict(c, a=0.0, b=0.05), 0, 0.02, BPM) == (0, 2)
    assert SC.piece_halves(dict(c, a=31.5 * hb, b=32 * hb), 200, 2, BPM) == (30, 32)


@pytest.mark.parametrize("bpm", [100, 87.5])
def test_a_piece_lies_where_the_layers_have_it_at_their_gain(song, bpm):
    import soundfile as sf
    read = lambda f: sf.read(str(f), dtype="float32", always_2d=True)[0].T  # noqa: E731
    mix = SC.chops_mix(dict(P, sbpm=bpm), BPM)
    a, b = SC._half(5, bpm), SC._half(9, bpm)
    y = read(SC.chop_piece(P["song"], bpm, P["lay"], 5, 9, 0))
    assert y.shape == (2, b - a) and a == round(5 * 120 / bpm * SR)
    at, n = SC._half(1, bpm), int(0.8 * SR)                       # (half a bar in: a new chord, struck there in both)
    u, v = y[0, at:at + n], mix[0, a + at:a + at + n]
    assert abs(20 * np.log10(rms(u) / rms(v))) < 0.3
    struck = lambda x: int(np.argmax([rms(x[i:i + 441]) / (rms(x[i - 441:i]) + 1e-3) for i in range(at - 2205, at + 2205, 44)])) * 44  # noqa: E731
    assert abs(struck(y[0]) - struck(mix[0, a:b])) <= 0.005 * SR
    up = read(SC.chop_piece(P["song"], bpm, P["lay"], 5, 9, 5))
    assert up.shape == y.shape and abs(semis(tone(up, at / SR), tone(y, at / SR)) - 5) < 0.1
    assert abs(20 * np.log10(rms(up) / rms(y))) < 1.5


def test_pieces_are_answered_in_the_order_asked_and_a_wrong_one_is_refused(song, monkeypatch):
    monkeypatch.setattr(SC.C, "LIB_ROOT", SC.core.CACHE.parent)
    got = SC.chop_pieces(P["song"], BPM, ["bass"], [[4, 8, 5], [0, 3, -2.5], [4, 8, 5]])
    assert [x["h0"] for x in got] == [4, 0, 4] and got[0] == got[2] and got[0] != got[1] and set(got[0]) == {"url", "h0"}
    assert got[0]["url"] != SC.chop_pieces(P["song"], BPM, ["other"], [[4, 8, 5]])[0]["url"]
    assert SC.chop_pieces(P["song"], BPM, None, []) == []
    for bad in ([[4, 4, 0]], [[-1, 3, 0]], [[0, 33, 0]], [[0, 2.5, 0]], [[0, 2, None]], [[0, 2, 99]], [[0, 2]], "x", [[0, 2, 0]] * 65):
        with pytest.raises(ValueError, match="half bars"):
            SC.chop_pieces(P["song"], BPM, None, bad)


def test_layers_from_before_there_were_pieces_get_their_gain_back_and_stay_as_they_are(song):
    import json
    m = SC.chops_layers(P["song"], BPM)
    was = {st: f.read_bytes() for st, f in m["files"].items()}
    side = next(f for f in SC.core.CACHE.glob("sc-*.json") if not f.name.endswith("-lines.json"))
    kept = json.loads(side.read_text())
    level = kept.pop("level")
    side.write_text(json.dumps(kept))
    again = SC.chops_layers(P["song"], BPM)
    assert again["level"] == level and {st: f.read_bytes() for st, f in again["files"].items()} == was


# ---------------------------------------------------------------- the lane
def test_a_moved_chop_keeps_its_length_and_the_others_their_sound(song):
    p = dict(P, lay=["bass"], taps=[dict(s=0, j=1, len=8), dict(s=16, j=2, len=8)])
    was, now = lane(p), lane(dict(p, coff=coff(c1=5)))
    half = int(16 * STEP * SR)
    assert np.array_equal(was[:, half:], now[:, half:]) and not np.array_equal(was[:, :half], now[:, :half])
    assert abs(semis(tone(now, 0.1), tone(was, 0.1)) - 5) < 0.1
    end = int((8 * STEP + 0.021) * SR)                             # (let go where it was: its note's end and the release)
    assert rms(now[:, end - int(0.2 * SR):end - int(0.03 * SR)]) > 0.005 and np.abs(now[:, end:half]).max() == 0


def test_as_tape_a_raised_chop_is_over_sooner(song):
    p = dict(P, way="shot", taps=[dict(s=0, j=1, len=1)], coff=coff(c1=7), pm="tape")
    was, now = lane(dict(p, coff=None)), lane(p)
    assert abs(semis(tone(now, 0.1), tone(was, 0.1)) - 7) < 0.1
    heard = lambda y: np.flatnonzero(np.abs(y[0]) > 1e-6)[-1] / SR  # noqa: E731
    assert heard(was) == pytest.approx(BAR + 0.02, abs=0.005) and heard(now) == pytest.approx(BAR / 2 ** (7 / 12) + 0.02, abs=0.005)
    low = lane(dict(p, coff=coff(c1=-5)))                         # (lowered: it goes on past where it ended)
    assert heard(low) == pytest.approx(BAR * 2 ** (5 / 12) + 0.02, abs=0.005)


def test_a_chop_played_as_tape_reads_the_song_and_its_loop_at_its_rate():
    t = np.arange(10 * SR) / SR
    ramp, r = np.stack([t, t]), 2 ** (5 / 12)
    c = dict(a=1.0, b=3.0, ls=1.3, le=1.5)
    y = SC.chop_audio(ramp, SR, c, "hold", 0, SR, rate=r)
    assert np.allclose(y[0], 1 + np.arange(SR) / SR * r, atol=1e-6)
    y = SC.chop_audio(ramp, SR, c, "loop", 0, SR, rate=r)
    d = np.arange(SR) / SR * r
    want = np.where(d < 0.5, 1 + d, 1.3 + (d - 0.5) % 0.2)
    ok = np.abs((d - 0.5) % 0.2 - 0.1) < 0.099                      # (not at the jump itself)
    assert np.allclose(y[0][ok], want[ok], atol=1e-4)


@pytest.mark.parametrize("way", ["loop", "pong"])
def test_a_moved_chop_goes_round_in_its_own_piece(song, way):
    p = dict(P, lay=["bass"], way=way, taps=[dict(s=0, j=1, len=16)], braces=dict(chords=[{}, dict(ls=300, le=700)], eighths=[]))
    for pm in (None, "tape"):
        y = lane(dict(p, coff=coff(c1=2), pm=pm))
        assert abs(semis(tone(y, 0.05, 0.25), tone(lane(p), 0.05, 0.25)) - 2) < 0.2 and rms(y[:, int(1.8 * SR):int(2.3 * SR)]) > 0.02


# ---------------------------------------------------------------- a note's own pitch
def test_a_note_carries_its_semitones_only_when_it_has_some():
    n = dict(s=0, j=1, len=4)
    assert SC.clean_taps([n, dict(n, s=4, d=0), dict(n, s=8, d=-3), dict(n, s=12, d=40), dict(n, s=16, d="x")]) == \
        [(0, 1, 4), (4, 1, 4), (8, 1, 4, -3), (12, 1, 4, 14), (16, 1, 4)]
    p = dict(P, taps=[n])
    keys = [S.part_sig(dict(p, taps=[dict(n, **x)], **y)) for x, y in (({}, {}), (dict(d=0), {}), ({}, dict(pm="tape")), (dict(d=2), {}), (dict(d=2), dict(pm="tape")))]
    assert keys[0] == keys[1] == keys[2] == S.part_sig(p) and len(set(keys)) == 3
    assert SC.chops_fields(p)[7] == [(0, 1, 4)] and len(SC.chops_fields(dict(p, taps=[dict(n, d=2)]))) == len(SC.chops_fields(p))


def test_a_note_sounds_at_its_chops_pitch_and_its_own(song):
    p = dict(P, lay=["bass"], coff=coff(c1=5), taps=[dict(s=0, j=1, len=6), dict(s=8, j=1, len=6, d=-3), dict(s=16, j=1, len=6, d=-5), dict(s=24, j=2, len=6, d=7)])
    home = lane(dict(p, coff=None, taps=[dict(s=s, j=j, len=6) for s, j in ((0, 1), (8, 1), (16, 1), (24, 2))]))
    for pm in (None, "tape"):
        y = lane(dict(p, pm=pm))
        for s, up in ((0, 5), (8, 2), (24, 7)):
            assert abs(semis(tone(y, s * STEP + 0.1), tone(home, s * STEP + 0.1)) - up) < 0.3, (pm, s)
        a, b = int(16 * STEP * SR), int(24 * STEP * SR)
        assert np.array_equal(y[:, a + 2000:b], home[:, a + 2000:b])   # (back where the song has it: the song itself)
    assert set(SC.moved_chops(p, BPM)) == {(1, 5), (1, 2), (2, 7)} and SC.moved_chops(dict(p, pm="tape"), BPM) == {}


def test_all_the_shifts_together_stay_inside_what_a_piece_can_be(song, monkeypatch):
    asked = []
    make = SC.chop_piece
    monkeypatch.setattr(SC, "chop_piece", lambda *a: asked.append(a[-1]) or make(*a))
    far = dict(P, trans=12, ct=100, coff=coff(c1=7), taps=[dict(s=0, j=1, len=4, d=14)])
    SC.moved_chops(dict(far, song=dict(P["song"], semis=6)), BPM)
    SC.moved_chops(dict(far, song=dict(P["song"], semis=30)), BPM)
    assert asked == [40, 48] and SC.SC_MOST == 48


# ---------------------------------------------------------------- the lane's length and a note's strength
def test_a_lane_has_one_two_four_or_eight_bars_and_keeps_what_lies_past_its_end(song):
    p = dict(P, taps=[dict(s=0, j=1, len=4), dict(s=20, j=2, len=4), dict(s=70, j=3, len=8)])
    assert [SC.lane_bars(dict(P, n=n)) for n in (1, 2, 4, 8, 3, 0, None, "4", 4.0, True)] == [1, 2, 4, 8, 2, 2, 2, 2, 2, 2]
    for n, heard in ((1, 1), (2, 2), (4, 2), (8, 3)):
        q = dict(p, n=n)
        y = lane(q)
        assert y.shape[1] == round(n * BAR * SR) and len(SC.lane_notes(q, BPM)) == heard and len(q["taps"]) == 3
        assert rms(y[:, :int(3 * STEP * SR)]) > 0.02
    assert rms(lane(dict(p, n=8))[:, int(71 * STEP * SR):int(76 * STEP * SR)]) > 0.02
    assert np.array_equal(lane(dict(p, n=4))[:, :int(1.9 * BAR * SR)], lane(p)[:, :int(1.9 * BAR * SR)])
    none = {k: v for k, v in p.items() if k != "n"}
    assert SC.chops_fields(none) == SC.chops_fields(p) == SC.chops_fields(dict(p, n=3)) == SC.chops_fields(dict(p, taps=p["taps"][:2]))
    assert len({S.part_sig(dict(p, n=n)) for n in (1, 2, 4, 8)}) == 4
    late = dict(P, taps=[dict(s=20, j=2, len=4)])
    assert SC.chops_play(late) and not SC.chops_play(dict(late, n=1))


def test_a_notes_strength_is_its_level_release_and_all(song):
    n = dict(s=0, j=1, len=4)
    assert SC.clean_taps([dict(n, v=64), dict(n, s=4, v=127), dict(n, s=8, d=2, v=1), dict(n, s=12, v=0), dict(n, s=16, v=300), dict(n, s=20, v="x")]) == \
        [(0, 1, 4, 0, 64), (4, 1, 4), (8, 1, 4, 2, 1), (12, 1, 4, 0, 1), (16, 1, 4), (20, 1, 4)]
    p = dict(P, taps=[n, dict(n, s=16)], adsr=dict(a=5, d=100, s=60, r=200))
    full, soft = lane(p), lane(dict(p, taps=[dict(n, v=64), dict(n, s=16)]))
    half = int(15 * STEP * SR)
    assert np.allclose(soft[:, :half], full[:, :half] * 64 / 127, atol=1e-6) and np.array_equal(soft[:, half:], full[:, half:])
    fields = SC.chops_fields(dict(p, taps=[dict(n, v=64)], pm="tape"))
    assert len(fields) == len(SC.chops_fields(p)) and fields[7] == [(0, 1, 4, 0, 64)]


# ---------------------------------------------------------------- what the other tracks fit to
def test_the_songs_own_semitones_are_told_apart_from_its_shift(monkeypatch):
    from digitalcrate.mix import fits as F
    monkeypatch.setattr(F, "library", lambda: {1: dict(track=1, bpm=100, bars=[0, 1], key="C")})
    monkeypatch.setattr(F, "target_key", lambda *a, **k: None)
    monkeypatch.setattr(F, "_part_key", lambda m, p: (0, "major"))
    monkeypatch.setattr(F, "_semis", lambda state, s, p, lib, tk: 3 + int(p.get("off") or 0))
    monkeypatch.setattr(F, "PITCHED", ())
    monkeypatch.setattr(F, "target", lambda state, lib: None)
    slot = dict(stem="other", track=1, bar0=0, n=16, k=1)
    got = F.info(dict(slots={"c~0": dict(slot, off=-5), "d~0": slot, "o": dict(slot, off=2)}))["slots"]
    assert got["c~0"]["semis"] == -2 and got["c~0"]["off"] == -5 and "off" not in got["d~0"] and "off" not in got["o"]


# ---------------------------------------------------------------- the Live set
def _live(tmp_path, monkeypatch, stems_scratch, sections, **kw):
    from test_units import _live_set, _mash_env
    stems, _, _ = _mash_env(stems_scratch, tmp_path, monkeypatch)
    secs = [dict(label=chr(65 + i), order=["c"], roles=dict(c="schop"), slots=dict(c=p)) for i, p in enumerate(sections)]
    path = tmp_path / "Chops.als"
    r = stems.export("Chops", BPM, "C", secs, reveal=False, effects="dry", to=path, slicers="chops", **kw)
    return r, [t for t in _live_set(path).find("Tracks") if t.tag in ("AudioTrack", "MidiTrack")], path


def _pads(t):
    """{note: (name, file, start, end, Transpose)} of a track's Drum Rack"""
    v = lambda e, at: e.find(at).get("Value")  # noqa: E731
    out = {}
    for b in t.iter("DrumBranch"):
        s = next(b.iter("OriginalSimpler"))
        part = next(s.iter("MultiSamplePart"))
        out[128 - int(v(b, "BranchInfo/ReceivingNote"))] = (v(b, "Name/EffectiveName"), v(part, "SampleRef/FileRef/Path").split("/")[-1],
                                                            int(v(part, "SampleStart")), int(v(part, "SampleEnd")), float(v(s, "Pitch/TransposeKey/Manual")))
    return out


def _notes(clip):
    return sorted((float(n.get("Time")), int(k.find("MidiKey").get("Value")), float(n.get("Duration"))) for k in clip.iter("KeyTrack") for n in k.iter("MidiNoteEvent"))


def test_the_live_set_has_a_pad_a_chop_and_the_lane_as_notes(song, tmp_path, monkeypatch, stems_scratch):
    import soundfile as sf
    a = dict(P, taps=[dict(s=0, j=1, len=16), dict(s=4, j=2, len=2), dict(s=16, j=1, len=4)], coff=coff(c2=5), adsr=dict(a=10, d=200, s=50, r=80))
    r, (t,), path = _live(tmp_path, monkeypatch, stems_scratch, [a, dict(a, pm="tape", coff=coff(c2=-2))])
    assert t.tag == "MidiTrack" and r["slicers"]["form"] == "chops"
    pads = _pads(t)
    assert [pads[n][0] for n in sorted(pads)] == ["chop 2", "chop 3 +5 st", "chop 3 -2 st"] and sorted(pads) == [61, 62, 76]
    start = lambda j: round(j * BAR * SR)  # noqa: E731
    assert pads[61][2] == start(1) and pads[76][2] == start(2) and pads[61][1] == pads[76][1] != pads[62][1]
    assert [pads[n][4] for n in (61, 62, 76)] == [0, 0, -2]           # (its own piece, or the same file turned down by the Simpler)
    assert pads[62][2] == start(2) - SC._half(3, BPM)
    for name, at, end in ((x[1], x[2], x[3]) for x in pads.values()):
        info = sf.info(str(next(path.parent.rglob(name))))
        assert info.samplerate == SR and 0 <= at < end < info.frames
    one, two = [_notes(c) for c in t.iter("MidiClip")]
    assert one == [(0.0, 61, 1.0), (1.0, 62, 0.5), (4.0, 61, 1.0)]    # (a note ends where the next begins)
    assert [n[1] for n in two] == [61, 76, 61]
    s = next(t.iter("OriginalSimpler"))
    env = lambda k: float(s.find(f"VolumeAndPan/Envelope/{k}/Manual").get("Value"))  # noqa: E731
    assert [env(k) for k in ("AttackTime", "DecayTime", "SustainLevel", "ReleaseTime")] == [10, 200, 0.5, 80]


def test_in_live_every_pitch_of_a_chop_has_a_pad(song, tmp_path, monkeypatch, stems_scratch):
    p = dict(P, coff=coff(c1=5), taps=[dict(s=0, j=1, len=4, d=2), dict(s=4, j=1, len=4), dict(s=8, j=2, len=4, d=-3), dict(s=12, j=1, len=4, d=2)])
    _, (t,), _ = _live(tmp_path, monkeypatch, stems_scratch, [p])
    pads = _pads(t)
    assert {n: x[0] for n, x in pads.items()} == {61: "chop 2 +5 st", 62: "chop 3 -3 st", 76: "chop 2 +7 st"} and len({x[1] for x in pads.values()}) == 3
    (clip,) = t.iter("MidiClip")
    assert [n[:2] for n in _notes(clip)] == [(0.0, 76), (1.0, 61), (2.0, 62), (3.0, 76)]
    _, (t,), _ = _live(tmp_path / "2", monkeypatch, stems_scratch, [dict(p, pm="tape")])
    pads = _pads(t)
    assert {n: x[4] for n, x in pads.items()} == {61: 5, 62: -3, 76: 7} and len({x[1] for x in pads.values()}) == 1


def test_a_velocity_plays_a_strength_as_a_simpler_was_measured_to():
    """The bounce from Live 12: dB over the same Simpler at Vel > Vol 0%, by Vel > Vol and velocity."""
    from digitalcrate.mix import slicer_live as V
    vels = (127, 112, 96, 80, 64, 48, 32, 12)
    for scale, measured in ((1, (22.8, 16.8, 10.4, 4.0, -2.4, -8.8, -15.2, -23.2)), (0.5, (11.4, 8.4, 5.2, 2.0, -1.2, -4.4, -7.6, -11.6)), (0.25, (5.7, 4.2, 2.6, 1.0, -0.6, -2.2, -3.8, -5.8))):
        assert np.allclose([scale * V.VEL_DB * (v - V.VEL_MID) for v in vels], measured, atol=0.051)
    level = lambda v: V.CHOP_VOL + V.CHOP_VEL * V.VEL_DB * (V.chop_velocity(v) - V.VEL_MID)  # noqa: E731
    assert V.CHOP_VOL == pytest.approx(-11.4) and level(127) == pytest.approx(0)          # (the loudest as it is; a Simpler's Volume goes from -36 to 36)
    assert [V.chop_velocity(v) for v in vels] == [127, 122, 115, 107, 97, 85, 67, 25]
    assert max(abs(level(v) - 20 * np.log10(v / 127)) for v in range(7, 128)) <= 0.101
    assert [V.chop_velocity(v) for v in (6, 3, 1)] == [1, 1, 1] and level(1) == pytest.approx(-25.2)


def test_in_live_a_strength_is_the_velocity_on_the_chops_one_pad(song, tmp_path, monkeypatch, stems_scratch):
    p = dict(P, n=4, taps=[dict(s=0, j=1, len=4), dict(s=4, j=1, len=4, v=64), dict(s=8, j=1, len=4, v=32), dict(s=12, j=2, len=4, v=12), dict(s=60, j=1, len=4, v=3)])
    _, (t,), _ = _live(tmp_path, monkeypatch, stems_scratch, [p])
    assert {n: x[0] for n, x in _pads(t).items()} == {61: "chop 2", 62: "chop 3"}
    of = lambda at: {round(float(s.find(f"VolumeAndPan/{at}/Manual").get("Value")), 3) for s in t.iter("OriginalSimpler")}  # noqa: E731
    assert of("VolumeVelScale") == {0.5} and of("Volume") == {-11.4}
    (clip,) = t.iter("MidiClip")
    got = sorted((float(n.get("Time")), int(k.find("MidiKey").get("Value")), int(float(n.get("Velocity")))) for k in clip.iter("KeyTrack") for n in k.iter("MidiNoteEvent"))
    assert got == [(0.0, 61, 127), (1.0, 61, 97), (2.0, 61, 67), (3.0, 62, 25), (15.0, 61, 1)]
    assert float(clip.find("Loop/LoopEnd").get("Value")) == 16


def test_in_live_a_looping_chop_has_its_rounds_written_out(song, tmp_path, monkeypatch, stems_scratch):
    import soundfile as sf
    p = dict(P, way="loop", taps=[dict(s=0, j=1, len=32)], braces=dict(chords=[{}, dict(ls=300, le=700)], eighths=[]))
    _, (t,), path = _live(tmp_path, monkeypatch, stems_scratch, [p])
    (_, name, a, b, _), = _pads(t).values()
    y = sf.read(str(next(path.parent.rglob(name))), dtype="float32", always_2d=True)[0].T
    assert a == 0 and b == y.shape[1] - 1 and y.shape[1] >= 2 * BAR * SR
    want, n = lane(p), int(4 * SR)
    fade = int(0.03 * SR)                                             # (the same as the lane, past its attack and the release that comes round)
    assert np.allclose(y[:, fade:n], want[:, fade:n], atol=1e-6)


def test_the_live_set_can_still_have_the_lane_as_audio(song, tmp_path, monkeypatch, stems_scratch):
    p = dict(P, taps=[dict(s=0, j=1, len=4)], coff=coff(c1=5))
    r, (t,), _ = _live(tmp_path, monkeypatch, stems_scratch, [p], audio_tracks=("c",))
    assert t.tag == "AudioTrack" and r["slicers"]["form"] == "audio"
    r, (t,), _ = _live(tmp_path / "2", monkeypatch, stems_scratch, [p], fixed_midi=True, reference=True)
    assert t.tag == "MidiTrack" and r["reference"]["files"] and not r["reference"].get("error")
