"""A Vocal Chopper of whole words as the page plays it (static/mx-chopper.js vcTick, static/mx-words.js) against the server's render
(mix/vchop.py): the same words at the same times, as loud, cut and faded alike. The page's own scheduler runs in an offline audio context."""
import base64
from pathlib import Path

import numpy as np
import pytest

import digitalcrate
from conftest import SR
from digitalcrate.mix import vchop as V
from test_vocal_chopper_server import BPM, vc  # noqa: F401  (vc: two sung loops)

pytestmark = pytest.mark.ui
STATIC = Path(digitalcrate.__file__).parent / "static"
BAR = 240 / BPM

PLAY = r"""
async ({p, key, mat, frames, f0, hop, bits, lmed, bpm, passes, profile, step, from}) => {
  const bar=240/bpm, rate=44100, lead=1, len=lead+passes*(p.n||1)*bar+.5;
  window.AC=new OfflineAudioContext(2,Math.ceil(len*rate),rate);
  const raw=new Float32Array(Uint8Array.from(atob(mat),c=>c.charCodeAt(0)).buffer), buf=AC.createBuffer(2,frames,rate);
  for(let c=0;c<2;c++)buf.copyToChannel(raw.subarray(c*frames,(c+1)*frames),c);
  const MX={on:true,t0:lead,slots:{p},order:['p'],grooveHits:!!profile,info:{groove:{prof:profile}}}, skKey=()=>key;
  p._vm={buf,dur:frames/rate,hop,bits,lmed,f0:Float64Array.from(f0),key:'words',id:1};p._c={in:AC.destination};
  let chop=null;const words=MASHUP.words({MX,barLenM:()=>bar,skKey,vcByStep:(...a)=>chop.vcByStep(...a),vcChops:p=>p.chops,vcSung:(...a)=>chop.vcSung(...a),vcTuneOn:p=>chop.vcTuneOn(p)});
  const seen=[],V=MASHUP.voice(),voices={...V,start(a,b,c,t,o){seen.push([t,o.duration,o.gain,o.fade,o.offset]);return V.start(a,b,c,t,o)}};
  chop=MASHUP.chopper({MX,heard:(id,q)=>q,voices,TR:{P:{}},barLenM:()=>bar,skKey,isSk:()=>true,skFrom:f=>f,skTrack:SLICETUNE.trackOf,skCond:q=>q.cond,SKT:{},L:document,words});
  for(let now=from||0;now<len-.5;now+=step)chop.vcTick('p',p,now);
  const a=await AC.startRendering(),out=new Float32Array(2*passes*(p.n||1)*Math.round(bar*rate)),n=out.length/2;
  for(let c=0;c<2;c++)out.set(a.getChannelData(c).subarray(lead*rate,lead*rate+n),c*n);
  let s='';const u=new Uint8Array(out.buffer);for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode(...u.subarray(i,i+32768));
  return {audio:btoa(s),n,before:Math.max(...a.getChannelData(0).subarray(0,lead*rate)),seen,hits:p._sk.map(e=>[e.t,e.end]),log:(p._vlog||[]).map(e=>[e.step,e.j])};
}
"""


@pytest.fixture(scope="module")
def stage():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        for f in ("mx-voice.js", "slicetune.js", "stepgen.js", "mx-words.js", "mx-chopper.js"):
            page.add_script_tag(path=str(STATIC / f))
        yield page
        browser.close()


def both(page, p, tmp_path, passes=1, groove=None, step=.05, key="C"):
    pl = V.chop_plan(p, BPM, None, key, passes=passes)
    V.vchop_loop(p, BPM, tmp_path / "s.wav", key=key, passes=passes)
    import soundfile as sf
    want = sf.read(tmp_path / "s.wav", dtype="float32", always_2d=True)[0].T
    m, mat = pl["meta"], np.ascontiguousarray(pl["mat"], np.float32)
    page_part = {k: v for k, v in p.items() if k != "hitGroove"}
    got = page.evaluate(PLAY, dict(p=page_part, key=key, mat=base64.b64encode(mat.tobytes()).decode(), frames=mat.shape[1], f0=[float(x) for x in m["f0"]], hop=m["hop"],
                                   bits=m["bits"], lmed=m.get("lmed") or [], bpm=BPM, passes=passes, profile=p.get("hitGroove"), step=step))
    have = np.frombuffer(base64.b64decode(got["audio"]), np.float32).reshape(2, -1)
    return pl, want, have, got


def words(part, **k):
    m = V.material(part["loops"], 1, 16, BPM, words=True)
    return dict(part, chops=m["chops"], words=1, key="C", **k)


