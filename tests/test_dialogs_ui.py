"""Esc and the page's dialogs (browser.py: modal, closeModal and the one Esc listener), and the effects dock's row of cards.

    pytest --ui tests/test_dialogs_ui.py
"""
import json

import pytest

from test_kind_roundtrip import rt_site, rt_browser, added, settle  # noqa: F401  (the fixtures)

pytestmark = pytest.mark.ui

FOCUS = "(document.activeElement.id||document.activeElement.dataset.help||document.activeElement.dataset.tredit||'')"


@pytest.fixture(scope="module")
def mix(rt_site, rt_browser):
    """A mashup with a bass (every card of the effects dock: Even, Transients, Duck) and an "other" beside its drums."""
    ctx = rt_browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(rt_site["base"])
    page.click("#tabM")
    page.wait_for_selector("#mxadd")
    page.evaluate("CRATE.MX.key='C';CRATE.MX.bpm=120")
    ids = {kind: added(page, kind) for kind in ("drums", "bass")}
    settle(page)
    page.evaluate("CRATE.MX.on&&CRATE.mxPlay(false)")
    yield page, ids
    ctx.close()
    assert not errors, errors


@pytest.fixture
def page(mix):
    page, ids = mix
    page.set_viewport_size({"width": 1440, "height": 900})
    page.evaluate("ids=>{document.getElementById('modal').hidden=true;for(const id of Object.values(ids))delete CRATE.MX.slots[id].fxOrder;CRATE.setTab('M')}", ids)
    page.ids = ids
    return page


def open_(page):
    return page.evaluate("[!document.getElementById('modal').hidden,!document.getElementById('helppop').hidden]")


def dock(page, kind="bass"):
    b = page.locator(f'[data-tredit="{page.ids[kind]}:fx"]')
    if b.get_attribute("aria-expanded") != "true":
        b.click()
    page.wait_for_selector(".trdock-fx>.trfxrail")
    page.locator("#treditor").scroll_into_view_if_needed()


def test_esc_closes_the_export_dialog_one_thing_a_press_and_gives_the_focus_back(page):
    """⇩ Ableton…, a ? open over it, a track's FX open under it: Esc closes the ?, then the dialog, then the FX."""
    dock(page)
    page.click("#mxexport")
    page.click('#mxexmodal [data-help="fx"]')
    assert open_(page) == [True, True]
    page.keyboard.press("Escape")
    assert open_(page) == [True, False] and page.evaluate(FOCUS) == "fx"
    page.keyboard.press("Escape")
    assert open_(page) == [False, False] and page.evaluate(FOCUS) == "mxexport"
    assert page.locator(".trdock-fx").count() == 1                              # (one press, one thing)
    page.keyboard.press("Escape")
    assert page.locator(".trdock-fx").count() == 0


@pytest.mark.parametrize("opener", ["mxadd", "midibtn", "mxexport"])
def test_esc_closes_every_dialog_wherever_the_focus_is(page, opener):
    page.click("#" + opener)
    assert open_(page)[0]
    page.click("#modalBody h2")                                                 # (the focus on nothing in it)
    page.keyboard.press("Escape")
    assert not open_(page)[0] and page.evaluate(FOCUS) == opener


def test_a_dialogs_own_close_button_gives_the_focus_back_too(page):
    page.click("#mxexport")
    page.click("#mxexmodal [data-close]")
    assert not open_(page)[0] and page.evaluate(FOCUS) == "mxexport"


def test_esc_in_a_field_of_a_dialog_and_with_none_open_the_rename_still_has_it(page):
    page.click("#mxexport")
    page.focus("#mxexlay")
    page.keyboard.press("Escape")
    assert not open_(page)[0]
    sid = page.ids["bass"]
    page.click(f'[data-trmore="{sid}"]')
    page.click(f'[data-mxrename="{sid}"]')
    page.fill(f'[data-mxrenin="{sid}"]', "not kept")
    page.keyboard.press("Escape")
    assert page.locator(f'[data-mxrenin="{sid}"]').count() == 0 and page.evaluate("id=>CRATE.MX.names[id]||null", sid) is None


