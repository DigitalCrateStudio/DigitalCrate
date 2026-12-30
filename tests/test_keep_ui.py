"""Keep the last bars (static/mx-keep.js) on a real page: what is held of the mix, that it is cut on the mix's bar lines whatever
changed meanwhile, how it is heard, and what is sent to be kept. A drum on every bar line says where the lines are in the sound. Nothing
is heard: the browser is muted."""
import base64
import io
import json

import pytest

from test_mashup_beat1_ui import call, part, site  # noqa: F401

pytestmark = pytest.mark.ui
RACK = lambda *steps: dict(stem="rack", n=1, every=1, track=1, pads=[dict(sample="hit.wav", name="kick", kind="kick", steps=list(steps), vel={}, db=0, mute=False)])
# how far, in ms, the sound of each bar's first drum is from the bar's line (or `late` seconds after it) in what is held, and whether a drum is on its half
LINES = """(late=0)=>{const h=CRATE.keep.hold();if(!h)return null;const sr=AC.sampleRate,x=h.ch[0],top=x.reduce((m,v)=>Math.max(m,Math.abs(v)),0),out=[];
 const near=t=>{const c=Math.round(t*sr);for(let i=Math.max(0,c-Math.round(.03*sr));i<c+.03*sr&&i<x.length;i++)if(Math.abs(x[i])>top*.3)return (i-c)/sr*1000;return null};
 for(let k=0;k<h.n;k++)out.push([near(k*h.bar+late),near((k+.5)*h.bar)!=null]);return {n:h.n,bpm:h.bpm,bar:h.bar,name:h.name,len:x.length/sr/h.bar,out}}"""


def mix(steps=(0,), **more):
    return dict(dict(v=5, bpm=120, key="C", name="Two hands", order=["a"], roles={"a": "rack"}, master={"on": False}, glue={"on": False},
                     slots={"a": RACK(*steps)}), **more)


def worklets(page):
    """Playwright leaves the thread of an audio worklet waiting for a debugger, so its module never loads: let each go on."""
    c = page.context.new_cdp_session(page)
    c.on("Target.attachedToTarget", lambda e: c.send("Target.sendMessageToTarget", dict(
        sessionId=e["sessionId"], message=json.dumps(dict(id=1, method="Runtime.runIfWaitingForDebugger")))))
    c.send("Target.setAutoAttach", dict(autoAttach=True, waitForDebuggerOnStart=False, flatten=False))


