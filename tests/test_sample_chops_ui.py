"""Sample Chops while it loads: the track says a song is being found, then shows the song and its waveform as each
arrives, whatever the other tracks are still waiting for; the die pressed meanwhile starts no second deal."""
import pytest

from test_ui import _mixer, browser, page, site  # noqa: F401  (the browser fixtures, shared)

pytestmark = pytest.mark.ui

ROW = "document.querySelector(`[data-mxrow=\"${CRATE.MX.order.at(-1)}\"]`)"
WAVE = f"!!{ROW}.querySelector('.scwv path')"


def _held(page, path):
    """Requests to path wait from here on. -> the list of them, each let go with continue_()"""
    held = []
    page.route(f"**/api/stems/{path}", lambda r: held.append(r))
    return held


def _wait_held(page, held, n=1):
    for _ in range(100):
        if len(held) >= n:
            return
        page.wait_for_timeout(50)
    pytest.fail(f"{len(held)} requests came, not {n}")


def test_sample_chops_shows_each_step_of_its_loading(site, page):
    _mixer(site, page)
    picks, mats = _held(page, "pick"), _held(page, "schop")
    page.click("#mxadd")
    page.click('#mxaddmodal [data-mxaddpick="schop"]')
    ours = lambda: [r for r in picks if r.request.post_data_json.get("n") == 16]
    for _ in range(100):
        if ours():
            break
        page.wait_for_timeout(50)
    page.wait_for_function(f"{ROW}.textContent.includes('finding a song')")
    page.click(f'[data-mxroll="{page.evaluate("CRATE.MX.order.at(-1)")}"]')      # (the die, before the first song has come)
    page.wait_for_timeout(300)
    assert len(ours()) == 1                                                       # (still the one deal)
    ours()[0].continue_()
    _wait_held(page, mats)
    page.wait_for_function(f"{ROW}.querySelector('.scwait')")                     # its song is named while its audio is made
    title = page.evaluate("CRATE.MX.slots[CRATE.MX.order.at(-1)].song.title")
    assert title and title in page.evaluate(f"{ROW}.textContent") and "loading its song" in page.evaluate(f"{ROW}.textContent")
    mats[0].continue_()
    page.wait_for_function(WAVE, timeout=30000)


def test_sample_chops_shows_its_song_while_another_track_still_loads(site, page):
    _mixer(site, page)
    page.click("#mxadd")
    page.click('#mxaddmodal [data-mxaddpick="schop"]')
    page.wait_for_function(f"{ROW}?.querySelector('[data-scbox]')&&{WAVE}", timeout=30000)
    renders = _held(page, "render")
    page.fill("#mxbpm", "104")                                                    # (a new tempo: every track is made again)
    page.dispatch_event("#mxbpm", "change")
    _wait_held(page, renders)
    page.wait_for_function(f"!{WAVE}")
    page.wait_for_function(WAVE, timeout=20000)                                   # the others are still held
    assert renders
    for r in renders:
        r.abort()
