"""Offline checks for the one-shot envelopes used by the Mashup player."""
import os
from pathlib import Path

import pytest


@pytest.mark.ui
def test_one_shot_loop_and_retrigger():
    from playwright.sync_api import sync_playwright

    script = Path(__file__).resolve().parents[1] / "digitalcrate/static/mx-voice.js"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("DC_TEST_BROWSER"))
        try:
            page = browser.new_page()
            page.add_script_tag(path=str(script))
            for rate in (44100, 48000):
                levels = page.evaluate("""async rate => {
                  const ctx = new OfflineAudioContext(1, rate, rate);
                  const buf = ctx.createBuffer(1, rate / 5, rate);
                  buf.getChannelData(0).fill(1, rate * .04, rate * .1);
                  const live = window.activeVoices = new Set(), player = MASHUP.voice(live);
                  // Hold the bright region beyond the buffer's end, then fade out.
                  player.start(ctx, ctx.destination, buf, .1, {
                    offset:.04, rate:1, loop:[.04,.1], duration:.4,
                    fadeIn:.02, fade:.04, gain:.5
                  });
                  // A second hit plays 40 ms of source audio at double speed.
                  player.start(ctx, ctx.destination, buf, .32, {
                    offset:.04, rate:2, span:.04, duration:.02,
                    fadeIn:.004, fade:.004, gain:.25
                  });
                  const samples = (await ctx.startRendering()).getChannelData(0);
                  return [90,110,150,310,330,350,480,530].map(ms =>
                    samples[Math.round(ms * rate / 1000)]);
                }""", rate)
                assert levels == pytest.approx([0, .25, .5, .5, .75, .5, .25, 0], abs=.002)
                page.wait_for_function("activeVoices.size === 0", timeout=2000)
        finally:
            browser.close()
