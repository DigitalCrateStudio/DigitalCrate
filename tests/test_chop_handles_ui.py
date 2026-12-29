"""Sample Chops' waveform with the Vocal Chopper's handles: the chosen chop dragged whole and its pitch line; Shift for a tenth, Esc to give a drag up, one step to undo.
(The other way round: test_chop_numbers_ui.py.)"""
import pytest

from test_sample_chops_pitch_ui import ID, P, browser, pg, site, slot  # noqa: F401  (the page with Sample Chops, stopped)

pytestmark = pytest.mark.ui
chop = lambda pg, j: pg.evaluate(f"(c=>[c.a,c.b,c.ls,c.le])(CRATE.scChops({P})[{j}])")  # noqa: E731
near = lambda a, b, by=0.004: all(abs(x - y) < by for x, y in zip(a, b))  # noqa: E731


def drag(pg, x, y, dx, dy=0, shift=False, let=True):  # noqa: F811
    pg.mouse.move(x, y)
    pg.mouse.down()
    if shift:
        pg.keyboard.down("Shift")
    pg.mouse.move(x + dx, y + dy, steps=8)
    if shift:
        pg.keyboard.up("Shift")
    if let:
        pg.mouse.up()


def body(pg, j):  # noqa: F811
    b = pg.locator(f'[data-sccp="{j}"]').bounding_box()
    return b["x"] + b["width"] * 0.6, b["y"] + b["height"] * 0.35


def test_the_chosen_chop_is_dragged_whole_and_the_others_move_the_view(pg):  # noqa: F811
    pg.evaluate(f"{P}.way='loop';CRATE.scView({ID},{P}).sel=3;CRATE.TR.select({ID})")
    pg.wait_for_timeout(200)
    w = pg.locator(".scwave").bounding_box()["width"]
    sec = pg.evaluate(f"CRATE.scView({ID},{P}).span") / w                # seconds a pixel
    was, next_ = chop(pg, 3), chop(pg, 4)
    saved = slot(pg)["braces"]
    pg.evaluate("window.PLAYED=0;const s=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(...a){PLAYED++;return s.apply(this,a)};0")
    drag(pg, *body(pg, 3), 20)
    now = chop(pg, 3)
    assert near(now, [x + 20 * sec for x in was], 1.5 * sec) and abs((now[1] - now[0]) - (was[1] - was[0])) < 2e-4 and abs((now[3] - now[2]) - (was[3] - was[2])) < 2e-4
    assert chop(pg, 4) == next_ and pg.evaluate("PLAYED") > 0            # (its neighbor stays; it is heard as it moves)
    pg.wait_for_timeout(700)
    drag(pg, *body(pg, 3), 40, shift=True)                              # Shift: a tenth
    assert near(chop(pg, 3), [x + 4 * sec for x in now], 1.5 * sec)
    pg.evaluate("CRATE.mxUndo(-1)")
    pg.wait_for_function(f"Math.abs(CRATE.scChops({P})[3].a-{now[0]})<1e-4")
    drag(pg, *body(pg, 3), 30, let=False)
    pg.keyboard.press("Escape")
    pg.mouse.up()
    assert near(chop(pg, 3), now, 1e-4)
    pg.evaluate("CRATE.mxUndo(-1)")                                     # and as it was before any of it, to the letter
    pg.wait_for_function(f"Math.abs(CRATE.scChops({P})[3].a-{was[0]})<1e-6")
    assert slot(pg)["braces"] == saved
    pg.click("[data-sczchop]")                                          # closer: another chop's body still moves the view, a click chooses it
    t0, br = pg.evaluate(f"CRATE.scView({ID},{P}).t0"), slot(pg)["braces"]
    b = pg.locator(".scwave").bounding_box()
    drag(pg, b["x"] + b["width"] - 6, b["y"] + 60, -120)
    assert pg.evaluate(f"CRATE.scView({ID},{P}).t0") > t0 and slot(pg)["braces"] == br and pg.evaluate(f"CRATE.scView({ID},{P}).sel") == 3


def test_a_chops_pitch_is_a_line_on_its_waveform(pg):  # noqa: F811
    pg.evaluate(f"CRATE.scView({ID},{P}).sel=0;CRATE.TR.select({ID})")
    pg.wait_for_timeout(200)
    b = pg.locator('[data-scpl="0"]').bounding_box()
    x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    drag(pg, x, y, 0, -30)                                             # six pixels a semitone
    assert slot(pg)["coff"]["chords"][0] == 5 and pg.inner_text('[data-scpl="0"]') == "+5" and pg.get_attribute(".scpst", "aria-valuenow") == "5"
    assert pg.evaluate(f"{P}._sc.j") == 0                               # (heard)
    pg.keyboard.press("Alt+ArrowDown")
    assert slot(pg)["coff"]["chords"][0] == 4
    pg.wait_for_timeout(500)
    b = pg.locator('[data-scpl="0"]').bounding_box()
    pg.mouse.dblclick(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)
    assert "coff" not in slot(pg)
