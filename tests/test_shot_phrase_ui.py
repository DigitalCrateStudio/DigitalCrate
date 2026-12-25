"""Phrase controls on a real Mashup page with a synthetic sample."""
import pytest

from test_groove_ui import ctx, groove_site  # noqa: F401

pytestmark = pytest.mark.ui
LOOPS = '#treditor [data-dev="loops"]'
PLAYED = LOOPS + " .skloops .on"


def typed(page, key, value):
    """A drag number's value typed as a hand does: a click, the number, Enter."""
    page.click(f'[data-v="os:{key}"] output')
    box = page.locator(f'[data-v="os:{key}"] input')
    box.fill(str(value))
    box.press("Enter")


@pytest.fixture
def shot_page(ctx):
    page, _, _ = ctx
    page.set_default_timeout(5000)
    page.evaluate("""() => {
      const os={stem:'oneshot',sample:'stem:1:drums:0:1:1:0:0:0',n:1,every:1,steps:[0,14],trim:[0,.02],db:0};
      localStorage.setItem('dcStems',JSON.stringify({v:5,bpm:120,order:['os'],roles:{os:'oneshot'},slots:{os}}));
    }""")
    page.reload()
    page.click("#tabM")
    track = page.locator('[data-mxevery="os"]')
    track.wait_for()
    return page


def test_answer_and_pickup(shot_page):
    page = shot_page
    track = page.locator('[data-mxevery="os"]')
    before = page.evaluate("CRATE.mxSig()")
    track.select_option("4:4")
    assert page.evaluate("CRATE.mxState().slots.os.loopA") == 4
    assert page.evaluate("CRATE.mxSig()") != before
    page.click("#mxundo")
    page.wait_for_function("!CRATE.MX.slots.os.loopA")
    page.click("#mxredo")
    page.wait_for_function("CRATE.MX.slots.os.loopA===4")
    page.click('[data-tredit="os:vary"]')
    page.select_option('[data-skvtgt="os"]', "14")
    rule = page.locator('[data-skvab="os"]')
    rule.select_option("1:2")
    assert "Silent steps 15" in page.inner_text(LOOPS)
    rule.select_option("4:4")
    assert page.locator(PLAYED).all_text_contents() == ["4"]
    page.click("#sncap")
    page.wait_for_function("CRATE.MX.snaps[0]?.slots.os.loopA===4")
    track.select_option("1")
    page.wait_for_function("JSON.parse(localStorage.dcStems).slots.os.shotCond?.[14]?.ab[0]===4")
    page.reload()
    page.click("#tabM")
    track.wait_for()
    saved = page.evaluate("CRATE.mxState().slots.os")
    assert "loopA" not in saved
    assert saved["shotCond"] == [None]*14 + [{"ab": [4, 4]}, None]
    assert page.evaluate("""() => {
      const p=CRATE.mxState().slots.os, pat=CRATE.PAT.of(p);
      pat.hits.find(h=>h.s===14).s=13;
      CRATE.PAT.set(p,pat);
      return p.shotCond.slice(13,15);
    }""") == [{"ab": [4, 4]}, None]
    page.click('[data-mxstep="os:14"]')
    assert "shotCond" not in page.evaluate("CRATE.mxState().slots.os")
    page.click('[data-sn="0"]')
    page.wait_for_function("CRATE.MX.slots.os.loopA===4")
    assert page.evaluate("CRATE.mxState().slots.os.shotCond") == saved["shotCond"]