def test_esc_leaves_the_dialog_open_while_the_set_is_written(page):
    """From the save-as dialog to the written set, Esc does nothing; then the dialog closes by itself. A failed export
    draws it again, and Esc closes it."""
    held = []
    page.route("**/api/stems/exportas", lambda r: r.fulfill(json={"to": "/tmp/example.als"}))
    page.route("**/api/stems/export", lambda r: held.append(r))
    try:
        for ok in (True, False):
            page.click("#mxexport")
            page.wait_for_selector("#mxexgo:enabled")
            page.click("#mxexgo")
            page.wait_for_function("document.querySelector('#mxexgo').textContent==='exporting…'")
            page.keyboard.press("Escape")
            page.keyboard.press("Escape")
            assert open_(page)[0] and page.inner_text("#mxexgo") == "exporting…"
            while not held:
                page.wait_for_timeout(20)
            if ok:
                held.pop().fulfill(json=dict(als="example.als", tracks=2, clips=2, sections=1, scenes=1, bars=8, layout="session"))
                page.wait_for_function("document.getElementById('modal').hidden")
            else:
                held.pop().fulfill(status=500, json={"error": "no room"})
                page.wait_for_function("/export failed/.test(document.getElementById('toast').textContent)")
                page.wait_for_selector("#mxexgo:enabled")
                page.keyboard.press("Escape")
                assert not open_(page)[0]
    finally:
        page.unroute("**/api/stems/exportas"); page.unroute("**/api/stems/export")


# ---------------------------------------------------------------- the effects dock

CARDS = """(()=>{const r=document.querySelector('.trdock-fx>.trfxrail'),R=r.getBoundingClientRect(),d=r.parentElement.classList;
  return {over:r.scrollWidth-r.clientWidth,tops:[...new Set([...r.querySelectorAll('.trfxgroup:not(.trfxsource) .trcards>.trdev')].map(e=>Math.round(e.getBoundingClientRect().top)))].length,
    inside:[...r.querySelectorAll('.trcards>.trdev')].every(e=>{const b=e.getBoundingClientRect();return b.left>=R.left-1&&b.right<=R.right+1}),
    left:d.contains('moreleft'),right:d.contains('moreright')}})()"""


@pytest.mark.parametrize("width,rows", [(1600, 1), (1440, 1), (1100, 2)])
def test_every_effects_card_is_in_view(page, width, rows):
    """The bass has the most cards. One row from 1440 px, a second one when narrower; never a card past the edge."""
    page.set_viewport_size({"width": width, "height": 900})
    dock(page)
    c = page.evaluate(CARDS)
    assert c["inside"] and c["over"] <= 1 and c["tops"] == rows and not c["left"] and not c["right"], c


def test_a_narrow_dock_scrolls_and_says_which_edge_has_more(page):
    page.set_viewport_size({"width": 880, "height": 800})
    dock(page)
    page.evaluate("document.querySelector('.trdock-fx>.trfxrail').scrollLeft=0")
    page.wait_for_function("document.querySelector('.trdock-fx').matches('.moreright:not(.moreleft)')")
    page.evaluate("document.querySelector('.trdock-fx>.trfxrail').scrollLeft=200")
    page.wait_for_function("document.querySelector('.trdock-fx').matches('.moreright.moreleft')")
    page.evaluate("CRATE.setTab('M')")                                          # (drawn again: it keeps its place and its marks)
    assert page.evaluate(CARDS)["left"] and page.evaluate(CARDS)["right"]
    page.evaluate("document.querySelector('.trdock-fx>.trfxrail').scrollLeft=9999")
    page.wait_for_function("document.querySelector('.trdock-fx').matches('.moreleft:not(.moreright)')")


def middle(page):
    """The dock away from the window's edges: near one the browser scrolls the page under a drag by itself, and the card leaves the pointer."""
    page.evaluate("()=>document.querySelector('.trdock').scrollIntoView({block:'center'})")
    box = page.locator(".trdock").bounding_box()
    assert box["y"] > 60 and box["y"] + box["height"] < page.viewport_size["height"] - 60, box


