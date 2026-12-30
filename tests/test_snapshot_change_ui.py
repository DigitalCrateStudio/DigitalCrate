"""Going to another snapshot while the mix plays, for every kind of track: what it plays on the bar line is there, on the line, though the server
answers nothing once the snapshot is in, and nothing of the old one sounds there. The same after an undo. What is started, and when, is written down
in the page as it is scheduled, so nothing is measured in the sound. Nothing is heard: the browser is muted."""
import pytest

from test_explore_ui import LOOP, PAD, S
from test_mashup_beat1_ui import opened, part, site  # noqa: F401

pytestmark = pytest.mark.ui
KIND = {                                                                           # a track that plays on these 16ths of a bar
    "rack": lambda *s: dict(stem="rack", n=1, every=1, pads=[PAD("kick", list(s))]),
    "oneshot": lambda *s: dict(stem="oneshot", sample=S, dur=.4, n=1, every=1, steps=list(s), db=0),
    "pad": lambda *s: dict(stem="pad", sample=S, dur=2, n=1, every=1, steps=list(s), hold=True, db=0),
    "shifted": lambda *s: dict(stem="oneshot", sample=S, dur=.4, n=1, every=1, steps=list(s), pr=[[0, 16, 3]], db=0),
    "skip": lambda *s: {"stem": "skip", "from": "other", "loops": [LOOP(4 + s[0])], "n": 1, "res": 16, "seq": [0 if k >= s[0] else -1 for k in range(16)]},
    "schop": lambda *s: dict(stem="schop", song=dict(track=1, bar0=s[0] // 4, k=1, semis=0, artist="Test", title="Late one"), lines=[], lay=["drums", "bass", "vocals", "other"],
                             cutby="eighths", braces=dict(chords=[], eighths=[]), way="shot", xfade=20, adsr=dict(a=2, d=200, s=100, r=60), brbpm=120, n=1,
                             taps=[dict(s=k, j=0, len=2) for k in s]),
    "drums": lambda *s: part("drums", 4 + s[0]),
}
ROLE = dict(shifted="oneshot")
# every start of a sound: its second, whether it is the shifted one, and the second it is stopped at
LOG = """()=>{window.LOG=[];const P=AudioBufferSourceNode.prototype,a=P.start,z=P.stop;
  P.start=function(t,...x){if(t)LOG.push(this._l={t,buf:this.buffer,node:this,end:Infinity});return a.call(this,t,...x)};P.stop=function(t,...x){if(this._l)this._l.end=t||AudioContext.currentTime;return z.call(this,t,...x)}}"""
NEAR = "(at,d=.003)=>LOG.filter(x=>Math.abs(x.t-at)<=d&&x.end>x.t+.002).length"


def snap(kind, *steps):
    return dict(order=["a"], roles={"a": ROLE.get(kind, kind)}, slots={"a": KIND[kind](*steps)}, duck={})


@pytest.fixture
def play(opened):
    def go(first, second, bpm=120):
        page = opened(dict(v=5, bpm=bpm, key="C", master={"on": False}, glue={"on": False}, sel=0, snaps=[first, second], **{k: first[k] for k in ("order", "roles", "slots")}))
        page.set_default_timeout(20000)
        page.wait_for_timeout(800)
        page.evaluate(LOG)
        page.asked, page.held, page.shut = [], [], False

        def take(route):
            page.asked.append(route.request.url.rsplit("/", 1)[1])
            page.held.append(route) if page.shut else route.continue_()
        for what in ("info", "render", "oswarp", "schop", "vchop"):
            page.route(f"**/api/stems/{what}", take)
        page.click("#mxplay")
        page.wait_for_timeout(600)
        return page
    return go


def change(page, k, shut=True):
    """To snapshot k; shut: from the moment it is in, the server answers nothing. -> its first bar line, in the page's seconds"""
    page.evaluate("""([k,shut])=>{const M=CRATE.MX,f=window.fetch;window.ASKED=[];window.IN=false;let sel=M.snapSel;
      Object.defineProperty(M,'snapSel',{configurable:true,enumerable:true,get:()=>sel,set:v=>{Object.defineProperty(M,'snapSel',{configurable:true,writable:true,enumerable:true,value:v});
        if(shut)window.fetch=(u,...a)=>/stems\\/(info|render|oswarp|schop|vchop)/.test(''+u)?(ASKED.push(''+u),new Promise(r=>setTimeout(()=>r(f(u,...a)),1500))):f(u,...a);window.IN=true}});
      document.querySelector(`[data-sn="${k}"]`).click()}""", [k, shut])
    page.wait_for_function("window.IN")
    t0 = page.evaluate("CRATE.MX.t0")
    page.wait_for_function("t=>AC.currentTime>t+.35", arg=t0)
    return t0


@pytest.mark.parametrize("kind", KIND)
def test_what_a_snapshot_starts_with_is_there_whatever_the_server_does(play, kind):
    page = play(snap(kind, 4), snap(kind, 0))
    t0 = change(page, 1)
    assert page.evaluate(f"t=>({NEAR})(t)", t0) == 1, page.evaluate("[ASKED,CRATE.MX.t0,LOG.map(x=>+(x.t-CRATE.MX.t0).toFixed(3))]")
    if kind == "shifted":                                                          # (its note is the shifted one, not the sample played faster)
        assert page.evaluate("CRATE.MX.slots.a.abufs[3].buf===LOG.find(x=>Math.abs(x.t-CRATE.MX.t0)<.003).buf")


@pytest.mark.parametrize("kind", ["rack", "oneshot", "schop", "skip"])
def test_nothing_of_the_old_snapshot_sounds_on_the_new_ones_line(play, kind):
    page = play(snap(kind, 0), snap(kind, 4), bpm=113)                              # (a tempo at which every change comes at another moment of the clock)
    for i in range(6):
        t0 = change(page, 1 - i % 2, shut=False)
        if kind != "skip":                                                         # (a slicer's layer runs all the time, and is let through where it plays)
            assert page.evaluate(f"t=>({NEAR})(t)", t0) == i % 2, (i, page.evaluate("LOG.map(x=>+(x.t-CRATE.MX.t0).toFixed(3)).filter(x=>Math.abs(x)<1)"))
        if kind in ("skip", "schop"):                                              # what still ran goes away there
            assert page.evaluate("t=>LOG.filter(x=>x.t<t-.01).every(x=>Math.min(x.end,x.node.loop?Infinity:x.t+x.buf.duration)<t+.12)", t0), i


@pytest.mark.parametrize("kind", ["rack", "oneshot", "skip"])
def test_an_undo_leaves_what_plays_playing(play, kind):
    page = play(snap(kind, 0, 4, 8, 12), snap(kind, 4))
    page.evaluate("CRATE.MX.slots.a.db=-9;CRATE.mxSave()")
    page.wait_for_timeout(700)
    page.shut = True                                                               # the server says nothing from here on
    page.evaluate("window.T1=AC.currentTime;window.V=CRATE.MX.slots.a._sk?.[0]")
    page.click("#mxundo")
    page.wait_for_function("CRATE.MX.slots.a.db!==-9")
    page.wait_for_timeout(2600)
    if kind == "skip":                                                             # one voice that goes on, not a new one
        assert page.evaluate("!!V&&CRATE.MX.slots.a._sk[0]===V")
    else:
        beat = page.evaluate("[CRATE.MX.t0,T1,LOG.map(x=>x.t)]")
        due = [beat[0] + .5 * k for k in range(200) if beat[1] + .3 < beat[0] + .5 * k < beat[1] + 2.4]
        assert len(due) >= 3 and all(sum(abs(t - d) < .003 for t in beat[2]) == 1 for d in due), (due, beat[2])
    page.shut = False
    for r in page.held:
        r.abort()


@pytest.mark.parametrize("kind", ["rack", "oneshot"])
def test_a_hit_that_is_past_stays_out(play, kind):
    """The page held up for .7 s (a heavy redraw): what was due meanwhile is not played afterward, off the beat."""
    page = play(snap(kind, *range(16)), snap(kind, 4))
    page.evaluate("()=>{const t=performance.now();while(performance.now()-t<700);}")
    page.wait_for_timeout(900)
    off = page.evaluate("LOG.map(x=>{const s=.125,d=((x.t-CRATE.MX.t0)%s+s)%s;return Math.min(d,s-d)})")
    assert len(off) > 8 and max(off) < .026 and sum(x > .003 for x in off) <= 1, sorted(off)[-6:]
