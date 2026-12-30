"""Compare two passes of the rack player with the bounce and exported Live clips.

Run with --ui for Chromium's offline audio graph. The scheduling trace can also run
without a browser using Node or Playwright's bundled Node executable.
"""
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

import numpy as np
import pytest
import soundfile as sf

from digitalcrate.mix import loops

RACK_JS = Path(__file__).resolve().parents[1] / "digitalcrate/static/mx-rack.js"
VOICE_JS = RACK_JS.with_name("mx-voice.js")
GROOVE = [0] * 15 + [0.1]
RACK = dict(n=1, swing=0.2, pads=[
    dict(sample="closed.wav", steps=[0], choke=1),
    dict(sample="open.wav", steps=[15], choke=1, start=0.02, end=0.82,
         tune=12, vel={"15": 0.6}, db=-6),
])


@pytest.fixture
def rack_samples(tmp_path):
    """Left channel is the ringing open hat. Right channel is the closer."""
    sr = 44100
    for j, pad in enumerate(RACK["pads"]):
        y = np.zeros((sr, 2), dtype="float32")
        y[:, 1 - j] = 0.5
        sf.write(tmp_path / pad["sample"], y, sr)
    return tmp_path


def bounce(rack_samples, monkeypatch, bpm):
    planned = []
    mix = loops.mix_hits

    def capture(hits, frames, wrap):
        planned.extend(hits)
        return mix(hits, frames, wrap)

    monkeypatch.setattr(loops, "mix_hits", capture)
    out = rack_samples / "bounce.wav"
    assert loops.rack_loop(RACK, bpm, out, root=rack_samples, groove=GROOVE) == 4
    return planned, out


def test_bounce_and_live_wrap(rack_samples, monkeypatch):
    sr = 44100
    planned, out = bounce(rack_samples, monkeypatch, 100)
    closed, opened = planned
    assert (closed.t, opened.t) == pytest.approx((0, 2.295))
    assert (closed.choke, opened.choke) == (1, 1)
    assert (opened.a, opened.b, opened.shift) == (882, 36162, 12)
    amp = 0.6 * 10 ** (-6 / 20)
    assert opened.gain == pytest.approx(amp)
    audio, rate = sf.read(out)
    assert rate == sr and audio.shape == (105840, 2)
    # Wrapped tail starts at full level, falls with a 4 ms time constant, then ends.
    assert audio[0, 1] == pytest.approx(0.5)
    for ms in (0, 4, 12, 60):
        frame = round(sr * ms / 1000)
        level = 0 if ms == 60 else 0.5 * amp * np.exp(-frame / (sr * 0.004))
        assert audio[frame, 0] == pytest.approx(level, abs=2e-6)
    notes, beats = loops.rack_notes(RACK, 100, lambda j, w: 42 + 4 * j, groove=GROOVE)
    assert beats == 4
    assert [n[0] for n in notes] == pytest.approx([0, 3.825])
    assert [n[2] for n in notes] == pytest.approx([0.225, 0.225])
    assert [(n[1], n[3], n[4]) for n in notes] == [(42, 127, 0), (46, 116, 1)]


# Run the actual rack factory. Intercept Web Audio calls for the clock test, or
# supply native buffers to an OfflineAudioContext for the audible envelope test.
PLAYER = r"""
async ({part, groove, bpm, late, rate}) => {
  const step = 15 / bpm, bar = 16 * step, t0 = 0.1, log = [];
  const MX = {order:['r'], slots:{r:part}, t0, info:{groove:{prof:groove}}};
  window.AC = rate ? new OfflineAudioContext(2, Math.ceil((t0+2*bar+0.5)*rate), rate) : {
    currentTime: 0,
    createBufferSource() {
      return {playbackRate:{}, connect(g){this.g = g},
        start(time, offset, span) {
          this.event = {name:this.buffer.name, time, offset, span,
                        speed:this.playbackRate.value, gain:this.g.gain.initial};
          log.push(this.event);
        },
        stop(time) {this.event.stop = time; this.event.cut = this.g.gain.cut}
      };
    },
    createGain() {
      return {connect(){}, gain:{
        setValueAtTime(v){this.initial ??= v}, linearRampToValueAtTime(){},
        cancelScheduledValues(){}, setTargetAtTime(v,t,tau){this.cut = [v,t,tau]}
      }};
    }
  };
  part._c = {in:AC.destination};
  part.pads.forEach((pad,j) => {
    if (!rate) pad._buf = {duration:1, name:pad.sample};
    else {
      pad._buf = AC.createBuffer(2,rate,rate);
      pad._buf.getChannelData(1-j).fill(0.5);
    }
  });
  const live = new Set();
  const rack = window.MASHUP.rack({MX, explore:{heard:(id,p)=>p}, TR:{P:{}}, role:()=>'rack', isRk:()=>true,
    L:{addEventListener(){}}, GEN:{kind(){}}, voices:window.MASHUP.voice(live),
    nextsTurn:()=>false, LATE:.025});                            // (no other snapshot is waiting; studio.js's own LATE)
  part._next = 0;
  for (let k=0; k<31; k++) {
    const now = t0 + k*step + (late && k===0 ? 0.01 : -0.05);
    if (!rate) AC.currentTime = now;
    rack.rackTick(now, step);
  }
  if (!rate) return log;
  const audio = await AC.startRendering();
  const level = (j,ms) => audio.getChannelData(j)[Math.round((t0+bar+ms/1000)*rate)];
  // The final pickup plays out naturally, so its trimmed end is audible.
  window.rackLive = live;
  // Each channel has one attack per bar, separated by silence.
  const onsets = [];
  for (const j of [1,0]) {
    const x = audio.getChannelData(j);
    for (let i=1; i<x.length; i++)
      if (x[i-1]===0 && x[i]>0) onsets.push(i-Math.round(t0*rate));
  }
  return {onsets:onsets.sort((a,b)=>a-b), levels:[level(0,-10),level(0,4),level(0,60),level(1,10),
          level(0,15300*step+398),level(0,15300*step+401)]};
}
"""


