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
    page.wait_for_function("CRATE.MX.slots[CRATE.MX.order.at(-1)]._sm?.bpm===104", timeout=20000)   # the others are still held
    assert page.evaluate(WAVE)                                                    # (its waveform never went: the same bars, at another tempo)
    assert renders
    for r in renders:
        r.abort()


def test_a_songs_tempo_is_dragged_while_it_plays_and_its_chops_stay_where_they_are(site, page):
    """The drag stretches all sixteen bars: the waveform and its chops do not move, a chop held down goes on sounding,
    and a double-click brings the mix's tempo back."""
    _mixer(site, page)
    page.click("#mxadd")
    page.click('#mxaddmodal [data-mxaddpick="schop"]')
    page.wait_for_function(f"{ROW}?.querySelector('[data-scbox]')&&{WAVE}", timeout=30000)
    mix = page.evaluate("CRATE.MX.bpm")
    slot = "CRATE.MX.slots[CRATE.MX.order.at(-1)]"
    tabs = f"[...{ROW}.querySelectorAll('.sccp')].flatMap(e=>[e.style.left,e.style.width].map(x=>Math.round(parseFloat(x)*50)))"
    num = lambda: page.evaluate(f"{ROW}.querySelector('[data-scbpm] output').textContent")
    assert float(num()) == mix and not page.evaluate(f"{slot}.sbpm")
    page.evaluate(f"{slot}.way='loop'")
    was, song = page.evaluate(tabs), page.evaluate(f"{slot}._sm.dur")
    page.evaluate(f"{ROW}.querySelector('[data-scpad]').dispatchEvent(new PointerEvent('pointerdown',{{bubbles:true,button:0}}))")
    page.wait_for_function(f"!!{slot}._sc")
    box = page.locator("[data-scbpm] .trnum").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    for k in range(1, 40):                                                        # sideways: the number goes along at once
        page.mouse.move(x - k, y)
        if float(num()) <= round(mix - 10):
            break
    assert float(num()) == round(mix - 10)
    page.wait_for_function(f"{slot}._sm.bpm==={round(mix - 10)}", timeout=20000)  # the song follows while the button is still down
    assert abs(page.evaluate(f"{slot}._sm.dur") / song - mix / round(mix - 10)) < 0.001
    assert page.evaluate(tabs) == was
    v = page.evaluate(f"(()=>{{const v={slot}._sc;return [v.bpm,v.off,v.d0>0]}})()")
    assert v == [round(mix - 10), None, True]                                     # (the held chop went on, at the new tempo)
    page.mouse.up()
    assert page.evaluate("JSON.parse(localStorage.getItem('dcStems')).slots[CRATE.MX.order.at(-1)].sbpm") == round(mix - 10)
    page.dblclick("[data-scbpm] .trnum")
    page.wait_for_function(f"{slot}._sm.bpm==={mix}", timeout=20000)
    assert float(num()) == mix and page.evaluate(f"{slot}.sbpm") is None and page.evaluate(tabs) == was


def _added(site, page):
    _mixer(site, page)
    page.click("#mxadd")
    page.click('#mxaddmodal [data-mxaddpick="schop"]')
    page.wait_for_function(f"{ROW}?.querySelector('[data-scbox]')&&{WAVE}", timeout=30000)
    page.evaluate("CRATE.MX.on&&CRATE.mxPlay(false)")
    page.wait_for_timeout(300)
    return "CRATE.MX.slots[CRATE.MX.order.at(-1)]"


def _middle(page, sel):
    b = page.locator(sel).bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2


def test_a_new_one_is_the_chosen_track_and_its_keys_play_it(site, page):
    _mixer(site, page)
    page.click('[data-mxrow="drums"] .mxname, [data-mxrow="drums"] .trname')      # (another track is the chosen one)
    page.click("#mxadd")
    page.click('#mxaddmodal [data-mxaddpick="schop"]')
    page.wait_for_function(f"{ROW}?.classList.contains('selected')&&{WAVE}", timeout=30000)
    page.keyboard.down("w")
    page.wait_for_function("!!CRATE.MX.slots[CRATE.MX.order.at(-1)]._sc")
    page.keyboard.up("w")


def test_its_shape_is_sliders(site, page):
    slot = _added(site, page)
    for k, name in (("sca", "a"), ("scd", "d"), ("scs", "s"), ("scr", "r")):
        el = f'.scpar [data-v$=":{k}"]'
        b = page.locator(el).bounding_box()
        assert b["width"] >= 96
        page.mouse.move(b["x"] + b["width"] * .5, b["y"] + b["height"] / 2)       # pressed anywhere, the fill comes to the pointer
        page.mouse.down()
        page.mouse.move(b["x"] + b["width"] * .25, b["y"] + b["height"] / 2)
        page.mouse.up()
        fill = page.evaluate(f"parseFloat(document.querySelector('{el}').style.getPropertyValue('--e'))")
        assert abs(fill - 25) < 4                                                 # and stays under it (a list of times: to the nearest)
    assert page.evaluate(f"{slot}.adsr.s") == 25
    page.click('.scpar [data-v$=":scd"] output')
    page.fill('.scpar [data-v$=":scd"] input', "333")
    page.keyboard.press("Enter")
    assert page.evaluate(f"{slot}.adsr.d") == 333                                 # (any time can be typed)
    page.keyboard.press("Escape")
    page.dblclick('.scpar [data-v$=":scd"] output')
    assert page.evaluate(f"{slot}.adsr.d") == 300
    assert page.evaluate("JSON.parse(localStorage.getItem('dcStems')).slots[CRATE.MX.order.at(-1)].adsr.s") == 25


