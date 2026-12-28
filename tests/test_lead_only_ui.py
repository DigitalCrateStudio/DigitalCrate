"""Lead only on a Vocals track (static/mx-lead.js): the lead singer alone once it is made, the voice as it is until then. On a real page against a
real server with one synthetic song; what the server says of the lead comes from a stand-in. Nothing is heard: the browser is muted."""
import json

import pytest

from test_mashup_beat1_ui import mixed, opened, part, ready, site  # noqa: F401
from test_sliders_ui import fx, still  # noqa: F401

pytestmark = pytest.mark.ui
V = "CRATE.MX.slots.vocals"
SAVED = "JSON.parse(localStorage.dcStems).slots.vocals"
SWITCH = ".trdock [data-mxlead=vocals]"
LINE = '.vcclean[data-cn="vocals"]'


class Lead:
    """The server's side: made, failed or neither; quiet: hardly heard in these bars. Its lead is another render of the same loop (Clean)."""
    def __init__(self, page):
        self.page, self.made, self.failed, self.quiet, self.left, self.asked, self.slow = page, False, False, False, [], [], 0
        page.route("**/api/stems/*", self.route)

    def route(self, r):
        what, body = r.request.url.rsplit("/", 1)[1], json.loads(r.request.post_data or "{}")
        self.asked.append((what, body))
        if what == "cleaned":
            return r.fulfill(json=dict(pending=not self.made and not self.failed))
        if what == "cleannow":
            if body.get("go"):
                self.left, self.failed = body["tracks"], False
            if body.get("stop"):
                self.left = []
            todo = [] if self.made or self.left else body.get("tracks") or []
            return r.fulfill(json=dict(left=self.left, at=self.left[0] if self.left else None, secs=240 * len(self.left), waits=None,
                                       failed=body.get("tracks") if self.failed else [], todo=todo, takes=300 * len(todo)))
        if what not in ("render", "peaks", "shadow") or not body.pop("lead", None):
            return r.continue_()
        if what == "peaks" and not self.made:
            return r.fulfill(json=dict(pending=True))
        if self.made:
            body.update({"stem": "other"} if what == "peaks" else {"cond": 2})
        got = r.fetch(post_data=json.dumps(body))
        if self.slow:
            self.page.wait_for_timeout(self.slow)
        more = {} if what == "peaks" else {"lead_failed": True} if self.failed else {"lead_pending": True} if not self.made else {"lead_quiet": True} if self.quiet else {}
        r.fulfill(json={**got.json(), **more})

    def of(self, what):
        return [b for w, b in self.asked if w == what]


@pytest.fixture
def lead(fx):
    def go(**more):
        page = fx("vocals", **more)
        page.evaluate("CRATE.MX.cleanPollMs=200;CRATE.MX.leadPollMs=200")
        return page, Lead(page)
    return go


def text(page):
    return page.inner_text(LINE).replace("\n", " ").strip()


def test_off_nothing_is_asked_or_kept(lead):
    page, sv = lead()
    page.evaluate("CRATE.mxSave()")
    assert page.get_attribute(SWITCH, "aria-pressed") == "false" and page.locator(LINE).count() == 0
    assert "lead" not in page.evaluate(SAVED) and "lead" not in page.evaluate("CRATE.mxSig()") and not sv.of("cleannow")
    names = page.evaluate("[...document.querySelectorAll('.trfxsource .trdev')].map(e=>e.dataset.dev)")
    assert names[names.index("clean") + 1] == "lead"                     # beside Clean


