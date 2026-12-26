"""Explore (static/mx-explore.js) on a real page: ideas for a one-shot, a pad, a drum rack and a Step Slicer are heard in the mix, and
nothing that is saved, sent or remembered sees one until Keep this. Nothing is heard: the browser is muted."""
import json

import pytest

from test_mashup_beat1_ui import opened, site  # noqa: F401

pytestmark = pytest.mark.ui
S = "stem:1:drums:0:1:1:0:0:0"
PAD = lambda kind, steps: dict(sample="hit.wav", name=kind, kind=kind, steps=steps, vel={}, db=0, mute=False)
LOOP = lambda b: dict(track=1, bar0=b, n=1, k=1, artist="Test", title="Late one")
SLOTS = {
    "oneshot": dict(stem="oneshot", sample=S, dur=.4, n=2, every=1, steps=[0, 3, 6, 10, 12, 16, 19, 22, 26, 28], db=0),
    "pad": dict(stem="pad", sample=S, dur=2, n=4, every=1, steps=[0], hold=True, db=0),
    "rack": dict(stem="rack", n=1, every=1, pads=[PAD("kick", [0, 8, 10]), PAD("snare", [4, 12]), PAD("hat", list(range(0, 16, 2)))]),
    "skip": {"stem": "skip", "from": "other", "loops": [LOOP(4), LOOP(8), LOOP(9)], "n": 1, "res": 16, "seq": [0, 0, 1, 1, 0, 2, 2, 0, 1, 1, 0, 0, 2, 0, 1, 1]},
}
# the pattern of a slot, whatever its kind
PATTERN = "p=>{const o=x=>x&&Object.keys(x).length?x:0;return JSON.stringify([p.n,p.every||1,p.steps,o(p.vel),o(p.gate),p.seq,o(p.acc),p.swing||0,p.human||0,(p.pads||[]).map(x=>[x.steps,o(x.vel)])])}"


def mix(kind, **more):
    return dict(dict(v=5, bpm=120, key="C", order=["a"], roles={"a": kind}, master={"on": False}, glue={"on": False}, slots={"a": SLOTS[kind]}), **more)


@pytest.fixture
def go(opened):
    def start(kind, **more):
        page = opened(mix(kind, **more))
        page.wait_for_function("()=>{const p=CRATE.MX.slots.a;return p.pads?p.pads.every(x=>x._buf):p.from==='vocals'||(p.loops?p.loops.every(l=>l._buf):p.buf)}")
        page.wait_for_timeout(700)                       # (what is measured of it is in, and is no edit)
        page.sent = []
        page.on("request", lambda r: page.sent.append((r.url.partition("/api/")[2], r.post_data)) if r.method == "POST" else None)
        return page
    return start


def pattern(page, of="CRATE.MX.slots.a"):
    return page.evaluate(f"({PATTERN})({of})")


def heard(page):
    """The pattern the clock plays now."""
    return page.evaluate(f"()=>{{const X=CRATE.explore,M=CRATE.MX,p=M.slots.a;return ({PATTERN})(X.heard('a',p,1e6))}}")


def choose(page, n):
    page.click(f'.mxx [data-x="n{n}"]')
    page.wait_for_function("n=>document.querySelectorAll('.mxx-name')[n].classList.contains('heard')", arg=n)


def patterns(x, out):
    """Every pattern in what was sent or stored."""
    if isinstance(x, dict):
        out += [json.dumps(x[k]) for k in ("steps", "seq") if x.get(k) and isinstance(x[k], list)]
        for v in x.values():
            patterns(v, out)
    elif isinstance(x, list):
        for v in x:
            patterns(v, out)
    return out


