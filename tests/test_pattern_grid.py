"""The drum rack's and a one-shot's grids take the Step Slicer's and Vocal Chopper's gestures (docs/plans/component-library.md,
phase 4 step 2): a marquee, ⌘A, Esc, a selection dragged (on the rack across pads, each hit's fields with it), ⌘C ⌘V,
⌘D, Delete and the arrows. A click still turns a step on or off, at once, however fast the clicks come, and a press that
wobbles a little is still a click. Each gesture is one undo step, and what save() writes keeps its shape.

The set patterns are tests/test_pattern_model.py's (RACK, SHOT), so a cell clicked is known to be lit or empty; each
test checks that first all the same.

    pytest --ui tests/test_pattern_grid.py
"""
import json

import pytest

from test_kind_roundtrip import rt_site, rt_browser, settle  # noqa: F401  (the fixtures)
from test_pattern_model import grid_page, gp, _set, _box, HIT  # noqa: F401  (the page with a rack and a one-shot)

pytestmark = pytest.mark.ui

# what save() wrote of the pattern, and the selection (places as text, sorted)
STATE = """a=>{const m=JSON.parse(localStorage.getItem('dcStems')),s=m.slots[a.id]||{},S=CRATE.MX.skSel;
  const out={sel:S&&S.id===a.id?[...S.steps].map(String).sort():[]};
  if(a.kind==='rack')out.pads=(s.pads||[]).map(x=>{const o={};['steps','vel','flam','pins','cond','takes'].forEach(k=>{if(x[k]!==undefined)o[k]=x[k]});return o});
  else{out.steps=s.steps;out.gate=s.gate===undefined?null:s.gate;out.n=s.n}
  return out}"""


def _state(page, sid, kind):
    return page.evaluate(STATE, dict(id=sid, kind=kind))


def _cell(sid, kind, j, k, edit=False):
    if kind == "rack":
        return f'{".mxrkgrid " if edit else ".mxrklane.tall "}[data-rkstep="{sid}:{j}:{k}"]'
    return f'[data-mxstep="{sid}:{k}"]'


def _center(page, sel):
    b = _box(page, sel)
    return b["x"] + b["w"] / 2, b["y"] + b["h"] / 2


def _drag(page, a, b, corner=False):
    """A press on cell a, moved in a few steps to cell b, let go (corner: from and to their top left corners)."""
    ba, bb = _box(page, a), _box(page, b)
    x0, y0 = (ba["x"] + 2, ba["y"] + 2) if corner else (ba["x"] + ba["w"] / 2, ba["y"] + ba["h"] / 2)
    x1, y1 = (bb["x"] + 2, bb["y"] + 2) if corner else (bb["x"] + bb["w"] / 2, bb["y"] + bb["h"] / 2)
    page.mouse.move(x0, y0)
    page.mouse.down()
    for f in (0.2, 0.5, 0.8, 1.0):
        page.mouse.move(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)
    page.mouse.up()


def _undo(page):
    page.keyboard.press("Meta+z")
    settle(page)


def _lit(st, kind, j, k):
    return k in (st["pads"][j]["steps"] if kind == "rack" else st["steps"])


@pytest.fixture
def rack(gp):
    page, sid = gp["page"], gp["ids"]["rack"]
    _set(page, gp["ids"], "rack")
    return page, sid


@pytest.fixture
def shot(gp):
    page, sid = gp["page"], gp["ids"]["oneshot"]
    _set(page, gp["ids"], "oneshot")
    return page, sid


def _marquee(page, sid, kind, a, b, edit=False):
    """A marquee from cell a (row, step) to cell b, from their corners."""
    _drag(page, _cell(sid, kind, *a, edit=edit), _cell(sid, kind, *b, edit=edit), corner=True)


# ---------------------------------------------------------------- the rack

def test_a_rack_marquee_selects_and_changes_nothing(rack):
    page, sid = rack
    before = _state(page, sid, "rack")
    assert not _lit(before, "rack", 1, 3)   # (it starts on an empty cell)
    _marquee(page, sid, "rack", (1, 3), (0, 9))   # pads 0 and 1, steps 3 to 9
    after = _state(page, sid, "rack")
    assert after["sel"] == ["0:8", "1:4"]
    assert after["pads"] == before["pads"]
    assert page.locator(f'.mxrklane.tall [data-rkstep="{sid}:0:8"].sel').count() == 1
    assert page.locator(f'.mxrklane.tall [data-rkstep="{sid}:1:4"].sel').count() == 1