def test_cards_are_dragged_across_rows_and_the_marker_shows_where_they_land(page):
    """Two rows (1100 px): Harmonics dragged onto Delay lands after it, its marker at Delay's right edge; dragged back onto
    Spatial FX, before it, the marker at the left. Alt with an arrow moves a card too."""
    sid = page.ids["bass"]
    page.set_viewport_size({"width": 1100, "height": 900})
    dock(page)
    middle(page)
    order = lambda: page.evaluate("id=>CRATE.MX.slots[id].fxOrder", sid)

    def drag(key, to):
        page.locator(f'[data-fxgrip="{sid}:{key}"]').hover()
        page.mouse.down()
        page.mouse.move(5, 5)
        box = page.locator(f'[data-fxcard="{sid}:{to}"]').bounding_box()
        for i in range(4):                                                     # (a drag hears each move a beat late)
            page.mouse.move(box["x"] + 30 + i, box["y"] + box["height"] - 6)
            page.wait_for_timeout(40)
        mark = page.evaluate("[...document.querySelectorAll('.fxdrop')].map(e=>[e.dataset.fxcard.split(':')[1],e.classList.contains('fxafter')])")
        page.mouse.up()
        page.wait_for_function("!document.querySelector('.fxdrop,.fxafter,.fxdragging,.trordernotice')")
        return mark
    assert drag("harm", "dly") == [["dly", True]]
    assert order() == ["spatial", "eq", "duck", "dly", "harm", "rev"]
    assert drag("harm", "spatial") == [["spatial", False]]
    assert order() == ["harm", "spatial", "eq", "duck", "dly", "rev"]
    page.locator(f'[data-fxgrip="{sid}:duck"]').focus()
    page.keyboard.press("Alt+ArrowRight")
    assert order() == ["harm", "spatial", "eq", "dly", "duck", "rev"]
    assert page.evaluate("document.activeElement.dataset.fxgrip") == f"{sid}:duck"


DRAWN = "async()=>{const card=document.querySelector('[data-fxcard]');await CRATE.mxSync();return !card.isConnected}"      # (as when another track's render comes in)


def test_a_card_held_still_while_the_tracks_change_is_not_lost(page):
    """The tracks drawn again under a held card would take its marker and its drop with them: they wait until it is let go, wherever that is."""
    sid = page.ids["bass"]
    page.set_viewport_size({"width": 1100, "height": 900})
    order = lambda: page.evaluate("id=>CRATE.MX.slots[id].fxOrder", sid)
    marked = lambda: page.evaluate("[...document.querySelectorAll('.fxdrop')].map(e=>e.dataset.fxcard.split(':')[1])")

    def hold():
        page.locator(f'[data-fxgrip="{sid}:harm"]').hover()
        page.mouse.down()
        page.mouse.move(5, 5)
        box = page.locator(f'[data-fxcard="{sid}:dly"]').bounding_box()
        for i in range(4):
            page.mouse.move(box["x"] + 30 + i, box["y"] + box["height"] - 6)
            page.wait_for_timeout(40)
        page.evaluate("()=>{window._card=document.querySelector('[data-fxcard]')}")
        assert page.evaluate(DRAWN) is False and marked() == ["dly"] and page.locator(".fxdragging").count() == 1

    clean = "!_card.isConnected&&!document.querySelector('.fxdrop,.fxafter,.fxdragging,.trordernotice')"      # (drawn again now, and nothing of the drag left)
    dock(page)
    middle(page)
    hold()
    page.mouse.move(5, 5)                                                       # let go where nothing takes it, and no mark says so
    page.wait_for_timeout(80)
    page.mouse.move(8, 5)
    page.wait_for_function("!document.querySelector('.fxdrop')")
    page.mouse.up()
    page.wait_for_function(clean)
    assert order() is None and page.evaluate(DRAWN) is True                     # (and later draws come at once)
    hold()
    a, b = (page.locator(f'[data-fxcard="{sid}:{k}"]').bounding_box() for k in ("dly", "rev"))
    page.mouse.move(b["x"] - 3, a["y"] + 20)                                    # between two cards: the mark stays, and is where it lands
    page.wait_for_timeout(80)
    page.mouse.move(b["x"] - 4, a["y"] + 20)
    page.wait_for_timeout(80)
    assert marked() == ["dly"]
    page.mouse.up()
    page.wait_for_function(clean)
    assert order() == ["spatial", "eq", "duck", "dly", "harm", "rev"] and page.evaluate(DRAWN) is True