@pytest.fixture
def play(site):
    """play(mix): the page in its new frame (which has the top bar the button is in), with that mix playing."""
    from playwright.sync_api import sync_playwright
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])

        def go(m):
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.set_default_timeout(15000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.add_init_script(f"if(!localStorage.getItem('dcStems'))localStorage.setItem('dcStems',{json.dumps(json.dumps(m))})")
            worklets(page)
            page.goto(site + "?shell=2")
            page.click("#shtop [data-sh=mashup]")
            page.wait_for_function("CRATE.MX.songs&&CRATE.MX.order.every(id=>!CRATE.MX.slots[id]?._loading)")
            page.wait_for_timeout(500)
            page.click("#mxplay")
            return page
        yield go
        browser.close()
    assert not errors, errors


def bars(page, n, secs=20):
    page.wait_for_function(f"CRATE.keep.ready()>={n}", timeout=secs * 1000)


def on_the_lines(x, late=1.0):
    assert abs(x["len"] - x["n"]) < 1e-4
    assert all(o[0] is not None and abs(o[0]) <= late for o in x["out"]), x["out"]


@pytest.mark.parametrize("on", [False, True])
def test_the_bars_start_on_their_lines_through_glue_and_master_too(play, on):
    page = play(mix(master={"on": on}, glue={"on": on}))
    bars(page, 3)
    x = page.evaluate(LINES)
    assert x["bpm"] == 120 and x["name"] == "Two hands" and x["n"] >= 3
    on_the_lines(x)
    assert not any(o[1] for o in x["out"])


def test_a_new_tempo_starts_again_and_the_bars_before_it_can_still_be_had(play):
    page = play(mix())
    bars(page, 2)
    page.fill("#mxbpm", "150")
    page.keyboard.press("Enter")
    page.wait_for_function("CRATE.MX.on&&CRATE.MX.bpm===150&&CRATE.keep.live()")
    x = page.evaluate(LINES)                                     # not two bars at 150 yet: the ones before it
    assert x["bpm"] == 120 and x["bar"] == 2
    on_the_lines(x)
    page.wait_for_function("(h=>h&&h.bpm===150)(CRATE.keep.hold())", timeout=15000)
    x = page.evaluate(LINES)
    assert x["bar"] == 1.6
    on_the_lines(x)


def test_a_snapshot_goes_on_in_the_same_bars(play):
    snap = lambda *steps: dict(order=["a"], roles={"a": "rack"}, slots={"a": RACK(*steps)})
    page = play(mix(snaps=[snap(0), snap(0, 8)], snapSel=0))
    bars(page, 2)
    page.click('[data-sn="1"]')
    page.wait_for_function("CRATE.MX.snapSel===1", timeout=15000)
    bars(page, page.evaluate("CRATE.keep.ready()") + 2)
    x = page.evaluate(LINES)
    on_the_lines(x)
    half = [o[1] for o in x["out"]]
    assert not half[0] and half[-1] and half == sorted(half)     # the first one's bars, then the second one's, in one piece


def test_a_hit_whose_sound_is_late_is_played_when_it_comes_in_time(play):
    page = play(mix())
    page.wait_for_function("CRATE.MX.slots.a.pads[0]._buf")
    # its sound is gone from .3 to .2 s before every bar line, which is when the hit there is first looked at
    page.evaluate("""()=>{const M=CRATE.MX,x=M.slots.a.pads[0],b=x._buf;let at=M.t0+Math.ceil((AC.currentTime+.35-M.t0)/2)*2,gone=false;window.LATE=0;
      setInterval(()=>{const left=at-AC.currentTime;if(!gone&&left<.3){x._buf=null;gone=true}else if(gone&&left<.2){x._buf=b;gone=false;LATE++;at+=2}},4)}""")
    page.wait_for_function("LATE>=3", timeout=15000)
    bars(page, 3)
    x = page.evaluate(LINES)
    assert x["n"] >= 3
    on_the_lines(x)


def test_the_play_strip_is_held_too(play):
    snap = lambda **more: dict(order=["drums"], roles={"drums": "drums"}, slots={"drums": part("drums", 4, **more)})
    a, b = snap(), snap(db=-3)
    page = play(dict(mix(), order=["drums"], roles={"drums": "drums"}, slots=a["slots"], snaps=[a, b], snapSel=0))
    page.wait_for_function("CRATE.MX.slots.drums.buf")
    page.click("#snplay")
    page.wait_for_function("CRATE.PB.playing&&!CRATE.MX.on")     # (it plays as it opens)
    page.wait_for_function("CRATE.keep.bars()[0].n>=2")
    on_the_lines(page.evaluate(LINES, .5), late=6)               # (this song's loud hit is a beat after its bar line, and comes out of a stretch)


def test_what_has_gone_by_is_still_there_after_stop_until_two_new_bars(play):
    page = play(mix())
    page.wait_for_selector("#shkeep:disabled")
    page.wait_for_selector("#shkeep:enabled", timeout=15000)
    page.click("#shplays button")
    page.wait_for_function("!CRATE.MX.on")
    page.wait_for_timeout(700)
    n, wrote = page.evaluate("[CRATE.keep.ready(),CRATE.keep.R.wrote]")
    page.wait_for_timeout(600)
    assert page.evaluate("CRATE.keep.R.wrote") == wrote          # nothing plays: nothing is taken
    assert n >= 2 and page.is_enabled("#shkeep") and page.is_hidden("#shplays")
    page.click("#mxplay")
    page.wait_for_timeout(1000)
    x = page.evaluate(LINES)
    assert x["n"] == n
    on_the_lines(x)


def test_hearing_one_silences_the_mix_and_is_not_held_itself(play):
    page = play(mix())
    bars(page, 2)
    page.click("#shkeep")
    page.wait_for_selector(".sh-keep")
    assert page.input_value(".sh-keep input") == "Two hands, 2 bars"
    page.click('[data-kp="hear"]')
    page.wait_for_function("CRATE.MX.hush.gain.value<.01")
    assert page.evaluate("CRATE.MX.on") and not page.evaluate("CRATE.keep.live()")
    page.wait_for_timeout(600)
    wrote = page.evaluate("CRATE.keep.R.wrote")
    page.wait_for_timeout(500)
    assert page.evaluate("CRATE.keep.R.wrote") == wrote
    page.keyboard.press("Escape")                                # closes it, and the mix is heard again
    page.wait_for_function("CRATE.MX.hush.gain.value>.98&&CRATE.keep.live()")
    assert not page.query_selector(".sh-keep")


def kept(page, name="Knock", **more):
    """Two bars kept under that name, the server's answer a stand-in: what was sent."""
    asked = []

    def bounce(route):
        asked.append(route.request.post_data_json)
        route.fulfill(json=dict(row=dict(id="kept01", path="kept.wav", category="Percussion", subtype="Loops", kind="loop", bpm=120, bars=2, dur=4, key="C", cam="8B", env=[50] * 64, ops=f"from a mix · {name}", **more)))
    page.route("**/api/bounce", bounce)
    # (this library has no samples: one of the song, as a mined one has)
    page.evaluate("""()=>{if(S.length)return;const row=[];for(const k in F)row[F[k]]='';Object.assign(row,{[F.id]:'s1',[F.path]:'hit.wav',[F.cat]:'Chords & Keys',[F.sub]:'Loops',[F.kind]:'loop',[F.cam]:'8B',[F.tid]:1,[F.key]:'C',[F.bpm]:120,
      [F.dur]:4,[F.artist]:'Test',[F.title]:'Late one',[F.tags]:[],[F.env]:Array(64).fill(50),[F.genre]:'',[F.start]:0,[F.parent]:'',[F.root]:'',[F.ops]:'',[F.q]:1});const i=S.push(row)-1;P.push([]);byPath.set('hit.wav',i);BYID.set('s1',i);BYTRACK.set(1,[i])}""")
    bars(page, 2)
    page.click("#shkeep")
    page.click('[data-kpn="2"]')
    page.fill(".sh-keep input", name)
    page.keyboard.press("Enter")
    page.wait_for_selector('[data-kp="mix"]')
    return asked


# the mix as it is stored, its steps to undo, its name with the unsaved mark, what is soloed
MIX = "[localStorage.getItem('dcStems'),document.getElementById('mxundo').disabled,document.getElementById('mxfile').textContent,CRATE.MX.order.map(id=>[id,!!CRATE.MX.slots[id].solo])]"


def test_keeping_one_sends_its_bars_and_changes_nothing_of_the_mix(play):
    import soundfile as sf
    page = play(mix())
    was = page.evaluate(MIX)
    q = kept(page)[0]
    assert (q["name"], q["bars"], q["bpm"], q["kind"], q["parent"], q["prefix"]) == ("Knock", 2, 120, "loop", "hit.wav", "Mix") and q["later"] is True
    assert q["category"] == "Percussion" and q["key"] is None      # only drums played: no key
    y, sr = sf.read(io.BytesIO(base64.b64decode(q["wav"])))
    assert len(y) == 4 * sr and abs(y[:200]).max() > .1          # two bars at 120, to the sample, from the drum on
    page.click('[data-kp="hear"]')
    page.wait_for_timeout(300)
    page.click('[data-kp="hear"]')
    assert page.evaluate(MIX) == was


def test_show_it_opens_it_in_the_library_and_there_is_a_way_back(play):
    page = play(mix())
    was = page.evaluate(MIX)
    kept(page)
    page.click('[data-kp="open"]')
    page.wait_for_selector("#shkway")
    assert page.evaluate("[st.tab,S[st.sel][F.path]]") == ["S", "kept.wav"] and page.is_visible("#detail")
    assert "Knock" in page.text_content(".sh-sv .big, #detail .big")                   # by the name it was given, not its song's
    assert page.evaluate("CRATE.MX.on") and page.evaluate("localStorage.getItem('dcStems')") == was[0]
    page.click("#shkway button")
    page.wait_for_function("st.tab==='M'")
    page.wait_for_selector("#shkway", state="detached")
    assert page.evaluate("CRATE.MX.on") and page.evaluate(MIX) == was


def test_what_goes_well_with_it_comes_once_the_music_stops(play):
    """Until then its place says so; never what goes with the sample it is stored as a child of. The list comes by itself, the sample still open."""
    page = play(mix())
    asked, answer = [], dict(partners=None)
    page.route("**/api/partners?*", lambda route: (asked.append(route.request.url), route.fulfill(json=answer)))
    kept(page, wait=True)
    page.evaluate("P[byPath.get('hit.wav')]=[[byPath.get('hit.wav'),.9,.9,.9]]")
    page.click('[data-kp="open"]')
    page.wait_for_selector("#gowith #goload")
    assert "a few minutes after the music stops" in page.text_content("#gowith") and not page.query_selector("#gowith .sh-prow")
    page.wait_for_timeout(21000)
    assert page.evaluate("CRATE.MX.on") and not asked                                  # (nothing is asked for beside the mix)
    page.click("#shplays button")
    page.wait_for_function("!CRATE.MX.on")
    page.wait_for_timeout(21000)
    assert asked and asked[0].endswith("id=kept01") and page.is_visible("#goload")     # (not measured yet: it asks again)
    answer.update(partners=[["s1", .7, .7, .7]])
    page.wait_for_selector("#gowith .sh-prow", timeout=25000)
    assert page.locator("#gowith .sh-prow").count() == 1 and not page.query_selector("#goload")
    n = len(asked)
    page.wait_for_timeout(21000)
    assert len(asked) == n


def test_added_to_the_mix_it_is_one_step_to_undo_with_the_solos_of_before(play):
    two = dict(mix(), order=["a", "b"], roles={"a": "rack", "b": "rack"}, slots={"a": RACK(0), "b": RACK(8)})
    page = play(two)
    page.click('[data-mxsolo="b"]')
    kept(page)
    page.click('[data-kp="mix"]')
    page.wait_for_function("CRATE.MX.order.length===3")
    assert page.evaluate("(p=>[p.bounce,p.n,p.solo,p.title])(CRATE.MX.slots[CRATE.MX.order[2]])") == ["kept.wav", 2, True, "Knock"]
    assert page.evaluate("CRATE.MX.slots.b.solo") is False and not page.query_selector(".sh-keep")
    page.wait_for_selector("#mxundo:enabled")
    page.click("#mxundo")
    page.wait_for_function("CRATE.MX.order.length===2&&CRATE.MX.slots.b.solo===true")
    assert not page.evaluate("CRATE.MX.slots.a.solo") and page.is_disabled("#mxundo")
    page.click("#mxredo")
    page.wait_for_function("CRATE.MX.order.length===3&&CRATE.MX.slots[CRATE.MX.order[2]].solo===true&&!CRATE.MX.slots.b.solo")


def test_an_undo_in_another_mix_leaves_its_solos_alone(play, site):
    two = dict(mix(), order=["c", "d"], roles={"c": "rack", "d": "rack"}, slots={"c": RACK(0), "d": RACK(8)}, name="Other hands")
    call(site, "api/stems/save", name="Other hands", mix=two, state={}, outs=[])
    page = play(mix())
    kept(page)
    page.click('[data-kp="mix"]')
    page.wait_for_function("CRATE.MX.order.length===2")
    page.click("#mxfile")
    page.click("#mxload")
    page.click('#mxopen [data-mxo="Other hands"]')
    page.wait_for_function("CRATE.MX.name==='Other hands'&&CRATE.MX.on")
    page.click('[data-mxsolo="d"]')
    page.wait_for_timeout(700)
    page.evaluate("CRATE.MX.slots.c.db=-9;CRATE.mxSave()")
    page.click("#mxundo")
    page.wait_for_function("!CRATE.MX.slots.c.db")
    page.wait_for_timeout(300)
    assert page.evaluate("[!!CRATE.MX.slots.c.solo,!!CRATE.MX.slots.d.solo]") == [False, True]