SEQ = [0, 0, 0, -1, 1, 1, 2, 2, 2, 2, -1, 3, 3, 3, 0, 0]
OFF = dict(off=True, amt=1, spd=0)
CASES = {
    "plain": {},
    "strengths": dict(wvel=[120 if i % 5 == 0 else 70 for i in range(16)], accAmt=80),
    "backwards": dict(cond=[{"fx": "reverse"}] + [None] * 5 + [{"fx": "reverse"}] + [None] * 9),
    "swing": dict(shotSwing=.3, shotTime=.6, shotDynamics=.8, feelSeed=5),
    "groove": dict(hitGroove=[0, .1, -.1, .2] * 4),
    "said again": dict(cond=[None] * 11 + [{"fx": "repeat"}] + [None] * 4, seq=[0, 0, 0, -1, 1, 1, 2, 2, 2, 2, -1, 3, 3, -1, -1, -1]),
    "sliding": dict(cond=[{"fx": "glide", "gd": 4}] + [None] * 15, seq=[0] * 8 + [1, 1, 1, -1, 2, 2, 2, -1]),      # (a run longer than the word: over the word)
    "moving": dict(vary=60, drift=30, fill=2, pseed=7),
}


@pytest.mark.parametrize("name", CASES)
def test_the_page_plays_words_as_the_server_renders_them(vc, stage, tmp_path, name):  # noqa: F811
    _, part, _, _ = vc
    p = words(part, tune=OFF, **{"seq": SEQ, **CASES[name]})
    pl, want, have, got = both(stage, p, tmp_path, passes=2 if name == "moving" else 1)
    n = min(want.shape[1], have.shape[1])
    a, b = want[:, :n].copy(), have[:, :n].copy()
    edge = int(.21 * SR)        # (the render is a loop: what comes before bar 1 is at its end; the page has just begun)
    a, b = a[:, :n - edge], b[:, :n - edge]
    first = [h for h in pl["hits"] if h["k"] == 0 and h["s0"] == 0]
    assert np.abs(a).max() > .05
    # (what is left is a start between two samples: the page's sounds there, the server's on the nearest; a slide adds a little at each of its steps)
    off = np.sqrt(np.mean((a - b) ** 2)) / np.sqrt(np.mean(a ** 2))
    assert off < (.3 if name == "sliding" else .06), (name, off, first and first[0]["lead"], got["seen"][:4])


def test_a_word_begins_before_its_step_and_the_first_before_bar_one(vc, stage, tmp_path):  # noqa: F811
    _, part, _, _ = vc
    p = words(part, tune=OFF, seq=SEQ)
    pl, _, _, got = both(stage, p, tmp_path)
    assert len(got["seen"]) == len(pl["hits"]) + 1                                     # (and the next cycle's first, begun before its bar line)
    for h, (t, *_) in zip(pl["hits"], got["seen"]):
        assert t - 1 == pytest.approx(h["startBeat"] * 60 / BPM, abs=1e-6), h["s0"]
    assert pl["hits"][0]["lead"] > .005 and got["seen"][0][0] < 1 and got["before"] > 0
    late = both(stage, p, tmp_path, step=.2)[3]                                       # (a clock that comes round late still finds each in time)
    assert late["seen"] == got["seen"]


def test_its_notes_are_the_servers(vc, stage, tmp_path):  # noqa: F811
    """The note chosen for a word is what the page's hit goes to, and moves with Transpose and the key as the server's does."""
    _, part, _, _ = vc
    note = [None] * 16
    note[0], note[4], note[11] = 62, 65, 59
    for more, key in (({}, "C"), (dict(trans=2), "C"), ({}, "Db"), (dict(cond=[{"fx": "pitch", "d": 3}] + [None] * 15), "C")):
        p = words(part, seq=SEQ, wnote=note, **more)
        ctgt = stage.evaluate("([p,f0,hop,dur,lmed,bits,key])=>{p._vm={dur,hop,f0,lmed,bits};const c=MASHUP.chopper({MX:{},voices:{},TR:{P:{}},skKey:()=>key,isSk:()=>true,skFrom:f=>f,L:document,barLenM:()=>2,skTrack:SLICETUNE.trackOf,skCond:q=>q.cond});window.C=c;window.Q=p;return p.chops.map((x,j)=>c.vcNote(p,j,null,0).tgt)}",
                              [p, *(lambda m: [[float(x) for x in m["f0"]], m["hop"], m["dur"], m.get("lmed") or [], m["bits"], key])(V.material(part["loops"], 1, 16, BPM, words=True))])
        assert all(x is not None for x in ctgt)
        spread = stage.evaluate("SLICETUNE.chopSpread(Q.chops.map((c,j)=>C.vcSung(Q,j)),SLICETUNE.keyOf('%s'))" % key)
        plan = V.chop_plan(dict(p, ctgt=spread), BPM, None, key, passes=1)["hits"]
        mine = stage.evaluate("C.vcPassOf(Q,0).runs.map(([s,L,j,f])=>{const w=C.vcByStep(Q,'wnote',0,127),e=SLICETUNE.fxOf(f,'pitch');return C.vcNote(Q,j,null,e?e.d:0,w[s]).tgt})")
        assert mine == [h["note"]["tgt"] for h in plan], (more, key)
        harm = stage.evaluate("C.vcHarm(Q)")
        assert [round(h["note"]["tgt"]) for h in plan] == [round(next(n[2] for n in harm["notes"] if n[0] == h["s0"])) for h in plan]
