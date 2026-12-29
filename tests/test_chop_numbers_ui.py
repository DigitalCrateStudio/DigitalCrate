"""A Vocal Chopper chop's Start and End as numbers to type and nudge, as Sample Chops has them; Shift for a tenth, Esc to give a drag up, one step to undo."""
import json

import pytest

import test_vocal_chopper as VC
from test_vocal_chopper import vc_site, vpage  # noqa: F401  (the page)

pytestmark = pytest.mark.ui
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


def test_a_vocal_choppers_start_and_end_are_numbers(vpage):  # noqa: F811
    page, vp = vpage, VC.P
    sid = VC._chopper(page, bars=4)
    page.evaluate("CRATE.MX.on&&CRATE.mxPlay(false)")
    page.wait_for_function("!CRATE.MX.on")
    num = lambda k: page.locator(f'[data-vcnum="{sid}:{k}"]')  # noqa: E731
    at = lambda: page.evaluate(f"(p=>p.chops[1].map(x=>x*p._vm.dur))({vp})")  # noqa: E731
    assert not num("l").is_visible()                                   # none selected: no numbers, their place kept
    page.click(f'[data-vcsec="{sid}:1"]')
    page.wait_for_function(f"document.querySelector('[data-vcnum=\"{sid}:l\"] output').textContent!==''")
    a, b = at()
    all0, seq = page.evaluate(f"JSON.stringify({vp}.chops)"), page.evaluate(f"{vp}.seq")
    assert abs(float(num("l").inner_text().split()[1]) - a) < 1e-4 and abs(float(num("r").inner_text().split()[1]) - b) < 1e-4
    num("l").focus()
    page.keyboard.press("ArrowUp")                                     # a millisecond, and with Shift a tenth
    assert abs(at()[0] - a - 0.001) < 2e-5 and abs(at()[1] - b) < 2e-5
    page.keyboard.press("Shift+ArrowDown")
    assert abs(at()[0] - a - 0.0009) < 2e-5
    page.wait_for_timeout(700)
    q = num("r").bounding_box()
    drag(page, q["x"] + 10, q["y"] + 8, -50)                           # a millisecond a pixel
    assert abs(at()[1] - b + 0.050) < 2e-3 and page.evaluate(f"{vp}.seq") == seq
    page.evaluate("CRATE.mxUndo(-1)")                                  # one step
    page.wait_for_function(f"Math.abs({vp}.chops[1][1]*{vp}._vm.dur-{b})<2e-5")
    page.wait_for_function(f"Math.abs(+document.querySelector('[data-vcnum=\"{sid}:r\"] output').textContent-{b})<1e-3")
    page.wait_for_timeout(300)
    num("r").click()
    page.keyboard.type(f"{b - 0.02:.4f}")
    page.keyboard.press("Enter")
    page.wait_for_function(f"Math.abs({vp}.chops[1][1]*{vp}._vm.dur-{b - 0.02})<1e-4")
    s = page.locator(f'[data-vcsec="{sid}:1"]').bounding_box()         # Esc gives a drag on the waveform up
    was = at()
    drag(page, s["x"] + s["width"] / 2, s["y"] + 30, 30, let=False)
    page.keyboard.press("Escape")
    page.mouse.up()
    assert near(at(), was, 1e-5)
    assert [c for i, c in enumerate(page.evaluate(f"{vp}.chops")) if i != 1] == [c for i, c in enumerate(json.loads(all0)) if i != 1]   # (the others: the numbers they were)
