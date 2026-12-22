"""Save as default for new <stem> slicers: a Step Slicer track's settings kept on the server as the start of every new slicer
of that stem (the fixture's songs have drums and bass stems, so bass stands in for vocals; the code is stem-blind). And the
older default for every slicer whatever its stem (the kind "skip"), saved when the menu had two: still applied, until a
stem's is saved or Reset."""
import json
import time
import urllib.request

import pytest
from conftest import set_dens, dens_val, set_run, run_val, add_track, set_sknum, sknum_val
from test_drum_skipper import page, skipper_site  # noqa: F401  (the fixtures)

pytestmark = pytest.mark.ui

IDS = "Object.keys(CRATE.MX.slots).filter(k=>CRATE.MX.roles[k]==='skip')"


def dealt(page, count, known=()):
    page.wait_for_function(f"(()=>{{const ids={IDS}.filter(k=>!{json.dumps(list(known))}.includes(k));const p=ids.length&&CRATE.MX.slots[ids[0]];"
                           f"return p&&p.loops&&p.loops.length==={count}&&p.loops.every(l=>l._buf)&&!p._loading}})()", timeout=90000)
    ids = [k for k in page.evaluate(IDS) if k not in known]
    if page.evaluate("CRATE.MX.on"):
        page.click("#mxplay")
    page.wait_for_function("!CRATE.MX.on")
    return ids[0]


def new_slicer(page, count=4, known=()):
    add_track(page, "skip")
    return dealt(page, count, known)


def to_stem(page, sid, stem, count):
    page.select_option(f'[data-skfrom="{sid}"]', stem)
    page.wait_for_function(f"(()=>{{const p=CRATE.MX.slots['{sid}'];return p&&p.from==='{stem}'&&p.loops.length==={count}"
                           "&&p.loops.every(l=>l._buf)&&!p._loading})()", timeout=90000)


def set_bass_slicer(page, sid):
    to_stem(page, sid, "bass", 4)
    time.sleep(1)                                           # (the deal's own save and redraw first)
    set_sknum(page, "skres", sid, 8)
    page.wait_for_function(f"CRATE.MX.slots['{sid}'].res===8")
    set_dens(page, sid, "0.6")
    page.wait_for_function(f"CRATE.MX.slots['{sid}'].density===0.6")
    set_sknum(page, "skcount", sid, 3)
    page.wait_for_function(f"(()=>{{const p=CRATE.MX.slots['{sid}'];return p.loops.length===3&&p.loops.every(l=>l._buf)&&!p._loading}})()", timeout=90000)
    page.evaluate(f"(()=>{{CRATE.MX.slots['{sid}'].rev=0.3;CRATE.mxSave()}})()")


def save_default(page, sid):
    page.click(f'[data-trmore="{sid}"]')
    item = page.locator(f'[data-mxsldefault="{sid}"]')
    assert item.inner_text() == "Save as default for new bass slicers"
    item.click()
    page.wait_for_selector("text=New bass slicers will start like this")


def server_defaults(page):
    return json.loads(urllib.request.urlopen(page.url.split("#")[0] + "api/stems/skip_defaults", data=b"{}", timeout=10).read())["defaults"]


def settings(page, sid):
    return page.evaluate(f"(()=>{{const p=CRATE.MX.slots['{sid}'];return {{n:p.loops.length,len:p.n||1,res:p.res,dens:p.density,rev:p.rev||0,from:p.from||'drums',bufs:p.loops.every(l=>l._buf)}}}})()")


def test_a_saved_default_starts_every_new_slicer_of_that_stem(page):
    first = new_slicer(page)
    set_bass_slicer(page, first)
    save_default(page, first)
    d = server_defaults(page)["bass"]
    assert (d["count"], d["res"], d["density"], d["fx"]["rev"]) == (3, 8, 0.6, 0.3) and "loops" not in d and "seq" not in d
    second = new_slicer(page, 4, [first])
    assert settings(page, second)["n"] == 4 and settings(page, second)["res"] == 16      # (a drums slicer is unaffected)
    to_stem(page, second, "bass", 3)
    s = settings(page, second)
    assert (s["n"], s["res"], s["dens"], s["rev"], s["bufs"]) == (3, 8, 0.6, 0.3, True)
    assert page.evaluate(f"CRATE.MX.slots['{second}'].seq.length") == 8 and page.evaluate(f"CRATE.MX.slots['{second}'].loops[0].track") is not None


def test_a_slicer_you_changed_keeps_its_settings_when_its_stem_changes(page):
    first = new_slicer(page)
    set_bass_slicer(page, first)
    save_default(page, first)
    other = new_slicer(page, 4, [first])
    set_sknum(page, "skres", other, 32)
    page.wait_for_function(f"CRATE.MX.slots['{other}'].res===32")
    to_stem(page, other, "bass", 4)
    assert settings(page, other)["res"] == 32 and settings(page, other)["n"] == 4


def test_the_default_survives_a_reload_and_a_new_mix_and_saving_again_replaces_it(page):
    first = new_slicer(page)
    set_bass_slicer(page, first)
    save_default(page, first)
    page.evaluate("localStorage.clear()")                   # (a new mix: nothing of this one is left in the browser)
    page.reload()
    page.click("#tabM")
    page.wait_for_selector("#mxadd")
    fresh = new_slicer(page)
    to_stem(page, fresh, "bass", 3)
    s = settings(page, fresh)
    assert (s["n"], s["res"], s["dens"], s["rev"]) == (3, 8, 0.6, 0.3)
    set_sknum(page, "skcount", fresh, 2)    # (set it another way and save again: the new one replaces the old)
    page.wait_for_function(f"CRATE.MX.slots['{fresh}'].loops.length===2")
    set_dens(page, fresh, "0.4")
    page.wait_for_function(f"CRATE.MX.slots['{fresh}'].density===0.4")
    time.sleep(0.2)
    save_default(page, fresh)
    d = server_defaults(page)["bass"]
    assert (d["count"], d["density"]) == (2, 0.4)
    third = new_slicer(page, 4, [fresh])
    to_stem(page, third, "bass", 2)
    s = settings(page, third)
    assert (s["n"], s["dens"], s["res"]) == (2, 0.4, 8)


