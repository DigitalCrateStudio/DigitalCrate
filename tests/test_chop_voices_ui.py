"""A Vocal Chopper of whole words, and its voices, in the app (static/mx-words.js, static/mx-chopvoices.js): how a new one is dealt, when its words'
notes are chosen, an old one made one of words, a voice heard by itself, changed and chosen from the list, and Explore. A muted browser on a
throwaway library of synthetic singers; how words are played against the server's render is in test_words_playback_ui.py."""
import json
import os

import pytest

import test_vocal_chopper as T
from test_vocal_chopper import P, READY, SID, _chopper

pytestmark = pytest.mark.ui
SHOTS = os.environ.get("DC_VOICES_SHOTS")      # a folder: the screenshots
START = dict(words=1, n=2, density=.5, run=[2, 8], vbars=4)
F = [1.0 if i in (5, 9, 0) else 0.0 for i in range(12)]
G = [1.0 if i in (7, 11, 2) else 0.0 for i in range(12)]


@pytest.fixture(scope="module")
def vc_site(tmp_path_factory):
    old = T.SETUP
    T.SETUP = old.replace("(4, 196)):", "(4, 196), (5, 208), (6, 233), (7, 185)):")
    try:
        yield from T.vc_site.__wrapped__(tmp_path_factory)
    finally:
        T.SETUP = old


class Page:
    """The page, what it asked the server, and answers put in the server's place: calls [(path, body)], answers {path: a function of the body}."""
    def __init__(self, page):
        self.page, self.calls, self.answers = page, [], {}

        def route(r):
            what = r.request.url.rsplit("/", 1)[1]
            body = json.loads(r.request.post_data or "{}")
            self.calls.append((what, body))
            if what in self.answers:
                got = self.answers[what](body)
                r.fulfill(status=got.pop("_status", 200), content_type="application/json", body=json.dumps(got))
            else:
                r.continue_()
        page.route("**/api/stems/*", route)

    def asked(self, what):
        return [b for w, b in self.calls if w == what]


@pytest.fixture
def app(vc_site):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        a = Page(page)
        page.goto(vc_site["base"] + "?shell=2")
        page.evaluate("document.querySelector('#tabM').click()")
        page.wait_for_selector("#mxadd")
        page.evaluate("CRATE.MX.key='C';CRATE.MX.bpm=120")
        yield a
        browser.close()
        assert not errors, errors


def new(app, start=None, stop=True):
    page = app.page
    page.evaluate(f"CRATE.vcStart({json.dumps(start or START)})")
    sid = _chopper(page)
    if stop:
        page.evaluate("CRATE.MX.on&&CRATE.mxPlay(false)")
    settle(page)
    return sid


def settle(page):
    page.wait_for_function(f"{READY}&&!{P}._loading&&!CRATE.chopVoices.now.BUSY", timeout=60000)
    page.wait_for_timeout(700)


def part(page):
    return page.evaluate(f"(()=>{{const p={P},o=JSON.parse(JSON.stringify(CRATE.explore.saved({SID})));o.loopOf=p.chops.map(c=>{{const t=(c[0]+c[1])/2*p._vm.dur,b=p._vm.bits.find(b=>t>=b[5]&&t<b[6]);return b?b[0]:null}});return o}})()")


def undo(page):
    page.evaluate("document.activeElement&&document.activeElement.blur()")
    page.keyboard.press("Meta+z")
    page.wait_for_timeout(1200)


def starts(p):
    return [s for s, j in enumerate(p["seq"]) if j >= 0 and (s == 0 or p["seq"][s - 1] != j or (p.get("nst") or [0] * 99)[s])]


# ------------------------------------------------------------------ whole words

def test_a_new_chopper_is_whole_words(app):
    sid = new(app)
    p = part(app.page)
    assert p["words"] == 1 and p["n"] == 2 and p["run"] == [2, 8] and p["density"] == .5
    picks = app.asked("pick")
    assert len(picks) == 2 and all(b["words"] == 1 and b["free_tempo"] for b in picks) and picks[0]["kept"] == 1 and "kept" not in picks[1]
    assert all(not x.get("semis") and x["k"] == 1 and x["n"] == 4 for x in p["loops"])
    assert all(b.get("words") == 1 for b in app.asked("vchop"))
    on = starts(p)
    assert 4 <= len(on) <= 9 and "acc" not in p                                                     # (about four a bar at most, not a hit a step)
    assert all(p["wvel"][s] for s in on) and all(p["wnote"][s] % 12 in (0, 2, 4, 5, 7, 9, 11) for s in on)
    assert all(p["wnote"][s] is None and p["wvel"][s] is None for s in range(32) if s not in on)
    assert app.asked("under") and all(not any(k.startswith(sid) for k in b["state"]["slots"]) for b in app.asked("under"))
    render = app.page.evaluate(f"BLEND.ask({P},0,'C').body.skip")
    assert render["words"] == 1 and render["wnote"] == p["wnote"] and render["wvel"] == p["wvel"]


def test_another_snapshot_has_its_voice_from_the_first_bar_on(app):
    """Its waveform is taken as it was made ready before the change: the server is asked nothing once it is in."""
    from test_snapshot_change_ui import change
    sid, page = new(app), app.page
    page.evaluate("BLEND.capture()")
    page.evaluate(f"{P}.seq=[0,...Array({P}.seq.length-1).fill(-1)];{P}.words=undefined;CRATE.mxSave()")
    page.evaluate("BLEND.capture()")
    page.evaluate("BLEND.recall(0)")
    page.wait_for_function("CRATE.MX.snapSel===0")
    settle(page)
    page.click("#mxplay")
    page.wait_for_timeout(1500)
    t0 = change(page, 1)
    got = page.evaluate(f"[!!{P}._vm?.buf,({P}._vlog||[]).map(x=>x.step),window.ASKED.length]")
    assert got[0] and got[1][:1] == [0] and not got[2], (got, t0, sid)                               # (its first word is scheduled, on the first step)


