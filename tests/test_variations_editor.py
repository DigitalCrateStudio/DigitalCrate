"""One Variations editor for every pattern kind (static/mx-variations.js): the same cards in the same order, its Loops
the passes that really play, Fill usable from the start, the card following the grid's selection, and rules saved by
older mixes shown as they play.

    pytest --ui tests/test_variations_editor.py
"""
import json

import pytest

from digitalcrate.mix import kinds, slicetune, vchop
from test_kind_roundtrip import added, rt_browser, rt_site, settle  # noqa: F401  (the fixtures)
from test_pattern_model import Hand, _set, gp, grid_page  # noqa: F401

pytestmark = pytest.mark.ui
KINDS = ["oneshot", "vox", "pad", "rack", "skip", "vchop"]
PATTERNS = ["oneshot", "rack", "skip", "vchop"]
CLEAR = """id=>{const p=CRATE.MX.slots[id];['cond','acond','ccond','fill','vary','drift','pseed','shotCond','shotFill','shotSeed',
  'loopA','shotSwing','shotTime','shotDynamics','feelSeed'].forEach(k=>delete p[k]);if(p.sample||p.pads)p.every=1;(p.pads||[]).forEach(x=>{delete x.cond;delete x.takes;delete x.pins});
  CRATE.MX.skSel=null;CRATE.MX.vcSel=null;CRATE.mxSave();CRATE.TR.select(id,'vary');CRATE.setTab('M')}"""


def ident(gp, kind):
    """The track of this kind, added the first time one is asked for."""
    if kind not in gp["ids"]:
        gp["ids"][kind] = added(gp["page"], kind)
        gp["page"].evaluate("CRATE.MX.on&&CRATE.mxPlay(false)")
    return gp["ids"][kind]


def card(gp, kind):
    """This kind's track with a known pattern and no rules, its Variations open."""
    page, sid = gp["page"], ident(gp, kind)
    if kind in PATTERNS:
        _set(page, gp["ids"], kind)
    page.evaluate(CLEAR, sid)
    page.wait_for_selector(f'#treditor [data-skvtgt="{sid}"]')
    return page, sid


def part(page, sid):
    return page.evaluate("id=>JSON.parse(localStorage.dcStems).slots[id]", sid)


def rules(page, sid):
    """Each lit place's own rule as saved."""
    p = part(page, sid)
    if p.get("pads"):
        return {f"{j}:{s}": (x.get("cond") or [None] * 64)[s] for j, x in enumerate(p["pads"]) for s in x["steps"]}
    if p.get("seq"):
        return {s: (p.get("cond") or [None] * 64)[s] for s, j in enumerate(p["seq"]) if j >= 0}
    return {s: (p.get("shotCond") or [None] * 64)[s] for s in p["steps"]}


@pytest.mark.parametrize("kind", KINDS)
def test_every_kind_has_the_same_cards_in_the_same_order(gp, kind):
    page, sid = card(gp, kind)
    got = page.evaluate("""()=>{const q=(s,r=document.querySelector('#treditor'))=>[...r.querySelectorAll(s)],t=e=>e.textContent.trim();
      const steps=q('[data-dev=steps]')[0],move=q('[data-dev=move]')[0];return {cards:q('.trdev').map(e=>e.dataset.dev),
       first:q('select,[data-v]',steps).slice(0,3).map(e=>e.getAttribute('aria-label')),plays:q('[data-skvab] option').map(t),
       move:t(move.querySelector('.trfxlabel')),die:move.querySelector('.trdie').getAttribute('aria-label'),last:q('[data-v]',move).pop().getAttribute('aria-label'),
       fix:q('[data-skvfix]',move).length,feel:q('[data-osfeel]').map(e=>e.getAttribute('aria-label')),all:t(q('[data-skvtgt] option')[0]),loops:q('.skloops>span').map(t)}}""")
    assert got["cards"] == ["steps", "move"] + ([] if kind == "rack" else ["feel"]) + ["loops"]   # (a rack's feel: its Edit header's swing and humanize)
    assert got["first"] == ["What these rules are for", "Plays on", "Chance"]
    assert got["plays"][:3] == ["Every loop", "Loop 1 of 2", "Loop 2 of 2"] and got["plays"][-2:] == ["Only in fills", "Outside fills"]
    assert (got["move"], got["die"], got["last"], got["fix"]) == ("Movement", "New draw", "Fill", 1)
    assert got["feel"] == ([] if kind == "rack" else ["Swing", "Timing", "Velocity"])
    assert got["all"] in ("All hits", "All steps") and got["loops"] == ["every loop"]
    assert page.locator(f'[data-skvdie="{sid}"]').is_disabled()                      # (nothing is left to chance yet)