def test_the_voice_goes_on_as_it_is_until_the_lead_is_there(lead):
    page, sv = lead()
    page.click("#mxplay")
    page.wait_for_function(f"{V}._s")
    page.evaluate(f"window.WAS={V}.buf;window.T0=CRATE.MX.t0;window.PIC=CRATE.TR.song({V}.track,'vocals')")
    before = page.evaluate("CRATE.mxSig()")
    page.click(SWITCH)
    page.wait_for_function(f"{V}._lead==='pending'&&!{V}._loading")
    assert page.get_attribute(SWITCH, "aria-pressed") == "true" and page.evaluate(SAVED)["lead"] is True and page.evaluate("CRATE.mxSig()") != before
    page.wait_for_selector(LINE + " [data-cngo]")
    assert text(page) == "Clean this voice now Lead only needs about 5 min for this song: until then the voice plays as it is"
    page.click('[data-mxrow="vocals"] [data-trmore]')                      # in the menu as well
    assert page.get_attribute('.trmenu [data-mxlead="vocals"]', "aria-checked") == "true" and page.locator('.trmenu [data-cngo="vocals"]').is_visible()
    page.click('[data-mxrow="vocals"] [data-trmore]')
    page.click(LINE + " [data-cngo]")
    page.wait_for_selector(LINE + " [data-cnstop]")
    assert text(page) == "Cleaning this voice, about 4 min left Stop Until then the voice plays as it is"
    page.evaluate(f"window.PLAIN={V}.buf;window.GAP=0;window.SRC={V}._s;window.LOOK=setInterval(()=>{{const s={V}._s;if(!s||!CRATE.MX.on)GAP++}},4)")
    sv.made, sv.left = True, []
    page.wait_for_function(f"{V}._lead==='on'&&{V}.buf!==PLAIN&&!{V}._loading")
    page.wait_for_selector(LINE, state="hidden")
    assert page.evaluate(f"(clearInterval(LOOK),[GAP,CRATE.MX.t0===T0,{V}._s!==SRC,{V}._s.src.buffer===CRATE.TR.faded({V}.buf,{V})])") == [0, True, True, True]     # as it plays, in its place
    page.wait_for_function(f"CRATE.TR.has('vocals')&&CRATE.TR.song({V}.track,'vocals')===PIC")
    assert [b for b in sv.of("peaks") if b.get("stem") == "other"]       # (the picture of what is heard; the stand-in's lead looks like another stem)
    n = len(sv.of("cleaned"))
    page.wait_for_timeout(700)
    assert len(sv.of("cleaned")) == n                                    # nothing more is asked
    page.click(SWITCH)
    page.wait_for_function(f"{V}._lead===null&&!{V}._loading&&!('lead' in {V})")
    assert page.evaluate("CRATE.mxSig()") == before and "lead" not in page.evaluate(SAVED)


def test_it_is_undone_kept_in_snapshots_and_read_back(lead):
    page, sv = lead()
    sv.made = True
    page.click("#sncap")
    page.wait_for_function("CRATE.MX.snaps.length===1")
    page.click(SWITCH)
    page.wait_for_function(f"{V}._lead==='on'&&!{V}._loading", timeout=30000)
    page.click("#mxundo")
    page.wait_for_function(f"!{V}.lead&&{V}._lead===null&&!{V}._loading")
    page.click("#mxredo")
    page.wait_for_function(f"{V}.lead===true&&{V}._lead==='on'&&!{V}._loading")
    page.click("#sncap")
    page.wait_for_function("CRATE.MX.snaps.length===2")
    assert page.evaluate("CRATE.MX.snaps.map(s=>s.slots.vocals.lead||false)") == [False, True]
    assert page.evaluate("[BLEND.sameAudio(CRATE.MX.snaps[0].slots.vocals,CRATE.MX.snaps[1].slots.vocals),BLEND.sameAudio(CRATE.MX.snaps[1].slots.vocals,CRATE.MX.snaps[1].slots.vocals)]") == [False, True]
    track = page.evaluate(f"{V}.track")
    page.evaluate(f"CRATE.mxRoll('vocals',true,{track})")                   # a new part: the switch is the track's
    page.wait_for_function(f"{V}.buf&&!{V}._loading")
    assert page.evaluate(f"{V}.lead") is True
    page.reload()
    page.wait_for_function(f"CRATE.MX&&{V}&&{V}.buf&&!{V}._loading")
    assert page.evaluate(f"[{V}.lead,{V}._lead]") == [True, "on"]


