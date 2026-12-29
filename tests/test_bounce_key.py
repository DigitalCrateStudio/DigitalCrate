"""The key a bounce is filed in: the one it was heard in (the mix's, the sketch's), not that of the one sample it is stored as a child of."""
import base64
import io
import json
import subprocess

import numpy as np
import pytest
import soundfile as sf

from digitalcrate import config as C
from digitalcrate import conform, edit, serve
from digitalcrate.db import connect
from test_later import parent  # noqa: F401  (a library of one sample)
from test_slicer_variations import JSC, STATIC, needs_jsc


@pytest.fixture
def library(parent, monkeypatch):  # noqa: F811
    """The one sample is in D major, with a root; the sound model is left out."""
    monkeypatch.setattr(edit, "heard", lambda y: (b"\1\2", "{}"))
    monkeypatch.setattr(serve, "set_fav", lambda *a: None)
    con = connect()
    con.execute("UPDATE samples SET key='D', scale='major', camelot='10B', note='C#'")
    con.commit()
    return con


def bounced(con, **req):
    y = np.random.default_rng(1).standard_normal((C.SR, 2)) * .1
    f = io.BytesIO()
    sf.write(f, y, C.SR, format="WAV")
    row = serve.bounce(dict(dict(parent="p.wav", wav=base64.b64encode(f.getvalue()).decode(), kind="loop", bpm=120, bars=1, prefix="Mix", name="Knock"), **req))
    r = con.execute("SELECT * FROM samples WHERE id=?", (row["id"],)).fetchone()
    return row, r


def test_bars_kept_from_a_mix_are_in_the_key_of_the_mix(library):
    """In A minor, over a sample in D major: filed as D they came back into the mix two semitones too low."""
    row, r = bounced(library, key="Am", later=True, category="Chords & Keys")
    assert (r["key"], r["scale"], r["camelot"], r["key_from"], r["note"]) == ("A", "minor", "8A", "given", None)
    assert (row["key"], row["cam"], row["note"]) == ("Am", "8A", "") and "08A-Am" in row["path"]
    assert conform.plan(dict(r), 0, "Am")[0] == 0 and conform.plan(dict(r), 0, "C")[0] == 0 and conform.plan(dict(r), 0, "Bm")[0] == 2
    # a mix in major over it, and one that is in the sample's own key
    assert [bounced(library, key=k)[0]["key"] for k in ("F#", "D", "Dm", "A minor")] == ["F#", "D", "Dm", "Am"]


def test_a_mix_without_a_key_has_none(library):
    """Drums alone, or no track with a key: the page says null, and one track's key isn't taken for all of it."""
    row, r = bounced(library, key=None, category="Percussion")
    assert (row["key"], row["cam"], row["note"], r["key_from"], r["note"]) == ("", "", "", "none", None) and "nokey" in row["path"]
    assert conform.plan(dict(r, category="Chords & Keys"), 0, "Am")[0] == 0


def test_what_was_moved_nowhere_keeps_the_key_of_its_sample(library):
    """A pattern of one sample's slices, with no key set for the project: in the sample's own, as before."""
    for req in (dict(key=""), {}):
        row, r = bounced(library, prefix="Pads", **req)
        assert (row["key"], row["note"], r["key_from"]) == ("D", "C#", "track")


def test_an_edit_of_a_sample_is_filed_as_before(parent, monkeypatch):  # noqa: F811
    """Tuned onto the notes of its relative major a voice is still in minor; to another minor it is in that; a shift moves its key and its root."""
    monkeypatch.setattr(edit, "heard", lambda y: (b"\1\2", "{}"))
    p, y = dict(parent, note="G"), np.random.default_rng(1).standard_normal((2, C.SR)).astype(np.float32) * .1
    got = lambda **o: (lambda r: (r["key"], r["cam"], r["note"]))(edit.store(p, "p.wav", y, o))      # noqa: E731
    assert got() == ("Cm", "5A", "G") and got(semis=2.0) == ("Dm", "7A", "A")
    assert got(tune_key="D#") == ("Cm", "5A", "G") and got(tune_key="F minor") == ("Fm", "4A", "G")
    assert edit.store(dict(p, key_from="none"), "p.wav", y, {})["key"] == ""