def test_the_notes_are_chosen_with_the_line_and_never_by_themselves(app):
    page, chord = app.page, [F]
    app.answers["under"] = lambda b: dict(bars=8, beats=[chord[0]] * 32)
    sid = new(app)
    held = lambda p: [p["wnote"][s] % 12 for s in starts(p) if s % 4 == 0]
    p = part(page)
    assert held(p) and set(held(p)) <= {5, 9, 0}
    n = len(app.asked("under"))
    chord[0] = G                                                                                     # another track changes: nothing of the chopper's does
    from conftest import add_track
    add_track(page, "bass")
    page.wait_for_function("CRATE.MX.order.some(s=>CRATE.MX.roles[s]==='bass'&&CRATE.MX.slots[s]&&CRATE.MX.slots[s].buf)", timeout=60000)
    page.wait_for_timeout(700)
    assert part(page)["wnote"] == p["wnote"] and len(app.asked("under")) == n
    page.click(f'[data-mxrow="{sid}"] [data-trmore]')
    page.click(f'[data-mxvcnotes="{sid}"]')
    page.wait_for_timeout(700)
    q = part(page)
    assert set(held(q)) <= {7, 11, 2} and q["seq"] == p["seq"] and q["wvel"] == p["wvel"]
    undo(page)
    assert part(page)["wnote"] == p["wnote"]
    # Generate: another line, its notes against what plays now, in one step
    before = part(page)
    page.click(f'[data-skrand="{sid}"]')
    page.wait_for_timeout(900)
    r = part(page)
    assert r["seq"] != before["seq"] and set(held(r)) <= {7, 11, 2}
    undo(page)
    assert {k: part(page).get(k) for k in ("seq", "wnote", "wvel")} == {k: before.get(k) for k in ("seq", "wnote", "wvel")}


def test_the_density_takes_words_out_and_brings_the_same_ones_back(app):
    page = app.page
    sid = new(app)
    p = part(page)
    from conftest import set_dens
    set_dens(page, sid, .25)
    page.wait_for_timeout(500)
    few = part(page)
    set_dens(page, sid, .5)
    page.wait_for_timeout(500)
    q = part(page)
    assert set(starts(few)) < set(starts(p)) and q["seq"] == p["seq"] and q["wnote"] == p["wnote"]


def test_tune_off_or_as_sung_has_no_chosen_notes(app):
    page = app.page
    new(app)
    page.evaluate(f"CRATE.vcTuneToggle({SID})")
    page.wait_for_timeout(300)
    page.evaluate(f"CRATE.chopWords.make({P},5);CRATE.mxSave()")
    assert "wnote" not in part(page) and part(page)["wvel"]
    page.evaluate(f"CRATE.vcTuneToggle({SID})")
    page.wait_for_timeout(600)
    assert any(part(page)["wnote"])


def test_a_word_moved_takes_its_note_and_strength_along(app):
    page = app.page
    new(app)
    p = part(page)
    s = next(s for s in starts(p)[1:] if p["seq"][s - 1] < 0)
    L = next(i for i in range(1, 32) if s + i >= 32 or p["seq"][s + i] != p["seq"][s] or (p.get("nst") or [0] * 32)[s + i])
    page.evaluate(f"CRATE.skGridEdit.move({SID},{list(range(s, s + L))},0,-1,false)")
    q = part(page)
    assert q["wnote"][s - 1] == p["wnote"][s] and q["wvel"][s - 1] == p["wvel"][s] and q["wnote"][s] is None and q["wvel"][s] is None
    page.evaluate(f"CRATE.skGridEdit.remove({SID},{list(range(s - 1, s - 1 + L))})")
    assert part(page)["wnote"][s - 1] is None


OLD = dict(vbars=4, n=1, density=.875, run=[1, 3])


def test_find_chops_makes_an_old_chopper_one_of_words_in_one_step(app):
    page = app.page
    sid = new(app, OLD)
    p = part(page)
    assert "words" not in p and not any("words" in b for w, b in app.calls if w in ("pick", "vchop"))
    page.evaluate(f"{P}.loops[1].semis=3;CRATE.mxSave()")
    p = part(page)
    page.click(f'[data-mxrow="{sid}"] [data-trmore]')
    page.click(f'[data-mxvcfind="{sid}"]')
    page.wait_for_function(f"{P}.words===1", timeout=30000)
    settle(page)
    q = part(page)
    assert q["wnote"] and q["wvel"] and q["density"] == .5 and q["run"] == [2, 8] and q["n"] == p["n"] and not any(x.get("semis") for x in q["loops"])
    undo(page)
    settle(page)
    r = part(page)
    assert {k: v for k, v in r.items() if k != "ck"} == {k: v for k, v in p.items() if k != "ck"}


def test_no_whole_words_leaves_the_chopper_as_it_was(app):
    page = app.page
    sid = new(app, OLD)
    p = part(page)
    app.answers["vchop"] = lambda b: dict(url="hit.wav", dur=1, chops=[], lprop=[], bits=[]) if b.get("words") else pytest.fail("not asked again")
    page.route("**/hit.wav*", lambda r: r.fulfill(status=200, content_type="audio/wav", body=wav()))
    page.click(f'[data-mxrow="{sid}"] [data-trmore]')
    page.click(f'[data-mxvcfind="{sid}"]')
    page.wait_for_function("document.body.innerText.includes('No whole words were found')", timeout=20000)
    page.evaluate("CRATE.mxSync()")
    page.wait_for_timeout(600)
    assert part(page) == p


def wav():
    import io

    import numpy as np
    import soundfile as sf
    b = io.BytesIO()
    sf.write(b, np.zeros((44100, 2), np.float32), 44100, format="WAV")
    return b.getvalue()


# ------------------------------------------------------------------ its voices

