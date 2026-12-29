"""Sample Chops' lane read and written through the pattern model (static/mx-pattern.js), under JavaScriptCore's jsc: a lane nobody edits stays as it was, whatever
is in it; an edit changes only what it is of; and what plays is what the server reads."""
import json
import random

import numpy as np

from digitalcrate.mix import schop as SC
from test_choppitch import js
from test_sample_chops_passes import random_lanes
from test_slicer_variations import STATIC, needs_jsc

MODEL = "var PAT=MASHUP.pattern({isSk:function(){return false},isRk:function(){return false}}).PAT;"


def part(taps, **kw):
    return dict(song=dict(track=1, bar0=0, k=1, semis=0), lines=list(range(0, 128, 8)), taps=taps, n=2, **kw)


@needs_jsc
def test_a_lane_written_back_as_it_was_read_is_the_same_text(tmp_path):
    rnd = random.Random(3)
    odd = [[dict(s=4, j=1, len=9), dict(s=6, j=2, len=2)], [dict(s=8, j=1, len=2), dict(s=2, j=0, len=1)], [dict(s=3, j=0, len=1), dict(s=3, j=5, len=2)],
           [dict(s=30, j=4, len=12), dict(s=40, j=4, len=2)], [dict(s=0, j=3, len=4, d=5, v=64)], []]
    lanes = odd + [[dict(s=rnd.randrange(40), j=rnd.randrange(16), len=rnd.randint(1, 9), **rnd.choice([{}, dict(d=-3), dict(v=50)])) for _ in range(rnd.randint(1, 14))] for _ in range(60)]
    got = js(tmp_path, MODEL + "print(JSON.stringify(D.p.map(function(p){var a=JSON.stringify(p),r=PAT.of(p),b=PAT.set(p,r);return [a===JSON.stringify(p),b,r.hits.map(function(h){return [h.s,h.lane,h.len]})]})));",
             p=[part(t) for t in lanes])
    for taps, (same, wrote, hits) in zip(lanes, got):
        assert same and not wrote, taps
        want = SC.clean_taps(taps)                                       # (what plays, each note up to the next: the one voice's)
        assert [h[:2] for h in hits] == [[t[0], t[1]] for t in want]
        assert [h[2] for h in hits] == [min(t[2], (want[i + 1][0] if i + 1 < len(want) else 32) - t[0]) for i, t in enumerate(want)]


@needs_jsc
def test_an_edit_changes_its_notes_and_leaves_the_others_as_they_were(tmp_path):
    taps = [dict(s=0, j=0, len=4), dict(s=4, j=2, len=2, d=5, v=64), dict(s=8, j=3, len=6), dict(s=40, j=1, len=2)]   # (the last is past the lane's end)
    got = js(tmp_path, MODEL + """function go(f){var p=JSON.parse(JSON.stringify(D.p)),r=f(PAT.of(p));PAT.set(p,r.pat);return p.taps}
      print(JSON.stringify([go(function(q){return PAT.move(q,[4,5],1,8,false)}),go(function(q){return PAT.move(q,[4,5],0,14,true)}),go(function(q){return PAT.duplicate(q,[0,1,2,3,4,5])}),
        go(function(q){return PAT.resize(q,[0,1,2,3],3,-2)}),go(function(q){return PAT.resize(q,[4,5],5,20)}),go(function(q){return PAT.remove(q,[8,9,10,11,12,13])}),
        go(function(q){return PAT.paste(q,PAT.copy(q,[4,5]),20)})]));""", p=part(taps))
    a, b, c, d = taps
    say = lambda x: (x["s"], x["j"], x["len"], x.get("d"), x.get("v"))  # noqa: E731
    have = [sorted(map(say, g)) for g in got]
    want = [[a, dict(s=8, j=3, len=4), dict(b, s=12, j=3), d], [a, b, c, dict(b, s=18), d], [a, b, dict(a, s=6), dict(b, s=10), dict(s=12, j=3, len=2), d],
            [dict(a, len=2), b, c, d], [a, dict(b, len=4), c, d], [a, b, d], [a, b, c, dict(b, s=20), d]]
    for h, w in zip(have, want):
        assert h == sorted(map(say, w)), (h, w)


