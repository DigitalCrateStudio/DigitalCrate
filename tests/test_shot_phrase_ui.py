"""Phrase controls on a real Mashup page with a synthetic sample."""
import pytest

from test_groove_ui import ctx, groove_site  # noqa: F401

pytestmark = pytest.mark.ui


def test_answer_and_pickup(ctx):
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
    before = page.evaluate("CRATE.mxSig()")
    track.select_option("4:4")
    assert page.evaluate("CRATE.mxState().slots.os.loopA") == 4
    assert page.evaluate("CRATE.mxSig()") != before
    page.click("#mxundo")
    page.wait_for_function("!CRATE.MX.slots.os.loopA")
    page.click("#mxredo")
    page.wait_for_function("CRATE.MX.slots.os.loopA===4")
    page.click('[data-tredit="os:vary"]')
    page.select_option('[data-oswhich="os"]', "14")
    rule = page.locator('[data-osrule="os"]')
    rule.select_option("1:2")
    assert "Silent steps 15" in page.inner_text(".osphrase")
    rule.select_option("4:4")
    assert page.locator(".osphrase .on").all_text_contents() == ["4"]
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
