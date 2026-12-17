"""The notes supplied for harmony follow the same passes as a Vocal Chopper render."""
import os
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from digitalcrate.mix import cycles, vchop

STATIC = Path(__file__).resolve().parents[1] / "digitalcrate/static"


@pytest.mark.ui
def test_harmony_follows_transpose_rests_fill_and_seeded_chances(tmp_path, monkeypatch):
    from playwright.sync_api import sync_playwright
    path = tmp_path / "voice.wav"
    sf.write(path, np.zeros((44100, 2)), 44100)
    meta = dict(file=str(path), bits=[], hop=.01, f0=[440] * 50 + [220 * 2 ** (5 / 12)] * 50)
    monkeypatch.setattr(vchop, "material", lambda *args: meta)
    part = dict(n=1, res=16, seq=[0] + [-1] * 15, chops=[[0, .5], [.5, 1]], autotune=False, trans=2, pseed=3)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("DC_TEST_BROWSER"))
        page = browser.new_page()
        for script in ("mx-voice.js", "slicetune.js", "mx-chopper.js"):
            page.add_script_tag(path=str(STATIC / script))
        for rule, count in [({"ab": "fill"}, 8), ({"ab": [1, 3]}, 3), ({"w": .5}, 4)]:
            p = dict(part, cond=[rule] + [None] * 15, fill=8 if count == 8 else 0)
            harmony = page.evaluate("""([p,f0]) => {
                const vc=MASHUP.chopper({MX:{},isSk:()=>true,skFrom:()=>"vocals",TR:{P:{}},voices:MASHUP.voice(),barLenM:()=>2,skKey:()=>'C',
                    skTrack:SLICETUNE.trackOf,skCond:p=>p.cond,L:document});
                p._vm={dur:1,hop:.01,bits:[],f0};
                const harm=vc.vcHarm(p);
                if(JSON.stringify(harm)!==JSON.stringify(vc.vcHarm(p)))throw Error('unstable harmony');
                return harm;
            }""", [p, meta["f0"]])
            plan = vchop.chop_plan(p, 120, key="C", passes=count)
            expected = [[16 * hit["k"], 1, round(hit["sung"] + hit["note"]["shift"])] for hit in plan["hits"]]
            assert harmony["notes"] == expected
            assert harmony["bars"] == count
            tones = cycles._sung_tones(harmony)
            assert all(not x for i, x in enumerate(tones) if i % 4)
            if count == 8:
                assert tones[::4] == [{4}] * 7 + [{11}]
        browser.close()
