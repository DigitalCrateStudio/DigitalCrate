"""Resolved Live notes use the same seed, layer and step decisions as a printed pass."""
import numpy as np
import pytest

from digitalcrate.mix import loops, slicer_live
from test_slicer_live import _slicer


def _pattern(**changes):
    cond = [dict(ab="fill"), dict(w=.5), dict(fx="reverse"), dict(fx="stutter", fxn=3),
            dict(fx="repeat"), None] + [None] * 10
    return dict(_slicer(seq=[0] * 5 + [-1] * 11, cond=cond, fill=2), **changes)


def test_fixed_fallback_fill_stutter_reverse_and_repeat():
    p = _pattern()
    empty = {i: [False] * 16 for i in range(2)}
    result = slicer_live._fixed_plan(p, empty, 2, 0)
    hits = result["hits"]
    assert result["beats"] == 8 and all(h["prob"] == 1 for h in hits)
    assert [(h["layer"], h["chop"]) for h in hits if h["step"] == 0] == [(1, 3), (0, 0)]
    assert len([h for h in hits if h["step"] == 1]) == 2
    assert [h["kind"] for h in hits if h["step"] == 2] == ["rev", "rev"]
    assert [h["vel"] for h in hits if h["step"] == 3] == [100, 80, 64] * 2
    assert [h["chop"] for h in hits if h["step"] == 5] == [4, 4]


def test_fixed_offset_preserves_seed_and_rebases_only_timing():
    p = _pattern(vary=70, drift=20, pseed=13)
    empty = {i: [False] * 16 for i in range(2)}
    full = slicer_live._fixed_plan(p, empty, 8, 0)["hits"]
    selected = slicer_live._fixed_plan(p, empty, 4, 4)["hits"]
    expected = [h for h in full if h["t"] >= 16]
    assert selected
    assert [h.pop("t") for h in selected] == pytest.approx([h.pop("t") - 16 for h in expected])
    assert selected == expected


def test_fixed_build_writes_only_resolved_notes(tmp_path, monkeypatch):
    def mock_layer(q, *args):
        return np.full((2, 44100), .25 * q["track"], np.float32), 1.

    monkeypatch.setattr(loops, "skip_layer", mock_layer)
    reg = dict(pads=[], keys={})
    notes, beats = slicer_live.build(_pattern(), 120, tmp_path, reg, tmp_path, fixed=True, passes=1, pass_offset=1)
    assert beats == 4 and len(notes) == 8 and all(note[-1] == 1 for note in notes)
    assert reg["pads"][0]["name"] == "L1 chop 1"
    assert any("rev" in pad["name"] for pad in reg["pads"])
    with pytest.raises(ValueError, match="pads"):
        slicer_live.build(_pattern(), 120, tmp_path, dict(pads=[{}] * 128, keys={}), tmp_path, fixed=True)


@pytest.mark.parametrize("silent", [False, True])
def test_fixed_export_keeps_clip_length_and_deterministic_notes(tmp_path, monkeypatch, stems_scratch, silent):
    from test_slicer_live import _export, _notes, _rack_track
    p = _pattern()
    if silent:
        for layer in p["loops"]:
            layer["order"] = [-1] * 16
    _, _, live = _export(tmp_path, monkeypatch, stems_scratch, p, fixed_midi=True, audio_start=2, audio_passes=3)
    notes, clip = _notes(_rack_track(live))
    assert float(clip.find("Loop/LoopEnd").get("Value")) == 12
    assert len(notes) == (0 if silent else 24)
    assert all(prob in (None, 1.) for _, _, prob in notes)


def test_fixed_chopper_uses_the_selected_pass(tmp_path, monkeypatch):
    import soundfile as sf
    from digitalcrate import config as C
    from digitalcrate.mix import vchop
    from test_part_parity import CHOP

    path = tmp_path / "source.wav"
    sf.write(path, np.full((C.SR, 2), .1, np.float32), C.SR)
    meta = dict(file=str(path), bits=[], hop=.01, f0=[], sig="voice")
    monkeypatch.setattr(vchop, "material", lambda *args: meta)
    registry = dict(pads=[], keys={})
    def render(offset):
        notes, beats = slicer_live.build(CHOP, 100, tmp_path, registry, tmp_path, key="C",
                                         fixed=True, passes=1, pass_offset=offset)
        assert beats == 4 and all(n[4] == 1 for n in notes)
        return [(n[0], n[1]) for n in notes]
    assert render(0)[-1] == (2., 61)
    assert render(1)[-1] == (2., 60)


def test_fixed_rack_clips_use_selected_passes_and_explicit_timing(tmp_path, monkeypatch, stems_scratch):
    from test_units import _live_set, _mash_env, _rack_lib
    stems, _, _ = _mash_env(stems_scratch, tmp_path, monkeypatch)
    _rack_lib(tmp_path, monkeypatch, stems)
    pad = dict(sample="Percussion/kick.wav", kind="kick", steps=[1], cond={"1": {"ab": [2, 3]}})
    rack = dict(stem="rack", pads=[pad], n=1, every=1, swing=.25)
    sec = dict(label="A", order=["kit"], slots=dict(kit=rack))
    path = tmp_path / "Fixed.als"
    opts = dict(reveal=False, effects="dry", fixed_midi=True, audio_start=5, audio_passes=4,
                racks="groove", to=path, layout="both")
    result = stems.export("Fixed", 100, "C", [sec], **opts)
    assert result["racks"]["form"] == "midi"
    clips = list(_live_set(path).find("Tracks/MidiTrack").iter("MidiClip"))
    assert len(clips) == 2
    for clip in clips:
        assert float(clip.find("Loop/LoopEnd").get("Value")) == 16
        assert [float(n.get("Time")) for n in clip.iter("MidiNoteEvent")] == [.3125, 12.3125]
    pad["sample"] = "missing.wav"
    with pytest.raises(ValueError, match="rack pad 1"):
        stems.export("Fixed", 100, "C", [sec], **opts)


@pytest.mark.parametrize("fixed", [False, True])
def test_local_feel_on_slicer_midi_runs_and_stutters(fixed):
    from digitalcrate.mix.kinds import feel_offset_gain
    p = _slicer(seq=[-1, 0, 0, 1] + [-1] * 12, fill=0, shotSwing=.25, shotTime=.8,
                shotDynamics=1, feelSeed=42, cond={3: dict(fx="stutter", fxn=3, fw=1)})
    empty = {i: [False] * 16 for i in range(2)}
    out = slicer_live._fixed_plan(p, empty, 1, 0, bpm=96) if fixed else slicer_live.plan(p, bpm=96)
    hits = out["hits"]
    def beat(s):
        return s / 4 + feel_offset_gain(p, s, 60 / 96 / 4)[0] * 96 / 60
    assert [h["t"] for h in hits[:2]] == pytest.approx([beat(1), beat(2)])
    assert [h["vel"] for h in hits[:2]] == [round(100 * feel_offset_gain(p, 1, 60 / 96 / 4)[1])] * 2
    assert [h["t"] for h in hits[2:]] == pytest.approx(np.linspace(beat(3), beat(4), 3, endpoint=False))
    assert [h["len"] for h in hits[2:]] == pytest.approx([.3 * (beat(4) - beat(3))] * 3)