def test_a_rack_marquee_from_a_lit_hit_selects_it_does_not_take_it_out(rack):
    page, sid = rack
    before = _state(page, sid, "rack")
    assert _lit(before, "rack", 2, 2)
    _marquee(page, sid, "rack", (2, 2), (2, 6))
    after = _state(page, sid, "rack")
    assert after["sel"] == ["2:2", "2:6"]
    assert after["pads"] == before["pads"]


def test_a_rack_cmd_a_selects_every_hit_and_esc_drops_it(rack):
    page, sid = rack
    before = _state(page, sid, "rack")
    _marquee(page, sid, "rack", (0, 1), (0, 3))   # (nothing there: the grid has the focus, no selection)
    assert _state(page, sid, "rack")["sel"] == []
    page.keyboard.press("Meta+a")
    got = _state(page, sid, "rack")
    want = sorted(f"{j}:{s}" for j, x in enumerate(before["pads"]) for s in x["steps"])
    assert got["sel"] == want and got["pads"] == before["pads"]
    assert page.locator(f'.mxrklane.tall [data-rkstep^="{sid}:"].sel').count() == len(want)
    page.keyboard.press("Escape")
    assert _state(page, sid, "rack")["sel"] == []
    assert page.locator(f'.mxrklane.tall [data-rkstep^="{sid}:"].sel').count() == 0


def test_a_pinned_rack_hit_moved_to_another_pad_keeps_its_pin(rack):
    page, sid = rack
    page.evaluate("a=>{const p=CRATE.MX.slots[a.id];p.pads[0].takes=[a.t];CRATE.mxSave();CRATE.setTab('M')}", dict(id=sid, t=HIT[2]))
    page.wait_for_timeout(700)
    before = _state(page, sid, "rack")
    assert before["pads"][1]["pins"] == {"4": 1} and not _lit(before, "rack", 0, 5)
    _marquee(page, sid, "rack", (1, 3), (1, 5))   # pad 1 at 4, pinned to its first take
    assert _state(page, sid, "rack")["sel"] == ["1:4"]
    _drag(page, _cell(sid, "rack", 1, 4), _cell(sid, "rack", 0, 5))   # up a pad, a step on
    after = _state(page, sid, "rack")
    assert after["pads"][0]["steps"] == [0, 5, 8, 10] and after["pads"][0]["pins"] == {"5": 1}
    assert after["pads"][1]["steps"] == [12] and "pins" not in after["pads"][1]
    assert after["sel"] == ["0:5"]
    _undo(page)
    assert _state(page, sid, "rack")["pads"] == before["pads"]


def test_a_rack_drag_across_pads_moves_every_field(rack):
    page, sid = rack
    page.evaluate("a=>{const p=CRATE.MX.slots[a.id];p.pads[2].takes=[a.t];CRATE.mxSave();CRATE.setTab('M')}", dict(id=sid, t=HIT[0]))
    page.wait_for_timeout(700)
    before = _state(page, sid, "rack")
    assert not _lit(before, "rack", 1, 9) and not _lit(before, "rack", 2, 5)
    _marquee(page, sid, "rack", (0, 3), (1, 9))   # pad 0 at 8 (60%, a flam, a rule), pad 1 at 4 (pinned)
    _drag(page, _cell(sid, "rack", 0, 8), _cell(sid, "rack", 1, 9))   # down a pad, a step on
    after = _state(page, sid, "rack")
    p0, p1, p2 = after["pads"]
    assert p0["steps"] == [0, 10] and "vel" not in p0 and "flam" not in p0 and "cond" not in p0
    assert p1["steps"] == [9, 12] and p1["vel"] == {"9": 0.6} and p1["flam"] == [9] and p1["cond"][9] == {"w": 0.5}
    assert "pins" not in p1   # (its pin went with it)
    assert p2["steps"] == [2, 5, 6, 10, 14] and p2["pins"] == {"5": 1} and p2["vel"] == {"6": 0.35}
    assert after["sel"] == ["1:9", "2:5"]
    _undo(page)
    assert _state(page, sid, "rack")["pads"] == before["pads"]   # one undo step


