"""The Mashup's one pattern model (static/mx-pattern.js, docs/plans/component-library.md phase 4 step 1) and the grids
that edit patterns.

Pins: each gesture the pattern grids take today (the Step Slicer's and the Vocal Chopper's, a one-shot's steps, the drum
rack's lane), from a set pattern, as a hand does it, and what save() writes after it: the pattern's own fields and the
selection. tests/pattern_grid_pins.json holds what the page did before the grids went through the model; set
PAT_RECORD=1 to write it again (only on purpose, from a page whose grids are known to be right).

The model: every kind's pattern read as hits and written back field for field (PAT.set(p, PAT.of(p)) leaves the part as
it was, odd shapes too), and its edit operations.

    pytest --ui tests/test_pattern_model.py
"""
import json
import os
from pathlib import Path

import pytest

from conftest import add_track  # noqa: F401
from test_kind_roundtrip import rt_site, rt_browser, added, settle  # noqa: F401  (the fixtures)
from test_vocal_chopper import _chopper, _many

pytestmark = pytest.mark.ui
PINS = Path(__file__).resolve().parent / "pattern_grid_pins.json"
RECORD = os.environ.get("PAT_RECORD") == "1"


@pytest.fixture(scope="module")
def grid_page(rt_site, rt_browser):
    """A mashup with a Step Slicer (4 layers), a Vocal Chopper (8 chops), a drum rack and a one-shot, each dealt; stopped."""
    ctx = rt_browser.new_context(viewport={"width": 1440, "height": 1400})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(rt_site["base"])
    page.click("#tabM")
    page.wait_for_selector("#mxadd")
    page.evaluate("CRATE.MX.key='C';CRATE.MX.bpm=120")
    page.evaluate("CRATE.vcStart({vbars:999})")
    ids = {kind: added(page, kind) for kind in ("skip", "rack", "oneshot")}
    ids["vchop"] = _chopper(page)
    _many(page, ids["vchop"], 8)
    settle(page)
    page.evaluate("CRATE.MX.on&&CRATE.mxPlay(false)")
    page.wait_for_function("!CRATE.MX.on")
    assert not errors, errors
    recorded = json.loads(PINS.read_text()) if PINS.exists() and not RECORD else {}
    got = {}
    yield dict(page=page, ids=ids, errors=errors, pins=recorded, got=got)
    if RECORD and got:
        old = json.loads(PINS.read_text()) if PINS.exists() else {}
        old.update(got)
        PINS.write_text(json.dumps(dict(sorted(old.items())), indent=1, sort_keys=True) + "\n")
    ctx.close()


@pytest.fixture
def gp(grid_page):
    grid_page["errors"].clear()
    yield grid_page
    assert not grid_page["errors"], grid_page["errors"]


# ---------------------------------------------------------------- set patterns

# a Step Slicer's (4 layers, a bar of 16ths): layer 0 plays other chops at steps 1 and 10, layer 2 at step 5;
# conditions on lit steps and one on an empty step (it waits for its note)
SLICER = dict(seq=[0, 0, 1, -1, 2, 2, 2, -1, 3, -1, 0, 1, -1, 2, 3, 3],
              cond={1: {"w": 0.5}, 4: {"ab": [1, 2]}, 9: {"w": 0.25}, 14: {"fx": "reverse", "fw": 0.5}},
              orders={0: {1: 5, 10: 12}, 2: {5: 0}})
# a Vocal Chopper's (8 chops, a bar of 16ths): notes 0-2 (chop 0), 3-4 (1), 6-7 and 8-9 (2: two notes, one after the
# other), 11-13 (3), 15 (4); conditions in a note, on a note's first step and on an empty step
CHOPPER = dict(seq=[0, 0, 0, 1, 1, -1, 2, 2, 2, 2, -1, 3, 3, 3, -1, 4],
               nst=[1, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 0, 0, 0, 1],
               cond={1: {"w": 0.5}, 6: {"ab": [1, 2]}, 7: {"ab": [1, 2]}, 10: {"w": 0.25}, 11: {"fx": "reverse", "fw": 0.5}})
HIT = ["Percussion/Kick/hit0.wav", "Percussion/Snare/hit1.wav", "Percussion/Hat Closed/hit2.wav", "Percussion/Rim & Clap/hit3.wav"]
RACK = [dict(steps=[0, 8, 10], vel={"8": 0.6}, flam=[8], cond={8: {"w": 0.5}}),
        dict(steps=[4, 12], takes=[HIT[3]], pins={"4": 1}),
        dict(steps=[2, 6, 10, 14], vel={"6": 0.35})]
SHOT = dict(steps=[0, 6, 10], gate={"6": 0.5})

SET_SK = """a=>{const p=CRATE.MX.slots[a.id],cyc=a.seq.length;p.n=1;p.res=16;p.seq=a.seq.slice();
  if(a.nst)p.nst=a.nst.slice();else delete p.nst;
  p.cond=Array.from({length:cyc},(_,s)=>a.cond[s]||null);
  p.loops.forEach((l,j)=>{const o=(a.orders||{})[j];if(o){l.order=Array.from({length:cyc},(_,s)=>o[s]!=null?o[s]:s)}else delete l.order});
  CRATE.MX.skSel=null;CRATE.MX.skClip=null;CRATE.MX.vcSel=null;CRATE.skTune.set(a.id,p.pitch||null)}"""