@pytest.mark.parametrize("start", [START, OLD], ids=["words", "old"])
def test_next_changes_one_voice_and_nothing_else(app, start):
    page = app.page
    sid = new(app, start)
    p = part(page)
    other = [j for j, i in enumerate(p["loopOf"]) if i == 1]
    seen = {x["track"] for x in p["loops"]}
    for turn in range(2):
        t = page.evaluate(f"{P}.loops[0].track")
        page.click(f'[data-vvnext="{sid}:0"]')
        page.wait_for_function(f"{P}.loops[0].track!=={t}&&!{P}._vload&&JSON.parse({P}._vm.key).loops[0].track==={P}.loops[0].track", timeout=60000)
        settle(page)
        q = part(page)
        assert q["loops"][0]["track"] not in seen and q["loops"][1] == p["loops"][1]               # (never one it has had)
        seen.add(q["loops"][0]["track"])
        assert q["seq"] == p["seq"] and len(q["chops"]) == len(p["chops"]) and q["loopOf"] == p["loopOf"]
        for k in ("words", "wvel", "density", "run", "n", "vary", "drift", "fill", "acc", "rev"):
            assert q.get(k) == p.get(k), k
        if p.get("words"):
            mine = [s for s in starts(p) if p["seq"][s] in other]
            assert [q["wnote"][s] for s in mine] == [p["wnote"][s] for s in mine] and all(q["wnote"][s] for s in starts(q)) and not q["loops"][0].get("semis")
        else:
            assert "wnote" not in q
    undo(page)
    undo(page)
    settle(page)
    r = part(page)
    assert {k: r.get(k) for k in ("loops", "chops", "seq", "wnote")} == {k: p.get(k) for k in ("loops", "chops", "seq", "wnote")}


HAS = {1: 6, 2: 1, 3: 2, 4: 6, 5: 1, 6: 2, 7: 6}      # how many words each singer has here


def few_words(app):
    """The server's material, but each voice with as many words as HAS says (0: nothing is sung)."""
    def route(r):
        got = r.fetch()
        body, m = json.loads(r.request.post_data), got.json()
        if body.get("words"):
            m["lprop"] = [x[:HAS[lp["track"]]] for x, lp in zip(m["lprop"], body["loops"])]
            for i, b in enumerate(m["lprop"]):                       # (as real words do, a loop's first begins a hair before the loop itself)
                if i and b:
                    was, b[0][0] = b[0][0], round((next(x[5] for x in m["bits"] if x[0] == i) - .00025) / m["dur"], 6)
                    m["chops"] = [[b[0][0], c[1]] if c[0] == was else c for c in m["chops"]]
        r.fulfill(response=got, json=m)
    app.page.route("**/api/stems/vchop", route)


def words_of(p, loop):
    return len({tuple(c) for c, i in zip(p["chops"], p["loopOf"]) if i == loop})


def test_next_pressed_many_times_wears_nothing_down(app):
    """A voice of one or two words sings them on every key the last one had; the next with enough brings as many words back. The line stays."""
    page = app.page
    few_words(app)
    sid = new(app)
    p = part(page)
    keys = [p["loopOf"].count(i) for i in (0, 1)]
    assert sum(keys) == len(p["chops"]) == 5 and all(keys)
    seen = set()
    for turn in range(26):
        j = turn // 2 % 2 if turn < 20 else 0
        q, t = part(page), page.evaluate(f"{P}.loops[{j}].track")
        page.click(f'[data-vvnext="{sid}:{j}"]')
        page.wait_for_function(f"(p=>p.loops[{j}].track!=={t}&&!p._vload&&!p._loading&&JSON.parse(p._vm.key).loops[{j}].track===p.loops[{j}].track&&JSON.parse(p.vsig)[1][{j}][0]===p.loops[{j}].track)({P})", timeout=60000)
        r = part(page)
        now = r["loops"][j]["track"]
        assert (len(r["chops"]), r["loopOf"], r["seq"], starts(r), r["wvel"]) == (5, p["loopOf"], p["seq"], starts(p), p["wvel"]), (turn, now)
        assert words_of(r, j) == min(HAS[now], keys[j]), (turn, now)
        others = [s for s in starts(r) if r["loopOf"][r["seq"][s]] != j]
        assert [r["wnote"][s] for s in others] == [q["wnote"][s] for s in others] and all(r["wnote"][s] for s in starts(r))
        assert words_of(r, 1 - j) == words_of(q, 1 - j)
        seen.add(HAS[now])
    assert seen == {1, 2, 6}
    settle(page)
    before = part(page)
    for _ in range(2):
        t = page.evaluate(f"{P}.loops[1].track")
        page.click(f'[data-vvnext="{sid}:1"]')
        page.wait_for_function(f"(p=>p.loops[1].track!=={t}&&!p._vload&&!p._loading)({P})", timeout=60000)
        settle(page)
    undo(page)
    undo(page)
    settle(page)
    r = part(page)
    assert {k: r.get(k) for k in ("loops", "chops", "seq", "wnote", "wvel")} == {k: before.get(k) for k in ("loops", "chops", "seq", "wnote", "wvel")}


HOLD = """most=>{const api=CRATE.api,W=window.held={now:0,top:0,asked:[],fail:()=>false,never:()=>false};
  CRATE.api=async(path,b)=>{const v=path==='api/stems/vchop';if(v){W.asked.push(b.loops.map(l=>l.track));W.top=Math.max(W.top,++W.now)}
    try{const r=api(path,b);r.catch(()=>{});await new Promise(ok=>setTimeout(ok,Math.random()*most));if(W.never(path,b))await new Promise(()=>{});if(W.fail(path,b))throw Error('no answer');return await r}finally{if(v)W.now--}}}"""


def changed(p, r):
    """What of p's keys, line and words r hasn't, whatever voices it has now: {} when it holds. (A singer p began with may have more words there than HAS
    says: the first chops are the server's own.)"""
    out = {k: (p[k], r[k]) for k in ("loopOf", "seq", "wvel") if p[k] != r[k]}
    for i in (0, 1):
        t, few = r["loops"][i]["track"], min(HAS[r["loops"][i]["track"]], p["loopOf"].count(i))
        if words_of(r, i) != few and not (t == p["loops"][i]["track"] and words_of(r, i) == words_of(p, i)):
            out[i] = (t, words_of(r, i), few, p["loops"], r["loops"], p["chops"], r["chops"])
    return out