def test_a_rack_alt_drag_copies(rack):
    page, sid = rack
    before = _state(page, sid, "rack")
    _marquee(page, sid, "rack", (2, 5), (2, 7))   # pad 2 at 6 (35%)
    page.keyboard.down("Alt")
    _drag(page, _cell(sid, "rack", 2, 6), _cell(sid, "rack", 0, 3))
    page.keyboard.up("Alt")
    after = _state(page, sid, "rack")
    assert after["pads"][2] == before["pads"][2]   # the original stays, flam not added by the ⌥ click
    assert after["pads"][0]["steps"] == [0, 3, 8, 10] and after["pads"][0]["vel"] == {"3": 0.35, "8": 0.6}
    assert after["pads"][0]["flam"] == [8]
    _undo(page)
    assert _state(page, sid, "rack")["pads"] == before["pads"]


def test_a_rack_drag_in_the_edit_grid_moves_across_pads(rack):
    page, sid = rack
    page.evaluate("a=>{const p=CRATE.MX.slots[a.id];p.tall=false;CRATE.MX.rkOpen=a.id;CRATE.mxSave();CRATE.setTab('M')}", dict(id=sid))
    page.wait_for_selector(f'.mxrkgrid [data-rkstep="{sid}:0:0"]')
    page.wait_for_timeout(700)
    before = _state(page, sid, "rack")
    _marquee(page, sid, "rack", (0, 7), (2, 11), edit=True)   # across the three pads' rows
    assert _state(page, sid, "rack")["sel"] == ["0:10", "0:8", "2:10"]
    assert page.locator(f'.mxrkgrid [data-rkstep^="{sid}:"].sel').count() == 3
    _marquee(page, sid, "rack", (0, 7), (0, 11), edit=True)   # pad 0 at 8 and 10
    _drag(page, _cell(sid, "rack", 0, 8, edit=True), _cell(sid, "rack", 1, 7, edit=True))   # down a pad, back a step
    after = _state(page, sid, "rack")
    assert after["pads"][0]["steps"] == [0]
    assert after["pads"][1]["steps"] == [4, 7, 9, 12] and after["pads"][1]["vel"] == {"7": 0.6} and after["pads"][1]["flam"] == [7]
    assert after["pads"][1]["cond"][7] == {"w": 0.5} and after["sel"] == ["1:7", "1:9"]
    _undo(page)
    assert _state(page, sid, "rack")["pads"] == before["pads"]
    page.evaluate("a=>{CRATE.MX.rkOpen=null;CRATE.MX.slots[a.id].tall=true;CRATE.mxSave();CRATE.setTab('M')}", dict(id=sid))


def test_a_rack_copy_and_paste(rack):
    page, sid = rack
    before = _state(page, sid, "rack")
    assert not _lit(before, "rack", 0, 11) and not _lit(before, "rack", 2, 13)
    _marquee(page, sid, "rack", (0, 7), (2, 11))   # pad 0 at 8 and 10, pad 2 at 10
    page.keyboard.press("Meta+c")
    assert _state(page, sid, "rack")["pads"] == before["pads"]
    page.keyboard.press("Meta+v")   # right after the selection: from 11
    after = _state(page, sid, "rack")
    p0, p2 = after["pads"][0], after["pads"][2]
    assert p0["steps"] == [0, 8, 10, 11, 13] and p0["vel"] == {"8": 0.6, "11": 0.6} and p0["flam"] == [8, 11]
    assert p0["cond"][11] == {"w": 0.5}
    assert p2["steps"] == [2, 6, 10, 13, 14]
    assert after["sel"] == ["0:11", "0:13", "2:13"]
    assert page.evaluate("!!CRATE.MX.rkHits")   # (the rack's own clip, not the slicer's)
    _undo(page)
    assert _state(page, sid, "rack")["pads"] == before["pads"]