def test_one_that_is_hardly_heard_or_cannot_be_made_says_so(lead):
    page, sv = lead()
    sv.failed = True
    page.click(SWITCH)
    page.wait_for_function(f"{V}._lead==='failed'&&!{V}._loading")
    page.wait_for_function("document.querySelector('.vcclean[data-cn=vocals]').innerText.includes('couldn’t be cleaned, so it plays as it is')")
    n = len(sv.of("cleaned"))
    page.wait_for_timeout(700)
    assert len(sv.of("cleaned")) == n                                    # nothing to wait for
    shot = lambda: page.evaluate("[CRATE.MX.roles.vocals,CRATE.MX.slots.vocals.sample]")   # noqa: E731
    page.click(LINE + " [data-cngo]")                                    # tried again
    page.wait_for_selector(LINE + " [data-cnstop]")
    sv.made, sv.quiet, sv.left = True, True, []
    page.wait_for_function(f"{V}._lead==='quiet'&&!{V}._loading")
    assert "Hardly any lead singer in these bars" in page.inner_text('[data-mxrow="vocals"]')
    page.evaluate("document.querySelector('[data-mxshot=vocals]').click()")
    page.wait_for_function("CRATE.MX.roles.vocals==='oneshot'&&CRATE.MX.slots.vocals.buf&&!CRATE.MX.slots.vocals._loading")
    assert shot()[1].split(":")[9:] == ["", "", "1"] and sv.asked and [b for b in sv.of("render") if b.get("cond") == 2]


def test_a_one_shot_of_a_voice_still_waiting_is_the_voice_as_it_is(lead):
    page, _ = lead()
    page.click(SWITCH)
    page.wait_for_function(f"{V}._lead==='pending'&&!{V}._loading")
    page.evaluate("document.querySelector('[data-mxshot=vocals]').click()")
    page.wait_for_function("CRATE.MX.roles.vocals==='oneshot'&&CRATE.MX.slots.vocals.buf")
    assert len(page.evaluate("CRATE.MX.slots.vocals.sample").split(":")) == 9


def test_a_shadow_that_plays_takes_the_lead_when_it_is_there(lead):
    """Spatial FX's Shadow, a wash made of the voice: not kept from the voice as it was."""
    page, sv = lead(lead=True)
    page.evaluate("CRATE.TR.set('vocals','brshadow',100)")
    page.click("#mxplay")
    for _ in range(100):
        if sv.of("shadow") and sv.of("cleaned"):                         # (made, and asked for again)
            break
        page.wait_for_timeout(50)
    page.wait_for_timeout(900)
    assert len(sv.of("shadow")) == 1                                     # one wash, of the voice as it is
    sv.made = True
    for _ in range(100):
        if len(sv.of("shadow")) > 1:
            break
        page.wait_for_timeout(50)
    page.wait_for_timeout(900)
    assert len(sv.of("shadow")) == 2                                     # then one of the lead, and no more


PLAYS = "[...CRATE.PB.voices.values()].map(v=>v.buf)"


def strip(page):
    """Two snapshots of the voice, the second a tone higher, in the play strip and playing. window.WAS: what each of its voices plays."""
    page.click("#sncap")
    page.evaluate("CRATE.TR.set('vocals','st',2)")
    still(page)
    page.click("#sncap")
    page.wait_for_function("CRATE.MX.snaps.length===2")
    page.click("#snplay")
    page.wait_for_function("CRATE.PB.playing&&CRATE.PB.ready&&CRATE.PB.voices.size===2", timeout=20000)
    page.evaluate(f"window.WAS={PLAYS}")


def renewed(page):
    """Every voice of the strip plays other audio than it did, the one that is kept for its loop."""
    page.wait_for_function(f"CRATE.PB.voices.size===2&&{PLAYS}.every(b=>!WAS.includes(b))", timeout=20000)
    assert page.evaluate(f"Promise.all([...CRATE.PB.cache.values()]).then(b=>{PLAYS}.every(x=>b.includes(x))&&[...CRATE.PB.voices.values()].every(v=>v.src&&v.src.buffer===v.buf))")


@pytest.mark.parametrize("slow", [0, 900])
def test_the_play_strip_goes_over_to_the_lead_when_it_is_there(lead, slow):
    """As it plays, without a gap; and stopped and played again it is the lead still. slow: the server takes its time."""
    page, sv = lead()
    page.click(SWITCH)
    page.wait_for_function(f"{V}._lead==='pending'&&!{V}._loading")
    strip(page)
    page.evaluate("""()=>{const a=AC.createAnalyser(),d=new Float32Array(1024);a.fftSize=1024;CRATE.MX.master.connect(a);window.H=[];window.HT=setInterval(()=>{a.getFloatTimeDomainData(d);let s=0;for(const x of d)s+=x*x;
        H.push([AC.currentTime,Math.sqrt(s/1024),CRATE.PB.playing])},8)}""")
    page.wait_for_timeout(700)
    sv.slow, sv.made = slow, True
    renewed(page)
    page.wait_for_timeout(500)
    level = page.evaluate("(clearInterval(HT),H)")[20:]
    assert all(on for *_, on in level) and min(v for _, v, _ in level) > .1 * max(v for _, v, _ in level)
    page.evaluate(f"window.LEAD={PLAYS}")
    page.click("#pbplay")
    page.click("#pbplay")
    page.wait_for_function("CRATE.PB.playing")
    assert page.evaluate(f"{PLAYS}.every(b=>LEAD.includes(b))")


