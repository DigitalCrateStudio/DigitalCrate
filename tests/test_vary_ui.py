"""Vary across snapshots (static/mx-vary.js) on a real page: a treatment for each snapshot that has the same part, heard there, and nothing
changed until Keep. Nothing is heard: the browser is muted."""
import json

import pytest

from test_explore_ui import PATTERN, SLOTS, S, go, heard, pattern  # noqa: F401
from test_mashup_beat1_ui import opened, part, site  # noqa: F401

pytestmark = pytest.mark.ui


def snap(kind, drums=None, name=None, **more):
    """A snapshot with the part in track a, and maybe a drum loop beside it."""
    slots = {"a": dict(SLOTS[kind], **more)}
    if drums is not None:
        slots["drums"] = part("drums", drums)
    out = dict(order=list(slots), roles={"a": kind, **({"drums": "drums"} if drums is not None else {})}, slots=slots, duck={})
    return dict(out, name=name) if name else out


def start(go, kind, snaps, sel=0):
    """The page on snapshot sel."""
    first = snaps[sel]
    page = go(kind, snaps=snaps, sel=sel, **{k: first[k] for k in ("order", "roles", "slots")})
    page.wait_for_function("CRATE.MX.order.every(i=>!CRATE.MX.slots[i]?._loading)")
    return page


def open_list(page):
    page.click('[data-trmore="a"]')
    page.click('[data-mxvary="a"]')
    page.wait_for_selector(".mxv")


def picks(page):
    return page.locator(".mxv-row select").evaluate_all("l=>l.map(x=>x.value)")


def slots(page):
    """The part in every snapshot, as it would be saved."""
    return page.evaluate(f"CRATE.MX.snaps.map(s=>s.slots.a?[({PATTERN})(s.slots.a),!!s.slots.a.mute,s.slots.a.db||0]:null)")


FOUR = lambda kind: [snap(kind), snap(kind, 4), snap(kind, 4, db=-3), snap(kind)]


def test_the_plan(go):
    page = go("oneshot")
    got = page.evaluate("""()=>{const out=[];for(let n=2;n<9;n++)for(let s=1;s<60;s++)for(const peak of [-1,1,n-1]){
        const r=CRATE.vary.plan(n,['i0','i1','i2','c0'],{cuts:['c0'],peak,rnd:STEPGEN.rng(s)});out.push([n,peak,r])}return out}""")
    late = [0, 0]
    for n, peak, r in got:
        gone = [i for i, x in enumerate(r) if x == "out"]
        assert len(r) == n and r[0] == "same" and all(a != b for a, b in zip(r, r[1:])), r
        assert len(gone) <= (2 if n > 5 else 1) and n - 1 not in gone and peak not in gone, r
        if 1 < peak < n and r[peak - 1] != "same":
            assert r[peak] == "same", r
        if n == 8 and "c0" in r:
            late[r.index("c0") > 3] += 1
    assert any("out" in r for _, _, r in got) and late[1] > late[0]
    assert page.evaluate("CRATE.vary.plan(4,[],{rnd:()=>.5})")[:3] == ["same", "out", "same"]
    a = "CRATE.vary.plan(6,['i0','i1','i2'],{rnd:STEPGEN.rng(5)})"
    assert page.evaluate(a) == page.evaluate(a)