def test_a_rack_duplicate(rack):
    page, sid = rack
    before = _state(page, sid, "rack")
    assert not _lit(before, "rack", 2, 7) and not _lit(before, "rack", 2, 11)
    _marquee(page, sid, "rack", (2, 1), (2, 7))   # pad 2 at 2 and 6 (35%)
    page.keyboard.press("Meta+d")
    after = _state(page, sid, "rack")
    assert after["pads"][2]["steps"] == [2, 6, 7, 10, 11, 14] and after["pads"][2]["vel"] == {"6": 0.35, "11": 0.35}
    assert after["sel"] == ["2:11", "2:7"]
    assert after["pads"][:2] == before["pads"][:2]
    _undo(page)
    assert _state(page, sid, "rack")["pads"] == before["pads"]


def test_a_rack_delete_takes_the_selection_out(rack):
    page, sid = rack
    before = _state(page, sid, "rack")
    _marquee(page, sid, "rack", (0, 0), (1, 4))   # pad 0 at 0, pad 1 at 4 (pinned)
    assert _state(page, sid, "rack")["sel"] == ["0:0", "1:4"]
    page.keyboard.press("Delete")
    after = _state(page, sid, "rack")
    assert after["pads"][0]["steps"] == [8, 10] and after["pads"][1]["steps"] == [12] and "pins" not in after["pads"][1]
    assert after["sel"] == []
    _undo(page)
    assert _state(page, sid, "rack")["pads"] == before["pads"]


def test_a_rack_arrows_move_the_selection(rack):
    page, sid = rack
    before = _state(page, sid, "rack")
    _marquee(page, sid, "rack", (0, 7), (0, 9))   # pad 0 at 8
    page.keyboard.press("ArrowRight")
    after = _state(page, sid, "rack")
    assert after["pads"][0]["steps"] == [0, 9, 10] and after["pads"][0]["vel"] == {"9": 0.6} and after["sel"] == ["0:9"]
    _undo(page)
    assert _state(page, sid, "rack")["pads"] == before["pads"]
    _marquee(page, sid, "rack", (0, 7), (0, 9))
    page.keyboard.press("ArrowDown")
    after = _state(page, sid, "rack")
    assert after["pads"][1]["steps"] == [4, 8, 12] and after["pads"][1]["flam"] == [8] and after["sel"] == ["1:8"]
    _undo(page)
    assert _state(page, sid, "rack")["pads"] == before["pads"]


def test_a_rack_shift_arrow_moves_a_bar(rack):
    page, sid = rack
    page.evaluate("a=>{const p=CRATE.MX.slots[a.id];p.n=2;CRATE.mxSave();CRATE.setTab('M')}", dict(id=sid))
    page.wait_for_selector(f'[data-rkstep="{sid}:0:31"]')
    page.wait_for_timeout(700)
    _marquee(page, sid, "rack", (2, 13), (2, 15))   # pad 2 at 14
    page.keyboard.press("Shift+ArrowRight")
    after = _state(page, sid, "rack")
    assert after["pads"][2]["steps"] == [2, 6, 10, 30] and after["sel"] == ["2:30"]
    page.evaluate("a=>{CRATE.MX.slots[a.id].n=1;CRATE.mxSave();CRATE.setTab('M')}", dict(id=sid))


def test_a_rack_click_still_toggles_and_modifier_clicks_keep_the_selection(rack):
    page, sid = rack
    before = _state(page, sid, "rack")
    _marquee(page, sid, "rack", (2, 1), (2, 7))   # pad 2 at 2 and 6
    page.locator(_cell(sid, "rack", 2, 2)).click(modifiers=["Shift"])   # softer, as always; the selection stays
    got = _state(page, sid, "rack")
    assert got["pads"][2]["vel"] == {"2": 0.6, "6": 0.35} and got["sel"] == ["2:2", "2:6"]
    page.locator(_cell(sid, "rack", 2, 6)).click()   # a plain click on a selected hit: it goes, the selection with it
    got = _state(page, sid, "rack")
    assert got["pads"][2]["steps"] == [2, 10, 14] and got["sel"] == []
    assert before["pads"][0]["steps"] == [0, 8, 10]