@pytest.mark.parametrize("kind", SLOTS)
def test_an_idea_is_heard_and_leaks_nowhere(go, kind):
    page = go(kind)
    sig, state, was, stored = page.evaluate("[CRATE.mxSig(),JSON.stringify(CRATE.mxState()),CRATE.mxSave(),localStorage.dcStems]")
    mine = set(patterns(json.loads(was), []))
    history = page.evaluate("JSON.stringify([CRATE.MX.hist,CRATE.MX.hpos])")
    undo = page.locator("#mxundo").is_disabled()
    yours = pattern(page)
    page.click('[data-xopen="a"]')
    assert not page.evaluate("CRATE.MX.on") and page.locator(".mxx-name").count() >= 3
    choose(page, 1)
    assert page.evaluate("CRATE.MX.on") and heard(page) != yours and pattern(page) == yours
    page.wait_for_timeout(400)
    # what a save, the state, the dirty check, the history and undo hold
    assert page.evaluate("[CRATE.mxSig(),JSON.stringify(CRATE.mxState()),CRATE.mxSave(),localStorage.dcStems]") == [sig, state, was, stored]
    assert page.evaluate("JSON.stringify([CRATE.MX.hist,CRATE.MX.hpos])") == history and page.locator("#mxundo").is_disabled() == undo
    # a rating, a favorite, an export, a snapshot, a bounce
    page.click('[data-mxnope="a"]')
    page.click('[data-mxfav="a"]')
    with page.expect_request("**/exportpreview"):            # (asked is enough: the answer can take long on a busy computer)
        page.click("#mxexport")
    page.keyboard.press("Escape")
    if kind == "skip":
        page.click('[data-trmore="a"]')
        with page.expect_request("**/skipbounce"):
            page.click('[data-mxslbounce="a"]')
    page.wait_for_timeout(300)
    sent = [(u, json.loads(b)) for u, b in page.sent if b]
    assert any("exportpreview" in u for u, _ in sent)
    assert all(set(patterns(b, [])) <= mine for _, b in sent), [(u, set(patterns(b, [])) - mine) for u, b in sent if not set(patterns(b, [])) <= mine]
    page.click("#sncap")
    page.wait_for_function("CRATE.MX.snaps.length===1")
    assert page.evaluate(f"({PATTERN})(CRATE.MX.snaps[0].slots.a)") == page.evaluate(f"({PATTERN})(JSON.parse({json.dumps(was)}).slots.a)")
    assert set(patterns(json.loads(page.evaluate("localStorage.dcStems")), [])) <= mine
    page.reload()
    page.click("#tabM")
    page.wait_for_selector('[data-xopen="a"]')
    assert pattern(page) == yours and not page.locator(".mxx").count()


@pytest.mark.parametrize("kind", SLOTS)
def test_keep_is_one_step_to_undo_and_sounds_as_it_did(go, kind):
    page = go(kind)
    before = page.evaluate("CRATE.mxSig()")
    others = page.evaluate("(({slots,...x})=>JSON.stringify(x))(JSON.parse(CRATE.mxSave()))")
    yours = pattern(page)
    page.click('[data-xopen="a"]')
    choose(page, 1)
    idea = heard(page)
    page.click('.mxx [data-x="keep"]')
    assert not page.locator(".mxx").count() and page.evaluate("CRATE.MX.on")
    assert pattern(page) == idea == heard(page)
    after = page.evaluate("CRATE.mxSig()")
    assert after != before and others == page.evaluate("(({slots,...x})=>JSON.stringify(x))(JSON.parse(CRATE.mxSave()))")
    page.wait_for_timeout(900)
    page.click("#mxundo")
    page.wait_for_function("s=>CRATE.mxSig()===s", arg=before)
    assert pattern(page) == yours
    page.wait_for_function("document.querySelector('#toast').innerText.startsWith('undone')")
    page.click("#mxredo")
    page.wait_for_function("s=>CRATE.mxSig()===s", arg=after)
    assert pattern(page) == idea
    page.reload()
    page.click("#tabM")
    page.wait_for_selector('[data-xopen="a"]')
    assert page.evaluate("CRATE.mxSig()") == after


@pytest.mark.parametrize("kind", SLOTS)
def test_it_switches_on_a_bar_line_and_closing_goes_back_on_one(go, kind):
    page = go(kind)
    page.click("#mxplay")
    page.click('[data-xopen="a"]')
    assert page.locator(".mxx-name.heard").inner_text() == "Yours"
    page.click('.mxx [data-x="n2"]')
    assert page.locator(".mxx-name.next").count() == 1      # waiting for its bar
    cues = page.evaluate("CRATE.explore.run.get('a').cues.map(c=>[c.bar,!!c.view])")
    now = page.evaluate("(CRATE.explore.clock().now)")
    assert cues[-1][1] and now < cues[-1][0] <= now + 2 and cues[-1][0] == int(cues[-1][0])
    page.wait_for_selector(".mxx-name.next", state="detached")
    assert page.locator(".mxx-name.heard").inner_text() == page.locator('.mxx [data-x="n2"]').inner_text()
    page.click('.mxx [data-x="close"]')
    assert page.evaluate("CRATE.MX.on")                     # (it was playing before)
    assert page.evaluate("CRATE.explore.run.get('a').cues.slice(-1)[0].view") is None
    page.wait_for_function("!CRATE.explore.run.size")
    page.click('[data-xopen="a"]')
    page.click("#mxplay")
    page.wait_for_function("!CRATE.MX.on")
    choose(page, 1)                                          # from silence it starts the mix, and closing ends it
    page.keyboard.press("Escape")
    assert not page.evaluate("CRATE.MX.on") and not page.locator(".mxx").count()