@pytest.mark.parametrize("kind", SLOTS)
def test_heard_in_their_snapshots_and_nothing_changed_until_keep(go, kind):
    page = start(go, kind, FOUR(kind))
    was, sig, before = page.evaluate("[CRATE.mxSave(),CRATE.mxSig(),localStorage.dcStems]")
    yours, undo = slots(page), page.locator("#mxundo").is_disabled()
    open_list(page)
    p = picks(page)
    assert p[0] == "same" and len(p) == 4 and all(a != b for a, b in zip(p, p[1:])) and p.count("out") <= 1
    line = next(i for i, x in enumerate(p) if x.startswith("i"))
    page.click(f'.mxv [data-v="hear:{line}"]')
    page.wait_for_selector(f'.mxv-row.on[data-vrow="{line}"]')
    assert page.evaluate("[CRATE.MX.on,CRATE.MX.snapSel]") == [True, line]
    assert heard(page) != json.loads(json.dumps(yours[line][0])) and pattern(page) == yours[line][0]
    # left out: the other tracks go on without it
    page.select_option(f'.mxv [data-vk="{line}"]', "out")
    assert not page.evaluate("(p=>[...(p.steps||[]),...(p.pads||[]).flatMap(x=>x.steps),...(p.seq||[]).filter(j=>j>=0)].length)(CRATE.explore.heard('a',CRATE.MX.slots.a,1e6))")
    # what a save, a reload, the dirty check, undo and the snapshots hold: yours, where you were
    assert page.evaluate("[CRATE.mxSave(),CRATE.mxSig(),localStorage.dcStems]") == [was, sig, before]
    assert slots(page) == yours and page.locator("#mxundo").is_disabled() == undo
    page.click('.mxv [data-v="close"]')
    page.wait_for_function("CRATE.MX.snapSel===0&&!CRATE.vary.held()")
    assert not page.evaluate("CRATE.MX.on") and not page.locator(".mxv").count()
    page.wait_for_timeout(300)
    assert page.evaluate("[CRATE.mxSig(),localStorage.dcStems]") == [sig, before] and slots(page) == yours


@pytest.mark.parametrize("kind", SLOTS)
def test_keep_is_one_step_over_all_of_them(go, kind):
    page = start(go, kind, FOUR(kind), sel=1)
    sig, yours = page.evaluate("CRATE.mxSig()"), slots(page)
    open_list(page)
    for k, v in ((1, "i0"), (2, "out"), (3, "i1")):
        page.select_option(f'.mxv [data-vk="{k}"]', v)
    page.click('.mxv [data-v="keep"]')
    page.wait_for_selector(".mxv", state="detached")
    now = slots(page)
    assert now[0] == yours[0] and now[1][0] != yours[1][0] and now[3][0] not in (now[1][0], yours[3][0])
    assert now[2] == [yours[2][0], True, -3]                 # (left out: its pattern and level stay for later)
    assert pattern(page) == now[1][0] and not page.evaluate("BLEND.changed()")   # the one you are on: in the mixer too
    after = page.evaluate("CRATE.mxSig()")
    page.wait_for_timeout(800)
    page.click("#mxundo")
    page.wait_for_function("s=>CRATE.mxSig()===s", arg=sig)
    assert slots(page) == yours
    page.wait_for_function("document.querySelector('#toast').innerText.startsWith('undone')")
    page.click("#mxredo")
    page.wait_for_function("s=>CRATE.mxSig()===s", arg=after)
    assert slots(page) == now
    page.reload()
    page.click("#tabM")
    page.wait_for_function("CRATE.MX.snaps?.length===4")
    assert slots(page) == now


def test_a_snapshot_you_changed_is_left_alone(go):
    snaps = [snap("oneshot"), snap("oneshot", steps=[0, 8], name="Break"), snap("oneshot", mute=True), snap("oneshot"), dict(order=["drums"], roles={"drums": "drums"}, slots={"drums": part("drums", 4)}, duck={})]
    page = start(go, "oneshot", snaps)
    yours = slots(page)
    open_list(page)
    said = page.locator(".mxv-row").all_inner_texts()
    assert "Break" in said[1] and "Changed there already" in said[1] and "Left out there already" in said[2] and "Not in this snapshot" in said[4]
    assert page.locator(".mxv-row select").count() == 2
    page.click('.mxv [data-v="keep"]')
    now = slots(page)
    assert now[0] == yours[0] and now[1:3] == yours[1:3] and now[3] != yours[3] and now[4] is None


