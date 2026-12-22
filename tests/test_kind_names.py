"""What a track is called when it has no name of its own (BL.KIND in studio.js, NAMES in mix/kinds.py): one list on each
side, looked up by kind. A Vocal Chopper shares the Step Slicer's role (skip), so a list read by role called it one.

    pytest --ui tests/test_kind_names.py
"""
import json

import pytest

from digitalcrate.mix import kinds as K, live_export
from test_part_parity import CHOP, SHOT, signal  # noqa: F401  (the fixture)
from test_kind_roundtrip import rt_site, rt_browser, added, settle  # noqa: F401  (the fixtures)
from test_vocal_chopper import _chopper

SLICE = dict(CHOP, chops=None, seq=[0, -1] * 8, cond=None, artist="Kit", title="Song", **{"from": "drums"})


def test_a_track_is_named_by_its_kind():
    name = K.track_name
    assert name("skip", CHOP) == "Vocal Chopper" and name("skip", SLICE) == "Step Slicer" and name("skip", None) == "Step Slicer"
    assert [name(r, {}) for r in ("drums", "other", "vocals", "oneshot", "vox", "pad", "rack")] == \
        ["Drums", "Other", "Vocals", "One-shot", "Vocal one-shot", "Pad", "Drum rack"]
    assert name("bass", dict(track=1, bounce="b.wav")) == "Bass"       # (a bounced file in a stem's place is still that stem)


def test_the_live_set_names_each_track_by_its_kind_and_keeps_a_name_given(signal, monkeypatch):
    """The names the Live set's tracks get: a chopper's is its own, not the Step Slicer's; a renamed track keeps its name.
    (The set's writer is stood in for, so this runs without Live installed.)"""
    from digitalcrate import als

    class Wrote(Exception):
        pass

    def write(dest, name, tracks, *a, **kw):
        raise Wrote([t["label"] for t in tracks])
    monkeypatch.setattr(als, "write_mashup", write)
    monkeypatch.setattr(live_export, "skip_loop", lambda p, bpm, f, **kw: __import__("shutil").copy(signal, f))
    slots = dict(v1=CHOP, v2=CHOP, s1=SLICE, o1=SHOT, x1=dict(SHOT, stem="vox"))
    sec = dict(label="A", order=list(slots), slots=slots, roles=dict(v1="skip", v2="skip", s1="skip", o1="oneshot", x1="vox"))
    with pytest.raises(Wrote) as e:
        live_export.export("Names", 60, "C", [sec], effects="dry", to=signal.parent / "set" / "Names.als", reveal=False, extras=(),
                           names=dict(v2="Lead"), nums=dict(v1=9, v2=10, s1=3))
    labels = e.value.args[0]
    want = ("Vocal Chopper", "Lead", "Step Slicer", "One-shot", "Vocal one-shot")
    assert len(labels) == 5 and all(w in got for w, got in zip(want, labels)), labels
    assert "Step Slicer" not in labels[0] and "Chopper" not in labels[1]


@pytest.fixture(scope="module")
def named(rt_site, rt_browser):
    """A mashup with a drums loop, a one-shot, a vocal one-shot, a Step Slicer and a Vocal Chopper; two snapshots of it, the
    chopper's, the slicer's and the one-shots' steps moved in the second."""
    ctx = rt_browser.new_context(viewport={"width": 1440, "height": 1000})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(rt_site["base"])
    page.click("#tabM")
    page.wait_for_selector("#mxadd")
    page.evaluate("CRATE.MX.key='C';CRATE.MX.bpm=120;CRATE.vcStart({vbars:999})")
    ids = {kind: added(page, kind) for kind in ("drums", "oneshot", "skip")}
    ids["vchop"] = _chopper(page)
    settle(page)
    page.evaluate("CRATE.MX.on&&CRATE.mxPlay(false)")
    page.click("#sncap")
    page.wait_for_function("CRATE.MX.snaps.length===1")
    page.evaluate("""ids=>{const M=CRATE.MX;for(const k of ['skip','vchop']){const q=M.slots[ids[k]].seq;q.push(q.shift())}
      M.slots[ids.oneshot].steps=[2,6];CRATE.mxSave();CRATE.setTab('M')}""", ids)
    page.click("#sncap")
    page.wait_for_function("CRATE.MX.snaps.length===2")
    yield dict(page=page, ids=ids)
    ctx.close()
    assert not errors, errors


@pytest.mark.ui
def test_the_page_and_the_server_use_the_same_names(named):
    assert named["page"].evaluate("Object.fromEntries(BLEND.KINDS.map(k=>[k,CRATE.TR.name(k)]))") == K.NAMES


@pytest.mark.ui
def test_a_snapshot_chip_names_the_vocal_chopper(named):
    page = named["page"]
    chip = page.locator('.snchip[data-sn="1"]')
    said = [x.strip() for x in chip.locator(".snk").all_inner_texts()]
    assert said == ["step slicer", "vocal chopper", "one-shot"]
    assert "changed: step slicer, vocal chopper, one-shot" in chip.get_attribute("title")