def agrees(page):
    """What it plays is of the voices it shows."""
    return page.evaluate(f"(p=>JSON.stringify(JSON.parse(p._vm.key).loops.map(l=>l.track))===JSON.stringify(p.loops.map(l=>l.track))&&JSON.stringify(JSON.parse(p.vsig)[1].map(l=>l[0]))===JSON.stringify(p.loops.map(l=>l.track)))({P})")


def test_next_holds_on_a_slow_server(app):
    """Every answer up to a second and a half late, in any order: one waveform is asked for at a time, and the last voices pressed are what is heard."""
    page = app.page
    few_words(app)
    sid = new(app)
    p = part(page)
    page.evaluate(HOLD, 1500)
    for turn in range(14):
        page.click(f'[data-vvnext="{sid}:{turn % 2}"]')
        page.wait_for_timeout(150)
    page.wait_for_function("!CRATE.chopVoices.now.BUSY", timeout=60000)
    settle(page)
    assert changed(p, part(page)) == {} and agrees(page)
    assert page.evaluate("held.top") == 1 and page.evaluate("held.asked.length") <= 8


def test_an_answer_that_fails_or_never_comes_ends_the_loading(app):
    page = app.page
    few_words(app)
    sid = new(app)
    p = part(page)
    page.evaluate(HOLD, 50)
    page.evaluate("held.fail=(path)=>path==='api/stems/vchop'")
    same = lambda: {k: part(page).get(k) for k in ("loops", "chops", "seq", "wnote", "artist")} == {k: p.get(k) for k in ("loops", "chops", "seq", "wnote", "artist")}
    page.click(f'[data-vvnext="{sid}:0"]')
    page.wait_for_function("document.body.innerText.includes('the one before it stays')", timeout=20000)
    settle(page)
    assert same() and agrees(page)
    page.evaluate("held.fail=()=>false;held.never=(path)=>path==='api/stems/vchop';CRATE.MX.vcLimitMs=600")
    page.click(f'[data-vvnext="{sid}:1"]')
    page.wait_for_function("held.asked.length>=2", timeout=10000)
    settle(page)
    assert same() and agrees(page)
    page.evaluate("held.never=()=>false;delete CRATE.MX.vcLimitMs")
    page.click(f'[data-vvnext="{sid}:1"]')
    page.wait_for_function(f"{P}.loops[1].track!=={p['loops'][1]['track']}&&!{P}._loading", timeout=30000)
    settle(page)
    assert changed(p, part(page)) == {} and agrees(page)
    # the list fails, and the deal in its place comes late: a press after it is not undone by it
    page.evaluate("held.fail=(path)=>path==='api/stems/voices';CRATE.MX.bpm=121;CRATE.mxSync()")
    settle(page)
    for j in (0, 0, 1):
        page.click(f'[data-vvnext="{sid}:{j}"]')
    page.wait_for_function("!CRATE.chopVoices.now.BUSY", timeout=30000)
    settle(page)
    assert changed(p, part(page)) == {} and agrees(page)


def test_an_answer_that_comes_after_the_track_or_the_mix_is_gone(app):
    page = app.page
    few_words(app)
    sid = new(app)
    page.evaluate(HOLD, 0)
    p = part(page)
    page.evaluate("(()=>{const api=CRATE.api;CRATE.api=async(p,b)=>{const r=await api(p,b);if(p==='api/stems/vchop')await new Promise(ok=>setTimeout(ok,1500));return r}})()")
    page.click(f'[data-vvnext="{sid}:0"]')
    page.wait_for_function("held.asked.length===1", timeout=10000)
    undo(page)                                                              # (back before the press while its answer is on its way)
    settle(page)
    assert part(page)["loops"] == p["loops"] and agrees(page)
    page.click(f'[data-vvnext="{sid}:0"]')
    page.wait_for_function("held.asked.length===2", timeout=10000)
    page.click(f'[data-mxshut="{sid}"]')                                    # the track taken out
    page.wait_for_function(f"!CRATE.MX.slots['{sid}']", timeout=5000)
    page.wait_for_timeout(2500)
    assert page.evaluate(f"!CRATE.MX.slots['{sid}']&&!CRATE.chopVoices.now.BUSY")
    undo(page)
    settle(page)
    assert part(page)["loopOf"] == p["loopOf"] and agrees(page)


def test_a_song_that_goes_from_one_place_to_the_other_takes_no_keys_with_it(app):
    """Both voices changed before either is in, the second one's song now the first's: each place keeps its own keys."""
    page = app.page
    few_words(app)
    sid = new(app)
    p = part(page)
    a, b = (x["track"] for x in p["loops"])
    c = next(t for t in HAS if t not in (a, b))
    page.evaluate(f"""(async()=>{{const v=(track,artist)=>({{track,artist,bar0:20,n:4,k:1,semis:0,title:'x'}});
        await CRATE.chopVoices.use('{sid}',1,v({c},'c'),'next');await CRATE.chopVoices.use('{sid}',0,v({b},'b'),'next')}})()""")
    page.wait_for_function(f"{P}.loops[0].track==={b}&&{P}.loops[1].track==={c}&&!{P}._loading", timeout=30000)
    settle(page)
    page.click(f'[data-vvnext="{sid}:1"]')
    settle(page)
    r = part(page)
    assert (r["loopOf"], r["seq"], len(r["chops"])) == (p["loopOf"], p["seq"], 5) and agrees(page)


def test_next_pressed_before_an_opened_mix_is_in_keeps_the_line(app):
    page = app.page
    few_words(app)
    sid = new(app)
    page.evaluate("CRATE.mxSave()")
    p = part(page)
    held, late = [], [True]
    page.route("**/api/stems/vchop", lambda r: held.append(r) if late else r.fallback())
    page.reload()
    page.evaluate("document.querySelector('#tabM').click()")
    page.wait_for_selector(f'[data-vvnext="{sid}:0"]')
    assert page.evaluate(f"!{P}._vm")                                        # (its waveform isn't there yet)
    page.click(f'[data-vvnext="{sid}:0"]')
    page.wait_for_timeout(300)
    late.clear()
    for r in held:
        r.fallback()
    page.wait_for_function(f"{P}._vm&&!{P}._loading&&!{P}._vload", timeout=60000)
    settle(page)
    r = part(page)
    assert r["loops"][0]["track"] != p["loops"][0]["track"] and changed(p, r) == {} and agrees(page)


