"""What the server answers late never lands in what replaced what it was asked for: a saved mix still opening, another one opened meanwhile, a
snapshot gone to while the dice are thrown, a save and an undo that take a while. The answers are held back here, so no speed matters. Nothing is
heard: the browser is muted."""
import pytest

from test_explore_ui import SLOTS
from test_mashup_beat1_ui import call, mixed, opened, part, ready, site  # noqa: F401

pytestmark = pytest.mark.ui
SNAPS = "CRATE.MX.snaps.map(s=>s.order.map(i=>s.slots[i].db||0))"


def snap(db, name):
    return dict(order=["drums"], roles={"drums": "drums"}, slots={"drums": part("drums", 4, db=db)}, duck={}, name=name)


def saved(site, name, *levels, sel=0, shot=None):
    """A mix kept on the server: one drum loop (and a one-shot), a snapshot for each of its levels, saved on number sel."""
    more = {"a": dict(shot, db=0)} if shot else {}
    snaps = [snap(db, f"{name} {k}") for k, db in enumerate(levels)]
    for s in snaps if shot else ():
        s["order"], s["roles"]["a"], s["slots"]["a"] = ["drums", "a"], "oneshot", more["a"]
    mix = mixed({"drums": part("drums", 4, db=levels[sel]), **more}, name=name, sel=sel, snaps=snaps)
    mix["roles"].update({"a": "oneshot"} if shot else {})
    call(site, "api/stems/save", name=name, mix=mix, state={}, outs=[])


class Held:
    """The requests to one place whose body has `what` in it wait until they are let go."""
    def __init__(self, page, path, what=""):
        self.page, self.path, self.what, self.kept, self.on = page, path, what, [], True
        page.route(f"**/api/{path}", self.take)

    def take(self, route):
        if self.on and self.what in (route.request.post_data or ""):
            self.kept.append(route)
        else:
            route.fallback()

    def wait(self, n=1):
        for _ in range(100):
            if len(self.kept) >= n:
                return
            self.page.wait_for_timeout(50)
        raise AssertionError(f"{self.path} was not asked for")

    def go(self, answer=None):
        self.on = False
        for r in self.kept:
            r.fulfill(json=answer) if answer is not None else r.continue_()
        self.kept = []
        self.page.wait_for_timeout(600)


@pytest.fixture
def page(opened, site):
    saved(site, "First", -1, -2, -3, sel=2)
    saved(site, "Second", -11, -12)
    saved(site, "Third", -1, -2, -3, sel=2, shot=SLOTS["oneshot"])
    sliced = {"drums": part("drums", 4, db=0), "a": SLOTS["skip"]}
    call(site, "api/stems/save", name="Sliced", mix=dict(mixed(sliced, name="Sliced"), roles={"drums": "drums", "a": "skip"}), state={}, outs=[])
    page = opened(mixed({"drums": part("drums", 4, db=0)}, name="Untitled"))
    ready(page)
    return page


def pick(page, name):
    page.click("#mxfile")
    page.click("#mxload")
    page.click(f'#mxopen [data-mxo="{name}"]')
    page.wait_for_selector("#mxopen", state="detached")


def opens(page, name):
    pick(page, name)
    page.wait_for_function("n=>CRATE.MX.name===n&&CRATE.MX.on&&CRATE.MX.slots.drums.buf&&!CRATE.MX.slots.drums._loading", arg=name)


def test_snapshots_gone_to_while_a_mix_opens(page):
    render = Held(page, "stems/render")
    pick(page, "Third")
    page.wait_for_function("CRATE.MX.name==='Third'")
    render.wait()
    for _ in range(2):                                                 # (its menu opened and shut: the page is drawn with what is in it now)
        page.click("#mxfile")
    for k in (1, 2, 1):
        page.click(f'[data-sn="{k}"]')
        page.wait_for_function("k=>CRATE.MX.slots.drums.db===-1-k", arg=k)
    render.go()
    page.wait_for_function("CRATE.MX.on&&!CRATE.MX.slots.drums._loading")
    assert page.evaluate("CRATE.MX.slots.drums.db") == -2
    page.click('[data-sn="1"]')
    page.wait_for_timeout(300)
    assert page.evaluate(SNAPS) == [[-1, 0], [-2, 0], [-3, 0]]            # (the last one had become a copy of the one before it)
    assert page.evaluate("CRATE.MX.snapSel") == 1