def test_the_lead_comes_while_the_strip_is_still_loading(lead):
    page, sv = lead()
    page.click(SWITCH)
    page.wait_for_function(f"{V}._lead==='pending'&&!{V}._loading")
    # its measure of each loop takes a while: the lead is there before the strip has its voices
    page.evaluate("(m=>{BLEND.harmMeasure=async(b,k)=>{const x=await m(b,k);await new Promise(r=>setTimeout(r,1500));return x}})(BLEND.harmMeasure)")
    page.click("#sncap")
    page.evaluate("CRATE.TR.set('vocals','st',2)")
    still(page)
    page.click("#sncap")
    page.wait_for_function("CRATE.MX.snaps.length===2")
    page.click("#snplay")
    page.wait_for_function("[...CRATE.PB.cache.keys()].filter(k=>k.includes('|lead')).length===2")
    assert page.evaluate("CRATE.PB.voices.size") == 0
    page.evaluate("Promise.all([...CRATE.PB.cache.values()]).then(b=>{window.WAS=b;return 0})")
    sv.made = True
    renewed(page)


def test_the_strip_goes_over_to_a_tuned_voice_when_it_is_there(fx):
    page = fx("vocals", tune={"amt": .5, "spd": 0})
    page.wait_for_function(f"(p=>!p._tunePoll&&p.buf&&!p._loading)({V})", timeout=60000)
    sung = []                                                             # (its singing is tracked by now: said to be still to come, for as long as this is empty)

    def route(r):
        body = r.request.post_data_json
        if not body.get("tune") or sung:
            return r.continue_()
        body.pop("tune")
        r.fulfill(json={**r.fetch(post_data=json.dumps(body)).json(), "tune_pending": True})
    page.route("**/api/stems/render", route)
    strip(page)
    sung.append(1)
    renewed(page)


def test_the_export_says_which_voice_went_out_as_it_is(lead):
    page, sv = lead(lead=True)
    asked = []
    page.route("**/api/stems/exportas", lambda r: r.fulfill(json={"to": "/tmp/example.als"}))
    page.route("**/api/stems/export", lambda r: (asked.append(r.request.post_data_json), r.fulfill(json=dict(
        dest="", als="", tracks=1, scenes=1, bars=8, sections=1, layout="session", effects=dict(mode="live"), lead=dict(note="Vocals: the voice as it is, its lead isn't made yet")))))
    page.click("#mxexport")
    page.wait_for_selector("#mxexgo:enabled")
    page.click("#mxexgo")
    page.wait_for_function("document.getElementById('toast').innerText.includes(\"Vocals: the voice as it is, its lead isn't made yet\")")
    assert asked[0]["sections"][0]["slots"]["vocals"]["lead"] is True


def test_saved_as_the_start_of_new_vocals_tracks_it_is_on_and_heard(lead):
    page, sv = lead()
    sv.made = True
    page.click(SWITCH)
    page.wait_for_function(f"{V}._lead==='on'&&!{V}._loading", timeout=30000)
    page.click('[data-mxrow="vocals"] [data-trmore]')
    page.click('.trmenu [data-mxkdsave="vocals"]')
    page.wait_for_function("document.getElementById('toast').innerText.includes('will start like this')")
    page.route("**/api/stems/pick", lambda r: r.fulfill(json=dict(part=part("vocals", 8))))
    try:
        page.click("#mxadd")
        page.click('[data-mxaddpick="vocals"]')
        page.wait_for_function("CRATE.MX.order.length===2&&(p=>p&&p.buf&&!p._loading&&p.lead===true&&p._lead==='on')(CRATE.MX.slots[CRATE.MX.order[1]])")
    finally:
        page.evaluate("CRATE.api('api/stems/kind_default_save',{kind:'vocals',data:null})")


