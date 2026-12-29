"""Variations and Feel on Sample Chops' lane (static/mx-variations.js, its kind schop): the cards every instrument has, a note's loops and chance, and what plays."""
import pytest

from test_sample_chops_lane_ui import at, lane
from test_sample_chops_pitch_ui import ID, P, browser, pg, site, slot  # noqa: F401  (the page with Sample Chops, stopped)

pytestmark = pytest.mark.ui


def card(pg, *taps):  # noqa: F811
    lane(pg, *taps)
    pg.click(f'[data-tredit="{pg.evaluate(ID)}:vary"]')
    pg.wait_for_selector("#treditor .skvrail")


rule = lambda pg: [n.get("c") for n in slot(pg)["taps"]]  # noqa: E731
loops = lambda pg: pg.eval_on_selector_all(".skloops span", "l=>l.map(e=>e.className.trim())")  # noqa: E731


def test_the_card_sets_a_notes_loops_its_chance_and_the_fill(pg):  # noqa: F811
    card(pg, (0, 0, 4), (8, 2, 4), (16, 0, 4))
    said = pg.inner_text("#treditor")
    assert "All notes" in said and "Change chops" in said and "Density drift" in said and "Human touch" in said and pg.locator(".skfxrow").count() == 0
    pg.keyboard.down("Shift")
    pg.mouse.click(*at(pg, 2, 9))
    pg.keyboard.up("Shift")
    pg.wait_for_function("document.querySelector('.skvtgt').selectedOptions[0].textContent.startsWith('Chop 3')")   # (the picked note is all chop 3 plays)
    pg.select_option("[data-skvab]", "2:2")
    assert rule(pg) == [None, dict(ab=[2, 2]), None] and loops(pg) == ["", "on"]
    assert pg.inner_text(".scnt s") == "2/2"
    pg.select_option("[data-skvtgt]", "r:0")                           # both notes of the first chop
    pg.evaluate(f"CRATE.TR.set({ID},'skvw',50)")
    assert rule(pg) == [dict(w=.5), dict(ab=[2, 2]), dict(w=.5)]
    pg.select_option("[data-skvab]", "fill")                           # Fill comes with it
    assert slot(pg)["fill"] == 4 and rule(pg)[0] == dict(ab="fill", w=.5)
    pg.wait_for_timeout(700)
    pg.evaluate("CRATE.mxUndo(-1)")
    pg.wait_for_function(f"!{P}.fill")
    assert rule(pg)[0] == dict(w=.5)
    pg.mouse.move(*at(pg, 2, 9))
    pg.keyboard.down("Alt")
    for _ in range(4):
        pg.mouse.wheel(0, 100)
    pg.keyboard.up("Alt")
    pg.wait_for_function(f"{P}.taps[1].c.w===.6")


def test_a_note_off_its_loop_is_silent_and_the_chops_change_places(pg):  # noqa: F811
    card(pg, (0, 0, 4), (8, 2, 4, dict(d=5)), (16, 4, 4))
    heard = lambda k: pg.evaluate(f"k=>CRATE.scPass({P},k).map(n=>[n.t.s,n.j,n.d])", k)  # noqa: E731
    pg.evaluate(f"CRATE.skSetCond({ID},[8],{{ab:[1,2]}})")
    assert [len(heard(k)) for k in range(4)] == [3, 2, 3, 2]
    pg.evaluate(f"CRATE.TR.set({ID},'skvary',100)")
    each = [sorted(tuple(n[1:]) for n in heard(k)) for k in (0, 2, 4)]
    assert each == [[(0, 0), (2, 5), (4, 0)]] * 3 and len({str(heard(k)) for k in range(0, 24, 2)}) > 2   # (the same three, a chop's semitones with it)
    pg.evaluate(f"CRATE.TR.set({ID},'skvary',0);CRATE.TR.set({ID},'skdrift',50)")
    assert min(len(heard(k)) for k in range(0, 40, 2)) >= 1 and len({len(heard(k)) for k in range(0, 40, 2)}) > 1


def test_a_human_touch_is_one_press_and_one_step_back_and_is_heard(pg):  # noqa: F811
    card(pg, (0, 0, 2), (5, 2, 2), (10, 4, 2), (15, 1, 2))
    feel = lambda: {k: slot(pg).get(k) for k in ("shotTime", "shotDynamics", "gh")}  # noqa: E731
    assert feel() == dict(shotTime=None, shotDynamics=None, gh=1)      # (a new track follows the Master Groove as the others do)
    pg.wait_for_timeout(700)
    pg.click("[data-ostouch]")
    was = feel()
    assert was["shotTime"] and was["shotDynamics"] and slot(pg)["feelSeed"] > 1 and pg.is_disabled("[data-ostouch]")
    pg.evaluate("window.HITS=[];const s=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(t,...a){HITS.push(t);return s.call(this,t,...a)};CRATE.mxPlay(true)")
    pg.wait_for_function(f"HITS.length>12", timeout=15000)
    off = pg.evaluate(f"""()=>{{const p={P},sl=60/CRATE.MX.bpm/4,v=p._sc;return HITS.map(t=>(t-CRATE.MX.t0)/sl).map(x=>Math.abs(x-Math.round(x))*sl*1000).filter(x=>x>.05&&x<12.1).length}}""")
    assert off >= 3 and pg.evaluate(f"{P}._sc.amp!==1")                # (off the line by up to 12 ms, no two strengths alike)
    pg.evaluate("CRATE.mxPlay(false)")
    pg.evaluate("CRATE.mxUndo(-1)")
    pg.wait_for_function(f"!{P}.shotTime")
    assert feel() == dict(shotTime=None, shotDynamics=None, gh=1)
    pg.uncheck("[data-scgh]")
    assert "gh" not in slot(pg)


def test_a_track_from_before_does_not_follow_the_groove(pg):  # noqa: F811
    pg.evaluate(f"delete {P}.gh;CRATE.mxSave()")
    card(pg, (0, 0, 2))
    assert not pg.is_checked("[data-scgh]") and pg.evaluate(f"BLEND.ask({P},0,'C').body.schop.hitGroove??null") is None