def test_next_holds_when_pressed_fast_and_right_after_an_undo(app):
    page = app.page
    few_words(app)
    sid = new(app)
    p = part(page)
    for turn in range(16):
        page.click(f'[data-vvnext="{sid}:{turn % 2}"]')
        page.wait_for_timeout(90)
    settle(page)
    assert changed(p, part(page)) == {} and agrees(page)
    for turn in range(5):
        page.evaluate("document.activeElement.blur()")
        page.keyboard.press("Meta+z")
        page.click(f'[data-vvnext="{sid}:{turn % 2}"]')
        if turn % 2:
            settle(page)
    settle(page)
    assert changed(p, part(page)) == {} and agrees(page)


def test_an_undo_before_the_server_answers_says_when_it_is_done(app):
    """Next, and an undo before its answer: the chopper is not left "finding chops…". An undo to other voices: it says so until it has their waveform."""
    page = app.page
    few_words(app)
    sid = new(app)
    p = part(page)
    page.evaluate("""()=>{const api=CRATE.api;window.held=[];window.hold=true;
      CRATE.api=async(path,b)=>{if(hold&&path==='api/stems/info')await new Promise(ok=>held.push(ok));return api(path,b)};window.letGo=()=>{hold=false;held.splice(0).forEach(f=>f())}}""")
    sub = f"document.querySelector('[data-mxrow=\"{sid}\"] .mxsrc .sub').textContent"
    undo = lambda: (page.evaluate("document.activeElement.blur()"), page.keyboard.press("Meta+z"))
    page.click(f'[data-vvnext="{sid}:0"]')
    page.wait_for_function(f"{P}.loops[0].track!=={p['loops'][0]['track']}&&held.length")
    undo()
    page.wait_for_function(f"{P}.loops[0].track==={p['loops'][0]['track']}&&held.length>1")
    page.evaluate("letGo()")
    page.wait_for_function(f"!{P}._loading", timeout=8000)
    assert "finding chops" not in page.evaluate(sub)
    settle(page)
    assert changed(p, part(page)) == {} and agrees(page)
    for j in (0, 1):                                                         # two voices changed, each heard, then one of them undone
        page.click(f'[data-vvnext="{sid}:{j}"]')
        settle(page)
    page.evaluate("hold=true")
    undo()
    page.wait_for_function("held.length")
    assert page.evaluate(f"!!{P}._loading") and not agrees(page) and "finding chops" in page.evaluate(sub)
    page.evaluate("letGo()")
    settle(page)
    assert changed(p, part(page)) == {} and agrees(page)


def test_what_sounds_is_lit_also_after_it_was_out_of_sight_or_drawn_again(app):
    """The line on a chopper's waveform, the chop that sounds, its row and its step in the roll: moving while it plays, on screen again, drawn again."""
    page = app.page
    sid = new(app)
    page.set_viewport_size({"width": 1280, "height": 560})
    page.evaluate("CRATE.mxPlay(true)")
    box = f'[data-vcbox="{sid}"]'
    lit = f"""()=>{{const b=document.querySelector('{box}'),h=b.querySelector('.vcrh');return {{x:h.style.display==='block'?h.style.getPropertyValue('--x'):'',sec:b.querySelectorAll('[data-vcsec].now').length,
      row:b.querySelectorAll('[data-vcrow].now').length,cell:b.querySelectorAll('.mxskc.now').length,which:[...b.querySelectorAll('.mxskc.now')].map(e=>e.dataset.skcell).join()}}}}"""

    def goes_on():
        page.evaluate("s=>document.querySelector(s).scrollIntoView({block:'center'})", box)
        page.wait_for_function(f"(o=>o.x&&o.sec&&o.row&&o.cell===1)(({lit})())", timeout=15000)
        was = page.evaluate(lit)
        page.wait_for_function(f"was=>(o=>o.x&&o.x!==was.x&&o.which&&o.which!==was.which&&o.cell===1)(({lit})())", arg=was, timeout=15000)      # another step, and only that one
    goes_on()
    page.evaluate("()=>{const d=document.createElement('div');d.id='far';d.style.height='3000px';document.querySelector('#list').prepend(d);d.scrollIntoView({block:'start'})}")
    page.wait_for_timeout(500)
    assert page.evaluate(f"document.querySelector('{box}').getBoundingClientRect().top>innerHeight+400")
    was = page.evaluate(lit)
    page.wait_for_timeout(700)
    assert page.evaluate(lit) == was                                                   # (out of sight nothing of it is touched)
    page.evaluate("document.querySelector('#far').remove()")
    goes_on()
    page.evaluate(f"CRATE.TR.set('{sid}','vcacc',60)")                                 # its row is drawn again
    goes_on()
    page.evaluate("CRATE.mxPlay(false)")


class Cleaning:
    """api/stems/cleannow, as the agreement has it: 4 minutes a song. at: how far it is; full: no room in memory."""
    def __init__(self, dirty):
        self.dirty, self.left, self.waits, self.failed, self.full, self.asked = set(dirty), [], None, [], False, []

    def __call__(self, body):
        self.asked.append(body)
        own = [t for t in body.get("tracks") or [] if t in self.dirty]
        if body.get("stop"):
            self.left = []
        if body.get("go"):
            if self.full:
                return {"_status": 400, "error": "cleaning needs about 6 GB of free memory, and there isn't that much now: close something large first"}
            self.left += [t for t in own if t not in self.left]
        todo = [t for t in own if t not in self.left]
        return dict(left=self.left, at=self.left[0] if self.left and not self.waits else None, secs=240 * len(self.left), waits=self.waits if self.left else None,
                    failed=self.failed, todo=todo, takes=240 * len(todo))