def shown(page, sid):
    """The numbers lit in the card, as (loop, all of them play), and the ones where something else plays instead."""
    assert page.locator("#treditor .skloops>span").count() == page.evaluate("id=>CRATE.skLoops(id).n", sid)
    return page.locator("#treditor .skloops>span").evaluate_all(
        "e=>[e.map((x,k)=>x.classList.contains('on')?[k,!x.classList.contains('part')]:null).filter(Boolean),e.map((x,k)=>x.classList.contains('alt')?k:-1).filter(k=>k>=0)]")


@pytest.mark.parametrize("every", [1, 2])
def test_a_one_shots_loops_are_the_ones_that_play(gp, every):
    page, sid = card(gp, "oneshot")
    page.evaluate("""([id,every])=>{const p=CRATE.MX.slots[id];p.every=every;if(every>1)p.loopA=2;CRATE.skSetCond(id,[0],{w:.5});CRATE.skSetCond(id,[6],{ab:[1,3]});
      p.shotFill=4;CRATE.skSetCond(id,[10],{ab:'fill'})}""", [sid, every])
    p, n = part(page, sid), page.evaluate("id=>CRATE.skLoops(id).n", sid)
    assert n == 24
    for steps in ([0, 6, 10], [0], [6], [10]):
        page.select_option(f'[data-skvtgt="{sid}"]', "all" if len(steps) == 3 else str(steps[0]))
        plays = [[kinds.shot_plays(p, s, k) for s in steps] for k in range(n)]                # (the server's plan of the same part)
        assert shown(page, sid) == [[[k, all(x)] for k, x in enumerate(plays) if any(x)], []]


@pytest.mark.parametrize("every", [1, 2])
def test_a_racks_loops_are_the_ones_its_player_plans(gp, every):
    page, sid = card(gp, "rack")
    page.evaluate("""([id,every])=>{const p=CRATE.MX.slots[id];p.every=every;CRATE.skSetCond(id,[0,8],{w:.5});CRATE.skSetCond(id,[1024+4],{ab:[2,3]});
      CRATE.skSetTrackVar(id,'fill',4);CRATE.skSetCond(id,[2048+2,2048+6],{ab:'nofill'});CRATE.skSetCond(id,[2048+14],{fx:'stutter',fxn:3})}""", [sid, every])
    for pad, steps in enumerate(([0, 8, 10], [4, 12], [2, 6, 10, 14])):
        page.select_option(f'[data-skvtgt="{sid}"]', f"r:{pad}")
        got = page.evaluate("""([id,pad,steps])=>{const p=CRATE.MX.slots[id],L=CRATE.skLoops(id),plan=k=>steps.filter(s=>CRATE.rkPlan(p,k*16+s,.125).some(h=>h.j===pad&&!h.grace));
          return {on:L.loops.map(x=>x.on),fx:L.loops.map(x=>x.fx),plan:L.loops.map((_,k)=>plan(k).length),
                  stutter:L.loops.map((_,k)=>steps.filter(s=>CRATE.rkPlan(p,k*16+s,.125).filter(h=>h.j===pad&&!h.grace).length>1).length)}}""", [sid, pad, steps])
        assert got["on"] == got["plan"] and got["fx"] == got["stutter"]
        assert len(got["on"]) == every * 8 and any(got["on"])
        assert [k for k, _ in shown(page, sid)[0]] == [k for k, x in enumerate(got["plan"]) if x]


