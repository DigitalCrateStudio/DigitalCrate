"""Offline timing and level probes for local Feel on continuous layers and vocal hits."""
import os
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "digitalcrate/static"
pytestmark = pytest.mark.ui


@pytest.fixture(scope="module")
def page():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("DC_TEST_BROWSER"))
        tab = browser.new_page()
        for script in ("mx-voice.js", "slicetune.js", "mx-slicer.js", "mx-chopper.js"):
            tab.add_script_tag(path=str(STATIC / script))
        yield tab
        browser.close()


@pytest.mark.parametrize("join", [0, .2])
def test_slicer_gates_move_but_buffer_phase_does_not(page, join):
    # Joining at .2 starts a voice at .23, after the grid line but before the swung gate.
    levels = page.evaluate("""async join=>{
      window.AC=new OfflineAudioContext(2,48000,48000);
      const loops=[0,1].map(j=>{
        const b=AC.createBuffer(2,24000,48000),x=b.getChannelData(j);
        for(let i=0;i<x.length;i++)x[i]=.25+i/48000;
        return {_buf:b};
      });
      const p={loops,from:'drums',res:4,n:1,seq:[0,1,-1,1],_c:{in:AC.destination},
               shotTime:1,shotSwing:.2,shotDynamics:1,feelSeed:1};
      const MX={order:['s'],slots:{s:p},t0:.1,grooveHits:true,info:{groove:{prof:Array(16).fill(.1)}}};
      const {skipTick}=MASHUP.slicer({MX,heard:(id,p)=>p,voices:MASHUP.voice(),TR:{P:{}},GEN:{kind(){}},
        role:()=>'skip',isSk:()=>true,skIsVC:()=>false,barLenM:()=>.5,vcConds:()=>null});
      for(let t=join;t<.9;t+=.05)skipTick(t);
      const audio=await AC.startRendering();
      return [.24,.26,.35,.36,.58,.595,.61,.74,.76].map(t=>
        [0,1].map(j=>audio.getChannelData(j)[Math.round(t*48000)]));
    }""", join)
    # Master groove is already in the source. At .595 the new gate leads the
    # cycle boundary, so it reads near the end of the previous source cycle.
    for (t, layer), sample in zip([(.24, 0), (.26, 1), (.35, 1), (.36, -1), (.58, 1),
                                   (.595, 0), (.61, 0), (.74, 0), (.76, 1)], levels, strict=True):
        expected = [0, 0]
        if layer >= 0:
            gain = .8872404033 if layer == 0 else 1.0642942777
            if t == .58:
                assert sample[0] == 0 and sample[1] > .5
                continue
            expected[layer] = (.25 + (t - .1) % .5) * gain
        assert sample == pytest.approx(expected, abs=3e-5)


def test_chopper_combines_feel_with_master_and_accents(page):
    hits = page.evaluate("""async ()=>{
      window.AC=new OfflineAudioContext(1,44100,44100);
      const buf=AC.createBuffer(1,44100,44100);buf.getChannelData(0).fill(1);
      const p={n:1,res:16,seq:[-1,0,...Array(14).fill(-1)],chops:[[0,1]],autotune:false,
        _vm:{buf,dur:1,bits:[],hop:.01,f0:[],key:'voice'},_c:{in:AC.destination},
        shotTime:1,shotSwing:.2,shotDynamics:1,feelSeed:1,acc:[0,1,...Array(14).fill(0)],accAmt:50};
      const MX={t0:.1,grooveHits:true,info:{groove:{prof:[0,.1,-.1,...Array(13).fill(0)]}}};
      const vc=MASHUP.chopper({MX,heard:(id,p)=>p,voices:MASHUP.voice(),TR:{P:{}},barLenM:()=>2,
        skKey:()=>'C',isSk:()=>true,skFrom:()=>'vocals',skTrack:SLICETUNE.trackOf,
        skCond:()=>null,L:document});
      vc.vcTick('v',p,0);vc.vcTick('v',p,.05);
      const audio=await AC.startRendering();
      return p._sk.map(e=>[e.t,e.end,audio.getChannelData(0)[Math.round(.3*44100)]]);
    }""")
    hit, = hits
    assert hit == pytest.approx([.1 + .125 * 1.3 + .0023652248,
                                 .1 + .125 * 1.9 + .0069741801, 1.135 * 1.0642942777])
