"""Phase 4 of docs/plans/component-library.md on the page: the slicer's grid is the grid of every kind that plays steps
(static/mx-grid.js). A rack's and a one-shot's hits are clicked in, selected, dragged (⌥: copied), boxed, duplicated,
copied and pasted, nudged and taken out as a slicer's steps are, each carrying its own data (a pad's strength and flam,
a one-shot's gate); a one-shot generates (density, run, accent) as the others do."""
import json

import pytest

from test_ui import RACK_READY, _mixer, _one_shot, _rack, browser, page, site  # noqa: F401  (the browser fixtures, shared)

pytestmark = pytest.mark.ui


def _centre(page, sel):
    b = page.locator(sel).bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2


def _drag(page, a, b, alt=False):
    page.locator(b).scroll_into_view_if_needed()
    page.locator(a).scroll_into_view_if_needed()
    x0, y0 = _centre(page, a)
    x1, y1 = _centre(page, b)
    page.mouse.move(x0, y0)
    page.mouse.down()
    if alt:
        page.keyboard.down("Alt")
    page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2, steps=4)
    page.mouse.move(x1, y1, steps=4)
    page.mouse.up()
    if alt:
        page.keyboard.up("Alt")


def test_a_racks_hits_take_the_grids_gestures(site, page):
    _mixer(site, page)
    page.set_viewport_size({"width": 1400, "height": 900})
    rid, row, slot = _rack(page, beats=False)
    assert page.evaluate(f"{slot}.pads.length") >= 2
    page.evaluate(f"""()=>{{const p={slot};p.pads.forEach(x=>{{x.steps=[];x.vel={{}};delete x.flam}});p.pads[0].steps=[0];p.pads[0].vel={{0:0.5}};p.pads[0].flam=[0];
      CRATE.mxSave();return CRATE.mxSync()}}""")
    page.evaluate("CRATE.mxPlay(false)")                    # (a new rack starts the mashup playing: a paste then goes to the playhead)
    page.click(f"{row} button[data-rkedit]")
    page.wait_for_selector(".mxrkbox")
    cell = lambda j, k: f'.mxrkbox [data-rkstep="{rid}:{j}:{k}"]'
    steps = lambda j: page.evaluate(f"{slot}.pads[{j}].steps")
    # a drag moves a hit to another pad and step, its strength and flam with it
    _drag(page, cell(0, 0), cell(1, 2))
    assert steps(0) == [] and steps(1) == [2]
    assert page.evaluate(f"[{slot}.pads[1].vel[2],{slot}.pads[1].flam]") == [0.5, [2]]
    assert page.evaluate(f"{slot}.pads[0].flam||null") is None
    assert "sel" in page.get_attribute(cell(1, 2), "class")
    # ⌥ as it drops: a copy, the original stays
    _drag(page, cell(1, 2), cell(1, 4), alt=True)
    assert steps(1) == [2, 4] and page.evaluate(f"{slot}.pads[1].vel[4]") == 0.5
    # a drag from an empty step draws a box: the hits it crosses are selected
    _drag(page, cell(0, 1), cell(1, 6))
    assert page.evaluate("[...CRATE.MX.skSel.steps].sort((a,b)=>a-b)") == [1026, 1028]
    assert "sel" in page.get_attribute(cell(1, 2), "class") and "sel" in page.get_attribute(cell(1, 4), "class")
    # ⌘D: the selection again right after itself; Backspace takes the selection out
    page.keyboard.press("Control+d")
    assert steps(1) == [2, 4, 5, 7]
    page.keyboard.press("Backspace")
    assert steps(1) == [2, 4]
    # ⌘C ⌘V: pasted right after the selection; the arrows nudge it (up: the pad above)
    page.click(cell(1, 4))
    page.keyboard.press("Control+c")
    page.keyboard.press("Control+v")
    assert steps(1) == [2, 4, 5]
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowUp")
    assert steps(1) == [2, 4] and steps(0) == [6] and page.evaluate(f"{slot}.pads[0].vel[6]") == 0.5
    # Esc lets go; a click on an empty step puts a hit; a double-click takes a hit out
    page.keyboard.press("Escape")
    assert page.evaluate("CRATE.MX.skSel") is None
    page.click(cell(0, 9))
    assert steps(0) == [6, 9]
    page.wait_for_timeout(800)
    page.dblclick(cell(0, 6))
    assert steps(0) == [9]
    # ⌥-click: a flam; kept in the save
    page.click(cell(0, 9), modifiers=["Alt"])
    assert page.evaluate(f"{slot}.pads[0].flam") == [9]
    saved = json.loads(page.evaluate("CRATE.mxSave()"))["slots"][rid]["pads"]
    assert saved[0]["steps"] == [9] and saved[0]["flam"] == [9] and saved[1]["steps"] == [2, 4]
    # typing in the box's own fields is typing: Backspace there leaves the hits alone
    page.click(cell(1, 4))
    page.click(f'[data-rklabel="{rid}:0"]')
    page.keyboard.press("Backspace")
    assert steps(1) == [2, 4]


