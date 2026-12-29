"""The note "May clash" at the top of Studio, in the page: when it is asked for, what it says, and that nothing of the mix changes by it."""
import json

import pytest

from test_ui import _mixer, browser, page, site  # noqa: F401  (the browser fixtures, shared)

pytestmark = pytest.mark.ui


def test_may_clash_comes_and_goes_with_what_is_heard(site, page):  # noqa: F811
    asked, says = [], {"pair": ["vocals", "bass"]}

    def clash(route):
        asked.append(json.loads(route.request.post_data)["state"])
        s = asked[-1]["slots"]
        on = all(x in s and not s[x].get("mute") for x in says["pair"])        # (asked while the tracks are still being dealt, too)
        route.fulfill(json=dict(score=0.2 if on else 0.8, pair=says["pair"] if on else None))
    page.route("**/api/stems/clash", clash)
    _mixer(site, page)
    page.wait_for_selector("#mxclash")
    assert page.inner_text("#mxclash") == "May clash" and "%" not in page.inner_text(".mxtop .mxfit")
    names = page.evaluate("['vocals','bass'].map(id=>`${CRATE.MX.num[id]} ${BLEND.tname(id,BLEND.called(id).name)}`)")
    tip = page.get_attribute("#mxclash", "title")
    assert all(n in tip for n in names) and "Your ear decides" in tip
    # pressed: which two, and what you can do; the same press again closes it
    page.click("#mxclash")
    said = page.inner_text("#helppop")
    assert page.is_visible("#helppop") and all(n in said for n in names) and "your ear decides" in said
    page.click("#mxclash")
    assert not page.is_visible("#helppop")
    # muted, one of the two is not heard: asked again, and gone; back with it
    sig = "JSON.stringify([CRATE.MX.slots.vocals.off||0,CRATE.MX.slots.bass.off||0,CRATE.MX.slots.vocals.track,CRATE.MX.slots.bass.track])"
    was = page.evaluate(sig)
    page.click('[data-mxmute="bass"]')
    page.wait_for_selector("#mxclash", state="detached")
    assert asked[-1]["slots"]["bass"]["mute"] is True and page.locator(".mxtop .mxfit").count() == 0
    page.click('[data-mxmute="bass"]')
    page.wait_for_selector("#mxclash")
    assert page.evaluate(sig) == was
    # drawn again with nothing changed in what is heard: not asked again
    n = len(asked)
    page.evaluate("CRATE.draw?CRATE.draw():document.querySelector('.mxlisthead [data-trview=\"song\"]').click()")
    page.wait_for_timeout(500)
    assert len(asked) == n
    # an answer that never comes says nothing
    page.unroute("**/api/stems/clash")
    page.route("**/api/stems/clash", lambda r: r.abort())
    page.click('[data-mxsolo="drums"]')
    page.wait_for_selector("#mxclash", state="detached")