def test_voices_are_cleaned_now_when_asked_with_its_time_a_stop_and_its_reason(app):
    page = app.page
    clean = app.answers["cleannow"] = Cleaning(range(1, 8))
    page.evaluate("CRATE.MX.cleanPollMs=200")
    sid = new(app)
    row, text = f'.vcclean[data-cn="{sid}"]', lambda: page.inner_text(f'.vcclean[data-cn="{sid}"]').replace("\n", " ").strip()
    page.wait_for_selector(row + " [data-cngo]")
    assert text() == "Clean these 2 voices now about 8 min" and not any(b.get("go") for b in clean.asked)
    page.click(f'[data-mxrow="{sid}"] [data-trmore]')                                 # the same in its ⋯
    assert page.inner_text(f'[data-mxrow="{sid}"] .trmenu [data-cngo]') == "Clean these 2 voices now (about 8 min)"
    page.click(f'[data-mxrow="{sid}"] [data-trmore]')
    clean.full = True
    page.click(row + " [data-cngo]")
    page.wait_for_function(f"document.querySelector('{row}').innerText.includes('close something large first')")          # refused: said as it is, and it can be tried again
    clean.full = False
    draws = page.evaluate(f"(e=>{{e.mine=1;return 1}})(document.querySelector('[data-mxrow=\"{sid}\"]'))")
    page.click(row + " [data-cngo]")
    page.wait_for_selector(row + " [data-cnstop]")
    assert text() == "Cleaning these 2 voices, about 8 min left Stop" and "large" not in text()
    clean.waits = "playing"
    page.wait_for_function(f"document.querySelector('{row}').innerText.includes('waits until the mix stops')")
    clean.waits = "memory"
    page.wait_for_function(f"document.querySelector('{row}').innerText.includes('waits for free memory')")
    clean.waits, one = None, clean.left[0]
    clean.dirty.discard(one)
    clean.left = clean.left[1:]                                                        # one is done
    page.wait_for_function(f"document.querySelector('{row}').innerText.startsWith('Cleaning this voice, about 4 min left')")
    page.click(row + " [data-cnstop]")
    page.wait_for_selector(row + " [data-cngo]")
    assert text() == "Clean this voice now about 4 min" and clean.left == []
    clean.failed = list(clean.dirty)
    page.wait_for_function(f"document.querySelector('{row}').innerText.includes('couldn’t be cleaned, so it plays as it is')")
    clean.failed, clean.dirty = [], set()                                              # nothing left to clean: nothing to see, and nothing asked any more
    page.wait_for_selector(row, state="hidden")
    n = len(clean.asked)
    page.wait_for_timeout(900)
    assert len(clean.asked) == n and draws and page.evaluate(f"document.querySelector('[data-mxrow=\"{sid}\"]').mine") == 1     # (the tracks were never drawn again for it)
    clean.dirty = set(range(1, 8))
    page.click(f'[data-vvnext="{sid}:0"]')                                             # another voice: asked again
    page.wait_for_selector(row + " [data-cngo]")
    page.evaluate(f"(p=>{{p.clean=false;CRATE.mxSave()}})({P})")
    page.evaluate(f"CRATE.TR.set('{sid}','vcacc',60)")
    page.wait_for_selector(row, state="hidden")                                        # Clean vocal off: nothing to offer


def test_where_all_is_clean_or_the_server_does_not_know_it_nothing_is_seen(app):
    page = app.page
    app.answers["cleannow"] = Cleaning([])
    page.evaluate("CRATE.MX.cleanPollMs=100")
    sid = new(app)
    page.wait_for_timeout(500)
    assert not page.is_visible(f'.vcclean[data-cn="{sid}"]') and len(app.asked("cleannow")) == 1
    app.answers["cleannow"] = lambda b: {"_status": 404, "error": "unknown"}
    page.click(f'[data-vvnext="{sid}:0"]')
    settle(page)
    page.wait_for_timeout(400)
    assert not page.is_visible(f'.vcclean[data-cn="{sid}"]') and len(app.asked("cleannow")) == 2


def test_a_hit_that_has_ended_is_taken_out_of_the_track(app):
    """Nothing of a chopper's hits is left on its chain once they are over, however long it plays."""
    page = app.page
    sid = new(app)
    page.evaluate(f"""(()=>{{const to={P}._c.in,C=AudioNode.prototype.connect,D=AudioNode.prototype.disconnect;window.ON=new Set();window.HITS=0;
      AudioNode.prototype.connect=function(x,...a){{if(x===to){{ON.add(this);HITS++}}return C.call(this,x,...a)}};AudioNode.prototype.disconnect=function(...a){{ON.delete(this);return D.apply(this,a)}}}})()""")
    page.evaluate("CRATE.mxPlay(true)")
    page.wait_for_function("HITS>=6", timeout=30000)
    page.evaluate("CRATE.mxPlay(false)")
    page.wait_for_function("ON.size===0", timeout=8000)


def test_a_line_generated_from_few_words_is_of_those_words(app):
    page = app.page
    few_words(app)
    sid = new(app)
    page.evaluate(f"(()=>{{const p={P};p.chops=p.chops.map((c,j)=>p.chops[j%2]);CRATE.mxSave()}})()")
    for _ in range(4):
        page.click(f'[data-skrand="{sid}"]')
        page.wait_for_timeout(300)
        p = part(page)
        on = [p["seq"][s] for s in starts(p)]
        assert len(p["chops"]) == 5 and set(on) == {0, 1}      # (not the same word on other keys)


def test_a_voice_where_nothing_is_sung_is_not_taken(app, monkeypatch):
    page = app.page
    few_words(app)
    sid = new(app)
    p = part(page)
    have = {x["track"] for x in p["loops"]}
    mute = next(t for t in HAS if t not in have)
    monkeypatch.setitem(HAS, mute, 0)
    app.answers["voices"] = lambda b: dict(voices=[dict(track=mute, bar0=0, n=4, k=1, semis=0, artist="A", title="T", kept=False, why="")], more=False)
    page.click(f'[data-vvnext="{sid}:0"]')
    page.wait_for_function("document.body.innerText.includes('Nothing is sung there')", timeout=30000)
    settle(page)
    q = part(page)
    assert {k: q.get(k) for k in ("loops", "chops", "seq", "wnote", "wvel", "artist")} == {k: p.get(k) for k in ("loops", "chops", "seq", "wnote", "wvel", "artist")}


