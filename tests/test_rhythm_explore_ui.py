"""Rhythm trials stay out of saved state until Keep."""
import pytest

from test_groove_ui import ctx, groove_site  # noqa: F401
from test_shot_phrase_ui import shot_page  # noqa: F401

pytestmark = pytest.mark.ui


def test_proposal_preview_isolated_keep_undo_redo(shot_page):
    page = shot_page
    original = page.evaluate("CRATE.mxSig()")
    page.click('[data-rhythm-open="os"]')
    page.wait_for_selector(".rhythmbar .add")
    step = int(page.locator(".rhythmbar .add").first.get_attribute("data-rhythm-pin"))
    page.click(f'[data-rhythm-pin="{step}"]')
    assert page.locator(f'[data-rhythm-pin="{step}"]').get_attribute("aria-pressed") == "true"
    assert not page.locator(f'.add[data-rhythm-pin="{step}"]').count()
    page.click(f'[data-rhythm-pin="{step}"]')
    page.click('[data-rhythm-action="b"]')
    page.wait_for_function("CRATE.MX.on")
    assert page.evaluate("CRATE.mxSig()") == original
    assert page.evaluate("JSON.parse(CRATE.mxSave()).slots.os.steps") == [0, 14]
    page.click('[data-rhythm-action="a"]')
    page.wait_for_function("document.querySelector('[data-rhythm-status]').textContent==='Playing A'")
    page.click('[data-rhythm-action="discard"]')
    assert not page.evaluate("CRATE.MX.on")
    assert page.evaluate("CRATE.mxSig()") == original
    page.click('[data-rhythm-open="os"]')
    page.click('[data-rhythm-action="keep"]')
    expected = sorted([0, 14, step])
    assert page.evaluate("JSON.parse(localStorage.dcStems).slots.os.steps") == expected
    page.click("#mxundo")
    page.wait_for_function("CRATE.MX.slots.os.steps.length===2")
    assert page.evaluate("CRATE.mxSig()") == original
    page.click("#mxredo")
    page.wait_for_function("CRATE.MX.slots.os.steps.length===3")
    assert page.evaluate("CRATE.MX.slots.os.steps") == expected


def test_simplify_amount_and_conflict(shot_page):
    page = shot_page
    page.click('[data-rhythm-open="os"]')
    page.select_option('[data-rhythm-option="intent"]', "simplify")
    assert page.locator(".rhythmbar .remove").get_attribute("data-rhythm-pin") == "14"
    slider = page.locator('[data-rhythm-option="amount"]')
    slider.press("Home")
    assert page.locator('[data-rhythm-action="keep"]').is_disabled()
    slider.press("End")
    assert page.locator(".rhythmbar .remove").get_attribute("data-rhythm-pin") == "14"
    page.click('[data-mxstep="os:7"]')
    assert not page.locator(".rhythmtrial").count()
    assert page.evaluate("CRATE.MX.slots.os.steps") == [0, 7, 14]


def test_explore_one_bar_previous_and_escape(shot_page):
    page = shot_page
    page.select_option('[data-mxlen="os"]', "2")
    page.click('[data-mxstep="os:16"]')
    page.click('[data-mxstep="os:22"]')
    before = page.evaluate("CRATE.mxSig()")
    page.click('[data-rhythm-open="os"]')
    page.select_option('[data-rhythm-option="bar"]', "1")
    additions = page.locator(".rhythmbar .add")
    first = additions.evaluate_all("xs=>xs.map(x=>+x.dataset.rhythmPin)")
    assert first and min(first) >= 16
    page.click('[data-rhythm-action="next"]')
    assert additions.evaluate_all("xs=>xs.map(x=>+x.dataset.rhythmPin)") != first
    page.click('[data-rhythm-action="previous"]')
    assert additions.evaluate_all("xs=>xs.map(x=>+x.dataset.rhythmPin)") == first
    page.locator('[data-rhythm-action="discard"]').press("Escape")
    assert not page.locator(".rhythmtrial").count()
    assert page.evaluate("CRATE.mxSig()") == before
