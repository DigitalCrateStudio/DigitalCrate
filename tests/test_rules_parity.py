"""The rules that shape a part's sound, held to each other: the page plays them (static/studio.js, mx-voice.js) and the
server renders them for the play strip and the Live set (mix/core.py, render.py, kinds.py). Each is given the same
values, the awkward ones too (halfway between two steps, out of range, nothing, not a number), and must say the same.
(A Sample Chops part: test_sample_chops_page.py. A slicer's steps and tune: test_slicer_variations.py, test_slicer_tune.py.)"""
import json
import random
import subprocess

import numpy as np
import pytest

from digitalcrate.mix import core, kinds as K, render as R
from test_slicer_variations import JSC, STATIC, needs_jsc

pytestmark = needs_jsc
STUBS = """
var window=this,BL={},BLEND=BL,TR={},clamp=function(v,a,b){return Math.max(a,Math.min(b,v))};
function AudioBuffer(o){var d=[];for(var c=0;c<o.numberOfChannels;c++)d.push(new Float32Array(o.length));
  return {length:o.length,numberOfChannels:o.numberOfChannels,sampleRate:o.sampleRate,getChannelData:function(c){return d[c]},copyToChannel:function(x,c){d[c].set(x)}}}
"""
PARTS = [("  BL.REVERBS = {", "  // (one buffer per room"), ("  BL.REV_HC = ", "  // the shared reverbs beside"), ("  BL.tenvOf = ", "  BL.tenvOn"),
         ("  BL.shotFeel = ", "  BL.shotPhraseSig"), ("  TR.prClean = ", "  TR.prFine"), ("  TR.prLen = ", "\n"), ("  TR.pieceBars = ", "\n"),
         ("  TR.loopBeats = ", "  // a stem track's Shape (")]