def test_what_you_change_while_a_mix_opens_is_kept_in_its_snapshot(page):
    info = Held(page, "stems/info")
    pick(page, "First")
    page.wait_for_function("CRATE.MX.name==='First'")
    page.evaluate("CRATE.MX.slots.drums.db=-20")
    page.click('[data-sn="0"]')
    page.wait_for_function("CRATE.MX.snapSel===0")
    info.go()
    assert page.evaluate(SNAPS) == [[-1], [-2], [-20]]


def test_the_mix_you_opened_last_is_the_one_you_get(page):
    first = Held(page, "stems/saved", '"First"')
    pick(page, "First")
    first.wait()
    opens(page, "Second")
    first.go()
    assert page.evaluate("[CRATE.MX.name,CRATE.MX.opened,CRATE.MX.slots.drums.db]") == ["Second", "Second", -11]
    assert page.evaluate(SNAPS) == [[-11], [-12]]


def test_a_new_mix_stays_empty_when_the_one_asked_for_before_it_comes(page):
    first = Held(page, "stems/saved", '"First"')
    pick(page, "First")
    first.wait()
    for _ in range(2):                                                 # (it asks first: there is unsaved work)
        page.click("#mxfile")
        page.click("#mxnew")
        if page.evaluate("!CRATE.MX.order.some(i=>CRATE.MX.slots[i])"):
            break
        page.keyboard.press("Escape")
    assert page.evaluate("CRATE.MX.order.some(i=>CRATE.MX.slots[i])") is False
    first.go()
    assert page.evaluate("[CRATE.MX.order.some(i=>CRATE.MX.slots[i]),CRATE.MX.snaps.length]") == [False, 0]


def test_the_dice_thrown_on_one_snapshot_do_not_land_in_the_next(page):
    opens(page, "First")
    page.click("#mxplay")
    dice = Held(page, "stems/pick")
    page.evaluate("void CRATE.mxRoll('drums')")
    dice.wait()
    page.click('[data-sn="0"]')
    page.wait_for_function("CRATE.MX.snapSel===0")
    dice.go(dict(part=part("drums", 8, semis=0)))
    assert page.evaluate("[CRATE.MX.slots.drums.bar0,CRATE.MX.slots.drums.db,BLEND.changed()]") == [4, -1, False]
    assert page.evaluate(SNAPS) == [[-1], [-2], [-3]]


def test_the_dice_land_where_they_were_thrown(page):
    opens(page, "First")
    page.click("#mxplay")
    dice = Held(page, "stems/pick")
    page.evaluate("void CRATE.mxRoll('drums')")
    dice.wait()
    dice.go(dict(part=part("drums", 8, semis=0)))
    page.wait_for_function("CRATE.MX.slots.drums.bar0===8")


def test_a_save_never_takes_the_mix_that_came_meanwhile(page):
    sent = []
    page.on("request", lambda r: sent.append(r.post_data) if r.url.endswith("/api/stems/save") else None)
    second = Held(page, "stems/saved", '"Second"')
    pick(page, "Second")
    second.wait()
    names = Held(page, "stems/saved")
    page.click("#mxfile")
    page.click("#mxsave")
    names.wait()
    second.go()
    page.wait_for_function("CRATE.MX.name==='Second'")
    names.go()
    assert not sent                                                    # (Second would have been saved under this one's name)
    assert page.evaluate("[CRATE.MX.opened,!!CRATE.MX._saving]") == ["Second", False]