@needs_jsc
def test_the_lanes_length_and_a_strength_are_said_only_when_set(tmp_path):
    got = js(tmp_path, "print(JSON.stringify(D.p.map(function(p){return X.scOut(p).taps})));", p=[part([dict(s=0, j=0, len=1), dict(s=1, j=0, len=1, v=127), dict(s=2, j=0, len=1, v=64), dict(s=3, j=0, len=1, v=0)])])
    assert got == [[dict(s=0, j=0, len=1), dict(s=1, j=0, len=1), dict(s=2, j=0, len=1, v=64), dict(s=3, j=0, len=1)]]


def rules(rnd, n):
    """A lane's notes with a rule here and there, a strength and semitones"""
    at = sorted(rnd.sample(range(32), n))
    return [dict(s=s, j=rnd.randrange(16), len=rnd.randint(1, 4), **rnd.choice([{}, dict(v=rnd.randint(1, 126))]), **rnd.choice([{}, dict(d=rnd.randint(-14, 14) or 1)]),
                 **rnd.choice([{}, {}, dict(c=dict(ab=[2, 4])), dict(c=dict(w=0.5)), dict(c=dict(ab="fill")), dict(c=dict(ab="nofill", w=0.7))])) for s in at]


@needs_jsc
def test_a_pass_of_the_lane_moves_and_rests_notes_and_never_adds_any(tmp_path):
    rnd = random.Random(9)
    lanes = [part(rules(rnd, rnd.randint(1, 14)), fill=4, vary=v, drift=d, pseed=rnd.randint(1, 9999)) for v, d in [(0, 0), (100, 0), (30, 0), (-40, 0), (0, 50), (60, 25)] for _ in range(8)]
    got = js(tmp_path, "print(JSON.stringify(D.p.map(function(p){return [0,1,2,3,4,5,6,7,11,40].map(function(k){return X.lane.pass(p,k).map(function(n){return [n.t.s,n.j,n.d]})})})));", p=lanes)
    ks = [0, 1, 2, 3, 4, 5, 6, 7, 11, 40]
    for p, passes in zip(lanes, got):
        T = {t["s"]: t for t in p["taps"]}
        own = {(t["j"], t.get("d", 0)) for t in p["taps"]}
        for k, plays in zip(ks, passes):
            assert [x[0] for x in plays] == sorted({x[0] for x in plays}) and all(x[0] in T and (x[1], x[2]) in own for x in plays)
            on = {x[0] for x in plays}
            for s, t in T.items():
                ab = (t.get("c") or {}).get("ab")
                if (ab == [2, 4] and k % 4 != 1) or (ab == "fill" and k % 4 != 3) or (ab == "nofill" and k % 4 == 3):
                    assert s not in on                                  # (off its loops it rests)
                elif not p["drift"] and not (t.get("c") or {}).get("w"):
                    assert s in on
            assert len([s for s, t in T.items() if s not in on and not t.get("c")]) <= round(p["drift"] / 100 * len(T))   # (Density drift: at most this share)
            if not p["vary"]:
                assert all((x[1], x[2]) == (T[x[0]]["j"], T[x[0]].get("d", 0)) for x in plays)


@needs_jsc
def test_a_lane_with_nothing_left_to_chance_plays_as_it_is_written(tmp_path):
    taps = [dict(s=4, j=1, len=2, d=5), dict(s=0, j=0, len=4, v=60)]
    got = js(tmp_path, "print(JSON.stringify([0,7].map(function(k){return X.lane.pass(D.p,k).map(function(n){return [n.t.s,n.j,n.d]})})));", p=part(taps, pseed=77))
    assert got == [[[0, 0, 0], [4, 1, 5]]] * 2