SET_RACK = """a=>{const p=CRATE.MX.slots[a.id],cyc=16;p.n=1;p.tall=true;CRATE.MX.rkOpen=null;
  p.pads.forEach((x,j)=>{const d=a.pads[j]||{steps:[]};['vel','flam','pins','cond','takes','order','seed'].forEach(k=>delete x[k]);
   x.steps=d.steps.slice();x.vel=Object.assign({},d.vel||{});if(d.flam)x.flam=d.flam.slice();if(d.pins)x.pins=Object.assign({},d.pins);if(d.takes)x.takes=d.takes.slice();
   if(d.cond)x.cond=Array.from({length:cyc},(_,s)=>d.cond[s]||null);x.mute=false});
  CRATE.MX.rkClip=null;CRATE.mxSave();CRATE.setTab('M')}"""
SET_SHOT = """a=>{const p=CRATE.MX.slots[a.id];p.n=1;p.steps=a.steps.slice();p.gate=Object.assign({},a.gate);CRATE.mxSave();CRATE.setTab('M')}"""

# what is pinned: the pattern's fields as save() wrote them, and the selection
STATE = """a=>{const m=JSON.parse(localStorage.getItem('dcStems')),s=m.slots[a.id]||{},S=CRATE.MX.skSel;
  const out={sel:S&&S.id===a.id?[...S.steps].sort((x,y)=>x-y):[]};
  if(a.kind==='skip'||a.kind==='vchop'){['seq','nst','cond','n','res'].forEach(k=>out[k]=s[k]===undefined?null:s[k]);if(a.kind==='skip')out.orders=(s.loops||[]).map(l=>l.order||null)}
  if(a.kind==='rack')out.pads=(s.pads||[]).map(x=>{const o={};['steps','vel','flam','pins','cond'].forEach(k=>{if(x[k]!==undefined)o[k]=x[k]});return o});
  if(a.kind==='oneshot'){out.steps=s.steps;out.gate=s.gate===undefined?null:s.gate}
  return out}"""


def _js(x):
    """x as the page takes it (an object's keys are text)."""
    return json.loads(json.dumps(x))


def _set(page, ids, kind):
    sid = ids[kind]
    if kind == "skip":
        page.evaluate(SET_SK, _js(dict(id=sid, **SLICER)))
    elif kind == "vchop":
        page.evaluate(SET_SK, _js(dict(id=sid, **CHOPPER)))
    elif kind == "rack":
        page.evaluate(f"(()=>{{const p=CRATE.MX.slots[{json.dumps(sid)}],H={json.dumps(HIT)};while(p.pads.length<3)p.pads.push({{sample:H[p.pads.length],name:'x',kind:'perc',steps:[],vel:{{}},db:0,mute:false}});p.pads.length=3;p.pads.forEach((x,j)=>{{x.sample=H[j];x.kind=['kick','snare','hat'][j]}})}})()")
        settle(page)
        page.evaluate(SET_RACK, _js(dict(id=sid, pads=RACK)))
    else:
        page.evaluate(SET_SHOT, dict(id=sid, **SHOT))
    sel = {"skip": "data-skcell", "vchop": "data-skcell", "rack": "data-rkstep", "oneshot": "data-mxstep"}[kind]
    page.wait_for_selector(f'[{sel}^="{sid}:"]')
    page.wait_for_timeout(700)   # (what follows is its own undo step)


def _state(page, ids, kind):
    return page.evaluate(STATE, dict(id=ids[kind], kind=kind))


def _box(page, sel):
    page.locator(sel).scroll_into_view_if_needed()
    return page.evaluate(f"(()=>{{const r=document.querySelector({json.dumps(sel)}).getBoundingClientRect();return {{x:r.x,y:r.y,w:r.width,h:r.height}}}})()")


class Hand:
    """The grid's gestures as a hand does them, on one track's cells."""

    def __init__(self, page, sid, attr="data-skcell"):
        self.page, self.sid, self.attr = page, sid, attr

    def sel(self, j, k):
        return f'[{self.attr}="{self.sid}:{j}:{k}"]'

    def click(self, j, k, mods=()):
        self.page.locator(self.sel(j, k)).click(modifiers=list(mods))

    def dbl(self, j, k):
        self.page.locator(self.sel(j, k)).dblclick()

    def drag(self, j0, k0, j1, k1, alt=False, edge=False, corner=False):
        a, b = _box(self.page, self.sel(j0, k0)), _box(self.page, self.sel(j1, k1))
        x0 = a["x"] + (a["w"] - 2 if edge else 3 if corner else a["w"] / 2)
        y0 = a["y"] + (3 if corner else a["h"] / 2)
        x1, y1 = b["x"] + (3 if corner else b["w"] / 2), b["y"] + (3 if corner else b["h"] / 2)
        if alt:
            self.page.keyboard.down("Alt")
        self.page.mouse.move(x0, y0)
        self.page.mouse.down()
        for f in (0.2, 0.5, 0.8, 1.0):
            self.page.mouse.move(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)
        self.page.mouse.up()
        if alt:
            self.page.keyboard.up("Alt")

    def key(self, *keys):
        for k in keys:
            self.page.keyboard.press(k)


