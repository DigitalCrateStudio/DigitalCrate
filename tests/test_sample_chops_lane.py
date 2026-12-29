"""Sample Chops' lane read and written through the pattern model (static/mx-pattern.js), under JavaScriptCore's jsc: a lane nobody edits stays as it was, whatever
is in it; an edit changes only what it is of; and what plays is what the server reads."""
import json
import random

from digitalcrate.mix import schop as SC
from test_choppitch import js
from test_slicer_variations import needs_jsc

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