@pytest.mark.parametrize("frm, key, songs, want", [("other", "Am", (1,), ("Am", "given")), ("drums", "Am", (1,), ("", "none")), ("other", None, (1, 2), ("", "none")),
                                                   ("other", None, (1,), ("D", "track"))])
def test_a_slicer_bounced_to_a_layer(library, tmp_path, monkeypatch, frm, key, songs, want):
    """In the mix's key; drums in none; layers of several songs with no key set in none either; one song's, moved nowhere, in its own."""
    from digitalcrate import layers, stems
    library.execute("INSERT INTO tracks(id,path,artist,title) VALUES(2,'b.wav','Ben Ash','Low Tide')")
    library.commit()
    f = tmp_path / "skip.wav"
    sf.write(f, np.random.default_rng(1).standard_normal((C.SR, 2)) * .1, C.SR)
    monkeypatch.setattr(stems, "skip_render", lambda *a, **k: f)
    monkeypatch.setattr(layers, "save", lambda *a, **k: {})
    row = serve.bounce_skip(dict(bpm=120, key=key, skip={"from": frm, "seq": [0], "n": 1, "loops": [dict(track=t, bar0=0) for t in songs]}))["row"]
    assert (row["key"], library.execute("SELECT key_from FROM samples WHERE id=?", (row["id"],)).fetchone()[0]) == want


@needs_jsc
def test_the_key_a_sketch_is_heard_in(tmp_path):
    js = (STATIC / "studio.js").read_text()
    code = js[js.index("const laneSolo="):].split("\n", 1)[0] + "\n" + js[js.index("function skKeyNow"):js.index("async function skBounce")]
    cases = [("Am", [[0, {}], [1, {}]]), ("Am", [[1, dict(nat=True)], [0, {}]]), ("Am", [[0, dict(nat=True)]]), ("Am", [[2, {}]]), ("Am", [["drums", {}]]), ("", [[0, {}], [1, {}]]),
             ("", [[0, {}], [0, {}], [2, {}]]), ("", [[0, {}], [1, dict(mute=True)]]), ("", [[0, {}], [1, dict(solo=True)]]), ("", [])]
    f = tmp_path / "t.js"
    f.write_text("""const F={key:0,cat:1},S=[['D','Vocals'],['Em','Chords & Keys'],['C','Percussion'],['','Textures & Field']];var PROJ={},SK={};
""" + code + f"""
for(const [key,l] of {json.dumps(cases)}){{PROJ.key=key;SK.lanes=l.map(([i,o])=>i==='drums'?{{type:'drums',pads:[],...o}}:{{i,...o}});print(JSON.stringify(skKeyNow()))}}""")
    r = subprocess.run([str(JSC), str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    # the project's, where a lane follows it; a lane kept in its own key alone: that; drums: none; no project key: what they share, or none
    assert [json.loads(x) for x in r.stdout.split()] == ["Am", "Am", "D", None, None, None, "D", "D", "Em", None]


@needs_jsc
def test_keeping_the_last_bars_sends_the_key_of_the_mix(tmp_path):
    """Set, or worked out by the app at that moment; null for drums alone and where there is none."""
    js = (STATIC / "mx-keep.js").read_text()
    said = js[js.index("key:from.keyed"):].split(",prefix:")[0]
    f = tmp_path / "t.js"
    f.write_text("for(const [k,key] of [[true,'Am'],[false,'Am'],[true,''],[true,null]]){const from={keyed:k},h={key};print(JSON.stringify({" + said + "}.key))}")
    r = subprocess.run([str(JSC), str(f)], capture_output=True, text=True, timeout=60)
    assert [json.loads(x) for x in r.stdout.split()] == ["Am", None, None, None], r.stderr
    assert "key=MX.key||(MX.info&&MX.info.key)||''" in js
