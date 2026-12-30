"""The notes of what was kept from a mix, or bounced: its own, measured from its audio once nothing plays, never those of the one sample it is stored as a
child of; and until then everything that reads them runs without. Nothing else in the library is measured again."""
import json
import subprocess

import numpy as np
import pytest
import soundfile as sf

from digitalcrate import build, edit, later, quiet, serve
from digitalcrate import config as C
from digitalcrate.mix import pitch
from test_bounce_key import bounced, library  # noqa: F401
from test_later import parent  # noqa: F401
from test_later_readers import lib, readers  # noqa: F401
from test_slicer_variations import JSC, STATIC, needs_jsc

A, CC, E = 440.0, 523.25, 659.26


def chord(*hz, seconds=2.0):
    t = np.arange(int(C.SR * seconds)) / C.SR
    y = sum(np.sin(2 * np.pi * f * t) for f in hz).astype(np.float32) * .15
    return np.stack([y, y])


def parent_of(con, where="s.category='Chords & Keys'"):
    return dict(con.execute(f"SELECT s.*, t.artist, t.title FROM samples s JOIN tracks t ON t.id=s.track_id WHERE {where} LIMIT 1").fetchone())


def keep(con, y, *, ops=True, **k):
    p = parent_of(con)
    return edit.store(p, p["path"], y, dict(semis=0.0), "Knock", override=dict(kind="loop", bpm=120, bars=1, tag="from a mix", key="Am",
                      ops=dict(bounce=dict(mix=1)) if ops else {}), prefix="Mix", **k)


def notes(con, sid):
    return np.array(json.loads(con.execute("SELECT chroma FROM samples WHERE id=?", (sid,)).fetchone()[0]))


def loudest(ch):
    return sorted(np.argsort(-ch)[:3].tolist())


def model(monkeypatch):
    """The sound model, left out: how often it was asked."""
    asked = []
    v = np.random.default_rng(9).standard_normal(512).astype(np.float16).tobytes()
    monkeypatch.setattr(edit, "heard", lambda y: asked.append(1) or (v, '{"dark": 0.1}'))
    return asked


def test_kept_while_a_mix_plays_it_has_none_until_they_are_measured(lib, monkeypatch):  # noqa: F811
    asked = model(monkeypatch)
    monkeypatch.setattr(edit, "own_notes", lambda y: pytest.fail("measured while it plays"))
    row = keep(lib, chord(A, CC, E), later=True)
    assert not notes(lib, row["id"]).any() and later.due() and not asked
    lib.execute("INSERT INTO favorites(path, sample_id, label) VALUES(?,?,'kept')", (row["path"], row["id"]))
    lib.commit()
    for see in readers(lib).values():
        see(row["path"])
    picks = build.partners_for(row["id"])
    assert picks and np.isfinite([p[1:] for p in picks]).all()


def test_then_they_are_those_of_its_audio(lib, monkeypatch):  # noqa: F811
    asked = model(monkeypatch)
    row = keep(lib, chord(A, CC, E), later=True)
    at = lambda: next(k for k, r in enumerate(build.cached(lib)["rows"]) if r["id"] == row["id"])      # noqa: E731
    assert not build.cached(lib)["chroma"][at()].any()
    assert later.finish() == 1 and asked == [1] and not later.due() and later.finish() == 0
    assert loudest(notes(lib, row["id"])) == [0, 4, 9]                          # (C, E, A)
    assert loudest(build.cached(lib)["chroma"][at()]) == [0, 4, 9]              # (what the server had kept is read again)


def test_bounced_with_nothing_playing_they_are_measured_at_once(library):  # noqa: F811
    _, r = bounced(library, key="Am")
    assert np.count_nonzero(json.loads(r["chroma"])) > 6 and json.loads(r["ops"])["own_notes"] is True and not later.due()      # (noise: a little of everything)


def test_a_parent_the_sound_model_never_heard_leaves_nothing_undone(lib, monkeypatch):  # noqa: F811
    """Kept while it plays, but with nothing to borrow: the model is asked at once, and then so are the notes."""
    asked = model(monkeypatch)
    lib.execute("UPDATE samples SET clap=NULL WHERE category='Chords & Keys'")
    lib.commit()
    row = keep(lib, chord(A, CC, E), later=True)
    assert asked == [1] and loudest(notes(lib, row["id"])) == [0, 4, 9] and not later.due()


