"""The page's other frame (static/shell.js), in a real browser on test_ui.py's throwaway library.

The census first: every control the page offers on a sample of each kind and in each of its views, found by clicking
through the frame it has without the switch, is written down here (CENSUS); the same controls must be reachable, by
clicks, in the other one. A control that changed its name is fine; one that cannot be reached fails.

    pytest --ui tests/test_shell_ui.py
"""
import json
import subprocess
import sys
import time

import pytest

from test_ui import _mixer, browser, site  # noqa: F401  (the fixtures, and a mixer with a part in each slot)

pytestmark = pytest.mark.ui

# what the library of test_ui.py lacks: a tonal loop, a sample with variations, and a held pad with a seamless loop inside it
EXTRA = r'''
import shutil
from digitalcrate import config as C
from digitalcrate.db import connect
con = connect()
tonal = [dict(r) for r in con.execute("SELECT * FROM samples WHERE category != 'Percussion' AND kind = 'free' ORDER BY category, start DESC")]  # (never by id: it differs run to run)
def copy(r, sid, **new):
    rel = "Extra/" + sid + ".wav"
    (C.LIB_ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(C.LIB_ROOT / r["path"], C.LIB_ROOT / rel)
    n = dict(r, id=sid, path=rel, **new)
    con.execute(f"INSERT INTO samples ({','.join(n)}) VALUES ({','.join('?' * len(n))})", list(n.values()))
copy(tonal[0], "tonloop", kind="loop", subtype="Loops", bpm=95.0, bars=2, start=374.0, dur=5.05, quality=0.9)
copy(tonal[0], "tonvari", start=12.0, quality=0.8)
for k, name in enumerate(("micro", "freeze"), 1):
    rel = f"_Variants/tonvari_{k:02d}_{name}.wav"
    (C.LIB_ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(C.LIB_ROOT / tonal[0]["path"], C.LIB_ROOT / rel)
    con.execute("INSERT INTO variants (sample_id, idx, technique, chain, path) VALUES (?,?,?,?,?)", ("tonvari", k, name, "a chain", rel))
p = tonal[-1]
con.execute("UPDATE samples SET loop_start=?, loop_end=?, loop_xf=0.05, loop_q=1 WHERE id=?", (0.3 * p["dur"], 0.8 * p["dur"], p["id"]))
con.commit()
print("EXTRA OK")
'''


def add_extra(env):
    r = subprocess.run([sys.executable, "-c", EXTRA], env=env, capture_output=True, text=True)
    assert "EXTRA OK" in r.stdout, r.stderr[-2000:]
    r = subprocess.run([sys.executable, "-m", "digitalcrate", "build"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]


@pytest.fixture(scope="module")
def lib(site):  # noqa: F811
    add_extra(site["env"])
    return site


def open_page(browser, base, shell, size=(1440, 810)):  # noqa: F811
    ctx = browser.new_context(viewport={"width": size[0], "height": size[1]})
    # (the editor's plugin menu shows on a Mac with audio plugins only: one here, so its place is checked on any machine)
    ctx.route("**/api/plugins", lambda r: r.fulfill(json=[{"path": "/none/Echo.vst3", "name": "Echo", "format": "VST3"}]))
    pg = ctx.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(f"{e} | {' < '.join((e.stack or '').splitlines()[1:4])}"))
    pg.goto(base + f"Browser.html?shell={shell}")
    pg.wait_for_function("typeof S!=='undefined'&&document.querySelectorAll('#list .row').length>=3&&TASTE.loaded&&P_READY" + ("&&SHELL.ready" if shell == 2 else ""), timeout=60000)
    return pg


@pytest.fixture
def page(lib, browser):  # noqa: F811
    pg = open_page(browser, lib["base"], 2)
    yield pg
    pg.context.close()
    assert not pg.errors, pg.errors


# ------------------------------------------------------------------------------- what an import makes, in every place of Import

def test_import_asks_what_to_make_of_a_song_wherever_it_starts(page):
    """The same choice under a link, a file or a folder, under your own songs and in Scout; and older songs so many at a time, with what that costs."""
    page.click("#shtop [data-sh=import]")
    page.click(".sh-pane [data-shsub=add]")
    page.wait_for_function("/ min/.test(document.querySelector('#shplace [data-imcost=samples]')?.textContent)", timeout=30000)
    assert page.is_checked("#shplace [name=imwhat][value=all]") and page.is_visible("#srcIn") and page.is_visible("#srcGo")
    page.click("#shplace .im label:has([value=samples])")
    page.click(".sh-pane [data-shsub=music]")
    f = page.frame_locator("iframe.sh-frame")
    f.locator(".im label").first.wait_for(timeout=30000)
    assert f.locator("[name=imwhat][value=samples]").is_checked()
    f.locator(".im label").first.click()
    page.click(".sh-pane [data-shsub=analysis]")
    row = f.locator("#tasks > .row").first
    row.locator("#readycost").wait_for(timeout=60000)
    assert " GB free" in row.locator("#readycost").inner_text() and row.locator("[data-task=ready]").inner_text().startswith("Start ")
    page.click(".sh-pane [data-shsub=Y]")
    page.wait_for_selector("[data-immenu]", state="attached", timeout=30000)
    page.click(".ytwrap .sh-pick:has-text('All that any tool needs')")
    page.click(".sh-menu button:has-text('Samples only')")
    assert page.input_value("[data-immenu]") == "samples" and page.evaluate("IMPORTS.what()") == "samples"


# ------------------------------------------------------------------------------------------- which layout opens

def test_the_plain_address_opens_the_new_layout_and_a_choice_of_the_earlier_one_is_kept(lib, browser):  # noqa: F811
    ctx = type(browser).new_context.plain(browser, viewport={"width": 1440, "height": 810})  # (as a new user's browser)
    pg = ctx.new_page()
    listed = "typeof S!=='undefined'&&document.querySelectorAll('#list .row').length>=3"
    new = lambda: pg.evaluate("document.body.classList.contains('sh2')")  # noqa: E731
    for address, want in (("", True), ("?shell=1", False), ("", False), ("?shell=2", True), ("", True)):
        pg.goto(lib["base"] + address)
        pg.wait_for_function(listed + ("&&window.SHELL&&SHELL.ready" if want else ""), timeout=60000)
        assert new() is want, address
    ctx.close()


def test_the_earlier_layout_is_never_seen_on_the_way_to_the_new_one(lib, browser):  # noqa: F811
    ctx = type(browser).new_context.plain(browser, viewport={"width": 1440, "height": 810})
    ctx.add_init_script("""window.__seen=[];(function look(){const a=document.getElementById('app');
        if(a&&getComputedStyle(a).visibility==='visible')__seen.push(document.body.classList.contains('sh2'));requestAnimationFrame(look)})()""")
    pg = ctx.new_page()
    pg.route("**/studio/shell.js", lambda r: (time.sleep(0.4), r.continue_()))  # (a slow load: many frames before the script)
    pg.goto(lib["base"])
    pg.wait_for_function("window.SHELL&&SHELL.ready&&__seen.length>5", timeout=60000)
    assert pg.evaluate("__seen.every(x=>x)")
    pg.route("**/studio/shell.js", lambda r: r.abort())  # without its script the page is still there
    pg.goto(lib["base"])
    pg.wait_for_function("getComputedStyle(document.getElementById('app')).visibility==='visible'&&document.querySelectorAll('#list .row').length>=3", timeout=60000)
    ctx.close()


# ---------------------------------------------------------------------------------------------------- the census

KINDS = {  # a sample of each kind that has controls of its own
    "loop": "s[F.kind]==='loop'&&s[F.cat]!=='Percussion'&&s[F.cam]&&!D.variants[i]",
    "held": "s[F.kind]!=='loop'&&s[F.cam]&&CRATE.LOOPS[i]",
    "drum loop": "s[F.kind]==='loop'&&s[F.cat]==='Percussion'",
    "drum hit": "s[F.kind]==='oneshot'&&s[F.cat]==='Percussion'",
    "variations": "D.variants[i]",
    "takes": "CRATE.takesOf(i).length>1",
}
# a control's name: its id, else its data- attributes, else what it says
SEEN = r"""()=>{const out=new Set(),vis=e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width>0&&r.height>0&&c.visibility!=='hidden'&&c.display!=='none'};
 const name=e=>{const d=Object.keys(e.dataset).filter(k=>!/^sh(?!ow)/.test(k)&&!['armed','playing','i','fid','flabel','nid','colp','d','fine','start','end','k','tlabel','kiti','from'].includes(k)).sort();
  const k=e.id?'#'+e.id:d.length?`[${d.map(x=>['rel','favview'].includes(x)?`${x}=${e.dataset[x]}`:x).join(' ')}]`:e.tagName.toLowerCase()+' '+(e.textContent||e.placeholder||e.type||'').trim().slice(0,24);
  return k==='[v]'?`${e.closest('[id]').id} [v]`:k};
 document.querySelectorAll('button,input,select,textarea,summary,a[href],[role=button],[role=switch],[role=spinbutton],.sh-list,[data-pad],[data-c],[data-takes],canvas').forEach(e=>{if(e.shProxy&&vis(e.shProxy))out.add(name(e));if(!vis(e)||e.closest('#toast'))return;
  out.add(name(e));if(e.shReal)[e.shReal,...e.shAlso||[]].forEach(x=>out.add(name(x)))});  // (a menu or a number of the new frame stands for the page's own select or slider)
 return [...out].sort()}"""


