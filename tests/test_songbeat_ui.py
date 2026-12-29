"""Set the beat (static/setbeat.js) against a real server and one made-up song in which no beat was found: soft notes on a clock of 96 bpm, no
drums. Tapped by a machine as a person taps, 30 ms off. Nothing is heard: the browser is muted. What prepares the song afterward is not run."""
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

pytestmark = pytest.mark.ui

SETUP = r'''
import sys, numpy as np, soundfile as sf
sys.path.insert(0, sys.argv[1])
from test_songbeat import sung
from digitalcrate import config as C
from digitalcrate.db import connect
from digitalcrate.browser import write_browser
C.LIB_ROOT.mkdir(parents=True, exist_ok=True)
f = C.LIB_ROOT / 'song.wav'
sf.write(f, sung(96, stress=True).T, 44100)
con = connect()
con.execute("INSERT INTO tracks(id,path,artist,title,duration,status,tempo_ok,key,scale) VALUES(1,?,'Ada Quill','Night Bus',120,'done',0,'A','minor')", (str(f),))
con.execute("INSERT INTO song_steps VALUES(1,'stems')")
con.commit()
write_browser({'rows': []}, [], [], [])
'''
# 16 taps on the beats of a clock (bpm, a one at `one`), from a one on, as keys
TAPS = """([bpm,one,n])=>new Promise(done=>{const P=SETBEAT.playing,c=P.src.context,b=60/bpm,off=[.02,-.03,.03,0,-.02,.01,.03,-.01];let i=Math.ceil((P.from+.5-one)/b/4)*4,k=0;
 const step=()=>{if(k>=n){done();return}const at=P.t0+(c.outputLatency||c.baseLatency||0)+one+(i+k)*b-P.from+off[k%8];setTimeout(()=>{window.dispatchEvent(new KeyboardEvent('keydown',{key:'t',bubbles:true}));k++;step()},Math.max(0,(at-c.currentTime)*1000))};step()})"""


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    root = tmp_path_factory.mktemp("setbeat")
    (root / "music").mkdir()
    (root / "config.toml").write_text(f'music = "{root / "music"}"\nlibrary = "{root / "lib"}"\n')
    env = dict(os.environ, DIGITALCRATE_CONFIG=str(root / "config.toml"), DIGITALCRATE_LIBRARY=str(root / "lib"),
               DIGITALCRATE_MUSIC=str(root / "music"), DIGITALCRATE_NO_SCOUT="1", DIGITALCRATE_NO_DIALOG="1")
    subprocess.run([sys.executable, "-c", SETUP, os.path.dirname(__file__)], env=env, check=True, capture_output=True, text=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    log = (root / "server.log").open("w")
    server = subprocess.Popen([sys.executable, "-m", "digitalcrate", "serve", "--port", str(port), "--no-browser"], env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}/"
    try:
        for _ in range(150):
            try:
                urllib.request.urlopen(base + "api/ping", timeout=1).close()
                break
            except OSError:
                time.sleep(.1)
        else:
            pytest.fail((root / "server.log").read_text())
        yield base
    finally:
        server.terminate()
        server.wait(timeout=10)
        log.close()


@pytest.fixture
def panel(site):
    """The panel, opened from a Studio that has no other song; page.kept: what it would have kept (nothing is)."""
    from playwright.sync_api import sync_playwright
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])

        def go(**about):
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.set_default_timeout(15000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.kept = []

            def beat(route):
                if route.request.method == "POST":
                    page.kept.append(route.request.post_data_json)
                    route.fulfill(json=dict(yours=None if page.kept[-1]["bpm"] is None else page.kept[-1], job=None))
                else:
                    route.fulfill(json=dict(json.loads(route.fetch().text()), **about))
            page.route(re.compile(r"/api/song/beat(\?|$)"), beat)
            page.goto(site)
            page.click('button:has-text("Studio"), a:has-text("Studio")')
            page.wait_for_function("window.CRATE&&CRATE.MX&&CRATE.MX.nobeat&&CRATE.MX.nobeat.length")
            page.click('.mxnobeat [data-setbeat="1"]')
            page.wait_for_function("window.SETBEAT&&SETBEAT.now&&SETBEAT.now.a.title")
            return page
        yield go
        browser.close()
    assert not errors


NOW = "(()=>{const s=SETBEAT.now;return {bpm:s.bpm,first:s.first,by:s.by}})()"


def test_tapped_heard_and_kept(panel):
    page = panel()
    assert page.is_disabled("[data-sb=keep]") and page.is_hidden(".sb .check")
    page.keyboard.press(" ")                                      # (Space is the panel's, not Studio's)
    page.wait_for_function("SETBEAT.playing&&!SETBEAT.playing.clicks")
    page.evaluate(TAPS, [96, 0.4, 16])
    page.wait_for_timeout(1500)                                   # (every fourth tap asks, and the last: until the last answer is there)
    page.wait_for_function("SETBEAT.now.by==='song'")
    got = page.evaluate(NOW)
    assert got["bpm"] == 96 and abs((got["first"] - 0.4 + 1.25) % 2.5 - 1.25) < 0.08          # (its first tap is a one)
    assert "the song agrees" in page.inner_text("#sbs")
    # clicks at the end; moved there, the tempo follows and the start stays
    page.click("[data-at=end]")
    page.wait_for_function("SETBEAT.playing&&SETBEAT.playing.clicks&&SETBEAT.now.heard.has('end')")
    page.keyboard.press("ArrowUp")
    a = page.evaluate(NOW)
    start = lambda s: min(abs((7 - s["first"]) % (60 / s["bpm"]) - x) for x in (0, 60 / s["bpm"]))
    assert 95.98 < a["bpm"] < 96 and a["by"] == "you" and abs(start(a) - start(got)) < 0.002
    page.keyboard.press("ArrowDown")
    assert abs(page.evaluate(NOW)["bpm"] - 96) < 1e-6
    was = page.evaluate(NOW)["first"]
    page.click('[data-sb="one+"]')
    assert abs(page.evaluate(NOW)["first"] - was - 0.625) < 1e-6
    page.select_option(".sb .key", "F#m")
    page.click("[data-sb=keep]")
    page.wait_for_function("!SETBEAT.now")
    assert len(page.kept) == 1 and page.kept[0]["bpm"] == 96 and page.kept[0]["key"] == "F#m" and page.kept[0]["voice"] is False
    assert not page.evaluate("!!SETBEAT.playing||document.querySelector('.sb').open")


def test_the_tempo_a_song_seems_to_run_at_is_one_press_away(panel):
    page = panel()
    assert page.inner_text("[data-sb=take]") == "Take 96 bpm" and "seems to run at 96 bpm" in page.inner_text("#sbs") and page.is_disabled("[data-sb=keep]")
    page.click("[data-sb=take]")
    page.wait_for_function("SETBEAT.playing&&SETBEAT.playing.clicks&&SETBEAT.playing.at==='start'")
    assert page.evaluate(NOW)["bpm"] == 96 and page.evaluate(NOW)["by"] == "took" and page.is_enabled("[data-sb=keep]") and page.is_hidden(".took")
    page.keyboard.press("Escape")
    page.wait_for_function("!SETBEAT.now")
    page = panel(seems=[dict(bpm=60, first=0.2), dict(bpm=90, first=0.3)])
    assert "at 60 or 90 bpm" in page.inner_text("#sbs") and page.locator("[data-sb=take]").all_inner_texts() == ["Take 60 bpm", "Take 90 bpm"]
    page.click("[data-sb=take] >> nth=1")
    assert page.evaluate(NOW) == dict(bpm=90, first=0.3, by="took")
    page.keyboard.press("Escape")
    page.wait_for_function("!SETBEAT.now")
    page = panel(seems=[])
    assert page.is_hidden(".took") and page.inner_text("#sbs").startswith("Press play")


def test_an_answer_that_comes_late_does_not_undo_a_move_by_hand(panel):
    page = panel(seems=[])
    page.fill(".sb .bpm", "96")
    page.keyboard.press("Enter")
    held = []
    page.route("**/api/song/tapped", lambda r: held.append(r))
    page.click("[data-sb=hear]")
    page.wait_for_function("SETBEAT.playing")
    page.evaluate(TAPS, [96, 0.4, 5])
    page.wait_for_timeout(700)
    assert held
    page.keyboard.press("ArrowRight")
    was = page.evaluate(NOW)
    held[-1].fulfill(json=dict(bpm=96, first=50, by="typed", taps=5))
    page.wait_for_timeout(300)
    assert page.evaluate(NOW) == was and was["first"] != 50


def test_a_typed_tempo_stays_whatever_is_tapped(panel):
    page = panel()
    page.fill(".sb .bpm", "95,5")
    page.keyboard.press("Enter")
    assert page.evaluate(NOW)["bpm"] == 95.5 and page.is_enabled("[data-sb=keep]")
    page.fill(".sb .bpm", "999")
    page.keyboard.press("Enter")
    assert "40 to 250" in page.inner_text("#sbs") and page.evaluate(NOW)["bpm"] == 95.5
    page.click("[data-sb=hear]")
    page.wait_for_function("SETBEAT.playing&&!SETBEAT.playing.clicks")
    was = page.evaluate(NOW)["first"]
    page.evaluate(TAPS, [96, 0.4, 6])
    page.wait_for_function(f"SETBEAT.now.first!=={was}")
    got = page.evaluate(NOW)
    assert got["bpm"] == 95.5 and got["by"] == "typed"
    page.keyboard.press("Escape")
    page.wait_for_function("!SETBEAT.now&&!SETBEAT.playing")
    assert page.kept == []


def test_a_song_saved_mixes_rest_on_can_be_heard_but_not_changed(panel):
    page = panel(yours=dict(bpm=96, first=0.4, voice=False), used=["Slow morning"])
    page.wait_for_selector(".sb .used:visible")
    assert "“Slow morning”" in page.inner_text(".sb .used") and page.is_disabled("[data-sb=keep]") and page.is_disabled("[data-sb=back]") and page.is_disabled(".sb .bpm")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("t")
    assert page.evaluate(NOW) == dict(bpm=96, first=0.4, by="you")
    page.click("[data-at=middle]")
    page.wait_for_function("SETBEAT.playing&&SETBEAT.playing.clicks")


# ---------- it has none: a stretch of it as so many bars (digitalcrate/asbars.py)

def test_a_stretch_is_fitted_heard_and_added_as_a_track(panel):
    page = panel()
    page.click("[data-kind=none]")
    F = "(()=>{const F=SETBEAT.now.F;return [+F.from.toFixed(1),+F.len.toFixed(1),F.n]})()"
    bpm = page.evaluate("CRATE.MX.bpm")
    assert page.evaluate(F)[1:] == [round(960 / bpm, 1), 4] and "keeps its length" in page.inner_text(".fs") and page.is_hidden("[data-sb=keep]")
    page.fill(".sb .fa", "1:40")                                              # (away from there: a drag that starts on it moves it)
    page.keyboard.press("Enter")
    # drag over 30 to 45 of its 120 seconds
    b = page.locator(".sb .wave").bounding_box()
    x = lambda s: b["x"] + b["width"] * s / 120
    page.mouse.move(x(30), b["y"] + 30)
    page.mouse.down()
    page.mouse.move(x(40), b["y"] + 30, steps=4)
    page.mouse.move(x(45), b["y"] + 30, steps=4)
    page.mouse.up()
    a, n_secs, n = page.evaluate(F)
    assert abs(a - 30) < 0.4 and abs(n_secs - 15) < 0.6 and n == min((1, 2, 3, 4, 6, 8, 12, 16), key=lambda k: abs(k * 240 / bpm / n_secs - 1) if k * 240 / bpm > n_secs else abs(n_secs / (k * 240 / bpm) - 1))
    page.select_option(".sb .fn", "1")
    assert "too far" in page.inner_text(".fs") and page.is_disabled("[data-sb=fadd]") and page.is_disabled("[data-sb=fhear]")
    page.fill(".sb .fa", "0:20")
    page.fill(".sb .fl", str(round(960 / bpm, 2)))
    page.keyboard.press("Enter")
    page.select_option(".sb .fn", "4")
    assert page.evaluate(F) == [20, round(960 / bpm, 1), 4]
    page.click("[data-kind=beat]")
    page.click("[data-kind=none]")
    assert page.evaluate(F) == [20, round(960 / bpm, 1), 4]                   # (as it was left)
    page.keyboard.press(" ")
    page.wait_for_function("SETBEAT.playing&&SETBEAT.playing.at==='free'")
    assert abs(page.evaluate("SETBEAT.playing.secs") - 960 / bpm) < 0.01 and page.inner_text(".sb .fk")
    page.select_option(".sb .fkey", "")                                      # (you say it has no key: heard again, unmoved)
    page.wait_for_function("SETBEAT.now.F.r&&SETBEAT.now.F.r.key===null")
    page.evaluate("CRATE.asBars.add=async r=>{window.added=r}")
    page.click("[data-sb=fadd]")
    page.wait_for_function("window.added&&!SETBEAT.now", timeout=60000)
    r = page.evaluate("added")
    assert r["bars"] == 4 and r["track"] == 1 and r["title"] == "Night Bus, 0:20" and r["row"]["path"].endswith(".wav")


def test_a_stretch_is_added_to_the_mix_it_was_made_for_and_to_no_other(panel):
    page = panel()
    held = []
    page.route("**/api/song/asbars", lambda r: held.append(r))
    # (with a song prepared, Studio shows a mix, and its menu)
    page.route("**/api/stems/library", lambda r: r.fulfill(json=dict(
        songs=[dict(track=9, artist="Test", title="Late one", bpm=96, key="C", bars=24, stems=[])], n=1, rated=0, nobeat=[])))
    page.evaluate("CRATE.mxRefreshSongs().then(()=>document.getElementById('tabM').click())")
    page.wait_for_selector("#mxfile", state="attached")

    def add():
        if page.evaluate("!SETBEAT.now"):
            page.evaluate("SETBEAT.open(1)")
            page.wait_for_function("SETBEAT.now&&SETBEAT.now.a.title")
        page.click("[data-kind=none]")
        page.click("[data-sb=fadd]")
        for _ in range(100):
            if held:
                break
            page.wait_for_timeout(50)
        page.keyboard.press("Escape")                                         # (you go on while it is made)
        page.wait_for_function("!SETBEAT.now")
    tracks = "CRATE.MX.order.filter(i=>CRATE.MX.slots[i]).map(i=>CRATE.MX.slots[i].title)"
    add()
    for _ in range(2):                                                        # a new mix meanwhile (it asks first where there is something to lose)
        page.click("#mxfile")
        page.click("#mxnew")
    held.pop().continue_()
    page.wait_for_function("document.getElementById('toast').innerText.includes('is in your library')", timeout=60000)
    assert page.evaluate(tracks) == []
    page.keyboard.press("Escape")
    add()
    held.pop().continue_()
    page.wait_for_function(f"({tracks}).length===1", timeout=60000)            # and the one it was made for gets it


def test_escape_closes_the_panel_and_nothing_behind_it(panel):
    page = panel()
    page.evaluate("window.addEventListener('keydown',e=>{if(e.key==='Escape')window.through=true})")
    page.keyboard.press("Escape")
    page.wait_for_function("!SETBEAT.now")
    assert not page.evaluate("window.through||document.querySelector('.sb').open")


def test_a_stretch_needs_a_mix_to_fit_it_to(panel):
    page = panel(yours=dict(bpm=96, first=0.4, voice=False))
    assert page.is_hidden(".sb .kind") and page.is_visible("[data-sb=back]")          # (nor one whose beat you set)