def test_in_a_library_from_before_only_what_was_bounced_is_measured(lib, monkeypatch):  # noqa: F811
    asked = model(monkeypatch)
    old, plain = keep(lib, chord(A, CC, E)), keep(lib, chord(A, CC, E), ops=False)
    theirs = parent_of(lib)["chroma"]
    o = json.loads(lib.execute("SELECT ops FROM samples WHERE id=?", (old["id"],)).fetchone()[0])
    o.pop("own_notes")
    lib.execute("UPDATE samples SET chroma=?, ops=? WHERE id=?", (theirs, json.dumps(o), old["id"]))     # (as they were filed until now)
    lib.commit()
    del asked[:]
    rest = lambda: [tuple(r) for r in lib.execute("SELECT rowid, * FROM samples WHERE id!=? ORDER BY id", (old["id"],))]     # noqa: E731
    was, sound = rest(), lib.execute("SELECT clap, mood_sims FROM samples WHERE id=?", (old["id"],)).fetchone()
    assert later.due() and later.finish() == 1 and not later.due()
    assert loudest(notes(lib, old["id"])) == [0, 4, 9] and rest() == was
    assert not asked and tuple(lib.execute("SELECT clap, mood_sims FROM samples WHERE id=?", (old["id"],)).fetchone()) == tuple(sound)     # (no model for that)
    assert np.allclose(notes(lib, plain["id"]), json.loads(theirs), atol=1e-3)           # an edit is its sample still: moved with it, as before


@pytest.mark.parametrize("before", (False, True))
def test_an_edit_of_one_that_is_not_measured_yet(lib, monkeypatch, before):  # noqa: F811
    model(monkeypatch)
    kept = keep(lib, chord(A, CC, E), later=True)
    if before:     # (made before this: its parent's notes in it)
        lib.execute("UPDATE samples SET chroma=? WHERE id=?", (parent_of(lib)["chroma"], kept["id"]))
        lib.commit()
    p = parent_of(lib, f"s.id='{kept['id']}'")
    got = edit.store(p, p["path"], chord(A, CC, E), dict(semis=0.0))
    assert loudest(notes(lib, got["id"])) == [0, 4, 9]
    wait = edit.store(p, p["path"], chord(A, CC, E), dict(semis=0.0), later=True)
    assert not notes(lib, wait["id"]).any() and later.finish() == 2 and loudest(notes(lib, wait["id"])) == [0, 4, 9]


def test_one_whose_file_is_gone_has_none_and_is_not_tried_for_ever(lib, monkeypatch):  # noqa: F811
    model(monkeypatch)
    row = keep(lib, chord(A, CC, E), later=True)
    lib.execute("UPDATE samples SET chroma=? WHERE id=?", (parent_of(lib)["chroma"], row["id"]))
    lib.commit()
    (C.LIB_ROOT / row["path"]).unlink()
    assert later.finish() == 1 and not later.due() and not notes(lib, row["id"]).any()


def test_silence_is_measured_once(lib, monkeypatch):  # noqa: F811
    model(monkeypatch)
    keep(lib, np.zeros((2, C.SR), np.float32), later=True)
    assert later.finish() == 1 and not later.due()


def test_goes_well_with_takes_unknown_notes_for_neither_good_nor_bad(lib, monkeypatch):  # noqa: F811
    """By key, tempo, role and sound alone: in the order of the key's own score, between the best and the worst its notes could have made of it."""
    model(monkeypatch)
    row = keep(lib, chord(A, CC, E), later=True)
    d = build.cached(lib)
    i = np.array([next(k for k, r in enumerate(d["rows"]) if r["id"] == row["id"])])
    harm = lambda ch: build.compat_block(dict(d, chroma=ch), i)["harm"][0]      # noqa: E731
    cam = build.camelot_score(d["num"][i], d["minor"][i], d["num"], d["minor"])
    others = np.arange(d["n"]) != i[0]
    none = harm(d["chroma"])
    assert np.allclose(none[others], (.65 * cam + .35 * build.NOTES_NEUTRAL)[others])
    # a pair that is measured scores as it did
    ch = d["chroma"].copy()
    ch[i] = ch[0]
    norm = ch / np.linalg.norm(ch, axis=1, keepdims=True)
    assert np.allclose(harm(ch), .65 * cam + .35 * (norm @ norm[0]), atol=1e-6)


def test_its_fit_in_a_mix_is_open_until_then(lib, monkeypatch):  # noqa: F811
    W = np.zeros((1, 12))
    W[0, [0, 4, 9]] = 1.0
    monkeypatch.setattr(pitch, "cycle_target", lambda *a, **k: (W, 0.0))
    ch = np.zeros((2, 12))
    ch[1, [0, 4, 9]] = 1.0
    rows = [dict(path="kept.wav", category="Chords & Keys"), dict(path="other.wav", category="Chords & Keys")]
    F, _, mode = pitch._fit_samples(lib, {}, 1, rows, ch, np.zeros(2, int))
    assert mode == "new" and F[0, 0] == 0.5 and F[1, 0] > 0.9


# ---------- the page that kept it: its picks are asked for once nothing plays, and are never its parent's