def seen(pg):
    return set(pg.evaluate(SEEN))


def index_of(pg, cond):
    i = pg.evaluate(f"S.findIndex((s,i)=>{cond})")
    assert i >= 0, cond
    return i


TOOLS = {"#edopen": "#editor:has(#tnkey):has(#fxp):has(#sgbtn)", "#padsopen": "#pdsave", "#midiopen": "#midibox canvas", "#chordsopen": "#chordbox .chopt", "#whybtn": "#whybox b"}


def walk_old(pg):
    """{where: the controls there}, by clicking through the frame the page has without the switch."""
    got = {"rest": seen(pg)}
    pg.click("#cats button:nth-child(2)")
    got["rest"] |= seen(pg)
    pg.click("#cats button:nth-child(1)")
    for kind, cond in KINDS.items():
        i = index_of(pg, cond)
        pg.evaluate(f"select({i},'list')")
        pg.wait_for_timeout(300)
        at = seen(pg)
        for b, ready in TOOLS.items():
            if pg.locator(b).count():
                pg.click(b)
                pg.wait_for_selector(ready, timeout=60000)
                pg.wait_for_timeout(200)
                at |= seen(pg)
                pg.click(b)
        pg.click("#detail [data-rel=song]")
        at |= seen(pg)
        pg.click("#detail [data-rel=go]")
        got[kind] = at - got["rest"]
    pg.evaluate("deselect()")
    for t in "AKFRCGY":
        pg.evaluate(f"CRATE.setTab('{t}')")
        pg.wait_for_timeout(700)
        got["tab " + t] = seen(pg)
        if t == "F":
            for v in ("sets", "cols", "list"):
                pg.click(f"[data-favview={v}]")
                pg.wait_for_timeout(400)
                got["tab F"] |= seen(pg)
        got["tab " + t] -= got["rest"]
    pg.evaluate("CRATE.setTab('S')")
    for b in ("#refbtn", "#mybtn", "#addsrc", "#expbtn", "#midibtn", "#mcbtn"):
        pg.click(b)
        pg.wait_for_timeout(300)
        got["dialog " + b] = seen(pg) - got["rest"]
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(100)
    pg.evaluate(f"CRATE.skAdd({index_of(pg, KINDS['held'])})")
    pg.wait_for_function("SK.lanes[0]&&SK.lanes[0].state==='ok'", timeout=60000)
    pg.click("[data-skmore='0']")
    got["sketch"] = seen(pg) - got["rest"]
    pg.evaluate("window.CRATE.skStop();SK.lanes=[];localStorage.removeItem('atlasSketchDraft')")
    return {k: sorted(v) for k, v in got.items()}


# every control the frame without the switch offers, and where (walk_old wrote it, 23 December 2026)
CENSUS = {
    'rest': '''
        #addsrc | #bmax | #bmin | #clrkey | #expbtn | #grp | #half | #mcbtn | #midibtn | #mybtn | #nbr | #pjbpm | #pjkey
        | #pjlink | #pjlt | #pjon | #q | #quitbtn | #refbtn | #search | #setbtn | #since | #skbtn | #sndbtn | #sort |
        #stop | #tabA | #tabC | #tabF | #tabG | #tabK | #tabM | #tabP | #tabR | #tabS | #tabT | #tabY | #wsel | [c] |
        [col] | [ex] | [fav] | [help] | [nope] | [play] | [sk] | [takes] | [xp] | cats [v] | genres [v] | kinds [v] |
        moods [v] | subsBox [v]''',
    'loop': '''
        #chbass | #chblvl | #chlvl | #chordsopen | #chpad | #chstop | #dclose | #dragpad | #edall | #edbars | #edc |
        #eddown | #edfi | #edfm | #edfo | #edloop | #edname | #edopen | #edpi | #edplay | #edprev | #edreset | #edrev |
        #edsave | #edsnap | #edst | #edtape | #edtone | #edup | #edxf | #edzoom | #fxp | #midiopen | #mxosadd |
        #padsopen | #pdbars | #pdclr | #pdmono | #pdname | #pdplay | #pdq | #pdrack | #pdrec | #pdsave | #playit | #rcat
        | #reveal | #roll | #rsub | #sgbtn | #tndet | #tndri | #tnkey | #tnspd | #tnstr | #whybtn | #xpname | [chmidi] |
        [chplay] | [chsk] | [del] | [delsong] | [gcat] | [go] | [pad] | [pair] | [rel=go] | [rel=song] | [savepair] |
        [showt2] | a ⇩ .mid | button ⇩ .mid''',
    'held': '''
        #chbass | #chblvl | #chlvl | #chordsopen | #chpad | #chstop | #dclose | #dragpad | #edall | #edc | #eddown |
        #edfi | #edfm | #edfo | #edloop | #edname | #edopen | #edpi | #edplay | #edprev | #edreset | #edrev | #edsave |
        #edsnap | #edst | #edtape | #edtone | #edup | #edxf | #edzoom | #fxp | #holdit | #midiopen | #padsopen | #pdbars
        | #pdclr | #pdmono | #pdname | #pdplay | #pdq | #pdrack | #pdrec | #pdsave | #playit | #rcat | #reveal | #roll |
        #rsub | #sgbtn | #tkall | #tndet | #tndri | #tnkey | #tnspd | #tnstr | #whybtn | #xpname | [chmidi] | [chplay] |
        [chsk] | [del] | [delsong] | [gcat] | [go] | [pad] | [pair] | [rel=go] | [rel=song] | [savepair] | [showt2] | a
        ⇩ .mid | button ⇩ .mid''',
    'drum loop': '''
        #dclose | #dragpad | #edall | #edbars | #edc | #eddecay | #eddown | #eddrive | #edfi | #edfm | #edfo | #edloop |
        #edlow | #edname | #edopen | #edpi | #edplay | #edprev | #edpunch | #edreset | #edrev | #edsave | #edsnap |
        #edst | #edtape | #edtone | #edup | #edxf | #edzoom | #fxp | #padsopen | #pdbars | #pdclr | #pdmono | #pdname |
        #pdplay | #pdq | #pdrack | #pdrec | #pdsave | #rcat | #reveal | #rsub | #sgbtn | #sliceit | #tndet | #tndri |
        #tnkey | #tnspd | #tnstr | #whybtn | #xpname | [del] | [delsong] | [gcat] | [go] | [pad] | [pair] | [rack rname]
        | [rel=go] | [rel=song] | [savepair] | [showt2]''',
    'drum hit': '''
        #dclose | #dragpad | #edall | #edc | #eddecay | #eddown | #eddrive | #edfi | #edfm | #edfo | #edloop | #edlow |
        #edname | #edopen | #edpi | #edplay | #edprev | #edpunch | #edreset | #edrev | #edsave | #edsnap | #edst |
        #edtape | #edtone | #edup | #edxf | #edzoom | #fxp | #kitaround | #mxosadd | #padsopen | #pdbars | #pdclr |
        #pdmono | #pdname | #pdplay | #pdq | #pdrack | #pdrec | #pdsave | #rcat | #reveal | #rsub | #sgbtn | #tkall |
        #tndet | #tndri | #tnkey | #tnspd | #tnstr | #whybtn | #xpname | [del] | [delsong] | [gcat] | [go] | [pad] |
        [pair] | [rack rname] | [rel=go] | [rel=song] | [savepair] | [showt2]''',
    'variations': '''
        #chbass | #chblvl | #chlvl | #chordsopen | #chpad | #chstop | #dclose | #dragpad | #edall | #edc | #eddown |
        #edfi | #edfm | #edfo | #edloop | #edname | #edopen | #edpi | #edplay | #edprev | #edreset | #edrev | #edsave |
        #edsnap | #edst | #edtape | #edtone | #edup | #edxf | #edzoom | #fxp | #holdit | #midiopen | #padsopen | #pdbars
        | #pdclr | #pdmono | #pdname | #pdplay | #pdq | #pdrack | #pdrec | #pdsave | #playit | #rcat | #reveal | #roll |
        #rsub | #sgbtn | #tkall | #tndet | #tndri | #tnkey | #tnspd | #tnstr | #whybtn | #xpname | [chmidi] | [chplay] |
        [chsk] | [del] | [delsong] | [gcat] | [go] | [pad] | [pair] | [rel=go] | [rel=song] | [savepair] | [showt2] |
        [vk vp] | a ⇩ .mid | button ⇩ .mid''',
    'takes': '''
        #chbass | #chblvl | #chlvl | #chordsopen | #chpad | #chstop | #dclose | #dragpad | #edall | #edc | #eddown |
        #edfi | #edfm | #edfo | #edloop | #edname | #edopen | #edpi | #edplay | #edprev | #edreset | #edrev | #edsave |
        #edsnap | #edst | #edtape | #edtone | #edup | #edxf | #edzoom | #fxp | #holdit | #midiopen | #padsopen | #pdbars
        | #pdclr | #pdmono | #pdname | #pdplay | #pdq | #pdrack | #pdrec | #pdsave | #playit | #rcat | #reveal | #roll |
        #rsub | #sgbtn | #tkall | #tndet | #tndri | #tnkey | #tnspd | #tnstr | #whybtn | #xpname | [chmidi] | [chplay] |
        [chsk] | [del] | [delsong] | [gcat] | [go] | [pad] | [pair] | [rel=go] | [rel=song] | [savepair] | [showt2] | a
        ⇩ .mid | button ⇩ .mid''',
    'tab A': '''
        #aq | #asort | [aall] | [aopen] | [jump]''',
    'tab K': '''
        #kitnew''',
    'tab F': '''
        [favview=cols] | [favview=list] | [favview=sets]''',
    'tab R': '''
        [showt]''',
    'tab C': '''
        #crnew | [crmix]''',
    'tab G': '''
        #galc''',
    'tab Y': '''
        #ytauto | #ytgo | #ytn | #ytq | #ytsk | [ytmode] | [ytp]''',
    'dialog #refbtn': '''
        #refGo | #refIn | [close]''',
    'dialog #mybtn': '''
        #myGo | #myIn | #myfile | [close]''',
    'dialog #addsrc': '''
        #srcGo | #srcIn | [close]''',
    'dialog #expbtn': '''
        #expConf | #expGo | #expMidi | #expName | #expRack | [close]''',
    'dialog #midibtn': '''
        #midireset | [audiobuf] | [midilearn] | button done''',
    'dialog #mcbtn': '''
        #mcfile | #mcgo | #mcpath | #mcrefadd | #mcrefpath | #mcx''',
    'sketch': '''
        #skals | #skarr | #skbars | #skbounce | #skbpm | #skclear | #skexp | #skhide | #skname | #skplay | #skredo |
        #sksave | #sksec | #skstems | #sktap | #skundo | [go] | [skbpm] | [ske] | [skfi] | [skfo] | [skhold] | [skmore]
        | [sknat] | [sknudge] | [sko] | [sks] | [skv] | [skw] | [skx]''',
}
CENSUS = {k: set(" ".join(v.split()).split(" | ")) for k, v in CENSUS.items()}


