"""Reference audio exercises actual channel and shared bus DSP on synthetic stereo fixtures."""
import json

import numpy as np
import soundfile as sf

from digitalcrate import config as C, mixfx
from digitalcrate.mix import live_export, reference


def _write(root, sections, sources, mode="live", glue=False, master=False):
    result = reference.write_references(root, sections, sources, 240, "C", [None] * len(sections),
                                        1, mode, None, glue, master, None, 1,
                                        export_fx=live_export._export_fx, make_ir=live_export.reverb_ir)
    json.dumps(result)
    return [sf.read(root / f, dtype="float32")[0].T for f in result["files"]]


def test_snapshot_reference_solo_mute_levels_looping_and_headroom(tmp_path):
    src = tmp_path / "input.wav"
    y = np.array([[.8, -.4], [.4, .6]], np.float32)
    sf.write(src, y, C.SR, subtype="FLOAT")
    slots = dict(a=dict(stem="drums", db=6, solo=True), b=dict(stem="other"), c=dict(stem="drums", mute=True))
    sections = [dict(slots=slots), dict(slots=dict(b=slots["b"], c=slots["c"]))]
    sources = {(si, sid): src for si, sec in enumerate(sections) for sid in sec["slots"]}
    a, b = _write(tmp_path, sections, sources, "dry", True, True)
    np.testing.assert_array_equal(b, np.tile(y.T, C.SR // 2))
    np.testing.assert_allclose(a, b * 10 ** .3)


def test_reference_uses_drum_key_before_glue_and_master(tmp_path):
    t = np.arange(C.SR) / C.SR
    sources, audio = {}, {}
    for stem, freq in (("bass", 80), ("drums", 60)):
        wave = np.sin(2 * np.pi * freq * t) * .25
        audio[stem] = np.stack([wave, wave]).astype("float32")
        sources[0, stem] = tmp_path / f"{stem}.wav"
        sf.write(sources[0, stem], audio[stem].T, C.SR, subtype="FLOAT")
    sec = dict(slots=dict(bass=dict(db=0), drums=dict(db=0)), duck=dict(bass=dict(db=8)))
    actual, = _write(tmp_path, [sec], sources, glue=True, master=True)
    bass = mixfx.duck(audio["bass"], audio["drums"], C.SR, 8)
    drums = mixfx.compressor(audio["drums"], C.SR, **mixfx.GLUE)[0]
    expected = mixfx.master(bass.astype("float32") + drums, C.SR)
    np.testing.assert_allclose(actual, expected, atol=1e-6)


def test_reference_does_not_double_render_effects(tmp_path):
    src = tmp_path / "input.wav"
    y = np.zeros((2, C.SR), np.float32)
    y[:, 100] = .4
    sf.write(src, y.T, C.SR, subtype="FLOAT")
    part = dict(stem="other", dly=.4)
    args = (tmp_path, [dict(slots=dict(a=part))], {(0, "a"): src})
    rendered, = _write(*args, mode="rendered")
    np.testing.assert_array_equal(rendered, y)
    live, = _write(*args)
    assert not np.allclose(live, y)
    np.testing.assert_array_equal(live, mixfx.channel(y, C.SR, 240, live_export._export_fx(part)))


def test_export_adds_a_reference_without_flattening_midi(tmp_path, monkeypatch, stems_scratch):
    from test_units import _live_set, _mash_env, _rack_lib, _rack_slot
    stems, _, _ = _mash_env(stems_scratch, tmp_path, monkeypatch)
    _rack_lib(tmp_path, monkeypatch, stems)
    path = tmp_path / "Kit.als"
    kit = _rack_slot()
    section = dict(label="A", order=["r"], slots=dict(r=kit))
    opts = dict(to=path, effects="dry", reveal=False, bars=2, reference=True)
    report = stems.export("Kit", 100, "C", [section], preview=True, **opts)
    assert report["reference"] and not (tmp_path / "Kit Parts").exists()
    result = stems.export("Kit", 100, "C", [section], **opts)
    assert _live_set(path).find("Tracks/MidiTrack") is not None
    name, = result["reference"]["files"]
    rendered = tmp_path / "Kit Parts" / name
    expected = tmp_path / "rack.wav"
    stems.rack_loop(kit, 100, expected)
    np.testing.assert_array_equal(sf.read(rendered)[0], sf.read(expected, dtype="float32")[0] * np.float32(10 ** (kit["db"] / 20)))
