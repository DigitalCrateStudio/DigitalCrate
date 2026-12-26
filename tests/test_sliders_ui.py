"""The Mashup's sliders (static/mx-slider.js): under the hand, heard as they move (static/mx-live.js, static/mx-rooms.js), kept as one step. On a
real page against a real server with one synthetic song. Nothing is heard: the browser is muted."""
import json

import pytest

from test_mashup_beat1_ui import mixed, opened, part, ready, site  # noqa: F401

pytestmark = pytest.mark.ui
SHOT = dict(stem="oneshot", sample="hit.wav", dur=.5, n=1, every=1, steps=[0, 8], db=0)
UNDO = "document.querySelector('#mxundo').disabled"


@pytest.fixture
def fx(opened):
    """The effects of a track, open: fx('other') -> page."""
    def go(slot, query="?shell=1", tracks=None, **more):
        slots = tracks or {slot: part(slot, 4, **more)}
        page = opened(mixed(slots, roles={k: v["stem"] for k, v in slots.items()}), query=query)
        page.wait_for_function("CRATE.MX.order.every(i=>{const p=CRATE.MX.slots[i];return p.buf&&!p._loading})")
        page.click(f'[data-tredit="{slot}:fx"]')
        page.wait_for_selector(".trdock")
        page.wait_for_timeout(700)
        return page
    return go


def box(page, key):
    el = page.locator(f'[data-v="{key}"]').first
    el.scroll_into_view_if_needed()
    b = el.bounding_box()
    return b["x"], b["y"] + b["height"] / 2, b["width"]


def edge(page, key):
    """Where the fill ends, on the screen: of the slider, or of the one a number opened."""
    return page.evaluate("""k=>{const o=document.querySelector('.trpull'),e=o||document.querySelector(`[data-v="${k}"]`),r=e.getBoundingClientRect();return r.left+parseFloat(e.style.getPropertyValue('--e'))/100*r.width}""", key)


def value(page, key):
    return page.evaluate("k=>{const [i,f]=k.split(':');return CRATE.TR.P[f].get(CRATE.MX.slots[i],i)}", key)


def saved(page):
    return page.evaluate("[localStorage.dcStems," + UNDO + "]")


class held_back:
    """The server's renders, held back until go()."""
    def __init__(self, page):
        self.held, self.open, self.asked = [], False, []
        page.route("**/api/stems/render", lambda r: (self.asked.append(r.request.post_data_json), r.continue_() if self.open else self.held.append(r)))

    def go(self):
        self.open = True
        while self.held:
            self.held.pop().continue_()


def still(page):
    page.wait_for_function("CRATE.MX.order.every(i=>!CRATE.MX.slots[i]._loading)")


@pytest.mark.parametrize("key", ["other:rev", "other:brhall", "other:wamt", "other:tenv", "other:eq8Q", "other:dt"])
def test_the_fill_is_under_the_pointer(fx, key):
    page = fx("other")
    if key.endswith("eq8Q"):
        page.click('[data-eqband="other:2"]')
    x, y, w = box(page, key)
    assert w >= 112
    page.mouse.move(x + w * .3, y)
    page.mouse.down()
    assert edge(page, key) == pytest.approx(x + w * .3, abs=1.5)       # pressed anywhere: it comes to the hand
    for f in (.31, .9, .2, .55):                                       # and stays there however far it goes at once
        page.mouse.move(x + w * f, y + 40 * f)                          # (up and down is nothing)
        assert edge(page, key) == pytest.approx(x + w * f, abs=1.5)
    was = value(page, key)
    page.mouse.move(x + w * .55, y - 90, steps=5)
    page.wait_for_timeout(60)
    assert value(page, key) == was
    for past, end in ((x + w + 300, "max"), (x - 300, "min")):
        page.mouse.move(past, y)
        page.wait_for_function("([k,e])=>{const [i,f]=k.split(':'),s=CRATE.TR.P[f];return s.get(CRATE.MX.slots[i],i)===s[e]}", arg=[key, end])
    page.mouse.move(x + w * .5, y)
    assert edge(page, key) == pytest.approx(x + w * .5, abs=1.5)
    page.mouse.up()


def test_shift_is_five_times_finer(fx):
    page = fx("other")
    x, y, w = box(page, "other:rev")
    page.mouse.move(x + w * .2, y)
    page.mouse.down()
    page.keyboard.down("Shift")
    page.mouse.move(x + w * .7, y, steps=10)
    page.keyboard.up("Shift")
    page.mouse.up()
    assert value(page, "other:rev") == pytest.approx(30, abs=1.5)