def test_a_rack_fast_clicks_each_toggle(rack):
    page, sid = rack
    before = _state(page, sid, "rack")
    cells = [(0, 1), (0, 2), (0, 3), (1, 5), (1, 6), (0, 8)]   # five empty, then one lit
    assert [_lit(before, "rack", j, k) for j, k in cells] == [False] * 5 + [True]
    pts = [_center(page, _cell(sid, "rack", j, k)) for j, k in cells]
    for x, y in pts:
        page.mouse.click(x, y)
    page.mouse.dblclick(*_center(page, _cell(sid, "rack", 2, 9)))   # (two quick clicks: on, then off again)
    after = _state(page, sid, "rack")
    assert after["pads"][0]["steps"] == [0, 1, 2, 3, 10] and after["pads"][1]["steps"] == [4, 5, 6, 12]
    assert after["pads"][2]["steps"] == before["pads"][2]["steps"] and after["sel"] == []


def test_a_rack_click_with_a_small_wobble_is_still_a_click(rack):
    page, sid = rack
    before = _state(page, sid, "rack")
    assert not _lit(before, "rack", 1, 9) and _lit(before, "rack", 2, 10)
    for (j, k), want in (((1, 9), [4, 9, 12]), ((2, 10), [2, 6, 14])):
        x, y = _center(page, _cell(sid, "rack", j, k))
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 2, y + 1)
        page.mouse.move(x + 3, y - 2)
        page.mouse.up()
        after = _state(page, sid, "rack")
        assert after["pads"][j]["steps"] == want and after["sel"] == []
        _undo(page)   # one undo step
        assert _state(page, sid, "rack")["pads"] == before["pads"]
        page.wait_for_timeout(700)   # (what follows is its own undo step)


def test_a_rack_keys_leave_the_mixer_alone_without_a_selection(rack):
    page, sid = rack
    page.evaluate("CRATE.MX.rkHits=null")
    before = _state(page, sid, "rack")
    _marquee(page, sid, "rack", (0, 1), (0, 3))   # (the grid has the focus, nothing selected)
    for k in ("Delete", "Meta+d", "Meta+c"):
        page.keyboard.press(k)
    assert _state(page, sid, "rack") == before
    page.keyboard.press("Meta+v")   # (nothing copied: nothing pasted)
    assert _state(page, sid, "rack") == before


# ---------------------------------------------------------------- a one-shot

def test_a_one_shot_marquee_selects_and_changes_nothing(shot):
    page, sid = shot
    before = _state(page, sid, "oneshot")
    assert not _lit(before, "oneshot", 0, 5)
    _marquee(page, sid, "oneshot", (0, 5), (0, 11))
    after = _state(page, sid, "oneshot")
    assert after["sel"] == ["10", "6"] and after["steps"] == before["steps"] and after["gate"] == before["gate"]
    assert page.locator(f'[data-mxstep="{sid}:6"].sel').count() == 1


def test_a_one_shot_cmd_a_and_esc(shot):
    page, sid = shot
    _marquee(page, sid, "oneshot", (0, 1), (0, 3))
    page.keyboard.press("Meta+a")
    assert _state(page, sid, "oneshot")["sel"] == ["0", "10", "6"]
    page.keyboard.press("Escape")
    assert _state(page, sid, "oneshot")["sel"] == []
    assert page.locator(f'[data-mxstep^="{sid}:"].sel').count() == 0


def test_a_one_shot_drag_moves_with_its_gate(shot):
    page, sid = shot
    before = _state(page, sid, "oneshot")
    _marquee(page, sid, "oneshot", (0, 5), (0, 11))   # 6 (half) and 10
    _drag(page, _cell(sid, "oneshot", 0, 6), _cell(sid, "oneshot", 0, 8))
    after = _state(page, sid, "oneshot")
    assert after["steps"] == [0, 8, 12] and after["gate"] == {"8": 0.5} and after["sel"] == ["12", "8"]
    _undo(page)
    got = _state(page, sid, "oneshot")
    assert got["steps"] == before["steps"] and got["gate"] == before["gate"]