def test_next_without_the_list_deals_one(app):
    page = app.page
    app.answers["voices"] = lambda b: dict(_status=500, error="no list")
    sid = new(app)
    t, n = page.evaluate(f"{P}.loops[1].track"), len(app.asked("pick"))
    page.click(f'[data-vvnext="{sid}:1"]')
    page.wait_for_function(f"{P}.loops[1].track!=={t}", timeout=30000)
    assert app.asked("pick")[n]["words"] == 1
    settle(page)


def test_a_chip_plays_its_phrase_and_the_line_waits(app):
    page = app.page
    sid = new(app, stop=False)
    chip = page.locator(f'[data-vvhear="{sid}:0"]')
    chip.click()
    page.wait_for_function("(x=>x&&x.src)(CRATE.chopVoices.now.PLAY)", timeout=20000)
    x = page.evaluate("(x=>({t:x.t,end:x.end,t0:x.t0,bar:CRATE.explore.clock().bar}))(CRATE.chopVoices.now.PLAY)")
    bars = (x["t"] - x["t0"]) / x["bar"]
    assert bars == pytest.approx(round(bars), abs=1e-3) and x["end"] - x["t"] == pytest.approx(8, abs=.1)     # (from a bar line, its four bars)
    rq = app.asked("render")[-1]
    assert rq["stem"] == "vocals" and rq["track"] == page.evaluate(f"{P}.loops[0].track") and rq["n"] == 4 and rq["bpm"] == 120
    page.wait_for_function("document.querySelector('.vcloop .vcv-hear').classList.contains('on')", timeout=10000)
    page.wait_for_timeout(1500)
    rings = f"{P}._sk.filter(e=>e.step!=null&&e.t>={x['t']}-.001&&e.t<{x['end']}-.25&&e.end>e.t+.01).length"
    assert page.evaluate(rings) == 0                                                              # its line is held back meanwhile
    chip.click()
    assert page.evaluate("CRATE.chopVoices.now.PLAY") is None
    page.wait_for_function(f"{P}._sk.some(e=>e.step!=null&&e.t>AC.currentTime-1&&e.end>e.t+.05)", timeout=10000)     # and goes on
    # stopped: at once
    page.evaluate("CRATE.mxPlay(false)")
    page.locator(f'[data-vvhear="{sid}:1"]').click()
    page.wait_for_function("(x=>x&&x.src&&x.t<AC.currentTime+.2)(CRATE.chopVoices.now.PLAY)", timeout=10000)
    page.evaluate("CRATE.mxPlay(true)")
    page.wait_for_function("!CRATE.chopVoices.now.PLAY", timeout=5000)                             # (the mix started: it gives way)


LIST = [dict(track=5, bar0=4, n=4, k=1, semis=0, artist="Singer 5", title="Song 5", kept=True, why="you hearted it", words="only the night"),
        dict(track=6, bar0=8, n=4, k=1, semis=2, artist="Singer 6", title="Song 6", kept=True, why="used in 3 of your mixes"),
        dict(track=7, bar0=0, n=4, k=1, semis=0, artist="Singer 7", title="Song 7", kept=False, why="sounds like voices you keep")]


def stand_in(b):
    a, z = b["offset"], b["offset"] + 2
    return dict(voices=LIST[a:z], more=z < len(LIST))


def test_the_list_is_heard_kept_and_chosen_from(app):
    page = app.page
    app.answers["voices"] = stand_in
    sid = new(app)
    p = part(page)
    page.click(f'[data-vvopen="{sid}:1"]')
    rows = page.locator(".vcv-row")
    page.wait_for_function("document.querySelectorAll('.vcv-row').length===2")
    assert "only the night" in rows.nth(0).inner_text() and "kept" in rows.nth(0).inner_text() and "you hearted it" in rows.nth(0).inner_text()
    assert part(page) == p and app.asked("voices")[0]["bars"] == 4                                  # (looking changes nothing)
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        page.locator(f'[data-mxrow="{sid}"]').screenshot(path=os.path.join(SHOTS, "list.png"))
    page.click("[data-vvmore]")
    page.wait_for_function("document.querySelectorAll('.vcv-row').length===3&&document.querySelector('[data-vvmore]').disabled")
    assert app.asked("voices")[-1]["offset"] == 2
    # heard
    rows.nth(1).locator(".vcv-hear").click()
    page.wait_for_function("(x=>x&&x.src)(CRATE.chopVoices.now.PLAY)", timeout=20000)
    rq = app.asked("render")[-1]
    assert (rq["track"], rq["bar0"], rq["semis"]) == (6, 8, 2) and part(page) == p
    # kept for next time, and taken out again
    rows.nth(2).locator(".vcv-love").click()
    page.wait_for_function("document.querySelectorAll('.vcv-love.on').length===1")
    kept = app.asked("layer_save")[-1]
    assert kept["role"] == "vocals" and kept["part"]["track"] == 7 and kept["part"]["stem"] == "vocals"
    page.wait_for_timeout(500)
    rows.nth(2).locator(".vcv-love").click()
    page.wait_for_function("document.querySelectorAll('.vcv-love.on').length===0")
    page.wait_for_timeout(400)
    assert app.asked("layer_unfav") and part(page) == p
    # taken
    rows.nth(0).locator(".vcv-use").click()
    page.wait_for_function(f"{P}.loops[1].track===5&&JSON.parse({P}._vm.key).loops[1].track===5&&!{P}._vload", timeout=60000)
    settle(page)
    q = part(page)
    assert q["loops"][1]["bar0"] == 4 and q["loops"][1]["words"] == "only the night" and q["loops"][0] == p["loops"][0] and q["seq"] == p["seq"]
    assert page.locator(".vcv-row.now").count() == 1 and "this one" in page.locator(".vcv-row.now").inner_text() and "only the night" in page.locator(".vcloop").nth(1).inner_text()
    page.keyboard.press("Escape")
    assert page.locator("section.vcv").count() == 0
    undo(page)
    settle(page)
    assert part(page)["loops"] == p["loops"] and part(page)["chops"] == p["chops"]