@pytest.fixture(scope="module")
def old_walk(lib, browser):  # noqa: F811
    pg = open_page(browser, lib["base"], 1)
    got = walk_old(pg)
    assert not pg.errors, pg.errors
    assert not pg.evaluate("document.body.classList.contains('sh2')")
    pg.context.close()
    return got


@pytest.mark.parametrize("where", list(CENSUS))
def test_the_census_holds_on_the_frame_without_the_switch(old_walk, where):
    assert not sorted(CENSUS[where] - {" ".join(x.split()) for x in old_walk[where]})


# ---------------------------------------------------------------------------------- the same census, on the new frame

NOW = {  # a control that has another name now, or that another one does the work of
    "#tabS": "View: List", "#tabA": "View: Songs", "#tabC": "View: Crate", "#tabG": "View: Map", "#tabR": "Sort: Newest first", "#tabK": "place: sketches", "#tabM": "place: mashup",
    "#tabP": "in: running", "#tabT": "in: taste", "#tabY": "in: Y", "#setbtn": "in: folders", "#addsrc": "in: add", "#mcbtn": "place: check", "#midibtn": "in: midi", "[favview=list]": "#tabF", "[favview=sets]": "jump: sets",
    "[favview=cols]": "jump: cols", "[rel=go]": "[gcat rel=go]", "#dclose": "close", "#mcx": "place: library", "button ⇩ .mid": "button Download .mid", "a ⇩ .mid": "a Download .mid", "button done": "place: library",
    "#refIn": "way: ref", "#refGo": "way: find", "#myIn": "way: my", "#myGo": "way: find", "[close]": "place: library", "[crmix]": "[cat of the crate]",
}
WORDS_OF = """()=>[...document.querySelectorAll('[data-sh],[data-shsub],[data-shjump],#refbtn.sh-on,#mybtn.sh-on,.sh-cats2 [data-shcat]')].filter(e=>e.getBoundingClientRect().width).map(e=>{const k=e.dataset.sh||'',s=e.dataset.shsub;
 return s?'in: '+s:e.dataset.shjump?'jump: '+e.dataset.shjump:e.dataset.shcat!=null?(st.tab==='C'?'[cat of the crate]':''):e.id==='refbtn'?'way: ref':e.id==='mybtn'?'way: my':k==='find'?'way: find':['library','sketches','mashup','import','check','settings'].includes(k)?'place: '+k:k==='prev'?'close':k})"""


def seen_new(pg):
    return {" ".join(x.split()) for x in pg.evaluate(SEEN)} | set(pg.evaluate(WORDS_OF))


def menu(pg, button, name):
    pg.click(button)
    got = {f"{name}: {t}" for t in pg.eval_on_selector_all(".sh-menu button>span", "l=>l.map(e=>e.textContent)")} | seen_new(pg)
    pg.keyboard.press("Escape")
    return got


def hover_row(pg, i):
    pg.hover(f'#list .sh-row[data-i="{i}"]')
    return seen_new(pg)


def open_sample(pg, i):
    pg.click(f'#list .sh-row[data-i="{i}"] .name', position={"x": 24, "y": 8})  # (on its words: "3 takes", further along, is a button)
    pg.wait_for_selector("#detail .sh-sv")
    pg.wait_for_function("players.size>0")  # a click on a row plays it, and opens it
    heard = seen_new(pg)
    pg.evaluate("stopAll()")
    return heard


# what says that a tool is ready in the new frame
READY = {"#edopen": "#editor .sh-ed", "#padsopen": "#pads .sh-ch", "#midiopen": "#midibox .sh-mi", "#chordsopen": "#chordbox .sh-cd .chopt"}


def in_tool(pg, b):
    """every control of an open tool: its folds opened one after another, and what only a recording shows"""
    pg.wait_for_selector(READY[b], timeout=15000)
    if b == "#edopen":  # (its later parts come with the audio)
        pg.wait_for_function("ED&&ED.buf&&['edtune','sgbtn','fxp'].every(k=>document.getElementById(k))", timeout=30000)
    pg.wait_for_timeout(250)
    at = seen_new(pg)
    for k in range(pg.locator("[data-shfold]").count()) if b == "#edopen" else ():
        f = pg.locator("[data-shfold]").nth(k)
        if f.is_visible():
            f.click()
            pg.wait_for_timeout(120)
            at |= seen_new(pg)
    if b == "#padsopen":
        pg.click("#pdrec")
        pg.keyboard.press("1")
        pg.wait_for_timeout(150)
        pg.click("#pdrec")
        pg.wait_for_selector("#pdsave", timeout=5000)
        at |= seen_new(pg)
    pg.click(b)
    return at


