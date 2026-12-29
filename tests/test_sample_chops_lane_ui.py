"""Sample Chops' lane as one of the pattern grids (static/mx-grid.js, mx-pattern.js): what a click, a key and Record did before it was one, and what it has
since: notes picked, moved, copied and stretched, a lane of one to eight bars, a strength a note."""
import pytest

from test_sample_chops_pitch_ui import ID, P, browser, pg, site, slot  # noqa: F401  (the page with Sample Chops, stopped)

pytestmark = pytest.mark.ui


def at(pg, j, s, steps=32, part=0.5):  # noqa: F811
    """a place of the lane on the screen: chop j's row, step s"""
    row = pg.locator(".sclr").nth(j).locator(".sclc")
    row.scroll_into_view_if_needed()
    b = row.bounding_box()
    return b["x"] + b["width"] * (s + part) / steps, b["y"] + b["height"] / 2


def lane(pg, *taps):  # noqa: F811
    pg.evaluate(f"t=>{{{P}.taps=t.map(([s,j,len,o])=>({{s,j,len,...o}}));CRATE.mxSave()}}", [list(t) + [{}] * (4 - len(t)) for t in taps])
    pg.evaluate("CRATE.TR.select(CRATE.MX.order.at(-1))")
    pg.wait_for_timeout(100)


def notes(pg):  # noqa: F811
    return sorted((n["s"], n["j"], n["len"], *([n["d"]] if n.get("d") else [])) for n in slot(pg)["taps"])


def drawn(pg):  # noqa: F811
    return sorted(pg.eval_on_selector_all(".sclr", "l=>l.flatMap((r,j)=>[...r.querySelectorAll('.scnt')].map(n=>[parseFloat(n.style.left),j,parseFloat(n.style.width)]))"))


def test_a_click_writes_a_note_and_plays_it_and_a_click_on_a_note_takes_it_out(pg):  # noqa: F811
    lane(pg, (0, 0, 4), (8, 2, 6))
    pg.mouse.click(*at(pg, 5, 20))
    assert notes(pg) == [(0, 0, 4), (8, 2, 6), (20, 5, 2)] and pg.evaluate(f"{P}._sc&&{P}._sc.j") == 5
    assert drawn(pg) == [[0, 0, 12.5], [25, 2, 18.75], [62.5, 5, 6.25]]
    pg.mouse.click(*at(pg, 3, 2))                                      # inside another chop's note: that one ends there
    assert notes(pg) == [(0, 0, 2), (2, 3, 2), (8, 2, 6), (20, 5, 2)]
    pg.mouse.click(*at(pg, 2, 11))                                     # anywhere on a note
    assert notes(pg) == [(0, 0, 2), (2, 3, 2), (20, 5, 2)]
    pg.mouse.click(*at(pg, 6, 20))                                     # another chop on the same step takes its place
    assert notes(pg) == [(0, 0, 2), (2, 3, 2), (20, 6, 2)]


def test_what_is_recorded_is_written_on_its_line_as_long_as_the_key_was_down(pg):  # noqa: F811
    lane(pg)
    pg.click(f'[data-screc="{pg.evaluate(ID)}"]')
    pg.wait_for_function("CRATE.MX.on&&CRATE.MX.scRec")
    pg.wait_for_timeout(300)
    pg.keyboard.down("e")
    pg.wait_for_timeout(620)
    pg.keyboard.up("e")
    pg.evaluate("CRATE.mxPlay(false)")
    (s, j, n), = notes(pg)
    assert j == 6 and 3 <= n <= 6 and 0 <= s < 32                      # (0.62 s at 100: four 16ths)


