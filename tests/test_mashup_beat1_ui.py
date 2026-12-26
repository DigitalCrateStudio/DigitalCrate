"""Beat 1 in the Mashup (static/mx-beat1.js, the panel static/beat1.js) against a real server and one synthetic song. Its bar lines are on
file a beat early: every bar's loud hit is one beat (0.5 s) after its line. Nothing is heard: the browser is muted."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

pytestmark = pytest.mark.ui

SETUP = r'''
import json, numpy as np, soundfile as sf
from digitalcrate import config as C
from digitalcrate.db import connect
from digitalcrate.browser import write_browser
con = connect()
con.execute("INSERT INTO tracks(id,path,artist,title,duration,status) VALUES(1,'synthetic.wav','Test','Late one',48,'done')")
con.commit()
d = C.DATA_DIR / 'stems/t1'
d.mkdir(parents=True)
sr = 44100
rng = np.random.default_rng(1)
hits = np.zeros(48 * sr)
for i in range(96):                                    # a hit on every beat; the loud, low one on the second of each bar on file
    a, m = i * sr // 2, sr // 10
    e = np.exp(-np.arange(m) / sr * 40)
    hits[a:a + m] += e * (0.8 * np.sin(2 * np.pi * 60 * np.arange(m) / sr + 1.5) if i % 4 == 1 else 0.12 * rng.standard_normal(m))
t = np.arange(48 * sr) / sr
hum = 0.1 * np.sin(2 * np.pi * 220 * t) * (1 + np.floor((t - 0.5) / 2) % 4) / 4
for stem, y in (('drums', hits), ('bass', hum), ('vocals', hum), ('other', hum)):
    sf.write(d / f'{stem}.flac', np.stack([y, y], axis=1).astype(np.float32), sr)
sf.write(C.LIB_ROOT / 'hit.wav', hits[sr // 2:sr], sr)
parts = ('drums', 'bass', 'vocals', 'other')
meta = dict(track=1, artist='Test', title='Late one', bpm=120, pc=0, scale='major', camelot='8B', bars=list(range(0, 49, 2)),
            act={s: [1] * 24 for s in parts}, chroma=[[1] + [0] * 11] * 24, stems=list(parts), level={s: -12 for s in parts}, separated=False)
(d / 'meta.json').write_text(json.dumps(meta))
np.save(d / 'emb.npy', np.zeros((4, 512), np.float16))
write_browser({'rows': []}, [], [], [])
'''


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    root = tmp_path_factory.mktemp("beat1")
    (root / "music").mkdir()
    (root / "config.toml").write_text(f'music = "{root / "music"}"\nlibrary = "{root / "lib"}"\n')
    env = dict(os.environ, DIGITALCRATE_CONFIG=str(root / "config.toml"), DIGITALCRATE_LIBRARY=str(root / "lib"),
               DIGITALCRATE_MUSIC=str(root / "music"), DIGITALCRATE_NO_SCOUT="1", DIGITALCRATE_NO_DIALOG="1")
    subprocess.run([sys.executable, "-c", SETUP], env=env, check=True, capture_output=True, text=True)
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


def call(site, path, **body):
    r = urllib.request.Request(site + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=20) as f:
        return json.load(f)


def one(site):
    return call(site, "api/stems/library")["songs"][0]["one"]


def part(stem, bar0, **more):
    return dict(dict(stem=stem, track=1, bar0=bar0, n=2, k=1, bars=24, artist="Test", title="Late one"), **more)


def mixed(slots, **more):
    roles = {k: v["stem"] for k, v in slots.items() if k in ("drums", "bass", "vocals")}
    return dict(dict(v=5, bpm=120, key="C", order=list(slots), roles=roles, master={"on": False}, glue={"on": False}, slots=slots), **more)


@pytest.fixture
def opened(site):
    """opened(mix, moved): the page with that mix, on a library whose song's beat 1 was moved on by so many beats (None: never)."""
    from playwright.sync_api import sync_playwright
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])

        def go(mix, moved=None, query="", **routes):
            call(site, "api/song/beat1", id=1, moved=moved)
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.set_default_timeout(8000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.add_init_script(f"if(!localStorage.getItem('dcStems'))localStorage.setItem('dcStems',{json.dumps(json.dumps(mix))})")
            if "facts" in routes:   # what the listener would have said about the song
                page.route("**/api/song/beat1?id=*", lambda r: r.fulfill(json=routes["facts"]))
            page.goto(site + query)
            page.click("#tabM")
            page.wait_for_function("CRATE.MX.songs&&CRATE.MX.order.every(id=>!CRATE.MX.slots[id]?._loading)")
            return page
        yield go
        browser.close()
    assert not errors, errors


def ready(page, slot="drums"):
    page.wait_for_function("id=>CRATE.MX.slots[id].buf&&!CRATE.MX.slots[id]._loading", arg=slot)


def bar0(page, slot="drums"):
    return page.evaluate("id=>CRATE.MX.slots[id].bar0", slot)


def loud_at(page, slot="drums"):
    """Seconds into the loop its loudest moment is."""
    return page.evaluate("id=>{const b=CRATE.MX.slots[id].buf,d=b.getChannelData(0);let k=0;for(let i=0;i<b.sampleRate*2&&i<d.length;i++)if(Math.abs(d[i])>Math.abs(d[k])+1e-3)k=i;return k/b.sampleRate}", slot)


def open_panel(page, slot="drums"):
    page.click(f'[data-mxrow="{slot}"] [data-trmore]')
    page.click(f'[data-mxrow="{slot}"] .trmenu [data-mxbeat1]')
    page.wait_for_selector(".mt-beat")


def settle(page, later):
    """Beat 1 so many beats later than the panel has it, kept."""
    for _ in range(later):
        page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    page.wait_for_selector(".mt-beat", state="hidden")


def test_a_correction_and_its_loop_are_one_step(opened, site):
    page = opened(mixed({"drums": part("drums", 4)}))
    ready(page)
    assert loud_at(page) == pytest.approx(.5, abs=.05)
    open_panel(page)
    page.wait_for_selector(".mt-beat.mt-on")
    assert page.locator(".mt-beats i").count() > 8
    settle(page, 1)
    page.wait_for_function("CRATE.MX.slots.drums.bar0===4.25")
    ready(page)
    assert one(site) == 1
    assert loud_at(page) < .03                              # the loop starts on its first beat
    assert "bars 5–6" in page.locator('[data-mxrow="drums"] .trbars').first.inner_text()   # counted from there
    assert "beat1" not in json.loads(page.evaluate("localStorage.dcStems"))
    page.keyboard.press("Meta+z")
    page.wait_for_function("CRATE.MX.slots.drums.bar0===4")
    page.wait_for_function("document.querySelector('#toast').innerText.startsWith('undone')")
    assert one(site) == 0 and page.evaluate("CRATE.MX.songs[0].one") == 0
    page.keyboard.press("Meta+Shift+z")
    page.wait_for_function("CRATE.MX.slots.drums.bar0===4.25")
    page.wait_for_function("document.querySelector('#mxredo').disabled")
    assert one(site) == 1
    page.reload()
    page.click("#tabM")
    ready(page)
    assert bar0(page) == 4.25 and loud_at(page) < .03


@pytest.mark.parametrize("moved", [1, 2, 3])
def test_a_loop_on_the_old_lines_stays_until_it_is_moved(opened, moved):
    page = opened(mixed({"drums": part("drums", 4)}), moved)
    ready(page)
    assert bar0(page) == 4                                  # a mix opens as it was saved
    q = moved / 4
    page.locator('[data-mxwave="drums"]').focus()
    page.keyboard.press("ArrowRight")
    page.wait_for_function("b=>CRATE.MX.slots.drums.bar0===b", arg=4 + q)
    page.keyboard.press("ArrowRight")
    page.wait_for_function("b=>CRATE.MX.slots.drums.bar0===b", arg=5 + q)
    ready(page)
    page.click('[data-trview="song"]')
    box = page.locator('[data-mxwave="drums"]').bounding_box()
    at = lambda bar: box["x"] + box["width"] * bar / 24
    page.mouse.move(at(6 + q), box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(at(12.3 + q), box["y"] + box["height"] / 2, steps=8)
    page.mouse.up()
    page.wait_for_function("CRATE.MX.slots.drums.bar0>8")
    assert (bar0(page) - q) % 1 == 0
    page.mouse.click(at(2.6 + q), box["y"] + box["height"] / 2)
    page.wait_for_function("b=>CRATE.MX.slots.drums.bar0===b", arg=2 + q)
    # to the ends: never past the song, still on its lines
    ends = page.evaluate("""()=>{const T=CRATE.TR,p={...CRATE.MX.slots.drums},out=[];for(let i=0;i<40;i++)Object.assign(p,T.nudge(p,1,24));out.push(p.bar0);
        for(let i=0;i<40;i++)Object.assign(p,T.nudge(p,-1,24));out.push(p.bar0);return out}""")
    assert ends == [21 + q, q]


def test_other_loops_stay_until_asked(opened, site):
    snap = dict(name="A", slots={"drums": part("drums", 8), "bass": part("bass", 8)}, order=["drums", "bass"])
    page = opened(mixed({"drums": part("drums", 4), "bass": part("bass", 6)}, snaps=[snap]))
    ready(page)
    open_panel(page)
    settle(page, 1)
    page.wait_for_selector("#mxoffer")
    assert "3 other loops of this song stay where they are" in page.locator("#toast").inner_text()
    assert bar0(page, "bass") == 6
    page.wait_for_timeout(700)
    page.click("#mxoffer")
    page.wait_for_function("CRATE.MX.slots.bass.bar0===6.25")
    assert page.evaluate("Object.values(CRATE.MX.snaps[0].slots).map(p=>p.bar0)") == [8.25, 8.25]
    page.wait_for_function("CRATE.MX.order.every(id=>!CRATE.MX.slots[id]._loading)")
    page.keyboard.press("Meta+z")                           # the others back, the correction kept
    page.wait_for_function("CRATE.MX.slots.bass.bar0===6")
    assert page.evaluate("Object.values(CRATE.MX.snaps[0].slots).map(p=>p.bar0)") == [8, 8]
    assert bar0(page) == 4.25 and one(site) == 1
    page.wait_for_function("CRATE.MX.order.every(id=>!CRATE.MX.slots[id]._loading)")
    page.keyboard.press("Meta+z")                           # and then the correction with its own loop
    page.wait_for_function("CRATE.MX.slots.drums.bar0===4")
    assert one(site) == 0


def test_a_splice_goes_along_and_keeps_its_beats(opened):
    page = opened(mixed({"drums": part("drums", 4, cut=[[4, 1], [None, 0.5], [9.5, 0.5]])}))
    ready(page)
    open_panel(page)
    settle(page, 2)
    page.wait_for_function("CRATE.MX.slots.drums.cut[0][0]===4.5")
    ready(page)
    assert page.evaluate("CRATE.MX.slots.drums.cut.map(c=>c.slice(0,2))") == [[4.5, 1], [None, .5], [10, .5]]
    page.click('[data-trview="song"]')
    box = page.locator('[data-mxwave="drums"]').bounding_box()
    page.keyboard.down("Meta")
    page.mouse.move(box["x"] + box["width"] * 14.6 / 24, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 17.6 / 24, box["y"] + box["height"] / 2, steps=6)
    page.mouse.up()
    page.keyboard.up("Meta")
    page.wait_for_function("CRATE.MX.slots.drums.cut.length===4")
    a, n = page.evaluate("CRATE.MX.slots.drums.cut[3].slice(0,2)")
    assert a % 1 == .5 and n % 1 == 0                       # a new section lies on the song's lines too


def test_check_beat_1_only_where_it_is_in_doubt(opened):
    unsure = {"one": 0, "beat1": {"moved": 0, "by": "found", "sure": False}, "meter": 4}
    page = opened(mixed({"drums": part("drums", 4), "bass": part("bass", 6)}), facts=unsure)
    ready(page)
    page.click('[data-mxrow="drums"] .trname')
    page.wait_for_selector('.mxbeat1[data-mxbeat1="drums"]')
    assert page.locator(".mxbeat1:visible").count() == 1    # the open track only
    page.click('.mxbeat1[data-mxbeat1="drums"]')
    page.wait_for_selector(".mt-beat.mt-on")
    page.keyboard.press("Enter")                            # it is right
    page.wait_for_selector(".mt-beat", state="hidden")
    page.wait_for_function("!document.querySelector('.mxbeat1:not([hidden])')")
    assert bar0(page) == 4


def test_nothing_is_said_when_nobody_has_listened(opened):
    page = opened(mixed({"drums": part("drums", 4)}))
    ready(page)
    assert page.evaluate("CRATE.TR.selected") == "drums"
    page.wait_for_timeout(500)
    assert page.locator(".mxbeat1:visible").count() == 0


@pytest.mark.parametrize("query", ["", "?shell=1"])
def test_one_sound_at_a_time(opened, query):
    page = opened(mixed({"drums": part("drums", 4)}), query=query)
    ready(page)
    page.click("#mxplay")
    page.wait_for_function("CRATE.MX.on")
    open_panel(page)
    page.wait_for_selector(".mt-beat.mt-on")
    assert page.evaluate("CRATE.MX.on") is False
    page.keyboard.press(" ")                                # the panel's own play, not the mix's
    page.wait_for_selector(".mt-beat:not(.mt-on)")
    assert page.evaluate("CRATE.MX.on") is False
    page.keyboard.press("Escape")
    page.wait_for_function("CRATE.MX.on")                   # as it was before
    page.keyboard.press(" ")
    page.wait_for_function("!CRATE.MX.on")
    open_panel(page)
    page.wait_for_selector(".mt-beat.mt-on")
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    assert page.evaluate("CRATE.MX.on") is False
    open_panel(page)
    page.wait_for_selector(".mt-beat.mt-on")
    page.click("#mxplay")                                   # a press on the mix's ▶ closes the panel and plays
    page.wait_for_function("CRATE.MX.on")
    page.wait_for_timeout(500)
    assert page.evaluate("CRATE.MX.on") and page.locator(".mt-beat:visible").count() == 0


def test_a_slicer_layer_and_a_chopper_loop(opened, site):
    loop = lambda b, **m: dict(dict(track=1, bar0=b, n=2, k=1, artist="Test", title="Late one"), **m)
    sl = dict(stem="skip", **{"from": "drums"}, loops=[loop(4), loop(8)], n=2, res=16, seq=[0, -1, 1, -1] * 8, artist="Test", title="Late one")
    vc = dict(stem="skip", **{"from": "vocals"}, loops=[loop(4, n=4)], n=2, res=16, seq=[0] + [-1] * 31, artist="Test", title="Late one")
    page = opened(mixed({"skip1": sl, "skip2": vc}, roles={"skip1": "skip", "skip2": "skip"}))
    kinds = page.evaluate("CRATE.MX.order.map(id=>[id,CRATE.MX.slots[id].stem,CRATE.MX.slots[id].loops.length])")
    assert [k[2] for k in kinds] == [2, 1], kinds
    s, v = kinds[0][0], kinds[1][0]
    page.click(f'[data-skmenu="{s}:1"]')
    page.click(f'[data-mxbeat1="{s}~1"]')
    page.wait_for_selector(".mt-beat.mt-on")
    settle(page, 1)
    page.wait_for_function("id=>CRATE.MX.slots[id].loops[1].bar0===8.25", arg=s)
    assert page.evaluate("id=>CRATE.MX.slots[id].loops[0].bar0", s) == 4
    assert "2 other loops" in page.locator("#toast").inner_text()
    page.click("#mxoffer")
    page.wait_for_function("([s,v])=>CRATE.MX.slots[s].loops[0].bar0===4.25&&CRATE.MX.slots[v].loops[0].bar0===4.25", arg=[s, v])
    page.wait_for_function("CRATE.MX.order.every(id=>!CRATE.MX.slots[id]._loading)")
    page.click(f'[data-vvopen="{v}:0"]')
    page.click(f'[data-vcpick="{v}:0"]')
    page.click(f'.vcpick [data-mxbeat1="{v}~0"]')
    page.wait_for_selector(".mt-beat.mt-on")
    settle(page, 1)
    page.wait_for_function("v=>CRATE.MX.slots[v].loops[0].bar0===4.5", arg=v)
    assert one(site) == 2


def test_a_named_save_opens_as_it_was_kept(opened, site):
    from test_ui import _menu
    page = opened(mixed({"drums": part("drums", 4), "bass": part("bass", 6)}))
    ready(page)
    page.evaluate("CRATE.MX.name='Before'")
    _menu(page, "mxsave")
    page.wait_for_function("CRATE.MX.savedSig&&!document.querySelector('#mxsave').classList.contains('dirty')")
    kept = page.evaluate("CRATE.mxSig()")
    open_panel(page)
    settle(page, 1)
    page.wait_for_function("CRATE.MX.slots.drums.bar0===4.25")
    ready(page)
    assert page.evaluate("CRATE.mxSig()") != kept           # its loop moved: unsaved, as any change
    _menu(page, "mxrevert")
    page.wait_for_function("CRATE.MX.slots.drums.bar0===4")
    ready(page)
    assert page.evaluate("CRATE.mxSig()") == kept and bar0(page, "bass") == 6
    assert loud_at(page) == pytest.approx(.5, abs=.05)      # and sounds as it did, on the old lines
    assert one(site) == 1


def test_settled_in_mixtape_the_lane_follows_and_the_loops_stay(opened):
    page = opened(mixed({"drums": part("drums", 4)}))
    ready(page)
    page.evaluate("window.dispatchEvent(new CustomEvent('beat1',{detail:{track:1,one:1,beat1:{moved:1,by:'you',sure:true}}}))")
    assert "bars 4.75" in page.locator('[data-mxrow="drums"] .trbars').first.inner_text() and bar0(page) == 4
    assert page.evaluate("CRATE.TR.one(CRATE.MX.slots.drums)") == .25


def test_a_correction_that_is_not_kept_changes_nothing(opened, site):
    page = opened(mixed({"drums": part("drums", 4)}))
    ready(page)
    page.route("**/api/song/beat1", lambda r: r.fulfill(status=400, json={"error": "the library is busy"}))
    open_panel(page)
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    page.wait_for_selector(".mt-beat.mt-err")
    assert "Not kept. the library is busy" in page.locator(".mt-beat").inner_text()
    assert bar0(page) == 4 and one(site) == 0