def walk_new(pg):
    """{where: the controls there}, by clicks alone, through the frame the switch turns on."""
    got = {"rest": seen_new(pg) | menu(pg, "[data-sh=view]", "View") | menu(pg, ".sh-sort .sh-pick", "Sort") | hover_row(pg, 0)}
    pg.click("[data-sh=filters]")
    for g in pg.query_selector_all("#shrail .sh-gh"):
        if g.is_visible():
            g.click()
    got["rest"] |= seen_new(pg)
    pg.click("[data-sh=filters]")
    pg.click("#search")
    got["rest"] |= seen_new(pg)
    for way in ("#refbtn", "#mybtn"):
        pg.click("#search")
        pg.click(way)
        pg.wait_for_timeout(200)
        got["dialog " + way] = seen_new(pg)
        pg.keyboard.press("Escape")
    pg.mouse.click(700, 20)
    pg.click("[data-sh=link]")
    got["rest"] |= seen_new(pg)
    pg.keyboard.press("Escape")
    pg.click("#cats button:nth-child(2)")
    got["rest"] |= seen_new(pg)
    pg.click("#cats button:nth-child(1)")
    for kind, cond in KINDS.items():
        i = index_of(pg, cond)
        at = open_sample(pg, i) | seen_new(pg)
        got["rest"] |= at & {"#stop"}
        for g in ("send", "details"):
            pg.click(f"[data-shgr={g}]")
            at |= seen_new(pg)
            if g == "details":
                if not pg.locator("#whybox").is_visible():  # (once opened, it is open on the next sample too)
                    pg.click("#whybtn")
                pg.wait_for_selector(TOOLS["#whybtn"], timeout=15000)
                at |= seen_new(pg)
        at |= seen_new(pg)
        for b, ready in TOOLS.items():
            if b != "#whybtn" and pg.locator(b).count():
                pg.click(b)
                at |= in_tool(pg, b)
        for f in range(pg.locator(".sh-gh2 button").count()):
            pg.click(f".sh-gh2 button >> nth={f}")
            if pg.locator(".sh-prow:visible").count():
                pg.hover(".sh-prow:visible >> nth=0")
            at |= seen_new(pg)
        got[kind] = at
        pg.click("#shback button")
        got.setdefault("closed", set()).update(seen_new(pg))
    for v, t in (("Songs", "A"), ("Crate", "C"), ("Map", "G"), ("List", "S")):
        pg.click("[data-sh=view]")
        pg.click(f".sh-menu button:has-text('{v}')")
        pg.wait_for_timeout(500)
        got["tab " + t] = seen_new(pg)
        if t == "A":  # the songs by when they came in are the songs under another sort
            pg.click(".sh-sort .sh-pick:visible")
            pg.click(".sh-menu button:has-text('Newest first')")
            pg.wait_for_timeout(300)
            got["tab R"] = seen_new(pg)
    for place, subs in {"sketches": "", "import": "add music running analysis past Y", "check": "", "settings": "midi taste folders recent off"}.items():
        pg.click(f"#shtop [data-sh={place}]")
        for sub in subs.split() or [""]:
            if sub:
                pg.click(f".sh-pane [data-shsub={sub}]")
            pg.wait_for_timeout(400)
            k = {"add": "dialog #addsrc", "Y": "tab Y", "midi": "dialog #midibtn", "": "tab K" if place == "sketches" else "dialog #mcbtn"}.get(sub, "rest")
            got[k] = got.get(k, set()) | seen_new(pg)
            got["rest"] |= {x for x in got[k] if x.startswith(("in: ", "place: ")) or x == "#quitbtn"}
            if place == "sketches":  # the kept samples' sets and collections are on this page too
                got["tab F"] = got.get("tab F", set()) | got[k]
    pg.click("#shtop [data-sh=library]")
    pg.click("[data-sh=filters]")
    pg.click("#expbtn")
    pg.wait_for_timeout(200)
    got["dialog #expbtn"] = seen_new(pg)
    pg.keyboard.press("Escape")
    i = index_of(pg, KINDS["held"])
    pg.hover(f'#list .sh-row[data-i="{i}"]')
    pg.click(f'#list .sh-row[data-i="{i}"] [data-sk]')
    pg.wait_for_function("SK.lanes[0]&&SK.lanes[0].state==='ok'", timeout=60000)
    pg.click("#skbtn")
    pg.click("[data-skmore='0']")
    got["sketch"] = seen_new(pg)
    for f in ("arr", "out"):
        pg.click(f"[data-shskf={f}]")
        got["sketch"] |= seen_new(pg)
    got["rest"] |= got["sketch"] & {"#stop"}
    pg.evaluate("window.CRATE.skStop();SK.lanes=[];localStorage.removeItem('atlasSketchDraft')")
    return got


@pytest.fixture(scope="module")
def new_walk(lib, browser):  # noqa: F811
    pg = open_page(browser, lib["base"], 2)
    got = walk_new(pg)
    assert not pg.errors, pg.errors
    pg.context.close()
    return got


def lost(where, got):
    """the controls the old frame has at `where` that the new one does not reach from there, or from anywhere at rest"""
    here = got.get(where, set()) | got["rest"] | (got["loop"] if where == "rest" else set())
    return sorted(x for x in CENSUS[where] if x not in here and NOW.get(x, x) not in here)


@pytest.mark.parametrize("where", list(CENSUS))
def test_the_new_frame_reaches_every_control_of_the_census(new_walk, where):
    assert not lost(where, new_walk)


# ---------------------------------------------------------------------------------------- the path, and one filled button

def row(pg, i):
    return f'#list .sh-row[data-i="{i}"]'


# (a filled button: a light one, or one in a strong colour. The top bar's own filled piece says where you are, not what is next)
FILLED = """()=>{const full=c=>{const m=c.match(/[\\d.]+/g).map(Number),v=m.slice(0,3);return m[3]!==0&&((v[0]+v[1]+v[2])/3>150||Math.max(...v)-Math.min(...v)>90)};
 return [...document.querySelectorAll('button')].filter(b=>{const r=b.getBoundingClientRect(),c=getComputedStyle(b);return r.width>40&&r.height>18&&c.visibility!=='hidden'&&!b.closest('#shtop')&&full(c.backgroundColor)}).map(b=>b.textContent.trim())}"""


def filled(pg):
    pg.mouse.move(700, 20)
    pg.wait_for_timeout(200)
    return pg.evaluate(FILLED)


def test_the_path_from_hearing_a_sample_to_live_has_one_filled_button_at_every_step(page):
    """Hear and open it, add it, hear what goes with it, add that, open the sketch: the filled button is always the next step."""
    i = index_of(page, KINDS["loop"])
    page.click(row(page, i) + " .name")
    page.wait_for_function(f"st.sel==={i}&&players.has({i})")
    page.wait_for_selector("#gowith .sh-prow")
    assert filled(page) == ["Add to sketch"]
    page.click(".sh-act button:has-text('Add to sketch')")
    page.wait_for_function("SK.lanes.length===1&&SK.lanes[0].state==='ok'", timeout=30000)
    assert filled(page) == ["Open in Live"]
    page.click("#gowith .sh-prow >> nth=1 >> .name")
    page.wait_for_function("players.size>=2")
    assert filled(page) == ["Add both to sketch"]
    page.click("[data-sh=addboth]")
    page.wait_for_function("SK.lanes.length===2&&SK.lanes.every(l=>l.state==='ok')", timeout=30000)
    assert filled(page) == ["Open in Live"]
    page.click("#skbtn")
    page.wait_for_selector("#sk .lane")
    assert filled(page) == ["Open in Live"]
    page.click("#skclear")


@pytest.mark.parametrize("tool,go", [("#edopen", "Save as new sample"), ("#padsopen", "Record"), ("#midiopen", "Download .mid"), ("#chordsopen", "Add to sketch")])
def test_an_open_tool_has_the_one_filled_button(page, tool, go):
    page.click(row(page, index_of(page, KINDS["loop"])) + " .name")
    page.click(tool)
    page.wait_for_selector(READY[tool], timeout=15000)
    page.wait_for_timeout(300)
    page.evaluate("stopAll()")
    got = filled(page)
    assert len(got) == 1 and got[0].startswith(go), got



def test_what_a_button_of_the_sample_opens_is_where_the_button_is(page):
    """The tools are in view under the waveform and a tool opens beneath them; Send's menu hangs from Send; Details opens
    under its own line. Nothing opens away from what was pressed."""
    page.click(row(page, index_of(page, KINDS["loop"])) + " .name")
    page.wait_for_selector("#detail .sh-sv")
    box = lambda sel: page.eval_on_selector(sel, "e=>{const r=e.getBoundingClientRect();return {l:r.left,t:r.top,r:r.right,b:r.bottom}}")
    wave, tabs = box(".sh-wave"), box(".sh-tabs")
    assert page.eval_on_selector_all(".sh-tabs .sh-tile", "l=>l.filter(e=>e.getBoundingClientRect().width).map(e=>e.id)")[:2] == ["edopen", "padsopen"]
    assert 0 <= tabs["t"] - wave["b"] < 40 and abs(tabs["l"] - wave["l"]) < 2
    page.hover("#padsopen")
    assert page.inner_text(".sh-hint") == "playable chops on keys"
    page.click("#edopen")
    page.wait_for_selector(READY["#edopen"], timeout=15000)
    assert 0 <= box("#editor")["t"] - box(".sh-tabs")["b"] < 40 and "sh-cur" in page.get_attribute("#edopen", "class")
    page.click("[data-shgr=send]")
    send, menu = box("[data-shgr=send]"), box("[data-shs=send]")
    assert 0 <= menu["t"] - send["b"] < 12 and abs(menu["r"] - send["r"]) < 2
    assert page.is_visible("[data-shs=send] [data-xp]") and page.is_visible("#xpname") and page.is_visible("#editor .sh-ed")
    page.keyboard.press("Escape")
    assert not page.is_visible("[data-shs=send]") and page.is_visible("#detail .sh-sv")
    page.click("[data-shgr=send]")
    page.click(".sh-facts")                                          # (a press anywhere else)
    assert not page.is_visible("[data-shs=send]")
    page.click("[data-shgr=details]")
    line, det = box("[data-shgr=details]"), box("[data-shs=details]")
    assert 0 <= det["t"] - line["b"] < 24 and abs(det["l"] - line["l"]) < 2
    assert page.locator("[data-shgr]").count() == 2