# ---------------------------------------------------------------- one choice, and the older default for every slicer

OLD = dict(res=8, density=0.5, run=[2, 2], db=-7, rev=0.4, vary=30, accAmt=80)   # (as "Save as default for new Step Slicer tracks" kept it)


def api(page, what, body):
    req = urllib.request.Request(page.url.split("#")[0] + "api/stems/" + what, data=json.dumps(body).encode())
    return json.loads(urllib.request.urlopen(req, timeout=10).read())["defaults"]


def menu(page, sid):
    """The track's ⋯ menu's items about defaults, and shut again."""
    page.click(f'[data-trmore="{sid}"]')
    said = [x.strip() for x in page.locator(f'[data-mxrow="{sid}"] .trmenu button').all_inner_texts() if "default" in x]
    page.keyboard.press("Escape")
    return said


def reset(page, sid):
    page.click(f'[data-trmore="{sid}"]')
    page.click(f'[data-mxkdreset="{sid}"]')


def had(page, old, stems=None):
    """The page opened with these defaults already saved (the older one, and per stem), nothing in the mixer."""
    for stem in ("drums", "bass"):
        api(page, "skip_default_save", dict(stem=stem, data=(stems or {}).get(stem)))
    api(page, "kind_default_save", dict(kind="skip", data=old))
    page.evaluate("localStorage.clear()")
    page.reload()
    page.click("#tabM")
    page.wait_for_selector("#mxadd")


def look(page, sid):
    return page.evaluate(f"(()=>{{const p=CRATE.MX.slots['{sid}'];return {{n:p.loops.length,res:p.res,dens:p.density,run:p.run,db:p.db,rev:p.rev||0,vary:p.vary||0,acc:p.accAmt??50,seq:p.seq.length}}}})()")


BUILT = dict(n=4, res=16, dens=0.875, run=[1, 3], db=-2, rev=0, vary=0, acc=50, seq=16)


def test_the_slicers_menu_has_one_save_as_default_and_reset_only_when_one_is_saved(page):
    had(page, None)
    sid = new_slicer(page)
    assert menu(page, sid) == ["Save as default for new drums slicers"]
    page.evaluate(f"(()=>{{const p=CRATE.MX.slots['{sid}'];p.accAmt=20;p.acond={{fx:[{{fx:'reverse',fw:.3}}]}};CRATE.mxSave()}})()")
    page.click(f'[data-trmore="{sid}"]')
    page.click(f'[data-mxsldefault="{sid}"]')
    page.wait_for_selector("text=New drums slicers will start like this")
    assert menu(page, sid) == ["Save as default for new drums slicers", "Reset default"]
    second = new_slicer(page, 4, [sid])                                          # (Accent and the rule for every step are in it too)
    assert page.evaluate(f"(p=>[p.accAmt,p.acond.fx[0].fx])(CRATE.MX.slots['{second}'])") == [20, "reverse"]
    reset(page, second)
    page.wait_for_selector("text=New drums slicers start as built in")
    assert server_defaults(page) == {} and menu(page, second) == ["Save as default for new drums slicers"]


def test_an_older_default_for_every_slicer_still_applies_and_reset_clears_it(page):
    """Saved before the menu had one item: a new slicer takes it over the stem's own (whose layer count it never had), as
    before; Reset default is offered and takes both away."""
    had(page, OLD, dict(drums=dict(count=3, n=1, res=32, run=[1, 1], density=0.9, db=-4, fx={}, var={})))
    sid = new_slicer(page, 3)
    want = dict(n=3, res=8, dens=0.5, run=[2, 2], db=-7, rev=0.4, vary=30, acc=80)
    assert {k: v for k, v in look(page, sid).items() if k in want} == want
    assert "Reset default" in menu(page, sid)
    reset(page, sid)
    page.wait_for_selector("text=New drums slicers start as built in")
    assert server_defaults(page) == {} and api(page, "kind_defaults", {}).get("skip") is None
    assert look(page, new_slicer(page, 4, [sid])) == BUILT


def test_saving_a_stems_default_takes_the_older_ones_place(page):
    """Bass's saved while the older one is there: bass slicers start from bass's (the older one hid it), and new slicers,
    which open on drums, start as they did: the older one is drums' now."""
    had(page, OLD)
    sid = new_slicer(page)
    was = {k: v for k, v in look(page, sid).items() if k != "seq"}
    to_stem(page, sid, "bass", 4)
    set_sknum(page, "skcount", sid, 2)
    page.wait_for_function(f"CRATE.MX.slots['{sid}'].loops.length===2")
    page.evaluate(f"(()=>{{CRATE.MX.slots['{sid}'].rev=0.1;CRATE.mxSave()}})()")
    save_default(page, sid)
    assert api(page, "kind_defaults", {}).get("skip") is None and set(server_defaults(page)) == {"drums", "bass"}
    second = new_slicer(page, 4, [sid])
    assert {k: v for k, v in look(page, second).items() if k != "seq"} == was
    to_stem(page, second, "bass", 2)
    assert look(page, second)["rev"] == 0.1
    reset(page, second)                                                          # (bass's alone: drums' stays)
    page.wait_for_selector("text=New bass slicers start as built in")
    assert set(server_defaults(page)) == {"drums"}