def test_any_song_is_found_by_its_name(app):
    page = app.page
    sid = new(app)
    t = page.evaluate(f"{P}.loops[0].track")
    want = next(x for x in range(1, 8) if x not in page.evaluate(f"{P}.loops.map(l=>l.track)"))
    page.click(f'[data-vvopen="{sid}:0"]')
    page.fill("[data-vvq]", f"song {want}")
    page.wait_for_function("document.querySelectorAll('.vcv-row').length===1")
    assert page.evaluate("document.activeElement.matches('[data-vvq]')") and "120 bpm" in page.locator(".vcv-row").inner_text()
    page.fill("[data-vvq]", "nobody at all")
    assert "Nothing of yours is called" in page.locator("[data-vvlist]").inner_text()
    page.fill("[data-vvq]", f"singer {want}")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    page.wait_for_function(f"{P}.loops[0].track==={want}", timeout=30000)
    settle(page)
    rq = app.asked("pick")[-1]
    assert rq["track"] == want and rq["words"] == 1 and t != want
    page.click("[data-vvq]")
    page.keyboard.press("Escape")                                                                    # (first what is looked for, then the list)
    assert page.locator("section.vcv").count() == 1 and page.input_value("[data-vvq]") == ""
    page.keyboard.press("Escape")
    assert page.locator("section.vcv").count() == 0


def test_the_list_says_when_it_has_none_or_fails(app):
    page = app.page
    app.answers["voices"] = lambda b: dict(voices=[], more=False)
    sid = new(app)
    page.click(f'[data-vvopen="{sid}:0"]')
    page.wait_for_function("document.querySelector('[data-vvlist]').innerText.includes('No voice here suits this mix')")
    page.evaluate("CRATE.MX.bpm=121;CRATE.mxSave()")
    app.answers["voices"] = lambda b: dict(_status=500, error="broken")
    page.click("[data-vvclose]")
    page.click(f'[data-vvopen="{sid}:0"]')
    page.wait_for_function("document.querySelector('[data-vvlist]').innerText.includes('The list could not be made')")


# ------------------------------------------------------------------ Explore

def test_explore_has_ideas_for_words_and_says_what_an_old_one_needs(app):
    page = app.page
    app.answers["under"] = lambda b: dict(bars=8, beats=([F] * 4 + [G] * 4) * 4)
    sid = new(app, stop=False)
    p = part(page)
    page.click(f'[data-xopen="{sid}"]')
    page.wait_for_function("CRATE.explore.now&&CRATE.explore.now.pages[0].ideas.length", timeout=10000)
    names = page.locator(".mxx-name").all_inner_texts()
    assert names[0] == "Yours" and "A line that climbs" in names, names
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        page.locator(".mxx-name", has_text="A line that climbs").click()
        page.wait_for_timeout(500)
        page.locator(f'[data-mxrow="{sid}"]').screenshot(path=os.path.join(SHOTS, "explore.png"))
    page.locator(".mxx-name", has_text="A line that climbs").click()
    page.wait_for_function("document.querySelector('.mxx-name.heard')&&document.querySelector('.mxx-name.heard').innerText.includes('climbs')", timeout=15000)
    at = page.evaluate("AC.currentTime")
    page.wait_for_function(f"AC.currentTime>{at}+2")
    assert part(page) == p                                                                           # (heard, not kept)
    page.click('[data-x="keep"]')
    page.wait_for_timeout(700)
    q = part(page)
    assert q["n"] == 8 and len(q["seq"]) == 128 == len(q["wnote"]) == len(q["wvel"]) and q["words"] == 1 and q["chops"] == p["chops"]
    undo(page)
    assert part(page)["seq"] == p["seq"] and part(page)["wnote"] == p["wnote"]


def test_an_old_chopper_is_told_to_find_its_words(app):
    page = app.page
    sid = new(app, OLD)
    page.click(f'[data-xopen="{sid}"]')
    assert "Press Find chops" in page.locator(".mxx").inner_text()


def test_a_voice_kept_in_the_list_comes_back_first_and_is_logged_with_its_mix(app, vc_site):
    """The page and the real server: hearted in one list, offered as that in the next and dealt first to a new chopper; let go, it isn't any more."""
    page = app.page
    first = lambda: page.evaluate("async id=>(await CRATE.api('api/stems/voices',{state:CRATE.mxState(),slot:id,n:8,avoid:[],bars:4})).voices", sid)
    sid = new(app)
    page.click(f'[data-vvopen="{sid}:1"]')
    page.wait_for_selector(".vcv-row", timeout=30000)
    rows = page.locator(".vcv-row")
    n = page.evaluate("[...document.querySelectorAll('.vcv-row')].findLastIndex(e=>e.querySelector('.vcv-love')&&!/this one|in this chopper/.test(e.innerText))")
    assert not any(v["kept"] for v in first())
    try:
        rows.nth(n).locator(".vcv-love").click()
        page.wait_for_function("document.querySelectorAll('.vcv-love.on').length===1")
        for _ in range(50):
            if app.asked("voiced"):
                break
            page.wait_for_timeout(100)
        log = app.asked("voiced")[-1]
        assert log["did"] == "heart" and log["slot"] == sid and log["state"]["bpm"] == 120
        page.wait_for_timeout(500)
        got = first()
        assert [v["kept"] for v in got][:2] == [True, False] and got[0]["why"] == "you hearted it" and got[0]["track"] == log["voice"]["track"]
        page.keyboard.press("Escape")
        page.evaluate("CRATE.MX.recent={}")
        new(app)
        other = page.evaluate("CRATE.MX.order.at(-1)")
        ask = [b for b in app.asked("pick") if b.get("kept")][-1]
        assert ask["words"] == 1 and page.evaluate("id=>CRATE.MX.slots[id].loops[0].track", other) == got[0]["track"]
    finally:
        page.evaluate("async()=>{for(const x of (await CRATE.api('api/stems/layers',{})).layers||[])if(x.role==='vocals')await CRATE.api('api/stems/layer_unfav',{key:x.key})}")
    assert not any(v["kept"] for v in first())