@pytest.mark.ui
def test_the_groove_menu_the_picker_and_the_readouts_say_vocal_chopper(named):
    page, ids = named["page"], named["ids"]
    num = page.evaluate("CRATE.MX.num")
    opts = page.locator("#mxgroove option").all_inner_texts()
    assert f"{num[ids['vchop']]} vocal chopper" in opts and f"{num[ids['skip']]} step slicer" in opts
    for kind, name in (("vchop", "vocal chopper"), ("skip", "step slicer"), ("oneshot", "one-shot")):
        page.click(f'[data-trmore="{ids[kind]}"]')
        page.click(f'[data-mxcpsnap="{ids[kind]}"]')
        assert f"Copy this {name} track to snapshots" in page.inner_text(f'[data-sncpfor="{ids[kind]}"]')
        page.click(f'[data-sncpfor="{ids[kind]}"] [data-sncpx]')
    # Spatial FX's readout of what is pulled back now
    said = page.evaluate("""id=>{let el=document.getElementById('brnow');const made=!el;if(made){el=document.body.appendChild(document.createElement('span'));el.id='brnow'}
      const was=BREATH.now;BREATH.now={tracks:{[id]:{q:{hall:.5},lvl:.5}}};BREATH.paint({on:true,owners:[1]});const t=el.textContent;BREATH.now=was;if(made)el.remove();return t}""", ids["vchop"])
    assert said == f"{num[ids['vchop']]} vocal chopper 50%"


@pytest.mark.ui
def test_the_play_strip_plays_and_names_every_kind_and_keeps_a_name_given(named):
    """The strip's cards: each track by its kind's name, its icon, and there (a slicer's and a chopper's were called "Skip"
    and counted as missing: the server says nothing of their song, as of a rack's); a renamed track by its name, as typed."""
    page, ids = named["page"], named["ids"]
    page.evaluate("id=>{CRATE.MX.names[id]='my lead'}", ids["oneshot"])
    page.click("#snplay")
    page.wait_for_function("CRATE.PB.on&&CRATE.PB.ready", timeout=90000)
    assert page.evaluate("Object.keys(CRATE.PB.missing)") == []
    card = lambda kind, side: page.locator(f'[data-pbside="{side}"][data-pbslot="{ids[kind]}"]')
    for side in "ab":
        for kind, name in (("drums", "Drums"), ("skip", "⏭ Step Slicer"), ("vchop", "✂ Vocal Chopper"), ("oneshot", "✦ my lead")):
            assert card(kind, side).locator(".mxname").inner_text().endswith(name), (kind, side)
        assert "layers" in card("skip", side).inner_text() and "chops" in card("vchop", side).inner_text()
        assert "NaN" not in page.inner_text("#pb")
    assert page.evaluate("id=>['a','b'].every(s=>{const v=CRATE.PB.voice(id,s);return !!(v&&v.buf)})", ids["vchop"])
    page.evaluate("id=>{delete CRATE.MX.names[id]}", ids["oneshot"])
    page.click("#pbback")
    page.wait_for_function("!CRATE.PB.on")


@pytest.mark.ui
def test_a_choppers_own_words_when_it_is_renamed_and_in_layers(named):
    """The rename field's placeholder is the chopper's own word, and typing it is no name of its own; Layers keeps a chopper
    under Vocal Choppers, and does not put it over a Step Slicer."""
    page, ids = named["page"], named["ids"]
    page.click(f'[data-trmore="{ids["vchop"]}"]')
    page.click(f'[data-mxrename="{ids["vchop"]}"]')
    box = page.locator(f'[data-mxrenin="{ids["vchop"]}"]')
    assert box.get_attribute("placeholder") == "Vocal Chopper"
    box.fill("Vocal Chopper"); box.press("Enter")
    assert page.evaluate("id=>CRATE.MX.names[id]||null", ids["vchop"]) is None
    page.click(f'[data-mxfav="{ids["vchop"]}"]')
    page.wait_for_selector("#lypop")
    assert "under Vocal Choppers" in page.inner_text("#lypop")
    page.click("#lypop [data-lypopopen]")
    page.wait_for_selector('[data-lygrp="vchop"]')
    assert page.locator('[data-lygrp="vchop"] h4').text_content().startswith("Vocal Choppers") and page.locator('[data-lygrp="skip"]').count() == 0
    n, slicer = page.evaluate("id=>[CRATE.MX.order.length,CRATE.MX.slots[id].from]", ids["skip"])
    page.click('[data-lygrp="vchop"] [data-lyput]')
    settle(page)
    assert page.evaluate("id=>CRATE.MX.slots[id].from", ids["skip"]) == slicer and page.evaluate("CRATE.MX.order.length") == n
    page.click('[data-lygrp="vchop"] [data-lyunfav]')
