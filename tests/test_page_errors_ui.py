"""What the page does when something in it breaks (browser.py, serve.page_error), and when the backups have stopped.

    pytest --ui tests/test_page_errors_ui.py
"""
import json
import time

import pytest

from test_kind_roundtrip import rt_site, rt_browser, added, apply_js, chained, settle, RACK  # noqa: F401  (the fixtures)

pytestmark = pytest.mark.ui


@pytest.fixture
def page(rt_site, rt_browser):
    ctx = rt_browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.goto(rt_site["base"])
    page.wait_for_function("typeof toast==='function'&&!!window.CRATE")
    yield page
    ctx.close()


def _log(rt_site):
    f = rt_site["lib"] / "_data" / "page_errors.log"
    return f.read_text() if f.exists() else ""


def _wait(rt_site, text):
    for _ in range(50):
        if text in _log(rt_site):
            return _log(rt_site)
        time.sleep(0.1)
    raise AssertionError(f"{text!r} not logged: {_log(rt_site)[-500:]}")


def test_an_error_is_said_and_logged_once(rt_site, page):
    page.evaluate("()=>{for(let i=0;i<3;i++)setTimeout(function boomFn(){null.oops},0)}")
    got = _wait(rt_site, "oops")
    page.wait_for_timeout(300)
    assert _log(rt_site).count("oops") == got.count("oops") and got.count("  error  tab ") == 1
    assert "boomFn" in got                                                       # where it was
    assert "Something went wrong" in page.inner_text("#toast")


def test_a_failed_action_nobody_caught_is_logged(rt_site, page):
    page.evaluate("()=>{Promise.reject(new Error('the render fell over'))}")
    assert "  promise  tab " in _wait(rt_site, "the render fell over")


def test_harmless_ones_are_left_out(rt_site, page):
    before = _log(rt_site)
    page.evaluate("""()=>{Promise.reject(new DOMException('stopped waiting','AbortError'));Promise.reject(new TypeError('Failed to fetch'));
      window.dispatchEvent(new ErrorEvent('error',{message:'ResizeObserver loop completed with undelivered notifications.'}))}""")
    page.wait_for_timeout(500)
    assert _log(rt_site) == before and page.is_hidden("#toast")


def test_the_log_stays_small(tmp_path, monkeypatch):
    from digitalcrate import config as C, serve
    monkeypatch.setattr(C, "DATA_DIR", tmp_path)
    monkeypatch.setattr(serve, "PAGE_LOG_MAX", 5000)
    for i in range(200):
        assert serve.page_error(dict(kind="error", tab="M", msg=f"number {i}", stack="x" * 90))
    text = (tmp_path / "page_errors.log").read_text()
    assert len(text) < 5500 and "number 199" in text and "number 10\n" not in text
    monkeypatch.setattr(C, "DATA_DIR", tmp_path / "away")                        # the drive gone: no error of its own
    assert serve.page_error(dict(msg="x")) is False


def test_late_backups_are_said_once_a_day(rt_site, page):
    assert page.evaluate("fetch('api/backup').then(r=>r.json())")["late"] is False   # (this library is a test's)
    when = time.time() - 5 * 86400 - 60
    page.route("**/api/backup", lambda r: r.fulfill(content_type="application/json", body=json.dumps(dict(late=True, when=when, error=None))))
    page.evaluate("backupCheck()")
    assert "5 days ago" in page.inner_text("#toast")
    page.evaluate("document.getElementById('toast').hidden=true")
    page.evaluate("backupCheck()")
    assert page.is_hidden("#toast")


def test_play_lines_follow_rows_drawn_again_and_look_little_up(rt_site, page):
    """The play lines' elements are kept between frames (studio.js: fq), and never past a redraw."""
    page.click("#tabM")
    page.wait_for_selector("#mxadd")
    page.evaluate("CRATE.MX.key='C';CRATE.MX.bpm=120")
    did = added(page, "drums"); rid = added(page, "rack")
    apply_js(page, rid, chained(RACK))                                            # (a kit: a rack without pads has no line)
    assert page.evaluate("id=>CRATE.MX.slots[id].pads.length", rid)
    page.evaluate("CRATE.MX.on||CRATE.mxPlay(true)")
    page.wait_for_function("CRATE.MX.on")
    left = f"document.querySelector('[data-mxwave=\"{did}\"] i')?.style.left"
    moves = lambda js: page.wait_for_function(f"(()=>{{const v={js};if(window._was==null){{window._was=v;return false}}return v&&v!==window._was}})()", timeout=5000)
    moves(left)
    for _ in range(3):                                                           # each redraw makes new rows: theirs move, at once
        page.evaluate("()=>{window._was=null;window._row=document.querySelector('[data-mxrow]')}")
        page.click(f'[data-mxmute="{did}"]')
        page.wait_for_function("window._row!==document.querySelector('[data-mxrow]')")
        moves(left)
        page.evaluate("window._was=null")
        moves(f"document.querySelector('[data-rkph=\"{rid}\"]')?.style.getPropertyValue('--x')")
    n = page.evaluate("""async()=>{const D=Document.prototype,q=D.querySelectorAll;let n=0;D.querySelectorAll=function(s){n++;return q.call(this,s)};
      let f=0;await new Promise(d=>{const k=()=>{++f<40?requestAnimationFrame(k):d()};requestAnimationFrame(k)});D.querySelectorAll=q;return n/f}""")
    assert n < 1, n                                                              # (was several a frame)