# each gesture: (the kind, what the hand does). The slicer's and chopper's cells are row:step
CASES = {
    # the Step Slicer
    "sk_click_empty_adds": ("skip", lambda h: h.click(1, 3)),
    "sk_click_over_another_layer": ("skip", lambda h: h.click(3, 0)),
    "sk_click_selects_and_shift_adds": ("skip", lambda h: (h.click(0, 0), h.click(1, 2, ["Shift"]), h.click(2, 13, ["Meta"]))),
    "sk_shift_click_a_selected_step_drops_it": ("skip", lambda h: (h.click(0, 0), h.click(1, 2, ["Shift"]), h.click(0, 0, ["Shift"]))),
    "sk_dblclick_lit_takes_out": ("skip", lambda h: h.dbl(2, 5)),
    "sk_dblclick_empty_adds": ("skip", lambda h: h.dbl(0, 7)),
    "sk_drag_moves_to_row_and_step": ("skip", lambda h: h.drag(0, 1, 2, 3)),
    "sk_drag_along_keeps_the_chop": ("skip", lambda h: h.drag(0, 1, 0, 3)),
    "sk_drag_onto_a_lit_step": ("skip", lambda h: h.drag(0, 10, 0, 13)),
    "sk_alt_drag_copies": ("skip", lambda h: h.drag(0, 1, 0, 7, alt=True)),
    "sk_drag_two_overlapping": ("skip", lambda h: (h.click(0, 0), h.click(0, 1, ["Shift"]), h.drag(0, 1, 0, 2))),
    "sk_drag_clamps_to_the_lane": ("skip", lambda h: (h.click(3, 15), h.click(0, 0, ["Shift"]), h.drag(0, 0, 0, 4))),
    "sk_marquee_selects": ("skip", lambda h: h.drag(3, 3, 0, 6, corner=True)),
    "sk_marquee_then_backspace": ("skip", lambda h: (h.drag(3, 3, 0, 6, corner=True), h.key("Backspace"))),
    "sk_shift_marquee_adds": ("skip", lambda h: (h.click(0, 0), h.page.keyboard.down("Shift"), h.drag(1, 12, 3, 15, corner=True), h.page.keyboard.up("Shift"))),
    "sk_delete_key": ("skip", lambda h: (h.click(0, 10), h.click(3, 8, ["Shift"]), h.key("Delete"))),
    "sk_copy_paste": ("skip", lambda h: (h.click(0, 0), h.click(0, 1, ["Shift"]), h.key("Meta+c", "Meta+v"))),
    "sk_copy_paste_twice": ("skip", lambda h: (h.click(0, 10), h.click(1, 11, ["Shift"]), h.key("Meta+c", "Meta+v", "Meta+v"))),
    "sk_paste_with_nothing_selected": ("skip", lambda h: (h.click(1, 2), h.click(2, 4, ["Shift"]), h.key("Meta+c", "Escape", "Meta+v"))),
    "sk_duplicate": ("skip", lambda h: (h.click(2, 4), h.click(2, 5, ["Shift"]), h.click(2, 6, ["Shift"]), h.key("Meta+d"))),
    "sk_duplicate_over_the_end": ("skip", lambda h: (h.click(1, 11), h.click(3, 14, ["Shift"]), h.key("Meta+d"))),
    "sk_arrows_move": ("skip", lambda h: (h.click(0, 10), h.key("ArrowUp", "ArrowDown", "ArrowRight", "ArrowLeft", "ArrowLeft"))),
    "sk_shift_arrow_is_a_step": ("skip", lambda h: (h.click(1, 2), h.key("Shift+ArrowRight"))),
    "sk_cmd_a_selects_every_lit_step": ("skip", lambda h: (h.click(0, 0), h.key("Meta+a"))),
    "sk_escape_drops_the_selection": ("skip", lambda h: (h.click(0, 0), h.key("Meta+a", "Escape"))),
    "sk_undo_a_move": ("skip", lambda h: (h.drag(0, 1, 2, 3), h.key("Meta+z"))),
    # the Vocal Chopper
    "vc_click_empty_adds": ("vchop", lambda h: h.click(5, 5)),
    "vc_click_before_a_note_of_its_chop": ("vchop", lambda h: h.click(2, 5)),
    "vc_click_after_a_note_of_its_chop": ("vchop", lambda h: h.click(1, 5)),
    "vc_click_inside_another_note": ("vchop", lambda h: h.click(5, 1)),
    "vc_click_selects_the_note": ("vchop", lambda h: h.click(0, 1)),
    "vc_shift_click_adds_a_note": ("vchop", lambda h: (h.click(0, 1), h.click(3, 12, ["Shift"]))),
    "vc_dblclick_lit_takes_out_a_step": ("vchop", lambda h: h.dbl(0, 1)),
    "vc_dblclick_empty_adds": ("vchop", lambda h: h.dbl(6, 10)),
    "vc_drag_moves_a_note": ("vchop", lambda h: h.drag(2, 6, 4, 9)),
    "vc_drag_onto_the_head_of_a_note_of_its_chop": ("vchop", lambda h: h.drag(1, 3, 3, 10)),
    "vc_alt_drag_copies": ("vchop", lambda h: h.drag(2, 6, 2, 4, alt=True)),
    "vc_drag_part_of_a_note": ("vchop", lambda h: (h.drag(4, 12, 3, 13, corner=True), h.drag(3, 12, 3, 13))),
    "vc_alt_drag_part_of_a_note": ("vchop", lambda h: (h.drag(4, 12, 3, 13, corner=True), h.drag(3, 12, 3, 13, alt=True))),
    "vc_resize_longer_stops_at_the_next": ("vchop", lambda h: h.drag(2, 9, 2, 13, edge=True)),
    "vc_resize_longer_into_a_gap": ("vchop", lambda h: h.drag(1, 4, 1, 7, edge=True)),
    "vc_resize_shorter": ("vchop", lambda h: h.drag(3, 13, 3, 11, edge=True)),
    "vc_resize_two_notes": ("vchop", lambda h: (h.click(0, 1), h.click(3, 12, ["Shift"]), h.drag(3, 13, 3, 12, edge=True))),
    "vc_marquee_then_backspace": ("vchop", lambda h: (h.drag(2, 1, 0, 7, corner=True), h.key("Backspace"))),
    "vc_copy_paste": ("vchop", lambda h: (h.click(2, 6), h.key("Meta+c", "Meta+v"))),
    "vc_copy_paste_part_of_notes": ("vchop", lambda h: (h.drag(1, 1, 0, 3, corner=True), h.key("Meta+c", "Meta+v"))),
    "vc_duplicate": ("vchop", lambda h: (h.click(3, 11), h.key("Meta+d"))),
    "vc_duplicate_two_notes": ("vchop", lambda h: (h.click(0, 0), h.click(1, 3, ["Shift"]), h.key("Meta+d"))),
    "vc_arrows_move": ("vchop", lambda h: (h.click(1, 3), h.key("ArrowDown", "ArrowRight", "ArrowUp", "ArrowUp"))),
    "vc_shift_arrow_is_a_bar": ("vchop", lambda h: (h.click(4, 15), h.key("Shift+ArrowLeft"))),
    "vc_delete_a_note": ("vchop", lambda h: (h.click(2, 8), h.key("Backspace"))),
    "vc_undo_a_move": ("vchop", lambda h: (h.drag(2, 6, 4, 9), h.key("Meta+z"))),
    # a drum rack's lane (taller: a row a pad, its steps to click)
    "rk_click_adds": ("rack", lambda h: h.click(0, 4)),
    "rk_click_takes_out": ("rack", lambda h: h.click(0, 8)),
    "rk_shift_click_softer": ("rack", lambda h: (h.click(2, 2, ["Shift"]), h.click(2, 6, ["Shift"]), h.click(2, 6, ["Shift"]))),
    "rk_alt_click_flam": ("rack", lambda h: (h.click(0, 0, ["Alt"]), h.click(0, 8, ["Alt"]), h.click(2, 5, ["Alt"]))),
    "rk_cmd_click_pins": ("rack", lambda h: (h.click(1, 12, ["Meta"]), h.click(1, 4, ["Meta"]), h.click(1, 4, ["Meta"]), h.click(1, 7, ["Meta"]))),
    "rk_click_takes_out_a_pinned_step": ("rack", lambda h: h.click(1, 4)),
    # a one-shot's steps
    "os_click_adds": ("oneshot", lambda h: h.page.locator(f'[data-mxstep="{h.sid}:3"]').click()),
    "os_click_takes_out": ("oneshot", lambda h: h.page.locator(f'[data-mxstep="{h.sid}:6"]').click()),
    "os_shift_click_gates": ("oneshot", lambda h: [h.page.locator(f'[data-mxstep="{h.sid}:{k}"]').click(modifiers=["Shift"]) for k in (10, 10, 6, 6, 3)]),
}