def test_a_one_shot_copy_paste_duplicate_delete_and_arrows(shot):
    page, sid = shot
    before = _state(page, sid, "oneshot")
    same = lambda: (lambda s: (s["steps"], s["gate"]))(_state(page, sid, "oneshot"))
    _marquee(page, sid, "oneshot", (0, 5), (0, 7))   # 6 (half)
    page.keyboard.press("Meta+c")
    page.keyboard.press("Meta+v")   # at 7
    got = _state(page, sid, "oneshot")
    assert got["steps"] == [0, 6, 7, 10] and got["gate"] == {"6": 0.5, "7": 0.5} and got["sel"] == ["7"]
    _undo(page)
    assert same() == (before["steps"], before["gate"])
    _marquee(page, sid, "oneshot", (0, 5), (0, 11))   # 6 and 10
    page.keyboard.press("Meta+d")   # a span of 5: at 11 and 15
    got = _state(page, sid, "oneshot")
    assert got["steps"] == [0, 6, 10, 11, 15] and got["gate"] == {"6": 0.5, "11": 0.5}
    _undo(page)
    assert same() == (before["steps"], before["gate"])
    _marquee(page, sid, "oneshot", (0, 5), (0, 7))
    page.keyboard.press("Delete")
    got = _state(page, sid, "oneshot")
    assert got["steps"] == [0, 10] and not got["gate"]
    _undo(page)
    assert same() == (before["steps"], before["gate"])
    _marquee(page, sid, "oneshot", (0, 5), (0, 7))
    page.keyboard.press("ArrowLeft")
    got = _state(page, sid, "oneshot")
    assert got["steps"] == [0, 5, 10] and got["gate"] == {"5": 0.5} and got["sel"] == ["5"]
    page.keyboard.press("ArrowUp")   # (one row: nothing)
    assert _state(page, sid, "oneshot")["steps"] == [0, 5, 10]
    _undo(page)
    assert same() == (before["steps"], before["gate"])


def test_a_one_shot_shift_arrow_moves_a_bar(shot):
    page, sid = shot
    page.evaluate("a=>{const p=CRATE.MX.slots[a.id];p.n=2;CRATE.mxSave();CRATE.setTab('M')}", dict(id=sid))
    page.wait_for_selector(f'[data-mxstep="{sid}:31"]')
    page.wait_for_timeout(700)
    _marquee(page, sid, "oneshot", (0, 5), (0, 7))
    page.keyboard.press("Shift+ArrowRight")
    got = _state(page, sid, "oneshot")
    assert got["steps"] == [0, 10, 22] and got["gate"] == {"22": 0.5}
    page.evaluate("a=>{const p=CRATE.MX.slots[a.id];p.n=1;CRATE.mxSave();CRATE.setTab('M')}", dict(id=sid))


def test_a_one_shot_clicks_still_toggle_fast_and_with_a_wobble(shot):
    page, sid = shot
    before = _state(page, sid, "oneshot")
    ks = [1, 2, 3, 4, 6]   # four empty, then the lit one at 6
    assert [_lit(before, "oneshot", 0, k) for k in ks] == [False] * 4 + [True]
    for x, y in [_center(page, _cell(sid, "oneshot", 0, k)) for k in ks]:
        page.mouse.click(x, y)
    got = _state(page, sid, "oneshot")
    assert got["steps"] == [0, 1, 2, 3, 4, 10] and not got["gate"]
    page.wait_for_timeout(700)
    x, y = _center(page, _cell(sid, "oneshot", 0, 12))
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 3, y + 2)
    page.mouse.up()
    got = _state(page, sid, "oneshot")
    assert got["steps"] == [0, 1, 2, 3, 4, 10, 12] and got["sel"] == []
    _undo(page)   # one undo step
    assert _state(page, sid, "oneshot")["steps"] == [0, 1, 2, 3, 4, 10]
    page.wait_for_timeout(700)
    page.locator(_cell(sid, "oneshot", 0, 10)).click(modifiers=["Shift"])   # ⇧: its gate, as always
    assert _state(page, sid, "oneshot")["gate"] == {"10": 0.5}


def test_a_drag_on_one_grid_leaves_the_slicer_selection_and_clip_alone(gp):
    page, ids = gp["page"], gp["ids"]
    _set(page, ids, "oneshot")
    page.evaluate("a=>{CRATE.MX.skClip={n:1,hits:[{o:0,lane:0,start:true,cond:null}]}}", {})
    _marquee(page, ids["oneshot"], "oneshot", (0, 5), (0, 7))
    page.keyboard.press("Meta+c")
    assert page.evaluate("JSON.stringify(CRATE.MX.skClip)") == json.dumps({"n": 1, "hits": [{"o": 0, "lane": 0, "start": True, "cond": None}]}, separators=(",", ":"))
    page.evaluate("CRATE.MX.skClip=null;CRATE.MX.osHits=null")