# every word in sight against what it stands on; what cannot be pressed is left out, and so is a picture's own lettering
FAINT = r"""()=>{const P=c=>{const m=c.match(/[\d.]+/g).map(Number);return [m[0],m[1],m[2],m[3]===undefined?1:m[3]]},f=v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4},L=c=>.2126*f(c[0])+.7152*f(c[1])+.0722*f(c[2]);
 const over=(a,b)=>[0,1,2].map(k=>a[k]*a[3]+b[k]*(1-a[3])).concat(1),under=e=>{const st=[];for(let x=e;x;x=x.parentElement){const c=P(getComputedStyle(x).backgroundColor);if(c[3])st.push(c);if(c[3]===1)break}let b=[0,0,0,1];while(st.length)b=over(st.pop(),b);return b};
 const out=[];document.querySelectorAll('body *').forEach(e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);if(!r.width||!r.height||c.visibility==='hidden'||+c.opacity<1||e.closest('svg,:disabled'))return;
  if(![...e.childNodes].some(n=>n.nodeType===3&&n.nodeValue.trim()))return;const b=under(e),x=L(over(P(c.color),b)),y=L(b),k=(Math.max(x,y)+.05)/(Math.min(x,y)+.05);if(k<4.5)out.push(`${k.toFixed(2)} ${e.className||e.tagName}: ${e.textContent.trim().slice(0,30)}`)});return out}"""


def test_every_word_can_be_read_on_what_it_stands_on(page):
    page.wait_for_timeout(300)
    assert page.evaluate(FAINT) == []
    page.click(row(page, index_of(page, KINDS["loop"])) + " .name")
    page.wait_for_selector("#gowith .sh-prow")
    page.click("#gowith .sh-prow >> nth=1 >> .name")
    page.wait_for_function("players.size>=2")
    assert page.evaluate(FAINT) == []
    page.evaluate("stopAll()")
    page.click("#edopen")
    page.wait_for_selector(READY["#edopen"], timeout=15000)
    assert page.evaluate(FAINT) == []


def test_escape_closes_the_list_of_keys_and_leaves_the_sample_open(page):
    page.click(row(page, index_of(page, KINDS["loop"])) + " .name")
    page.wait_for_selector("#detail .sh-sv")
    page.keyboard.press("?")
    page.wait_for_selector("#khelp")
    page.keyboard.press("Escape")
    page.wait_for_selector("#khelp", state="hidden")
    assert page.is_visible("#detail .sh-sv")


def test_an_open_sample_is_drawn_from_its_audio_and_marks_where_it_has_got_to(page):
    i = index_of(page, KINDS["loop"])
    page.click(row(page, i) + " .name")
    page.wait_for_function("document.querySelector('.sh-main path').getAttribute('d').split('L').length>900")  # (a row's envelope has 64 values)
    page.wait_for_function("+document.getElementById('detail').style.getPropertyValue('--shp')>2")
    mark = "getComputedStyle(document.querySelector('.sh-wave'),'::after').content"
    assert page.evaluate(mark) != "none"
    page.evaluate("stopAll()")
    page.wait_for_function(mark + "==='none'")


# ---------------------------------------------------------------------------------------------------- rows

def test_a_click_on_a_row_plays_it_and_opens_it_and_a_second_one_stops_it(page):
    page.evaluate("window.__played=[];window.toggle=i=>{__played.push(i)};0")
    i = page.evaluate("+document.querySelectorAll('#list .sh-row')[2].dataset.i")
    page.click(row(page, i) + " .name")
    page.wait_for_function(f"st.sel==={i}")
    assert page.evaluate("__played") == [i]
    page.click(row(page, i) + " .name")
    assert page.evaluate("[st.sel,__played]") == [i, [i, i]]  # (still open; the list's own back button closes it)
    page.click("#shback button")
    page.wait_for_function("st.sel==null")


def test_a_song_without_an_artist_is_named_by_its_title_alone(page):
    i = index_of(page, KINDS["loop"])
    page.evaluate("i=>{const s=S[i];s[F.artist]='';D.tracks[s[F.tid]][1]='';render()}", i)
    said = page.text_content(row(page, i))
    assert page.evaluate("i=>S[i][F.title]", i) in said and "—" not in said
    page.click(row(page, i) + " .name")
    page.wait_for_selector("#detail .sh-sv")
    assert not page.inner_text("#detail h3.sh-h").strip().startswith("—")


def test_a_rows_marks_do_their_own_work_and_never_open_it(page):
    i = index_of(page, KINDS["loop"])
    path = page.evaluate(f"S[{i}][F.path]")
    page.hover(row(page, i))
    page.click(row(page, i) + " [data-fav]")
    page.wait_for_function(f"FAV.has({json.dumps(path)})")
    page.hover(row(page, i))
    page.click(row(page, i) + " [data-fav]")
    page.wait_for_function(f"!FAV.has({json.dumps(path)})")
    assert page.evaluate("st.sel==null")


def test_the_column_names_sort_the_list(page):
    page.evaluate("document.getElementById('grp').value='';render()")
    dur = "[...document.querySelectorAll('#list .sh-row')].slice(0,12).map(r=>S[+r.dataset.i][F.dur])"
    page.click(".sh-cols button:has-text('Length')")
    page.wait_for_timeout(250)
    a = page.evaluate(dur)
    page.click(".sh-cols button:has-text('Length')")
    page.wait_for_timeout(250)
    assert sorted(a) in (a, a[::-1]) and page.evaluate("document.getElementById('sort').value") != "dur"  # (again: as it was)


def test_the_keyboard_moves_keeps_hides_and_adds(page):
    page.mouse.click(620, 20)
    page.keyboard.press("ArrowDown")
    first = page.evaluate("st.sel")
    assert first is not None and page.evaluate(f"players.has({first})")
    page.keyboard.press("j")
    assert page.evaluate("st.sel") not in (None, first)
    page.keyboard.press("k")
    assert page.evaluate("st.sel") == first
    path = json.dumps(page.evaluate(f"S[{first}][F.path]"))
    page.keyboard.press("f")
    page.wait_for_function(f"FAV.has({path})")
    page.keyboard.press("f")
    page.keyboard.press("x")
    page.wait_for_function(f"TASTE.disliked.has({path})")
    page.keyboard.press("x")
    page.keyboard.press("a")
    page.wait_for_function("SK.lanes.length===1")
    page.keyboard.press("Escape")
    page.wait_for_function("st.sel==null")


# ---------------------------------------------------------------------------------------------------- filters, search, places

def test_a_filter_is_a_line_with_its_value_and_a_chip_that_takes_it_off(page):
    n = page.evaluate("filtered().length")
    page.click("[data-sh=filters]")
    page.evaluate("const b=document.getElementById('bmin');b.value=90;b.dispatchEvent(new Event('input',{bubbles:true}));b.dispatchEvent(new Event('change',{bubbles:true}))")
    page.click("[data-sh=filters]")
    page.wait_for_selector("#shchips button")
    assert page.evaluate("filtered().length") < n
    while page.locator("#shchips button:visible").count():
        page.click("#shchips button:visible >> nth=0")
        page.wait_for_timeout(120)
    assert page.evaluate("filtered().length") >= n


def test_a_standing_choice_that_leaves_nothing_to_list_can_be_taken_off_there(lib, browser):  # noqa: F811
    ctx = browser.new_context(viewport={"width": 1440, "height": 810})
    pg = ctx.new_page()
    pg.goto(lib["base"] + "Browser.html?shell=1")
    pg.wait_for_function("typeof S!=='undefined'&&document.querySelectorAll('#list .row').length>=3")
    groups = pg.evaluate("[...document.querySelectorAll('#excl [data-ex]')].map(e=>e.dataset.ex)")
    pg.evaluate("g=>localStorage.setItem('atlasExcl',JSON.stringify(g))", groups)
    pg.goto(lib["base"] + "Browser.html?shell=2")
    pg.wait_for_function("typeof S!=='undefined'&&window.SHELL&&SHELL.ready")
    assert pg.locator("#list .row").count() == 0
    pg.click(".sh-chip [data-shoff]")
    pg.wait_for_function("document.querySelectorAll('#list .row').length>=3")
    ctx.close()