def _wheel(page, sid, j, k, dy, alt=False):
    sel = f'[data-rkstep="{sid}:{j}:{k}"]'
    b = _box(page, sel)
    page.mouse.move(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
    if alt:
        page.keyboard.down("Alt")
    page.mouse.wheel(0, dy)
    if alt:
        page.keyboard.up("Alt")
    page.wait_for_timeout(50)


CASES["rk_wheel_strength_and_chance"] = ("rack", lambda h: (_wheel(h.page, h.sid, 0, 8, -100), _wheel(h.page, h.sid, 2, 6, 100), _wheel(h.page, h.sid, 2, 6, 100),
                                                         _wheel(h.page, h.sid, 2, 6, 100), _wheel(h.page, h.sid, 2, 6, 100), _wheel(h.page, h.sid, 1, 3, -100),
                                                         _wheel(h.page, h.sid, 0, 0, 100, alt=True)))


@pytest.mark.parametrize("case", list(CASES))
def test_each_grid_gesture_writes_what_it_did_before(gp, case):
    page, ids = gp["page"], gp["ids"]
    kind, act = CASES[case]
    _set(page, ids, kind)
    before = _state(page, ids, kind)
    act(Hand(page, ids[kind], {"rack": "data-rkstep"}.get(kind, "data-skcell")))
    if "undo" in case:
        settle(page)
    got = dict(before=before, after=_state(page, ids, kind))
    if RECORD:
        gp["got"][case] = got
        return
    want = gp["pins"].get(case)
    assert want is not None, f"no pin for {case}: record with PAT_RECORD=1"
    assert got["before"] == want["before"], "the set pattern is not the one pinned"
    assert got["after"] == want["after"], f"{case}: {json.dumps(want['after'])} -> {json.dumps(got['after'])}"


# ---------------------------------------------------------------- the grid's edits, over many patterns

# Each of the slicer's and chopper's grid edits (CRATE.skGridEdit: what the gestures above call) on patterns dealt at
# random (seeded), and what save() wrote after it. tests/pattern_edit_corpus.json holds what the page did before the
# edits went through the model (PAT_RECORD=1 writes it again, from a page whose edits are known to be right).
CORPUS = Path(__file__).resolve().parent / "pattern_edit_corpus.json"
CONDS = [{"w": 0.5}, {"ab": [1, 2]}, {"fx": "reverse", "fw": 0.5}, {"w": 0.25, "ab": "fill"}]


def _deal(rnd, kind):
    """A pattern as the grid holds it: a slicer's steps on 4 layers (now and then one on a layer it no longer has), with
    rules and re-cut layers; a chopper's notes on 8 chops (some right after one of their own chop), with rules."""
    cyc = rnd.choice((16, 16, 32))
    seq, nst = [-1] * cyc, [0] * cyc
    if kind == "skip":
        for s in range(cyc):
            if rnd.random() > 0.3:
                seq[s] = 5 if rnd.random() < 0.04 else rnd.randrange(4)
        orders = {}
        for j in range(4):
            if rnd.random() < 0.4:
                orders[j] = {s: rnd.randrange(-1, cyc) for s in range(cyc) if rnd.random() < 0.3}
    else:
        s, orders = 0, None
        while s < cyc:
            if rnd.random() < 0.35:
                s += 1
                continue
            j, n = rnd.randrange(8), rnd.randint(1, 4)
            nst[s] = 1
            for k in range(s, min(cyc, s + n)):
                seq[k] = j
            s += n
    cond = {s: rnd.choice(CONDS) for s in range(cyc) if rnd.random() < 0.2}
    return dict(seq=seq, nst=nst if kind == "vchop" else None, cond=cond, orders=orders or {})


def _op(rnd, kind, a):
    seq = a["seq"]
    cyc = len(seq)
    lit = [s for s in range(cyc) if seq[s] >= 0]
    if kind == "vchop" and rnd.random() < 0.5:   # (whole notes, as a click selects them)
        starts = [s for s in lit if a["nst"][s] or s == 0 or seq[s - 1] != seq[s]]
        pick = set(rnd.sample(starts, min(len(starts), rnd.randint(1, 3)))) if starts else set()
        sel, cur = [], None
        for s in range(cyc):
            if s in pick:
                cur = seq[s]
            elif cur is not None and (seq[s] != cur or s in starts):
                cur = None
            if cur is not None:
                sel.append(s)
    else:
        sel = sorted(rnd.sample(lit, min(len(lit), rnd.randint(1, 5)))) if lit else []
    sel += [s for s in range(cyc) if s not in lit and rnd.random() < 0.05]   # (a marquee's empty steps)
    rows = 4 if kind == "skip" else 8
    ops = ["move", "move", "remove", "duplicate", "add", "dbl", "paste", "arrow"] + (["resize", "resize"] if kind == "vchop" else [])
    op = rnd.choice(ops)
    if op == "move":
        return ["move", sel, rnd.randint(-3, 3), rnd.randint(-6, 6), rnd.random() < 0.3]
    if op == "arrow":
        return ["move", sel, *rnd.choice([(-1, 0), (1, 0), (0, -1), (0, 1), (0, -16), (0, 16)]), False]
    if op == "remove":
        return ["remove", sel]
    if op == "duplicate":
        return ["duplicate", sel]
    if op == "resize":
        return ["resize", sel, rnd.choice(lit) if lit else 0, rnd.choice([-4, -2, -1, 1, 2, 3, 6])]
    if op == "paste":
        return ["paste", sel, rnd.randrange(cyc)]
    j, k = rnd.randrange(rows), rnd.randrange(cyc)
    if op == "add":
        for _ in range(cyc):
            if seq[k] != j:
                break
            k = (k + 1) % cyc
        return ["add", j, k]
    return ["dbl", j, k]


def _corpus():
    import random
    rnd = random.Random(4)
    out = []
    for i in range(320):
        kind = "skip" if i % 2 else "vchop"
        a = _deal(rnd, kind)
        out.append(dict(kind=kind, set=a, op=_op(rnd, kind, a)))
    return out


def _digest(x):
    import hashlib
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


REPLAY = """C=>{const SET=""" + SET_SK + """,ST=""" + STATE + """,E=CRATE.skGridEdit,out=[];
  for(const c of C.cases){const id=C.ids[c.kind];SET(Object.assign({id},c.set));const before=ST({id,kind:c.kind});const [op,...a]=c.op;
   if(op==='paste'){E.copy(id,a[0]);E.paste(id,a[1])}else if(op==='add'||op==='dbl')E[op](id,a[0],a[1]);else E[op](id,...a);
   out.push({before,after:ST({id,kind:c.kind})})}return out}"""


def test_each_grid_edit_writes_what_it_did_before_over_many_patterns(gp):
    page, ids = gp["page"], gp["ids"]
    cases = _corpus()
    got = page.evaluate(REPLAY, _js(dict(ids={"skip": ids["skip"], "vchop": ids["vchop"]}, cases=cases)))
    got = [dict(before=_digest(g["before"]), after=g["after"]) for g in got]
    if RECORD:
        CORPUS.write_text(json.dumps(got, separators=(",", ":")) + "\n")
        return
    want = json.loads(CORPUS.read_text())
    assert len(want) == len(got)
    bad = [i for i in range(len(got)) if got[i] != want[i]]
    for i in bad[:3]:
        print(i, cases[i]["op"], json.dumps(want[i]["after"]), json.dumps(got[i]["after"]))
    assert all(got[i]["before"] == want[i]["before"] for i in range(len(got))), "the dealt patterns are not the ones pinned"
    assert not bad, f"{len(bad)} of {len(got)} edits differ, first {bad[:10]}: {cases[bad[0]]['op']}: {json.dumps(want[bad[0]]['after'])} -> {json.dumps(got[bad[0]]['after'])}"


# ---------------------------------------------------------------- the model: read and written back, field for field

# a part's own fields as a plain copy (no runtime fields: audio, chains, caches), to read and write without the page
PLAIN = """k=>JSON.parse(JSON.stringify(CRATE.MX.slots[k],(f,v)=>f.startsWith('_')||(v&&typeof v==='object'&&!Array.isArray(v)&&Object.getPrototypeOf(v)!==Object.prototype)?undefined:v))"""

# odd shapes of each kind's pattern, each a function of a plain copy of the part (it sets them)
ODD = {
    "shot": [
        ("as set", "p=>{p.n=1;p.steps=[0,6,10];p.gate={6:0.5}}"),
        ("empty", "p=>{p.steps=[];delete p.gate}"),
        ("no steps at all", "p=>{delete p.steps;p.gate={}}"),
        ("unsorted, twice, past the end, a gate waiting", "p=>{p.n=1;p.steps=[10,3,3,40,0];p.gate={3:0.5,7:0.25,40:0.5}}"),
        ("two bars", "p=>{p.n=2;p.steps=[0,16,31];p.gate={31:0.25}}"),
    ],
    "rack": [
        ("as set", "p=>{p.n=1;p.pads.forEach((x,j)=>{x.steps=[[0,8,10],[4,12],[2,6,10,14]][j]||[];x.vel=j===0?{8:0.6}:{};delete x.flam;delete x.pins;delete x.cond;delete x.takes})}"),
        ("takes and pins, some waiting", "p=>{p.n=1;const x=p.pads[1];x.steps=[4,12];x.takes=[p.pads[0].sample];x.pins={4:2,12:1,7:1};x.order='shuffle';x.seed=3}"),
        ("strengths, flams and rules waiting, a strength of 1 said", "p=>{p.n=1;const x=p.pads[0];x.steps=[0,8];x.vel={0:1,8:0.35,9:0.6};x.flam=[8,3];x.cond=[{w:0.5},null,null,{ab:[1,2]},null]}"),
        ("rules longer than the cycle", "p=>{p.n=1;const x=p.pads[2];x.steps=[2];x.cond=Object.assign(new Array(40).fill(null),{2:{w:0.25},33:{w:0.5}})}"),
        ("two bars, unsorted, twice", "p=>{p.n=2;const x=p.pads[0];x.steps=[24,3,3,16,31];x.vel={24:0.6}}"),
        ("a pad with no steps, an empty pad", "p=>{delete p.pads[1].steps;p.pads[2].steps=[];p.pads[2].vel={}}"),
    ],
    "slice": [
        ("as set", "p=>{p.n=1;p.res=16;p.seq=[0,0,1,-1,2,2,2,-1,3,-1,0,1,-1,2,3,3];p.cond=Object.assign(new Array(16).fill(null),{1:{w:0.5},9:{w:0.25}});p.loops.forEach((l,j)=>{if(j===0)l.order=Array.from({length:16},(_,s)=>s===1?5:s);else delete l.order})}"),
        ("empty", "p=>{p.seq=[];delete p.cond;p.loops.forEach(l=>delete l.order)}"),
        ("rests as null, past the end of the cycle", "p=>{p.n=1;p.res=16;p.seq=Array.from({length:40},(_,s)=>s%5===0?null:s%4);p.cond=[null,{w:0.5}]}"),
        ("a step on a layer it no longer has", "p=>{p.n=1;p.res=16;p.seq=Array.from({length:16},(_,s)=>s%3?6:1);delete p.cond}"),
        ("orders short, long, with no chop and not whole", "p=>{p.n=1;p.res=16;p.seq=Array.from({length:16},(_,s)=>s%4);p.loops[0].order=[3,2,1];p.loops[1].order=Array.from({length:20},(_,s)=>s%2?-1:15-s);p.loops[2].order=Array.from({length:16},(_,s)=>s+0.4);p.loops[3].order=Array.from({length:16},(_,s)=>s)}"),
        ("rules as a dict", "p=>{p.n=1;p.res=16;p.seq=Array.from({length:16},(_,s)=>s%4);p.cond={1:{w:0.5}}}"),
        ("eighths over four bars", "p=>{p.n=4;p.res=8;p.seq=Array.from({length:32},(_,s)=>s%7?s%4:-1);p.cond=Object.assign(new Array(32).fill(null),{30:{w:0.5}});p.loops[1].order=Array.from({length:32},(_,s)=>31-s)}"),
        ("32nds over two bars, accents", "p=>{p.n=2;p.res=32;p.seq=Array.from({length:64},(_,s)=>s%3?s%4:-1);p.acc=Array.from({length:64},(_,s)=>s%4?0:1)}"),
    ],
    "chop": [
        ("as set", "p=>{p.n=1;p.res=16;p.seq=[0,0,0,1,1,-1,2,2,2,2,-1,3,3,3,-1,4];p.nst=[1,0,0,1,0,0,1,0,1,0,0,1,0,0,0,1];p.cond=Object.assign(new Array(16).fill(null),{1:{w:0.5},10:{w:0.25}})}"),
        ("its notes not marked", "p=>{p.n=1;p.res=16;p.seq=[0,0,0,1,1,-1,2,2,2,2,-1,3,3,3,-1,4];delete p.nst}"),
        ("marks of the wrong length", "p=>{p.n=1;p.res=16;p.seq=[0,0,0,1,1,-1,2,2,2,2,-1,3,3,3,-1,4];p.nst=[1,0,1,0,1]}"),
        ("marks mid-note and none where a chop changes", "p=>{p.n=1;p.res=16;p.seq=[0,0,0,1,1,-1,2,2,2,2,-1,3,3,3,-1,4];p.nst=[0,1,0,0,0,0,0,1,0,1,0,0,1,0,0,0]}"),
        ("a step on a chop it no longer has", "p=>{p.n=1;p.res=16;p.seq=[12,12,-1,1,1,-1,2,2,2,2,-1,3,3,3,-1,4]}"),
        ("empty", "p=>{p.seq=[];delete p.nst;delete p.cond}"),
        ("32nds over two bars, rules in a note and past the end", "p=>{p.n=2;p.res=32;p.seq=Array.from({length:64},(_,s)=>s%9<5?Math.floor(s/9)%8:-1);p.cond=Object.assign(new Array(70).fill(null),{1:{w:0.5},2:{ab:[1,2]},68:{w:0.25}})}"),
    ],
}
SLOT = {"shot": "oneshot", "rack": "rack", "slice": "skip", "chop": "vchop"}

ROUND = """a=>{const P=CRATE.PAT,J=x=>JSON.stringify(x),base=""" + PLAIN + """,out=[];
  for(const [name,kind,src] of a.cases){const p=base(a.ids[kind]);(0,eval)('('+src+')')(p);const b=J(p),pat=P.of(p),read=J(p);
   const w1=P.set(p,pat),a1=J(p),w2=P.set(p,JSON.parse(J(pat))),a2=J(p);
   out.push({name,kind:pat.kind,pure:b===read,wrote:w1||w2,same:a1===b&&a2===b,hits:pat.hits.length})}return out}"""


def _odd():
    return [[name, kind, src] for kind, cases in ODD.items() for name, src in cases]


def test_reading_a_pattern_and_writing_it_back_leaves_every_kind_as_it_was(gp):
    page, ids = gp["page"], gp["ids"]
    got = page.evaluate(ROUND, dict(ids={k: ids[v] for k, v in SLOT.items()}, cases=_odd()))
    assert len(got) == len(_odd())
    for r in got:
        assert r["pure"], f"{r['kind']} {r['name']}: reading it changed the part"
        assert not r["wrote"], f"{r['kind']} {r['name']}: writing it back as read wrote something"
        assert r["same"], f"{r['kind']} {r['name']}: the part is not as it was"
    assert {r["kind"] for r in got} == {"shot", "rack", "slice", "chop"}
    assert all(r["hits"] > 0 for r in got if r["name"] == "as set")


# a pattern written into a part of its kind with no pattern (the fields as a new track has them): read back, the same
REBUILD = """a=>{const P=CRATE.PAT,J=x=>JSON.stringify(x),base=""" + PLAIN + """,out=[];
  const sorted=o=>o&&typeof o==='object'?Array.isArray(o)?o.map(sorted):Object.fromEntries(Object.keys(o).sort().map(k=>[k,sorted(o[k])])):o;
  const form=pat=>J(sorted({hits:pat.hits.slice().sort((x,y)=>x.lane-y.lane||x.s-y.s),keep:pat.keep}));
  const blank={shot:p=>{p.steps=[];delete p.gate},rack:p=>p.pads.forEach(x=>{x.steps=[];['vel','flam','pins','cond'].forEach(f=>delete x[f])}),
   slice:p=>{p.seq=(p.seq||[]).map(()=>-1);delete p.cond;p.loops.forEach(l=>delete l.order)},chop:p=>{p.seq=(p.seq||[]).map(()=>-1);delete p.nst;delete p.cond}};
  for(const [name,kind,src] of a.cases){const p=base(a.ids[kind]);(0,eval)('('+src+')')(p);const pat=P.of(p);blank[kind](p);P.set(p,pat);
   out.push({name,kind,want:form(pat),got:form(P.of(p))})}return out}"""


def test_a_pattern_written_into_an_empty_part_reads_back_the_same(gp):
    page, ids = gp["page"], gp["ids"]
    got = page.evaluate(REBUILD, dict(ids={k: ids[v] for k, v in SLOT.items()}, cases=_odd()))
    bad = [f"{r['kind']} {r['name']}: {r['want'][:300]} -> {r['got'][:300]}" for r in got if r["want"] != r["got"]]
    assert not bad, "\n".join(bad)


def test_the_live_tracks_patterns_written_back_save_the_same(gp):
    page, ids = gp["page"], gp["ids"]
    for kind in ("skip", "vchop", "rack", "oneshot"):
        _set(page, ids, kind)
    before = page.evaluate("JSON.parse(localStorage.getItem('dcStems')).slots")
    wrote = page.evaluate(f"(()=>{{const P=CRATE.PAT;return {json.dumps(list(ids.values()))}.map(id=>P.set(CRATE.MX.slots[id],P.of(CRATE.MX.slots[id])))}})()")
    page.evaluate("CRATE.mxSave()")
    after = page.evaluate("JSON.parse(localStorage.getItem('dcStems')).slots")
    assert wrote == [False] * 4
    for sid in ids.values():
        assert json.dumps(before[sid], sort_keys=True) == json.dumps(after[sid], sort_keys=True)


def test_the_model_reads_each_kind_as_hits(gp):
    """The model's shape, one example a kind: a hit a lit step (a chopper's note: its steps), its lane, velocity and
    the kind's own fields; what waits at an empty place in keep."""
    page, ids = gp["page"], gp["ids"]
    of = lambda kind, src: page.evaluate(f"(()=>{{const p=({PLAIN})({json.dumps(ids[SLOT[kind]])});({src})(p);return CRATE.PAT.of(p)}})()")
    shot = of("shot", "p=>{p.n=1;p.steps=[0,6];p.gate={6:0.5,9:0.25}}")
    assert {k: shot[k] for k in ("kind", "cyc", "steps", "rows", "mono")} == dict(kind="shot", cyc=16, steps=16, rows=1, mono=True)
    assert shot["hits"] == [dict(s=0, len=1, lane=0, v=1), dict(s=6, len=1, lane=0, v=1, gate=0.5)]
    assert shot["keep"] == {"9": {"gate": 0.25}}
    rack = of("rack", "p=>{p.n=1;p.pads.forEach((x,j)=>{x.steps=j?[]:[0,8];x.vel=j?{}:{8:0.6,3:0.5};delete x.pins;delete x.takes;delete x.cond;if(!j)x.flam=[8]})}")
    assert rack["mono"] is False and rack["rows"] == 3
    assert rack["hits"] == [dict(s=0, len=1, lane=0, v=1), dict(s=8, len=1, lane=0, v=0.6, flam=1)]
    assert rack["keep"] == {"0:3": {"v": 0.5}}
    sl = of("slice", "p=>{p.n=1;p.res=16;p.seq=[0,-1,1].concat(new Array(13).fill(-1));p.cond=[null,{w:0.5},{ab:[1,2]}];p.loops.forEach(l=>delete l.order);p.loops[0].order=Array.from({length:16},(_,s)=>s?s:7)}")
    assert sl["hits"] == [dict(s=0, len=1, lane=0, v=1, chop=7), dict(s=2, len=1, lane=1, v=1, chop=2, cond={"ab": [1, 2]})]
    assert sl["keep"] == {"1": {"cond": {"w": 0.5}}}
    ch = of("chop", "p=>{p.n=1;p.res=16;p.seq=[3,3,3,3,-1,3,3].concat(new Array(9).fill(-1));p.nst=[1,0,1,0,0,1,0].concat(new Array(9).fill(0));p.cond=[null,{w:0.5}]}")
    assert ch["hits"] == [dict(s=0, len=2, lane=3, v=1, conds=[None, {"w": 0.5}]), dict(s=2, len=2, lane=3, v=1), dict(s=5, len=2, lane=3, v=1)]
    assert ch["keep"] == {}


def test_the_edits_work_on_a_rack_and_a_one_shot_too(gp):
    """The grid's edits are the model's, not the slicer's: on a rack (a hit a pad a step; lanes don't take each other's
    steps) and a one-shot they move, copy and take out hits with what each holds (step 2 points those grids at them)."""
    page, ids = gp["page"], gp["ids"]
    run = lambda kind, src, edit: page.evaluate(f"""(()=>{{const P=CRATE.PAT,p=({PLAIN})({json.dumps(ids[SLOT[kind]])});({src})(p);
      const r=({edit})(P,P.of(p));if(r)P.set(p,r.pat);return {{p,sel:r&&r.sel}}}})()""")
    RK = "p=>{p.n=1;p.pads.forEach((x,j)=>{x.steps=j?[]:[0,8];x.vel=j?{}:{8:0.6};delete x.flam;delete x.pins;delete x.takes;delete x.cond;if(!j){x.flam=[8];x.cond=Object.assign(new Array(16).fill(null),{8:{w:0.5}})}});p.pads[2].steps=[9,12]}"
    r = run("rack", RK, "(P,t)=>P.move(t,['0:8'],2,1,false)")
    a, c = r["p"]["pads"][0], r["p"]["pads"][2]
    assert r["sel"] == ["2:9"]
    assert a["steps"] == [0] and a["vel"] == {} and a["flam"] == [] and not any(a["cond"])          # (the hit and all it held left pad 0)
    assert c["steps"] == [9, 12] and c["vel"] == {"9": 0.6} and c["flam"] == [9] and c["cond"][9] == {"w": 0.5}   # (pad 2's own hit at 9 gave way to it)
    r = run("rack", RK, "(P,t)=>P.move(t,['0:0','0:8'],0,4,true)")
    assert r["p"]["pads"][0]["steps"] == [0, 4, 8, 12] and r["p"]["pads"][0]["vel"] == {"8": 0.6, "12": 0.6} and r["p"]["pads"][2]["steps"] == [9, 12]
    r = run("rack", RK, "(P,t)=>P.duplicate(t,['0:0','2:9'])")
    assert r["sel"] == ["0:10"] and r["p"]["pads"][0]["steps"] == [0, 8, 10] and r["p"]["pads"][2]["steps"] == [9, 12]   # (past the cycle: left out)
    r = run("rack", RK, "(P,t)=>P.remove(t,['0:8','2:12'])")
    assert r["p"]["pads"][0]["steps"] == [0] and r["p"]["pads"][2]["steps"] == [9] and r["p"]["pads"][0]["cond"][8] == {"w": 0.5}   # (its rule waits)
    r = run("rack", RK, "(P,t)=>P.paste(t,P.copy(t,['0:0','0:8']),4)")
    assert r["p"]["pads"][0]["steps"] == [0, 4, 8, 12] and r["sel"] == ["0:4", "0:12"] and r["p"]["pads"][0]["vel"] == {"8": 0.6, "12": 0.6}
    assert r["p"]["pads"][0]["flam"] == [8, 12] and r["p"]["pads"][0]["cond"][12] == {"w": 0.5}
    SH = "p=>{p.n=1;p.steps=[0,6];p.gate={6:0.5}}"
    r = run("shot", SH, "(P,t)=>P.move(t,[6],0,2,false)")
    assert r["p"]["steps"] == [0, 8] and r["p"]["gate"] == {"8": 0.5}
    r = run("shot", SH, "(P,t)=>P.add(t,0,3)")
    assert r["p"]["steps"] == [0, 3, 6] and r["sel"] == [3]
    r = run("shot", SH, "(P,t)=>P.remove(t,[6])")
    assert r["p"]["steps"] == [0] and r["p"]["gate"] == {}