def page(tmp_path, body, **data):
    """What the page's own functions, cut out of its file, make of data (D in body)."""
    src = (STATIC / "studio.js").read_text()

    def piece(a, b):
        i = src.index(a)
        return src[i:src.index(b, i) if b in src[i:] else src.index("\n", i)]
    (tmp_path / "d.json").write_text(json.dumps(data))
    f = tmp_path / "t.js"
    f.write_text(STUBS + "\n".join(piece(a, b) for a, b in PARTS) + f"\nload({str(STATIC / 'mx-voice.js')!r});var D=JSON.parse(readFile({str(tmp_path / 'd.json')!r}));" + body)
    r = subprocess.run([str(JSC), str(f)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(r.stdout)


def test_a_tracks_own_reverb(tmp_path):
    rnd = random.Random(1)
    v = [None, {}, dict(type="hall"), dict(type="attic", decay=2)]
    v += [dict(type=rnd.choice(["room", "plate", "hall", None, "x"]), decay=rnd.choice([None, "", True, 0, 0.25, 0.35, 1.05, 2.25, 99, "1.5", rnd.uniform(0, 8)]),
               pre=rnd.choice([None, 0, 0.5, 1.5, 2.5, 500, -4, rnd.uniform(0, 210)]), hc=rnd.choice([None, 10, 1000.5, 4000.5, 8999.5, 9000, 20000, rnd.uniform(900, 9100)]))
          for _ in range(300)]
    base = [rnd.choice([dict(type="hall", decay=3.2), dict(type="room", decay=0), dict(type="x", decay=1.1)]) for _ in v]
    got = page(tmp_path, "print(JSON.stringify(D.v.map(function(x,i){var r=BL.rvbRes(x,D.base[i]);return [BL.rvbClean(x)||null,[r.type,r.decay,r.pre,r.hc]]})))", v=v, base=base)
    for x, b, (clean, res) in zip(v, base, got):
        assert (core.rvb_clean(x), list(core.rvb_res(x, b["type"], b["decay"]))) == (clean, res), (x, b)


def test_transients_amount(tmp_path):
    v = [None, "x", 0, 100, -3, 140, *(x / 2 for x in range(201))]
    got = page(tmp_path, "print(JSON.stringify(D.v.map(function(x){return BL.tenvOf({tenv:x})})))", v=v)
    assert [R.clean_tenv(x) for x in v] == got


@pytest.mark.parametrize("back", [False, True])
def test_transients_and_fades_on_a_loop(tmp_path, back):
    """The same loop, mirrored or not, each sound faded after its hit, then in and out: the same samples."""
    sr, n = 22050, 22050
    rng = np.random.default_rng(4)
    y = rng.normal(0, 0.002, (2, n))
    for at in (0, 3000, 7311, 11025, 16040, 21900):
        k = np.arange(min(3000, n - at))
        y[:, at:at + len(k)] += 0.7 * np.exp(-k / 500) * rng.normal(0, 1, (2, len(k)))
    y = (y[:, ::-1] if back else y).astype(np.float32)                 # (either way it plays with its hits forward)
    p = dict(track=1, n=1, tenv=40, back=back, fadein=0.5, fadeout=1.25)
    got = page(tmp_path, """var b=AudioBuffer({length:D.y[0].length,numberOfChannels:2,sampleRate:D.sr});D.y.forEach(function(x,c){b.copyToChannel(Float32Array.from(x),c)});
var o=TR.faded(b,D.p);print(JSON.stringify([0,1].map(function(c){return Array.from(o.getChannelData(c))})))""", y=y.tolist(), sr=sr, p=p)
    z = y[:, ::-1] if back else y
    hits = R.transient_hits(z, sr)
    want = R.fade_loop(R.transients_loop(z, sr, 40), *R.clean_fades((0.5, 1.25), 4), n / 4)
    assert len(hits) >= 5 and np.allclose(np.array(got), want, atol=2e-5, rtol=0)


def test_fades_never_overlap(tmp_path):
    rnd = random.Random(2)
    v = [dict(track=1, n=rnd.choice([1, 2, 4]), fadein=rnd.choice([None, 0, -1, 3, 99, rnd.uniform(0, 9)]), fadeout=rnd.choice([None, 0, 5, 99, rnd.uniform(0, 9)])) for _ in range(200)]
    got = page(tmp_path, "print(JSON.stringify(D.v.map(TR.fades)))", v=v)
    assert np.allclose(got, [R.clean_fades((p["fadein"], p["fadeout"]), 4 * p["n"]) for p in v], atol=1e-4)


def test_pitch_areas(tmp_path):
    """To a quarter of a step and to a cent, a later one over an earlier one, joined where they are alike."""
    rnd = random.Random(3)
    v = [[[rnd.randrange(-16, 300) / 8, rnd.randrange(-16, 300) / 8, rnd.choice([0, 3, -2, 40, rnd.randrange(-1300, 1300) / 100, rnd.randrange(-96, 96) / 8])]
          for _ in range(rnd.randrange(0, 6))] for _ in range(400)]
    v += [[[a, a + 4, s / 200]] for a in (0, 8) for s in range(-60, 60)]
    got = page(tmp_path, "print(JSON.stringify(D.v.map(function(x){return TR.prClean(x,32)})))", v=v)
    for x, g in zip(v, got):
        assert [list(a) for a in R.clean_pr(x, 32)] == g, x


def test_swing_timing_and_dynamics_of_a_hit(tmp_path):
    rnd = random.Random(4)
    v = [dict(p=dict(shotSwing=rnd.choice([None, 0, 0.2, 0.9]), shotTime=rnd.choice([None, 0, 0.4, 1, 3]), shotDynamics=rnd.choice([None, 0, 0.5, 2]),
                     feelSeed=rnd.choice([None, 1, 7, 2147483647, 2147483648])), s=rnd.randrange(64), step=rnd.choice([0.02, 0.125, 0.3]), m=rnd.choice([0, 0.01, -0.02])) for _ in range(400)]
    got = page(tmp_path, "var V=MASHUP.voice(new Set());print(JSON.stringify(D.v.map(function(x){var f=V.feel(x.p,x.s,x.step,x.m);return [f.offset,f.gain]})))", v=v)
    assert np.allclose(got, [K.feel_offset_gain(x["p"], x["s"], x["step"], x["m"]) for x in v], atol=1e-12, rtol=0)
