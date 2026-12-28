"""Regression tests for the FX review fix ALS-4 (and ALS-5): a track's delay and reverb go side by side in one rack in
the Live set, as the mixer plays them, not a Delay feeding a Hybrid Reverb."""
import gzip
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from digitalcrate import als, livecal, mixfx

BPM = 120.0
SR = 44100


def _live_ok():
    try:
        als.devices_ok(); als._rack_template(); als.device("Saturator")
        return True
    except (FileNotFoundError, OSError):
        return False


needs_live = pytest.mark.skipif(not _live_ok(), reason="needs Live's device presets and lesson sets")


def _set(path):
    return ET.parse(gzip.open(path)).getroot().find("LiveSet")


def _tracks(ls):
    return {t.find("Name/EffectiveName").get("Value"): t for t in ls.find("Tracks") if t.tag == "AudioTrack"}


def _devs(el):
    return list(el.find("DeviceChain/DeviceChain/Devices"))


def _man(d, k):
    return float(d.find(f"{k}/Manual").get("Value"))


def _chains(rk):
    """An Audio Effect Rack's chains: [(name, volume, [device tags], [devices])]"""
    out = []
    for b in rk.find("Branches"):
        devs = list(b.find("DeviceChain")[0].find("Devices"))
        out.append((b.find("Name/EffectiveName").get("Value"), _man(b, "MixerDevice/Volume"), [d.tag for d in devs], devs))
    return out


# ---------------------------------------------------------------- a stand-in for Live: the devices' measured laws
def _unit_echo(d, n):
    """The Delay's echoes all wet: each the feedback of the last, and nothing else, with its filter off (measured: livecal)."""
    assert d.find("Filter_On/Manual").get("Value") == "false"
    note = {v: k for k, v in als.SIXTEENTHS.items()}[int(_man(d, "DelayLine_SyncedSixteenthL"))]
    once = np.exp(-2j * np.pi * np.fft.rfftfreq(n) * mixfx.delay_seconds(note, BPM) * SR)
    return once / (1 - _man(d, "Feedback") * once)