@pytest.mark.parametrize("kind", ["skip", "vchop"])
def test_a_slicers_and_a_choppers_loops_are_the_passes_they_play(gp, kind):
    """on: the steps as placed; alt: another layer or chop in their place. The passes by the server's own resolver."""
    page, sid = card(gp, kind)
    lit = [s for s, j in enumerate(part(page, sid)["seq"]) if j >= 0]
    page.evaluate("""([id,a])=>{const p=CRATE.MX.slots[id];CRATE.skSetCond(id,[a[0]],{w:.5});CRATE.skSetCond(id,[a[3]],{ab:[2,3]});CRATE.skSetCond(id,[a[5]],{ab:'fill'});
      CRATE.skSetTrackVar(id,'fill',2);CRATE.skSetCond(id,[a[6]],{fx:'reverse',fw:.5});CRATE.skSetTrackVar(id,'drift',20)}""", [sid, lit])
    for vary in (0, 60):
        page.evaluate("([id,v])=>{CRATE.skSetTrackVar(id,'vary',v)}", [sid, vary])
        p = part(page, sid)
        for steps in ([lit[0]], [lit[3]], [lit[5]], [lit[6]], lit):
            page.evaluate("([id,s])=>{CRATE.MX.skSel=s?{id,steps:new Set(s)}:null;CRATE.skDockPaint(id)}", [sid, steps if len(steps) == 1 else None])
            got = page.evaluate("id=>CRATE.skLoops(id)", sid)
            assert got["n"] == 24 and got["more"] and got["total"] == len(steps)
            if kind == "skip":
                V = page.evaluate("id=>CRATE.skPassInput(id)", sid)
                runs = [slicetune.skip_vary(V, k) for k in range(got["n"])]
                at = [[(r["seq"][s], (r["orders"][r["seq"][s]] or V["layers"][r["seq"][s]]["order"] or range(16))[s] if r["seq"][s] >= 0 else None) for s in steps] for r in runs]
                own = [(p["seq"][s], (V["layers"][p["seq"][s]]["order"] or range(16))[s]) for s in steps]
            else:
                C = dict(seq=p["seq"], cond=p["cond"], count=len(p["chops"]), fill=2, vary=vary, drift=20, seed=p.get("pseed") or 1, nst=p.get("nst"))
                at = [[(r["seq"][s], None) for s in steps] for r in (vchop.chop_pass(C, k) for k in range(got["n"]))]
                own = [(p["seq"][s], None) for s in steps]
            assert [x["on"] for x in got["loops"]] == [sum(a == b for a, b in zip(x, own)) for x in at]
            assert [x["alt"] for x in got["loops"]] == [sum(a[0] >= 0 and a != b for a, b in zip(x, own)) for x in at]
            on, alt = shown(page, sid)
            assert [k for k, _ in on] == [k for k, x in enumerate(got["loops"]) if x["on"]]
            assert alt == [k for k, x in enumerate(got["loops"]) if x["alt"] and not x["on"]]


@pytest.mark.parametrize("kind", PATTERNS)
def test_fill_works_from_a_fresh_track_in_one_undo_step(gp, kind):
    """Fill is never grayed out. With nothing playing by it, the button under it makes the end of the pattern (or what is
    selected) play only in fills, every 4 loops: one step, which one undo takes back."""
    page, sid = card(gp, kind)
    before = page.evaluate("id=>JSON.stringify(JSON.parse(localStorage.dcStems).slots[id])", sid)
    button = page.locator(f'[data-skvfix="{sid}:rule"]')
    assert "last" in button.inner_text() and "only in fills" in button.inner_text()
    button.click()
    now = part(page, sid)
    assert now["shotFill" if kind == "oneshot" else "fill"] == 4
    ruled = {k: c for k, c in rules(page, sid).items() if c}
    assert ruled == {{"oneshot": 10, "rack": "2:14", "skip": 15, "vchop": 15}[kind]: {"ab": "fill"}}
    assert page.eval_on_selector(f'[data-skvab="{sid}"]', "e=>e.value") == "fill"             # (the card is on it now)
    assert [k for k, _ in shown(page, sid)[0]] == [3]
    assert button.count() == 0
    page.click("#mxundo")
    page.wait_for_function("([id,was])=>JSON.stringify(JSON.parse(localStorage.dcStems).slots[id])===was", arg=[sid, before])