@pytest.mark.parametrize("key,by,want", [("other:st", 30, 5), ("other:ct", -60, -37)])
def test_a_number_in_the_header_opens_a_slider_under_the_hand(fx, key, by, want):
    page = fx("other")
    x, y, w = box(page, key)
    assert w < 80
    page.mouse.move(x + w / 2, y)
    page.mouse.down()
    assert not page.locator(".trpull").count()
    for d in (.4, 1, .7, 1):
        page.mouse.move(x + w / 2 + by * d, y)
        assert edge(page, key) == pytest.approx(x + w / 2 + by * d, abs=1.5)
    page.mouse.up()
    assert not page.locator(".trpull").count() and not page.locator(".trshield").count()
    assert value(page, key) == pytest.approx(want, abs=1)


@pytest.mark.parametrize("key", ["other:rev", "other:st", "other:tenv", "other:rvdecay", "other:brhall", "other:eq8Hz", "os:osdens", "os:st"])
def test_a_drag_is_one_step_and_esc_puts_it_back(fx, key):
    page = fx("other", tracks={"other": part("other", 4), "os": dict(SHOT, rseed=7)})
    if key == "os:st":
        page.click('[data-tredit="os:fx"]')
    page.click("#mxplay")
    was, before, start = page.evaluate("CRATE.mxSave()"), saved(page), value(page, key)
    x, y, w = box(page, key)
    def drag(end):
        page.mouse.move(x + w * .5, y)
        page.mouse.down()
        page.mouse.move(x + w * .5 + 25, y, steps=4)
        page.wait_for_timeout(750)                                     # (a pause: a step would end here)
        page.mouse.move(x + w * .5 + 40, y, steps=4)
        page.wait_for_timeout(300)
        assert saved(page) == before and page.evaluate("CRATE.mxSave()") is None      # nothing is kept while it lasts
        page.keyboard.press("Escape") if end == "esc" else None
        page.mouse.up()
    drag("esc")
    assert value(page, key) == start and page.evaluate("CRATE.MX.on")
    page.wait_for_timeout(300)
    assert json.loads(page.evaluate("CRATE.mxSave()")) == json.loads(was)
    drag("drop")
    assert value(page, key) != start
    still(page)
    page.wait_for_timeout(700)
    end = value(page, key)
    page.click("#mxundo")
    page.wait_for_function("([k,v])=>{const [i,f]=k.split(':');return CRATE.TR.P[f].get(CRATE.MX.slots[i],i)===v}", arg=[key, start])
    page.wait_for_function("document.querySelector('#toast').innerText.startsWith('undone')")
    page.click("#mxredo")
    page.wait_for_function("([k,v])=>{const [i,f]=k.split(':');return CRATE.TR.P[f].get(CRATE.MX.slots[i],i)===v}", arg=[key, end])


def test_the_number_is_typed_and_a_double_click_resets(fx):
    page = fx("other")
    out = '[data-v="other:rev"] output'
    page.click(out)
    page.wait_for_selector('[data-v="other:rev"] input.trtype')
    page.keyboard.type("42")
    page.keyboard.press("Enter")
    assert value(page, "other:rev") == 42
    x, y, w = box(page, "other:rev")
    page.mouse.click(x + w * .1, y)                                    # a click on the slider sets it there
    assert value(page, "other:rev") == pytest.approx(10, abs=1)
    page.wait_for_timeout(700)
    page.mouse.dblclick(x + w * .3, y)
    assert value(page, "other:rev") == 0 and not page.locator("input.trtype").count()
    page.wait_for_timeout(500)
    assert not page.locator("input.trtype").count()
    page.click("#mxundo")
    page.wait_for_function("CRATE.TR.P.rev.get(CRATE.MX.slots.other)===10")      # (the click of a double-click is part of it)
    page.focus('[data-v="other:rev"]')
    for k, v in (("ArrowUp", 11), ("ArrowRight", 12), ("ArrowLeft", 11), ("ArrowDown", 10)):
        page.keyboard.press(k)
        assert value(page, "other:rev") == v


# ------------------------------------------------------------------ heard as it moves