def test_start_is_dragged_sideways_typed_stepped_and_put_back(site, page):
    slot = _added(site, page)
    page.click('[data-scpad="3"]')
    start = lambda: float(page.inner_text('[data-scnum="a"] output').split()[0])
    was = start()
    x, y = _middle(page, '[data-scnum="a"]')
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 25, y, steps=5)
    assert start() == pytest.approx(was + .025, abs=.0003)
    page.mouse.move(x + 25, y + 40, steps=4)                                      # (up and down is nothing)
    assert start() == pytest.approx(was + .025, abs=.0003)
    page.mouse.up()
    page.keyboard.press("ArrowDown")                                              # (it has the focus)
    assert start() == pytest.approx(was + .024, abs=.0003)
    page.wait_for_timeout(500)
    page.click('[data-scnum="a"]')
    page.fill('[data-scnum="a"] input', f"{was + .05:.4f}")
    page.keyboard.press("Enter")
    assert start() == pytest.approx(was + .05, abs=.0003)
    page.dblclick('[data-scnum="a"]')
    page.wait_for_timeout(400)
    assert start() == was and page.locator('[data-scnum="a"] input').count() == 0


def test_a_drag_taken_away_or_escaped_puts_the_value_back(site, page):
    slot = _added(site, page)
    page.click('[data-scpad="3"]')
    kept = lambda: page.evaluate(f"JSON.stringify([{slot}.braces.chords.map((b,j)=>[j,b]).filter(([j,b])=>b.a||b.b!=null||b.ls!=null||b.le!=null),{slot}.adsr])")
    x, y = _middle(page, '[data-scnum="a"]')
    text = lambda: page.inner_text('[data-scnum="a"] output')
    was, before = kept(), text()
    for stop in ("window.dispatchEvent(new PointerEvent('pointercancel',{bubbles:true,pointerId:1}))", None):
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 30, y, steps=5)
        assert text() != before
        page.evaluate(stop) if stop else page.keyboard.press("Escape")
        assert (kept(), text()) == (was, before)
        page.mouse.move(x + 60, y, steps=5)                                       # (no longer followed)
        assert (kept(), text()) == (was, before)
        page.mouse.up()
        page.wait_for_timeout(400)
    page.evaluate(f"{slot}.way='loop'")
    page.locator('.scpad[data-scpad="5"]').dispatch_event("pointerdown", {"button": 0})  # a chop held on its pad is let go too
    page.wait_for_function(f"!!{slot}._sc")
    page.evaluate("window.dispatchEvent(new PointerEvent('pointercancel',{bubbles:true}))")
    page.wait_for_function(f"!{slot}._sc||{slot}._sc.off!=null", timeout=3000)


def test_its_clock_and_its_frames_run_only_while_it_plays(site, page):
    """No timer and no frame of its own without such a track, nor once the mix has stopped; its tempos' files are let go."""
    page.add_init_script("""(()=>{const S=window.setInterval,C=window.clearInterval,R=window.requestAnimationFrame;window.CLOCKS=new Set();window.FRAMES=0;
      window.setInterval=(f,ms,...a)=>{const t=S(f,ms,...a);if(f.name==='scTick')CLOCKS.add(t);return t};window.clearInterval=t=>{CLOCKS.delete(t);C(t)};
      window.requestAnimationFrame=f=>{if(f.name==='scFrame')FRAMES++;return R(f)}})()""")
    page.reload()
    page.wait_for_function("window.CRATE&&CRATE.MX")
    _mixer(site, page)
    page.wait_for_timeout(300)
    assert page.evaluate("[CRATE.MX.on,CLOCKS.size,FRAMES]") == [True, 0, 0]
    page.click("#mxadd")
    page.click('#mxaddmodal [data-mxaddpick="schop"]')
    page.wait_for_function(f"{ROW}?.querySelector('[data-scbox]')&&{WAVE}", timeout=30000)
    slot = "CRATE.MX.slots[CRATE.MX.order.at(-1)]"
    page.evaluate(f"{slot}.taps=[{{s:0,j:0,len:4}},{{s:16,j:3,len:4}}]")
    page.wait_for_function(f"CLOCKS.size===1&&!!{slot}._sc", timeout=15000)       # it plays its lane
    n = page.evaluate("FRAMES")
    page.wait_for_function(f"FRAMES>{n + 5}")
    page.evaluate("CRATE.mxPlay(false)")
    page.wait_for_timeout(1000)
    n = page.evaluate("FRAMES")
    page.wait_for_timeout(500)
    assert page.evaluate("CLOCKS.size") == 0 and page.evaluate("FRAMES") - n <= 1
    page.evaluate(f"{ROW}.querySelector('[data-scpad]').dispatchEvent(new PointerEvent('pointerdown',{{bubbles:true,button:0}}))")
    page.wait_for_function(f"!!{ROW}.querySelector('[data-scpad].on')")             # a chop played by hand is still lit, and goes out
    page.evaluate("window.dispatchEvent(new PointerEvent('pointerup',{bubbles:true}))")
    page.wait_for_function(f"!{ROW}.querySelector('[data-scpad].on')")