@pytest.mark.parametrize("kind", PATTERNS)
def test_a_fill_rule_brings_fill_with_it_and_fill_off_says_so(gp, kind):
    page, sid = card(gp, kind)
    page.select_option(f'[data-skvab="{sid}"]', "nofill")
    assert "every 4 loops" in page.inner_text(f'[data-v="{sid}:skfill"]')
    assert [k for k, _ in shown(page, sid)[0]] == [0, 1, 2]
    page.locator(f'[data-v="{sid}:skfill"]').press("ArrowUp")
    assert [k for k, _ in shown(page, sid)[0]] == list(range(7))
    page.evaluate("id=>CRATE.TR.set(id,'skfill',0)", sid)
    page.click(f'[data-skvfix="{sid}:on"]')
    assert "every 4 loops" in page.inner_text(f'[data-v="{sid}:skfill"]')
    page.select_option(f'[data-skvab="{sid}"]', "every")
    assert not any(rules(page, sid).values()) and not part(page, sid).get("acond")


@pytest.mark.parametrize("kind", PATTERNS)
def test_the_card_follows_the_grids_selection(gp, kind):
    page, sid = card(gp, kind)
    g = Hand(page, sid, {"oneshot": "data-mxstep", "rack": "data-rkstep"}.get(kind, "data-skcell"))
    title = f"[...document.querySelector('[data-skvtgt=\"{sid}\"]').selectedOptions][0].textContent"
    assert page.evaluate(title).startswith("All ")
    if kind == "oneshot":
        page.locator(f'[data-pgrid="{sid}"]').focus()
        a, b = (page.locator(f'[data-mxstep="{sid}:{s}"]').bounding_box() for s in (5, 11))
        page.mouse.move(a["x"] + 4, a["y"] + 4)
        page.mouse.down()
        page.mouse.move(b["x"] + 4, b["y"] + 4, steps=8)
        page.mouse.up()
        want, word = {6, 10}, "2 selected hits"
    elif kind == "rack":
        g.drag(0, 7, 2, 10)
        want, word = {"0:8", "0:10", "2:10"}, "3 selected hits"
    elif kind == "skip":
        g.click(0, 0)
        g.click(1, 2, mods=["Shift"])
        want, word = {0, 2}, "2 selected steps"
    else:
        g.click(0, 0)                                                                          # (a chopper: the whole note)
        want, word = {0, 1, 2}, "3 selected steps"
    page.wait_for_function(f"{title}==={json.dumps(word)}")
    page.select_option(f'[data-skvab="{sid}"]', "2:2")
    page.evaluate("id=>CRATE.TR.set(id,'skvw',70)", sid)
    assert {k for k, c in rules(page, sid).items() if c == {"ab": [2, 2], "w": 0.7}} == want
    assert {k for k, c in rules(page, sid).items() if c} == want
    assert page.evaluate(title) == word                                                        # (an edit keeps the selection)
    page.evaluate("id=>{CRATE.MX.skSel=null;CRATE.skDockPaint(id)}", sid)
    assert page.eval_on_selector(f'[data-skvab="{sid}"]', "e=>e.selectedOptions[0].textContent") == "Mixed"
    assert "mixed" in page.inner_text(f'[data-v="{sid}:skvw"]')
    page.select_option(f'[data-skvab="{sid}"]', "every")
    page.evaluate("id=>CRATE.TR.set(id,'skvw',CRATE.TR.P.skvw.get(CRATE.MX.slots[id],id)===100?100:70)", sid)
    assert len({json.dumps(c) for c in rules(page, sid).values()}) == 1                         # (one value for all, whichever it was)
    assert "mixed" not in page.inner_text(f'[data-v="{sid}:skvw"]')