def test_a_loops_pitch_is_heard_at_once_and_then_as_rendered(fx):
    """st on a stem loop: a stand-in in the same tick, the true render in its place after, and what the mixer plays in the end is that."""
    page = fx("other")
    page.evaluate("""()=>{window.SRC=[];const f=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(t,o,...a){SRC.push([t,o,this.buffer,AC.currentTime]);return f.call(this,t,o,...a)}}""")
    page.click("#mxplay")
    page.wait_for_timeout(1500)
    page.evaluate("SRC.length=0")
    late = held_back(page)
    x, y, w = box(page, "other:st")
    page.mouse.move(x + w / 2, y)
    page.mouse.down()
    page.mouse.move(x + w / 2 + 30, y, steps=3)
    page.wait_for_function("CRATE.mxLive.standing?.semis===5")
    first = page.evaluate("SRC.length")
    late.go()
    page.wait_for_function("CRATE.MX.slots.other._try&&!CRATE.mxLive.standing")             # rendered: the stand-in is over
    assert not page.evaluate("CRATE.MX.slots.other._loading||false")
    late.open = False
    page.mouse.move(x + w / 2 + 42, y, steps=2)
    page.wait_for_function("CRATE.mxLive.standing?.semis===2")  # only what it moved since
    page.mouse.up()
    late.go()
    page.wait_for_function("(p=>!p._try&&!CRATE.mxLive.standing&&!p._loading)(CRATE.MX.slots.other)")
    assert value(page, "other:st") == 7 and first >= 1
    asked = [r["semis"] for r in late.asked]                            # where the hand was, and the last as the part itself asks for it
    assert asked == [2, 5, 6, 7] and page.evaluate("CRATE.MX.slots.other.semis") == 7
    # each took over in its place in the bar, as the last still sounded
    for t, o, late in page.evaluate("(p=>{const d=p.buf.duration;return SRC.filter(s=>s[1]!=null&&Math.abs(s[2].duration-d)<.01).map(([t,o,b,n])=>[(((t-CRATE.MX.t0)%d)+d)%d,o,t-n])})(CRATE.MX.slots.other)"):
        assert min(abs(o - t), abs(o - t - 4), abs(o - t + 4)) < .025 and late < .2
    assert page.evaluate("(p=>p._s.src.buffer===p.buf)(CRATE.MX.slots.other)")


def test_tune_says_it_is_working(fx):
    page = fx("vocals", tune={"amt": .5, "spd": 0})
    # (until its singing is tracked the page asks for the tuned loop again every 2.5 s, which would be held here too)
    page.wait_for_function("(p=>!p._tunePoll&&p.buf&&!p._loading)(CRATE.MX.slots.vocals)", timeout=60000)
    page.click("#mxplay")
    late = held_back(page)
    held = late.held
    x, y, w = box(page, "vocals:tamt")
    page.mouse.move(x + w * .5, y)
    page.mouse.down()
    page.mouse.move(x + w * .8, y, steps=3)
    page.wait_for_selector('[data-v="vocals:tamt"].busy')
    page.mouse.move(x + w * .9, y, steps=5)
    assert len(held) == 1                                               # one at a time
    held.pop().continue_()
    page.wait_for_timeout(1000)
    assert len(held) == 1 and held[0].request.post_data_json["tune"]["amt"] == pytest.approx(.9, abs=.02)     # then where the hand is now
    late.go()
    page.wait_for_selector('[data-v="vocals:tamt"]:not(.busy)')
    page.mouse.up()
    still(page)
    assert value(page, "vocals:tamt") == pytest.approx(90, abs=2)


def test_the_stand_in_moves_the_pitch_and_not_the_time(fx):
    page = fx("other")
    r = page.evaluate("""async()=>{const out=[];
      for(const semis of [0,7,-5,12,.3]){const sr=44100,C=new OfflineAudioContext(1,sr*3,sr),b=C.createBuffer(1,sr*3,sr),d=b.getChannelData(0);
       for(let i=0;i<d.length;i++)d[i]=.5*Math.sin(2*Math.PI*220*i/sr)*(i%(sr/2)<sr/4?1:.02);   // (a beep each half second)
       const g=CRATE.mxLive.grains(C,b,[0,3],t=>t%3,C.destination,0);g.semis=semis;g.fill(3);
       const y=(await C.startRendering()).getChannelData(0),lev=(a,z)=>{let e=0;for(let i=a|0;i<(z|0);i++)e+=y[i]*y[i];return Math.sqrt(e/(z-a))};
       let up=0;for(let i=sr*1.04|0;i<sr*1.19;i++)if(y[i-1]<0&&y[i]>=0)up++;
       let on=0;for(let i=sr*.95|0;i<sr*1.2;i++)if(Math.abs(y[i])>.2){on=i/sr;break}
       let low=9;for(let k=0;k<15;k++)low=Math.min(low,lev(sr*(1.04+k*.01),sr*(1.05+k*.01)));out.push([semis,up/.15,on,lev(sr*1.04,sr*1.19),low])}
      return out}""")
    for semis, hz, on, level, low in r:
        assert hz == pytest.approx(220 * 2 ** (semis / 12), rel=.035), r
        assert on == pytest.approx(1, abs=.03) and level == pytest.approx(.354, rel=.15) and low > .2, r