@needs_jsc
def test_a_notes_rule_goes_with_it_and_only_its_loops_and_chance_are_kept(tmp_path):
    taps = [dict(s=0, j=0, len=2, c=dict(ab=[1, 2], w=0.5)), dict(s=4, j=2, len=2)]
    got = js(tmp_path, MODEL + """var p=D.p,r=PAT.move(PAT.of(p),[0,1],3,8,true);PAT.set(p,r.pat);print(JSON.stringify([p.taps,X.scOut(D.q).taps]));""", p=part(taps),
             q=part([dict(s=0, j=0, len=1, c=dict(w=1)), dict(s=1, j=0, len=1, c=dict(ab=[9, 9], fx="stutter")), dict(s=2, j=0, len=1, c=dict(ab="fill", w=0.25, fx="reverse"))]))
    assert got[0] == [taps[0], taps[1], dict(s=8, j=3, len=2, c=dict(ab=[1, 2], w=0.5))]
    assert got[1] == [dict(s=0, j=0, len=1), dict(s=1, j=0, len=1), dict(s=2, j=0, len=1, c=dict(w=0.25, ab="fill"))]


@needs_jsc
def test_the_page_plays_the_notes_the_server_renders(tmp_path):
    """Which notes on which loop, on which chop and pitch, how long after their line, how long and how loud, for lanes of every kind, bad ones too."""
    parts = [dict(p, gh=1) for p in random_lanes(160)]
    got = js(tmp_path, f"load({str(STATIC / 'mx-voice.js')!r});var VO=MASHUP.voice();" + """
var Y=MASHUP.schop({voices:VO,pitch:MASHUP.chopPitch({MX:MX,api:none,decode:none,TR:{},L:el}),PAT:MASHUP.pattern({isSk:function(){return false},isRk:function(){return false}}).PAT,api:none,apply:none,
 barLenM:function(){return 240/MX.bpm},chain:none,decode:none,draw:none,hpush:none,L:el,MX:MX,play:none,role:function(){return 'schop'},save:none,state:none,stopSrc:none,sync:none,tkKept:none,TR:{},trHist:none,trSM:none,trVol:none});
print(JSON.stringify(D.p.map(function(p,i){MX.bpm=[120,87.5,40][i%3];MX.grooveHits=!!p.hitGroove;MX.info={groove:{prof:p.hitGroove||null}};var sl=60/MX.bpm/4,steps=16*([1,2,4,8].indexOf(p.n)>=0?p.n:2),C=Y.scTimes(p,Y.scBpm(p)),N=[];
 for(var k=0;k<D.k[i];k++)Y.lane.pass(p,k).forEach(function(n){var h=Y.lane.heard(p,n.t,k*steps+n.t.s,sl),m=Y.PITCH.coff(p,n.j)+n.d,c=C[n.j],r=Y.PITCH.tapes(p,n.j,n.d)?Math.pow(2,m/12):1;N.push([k*steps+n.t.s,n.j,m,h.len,(c.b-c.a)/r,h.after,h.amp])});
 return N.map(function(x,q){var y=q+1<N.length?N[q+1]:N[0].concat(),at=(q+1<N.length?y[0]:y[0]+D.k[i]*steps),l=[(at-x[0])*sl+y[5]-x[5]];if(p.way!=='loop'&&p.way!=='pong')l.push(x[4]);if(p.way!=='shot')l.push(x[3]);return [x[0],x[1],x[2],Math.min.apply(null,l),x[5],x[6]]})})));""",
             p=parts, k=[SC.lane_passes(p) for p in parts])
    n = 0
    for i, (p, g) in enumerate(zip(parts, got)):
        want = [[s, j, move, off, o, v / 127 * gain] for s, j, move, off, v, o, gain in SC.lane_hits(p, [120, 87.5, 40][i % 3])]
        assert [x[:3] for x in g] == [x[:3] for x in want], p
        assert not want or np.allclose(np.array(g, float)[:, 3:], np.array(want, float)[:, 3:], atol=1e-6, rtol=0), p
        n += len(want)
    assert n > 2000
