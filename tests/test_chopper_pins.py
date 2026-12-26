"""A chopper saved before whole words (p.words) existed plays, renders and exports to the bit what it did: its render's name and samples, its
passes on the server and in the page, its signature on the strip, its notes in the Live set. The values below were taken before the change; one that
moves means a saved mix sounds different."""
import hashlib
import json

import pytest

from digitalcrate.mix import slicer_live as SL
from digitalcrate.mix import vchop as V
from digitalcrate.mix.strip import _skip_sig
from test_kind_pins import fp
from test_slicer_variations import needs_jsc, run_js
from test_vocal_chopper_server import BPM, vc  # noqa: F401  (its fixture: two sung loops)

CHOPS = [[0.02, 0.09], [0.14, 0.24], [0.27, 0.31], [0.52, 0.66], [0.8, 0.93]]
BASE = dict(chops=CHOPS, key="Am")
CASES = {
    "plain": dict(seq=[0, 0, -1, 1, 1, 2, -1, -1, 3, 3, 3, -1, 4, -1, 0, 0]),
    "starts, accents": dict(seq=[2, 2, 2, 1, 4, 1, -1, 0, 0, 3, 3, 1, 1, 2, 2, 2], nst=[1, 0, 1, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 0], acc=[1, 0] * 8, accAmt=70, ctgt=[57, 60, 64, 59, 62]),
    "effects on the track": dict(seq=[0, 0, 0, 1, 1, 1, -1, 2, 2, 3, 3, 3, -1, 4, 4, 4], acond={"fx": "reverse", "fw": 0.4}, vary=6, drift=12, fill=2, pseed=577648178, ctgt=[57, 60, 64, 59, 62]),
    "repeats, a chop's rule": dict(seq=[3, 3, 4, 4, 4, -1, 0, 0, 0, 1, -1, 3, 3, 3, 2, -1], acond={"fx": "repeat", "fw": 0.6}, vary=-20, pseed=91, ccond=[None, {"fx": [{"fx": "reverse"}, {"fx": "glide", "fw": 0.5, "gd": -7}]}]),
    "songs moved, offsets": dict(seq=[0, -1, 1, 1, 2, 3, -1, 4, 4, -1, 0, 1, 2, 2, -1, 3], ctgt=[57, 60, 64, 59, 62], coff=[0, 2, 0, -3, 0], trans=2, wheel=1, moved=True),
    "tune off, two bars": dict(seq=[0, 0, 1, -1] * 8, n=2, tune=dict(amt=1, spd=0, off=True), formant="keep", shotSwing=0.2, shotTime=0.5, feelSeed=9),
    "strength, melody": dict(seq=[0, 0, 1, 1, 2, 2, 3, 3, 4, 4, -1, -1, 0, 0, 1, 1], tune=dict(amt=0.6, spd=80), pitch=[{"n": 4, "g": 0}] + [None] * 7 + [{"n": 7, "g": 0}] + [None] * 7, hitGroove=[0, 0.1] * 8),
}


def part_of(part, name):
    q = dict(CASES[name])
    p = dict(part, **BASE, **q)
    if p.pop("moved", None):
        p["loops"] = [dict(p["loops"][0], semis=-1), dict(p["loops"][1], semis=4)]
    return p


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True, default=float).encode()).hexdigest()[:12]


def taken(stems, part, name, tmp_path):
    p = part_of(part, name)
    f = stems.skip_render(p, BPM, key="Am")
    pl = V.chop_plan(p, BPM, None, "Am")
    hits = [[h["k"], h["s0"], h["L"], h["j"], h["fx"], h["A"], h["B"], h["note"], round(h["vel"], 6), h["bend"], h.get("startBeat"), h.get("endBeat")] for h in pl["hits"]]
    parts = tmp_path / "parts"
    parts.mkdir(exist_ok=True)
    reg = dict(pads=[], keys={})
    notes, beats = SL.build(p, BPM, parts, reg, tmp_path, key="Am")
    live = sha([[round(t, 6), n, round(d, 6), v, w] for t, n, d, v, w in notes] + [beats, [x["name"] for x in reg["pads"]]])
    return [f.name, fp(f)[4], pl["P"], sha(hits), sha(_skip_sig(p)), live]


PINS = {   # (name, its samples, passes, hits, the strip's signature, the notes in Live)
    "plain": ["sk-97fc33ba0e1f9371.wav", "e30900896e8f", 1, "c753eb469711", "a91726c4a119", "f9f88c7a043e"],
    "starts, accents": ["sk-e3990447d19c1d26.wav", "844a80965534", 1, "40d3aaf1a791", "915131199017", "377b09e14d7a"],
    "effects on the track": ["sk-5f84d0345faa6aa8.wav", "1d43318c8e67", 2, "4a2ef5864b70", "c15f9e403983", "f725001ec0ce"],
    "repeats, a chop's rule": ["sk-9c7232b04ab12c1c.wav", "db27d26e36fc", 2, "89ddf6c6a6b0", "a2df7c51a9e8", "8fc51a814395"],
    "songs moved, offsets": ["sk-638526a015439ef2.wav", "68bac2acc847", 1, "5389ce0c6cc2", "0094f1808f0b", "142aa0eed7a5"],
    "tune off, two bars": ["sk-f2e57d8966754a54.wav", "6a9af41a890a", 1, "a08a6482edf9", "9ff2262ec344", "6baae2e95330"],
    "strength, melody": ["sk-e491283b996eecda.wav", "dbce43428ab5", 1, "0ef4e8f6febd", "1565f7698a24", "757cf9a67c19"],
}
PAGE = "c65442fa4b19"
MATERIAL = "9720ca8dada1"


@pytest.mark.parametrize("name", CASES)
def test_a_saved_chopper_is_as_it_was(vc, tmp_path, name):  # noqa: F811
    stems, part, _, _ = vc
    got = taken(stems, part, name, tmp_path)
    assert got == PINS[name], got


def test_a_waveform_and_its_chops_are_as_they_were(vc):  # noqa: F811
    _, part, _, _ = vc
    m = V.material(part["loops"], 1, 16, BPM)
    got = sha([m["chops"], m["notes"], m["lprop"], m["bits"], m["lmed"], m["sig"], sorted(m)])
    assert got == MATERIAL, got


@needs_jsc
def test_the_pages_passes_are_as_they_were(tmp_path):
    cases = [dict(seq=c["seq"], count=5, cond=[c["acond"] if j >= 0 else None for j in c["seq"]] if c.get("acond") else None, fill=c.get("fill", 0), vary=c.get("vary", 0),
                  drift=c.get("drift", 0), seed=c.get("pseed", 1), **({"nst": c["nst"]} if c.get("nst") else {})) for c in CASES.values()]
    got = run_js(tmp_path, f"print(JSON.stringify({json.dumps(cases)}.map(C=>[0,1,2,3].map(k=>{{const r=S.chopPass(C,k);return [r.seq,r.fx,S.chopRuns(r.seq,r.fx)]}}))));")
    got = json.loads(got)
    assert sha(got) == PAGE, sha(got)