def test_the_search_offers_its_four_ways_when_it_has_the_focus(page):
    page.click("#search")
    assert all(page.is_visible(f".sh-ways {b}") for b in ("[data-sh=words]", "#sndbtn", "#refbtn", "#mybtn"))
    page.click("#refbtn")
    assert "link" in page.get_attribute("#search", "placeholder") and page.evaluate("document.activeElement.id") == "search"
    assert not page.is_visible("#modal")
    page.route("**/api/ref*", lambda r: r.fulfill(status=500, json={"error": "not here"}))
    page.fill("#search", "An artist - a title")
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelector('.sh-waymsg').textContent.length>3", timeout=8000)


def test_what_fits_my_track_offers_its_key_and_tempo_to_the_project(page):
    best = page.evaluate("S.slice(0,5).map(s=>({path:s[F.path],why:'the same key'}))")
    page.route("**/api/mytrack*", lambda r: r.fulfill(json=dict(name="my bounce.wav", key="Am", camelot="8A", bpm=97, tempo_sure=True, results=best)))
    page.click("#search")
    page.click("#mybtn")
    page.fill("#search", "/a/folder/my bounce.wav")
    page.keyboard.press("Enter")
    page.wait_for_selector(".sh-chip:has-text('my bounce.wav')")
    page.click("[data-shclick=myproj]")
    page.wait_for_function("CRATE.PROJ.key==='Am'&&+CRATE.PROJ.bpm===97")
    page.click("[data-shclick=sclear]")
    page.wait_for_function("!document.querySelector('.sh-chip')")


def test_a_place_beside_an_open_sample_keeps_its_names_and_buttons_in_sight(page):
    i = index_of(page, KINDS["loop"])
    page.evaluate("i=>{CRATE.setTab('R');select(i,'list')}", i)
    page.wait_for_selector("#detail .sh-sv")
    names = page.evaluate("[...document.querySelectorAll('#list .sh-song>a')].map(a=>a.getBoundingClientRect().width)")
    assert names and min(names) > 60, names
    page.evaluate("CRATE.setTab('K')")
    page.wait_for_selector("#list .sh-sec")
    page.wait_for_timeout(500)
    cut = page.evaluate("""()=>{const r=document.getElementById('list').getBoundingClientRect();
        return [...document.querySelectorAll('#list .sh-sec button')].filter(b=>b.offsetWidth&&b.getBoundingClientRect().right>r.right+1).map(b=>b.textContent)}""")
    assert not cut, cut


def test_a_search_by_sound_puts_its_panel_away_when_the_answer_is_there(page):
    best = page.evaluate("S.slice(0,5).map(s=>({path:s[F.path],score:.5}))")
    page.route("**/api/search?*", lambda r: r.fulfill(json=dict(results=best)))
    page.click("#search")
    page.click("#sndbtn")
    page.fill("#search", "warm keys")
    assert page.is_visible(".sh-ways")
    page.keyboard.press("Enter")
    page.wait_for_selector(".sh-chip:has-text('warm keys')")
    page.wait_for_function("document.querySelector('.sh-ways').hidden")


def test_no_click_in_the_frame_leaves_the_page(page):
    """Every word at the top and every line of a place's own pane, and what they hold: the address stays the library's."""
    page.evaluate("window.__here=1")
    for place in ("sketches", "import", "check", "settings", "mashup", "library"):
        page.click(f"#shtop [data-sh={place}]")
        page.wait_for_timeout(200)
        for k in page.eval_on_selector_all(".sh-pane [data-shsub]", "l=>l.map(e=>e.dataset.shsub)") if place in ("import", "settings") else []:
            page.click(f".sh-pane [data-shsub={k}]")
            page.wait_for_timeout(500)
            for fr in page.frames[1:]:
                assert not fr.evaluate("[...document.querySelectorAll('a[href]')].filter(a=>a.getBoundingClientRect().width&&!a.target&&!/^#/.test(a.getAttribute('href'))).map(a=>a.getAttribute('href'))"), k
        assert page.evaluate("window.__here===1") and page.evaluate("location.pathname").endswith("Browser.html")


@pytest.mark.parametrize("width", [1280, 1440])
def test_nothing_scrolls_sideways(lib, browser, width):  # noqa: F811
    pg = open_page(browser, lib["base"], 2, (width, 800))
    wide = "(m=>document.documentElement.scrollWidth>innerWidth||m.scrollWidth>m.clientWidth)(document.querySelector('main'))"
    assert not pg.evaluate(wide)
    pg.click("[data-sh=filters]")
    assert not pg.evaluate(wide)
    pg.click(row(pg, index_of(pg, KINDS["loop"])) + " .name")
    pg.wait_for_selector("#gowith .sh-prow")
    assert not pg.evaluate(wide)
    for place in ("sketches", "import", "check", "settings"):
        pg.click(f"#shtop [data-sh={place}]")
        pg.wait_for_timeout(400)
        assert not pg.evaluate(wide), place
    pg.context.close()


# ---------------------------------------------------------------------------------------------------- the sketch, in the tray

def two_lanes(pg):
    pg.evaluate(f"(async()=>{{await CRATE.skAdd({index_of(pg, KINDS['loop'])});await CRATE.skAdd({index_of(pg, KINDS['held'])})}})()")
    pg.wait_for_function("SK.lanes.length===2&&SK.lanes.every(l=>l.state==='ok')", timeout=60000)
    if not pg.evaluate("SK.open"):
        pg.click("#skbtn")
    pg.wait_for_selector("#sk .lane .sh-tags")


def test_the_sketch_opens_in_place_plays_and_stops_from_the_tray(page):
    two_lanes(page)
    assert page.is_visible("#skplay") and not page.is_visible("#skhide")
    page.click("#skplay")
    page.wait_for_function("SK.playing&&/beat/.test(document.getElementById('skpos').textContent)")
    page.click("#skbtn")
    page.wait_for_selector(".sh-skmini:visible")
    page.wait_for_function("/beat/.test(document.querySelector('.sh-skpos').textContent)")
    page.click(".sh-skmini button")
    page.wait_for_function("!SK.playing")
    assert not page.is_visible(".sh-skmini")


def test_a_lanes_controls_reach_the_sketch(page):
    two_lanes(page)
    page.click("[data-skmore='1']")
    page.click("#sk .sh-num:has-text('Nudge')")
    page.keyboard.press("ArrowUp")
    page.wait_for_function("SK.lanes[1].nudge===0.01")
    page.click("#sk .lane [data-sks='0']")
    page.wait_for_function("SK.lanes[0].solo")
    page.wait_for_timeout(1000)  # (changes that follow at once are one step to undo)
    page.click("[data-shskf=arr]")
    page.fill("#skarr", "AABA")
    page.keyboard.press("Tab")
    page.wait_for_function("SK.arr==='AABA'")
    page.wait_for_selector("#sk .sh-secs2 .sec")
    assert "16 bars" in page.inner_text(".sh-arrsay") and "AABA" in page.inner_text("[data-shskf=arr]")
    page.click("#skundo")  # at once, before the change is on record: it is still the one step taken back
    page.wait_for_function("SK.arr!=='AABA'")
    page.wait_for_timeout(400)
    assert page.evaluate("SK.lanes[0].solo&&SK.lanes.length===2")
    page.click("#shtap")  # the tap beside the tempo is the sketch's own
    page.click("#skclear")


def test_the_sketchs_top_edge_still_sets_its_height(page):
    two_lanes(page)
    h = "document.getElementById('sk').getBoundingClientRect().height"
    a = page.evaluate(h)
    page.focus("#sksize")
    for _ in range(6):
        page.keyboard.press("ArrowUp")
    page.wait_for_timeout(100)
    b = page.evaluate(h)
    page.keyboard.press("End")
    page.wait_for_timeout(100)
    kept = page.evaluate("document.querySelector('main').getBoundingClientRect().height")
    page.evaluate("localStorage.removeItem('dcSketchH')")
    assert b > a
    assert kept >= 150, "the list keeps its room under the tallest sketch"


# ---------------------------------------------------------------------------------------------------- the tools

def test_chop_records_saves_and_exports(page):
    page.click(row(page, index_of(page, KINDS["loop"])) + " .name")
    page.click("#padsopen")
    page.wait_for_selector(READY["#padsopen"], timeout=15000)
    assert not page.is_visible("#pdsave")
    page.click("#pdrec")
    page.keyboard.press("1")
    page.wait_for_timeout(200)
    page.click("#pdrec")
    page.wait_for_selector("#pdsave")
    sent = []
    page.route("**/api/**", lambda r: (sent.append(r.request.url.split("/api/")[1]), r.fulfill(json={"ok": True, "path": "x", "dir": "x", "n": 1}))
               if r.request.method == "POST" and not r.request.url.endswith("event") else r.continue_())
    page.click("#pdrack")
    page.wait_for_timeout(1500)
    assert sent, "the Drum Rack was asked for"