def test_a_saved_tune_is_heard_on_a_new_vocals_track(fx):
    """The start saved for new Vocals tracks, with Tune on: the new track's loop is asked for tuned, and that one plays."""
    page = fx("vocals")
    page.click(".trdock [data-mxtune=vocals]")
    page.wait_for_function(f"(p=>p.tune&&!p._tunePoll&&p.buf&&!p._loading&&!p._tuning)({V})", timeout=60000)
    page.click('[data-mxrow="vocals"] [data-trmore]')
    page.click('.trmenu [data-mxkdsave="vocals"]')
    page.wait_for_function("document.getElementById('toast').innerText.includes('will start like this')")
    asked = []
    page.route("**/api/stems/pick", lambda r: r.fulfill(json=dict(part=part("vocals", 8))))
    page.route("**/api/stems/render", lambda r: (asked.append(r.request.post_data_json), r.continue_()))
    try:
        page.click("#mxadd")
        page.click('[data-mxaddpick="vocals"]')
        page.wait_for_function("CRATE.MX.order.length===2&&(p=>p&&p.tune&&p.buf&&!p._loading)(CRATE.MX.slots[CRATE.MX.order[1]])")
        page.wait_for_function("CRATE.MX.slots[CRATE.MX.order[1]]._key.includes('|t')")
        mine = [b for b in asked if b["bar0"] == 8]
        assert mine[-1]["tune"]["amt"] == 1
    finally:
        page.evaluate("CRATE.api('api/stems/kind_default_save',{kind:'vocals',data:null})")


def test_with_the_server_itself_the_lead_is_heard_seen_and_kept_under_the_tune_and_clean(fx, site, tmp_path_factory):
    """No stand-in: a made-up lead (330 Hz, where the voice hums 220) on the disk of the test's library."""
    import numpy as np
    import soundfile as sf

    from digitalcrate.mix.vclean import VCLEAN_V
    mine = f":{site.rstrip('/').rsplit(':', 1)[1]}/"                        # (other files' tests have such a library too: this server's is wanted)
    root = next(r for r in tmp_path_factory.getbasetemp().glob("beat1*") if mine in (r / "server.log").read_text())
    d = next(root.glob("lib/**/stems/t1"))
    f = d / f"vocals-clean{VCLEAN_V}.flac"
    y, sr = sf.read(d / "vocals.flac")
    t = np.arange(len(y)) / sr
    hum = .1 * np.sin(2 * np.pi * 330 * t) * (t < 40)
    sf.write(f, np.stack([hum, hum], 1).astype(np.float32), sr)
    try:
        page = fx("vocals")
        hz = f"(()=>{{const b={V}.buf,d=b.getChannelData(0);let n=0;for(let i=1;i<d.length;i++)if(d[i-1]<0&&d[i]>=0)n++;return Math.round(n/b.duration)}})()"
        assert page.evaluate(hz) == pytest.approx(220, abs=4)
        page.evaluate(f"window.PIC=CRATE.TR.song({V}.track,'vocals')")
        page.click(SWITCH)
        page.wait_for_function(f"{V}._lead==='on'&&!{V}._loading", timeout=30000)
        assert page.evaluate(hz) == pytest.approx(330, abs=4)
        assert page.evaluate(f"CRATE.TR.load({V}.track,'vocals',true).then(s=>!!s&&s!==PIC&&s.pk.length>0)") and page.locator(LINE).is_hidden()
        page.click(".trdock [data-mxclean=vocals]")                       # Clean, on the lead
        page.wait_for_function(f"{V}.cond===1&&{V}._lead==='on'&&!{V}._loading&&!{V}._cleaning")
        assert page.evaluate(hz) == pytest.approx(330, abs=4)
        page.evaluate("document.querySelector('[data-mxshot=vocals]').click()")          # and as a one-shot
        page.wait_for_function("CRATE.MX.roles.vocals==='oneshot'&&CRATE.MX.slots.vocals.buf&&!CRATE.MX.slots.vocals._loading")
        assert page.evaluate("CRATE.MX.slots.vocals.sample").endswith(":1") and page.evaluate(hz) == pytest.approx(330, abs=4)
        page = fx("vocals", tracks={"vocals": part("vocals", 21, lead=True)})             # saved with it on; bars where the lead is silent
        page.wait_for_function(f"{V}._lead==='quiet'")
        assert "Hardly any lead singer in these bars" in page.inner_text('[data-mxrow="vocals"]')
    finally:
        f.unlink()