@pytest.mark.parametrize("kind", SLOTS)
def test_what_is_scheduled_is_the_idea(go, kind):
    """The sound itself: a source for each hit of a one-shot, pad or rack; a slicer's runs as its gates open them."""
    page = go(kind)
    page.evaluate("""()=>{window.HITS=[];const f=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(t,...a){HITS.push(t);return f.call(this,t,...a)}}""")
    page.click('[data-xopen="a"]')
    choose(page, 1)
    page.wait_for_timeout(4600)
    got = page.evaluate("""kind=>{const X=CRATE.explore,c=X.clock(),p=X.heard('a',CRATE.MX.slots.a,1e6),st=c.bar/16,end=Math.floor((c.t-c.t0)/st),cyc=16*(p.n||1),want=new Set();
      for(let k=0;k<end;k++){if(Math.floor(k/cyc)%(p.every||1))continue;const s=k%cyc;if(p.steps?p.steps.includes(s):p.pads?p.pads.some(x=>x.steps.includes(s)):false)want.add(k)}
      return {want:[...want],got:[...new Set(HITS.map(t=>Math.round((t-c.t0)/st)))].filter(k=>k>=0&&k<end).sort((a,b)=>a-b)}}""", kind)
    if kind == "skip":
        seq = json.loads(heard(page))[5]
        runs = page.evaluate("CRATE.skTune.flog.map(r=>[r.k,r.j,r.L])")
        voices = page.evaluate("CRATE.MX.slots.a._sk.map(e=>e.v)")
        assert seq != SLOTS["skip"]["seq"] and len(voices) == 3
        for k, j, n in runs:
            assert seq[k % 16] == j
        return
    assert got["got"] == got["want"] and len(got["want"]) > (1 if kind != "pad" else 0)


