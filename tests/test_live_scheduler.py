"""Real-time Web Audio scheduling diagnostics. Run with --ui -s to see the timing report."""
import json

import pytest

from test_groove_ui import ctx, fill, groove_site  # noqa: F401

pytestmark = pytest.mark.ui


def test_live_shot_deadlines_during_mixer_edits(ctx, record_property):
    page, renders, _ = ctx
    fill(page)
    page.evaluate("""async () => {
      const m=CRATE.MX;
      m.order.push('probe'); m.roles.probe='oneshot';
      m.slots.probe={stem:'oneshot',sample:'stem:1:drums:0:1:1:0:0:0',n:1,every:1,
                     steps:Array.from({length:16},(_,i)=>i),trim:[0,.02]};
      await CRATE.mxSync();
    }""")
    page.wait_for_function("!!CRATE.MX.slots.probe.buf", timeout=6000)
    page.evaluate("""() => {
      const m=CRATE.MX, p=m.slots.probe, proto=AudioBufferSourceNode.prototype;
      const original=proto.start, log=window.probeLog=[];
      proto.start=function(...args){
        if(this.buffer===p.buf && this.context instanceof AudioContext){
          const planned=m.t0+log.length*15/m.bpm;
          log.push({planned, requested:args[0], submitted:this.context.currentTime});
        }
        return original.apply(this,args);
      };
      window.restoreProbe=()=>{proto.start=original};
      CRATE.mxPlay(true);
    }""")
    renders.clear()
    page.evaluate("""() => {
      const proto=BaseAudioContext.prototype, decode=proto.decodeAudioData;
      window.probeDecodes=0;
      proto.decodeAudioData=function(...args){probeDecodes++; return decode.apply(this,args)};
      window.restoreDecode=()=>{proto.decodeAudioData=decode};
    }""")
    page.mouse.wheel(0, 500)
    page.mouse.wheel(0, -500)
    slider = page.locator('input[data-mxdb="drums"]').first
    slider.scroll_into_view_if_needed(timeout=4000)
    box = slider.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + box["width"] / 4, y, steps=16)
    page.mouse.up()
    page.evaluate("CRATE.mxRoll('drums',true,3-CRATE.MX.slots.drums.track)")
    # Force a render key distinct from the dealt whole-bar loops.
    page.evaluate("""async () => {
      const p=CRATE.MX.slots.drums;
      p.bar0=.5; p.n=1;
      await CRATE.mxSync();
    }""")
    page.wait_for_function("probeLog.length>=16", timeout=12000)
    events, next_step, decodes = page.evaluate("""() => {
      const next=CRATE.MX.slots.probe._next;
      CRATE.mxPlay(false); restoreProbe(); restoreDecode();
      return [probeLog,next,probeDecodes];
    }""")
    assert renders and decodes
    assert len(events) == next_step
    lateness = [1000 * (max(e["submitted"], e["requested"]) - e["planned"]) for e in events]
    summary = dict(hits=len(events), late=sum(x > .001 for x in lateness),
                   worst_ms=round(max(0, *lateness), 3), renders=len(renders), decodes=decodes)
    print("Live scheduler", summary)
    record_property("live_schedule_seconds", json.dumps(events))
    # The scheduler clamps stale starts to its audio clock. Report missed
    # deadlines separately from drops or duplicates, independent of host load.
    assert all(e["planned"] - 1e-7 <= e["requested"] <= max(e["planned"], e["submitted"]) + 1e-7
               for e in events)
