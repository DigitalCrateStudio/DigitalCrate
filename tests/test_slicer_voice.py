"""Offline Step Slicer playback with a mid-cycle join and two passes."""
import os
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "digitalcrate/static"

PLAYER = r"""
async ({rate, perPass}) => {
  const origin = .1, bar = .5;
  window.AC = new OfflineAudioContext(2, Math.round(1.2*rate), rate);
  // A dry buffer ends naturally on the pass boundary. Check the scheduled
  // stop too, since a longer prepared buffer would otherwise bleed through.
  const stops = [], create = AC.createBufferSource.bind(AC);
  AC.createBufferSource = () => {
    const src = create(), stop = src.stop.bind(src);
    src.stop = time => { stops.push(time); stop(time); };
    return src;
  };
  const loops = [0,1].map(j => {
    const b = AC.createBuffer(2, rate/2, rate), x = b.getChannelData(j);
    for (let i=0; i<x.length; i++) x[i] = .25 + i/x.length/2;
    return {_buf:b};
  });
  // A vocal melody without its tuning worker plays the dry buffer per pass.
  const p = {from:'vocals', loops, res:4, seq:[0,1,-1,0], _c:{in:AC.destination}};
  if (perPass) p.pitch = [1,1,1,1];
  const MX = {order:['s'], slots:{s:p}, t0:origin};
  const slicer = MASHUP.slicer({MX, heard:(id,p)=>p, voices:MASHUP.voice(), GEN:{kind(){}}, TR:{P:{}},
    role:()=>'skip', isSk:()=>true, skIsVC:()=>false, barLenM:()=>bar});
  // The first tick joins 50 ms into the loop, including the 30 ms lookahead.
  for (let k=0; k<20; k++) slicer.skipTick(.12+k*.05);
  const audio = await AC.startRendering();
  const levels = [.14,.16,.25,.4,.55,.61,.75,.9,1.05,1.11].map(t =>
    [0,1].map(j => audio.getChannelData(j)[Math.round(t*rate)]));
  return {levels, stops, starts:slicer.SKT.log.map(x=>[x.j,x.pass,x.at])};
}
"""


@pytest.mark.ui
def test_slicer_layer_phase_and_pass_boundaries():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("DC_TEST_BROWSER"))
        try:
            page = browser.new_page()
            for script in ("mx-voice.js", "mx-slicer.js"):
                page.add_script_tag(path=str(STATIC / script))
            for rate in (44100, 48000):
                for per_pass in (False, True):
                    got = page.evaluate(PLAYER, dict(rate=rate, perPass=per_pass))
                    expected = [(0, 0), (.31, 0), (0, .4), (0, 0), (.7, 0)] + [
                        (.26, 0), (0, .4), (0, 0), (.7, 0), (.26, 0)]
                    for actual, pair in zip(got["levels"], expected, strict=True):
                        assert actual == pytest.approx(pair, abs=1/rate)
                    if per_pass:
                        assert got["starts"] == [[j, k, t] for k, t in enumerate((.15, .6, 1.1))
                                                 for j in (0, 1)]
                        assert got["stops"] == pytest.approx([.6, .6, 1.1, 1.1, 1.6, 1.6])
                    else:
                        assert got["starts"] == got["stops"] == []
        finally:
            browser.close()