def test_playable_opens_first_and_its_button_makes_the_instrument(page):
    asked = []
    page.route("**/api/pad/playable", lambda r: (asked.append(r.request.post_data_json), r.fulfill(status=500, json={"error": "not here"})))
    pads = "['Pads & Atmospheres','Strings & Orchestral','Chords & Keys'].includes(s[F.cat])&&s[F.kind]!=='oneshot'"
    page.click(row(page, index_of(page, pads)) + " .name")
    page.click("#playit")
    page.wait_for_selector("[data-sh=makeplay]:visible")
    assert not asked
    page.click("[data-sh=makeplay]")
    page.wait_for_function("/not here/.test(document.getElementById('toast').textContent)")
    assert len(asked) == 1
    page.wait_for_function("!document.querySelector('[data-sh=makeplay]').disabled")


def test_a_drums_own_controls_are_reset_and_restored_with_the_rest(page):
    """The page tells that it edits a drum by its drum controls' box: with them on the editor's own line, it still does."""
    page.click(row(page, index_of(page, KINDS["drum hit"])) + " .name")
    page.click("#edopen")
    page.wait_for_selector(READY["#edopen"], timeout=15000)
    page.wait_for_function("ED&&ED.buf&&ED.sel", timeout=30000)
    assert page.evaluate("!!document.getElementById('eddrum')&&document.getElementById('edtape').checked")
    page.evaluate("const e=document.getElementById('edpunch');e.value=60;e.dispatchEvent(new Event('input',{bubbles:true}))")
    page.click("#edreset")
    page.wait_for_function("document.getElementById('edpunch').value==='0'")


def test_the_editor_closed_while_its_audio_loads_is_no_error_and_opens_again(page):
    page.click(row(page, index_of(page, KINDS["held"])) + " .name")
    page.evaluate("const d=AC.decodeAudioData.bind(AC);AC.decodeAudioData=b=>new Promise(r=>setTimeout(r,900)).then(()=>d(b));0")
    page.click("#edopen")
    page.wait_for_selector("#editor .sh-ed")
    page.click("#edopen")
    page.wait_for_timeout(1500)
    page.click("#edopen")
    page.wait_for_function("ED&&ED.buf&&ED.sel&&document.querySelector('.sh-wave #edc')", timeout=15000)


def test_the_page_without_the_switch_is_as_it_was(lib, browser):  # noqa: F811
    pg = open_page(browser, lib["base"], 1)
    assert not pg.evaluate("document.body.classList.contains('sh2')||!!window.SHELL||!!document.getElementById('shtop')")
    assert pg.is_visible("#tabS") and pg.is_visible("#sort")
    pg.context.close()


MASH_LOOK = """()=>{const cs=e=>getComputedStyle(e),seen=e=>!!e&&cs(e).visibility==='visible'&&e.getClientRects().length>0;
 const rgb=h=>'rgb('+[1,3,5].map(k=>parseInt(h.slice(k,k+2),16)).join(', ')+')',own=n=>cs(document.body).getPropertyValue(n).trim();
 const T=[...document.querySelectorAll('#list .trk:not(.mxbus)')],open=T.filter(t=>t.classList.contains('selected')),rest=T.filter(t=>!t.classList.contains('selected'));
 const lane=t=>t.querySelector('.trwave'),laned=T.filter(lane),colours=c=>{const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data,s=new Set();
  for(let k=0;k<d.length;k+=4)if(d[k+3]===255)s.add('rgb('+d[k]+', '+d[k+1]+', '+d[k+2]+')');return s};
 const drawn=colours(lane(open[0]).querySelector('canvas')),at=n=>cs(lane(open[0])).getPropertyValue(n).trim();
 return {tracks:T.length,open:open.map(t=>t.dataset.mxrow),
  cards:T.every(t=>cs(t).backgroundImage.includes('gradient')&&cs(t).borderTopWidth==='0px'&&cs(t).borderTopLeftRadius==='12px'),
  lanes:laned.length,windows:laned.every(t=>cs(lane(t)).boxShadow.includes('inset')&&cs(lane(t)).backgroundColor===rgb(own('--win'))),
  filled:[...document.querySelectorAll('#list button')].filter(b=>cs(b).backgroundImage.includes(rgb(own('--fill')))).map(b=>b.id),
  words:[...document.querySelectorAll('.mxtop label')].map(l=>l.textContent.trim().split(/\\s/)[0]).concat(document.getElementById('sncap').textContent,document.getElementById('mxall').textContent.trim()),
  emoji:/[\\u{1F300}-\\u{1FAFF}]/u.test(document.querySelector('.mxtop').textContent+document.querySelector('.snbar').textContent),
  editors:[open,rest.filter(lane)].map(L=>L.every(t=>['.tractions','[data-v$=":st"]','[data-v$=":ct"]'].every(s=>seen(t.querySelector(s))))),
  away:[open.every(t=>seen(t.querySelector('.tbtn.trx'))&&seen(t.querySelector('.trbars'))),rest.some(t=>seen(t.querySelector('.tbtn.trx'))||seen(t.querySelector('.trbars')))],
  kept:rest.filter(lane).every(t=>['.trname','.trsm .tbtn','.trdie','.trsrc','input[type=range]','[data-trmore]'].every(s=>seen(t.querySelector(s)))),
  tall:Math.min(...open.filter(lane).map(t=>lane(t).offsetHeight))>Math.max(...rest.filter(lane).map(t=>lane(t).offsetHeight)),
  lane:[drawn.has(rgb(at('--lane-loop'))),drawn.has(rgb(at('--lane-wave'))),drawn.has(rgb(cs(open[0]).getPropertyValue('--trcol').trim()))]}}"""


def test_the_mashup_is_in_the_look_with_one_track_open_at_a_time(lib, page):
    """The Mashup wears the frame's look: a track is a card and its lane a sunk window, All is the one filled button,
    its words start with a capital and its marks are drawn. One track is open at a time: the one you are on has the
    tall lane and every control; the others keep their name, solo, mute, the die, the song, the level, their editors and their pitch (a track
    with no part has no lane to keep), so any track's effects are one click away.
    The lane is drawn in the page's colours: the loop's ground, the wave outside it, and the kind's colour inside."""
    # (the helper opens the Mashup by the button it has without the switch: put where it can be clicked)
    page.evaluate("const b=document.getElementById('tabM');b.style.cssText='position:fixed;left:50%;top:50%;z-index:99;display:block!important';document.body.append(b)")
    _mixer(lib, page)
    page.evaluate("document.getElementById('tabM').style.display='none'")
    page.wait_for_timeout(500)
    got = page.evaluate(MASH_LOOK)
    assert got["tracks"] >= 4 and got["lanes"] >= 4 and len(got["open"]) == 1, got
    assert got["cards"] and got["windows"] and got["filled"] == ["mxall"], got
    assert got["words"] == ["Tempo", "Key", "Groove", "Shots", "+ Snapshot", "All"] and not got["emoji"], got
    assert got["editors"] == [True, True] and got["away"] == [True, False] and got["kept"] and got["tall"], got
    assert got["lane"] == [True, True, True], got
    other = "bass"
    page.click(f'#list .trk[data-mxrow="{other}"] .trsrc .sub')      # a click on a track opens it, and puts the last one away
    page.wait_for_function("id=>document.querySelector('#list .trk.selected').dataset.mxrow===id", arg=other)
    got = page.evaluate(MASH_LOOK)
    assert got["open"] == [other] and got["editors"] == [True, True] and got["away"] == [True, False] and got["tall"], got
    page.click('[data-tredit="vocals:fx"]')                             # another track's effects: one click, without opening it first
    page.wait_for_selector('#list .trk.selected[data-mxrow="vocals"] .trdock .trdev')
    page.click(f'[data-tredit="{other}:fx"]')                          # its effects open under it: sunk boxes, and no arrow in the name
    page.wait_for_selector("#list .trk.selected .trdock .trdev")
    assert page.inner_text(f'[data-tredit="{other}:fx"]') == "FX"
    assert page.evaluate("getComputedStyle(document.querySelector('#list .trk.selected .trdock .trdev')).boxShadow").count("inset")


# ---------------------------------------------------------------------------------------------------- nothing lost, nothing done twice

