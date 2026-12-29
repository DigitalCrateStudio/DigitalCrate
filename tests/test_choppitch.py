"""The pitch of Sample Chops worked out on the page (static/mx-choppitch.js): which notes a chop plays and which shifts leave them in the key, the spread over
all sixteen, the half bars a moved chop's piece holds, and a part from before it. Run under JavaScriptCore's jsc."""
import json

import numpy as np
import pytest

from digitalcrate.mix import schop as SC
from test_sample_chops_page import MOUNT, STUBS
from test_slicer_variations import JSC, STATIC, needs_jsc
import subprocess

SR = 22050
NOTE = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def js(tmp_path, body, **data):
    (tmp_path / "d.json").write_text(json.dumps(data))
    f = tmp_path / "t.js"
    f.write_text(STUBS + "".join(f"load({str(STATIC / n)!r});" for n in ("slicetune.js", "mx-pattern.js", "mx-choppitch.js", "mx-schop.js"))
                 + f"var DATA={str(tmp_path / 'd.json')!r};" + MOUNT + "var P=X.PITCH;" + body)
    r = subprocess.run([str(JSC), str(f)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(r.stdout)


def tones(midi, secs=2.0, overtones=6, cents=0, seed=0):
    """Notes held, each with its overtones, as a keyboard or a string section has them."""
    t, rnd = np.arange(int(secs * SR)) / SR, np.random.default_rng(seed)
    y = sum(np.sin(2 * np.pi * 440 * 2 ** ((m + cents / 100 - 69) / 12) * h * t + rnd.uniform(0, 6)) / h ** 1.3 for m in midi for h in range(1, overtones + 1))
    return (0.2 * y / np.abs(y).max()).round(5)


@needs_jsc
def test_the_notes_of_a_chop_are_heard_and_nothing_is_said_where_they_are_not_clear(tmp_path):
    rnd = np.random.default_rng(3)
    run_ = np.concatenate([tones([m], 0.15) for m in (60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71)])
    cases = [("a minor chord", tones([45, 57, 60, 64]), [0, 4, 9]), ("a major chord", tones([41, 53, 57, 60]), [0, 5, 9]), ("a seventh", tones([50, 57, 60, 65]), [0, 2, 5, 9]),
             ("one bass note", tones([33]), None), ("a short chord", tones([57, 60, 64], 0.3), [0, 4, 9]), ("a song 30 cents flat", tones([57, 60, 64], cents=-30), [0, 4, 9]),
             ("noise", rnd.normal(0, 0.1, SR * 2).round(5), None), ("every note in a row", run_, None), ("silence", np.zeros(SR), None)]
    got = js(tmp_path, "print(JSON.stringify(D.c.map(function(y){return P.notesIn(new Float32Array(y),D.sr,0,y.length/D.sr,0)})));", c=[c[1].tolist() for c in cases], sr=SR)
    assert {c[0]: g for c, g in zip(cases, got)} == {c[0]: c[2] for c in cases}


PART = """
function part(o){var bars=16*2,n=Math.round(bars*D.sr),m=new Float32Array(n),q=D.y;for(var i=0;i<q.length;i++)m[Math.round(D.at[i]*D.sr)]=0;
 q.forEach(function(y,i){for(var k=0;k<y.length;k++)m[Math.round(D.at[i]*D.sr)+k]=y[k]});
 return Object.assign({song:{track:1,bar0:0,k:1,semis:0},lines:Array.from({length:16},function(_,i){return i*8}),cutby:'chords',lay:['other'],way:'hold',taps:[],
  _sm:{bpm:120,semis:0,on:'other',mono:m,ch:[m,m],bufs:{other:1},buf:{sampleRate:D.sr,length:n},loops:new Map(),notes:null}},o)}
"""


@needs_jsc
def test_a_chord_stays_in_the_key_only_where_all_its_notes_do_and_the_spread_takes_only_those(tmp_path):
    chords = [[57, 60, 64], [53, 57, 60], [60, 64, 67], [55, 59, 62]] * 3 + [[57, 60, 64]] * 3   # (A minor, F, C, G; the last chop: noise)
    y = [tones(c, 1.9, seed=i).tolist() for i, c in enumerate(chords)] + [np.random.default_rng(1).normal(0, 0.1, int(1.9 * SR)).round(5).tolist()]
    got = js(tmp_path, PART + """MX.key='Am';var p=part({});var keep=[0,1,2,3,15].map(function(j){return P.inKey(p,j)}),s=P.spread(p);
      MX.key='';var none=P.inKey(p,0);MX.key='Am';p.trans=2;var up=P.inKey(p,0);print(JSON.stringify({keep:keep,s:s,none:none,up:up}));""", sr=SR, y=y, at=[2 * i for i in range(16)])
    assert got["keep"] == [[-7, -5, 0, 5, 7], [-5, 0, 2, 7], [-7, -5, 0, 5, 7], [-7, -2, 0, 5], None]
    assert got["none"] is None                                             # (no key: nothing to say)
    assert got["up"] == [-7, -2, 3, 5]                                     # (the song two semitones up: B minor's place in the key)
    s, ok = got["s"], {0: got["keep"][0], 1: got["keep"][1], 2: got["keep"][2], 3: got["keep"][3]}
    assert s[15] == 0 and all(abs(x) <= 5 for x in s) and all(s[j] in ok[j % 4] for j in range(12))
    assert all(a != b for a, b in zip(s[:15], s[1:15])) and len(set(s)) >= 3


@needs_jsc
def test_a_part_from_before_it_says_nothing_of_pitch_and_a_moved_one_keeps_what_was_set(tmp_path):
    got = js(tmp_path, """
var old={song:{track:1,bar0:0,k:1,semis:-1.5},lines:[],taps:[],ct:0},a=X.scOut(old);old.trans=3;old.ct=-20;old.coff={chords:[0,5],eighths:[0,0,0]};old.pm='tape';var b=JSON.parse(JSON.stringify(X.scOut(old)));
print(JSON.stringify({keys:Object.keys(JSON.parse(JSON.stringify(a))),at0:P.songAt({song:{semis:-1.5}}),b:b,at:P.songAt(old),c:[0,1,2].map(function(j){return P.coff(old,j)}),wild:P.coff({cutby:'eighths',coff:{eighths:['x',99]}},1)}));""")
    assert not {"trans", "ct", "coff", "pm"} & set(got["keys"]) and got["at0"] == -1.5
    assert got["b"]["trans"] == 3 and got["b"]["pm"] == "tape" and got["b"]["coff"] == {"chords": [0, 5] + [0] * 14}   # (ct is written with every part's)
    assert got["at"] == 1.3 and got["c"] == [0, 5, 0] and got["wild"] == 7


@needs_jsc
def test_a_pieces_half_bars_hold_the_chop_its_fade_and_its_release(tmp_path):
    cases = [dict(a=4.0, b=6.0, r=20, fade=30, bpm=120), dict(a=0.0, b=0.5, r=0, fade=0, bpm=120), dict(a=30.9, b=32.0, r=2000, fade=200, bpm=120), dict(a=3.99, b=5.99, r=20, fade=0, bpm=93.7)]
    got = js(tmp_path, "print(JSON.stringify(D.c.map(function(c){return P.halfBars({xfade:c.fade,adsr:{r:c.r}},c,c.bpm)})));", c=cases)
    for c, (h0, h1) in zip(cases, got):
        hb = 120 / c["bpm"]
        assert 0 <= h0 < h1 <= 32 and (h0 == 0 or h0 * hb <= c["a"] - hb + 1e-6) and (h1 == 32 or h1 * hb >= c["b"] + (c["r"] + c["fade"]) / 1000 + hb - 1e-6)
    assert got[0] == [3, 8]
    for c, g in zip(cases, got):                                       # (and the server's are the same)
        assert list(SC.piece_halves(c, c["fade"], SC.clean_adsr(dict(r=c["r"]))["r"], c["bpm"])) == g


@needs_jsc
def test_one_chop_on_sixteen_keys_plays_the_scale_from_its_own_chord(tmp_path):
    chords = [[57, 60, 64], [53, 57, 60]] + [[57, 60, 64]] * 13                               # (A minor, F; the last chop: noise)
    y = [tones(c, 1.9, seed=i).tolist() for i, c in enumerate(chords)] + [np.random.default_rng(1).normal(0, 0.1, int(1.9 * SR)).round(5).tolist()]
    got = js(tmp_path, PART + """MX.key='Am';var p=part({}),a=[0,1,15].map(function(j){return P.keysFor(p,j)}),stay=P.keysFor(p,1).filter(function(d){return P.keyStays(p,1,d)});
      p.coff={chords:[2]};var up=P.keysFor(p,0);MX.key='';print(JSON.stringify({a:a,stay:stay,unsure:P.keyStays(p,15,0),up:up,none:P.keysFor(p,0)}));""", sr=SR, y=y, at=[2 * i for i in range(16)])
    scale = {9, 11, 0, 2, 4, 5, 7}
    for notes, root in zip([*got["a"], got["up"]], (9, 5, 9, 11)):
        assert len(notes) == 16 and notes == sorted(set(notes)) and notes[7] == 0 and -14 <= notes[0] and notes[-1] <= 14
        assert all((root + d) % 12 in scale for d in notes)
    assert got["stay"] == [-12, -10, -5, 0, 2, 7, 12, 14] and got["unsure"] is None and got["none"] == list(range(-7, 9))


@needs_jsc
def test_a_notes_own_semitones_are_kept_only_when_it_has_any(tmp_path):
    got = js(tmp_path, """var p={song:{track:1,bar0:0},lines:[],taps:[{s:0,j:1,len:2},{s:4,j:1,len:2,d:-5},{s:8,j:1,len:1,d:0},{s:9,j:1,len:1,d:99}]};print(JSON.stringify(X.scOut(p).taps));""")
    assert got == [dict(s=0, j=1, len=2), dict(s=4, j=1, len=2, d=-5), dict(s=8, j=1, len=1), dict(s=9, j=1, len=1, d=14)]


@needs_jsc
def test_the_page_and_the_server_read_a_moved_note_alike(tmp_path):
    """Its semitones, whether it goes as tape and how fast, for parts as they are and as they shouldn't be."""
    taps = [dict(s=0, j=0, len=1), dict(s=2, j=1, len=1, d=9), dict(s=4, j=2, len=1, d=-99), dict(s=6, j=1, len=1, d=-5), dict(s=8, j=3, len=1, d=2.5)]
    base = dict(song=dict(track=1, bar0=0, k=1, semis=0), lines=list(range(0, 128, 8)), cutby="chords", bpm=120, taps=taps)
    parts = [base, dict(base, coff=dict(chords=[3, 5, 0, -7] + [0] * 12)), dict(base, pm="tape"), dict(base, pm="tape", coff=dict(chords=[3, 5, 99, "x"]))]
    got = js(tmp_path, """print(JSON.stringify(D.p.map(function(p){return X.scOut(p).taps.map(function(n){var d=P.noteOf(n.d),m=P.coff(p,n.j)+d;return [n.s,n.j,m,P.tapes(p,n.j,d)?Math.pow(2,m/12):1]})})));""", p=parts)
    for p, g in zip(parts, got):
        want = [[s, j, move, SC.chop_rate(p, move)] for s, j, move, _, _ in SC.lane_notes(p, 120)]
        assert [x[:3] for x in g] == [x[:3] for x in want] and np.allclose([x[3] for x in g], [x[3] for x in want]), p