def test_a_one_shots_hits_take_the_grids_gestures_and_it_generates(site, page):
    _mixer(site, page)
    page.set_viewport_size({"width": 1400, "height": 900})
    sid = _one_shot(page)
    p = f"CRATE.MX.slots['{sid}']"
    page.evaluate(f"()=>{{{p}.steps=[0];CRATE.mxSave();return CRATE.mxSync()}}")
    cell = lambda k: f'[data-mxstep="{sid}:{k}"]'
    steps = lambda: page.evaluate(f"{p}.steps")
    page.click(cell(4))                                                  # an empty step: a hit
    assert steps() == [0, 4]
    page.wait_for_timeout(800)
    page.click(cell(4))                                                  # a hit: selected, still there
    assert steps() == [0, 4] and "sel" in page.get_attribute(cell(4), "class")
    page.click(cell(0), modifiers=["Shift"])                             # ⇧-click: one more selected (no pitch area)
    assert page.evaluate("CRATE.MX.skSel.steps.size") == 2
    page.keyboard.press("Escape")
    _drag(page, cell(4), cell(6))                                        # a drag moves it
    assert steps() == [0, 6]
    page.click(cell(6), modifiers=["Alt"])                               # ⌥-click: half of the piece
    assert page.evaluate(f"{p}.gate") == {"6": 0.5}
    _drag(page, cell(6), cell(9), alt=True)                              # ⌥-drag: a copy, its gate with it
    assert steps() == [0, 6, 9] and page.evaluate(f"{p}.gate") == {"6": 0.5, "9": 0.5}
    page.wait_for_timeout(800)
    page.dblclick(cell(6))                                               # a double-click takes it out
    assert steps() == [0, 9] and page.evaluate(f"{p}.gate") == {"9": 0.5}
    # Generate: its hits from a seed at its density (a quarter of the cycle unless set), about one in three accented
    page.click(f'[data-osgen="{sid}"]')
    page.wait_for_function(f"!!{p}.rseed")
    got = page.evaluate(f"({{steps:{p}.steps,acc:{p}.acc}})")
    assert len(got["steps"]) == 4 and len(got["acc"]) == 16 and 0 < sum(got["acc"]) < 16
    marked = page.evaluate(f"[...document.querySelectorAll('[data-mxstep^=\"{sid}:\"].acc')].map(e=>+e.dataset.mxstep.split(':')[1])")
    assert marked == [s for s in got["steps"] if got["acc"][s]]
    # the density: more of the same pattern, and back (nested)
    page.evaluate(f"CRATE.TR.set('{sid}','osdens',50)")
    more = steps()
    assert len(more) == 8 and set(got["steps"]) <= set(more)
    page.evaluate(f"CRATE.TR.set('{sid}','osdens',25)")
    assert steps() == got["steps"]
    # kept: its Generate's fields saved with it, and its accents in what its render is named by
    page.evaluate(f"CRATE.TR.set('{sid}','osacc',80)")
    saved = json.loads(page.evaluate("CRATE.mxSave()"))["slots"][sid]
    assert saved["acc"] == got["acc"] and saved["accAmt"] == 80 and saved["density"] == 0.25 and saved["rseed"] > 0
    page.reload()
    page.click("#tabM")
    page.wait_for_function(f"!!CRATE.MX.slots['{sid}']&&!!CRATE.MX.slots['{sid}'].buf", timeout=60000)
    assert page.evaluate(f"[{p}.acc,{p}.accAmt,{p}.steps]") == [got["acc"], 80, got["steps"]]