def test_what_you_had_changed_is_back_after_listening(go):
    """Work on the snapshot you are on that is in none yet: put back by Close, kept there when you go on elsewhere."""
    page = start(go, "oneshot", FOUR("oneshot"))
    page.evaluate("()=>{CRATE.MX.slots.a.db=-7;CRATE.mxSave()}")
    stored = page.evaluate("localStorage.dcStems")
    open_list(page)
    page.click('.mxv [data-v="hear:2"]')
    page.wait_for_selector('.mxv-row.on[data-vrow="2"]')
    page.click('.mxv [data-v="close"]')
    page.wait_for_function("CRATE.MX.snapSel===0&&!CRATE.vary.held()")
    assert page.evaluate("[CRATE.MX.slots.a.db,CRATE.MX.snaps[0].slots.a.db]") == [-7, 0] and page.evaluate("localStorage.dcStems") == stored
    open_list(page)
    page.click('.mxv [data-v="hear:2"]')
    page.wait_for_selector('.mxv-row.on[data-vrow="2"]')
    page.click('[data-mxmute="a"]')                          # an edit, where you hear it: you are on that snapshot now
    assert page.evaluate("[CRATE.MX.snapSel,CRATE.MX.snaps[0].slots.a.db,!!CRATE.vary.held()]") == [2, -7, False]
    assert json.loads(page.evaluate("localStorage.dcStems"))["sel"] == 2


def test_from_line_to_line_while_it_plays(go):
    page = start(go, "oneshot", FOUR("oneshot"))
    page.click("#mxplay")
    open_list(page)
    for k in (1, 3):
        page.select_option(f'.mxv [data-vk="{k}"]', "i0")
        page.click(f'.mxv [data-v="hear:{k}"]')
        assert page.locator(".mxv-row.wait").count() == 1
        page.wait_for_selector(f'.mxv-row.on[data-vrow="{k}"]')
        assert page.evaluate("[CRATE.MX.on,CRATE.MX.snapSel]") == [True, k] and heard(page) != pattern(page)
    # asked for another before the first is in: only the last comes
    page.click('.mxv [data-v="hear:0"]')
    page.click('.mxv [data-v="hear:2"]')
    page.wait_for_selector('.mxv-row.on[data-vrow="2"]')
    page.wait_for_timeout(2300)
    assert page.evaluate("CRATE.MX.snapSel") == 2
    page.focus(".mxv")
    page.keyboard.press("Escape")
    page.wait_for_function("CRATE.MX.snapSel===0&&!CRATE.vary.held()")
    assert page.evaluate("CRATE.MX.on")                      # (it was playing before)


def test_the_item_only_where_there_is_something_to_vary(go):
    page = start(go, "oneshot", [snap("oneshot")])
    page.click('[data-trmore="a"]')
    assert not page.locator('[data-mxvary="a"]').count()
    page = start(go, "oneshot", [snap("oneshot"), snap("oneshot", steps=[4])])
    page.click('[data-trmore="a"]')
    page.click('[data-mxvary="a"]')
    page.wait_for_function("document.querySelector('#toast').innerText.includes('No other snapshot has this part')")
    assert not page.locator(".mxv").count()


def test_the_strip_changes_under_the_list(go):
    page = start(go, "oneshot", FOUR("oneshot"))
    open_list(page)
    page.select_option('.mxv [data-vk="3"]', "i0")
    page.evaluate("()=>{CRATE.MX.slots.a.db=-5;CRATE.mxSave()}")
    page.click("#snrep")                                     # written again: the list goes on, your choice with it
    assert picks(page)[3] == "i0"
    page.click('[data-xopen="a"]')                           # Explore on the same track: one panel at a time
    assert not page.locator(".mxv").count() and page.locator(".mxx").count() == 1
    page.click('.mxx [data-x="close"]')
    open_list(page)
    page.click("#sncap")
    page.wait_for_selector(".mxv", state="detached")
    assert "The snapshots changed" in page.inner_text("#toast")