def test_more_earlier_pins_and_one_bar(go):
    page = go("oneshot")
    page.click('[data-xopen="a"]')
    names = lambda: page.locator(".mxx-name").all_inner_texts()
    parts = "CRATE.explore.now.pages.map(p=>p.ideas.map(i=>JSON.stringify(i.part)))"
    first = names()
    page.click('.mxx [data-x="more"]')
    assert page.locator('.mxx [data-x="back"]').count() == 1
    a, b = page.evaluate(parts)
    assert not set(a) & set(b)                              # nothing shown comes back
    page.click('.mxx [data-x="back"]')
    assert names() == first and page.evaluate(parts)[0] == a
    page.click('.mxx [data-xs="3"]')                        # pinned: a hit that stays, in every idea
    assert page.locator('.mxx i.pin[data-xs="3"]').count()
    page.click('.mxx [data-xs="1"]')                        # and a rest
    for steps, n in page.evaluate("CRATE.explore.now.pages[0].ideas.map(i=>[i.part.steps,i.part.n])"):
        assert all(3 + 32 * k in steps and 1 + 32 * k not in steps for k in range(n // 2))
    page.click('.mxx [data-xs="3"]')
    page.click('.mxx [data-xs="1"]')
    page.select_option('.mxx [data-x="bar"]', "1")
    for part in page.evaluate("CRATE.explore.now.pages[0].ideas.map(i=>i.part)"):
        assert part["n"] == 2 and [s for s in part["steps"] if s < 16] == [0, 3, 6, 10, 12]
    assert page.locator(".mxx i.off").count() == 16


def test_a_racks_rows_are_called_by_their_drums(go):
    page = go("rack")
    page.click('[data-xopen="a"]')
    assert page.locator(".mxx-row b").all_inner_texts()[:3] == ["kick", "snare", "hat"]


def test_keys_only_in_the_panel(go):
    page = go("oneshot")
    page.click('[data-xopen="a"]')
    sel = lambda: page.locator('.mxx-name[aria-pressed="true"]').inner_text()
    page.keyboard.press("ArrowRight")
    assert sel() == page.locator(".mxx-name").nth(1).inner_text() and not page.evaluate("CRATE.MX.on")   # (chosen, not started)
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("ArrowLeft")
    assert sel() == "Yours"
    page.keyboard.press("Enter")                            # nothing to keep
    assert page.locator(".mxx").count() == 1
    page.keyboard.press("ArrowRight")
    page.keyboard.press(" ")
    page.wait_for_function("CRATE.MX.on")
    was = pattern(page)
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("Enter")
    page.keyboard.press("Escape")
    assert page.locator(".mxx").count() == 1 and pattern(page) == was
    page.focus(".mxx")
    page.keyboard.press("Enter")
    assert not page.locator(".mxx").count() and pattern(page) != was


def test_an_edit_underneath_closes_it_and_a_fader_does_not(go):
    page = go("oneshot")
    page.click('[data-xopen="a"]')
    choose(page, 1)
    page.evaluate("()=>{CRATE.MX.slots.a.db=-6;CRATE.mxSave()}")
    assert page.locator(".mxx").count() == 1
    page.click('.mxx [data-x="loud"]')
    assert page.locator('.mxx [data-x="loud"]').get_attribute("aria-pressed") == "true"
    assert page.evaluate("CRATE.MX.slots.a.db") == -6 and page.evaluate("JSON.parse(CRATE.mxSave()).slots.a.db") == -6
    page.click('[data-mxstep="a:7"]')
    page.wait_for_selector(".mxx", state="detached")
    assert 7 in page.evaluate("CRATE.MX.slots.a.steps") and "ideas were closed" in page.inner_text("#toast")
    page.click('[data-xopen="a"]')
    choose(page, 1)
    page.click('.mxx [data-x="keep"]')
    assert page.evaluate("CRATE.MX.slots.a.db") == -6       # (only what the idea changes)


def test_turned_up_for_both_alike_and_let_go_after(go):
    page = go("rack")
    gain = "CRATE.explore.lift('a',CRATE.MX.slots.a).db||0"
    page.click('[data-xopen="a"]')
    page.click('.mxx [data-x="loud"]')
    assert page.evaluate(gain) == 5
    choose(page, 1)
    assert page.evaluate(gain) == 5
    page.click('.mxx [data-x="close"]')
    assert page.evaluate(gain) == 0


def test_why_there_are_none_and_no_button_on_a_chopper(go):
    slot = dict(SLOTS["oneshot"], lock=True)
    page = go("oneshot", slots={"a": slot})
    page.click('[data-xopen="a"]')
    assert "locked" in page.inner_text(".mxx p") and page.locator(".mxx-name").count() == 1
    page.keyboard.press("Escape")
    assert not page.locator(".mxx").count()
    page.evaluate("()=>{const p=CRATE.MX.slots.a;p.lock=false;for(const k of ['sample','steps'])delete p[k];CRATE.mxSave()}")
    assert not page.evaluate("CRATE.explore.button('a')")   # an empty track


def test_a_chopper_from_before_whole_words_is_told_how_to_get_them(go):   # (one of words: test_chop_voices_ui.py)
    page = go("skip", slots={"a": dict(SLOTS["skip"], **{"from": "vocals"})})
    page.click('[data-xopen="a"]')
    assert "Press Find chops" in page.locator(".mxx").inner_text() and page.locator(".mxx-name").count() == 1


def test_undo_a_snapshot_and_a_track_taken_out_end_it(go):
    page = go("oneshot")
    page.click('[data-mxstep="a:7"]')
    page.wait_for_timeout(700)
    ended = "!CRATE.explore.now&&!CRATE.explore.run.size&&!document.querySelector('.mxx')"
    page.click('[data-xopen="a"]')
    choose(page, 1)
    page.click("#mxundo")
    page.wait_for_function(ended)
    assert 7 not in page.evaluate("CRATE.MX.slots.a.steps") and heard(page) == pattern(page)
    page.click("#sncap")
    page.wait_for_function("CRATE.MX.snaps.length===1")
    page.click('[data-xopen="a"]')
    choose(page, 1)
    page.click("#sncap")                                    # another snapshot: the mix is now that one
    page.wait_for_function("CRATE.MX.snaps.length===2")
    assert page.evaluate(f"CRATE.MX.snaps.every(x=>({PATTERN})(x.slots.a)===({PATTERN})(CRATE.MX.slots.a))")
    if not page.locator(".mxx").count():
        page.click('[data-xopen="a"]')
        choose(page, 1)
    page.click('[data-trmore="a"]')
    page.click('[data-mxdel="a"]')
    page.wait_for_function(ended)


def test_a_slicer_made_a_pass_at_a_time_switches_on_its_own_line(go):
    """With varied chops each pass has audio of its own, so an idea waits for the next pass and not only for the next bar."""
    slot = dict(SLOTS["skip"], n=2, seq=SLOTS["skip"]["seq"] * 2, vary=40, loops=[dict(LOOP(b), n=2) for b in (4, 8, 12)])
    page = go("skip", slots={"a": slot})
    page.click("#mxplay")
    page.click('[data-xopen="a"]')
    page.click('.mxx [data-x="n1"]')
    bar = page.evaluate("CRATE.explore.run.get('a').cues.slice(-1)[0].bar")
    assert bar % 2 == 0
    page.wait_for_function("document.querySelectorAll('.mxx-name')[1].classList.contains('heard')")
    page.wait_for_timeout(2500)
    assert page.evaluate("CRATE.MX.on&&CRATE.MX.slots.a._sk.length") == 3