@pytest.mark.parametrize("pause", [0, 900])            # at once, and once the lane and the save are each on record
def test_undo_takes_back_whichever_came_last_and_save_works_with_the_sketch_closed(page, pause):
    a, b = page.evaluate("[...document.querySelectorAll('#list .row[data-i]')].map(r=>+r.dataset.i).filter(i=>S[i][F.cat]!=='Percussion').slice(0,2)")
    page.wait_for_timeout(700)                         # (the history starts watching a moment after the page is there)
    page.evaluate("i=>{actPush('hid one',async()=>{window.undid=true});CRATE.skAdd(i)}", b)
    page.wait_for_function("SK.lanes.length===1&&SK.lanes[0].state==='ok'")
    assert not page.evaluate("SK.open")
    saved = []
    page.route("**/api/sketch/save", lambda r: (saved.append(r.request.post_data_json), r.fulfill(json={"ok": True})))
    page.wait_for_timeout(pause)
    page.keyboard.press("Meta+s")
    page.wait_for_function("/saved/.test(document.getElementById('toast').textContent)")
    assert len(saved) == 1 and len(saved[0]["state"]["lanes"]) == 1 and not page.evaluate("SK.open")
    page.wait_for_timeout(pause)
    page.keyboard.press("Meta+z")                      # the lane came last: it goes first, quickly pressed or not
    page.wait_for_function("SK.lanes.length===0")
    assert not page.evaluate("!!window.undid")
    page.keyboard.press("Meta+Shift+z")
    page.wait_for_function("SK.lanes.length===1")
    page.keyboard.press("Meta+z")
    page.wait_for_function("SK.lanes.length===0")
    page.keyboard.press("Meta+z")
    page.wait_for_function("window.undid===true")


def test_an_edit_and_a_recorded_pattern_survive_a_look_elsewhere(page):
    page.click(row(page, index_of(page, KINDS["loop"])) + " .name")
    page.click("#edopen")
    page.wait_for_selector(READY["#edopen"])
    page.wait_for_function("ED&&ED.buf&&ED.sel")
    page.wait_for_timeout(800)
    page.evaluate("()=>{const e=$('edfi');e.value=120;e.dispatchEvent(new Event('input',{bubbles:true}));ED.sel=[.1,.4];edDraw()}")
    page.click("[data-shgr=details]")
    assert page.is_visible("#editor .sh-ed") and page.is_visible("[data-shs=details]")
    page.click("#padsopen")
    page.wait_for_selector(READY["#padsopen"])
    page.wait_for_function("CRATE.PADS.buf&&!!$('pdrec')")
    assert not page.is_visible("#editor")
    page.evaluate("CRATE.PADS.events.push([0,0],[.5,1])")
    page.click("#edopen")
    page.wait_for_selector("#editor .sh-ed")
    assert page.evaluate("[+$('edfi').value,ED.sel]") == [120, [0.1, 0.4]]
    page.click("#padsopen")
    page.wait_for_selector("#pads .sh-ch")
    assert page.evaluate("CRATE.PADS.events.length") == 2


def test_clearing_the_filters_keeps_what_is_left_out_of_every_visit(lib, browser):  # noqa: F811
    pg = open_page(browser, lib["base"], 2)
    out = pg.evaluate("[...document.querySelectorAll('#excl [data-ex]')].map(e=>e.dataset.ex).find(g=>S.filter(s=>s[F.genre]===g).length<S.length-3)")
    pg.evaluate("g=>localStorage.setItem('atlasExcl',JSON.stringify([g]))", out)
    pg.reload()
    pg.wait_for_function("typeof S!=='undefined'&&window.SHELL&&SHELL.ready")
    pg.click("[data-sh=filters]")
    pg.evaluate("()=>{$('bmin').value=90;$('bmin').dispatchEvent(new Event('input',{bubbles:true}))}")
    pg.click("[data-sh=clearall]")
    assert pg.evaluate("[$('bmin').value,[...st.excl],JSON.parse(localStorage.getItem('atlasExcl'))]") == ["", [out], [out]]
    pg.context.close()


def test_a_track_or_a_songs_search_never_narrows_the_list(page):
    n = page.locator("#list .row").count()
    best = page.evaluate("S.slice(0,5).map(s=>({path:s[F.path],why:'the same key'}))")
    page.route("**/api/mytrack*", lambda r: r.fulfill(json=dict(name="my bounce.wav", key="Am", camelot="8A", bpm=97, tempo_sure=True, results=best)))
    page.click("#search")
    page.click("#mybtn")
    page.fill("#search", "/a/folder/my bounce.wav")
    page.keyboard.press("Enter")
    page.wait_for_selector(".sh-chip:has-text('my bounce.wav')")
    assert page.locator("#list .row").count() > 0
    page.click("[data-shclick=sclear]")
    page.wait_for_function("n=>document.querySelectorAll('#list .row').length===n", arg=n)
    page.evaluate("CRATE.setTab('A')")
    page.fill("#search", "zzz")
    page.evaluate("CRATE.setTab('S')")
    assert page.input_value("#search") == "" and page.locator("#list .row").count() == n
    page.fill("#search", "zzz")
    page.wait_for_function("!document.querySelector('#list .row')")
    page.evaluate("CRATE.setTab('A')")
    page.evaluate("CRATE.setTab('S')")
    assert page.input_value("#search") == "zzz" and page.locator("#list .row").count() == 0


def test_a_partner_is_heard_alone_let_go_opened_and_saved(page):
    page.click(row(page, index_of(page, KINDS["loop"])) + " .name")
    page.wait_for_selector(".sh-prow")
    a = page.evaluate("st.sel")
    p = page.locator(".sh-prow").first
    j = int(p.get_attribute("data-shj"))
    page.keyboard.press("Tab")
    p.locator(".sh-play").focus()                      # by keyboard: the play button is in the way of Tab
    page.keyboard.press("Enter")
    page.wait_for_function("ids=>ids.every(i=>players.has(i))", arg=[a, j])
    pairs = []
    page.route("**/api/pair/save", lambda r: (pairs.append(r.request.post_data_json), r.fulfill(json={"name": "two"})))
    page.click(".sh-gh2 button[data-rel=song]")        # another list: the partner's row is not in it
    page.click("[data-shpair=save]")
    page.wait_for_function("/saved/.test(document.getElementById('toast').textContent)")
    assert pairs == [page.evaluate("ids=>({src:S[ids[0]][F.path],partner:S[ids[1]][F.path]})", [a, j])]
    assert page.evaluate("document.activeElement.closest('.sh-act')!==null||document.activeElement===document.body")
    page.click("[data-shpair=off]")
    page.wait_for_function("players.size===0")
    assert page.is_visible(".sh-act [data-sk]") and not page.is_visible("[data-sh=addboth]")
    page.click(".sh-gh2 button[data-gcat='']")
    p.hover()
    p.locator("[data-shalone]").click()
    page.wait_for_function("j=>players.size===1&&players.has(j)", arg=j)
    p.locator(".name").click()
    page.wait_for_function("players.size===2")
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("Enter")
    page.wait_for_function("j=>st.sel===j&&players.size===1&&players.has(j)", arg=j)


def test_the_focus_stays_on_the_line_of_filters(page):
    page.click(row(page, index_of(page, KINDS["loop"])) + " .name")
    page.wait_for_selector(".sh-prow")
    page.keyboard.press("Tab")
    page.focus(".sh-gh2 button[data-rel=song]")
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelector('.sh-gh2 .sh-on')?.dataset.rel==='song'")
    assert page.evaluate("document.activeElement.dataset.rel") == "song"


def test_arrows_and_escape_stay_in_a_place(page):
    for name, there in (("check", "#mcwrap"), ("settings", "#shplace"), ("import", "#shplace")):
        page.click(f"#shtop [data-sh={name}]")
        page.wait_for_selector(there + ":visible")
        page.wait_for_timeout(300)
        page.evaluate("document.activeElement.blur()")
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        assert page.is_visible(there) and page.evaluate("st.sel==null&&players.size===0"), name
        assert page.get_attribute(f"#shtop [data-sh={name}]", "aria-current") == "page"


def test_open_in_live_uses_the_length_chosen(page):
    two_lanes(page)
    page.evaluate("()=>{const s=$('skbars');s.value='16';s.dispatchEvent(new Event('change',{bubbles:true}))}")
    page.click("#skbtn")
    sent = []
    page.route("**/api/**", lambda r: (sent.append((r.request.url, r.request.post_data or "")), r.fulfill(status=500, json={"error": "not here"}))
               if r.request.method == "POST" else r.continue_())
    page.evaluate("()=>{window.bars=[];document.addEventListener('click',e=>{if(e.target.id==='skals')bars.push($('skbars').value)},true)}")
    page.click("#shtray [data-sh=live]")
    page.wait_for_function("bars.length===1")
    assert page.evaluate("bars") == ["16"]
