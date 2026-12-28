"""Sample Chops' pitch on the page (static/mx-choppitch.js): the song and a chop moved by hand, heard as they move, and kept; a mix from before it is saved
and asked for as it was."""
import pytest

from test_ui import _mixer, browser, page, site  # noqa: F401  (the browser fixtures, shared)

pytestmark = pytest.mark.ui

ID = "CRATE.MX.order.at(-1)"
P = f"CRATE.MX.slots[{ID}]"

# a part as it was before there was pitch
OLD = """()=>{const p=P;for(const k of Object.keys(p))if(k[0]!=='_')delete p[k];Object.assign(p,{stem:'schop',song:{track:901,bar0:0,k:1,semis:2,artist:'The Slow Ferries',title:'Tin Roof'},n:2,
 lines:[0,8,20,24,32,40,52,56,64,72,80,88,96,104,112,120],lay:['other','bass'],cutby:'chords',bar8:3,way:'loop',xfade:45,sbpm:null,brbpm:100,adsr:{a:5,d:200,s:70,r:120},
 braces:{chords:[{a:12.5,b:-40,ls:null,le:null},{a:0,b:null,ls:300,le:480}],eighths:[]},taps:[{s:0,j:0,len:2},{s:6,j:5,len:3},{s:20,j:12,len:1}],db:-2})}""".replace("p=P;", f"p={P};")


def chops(site, page):
    _mixer(site, page)
    page.click("#mxadd")
    page.click('#mxaddmodal [data-mxaddpick="schop"]')
    page.wait_for_function(f"{P}&&{P}._sm&&{P}._sm.buf&&{P}.taps", timeout=60000)


# what the page wrote and asked for before there was pitch, for that part (recorded then; %s: the shift to the mix's key)
WAS = '"song":{"track":901,"bar0":0,"k":1,"semis":%s,"artist":"The Slow Ferries","title":"Tin Roof"},"lines":[0,8,20,24,32,40,52,56,64,72,80,88,96,104,112,120],"lay":["other","bass"],"cutby":"chords","bar8":3,"braces":{"chords":[{"a":12.5,"b":-40,"ls":null,"le":null},{"a":0,"b":null,"ls":300,"le":480}],"eighths":[]},"way":"loop","xfade":45,"adsr":{"a":5,"d":200,"s":70,"r":120},"sbpm":null,"brbpm":100,"taps":[{"s":0,"j":0,"len":2},{"s":6,"j":5,"len":3},{"s":20,"j":12,"len":1}]'
SAVED = '{"stem":"schop","n":2,"k":1,"off":0,"ct":0,"trim":null,"warp":0,"fin":0,"fout":0,' + WAS + ',"db":-2,"mute":false,"lock":false,"eq":[0,0,0],"dly":0,"dt":"1/8","fb":0.35,"eqOn":true,"dlyOn":true,"rev":0,"revOn":true,"harm":null}'


def test_a_mix_from_before_is_saved_and_asked_for_as_it_was(site, page):
    chops(site, page)
    asked = []
    page.on("request", lambda r: asked.append(r.post_data) if r.url.endswith("/api/stems/schop") else None)
    page.evaluate(OLD)
    page.evaluate(f"(async()=>{{{P}._sm=null;await CRATE.mxSync()}})()")
    page.wait_for_function(f"{P}._sm&&{P}._sm.buf")
    page.wait_for_timeout(300)
    semis = page.evaluate(f"{P}.song.semis")
    assert asked == [f'{{"song":{{"track":901,"bar0":0,"k":1,"semis":{semis}}},"bpm":100}}']
    assert page.evaluate(f"JSON.stringify(JSON.parse(localStorage.getItem('dcStems')).slots[{ID}])") == SAVED % semis
    assert page.evaluate(f"JSON.stringify(BLEND.ask({P},0,'C').body)") == '{"bpm":100,"schop":{' + WAS % semis + "}}"
    assert page.evaluate(f"BLEND.schopSig({P})") == "{" + WAS % semis + "}"


# ---------------------------------------------------------------------------------------------- moved by hand
class Pieces:
    """What the page asks of the server for its moved chops. there: False for a server from before there were any."""

    def __init__(self, page):
        self.asked, self.there = [], True
        page.route("**/api/stems/schop", self.schop)

    def schop(self, route):
        b = route.request.post_data_json
        if "pieces" not in b:
            route.continue_()
            return
        self.asked.append(b)
        if self.there:
            route.continue_()
        else:
            route.fulfill(json=dict(urls={}, dur=1, lines=[]))         # (what it always said)