def test_fill_and_repeatable_draw(shot_page):
    page = shot_page
    page.click('[data-tredit="os:vary"]')
    which = page.locator('[data-skvtgt="os"]')
    rule = page.locator('[data-skvab="os"]')
    draw = page.locator('[data-skvdie="os"]')
    assert draw.is_disabled()                       # (nothing is left to chance yet)
    preview = page.locator(PLAYED)
    which.select_option("14")
    rule.select_option("fill")
    assert preview.all_text_contents() == ["4"]
    page.locator('[data-v="os:skfill"]').press("ArrowDown")          # every 4 loops -> every 2
    assert "every 2 loops" in page.inner_text('[data-v="os:skfill"]')
    assert preview.all_text_contents() == ["2"]
    which.select_option("0")
    rule.select_option("nofill")
    assert preview.all_text_contents() == ["1"]
    typed(page, "skvw", 50)
    assert preview.all_text_contents() == ["1", "3", "5", "7"]
    draw.click()
    assert preview.all_text_contents() == ["3", "7"]
    saved = page.evaluate("CRATE.mxState().slots.os")
    assert saved["shotSeed"] == 2 and saved["shotFill"] == 2
    assert saved["shotCond"][0] == {"ab": "nofill", "w": .5}
    page.click("#mxundo")
    page.wait_for_function("!CRATE.MX.slots.os.shotSeed")
    page.click("#mxredo")
    page.wait_for_function("JSON.parse(localStorage.dcStems).slots.os.shotSeed===2")
    page.reload()
    page.click("#tabM")
    page.click('[data-tredit="os:vary"]')
    which.select_option("0")
    assert preview.all_text_contents() == ["3", "7"]
    typed(page, "skvw", 0)
    assert "Silent steps 1 " in page.inner_text(LOOPS)
    assert page.evaluate("CRATE.mxState().slots.os.shotCond[0].w") == 0
    which.select_option("all")
    rule.select_option("every")
    typed(page, "skvw", 100)
    assert not {"shotFill", "shotCond", "shotSeed"}.intersection(page.evaluate("CRATE.mxState().slots.os"))


def test_wheel_strength_survives_reload_and_accent(shot_page):
    page = shot_page
    page.evaluate("CRATE.MX.slots.os.rseed=11")
    page.locator('[data-mxstep="os:14"]').dispatch_event("wheel", {"deltaY": 100})
    page.wait_for_function("JSON.parse(localStorage.dcStems).slots.os.handVel?.[14]===.9")
    page.reload()
    page.click("#tabM")
    page.wait_for_selector('[data-mxstep="os:14"]')
    page.evaluate("CRATE.TR.set('os','osacc',100)")
    saved = page.evaluate("JSON.parse(localStorage.dcStems).slots.os")
    assert saved["handVel"] == saved["vel"] == {"14": .9}
    page.click('[data-mxstep="os:14"]')
    assert "handVel" not in page.evaluate("JSON.parse(localStorage.dcStems).slots.os")


def test_local_feel_persists_without_changing_hits_or_chance(shot_page):
    page = shot_page
    page.click('[data-tredit="os:vary"]')
    original = page.evaluate("BLEND.partSig(CRATE.MX.slots.os)")
    new_feel = page.locator('[data-osnewfeel="os"]')
    assert new_feel.is_disabled()
    controls = ["shotSwing", "shotTime", "shotDynamics"]
    for field in controls:
        page.locator(f'[data-feelkey="{field}"]').press("End")
    assert page.evaluate("BLEND.partSig(CRATE.MX.slots.os)") != original
    new_feel.click()
    saved = page.evaluate("JSON.parse(localStorage.dcStems).slots.os")
    assert [saved[k] for k in controls] == [.4, 1, 1]
    assert saved["feelSeed"] == 2 and "shotSeed" not in saved
    assert saved["steps"] == [0, 14] and "vel" not in saved
    page.click("#mxundo")
    page.wait_for_function("!CRATE.MX.slots.os.feelSeed")
    page.click("#mxredo")
    page.wait_for_function("JSON.parse(localStorage.dcStems).slots.os.feelSeed===2")
    page.click("#sncap")
    page.wait_for_function("CRATE.MX.snaps[0]?.slots.os.feelSeed===2")
    page.reload()
    page.click("#tabM")
    page.click('[data-tredit="os:vary"]')
    for field, value in zip(controls, ["40", "100", "100"]):
        slider = page.locator(f'[data-feelkey="{field}"]')
        assert slider.input_value() == value
        slider.press("Home")
    assert new_feel.is_disabled()
    assert page.evaluate("BLEND.partSig(CRATE.MX.slots.os)") == original
    assert not set(controls + ["feelSeed"]).intersection(page.evaluate("JSON.parse(localStorage.dcStems).slots.os"))
    assert not page.evaluate("BLEND.sameAudio(CRATE.MX.slots.os,CRATE.MX.snaps[0].slots.os)")