def drag(pg, a, b, key=None):  # noqa: F811
    pg.mouse.move(*a)
    pg.mouse.down()
    if key:
        pg.keyboard.down(key)
    pg.mouse.move((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, steps=3)
    pg.mouse.move(*b, steps=3)
    pg.mouse.up()
    if key:
        pg.keyboard.up(key)


def picked(pg):  # noqa: F811
    return pg.evaluate("[...document.querySelectorAll('[data-sccell].sel')].map(c=>+c.dataset.sccell.split(':')[2])")


def test_notes_are_dragged_stretched_and_copied(pg):  # noqa: F811
    lane(pg, (0, 0, 4, dict(d=5)), (8, 2, 6))
    drag(pg, at(pg, 0, 1), at(pg, 3, 17))                              # by the step under the hand: sixteen on, three chops down, its pitch with it
    assert notes(pg) == [(8, 2, 6), (16, 3, 4, 5)] and picked(pg) == [16, 17, 18, 19]
    drag(pg, at(pg, 2, 9), at(pg, 2, 25), key="Alt")                   # Alt as it is let go: a copy
    assert notes(pg) == [(8, 2, 6), (16, 3, 4, 5), (24, 2, 6)]
    drag(pg, at(pg, 2, 13, part=0.97), at(pg, 2, 30))                  # the right edge: its length, up to the next note
    assert notes(pg) == [(8, 2, 8), (16, 3, 4, 5), (24, 2, 6)]
    pg.mouse.click(*at(pg, 10, 2))                                     # a click still writes one
    assert (2, 10, 2) in notes(pg) and picked(pg) == []
    pg.wait_for_timeout(700)
    pg.evaluate("CRATE.mxUndo(-1)")
    pg.wait_for_function(f"{P}.taps.length===3")
    pg.evaluate("CRATE.mxUndo(-1)")
    pg.wait_for_function(f"{P}.taps.some(n=>n.s===8&&n.len===6)")
    assert notes(pg) == [(8, 2, 6), (16, 3, 4, 5), (24, 2, 6)]


def test_picked_notes_take_the_keys_and_the_chops_keys_still_play(pg):  # noqa: F811
    lane(pg, (0, 0, 2), (4, 1, 2), (8, 2, 2))
    drag(pg, at(pg, 3, 6), at(pg, 0, 0, part=0.2))                     # a frame round the first two
    assert picked(pg) == [0, 1, 4, 5]
    pg.keyboard.press("Meta+d")
    assert notes(pg) == [(0, 0, 2), (4, 1, 2), (6, 0, 2), (8, 2, 2), (10, 1, 2)] and picked(pg) == [6, 7, 10, 11]
    pg.keyboard.press("ArrowRight")
    assert notes(pg) == [(0, 0, 2), (4, 1, 2), (7, 0, 2), (9, 2, 1), (11, 1, 2)]     # (what they land on gives way)
    pg.keyboard.press("Shift+ArrowRight")                              # a bar
    pg.keyboard.press("ArrowDown")
    assert notes(pg) == [(0, 0, 2), (4, 1, 2), (9, 2, 1), (23, 1, 2), (27, 2, 2)]
    pg.keyboard.press("Meta+c")
    pg.keyboard.press("Meta+v")                                        # right after them, as far as the lane goes
    assert notes(pg)[-1] == (29, 1, 2)
    pg.keyboard.press("Delete")
    assert (29, 1, 2) not in notes(pg)
    pg.keyboard.press("Meta+a")
    assert len(picked(pg)) == sum(n[2] for n in notes(pg))
    pg.keyboard.press("Escape")
    assert picked(pg) == []
    pg.keyboard.down("a")                                              # the ninth chop's own key
    assert pg.evaluate(f"{P}._sc.j") == 8 and pg.evaluate(f"{P}.taps.length") == len(notes(pg))
    pg.keyboard.up("a")
    pg.keyboard.down("Shift")
    pg.mouse.click(*at(pg, 0, 0))                                      # Shift: picked, not taken out
    pg.keyboard.up("Shift")
    assert picked(pg) == [0, 1] and (0, 0, 2) in notes(pg)


def test_a_notes_strength_is_set_beside_the_lane_or_scrolled(pg):  # noqa: F811
    lane(pg, (0, 0, 2), (4, 1, 2))
    vel = lambda: [n.get("v") for n in slot(pg)["taps"]]  # noqa: E731
    num = pg.locator('[data-v$=":scvel"]')
    assert num.is_visible() and num.inner_text().split() == ["Strength", "100", "%"]
    pg.mouse.move(*at(pg, 1, 4))
    for _ in range(3):
        pg.mouse.wheel(0, 100)
    pg.wait_for_function(f"{P}.taps[1].v===89")                        # 70 %
    assert vel() == [None, 89] and num.inner_text().split() == ["Strength", "mixed"]
    pg.keyboard.down("Shift")
    pg.mouse.click(*at(pg, 0, 0))
    pg.keyboard.up("Shift")
    assert num.inner_text().split() == ["Strength", "100", "%"]        # the picked one's
    pg.evaluate(f"CRATE.TR.set({ID},'scvel',50)")
    assert vel() == [64, 89]
    pg.keyboard.press("Escape")
    pg.locator(".sclane").focus()
    pg.keyboard.press("Escape")
    pg.evaluate(f"CRATE.TR.set({ID},'scvel',50)")                      # none picked: all
    assert vel() == [64, 64] and pg.evaluate("[...document.querySelectorAll('.scnt')].every(n=>n.style.getPropertyValue('--v')==='0.50')")
    pg.evaluate("CRATE.mxPlay(true)")
    pg.wait_for_function(f"{P}._sc&&Math.abs({P}._sc.amp-64/127)<1e-9")
    pg.evaluate("CRATE.mxPlay(false)")
    assert pg.evaluate(f"BLEND.ask({P},0,'C').body.schop.taps[0].v") == 64


def test_a_longer_lane_says_its_notes_over_and_a_shorter_one_keeps_the_rest_for_later(pg):  # noqa: F811
    lane(pg, (0, 0, 4), (28, 2, 4))
    pg.select_option("[data-sclen]", "4")
    assert notes(pg) == [(0, 0, 4), (28, 2, 4), (32, 0, 4), (60, 2, 4)] and slot(pg)["n"] == 4
    assert pg.locator(".sclr").first.locator("[data-sccell]").count() == 64
    pg.mouse.click(*at(pg, 7, 40, steps=64))
    assert (40, 7, 2) in notes(pg)
    pg.select_option("[data-sclen]", "2")
    assert "2 notes" in pg.inner_text("[data-scsub]") and len(drawn(pg)) == 2 and len(slot(pg)["taps"]) == 5
    assert pg.evaluate(f"BLEND.ask({P},0,'C').body.schop.n??null") is None
    pg.mouse.click(*at(pg, 5, 10))                                     # an edit leaves those waiting alone
    pg.select_option("[data-sclen]", "4")
    assert (10, 5, 2) in notes(pg) and (40, 7, 2) in notes(pg) and pg.evaluate(f"BLEND.ask({P},0,'C').body.schop.n") == 4
    pg.evaluate("CRATE.mxPlay(true)")
    pg.wait_for_function(f"{P}._sc&&{P}._sc.j===7", timeout=20000)     # the third bar plays
    pg.evaluate("CRATE.mxPlay(false)")
