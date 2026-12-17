"""Phase 5.1. Compare two passes of the rack player with the bounce and Live note plan.

Run with --ui for Chromium's offline audio graph. The scheduling trace can also run
without a browser using Node or Playwright's bundled Node executable.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess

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


def test_bounce_and_live_wrap(tmp_path, monkeypatch):
    """Left channel is the ringing open hat. Right channel is the closer."""
    sr = 44100
    for j, pad in enumerate(RACK["pads"]):
        y = np.zeros((sr, 2), dtype="float32")
        y[:, 1 - j] = 0.5
        sf.write(tmp_path / pad["sample"], y, sr)
    planned = []
    mix = loops.mix_hits

    def capture(hits, frames, wrap):
        planned.extend(hits)
        return mix(hits, frames, wrap)

    monkeypatch.setattr(loops, "mix_hits", capture)
    out = tmp_path / "bounce.wav"
    assert loops.rack_loop(RACK, 100, out, root=tmp_path, groove=GROOVE) == 4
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
  const rack = window.MASHUP.rack({MX, role:()=>'rack', isRk:()=>true,
    L:{addEventListener(){}}, GEN:{kind(){}}, voices:window.MASHUP.voice(live)});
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
  return [level(0,-10),level(0,4),level(0,60),level(1,10),
          level(0,15300*step+398),level(0,15300*step+401)];
}
"""


def inputs(bpm, late=False, rate=0):
    return dict(part=RACK, groove=GROOVE, bpm=bpm, late=late, rate=rate)


@pytest.mark.parametrize("bpm,late", [(100, False), (97.3, False), (100, True)])
def test_two_pass_schedule(bpm, late):
    node = shutil.which("node")
    if not node:
        playwright = pytest.importorskip("playwright")
        node = Path(playwright.__file__).parent / "driver" / "node"
        if not node.is_file():
            pytest.skip("Node unavailable")
    js = "globalThis.window=globalThis;\n" + VOICE_JS.read_text() + "\n" + RACK_JS.read_text()
    js += f"\n({PLAYER})({json.dumps(inputs(bpm, late))}).then(x=>console.log(JSON.stringify(x)))"
    trace = json.loads(subprocess.check_output([node], input=js, text=True))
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
def test_browser_choke_envelope():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("DC_TEST_BROWSER"))
        try:
            page = browser.new_page()
            page.add_script_tag(path=str(VOICE_JS))
            page.add_script_tag(path=str(RACK_JS))
            for rate in (44100, 48000):
                got = page.evaluate(PLAYER, inputs(100, rate=rate))
                peak = 0.5 * 0.6 * 10 ** (-6 / 20)
                assert got == pytest.approx([peak, peak / np.e, 0, 0.5, peak / 2, 0], abs=0.002)
                page.wait_for_function("rackLive.size === 0", timeout=2000)
        finally:
            browser.close()
