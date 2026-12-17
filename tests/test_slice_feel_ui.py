"""Local Feel is a track setting on both slicer instruments."""
import pytest

from test_kind_roundtrip import rt_site, rt_browser, settle  # noqa: F401
from test_pattern_model import grid_page, gp  # noqa: F401

pytestmark = pytest.mark.ui


@pytest.mark.parametrize("kind", ["skip", "vchop"])
def test_feel_card_changes_the_saved_part_and_strip_signature(gp, kind):
    page, sid = gp["page"], gp["ids"][kind]
    page.evaluate("id=>CRATE.TR.select(id,'vary')", sid)
    before = page.evaluate("id=>BLEND.skipSig(CRATE.MX.slots[id])", sid)
    slider = page.locator(f'[data-osfeel="{sid}"][data-feelkey="shotTime"]')
    slider.press("End", timeout=5000)
    page.click(f'[data-osnewfeel="{sid}"]', timeout=5000)
    saved = page.evaluate("id=>JSON.parse(localStorage.dcStems).slots[id]", sid)
    assert saved["shotTime"] == 1 and saved["feelSeed"] == 2
    assert page.evaluate("id=>BLEND.skipSig(CRATE.MX.slots[id])", sid) != before
    assert page.evaluate("id=>CRATE.skVarOut(CRATE.MX.slots[id]).feelSeed", sid) == 2
    slider.press("Home")
    assert page.evaluate("id=>BLEND.skipSig(CRATE.MX.slots[id])", sid) == before
    assert "feelSeed" not in page.evaluate("id=>JSON.parse(localStorage.dcStems).slots[id]", sid)