def test_a_save_that_ends_late_says_nothing_of_the_mix_that_is_open_then(page):
    opens(page, "First")
    save = Held(page, "stems/save")
    page.click("#mxfile")
    page.click("#mxsave")
    save.wait()
    opens(page, "Second")
    save.go()
    page.wait_for_function("!CRATE.MX._saving")
    assert page.evaluate("[CRATE.MX.name,CRATE.MX.opened]") == ["Second", "Second"]


def test_what_you_do_while_an_undo_waits_is_not_lost(page):
    opens(page, "First")
    page.click("#mxplay")
    page.wait_for_timeout(700)
    page.evaluate("CRATE.MX.slots.drums.db=-5;CRATE.mxSave()")
    beat = Held(page, "song/beat1")
    # (the step undone is read back as one that also moved the song's beat 1, which the server has to be asked for)
    page.evaluate("""()=>{const read=JSON.parse;JSON.parse=(t,f)=>{const o=read(t,f);if(o&&o.slots&&!('name' in o)){JSON.parse=read;o.beat1={1:1}}return o};
      void CRATE.mxUndo(-1)}""")
    beat.wait()
    page.evaluate("CRATE.MX.slots.drums.mute=true;CRATE.mxSave()")
    beat.go({"beat1": None})
    assert page.evaluate("[CRATE.MX.slots.drums.mute,CRATE.MX.slots.drums.db]") == [True, -5]
    page.wait_for_function("!document.querySelector('#mxundo').disabled")


@pytest.mark.parametrize("track", ["drums", "a"])
def test_dice_still_under_way_do_not_land_after_an_undo(page, track):
    opens(page, "Sliced")
    page.click("#mxplay")
    page.wait_for_function("CRATE.MX.slots.a.loops.every(l=>l._buf)")
    page.wait_for_timeout(700)
    page.evaluate("CRATE.MX.slots.drums.db=-5;CRATE.mxSave()")
    was = page.evaluate("[CRATE.MX.slots.drums.bar0,CRATE.MX.slots.a.loops.map(l=>l.bar0)]")
    dice = Held(page, "stems/pick")
    page.evaluate("t=>void CRATE.mxRoll(t)", track)
    dice.wait()
    page.click("#mxundo")
    page.wait_for_function("CRATE.MX.slots.drums.db===0")
    dice.go(dict(part=part("drums", 12, semis=0)))
    dice.on = True                                                     # (a slicer asks for its loops one after the other: none is asked for in vain)
    page.wait_for_timeout(400)
    dice.go(dict(part=part("drums", 12, semis=0)))
    assert page.evaluate("[CRATE.MX.slots.drums.bar0,CRATE.MX.slots.a.loops.map(l=>l.bar0)]") == was
    assert page.evaluate("CRATE.MX.slots.drums.db") == 0 and page.is_enabled("#mxredo")


def test_what_you_change_while_the_next_snapshot_waits_is_kept_in_the_one_you_leave(page):
    opens(page, "First")
    info = Held(page, "stems/info")                                     # (it waits for its audio, then for the bar line)
    page.click('[data-sn="0"]')
    info.wait()
    page.evaluate("CRATE.MX.slots.drums.db=-20")
    info.go()
    page.wait_for_function("CRATE.MX.snapSel===0&&CRATE.MX.snapNext==null")
    assert page.evaluate(SNAPS) == [[-1], [-2], [-20]]
    assert page.evaluate("[CRATE.MX.slots.drums.db,CRATE.MX.loose]") == [-1, None]


def test_the_snapshot_you_are_on_clicked_again_still_drops_your_changes(page):
    opens(page, "First")
    page.evaluate("CRATE.MX.slots.drums.db=-20")
    page.click('[data-sn="2"]')
    page.wait_for_function("CRATE.MX.slots.drums.db===-3")
    assert page.evaluate(SNAPS) == [[-1], [-2], [-3]]