@pytest.fixture
def silence(monkeypatch):
    """What plays, and for how long nothing has."""
    now = dict(on=False, since=0.0)
    monkeypatch.setattr(quiet, "now", lambda but=(): now["on"])
    monkeypatch.setattr(quiet, "since", lambda: 0.0 if now["on"] else now["since"])
    return now


def test_its_picks_come_once_nothing_plays_and_it_is_measured(lib, monkeypatch, silence):  # noqa: F811
    model(monkeypatch)
    row = keep(lib, chord(A, CC, E), later=True)
    assert row["wait"] is True and "partners" not in row
    ask = lambda: serve.partners_later(row["id"])["partners"]      # noqa: E731
    silence.update(on=True)
    monkeypatch.setattr(build, "partners_for", lambda sid: pytest.fail("scored while it plays"))
    assert ask() is None
    silence.update(on=False, since=100.0)
    assert ask() is None                                             # (still to be measured)


def test_and_then_they_are_its_own(lib, monkeypatch, silence):  # noqa: F811
    model(monkeypatch)
    row = keep(lib, chord(A, CC, E), later=True)
    later.finish()
    silence.update(since=100.0)
    got = serve.partners_later(row["id"])["partners"]
    assert got and got == build.partners_for(row["id"]) and row["id"] not in [p[0] for p in got]
    silence.update(on=True)
    assert serve.partners_later(row["id"])["partners"] is None and serve.partners_later("gone")["partners"] == []


def test_when_it_can_not_be_measured_they_come_all_the_same(lib, monkeypatch, silence):  # noqa: F811
    """Background work is paused, or memory stays low: after five minutes of silence they are told by what is known."""
    model(monkeypatch)
    row = keep(lib, chord(A, CC, E), later=True)
    silence.update(since=serve.PARTNERS_LATEST + 1)
    assert serve.partners_later(row["id"])["partners"] and later.due()


def test_what_is_measured_at_once_has_nothing_to_wait_for(library):  # noqa: F811
    assert "wait" not in bounced(library, key="Am")[0] and bounced(library, key="Am", later=True)[0]["wait"] is True


@needs_jsc
def test_the_page_shows_none_until_then_and_asks_again(tmp_path):
    js = (STATIC / "studio.js").read_text()
    shell = (STATIC / "shell.js").read_text()
    f = tmp_path / "t.js"
    f.write_text("""
const names=['id','path','cat','sub','kind','cam','key','bpm','dur','env','note','bars','start','parent','root','ops','tid'],F=Object.fromEntries(names.map((n,k)=>[n,k]));
const S=[names.map(()=>'')],P=[[[0,.9,.9,.9]]],BYID=new Map([['s0',0]]),byPath=new Map(),BYTRACK=new Map(),FAV=new Map(),st={sel:1},said=[],asked=[];
let P_READY=true,P_FAIL=false,GWF='',tick=null,filled=0,plays='mashup',answer=null,goHTML;
const goFill=()=>filled++,goList=i=>P[i]||[],prowHTML=j=>'<row '+j+'>',paintGWHead=()=>{},setTimeout=()=>{},setInterval=f=>{tick=f;return 7},clearInterval=()=>{tick=null};
const window={CRATE:{playing:()=>plays}},api=async u=>{asked.push(u);if(answer==='error')throw new Error('no');return {partners:answer}};
""" + js[js.index("const goIn="):js.index("function wavBytes")] + shell[shell.index("goHTML=function"):shell.index("function paintGWHead")] + """
const row=(id,x)=>Object.assign({id,path:id+'.wav'},x),out=[];
(async()=>{
 const a=addRow(0,row('k1',{wait:true})),b=addRow(0,row('k2',{partners:[['s0',.5,.5,.5]]})),c=addRow(0,row('k3',{}));
 out.push(P[a],goHTML(a),P[b],P[c]===P[0]);
 await goLook();out.push(asked.length);
 plays='';await goLook();out.push(asked[0],P[a],filled);
 answer='error';await goLook();out.push(P[a],!!tick);
 answer=[['s0',.7,.7,.7],['unknown',.6,.6,.6]];await goLook();out.push(P[a],filled,!!tick,goHTML(a));
 print(JSON.stringify(out))})();
""")
    r = subprocess.run([JSC, str(f)], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else pytest.fail(r.stderr)
    assert got[0] is None and "after the music stops" in got[1] and "row" not in got[1] and got[2] == [[0, .5, .5, .5]] and got[3] is True
    assert got[4] == 0                                               # (nothing is asked while it plays)
    assert got[5:8] == ["api/partners?id=k1", None, 0] and got[8:10] == [None, True]
    assert got[10:] == [[[0, .7, .7, .7]], 1, False, "<row 0>"]