def inputs(bpm, late=False, rate=0):
    return dict(part=RACK, groove=GROOVE, bpm=bpm, late=late, rate=rate)


def browser_trace(bpm, late=False):
    node = shutil.which("node")
    if not node:
        playwright = pytest.importorskip("playwright")
        node = Path(playwright.__file__).parent / "driver" / "node"
        if not node.is_file():
            pytest.skip("Node unavailable")
    js = "globalThis.window=globalThis;\n" + VOICE_JS.read_text() + "\n" + RACK_JS.read_text()
    js += f"\n({PLAYER})({json.dumps(inputs(bpm, late))}).then(x=>console.log(JSON.stringify(x)))"
    return json.loads(subprocess.check_output([node], input=js, text=True))


@pytest.mark.parametrize("bpm,late", [(100, False), (97.3, False), (100, True)])
def test_two_pass_schedule(bpm, late):
    trace = browser_trace(bpm, late)
    step = 15 / bpm
    plan = [(j, 0.1 + k * step + dt, v) for k in range(32)
            for j, dt, v, _, _ in loops.rack_hits(RACK, k, step, groove=GROOVE)]
    # Each pass starts with the closer. Swing and groove place the pickup
    # at step 15.3. Pin both engines independently of the planner under test.
    assert len(trace) == len(plan) == 4
    assert [j for j, _, _ in plan] == [0, 1, 0, 1]
    assert [t for _, t, _ in plan] == pytest.approx(
        [0.1 + k * step for k in (0, 15.3, 16, 31.3)], rel=0, abs=1e-9)
    assert [v for _, _, v in plan] == pytest.approx([1, 0.6, 1, 0.6])
    for i, (event, (j, intended, v)) in enumerate(zip(trace, plan)):
        pad = RACK["pads"][j]
        assert event["name"] == pad["sample"]
        assert event["time"] == pytest.approx(intended + (0.01 if late and i == 0 else 0))
        assert event["gain"] == pytest.approx(v * 10 ** (pad.get("db", 0) / 20))
        assert event["offset"] == pytest.approx(0.02 if j else 0)
        assert event["speed"] == pytest.approx(2 if j else 1)
        assert event["span"] / event["speed"] == pytest.approx(0.4 if j else 1)
    boundary = 0.1 + 16 * step
    assert trace[1]["cut"] == pytest.approx([0, boundary, 0.004])
    assert trace[1]["stop"] == pytest.approx(boundary + 0.06)


@pytest.mark.ui
@pytest.mark.parametrize("bpm", [100, 97.3])
def test_browser_choke_envelope(bpm):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("DC_TEST_BROWSER"))
        try:
            page = browser.new_page()
            page.add_script_tag(path=str(VOICE_JS))
            page.add_script_tag(path=str(RACK_JS))
            for rate in (44100, 48000):
                got = page.evaluate(PLAYER, inputs(bpm, rate=rate))
                expected = [round(beat * 60 / bpm * rate) for beat in (0, 3.825, 4, 7.825)]
                assert got["onsets"] == pytest.approx(expected, abs=1)
                peak = 0.5 * 0.6 * 10 ** (-6 / 20)
                assert got["levels"] == pytest.approx([peak, peak / np.e, 0, 0.5, peak / 2, 0], abs=0.002)
                page.wait_for_function("rackLive.size === 0", timeout=2000)
        finally:
            browser.close()


def export_rack(root, monkeypatch, bpm):
    from digitalcrate import als
    from digitalcrate.mix import live_export

    try:
        als.template()
    except FileNotFoundError:
        pytest.skip("Live's installed set template is required")
    monkeypatch.setattr(loops.C, "LIB_ROOT", root)
    # Supply the synthetic profile at the same boundary as the browser and bounce.
    monkeypatch.setattr(live_export, "target", lambda state, lib: {
        "prof": GROOVE, "label": "fixture", "from": "fixture"})
    section = dict(label="Hats", order=["r"], slots={"r": dict(RACK, stem="rack")})
    path = root / "Hats.als"
    result = live_export.export("Hats", bpm, "C", [section], bars=2, layout="both",
                                groove="fixture", to=path, reveal=False, extras=())
    assert result["racks"]["form"] == "midi"
    with gzip.open(path) as f:
        live = ET.parse(f).find("LiveSet")
    assert float(live.find(".//Mixer/Tempo/Manual").get("Value")) == bpm
    track, = live.findall("Tracks/MidiTrack")
    return track