def test_a_one_shots_next_hits_have_the_new_pitch(fx):
    page = fx("other", tracks={"other": part("other", 4), "os": SHOT})
    page.click('[data-tredit="os:fx"]')
    page.evaluate("""()=>{window.RATE=[];const f=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(...a){if(this.buffer===CRATE.MX.slots.os.buf)RATE.push(this.playbackRate.value);return f.call(this,...a)}}""")
    page.click("#mxplay")
    x, y, w = box(page, "os:st")
    page.mouse.move(x + w / 2, y)
    page.mouse.down()
    page.mouse.move(x + w / 2 + 72, y, steps=4)
    page.wait_for_function("RATE.length&&Math.abs(RATE[RATE.length-1]-2)<.13")
    page.mouse.up()


def test_a_pitch_put_back_before_its_render_came_leaves_nothing_standing_in(fx):
    """Up three and let go, then back to where it was before the server answered: there is nothing new to render, and the loop itself plays."""
    page = fx("other")
    page.click("#mxplay")
    late = held_back(page)
    x, y, w = box(page, "other:st")
    for by in (18, -18):
        page.mouse.move(x + w / 2, y)
        page.mouse.down()
        page.mouse.move(x + w / 2 + by, y, steps=3)
        page.wait_for_timeout(120)
        page.mouse.up()
        page.wait_for_timeout(500)                                      # (two presses, not a double-click)
    assert value(page, "other:st") == 0
    page.wait_for_function("(p=>!p._try&&!CRATE.mxLive.standing&&!p._loading&&p._s&&p._s.g.gain.value>.9)(CRATE.MX.slots.other)", timeout=8000)
    late.go()
    page.wait_for_timeout(600)
    assert page.evaluate("(p=>!p._try&&!CRATE.mxLive.standing&&p._s.src.buffer===p.buf)(CRATE.MX.slots.other)")


def test_a_reverb_under_the_hand_runs_two_rooms_at_most(fx):
    page = fx("other", rev=.5)
    page.click("#mxplay")
    page.evaluate("""()=>{const make=BaseAudioContext.prototype.createConvolver;window.MOST=0;window.MADE=0;
      BaseAudioContext.prototype.createConvolver=function(){const c=make.call(this);MADE++;return c};
      setInterval(()=>{MOST=Math.max(MOST,CRATE.MX.bus.revs?.size||0)},5)}""")
    x, y, w = box(page, "other:rvdecay")
    page.mouse.move(x + w * .2, y)
    page.mouse.down()
    for k in range(40):
        page.mouse.move(x + w * (.2 + .015 * k), y)
        page.wait_for_timeout(50)
    page.mouse.up()
    page.wait_for_timeout(400)
    made, most = page.evaluate("[MADE,MOST]")
    assert made >= 3 and most <= 2 and page.evaluate("CRATE.MX.bus.revs.size") == 1
    c = "CRATE.MX.slots.other._c.revTo"
    assert page.evaluate(f"[{c}.users,{c}.wet.gain.value>.85,{c}.decay===CRATE.MX.slots.other.rvb.decay]") == [1, True, True]


def test_rooms_are_made_away_from_the_page(fx):
    page = fx("other", rev=.5)
    page.wait_for_function("BREATH.halls.get(AC)")                      # the hall is there before it is asked for
    page.evaluate("""()=>{window.HERE=[];for(const k of ['ir','hall']){const f=ROOMS[k];ROOMS[k]=(...a)=>{HERE.push([k,...a.slice(2,4)]);return f(...a)}}}""")
    page.click("#mxplay")
    for key, to in (("other:brhall", .7), ("other:rvdecay", .8), ("other:rvpre", .6)):
        x, y, w = box(page, key)
        page.mouse.move(x + w * .3, y)
        page.mouse.down()
        page.mouse.move(x + w * to, y, steps=8)
        at = page.evaluate("k=>+document.querySelector(`[data-v=\"${k}\"]`).getAttribute('aria-valuenow')", key)
        page.wait_for_function("([k,v])=>{const [i,f]=k.split(':');return CRATE.TR.P[f].get(CRATE.MX.slots[i],i)===v}", arg=[key, at])       # heard before it is let go
        page.mouse.up()
    assert page.evaluate("HERE") == []
    # the same room as ever, whoever makes it
    assert page.evaluate("""async()=>{const {R,T}=BLEND.irOf('plate',2.2),a=ROOMS.ir(8000,R,T,20),b=BLEND.buildIR(new OfflineAudioContext(2,8,8000),'plate',2.2,20);return a[0].every((x,i)=>x===b.getChannelData(0)[i])&&a[0].length===b.length}""")