def test_a_step_can_play_every_loop_under_a_stricter_track(gp):
    """A slicer's rule for every step is the track's own; one step set back to every loop gives the others that rule each,
    and they play as they did."""
    page, sid = card(gp, "skip")
    page.select_option(f'[data-skvab="{sid}"]', "1:2")
    assert part(page, sid)["acond"] == {"ab": [1, 2]} and "cond" not in part(page, sid)
    was = page.evaluate("id=>[0,1,2,3].map(k=>CRATE.skPass(id,k).seq)", sid)
    page.evaluate("id=>{CRATE.MX.skSel={id,steps:new Set([4])};CRATE.skDockPaint(id)}", sid)
    assert page.eval_on_selector(f'[data-skvab="{sid}"]', "e=>e.value") == "1:2"                # (what it plays by)
    page.select_option(f'[data-skvab="{sid}"]', "every")
    assert page.eval_on_selector(f'[data-skvab="{sid}"]', "e=>e.value") == "every"
    now = page.evaluate("id=>[0,1,2,3].map(k=>CRATE.skPass(id,k).seq)", sid)
    seq = part(page, sid)["seq"]
    assert all(r[4] == seq[4] for r in now)
    assert [[j for s, j in enumerate(r) if s != 4] for r in now] == [[j for s, j in enumerate(r) if s != 4] for r in was]


def test_rules_in_an_older_mix_are_shown_as_they_play(gp):
    """Rules as older pages saved them, opened again: the card reads them, and reading changes nothing saved."""
    page, ids = gp["page"], gp["ids"]
    for kind in PATTERNS:
        card(gp, kind)
    page.evaluate("""ids=>{const m=JSON.parse(localStorage.dcStems),S=m.slots,at=(s,c)=>Array.from({length:16},(_,k)=>s.includes(k)?c:null);
      Object.assign(S[ids.oneshot],{shotCond:at([0,6,10],{ab:'nofill',w:.33}),shotFill:8});
      Object.assign(S[ids.rack],{fill:2});S[ids.rack].pads.forEach(x=>{x.cond=at(x.steps,{ab:'fill',fx:'stutter',fw:.5,fxn:3})});
      Object.assign(S[ids.skip],{cond:at(S[ids.skip].seq.map((j,s)=>j>=0?s:-1),{w:.4,ab:[1,4],sw:.6,sab:[2,4]})});
      Object.assign(S[ids.vchop],{ccond:S[ids.vchop].chops.map(()=>({ab:[2,2]}))});localStorage.setItem('dcStems',JSON.stringify(m))}""", ids)
    page.reload()
    page.click("#tabM")
    page.wait_for_selector(f'[data-mxrow="{ids["vchop"]}"]')
    settle(page)
    was = {k: page.evaluate("id=>JSON.stringify(CRATE.mxState().slots[id])", ids[k]) for k in PATTERNS}
    want = {"oneshot": ("nofill", "33 %"), "rack": ("fill", "100 %"), "skip": ("1:4", "40 %"), "vchop": ("2:2", "100 %")}
    for kind, (plays, chance) in want.items():
        sid = ids[kind]
        page.evaluate("id=>CRATE.TR.select(id,'vary')", sid)
        page.wait_for_selector(f'#treditor [data-skvab="{sid}"]')
        assert page.eval_on_selector(f'[data-skvab="{sid}"]', "e=>e.value") == plays, kind
        assert chance in page.inner_text(f'[data-v="{sid}:skvw"]'), kind
        if kind == "rack":
            row = page.locator('#treditor [data-v$=":skvc_stutter"], #treditor [data-v$=":skvn"]').all_inner_texts()
            assert row == ["50 %", "×3"]
        if kind == "oneshot":
            assert "every 8 loops" in page.inner_text(f'[data-v="{sid}:skfill"]')
        assert page.evaluate("id=>JSON.stringify(CRATE.mxState().slots[id])", sid) == was[kind], kind