@pytest.fixture
def pg(site, browser):  # noqa: F811
    """The Mashup as it opens now, with Sample Chops chosen and its Pitch editor open."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
    p = ctx.new_page()
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto(site["base"] + "Browser.html?shell=2")
    p.wait_for_function("typeof S!=='undefined'&&document.querySelectorAll('#list .row').length>=3&&window.SHELL&&SHELL.ready", timeout=120000)
    p.evaluate("const b=document.getElementById('tabM');b.style.cssText='position:fixed;left:50%;top:50%;z-index:99;display:block!important';document.body.append(b)")
    p.pieces = Pieces(p)
    chops(site, p)
    p.evaluate("document.getElementById('tabM').style.display='none'")
    p.evaluate("CRATE.mxPlay(false)")
    p.evaluate(f"{P}.lines=[0,...Array.from({{length:15}},(_,i)=>16+7*i)];CRATE.mxSave()")   # (the first chop two bars long: it sounds while it is moved)
    p.click(f'[data-tredit="{p.evaluate(ID)}:pitch"]')
    p.wait_for_selector(".scpst")
    p.locator(".scpi").scroll_into_view_if_needed()
    p.wait_for_timeout(200)
    yield p
    ctx.close()
    assert not errors, errors


step = lambda pg, v: (lambda b: (b["x"] + b["width"] * (v + 7.5) / 15, b["y"] + b["height"] / 2))(pg.locator(".scpst").bounding_box())  # noqa: E731
slot = lambda pg: pg.evaluate(f"JSON.parse(localStorage.getItem('dcStems')).slots[{ID}]")  # noqa: E731
rate = lambda pg: pg.evaluate(f"{P}._sc&&{P}._sc.src.playbackRate.value")  # noqa: E731


def test_a_chop_is_heard_where_the_hand_moves_it_and_then_at_its_own_length(pg):
    pg.evaluate(f"CRATE.scView({ID},{P}).sel=0")
    x, y = step(pg, 2)
    pg.mouse.move(x, y)
    pg.mouse.down()                                                    # pressed: it sounds at once, at another speed
    pg.wait_for_function(f"{P}._sc&&Math.abs({P}._sc.src.playbackRate.value-2**(2/12))<.002&&{P}._sc.src.buffer==={P}._sm.buf||{P}._sc&&{P}._sc.src.buffer!=={P}._sm.buf")
    pg.wait_for_function(f"{P}._sc.src.buffer!=={P}._sm.buf&&{P}._sc.rate===1")   # held: it goes on in its piece once that is there
    assert pg.pieces.asked[-1]["pieces"][0][2] == 2 + pg.evaluate(f"{P}.song.semis") and pg.pieces.asked[-1]["lay"] == pg.evaluate(f"{P}._sm.on.split(',')")
    pg.mouse.move(*step(pg, 5), steps=4)
    pg.wait_for_function(f"{P}._sc.rate!==1||{P}._sc.have==={P}.song.semis+5")    # and bends on with the hand
    pg.mouse.up()
    assert slot(pg)["coff"] == {"chords": [5] + [0] * 15} and pg.inner_text(".scpad >> nth=0") .replace("\n", "").startswith("1") and "+5" in pg.inner_text(".scpad >> nth=0")
    n = len(pg.pieces.asked)
    pg.wait_for_function(f"!{P}._sc||CRATE.chopPitch.voice({P},0).rate===1")
    pg.locator(".scpad >> nth=0").click()                              # the next time it is pressed its piece is there
    assert pg.evaluate(f"{P}._sc.rate===1&&{P}._sc.src.buffer!=={P}._sm.buf") and len(pg.pieces.asked) <= n + 1
    pg.click(f'[data-scpm$=":tape"]')                                  # tape: the sixteen bars at another speed, nothing to make
    pg.locator(".scpad >> nth=0").click()
    assert pg.evaluate(f"{P}._sc.src.buffer==={P}._sm.buf") and abs(rate(pg) - 2 ** (5 / 12)) < .002 and slot(pg)["pm"] == "tape"
    pg.focus(".scpst")
    pg.keyboard.press("ArrowLeft")
    assert slot(pg)["coff"]["chords"][0] == 4
    pg.mouse.move(*step(pg, -6))                                       # Esc gives a drag up
    pg.mouse.down()
    pg.keyboard.press("Escape")
    pg.mouse.up()
    assert slot(pg)["coff"]["chords"][0] == 4 and pg.get_attribute(".scpst", "aria-valuenow") == "4"
    pg.wait_for_timeout(450)
    pg.mouse.dblclick(*step(pg, -6))                                   # twice: as recorded
    assert "coff" not in slot(pg)


def test_a_server_without_pieces_leaves_a_moved_chop_at_another_speed(pg):
    pg.pieces.there = False
    pg.mouse.click(*step(pg, 3))
    pg.wait_for_function("CRATE.chopPitch.none")
    pg.locator(".scpad >> nth=0").click()
    assert abs(rate(pg) - 2 ** (3 / 12)) < .002 and len(pg.pieces.asked) == 1


def test_the_song_bends_under_the_hand_and_its_sixteen_bars_follow(pg):
    slow = []
    pg.unroute("**/api/stems/schop")
    pg.route("**/api/stems/schop", lambda r: slow.append(r))           # (nothing comes back yet)
    fit = pg.evaluate(f"{P}.song.semis")
    pg.keyboard.down("1")
    pg.wait_for_function(f"!!{P}._sc")
    r = pg.locator('[data-v$=":sctrans"]').bounding_box()
    pg.mouse.move(r["x"] + r["width"] / 2, r["y"] + 5)
    pg.mouse.down()
    pg.mouse.move(r["x"] + r["width"] * (12 + 3) / 24, r["y"] + 5, steps=4)
    pg.wait_for_function(f"{P}._sc&&Math.abs({P}._sc.src.playbackRate.value-2**(3/12))<.003")   # heard before anything is made
    assert "trans" not in slot(pg)                                     # (nothing is kept while it is dragged)
    pg.mouse.up()
    done = []
    for _ in range(60):                                                # (one at a time, the newest as soon as the one before it has come)
        for q in slow[len(done):]:
            done.append(q.request.post_data_json["song"]["semis"])
            q.continue_()
        if done and done[-1] == fit + 3:
            break
        pg.wait_for_timeout(100)
    assert done[-1] == fit + 3 and len(done) <= 3
    pg.wait_for_function(f"{P}._sm.semis==={fit}+3&&{P}._sc.rate===1", timeout=20000)            # the key still down goes on in them, at their own speed
    pg.keyboard.up("1")
    pg.evaluate("CRATE.mxSync()")                                      # (the server counts them in what it says of the key: not twice here)
    pg.wait_for_timeout(800)
    assert slot(pg)["trans"] == 3 and slot(pg)["song"]["semis"] == fit
    assert pg.evaluate(f"[BLEND.ask({P},0,'C').body.schop.trans,CRATE.mxState().slots[{ID}+'~0'].off]") == [3, 3]


def test_pitch_goes_with_undo_snapshots_a_copy_and_the_tracks_history_and_the_die_leaves_it_with_its_song(pg):
    pg.mouse.click(*step(pg, 5))
    pg.wait_for_timeout(700)
    pg.evaluate(f"CRATE.TR.set({ID},'sctrans',-2);CRATE.TR.set({ID},'scct',30)")
    pg.wait_for_timeout(700)
    pg.click('[data-scpm$=":tape"]')
    got = lambda: {k: slot(pg).get(k) for k in ("trans", "ct", "coff", "pm")}  # noqa: E731
    want = dict(trans=-2, ct=30, coff={"chords": [5] + [0] * 15}, pm="tape")
    assert got() == want
    pg.wait_for_timeout(700)
    pg.click('[data-scpback]')
    assert got() == dict(want, coff=None)
    pg.evaluate("CRATE.mxUndo(-1)")                                    # undo and redo
    pg.wait_for_function(f"!!{P}.coff")
    assert got() == want
    pg.evaluate("CRATE.mxUndo(1)")
    pg.wait_for_function(f"!{P}.coff")
    pg.evaluate("CRATE.mxUndo(-1)")
    pg.wait_for_function(f"!!{P}.coff")
    pg.evaluate("BLEND.capture()")   # a snapshot with it
    pg.wait_for_timeout(200)
    sid = pg.evaluate(ID)
    assert all(pg.evaluate("s=>{const p=CRATE.MX.snaps[0].slots[s];return p&&[p.trans,p.ct,p.pm,p.coff.chords[0]]}", sid)[i] == v for i, v in enumerate([-2, 30, "tape", 5]))
    n = pg.evaluate("CRATE.MX.order.length")
    pg.evaluate("s=>{const b=document.createElement('button');b.dataset.mxdup=s;document.getElementById('list').append(b);b.click();b.remove()}", sid)   # Duplicate
    pg.wait_for_function(f"CRATE.MX.order.length==={n}+1")
    pg.wait_for_timeout(300)
    copy_ = pg.evaluate("s=>CRATE.MX.order.find(i=>i!==s&&CRATE.MX.slots[i]&&Array.isArray(CRATE.MX.slots[i].lines))", sid)
    pg.evaluate("i=>CRATE.TR.set(i,'sctrans',6)", copy_)               # the copy is its own
    both = pg.evaluate("a=>a.map(i=>{const p=CRATE.MX.slots[i];return [p.trans,p.ct,p.pm,p.coff.chords[0]]})", [sid, copy_])
    assert both == [[-2, 30, "tape", 5], [6, 30, "tape", 5]]
    other = 902 if pg.evaluate("s=>CRATE.MX.slots[s].song.track", sid) != 902 else 903
    pg.route("**/api/stems/pick", lambda r: r.fulfill(json=dict(part=dict(track=other, bar0=0, k=1, semis=0, artist="Ada Quill", title="Night Bus Home"))))
    pg.evaluate("s=>CRATE.mxRoll(s)", sid)                             # another song: its own pitch; how a moved chop plays stays
    pg.wait_for_function("([s,t])=>(p=>p.song.track===t&&p._sm&&p._sm.buf&&p.lines.length===16)(CRATE.MX.slots[s])", arg=[sid, other], timeout=30000)
    assert pg.evaluate("s=>(p=>[p.trans,p.ct||0,p.coff,p.pm])(CRATE.MX.slots[s])", sid) == [None, 0, None, "tape"]
    pg.locator(f'[data-mxhist="{sid}:-1"]').first.click()              # back to the song: its pitch with it
    pg.wait_for_function("s=>!!CRATE.MX.slots[s].coff", arg=sid)
    assert pg.evaluate("s=>(p=>[p.trans,p.ct,p.coff.chords[0]])(CRATE.MX.slots[s])", sid) == [-2, 30, 5]


def test_the_live_set_offers_playable_chops_for_sample_chops_alone(pg):
    pg.evaluate("document.getElementById('mxexport').click()")
    pg.wait_for_selector("#mxexsk")
    assert pg.locator("#mxexsk option").all_inner_texts() == ["Sample Chops as audio", "Sample Chops as playable chops"]


def test_one_chop_is_played_on_all_the_keys_and_recorded_with_its_notes(pg):
    sid = pg.evaluate(ID)
    pg.evaluate(f"CRATE.scView({ID},{P}).sel=0;{P}.taps=[]")
    pg.click('[data-scpkeys$=":notes"]')
    assert pg.locator(".scpad").count() == 16 and pg.inner_text(".scpad.sel").split() == ["R", "0"]       # itself on the eighth
    assert len({round(pg.locator(".scpi>.trdev").nth(i).bounding_box()["y"]) for i in range(4)}) == 1     # (its four cards in one row)
    notes = pg.evaluate(f"CRATE.chopPitch.keysFor({P},0)")
    pg.wait_for_function(f"CRATE.chopPitch.PIECES.size>=15&&[...CRATE.chopPitch.PIECES.values()].every(x=>x.buf)", timeout=20000)
    fit = pg.evaluate(f"{P}.song.semis")
    assert sorted(x[2] for x in pg.pieces.asked[-1]["pieces"]) == [fit + d for d in notes if d]
    pg.keyboard.down("a")                                              # the ninth key: a note above
    got = pg.evaluate(f"(v=>[v.j,v.d,v.rate,v.have])({P}._sc)")
    assert got == [0, notes[8], 1, fit + notes[8]]
    pg.wait_for_function("document.querySelector('.scpad.on')?.dataset.scnkey==='8'")
    pg.keyboard.up("a")
    pg.locator('[data-scnkey="2"]').click()                            # and a pad
    assert pg.evaluate(f"{P}._sc.d") == notes[2]
    pg.click(f'[data-screc="{sid}"]')
    pg.wait_for_function("CRATE.MX.on&&CRATE.MX.scRec")
    pg.wait_for_timeout(400)
    pg.keyboard.down("a")
    pg.wait_for_timeout(300)
    pg.keyboard.up("a")
    assert [(n["j"], n.get("d")) for n in slot(pg)["taps"]] == [(0, notes[8])]
    assert pg.inner_text(".scnt") == f"{'+' if notes[8] > 0 else '−'}{abs(notes[8])}"
    pg.wait_for_function(f"{P}._sc&&{P}._sc.d==={notes[8]}&&{P}._sc.rate===1&&CRATE.MX.on", timeout=8000)     # the lane plays it so
    pg.evaluate("CRATE.mxPlay(false)")
    assert pg.evaluate(f"BLEND.ask({P},0,'C').body.schop.taps[0].d") == notes[8]
    pg.click('[data-scpkeys$=":"]')
    pg.keyboard.down("a")
    assert pg.evaluate(f"[{P}._sc.j,{P}._sc.d]") == [8, 0]             # sixteen chops again
    pg.keyboard.up("a")