def clip_notes(clip):
    """Read the actual editable loop, including any silent or probabilistic notes."""
    assert clip.find("Disabled").get("Value") == "false"
    assert clip.find("Loop/LoopOn").get("Value") == "true"
    for field in ("LoopStart", "StartRelative"):
        assert float(clip.find(f"Loop/{field}").get("Value")) == 0
    assert float(clip.find("Loop/LoopEnd").get("Value")) == 4
    notes = []
    for lane in clip.iter("KeyTrack"):
        key = int(lane.find("MidiKey").get("Value"))
        for note in lane.iter("MidiNoteEvent"):
            assert note.get("IsEnabled", "true") == "true"
            assert float(note.get("Probability", 1)) == 1
            assert float(note.get("Duration")) == pytest.approx(.225)
            notes.append((float(note.get("Time")), key, int(note.get("Velocity"))))
    return sorted(notes)


@pytest.mark.parametrize("bpm", [100, 97.3])
def test_exported_rack_parity(rack_samples, monkeypatch, stems_scratch, bpm):
    track = export_rack(rack_samples, monkeypatch, bpm)
    seq = track.find("DeviceChain/MainSequencer")
    session, = seq.findall("ClipSlotList/*/ClipSlot/Value/MidiClip")
    arrangement, = seq.findall("ClipTimeable/ArrangerAutomation/Events/MidiClip")
    assert float(arrangement.find("CurrentStart").get("Value")) == 0
    assert float(arrangement.find("CurrentEnd").get("Value")) == 8
    notes = clip_notes(session)
    assert notes == clip_notes(arrangement) == [(0, 36, 127), (3.825, 37, 116)]

    pads = {128 - int(b.find("BranchInfo/ReceivingNote").get("Value")): b
            for b in track.find(".//DrumGroupDevice/Branches")}
    hits, wav = bounce(rack_samples, monkeypatch, bpm)
    trace = browser_trace(bpm)
    pcm, sr = sf.read(wav)
    frames = len(pcm)
    assert len(hits) == 2 and len(trace) == 4
    assert pcm[0, 1] == pytest.approx(.5)
    # Skip the preceding pass's wrapped tail when locating the open hat.
    pickup = sr + np.flatnonzero(pcm[sr:, 0])[0]
    assert abs(pickup - hits[1].at) <= 1
    assert frames == round(4 * 60 / bpm * sr)
    for j, ((beat, key, velocity), hit) in enumerate(zip(notes, hits, strict=True)):
        pad = pads[key]
        assert pad.find("MixerDevice/Speaker/Manual").get("Value") == "true"
        assert int(pad.find("BranchInfo/ChokeGroup").get("Value")) == hit.choke == 1
        cell = pad.find(".//DrumCell")
        ref = cell.find("UserSample/Value/SampleRef/FileRef/RelativePath").get("Value")
        copied = rack_samples / ref
        assert copied.parent == rack_samples / "Hats Parts"
        name = RACK["pads"][j]["sample"]
        assert copied.read_bytes() == (rack_samples / name).read_bytes()
        audio, rate = sf.read(copied, dtype="float32", always_2d=True)
        assert rate == sr and len(audio) == sr
        np.testing.assert_array_equal(audio.T, hit.src)

        def setting(field):
            return float(cell.find(f"Voice_{field}/Manual").get("Value"))

        start = setting("PlaybackStart") * len(audio)
        span = setting("PlaybackLength") * len(audio)
        assert abs(start - hit.a) <= 1 and abs(start + span - hit.b) <= 1
        assert setting("Transpose") == hit.shift
        assert setting("VelocityToVolume") == 1
        volume = float(pad.find("MixerDevice/Volume/Manual").get("Value"))
        # Live rounds velocity to the nearest 0.4 dB at full velocity sensitivity.
        assert abs(20 * np.log10(hit.gain / volume) - (velocity - 127) * .4) <= .2

        for cycle in range(2):
            event = trace[2 * cycle + j]
            assert event["name"] == name
            live_frame = round((4 * cycle + beat) * 60 / bpm * sr)
            browser_frame = round((event["time"] - .1) * sr)
            bounce_frame = cycle * frames + hit.at
            positions = (live_frame, browser_frame, bounce_frame)
            assert max(positions) - min(positions) <= 1, (cycle, name, positions)
            assert abs(event["offset"] * sr - start) <= 1
            assert abs(event["span"] * sr - span) <= 1
            assert event["speed"] == pytest.approx(2 ** (hit.shift / 12))
            assert event["gain"] == pytest.approx(hit.gain)