def _tone(d, n):
    """What the Echo tone (a bell and a high cut) lets through."""
    z, H = np.exp(-2j * np.pi * np.fft.rfftfreq(n)), 1.0
    for i, kind in enumerate(("peaking", "lowpass")):
        q = _man(d, f"Bands.{i}/ParameterA/Q")
        b, a = mixfx.biquad(kind, SR, _man(d, f"Bands.{i}/ParameterA/Freq"), q=q if kind == "peaking" else 20 * np.log10(q), gain=_man(d, f"Bands.{i}/ParameterA/Gain"))
        H = H * (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    return H


def _unit_reverb(n, ir, eq):
    """Hybrid all wet over HR_WET: the file scaled to level 1 (it plays every file at the same energy: Calibration 6),
    as it is, or with its EQ on through Butterworth cuts at 180 Hz and 9 kHz (Calibration 1, EQ on against EQ off)."""
    from scipy.signal import butter, freqz
    w = np.zeros(n)
    np.add.at(w, np.arange(ir.shape[1]) % n, ir[0])
    R = np.fft.rfft(w) / als.ir_level(ir)
    if eq:
        f = np.fft.rfftfreq(n, 1 / SR)
        R = R * freqz(*butter(2, 180, "high", fs=SR), worN=f, fs=SR)[1] * freqz(*butter(2, 9000, "low", fs=SR), worN=f, fs=SR)[1]
    return R


def _file(d):
    return sf.read(d.find("ImpulseResponseHandler/SampleSlot/Value/SampleRef/FileRef/Path").get("Value"), dtype="float64", always_2d=True)[0].T


def _response(devs, n, ir=None):
    """What a list of device elements does to a sound (left side), by the laws livecal measured in Live: Delay's Dry/Wet
    cos^2 / sin^2, Hybrid Reverb's cos(pi/2 s) / sin(pi/2 s) x HR_WET on its file (ir, or the file it names) brought
    to level 1, a rack's chains added at their volumes."""
    H = np.ones(n // 2 + 1, complex)
    for d in devs:
        if d.tag == "Delay":
            w = _man(d, "DryWet") * np.pi / 2
            H = H * (np.cos(w) ** 2 + np.sin(w) ** 2 * _unit_echo(d, n))
        elif d.tag == "Eq8" and d.find("UserName").get("Value") == "Echo tone":
            H = H * _tone(d, n)
        elif d.tag == "Hybrid":
            s_ = np.sin(_man(d, "DryWet") * np.pi / 2) ** 2
            eq = d.find("Eq_On/Manual").get("Value") == "true"
            H = H * (np.cos(np.pi / 2 * s_) + np.sin(np.pi / 2 * s_) * als.HR_WET * _unit_reverb(n, _file(d) if ir is None else ir, eq))
        elif d.tag == "AudioEffectGroupDevice":
            H = H * sum(v * _response(ds, n, ir) for _, v, _, ds in _chains(d))
        else:
            raise AssertionError(f"no stand-in for {d.tag}")
    return H


def _write(tmp_path, tracks):
    clip = tmp_path / "Parts" / "a.wav"
    clip.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(clip), np.zeros((SR // 10, 2), np.float32), SR)
    ir = tmp_path / "Parts" / "ir.wav"
    sf.write(str(ir), np.zeros((SR // 10, 2), np.float32), SR)
    for t in tracks:
        t.setdefault("clips", [dict(file=clip, start=0, end=4, beats=4, gain=t.pop("gain", 1.0))])
        t.update(category=None, volume=1.0, mute=False, drums=False)
        if t.get("reverb"):
            t["reverb"]["ir"] = ir
    return _tracks(_set(als.write_mashup(tmp_path, "FX", tracks, BPM, 4)))


DLY = dict(note="1/8", feedback=0.35, amount=0.5)


@needs_live
def test_delay_and_reverb_sit_side_by_side_in_one_rack(tmp_path):  # ALS-4
    rv = dict(wet=0.9 * 0.5)
    M = als.series_makeup(DLY, rv)
    assert M == pytest.approx(1.5 / als.reverb_wet(0.45)[1])            # (what stems puts in the clips' gain)
    t = _write(tmp_path, [dict(label="both", delay=dict(DLY), reverb=dict(rv), gain=M)])["both"]
    devs = _devs(t)
    assert [d.tag for d in devs] == ["AudioEffectGroupDevice"]
    assert devs[0].find("UserName").get("Value") == "Delay & Reverb"
    ch = _chains(devs[0])
    assert [(nm, tags) for nm, _, tags, _ in ch] == [("Dry", []), ("Delay", ["Delay", "Eq8"]), ("Reverb", ["Hybrid"])]
    vols = [v for _, v, _, _ in ch]                                         # the clip's make-up taken back out
    assert vols == pytest.approx([1 / M, 0.5 / M, 0.45 / als.HR_WET / M], abs=2e-6)
    dl, hy = ch[1][3][0], ch[2][3][0]
    assert _man(dl, "DryWet") == 1 and _man(hy, "DryWet") == 1               # all wet: the chain volume is the level
    assert _man(dl, "Feedback") == pytest.approx(0.35) and dl.find("DryWetMode").get("Value") == "0"
    assert dl.find("Filter_On/Manual").get("Value") == "false" and ch[1][3][1].find("UserName").get("Value") == "Echo tone"
    assert hy.find("ImpulseResponseHandler/SampleSlot/Value/SampleRef/FileRef/Path").get("Value").endswith("ir.wav")
    ids = [e.get("Id") for e in _set(tmp_path / "FX.als").iter() if als.pointee(e.tag) and e.get("Id")]
    assert len(ids) == len(set(ids))


@needs_live
def test_the_rack_plays_what_the_mixer_plays(tmp_path):  # ALS-4: levels and topology, by the measured laws
    n = 4 * SR
    rng = np.random.default_rng(3)
    ir = rng.standard_normal((2, SR // 2)) * np.exp(-np.arange(SR // 2) / (0.15 * SR))
    for amount, send in ((0.5, 0.5), (0.8, 1.0), (0.1, 0.2)):
        d, rv = dict(DLY, amount=amount), dict(wet=0.9 * send, level=als.ir_level(mixfx.reverb_filtered(ir, SR)))
        M = als.series_makeup(d, rv)
        t = _write(tmp_path, [dict(label="both", delay=dict(d), reverb=dict(rv), gain=M)])["both"]
        got = M * _response(_devs(t), n, mixfx.reverb_filtered(ir, SR))        # (the export's file: the mixer's filters in it)
        dry, wet = mixfx.responses(n, SR, BPM, dict(delay=d, send=send), ir)
        want = dry[0] + wet[0]
        assert np.sum(np.abs(got - want) ** 2) < 3e-3 * np.sum(np.abs(want) ** 2)          # (but for the one tone of all its echoes)
        lows = np.fft.rfftfreq(n, 1 / SR) < 300
        assert np.max(np.abs(got - want)[lows]) < 0.01 * np.max(np.abs(want))
        # the old layout, a Delay feeding the Hybrid Reverb, reverberates the echoes: louder than the mixer
        old = M * _response([als.mixer_delay(d["note"], d["feedback"], amount), als.convolver(tmp_path / "Parts" / "ir.wav", tmp_path, rv["wet"])],
                            n, mixfx.reverb_filtered(ir, SR))
        assert np.sum(np.abs(old - want) ** 2) > 1e-3 * np.sum(np.abs(want) ** 2)


@needs_live
def test_harmonics_track_keeps_the_dry_chain_under_its_top(tmp_path):  # ALS-5, for a track with both effects
    rv = dict(wet=0.9 * 1.0)
    d = dict(DLY, amount=0.8)
    M = als.series_makeup(d, rv)
    assert 0.95 * M > 1.99                                                   # (the old layout clamped this Dry chain)
    t = _write(tmp_path, [dict(label="h", delay=dict(d), reverb=dict(rv), harm=dict(kind="drive", amount=0.5, gain=0.95 * M))])["h"]
    devs = _devs(t)
    assert [d_.tag for d_ in devs] == ["AudioEffectGroupDevice", "AudioEffectGroupDevice"]
    harm, fx = _chains(devs[0]), _chains(devs[1])
    assert harm[0][0] == "Dry" and harm[0][1] == pytest.approx(0.95, abs=1e-5)
    assert harm[1][1] == pytest.approx(als.HARM_GAIN["drive"] * 0.5 * 0.95, abs=1e-5)
    assert [v for _, v, _, _ in fx] == pytest.approx([1.0, 0.8, 0.9 / als.HR_WET], abs=2e-6)   # the make-up is all there


@needs_live
def test_one_effect_alone(tmp_path):
    """A reverb alone is a Hybrid Reverb with a Dry/Wet; a delay is always a rack, its amount the volume of its echoes' chain."""
    rv, M = dict(wet=0.36), als.series_makeup(DLY)
    tr = _write(tmp_path, [dict(label="d", delay=dict(DLY), gain=M), dict(label="r", reverb=dict(rv)), dict(label="none"), dict(label="eq", eq=[3, 0, 0], delay=dict(DLY)),
                           dict(label="h", delay=dict(DLY), harm=dict(kind="drive", amount=0.5, gain=0.9 * M)), dict(label="o", delay=dict(DLY), fxOrder=["dly", "eq"])])
    assert [d.tag for d in _devs(tr["r"])] == ["Hybrid"] and _man(_devs(tr["r"])[0], "DryWet") == pytest.approx(als.reverb_wet(0.36)[0], abs=1e-6)
    assert _devs(tr["none"]) == [] and [d.tag for d in _devs(tr["eq"])] == ["Eq8", "AudioEffectGroupDevice"]
    want = dict(d=1 / M, eq=1 / M, h=1.0, o=1.0)                             # (the clip's make-up taken back out: on the chains, or on the harmonics' rack)
    for k, dry in want.items():
        rk = _devs(tr[k])[1 if k in ("eq", "h") else 0]
        assert rk.find("UserName").get("Value") == "Delay" and [(nm, tags) for nm, _, tags, _ in _chains(rk)] == [("Dry", []), ("Delay", ["Delay", "Eq8"])]
        assert [v for _, v, _, _ in _chains(rk)] == pytest.approx([dry, 0.5 * dry], abs=2e-6)
        dl = _chains(rk)[1][3][0]
        assert (_man(dl, "DelayLine_SyncedSixteenthL"), _man(dl, "Feedback"), _man(dl, "DryWet")) == (1, pytest.approx(0.35), 1)
    assert _chains(_devs(tr["h"])[0])[0][1] == pytest.approx(0.9, abs=1e-5)


@needs_live
@pytest.mark.parametrize("feedback", [0.0, 0.35, 0.7, 0.9])
def test_the_echoes_have_the_mixers_tone_and_keep_their_lows(feedback):
    """Echo by echo against the mixer's: the lows as they are, the highs near enough for the first ones, which are the loud ones."""
    n, f = 4 * SR, np.array([50, 100, 300, 1200, 4000])
    (d, e), z = als.echoes(feedback, "1/8"), np.exp(-2j * np.pi * f / SR)
    b, a = mixfx.biquad("lowpass", SR, 4500)
    once = 20 * np.log10(np.abs(b[0] + b[1] * z + b[2] * z * z) / np.abs(a[0] + a[1] * z + a[2] * z * z))
    tone = 20 * np.log10(np.abs(_tone(e, n)))[f * 4]
    assert _man(d, "Feedback") == pytest.approx(feedback) and _man(d, "DryWet") == 1 and d.find("Filter_On/Manual").get("Value") == "false"
    for k in (1, 2, 3, 4) if feedback else (1,):
        off = np.abs(tone - k * once)
        assert off[:3].max() < 0.15 and off[3] < 1.3 and off[4] < (2.4, 2.7, 4.5, 6.3)[k - 1]


@needs_live
def test_calibration_7_and_its_analysis(tmp_path):
    """livecal.write_fx's set, bounced by the stand-in (the measured laws), reads back as the mixer: every test as the
    export writes it (two files, two levels) within 0.05 dB (with a delay 0.7 dB, but for the highest octave), "both" exactly delay + reverb - reference, and the reverb as Calibration 5 wrote
    it (Hybrid's EQ on the unfiltered file) about 2 dB short in the tails, as Live bounced it."""
    f = livecal.write_fx(tmp_path)
    assert f == tmp_path / "Calibration 7.als" and (tmp_path / "manifest 7.json").exists()
    ls = _set(f)
    tr = list(_tracks(ls).values())
    assert [t.find("Name/EffectiveName").get("Value") for t in tr] == ["01 reference", "02 delay", "03 reverb", "04 reverb send 1", "05 both", "06 reverb hall", "07 reverb eq"]
    assert [[d.tag for d in _devs(t)] for t in tr] == [[], ["AudioEffectGroupDevice"], ["Hybrid"], ["Hybrid"], ["AudioEffectGroupDevice"], ["Hybrid"], ["Hybrid"]]
    hy = [h for t in tr for h in t.iter("Hybrid")]
    assert [(h.find("Eq_On/Manual").get("Value"), Path(_ref(h)).name) for h in hy] == \
        [("false", "Reverb plate filtered.wav")] * 3 + [("false", "Reverb hall filtered.wav"), ("true", "Reverb plate.wav")]
    sig = sf.read(str(tmp_path / "Parts" / "Calibration signal.wav"), dtype="float64", always_2d=True)[0][:, 0]
    n, slot, lead = len(sig), int(round(livecal.SLOT_BEATS * 60 / BPM * SR)), 37
    out = np.zeros(lead + slot * len(tr) + SR)
    X = np.fft.rfft(sig)
    for k, t in enumerate(tr):
        g = float(next(t.iter("AudioClip")).find("SampleVolume").get("Value"))
        out[lead + k * slot:lead + k * slot + n] += np.fft.irfft(X * g * _response(_devs(t), n), n)
    sf.write(str(tmp_path / "bounce.wav"), np.stack([out, out]).T.astype(np.float32), SR, subtype="FLOAT")
    R = livecal.analyze_fx(tmp_path / "bounce.wav", tmp_path / "manifest 7.json")
    assert R["offset_samples"] == lead
    assert R["tests"]["reference"]["click tail"] is None and R["tests"]["reference"]["sweep"] == 0   # (silent in both: no number)
    for name in ("delay", "reverb", "reverb send 1", "both", "reverb hall"):
        near = 0.05 if "reverb" in name else 0.7                               # (every echo has one tone: als.echoes)
        assert all(abs(v) < near for v in R["tests"][name].values()), (name, R["tests"][name])
        assert all(abs(v) < near for b, v in R["bands_db"][name].items() if b != "8000" or near < 0.1), (name, R["bands_db"][name])
    assert R["superposition_db"] < -60
    old = R["tests"]["reverb eq"]                                              # (Calibration 5 bounced -1.81, -0.30, -1.97)
    assert -2.3 < old["click tail"] < -1.4 and -2.4 < old["sweep tail"] < -1.5 and -0.6 < old["sweep"] < -0.1
    assert R["bands_db"]["reverb eq"]["125"] < -2.5 and R["bands_db"]["reverb eq"]["8000"] < -2.5 and abs(R["bands_db"]["reverb eq"]["1000"]) < 0.5


def _ref(h):
    return h.find("ImpulseResponseHandler/SampleSlot/Value/SampleRef/FileRef/Path").get("Value")
