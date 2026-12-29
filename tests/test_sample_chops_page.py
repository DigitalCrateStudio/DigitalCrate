"""Sample Chops on the page (static/mx-schop.js) held to the server (mix/schop.py): where each key's chop begins, its
braces and a looping chop's audio are worked out twice, once to play and once to render, and must come out the same.
The page's functions are run here under JavaScriptCore's jsc."""
import json
import random
import subprocess

import numpy as np

from digitalcrate.mix import schop as SC
from test_slicer_variations import JSC, STATIC, needs_jsc

STUBS = """
var window=this;window.addEventListener=function(){};var setInterval=function(){return 0},requestAnimationFrame=function(){return 0};
var st={tab:'S'},BLEND={},esc=String,toast=function(){},url=String;
var AC={currentTime:0,state:'running',createBuffer:function(ch,n,sr){var d=[];for(var c=0;c<ch;c++)d.push(new Float32Array(n));
  return {numberOfChannels:ch,length:n,sampleRate:sr,duration:n/sr,getChannelData:function(c){return d[c]}}}};
var MX={bpm:120,slots:{},order:[],hist:{},hpos:{},recent:{}},none=function(){};
var el={addEventListener:none,querySelector:function(){return null},querySelectorAll:function(){return []}};
"""
MOUNT = """
var X=MASHUP.schop({pitch:MASHUP.chopPitch({MX:MX,api:none,decode:none,TR:{},L:el}),PAT:MASHUP.pattern({isSk:function(){return false},isRk:function(){return false}}).PAT,api:none,apply:none,barLenM:function(){return 240/MX.bpm},chain:none,decode:none,draw:none,hpush:none,L:el,MX:MX,
  play:none,role:function(){return 'schop'},save:none,state:function(){return {slots:{}}},stopSrc:none,sync:none,tkKept:function(){return {}},
  TR:{},trHist:none,trSM:none,trVol:none});
var D=JSON.parse(readFile(DATA));
"""


def run(tmp_path, body, **data):
    (tmp_path / "data.json").write_text(json.dumps(data))
    f = tmp_path / "t.js"
    f.write_text(STUBS + f"load({str(STATIC / 'mx-pattern.js')!r});load({str(STATIC / 'mx-choppitch.js')!r});load({str(STATIC / 'mx-schop.js')!r});var DATA={str(tmp_path / 'data.json')!r};" + MOUNT + body)
    r = subprocess.run([str(JSC), str(f)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(r.stdout)


def random_parts(n, rnd):
    """Parts as a person leaves them: lines anywhere in order, either way of cutting, braces unmoved, moved a little,
    moved past what holds them, and written badly."""
    out = []
    for i in range(n):
        lines = sorted(rnd.sample(range(128), 16))
        if i % 9 == 0:
            lines = lines[:12]   # (not sixteen: both sides fall back to a chop a bar)

        def brace():
            pick = lambda span: rnd.choice([None, None, 0, round(rnd.uniform(-span, span), 1), rnd.choice([-99999, 99999]), "x"])
            return rnd.choice([None, {}, dict(a=pick(400), b=pick(400), ls=pick(2000), le=pick(2000))])
        out.append(dict(lines=lines, cutby=rnd.choice(["chords", "chords", "eighths", None]), bar8=rnd.choice([0, 3, 14, 99, -2, 2.7, None, "x"]),
                        braces=rnd.choice([None, dict(chords=[brace() for _ in range(rnd.choice([0, 5, 16]))],
                                                      eighths=[brace() for _ in range(rnd.choice([0, 16]))])]),
                        brbpm=rnd.choice([None, 120, 93.4, 0, "x"])))
    return out


@needs_jsc
def test_the_page_and_the_server_put_every_brace_in_the_same_place(tmp_path):
    parts, bpms = random_parts(120, random.Random(5)), [120, 87.5, 174]
    got = run(tmp_path, "print(JSON.stringify(D.parts.map(function(p,i){return {lines:X.scLines(p).map(function(c){return [c.e,c.n]}),"
                        "t:X.scTimes(p,D.bpms[i%3]).map(function(c){return [c.a,c.b,c.ls,c.le,c.g]})}})));", parts=parts, bpms=bpms)
    for i, (p, g) in enumerate(zip(parts, got)):
        assert g["lines"] == [list(x) for x in SC.chop_lines(p)], p
        want = [[c["a"], c["b"], c["ls"], c["le"], c["g"]] for c in SC.chop_times(p, bpms[i % 3])]
        assert np.allclose(np.array(g["t"]), np.array(want), atol=1e-9, rtol=0), p
        t = np.array(want)
        assert (t[:, 1] >= t[:, 0] + 0.03 - 1e-9).all() and (t[:, 2] >= t[:, 0]).all() and (t[:, 3] <= t[:, 1] + 1e-9).all() and (t[:, 2] < t[:, 3]).all()


@needs_jsc
def test_the_page_and_the_server_make_a_looping_chop_the_same_audio(tmp_path):
    """Loop, and back and forth, with no fade, a fade and one longer than half the loop; a loop at the very start of
    the audio and one against its end (what carries on past them is silence on both sides)."""
    sr, n = 8000, 16000
    rnd = np.random.default_rng(2)
    mix = (rnd.standard_normal((2, n)) * 0.3).astype(np.float32)
    cases = [dict(a=0.25, ls=0.5, le=0.75, fade=0), dict(a=0.25, ls=0.5, le=0.75, fade=30), dict(a=0.25, ls=0.5, le=0.75, fade=900),
             dict(a=0.0, ls=0.0, le=0.2, fade=30), dict(a=1.6, ls=1.8, le=2.0, fade=50), dict(a=0.5, ls=0.5001, le=0.5002, fade=30),
             dict(a=0.3333, ls=0.71234, le=1.23456, fade=17)]
    got = run(tmp_path, """
var p={lines:[],xfade:0,_sm:{buf:{sampleRate:D.sr,length:D.mix[0].length},ch:D.mix.map(function(c){return new Float32Array(c)}),loops:new Map()}};
print(JSON.stringify(D.cases.map(function(c){p.xfade=c.fade;return ['loop','pong'].map(function(w){var r=X.scLoopBuf(p,c,w);
  return {lead:r.lead,L:r.L,ch:[0,1].map(function(k){return Array.from(r.buf.getChannelData(k))})}})})));""",
              sr=sr, mix=mix.tolist(), cases=cases)
    for c, pair in zip(cases, got):
        for way, g in zip(("loop", "pong"), pair):
            want, lead = SC.loop_audio(mix, sr, c["a"], c["ls"], c["le"], c["fade"], way == "pong")
            assert round(g["lead"] * sr) == lead and np.array(g["ch"]).shape == want.shape, (c, way)
            assert np.allclose(np.array(g["ch"]), want, atol=2e-6, rtol=0), (c, way)
