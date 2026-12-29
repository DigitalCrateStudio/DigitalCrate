"""Explore on Sample Chops: an idea is heard in the mix and in nothing that is saved, says what it did, and is kept in one step."""
import json

import pytest

from test_sample_chops_lane_ui import lane, notes
from test_sample_chops_pitch_ui import ID, P, browser, pg, site, slot  # noqa: F401  (the page with Sample Chops, stopped)

pytestmark = pytest.mark.ui
CALM = ((0, 0, 6), (6, 4, 4), (10, 2, 4), (16, 0, 6), (22, 7, 4), (26, 2, 6))
names = lambda pg: pg.locator(".mxx-name").all_inner_texts()  # noqa: E731
heard = lambda pg: pg.evaluate(f"JSON.stringify((q=>[q.n,q.taps])(CRATE.explore.heard({ID},{P},1e6)))")  # noqa: E731


def panel(pg, *taps):  # noqa: F811
    lane(pg, *taps)
    pg.click(f'[data-xopen="{pg.evaluate(ID)}"]')
    pg.wait_for_selector(".mxx")


def test_an_idea_is_heard_says_what_it_did_and_leaks_nowhere(pg):  # noqa: F811
    panel(pg, *CALM)
    was = json.dumps(slot(pg))
    assert names(pg)[0] == "Yours" and len(names(pg)) == 4 and "Answer" in " ".join(names(pg)).title()
    rows = pg.locator(".mxx-row b").all_inner_texts()
    assert rows[:2] == ["Chop 1", "Chop 3"]
    sent = []
    pg.on("request", lambda r: sent.append(r.post_data or "") if "/api/" in r.url else None)
    for n in range(1, 4):
        pg.click(f'.mxx [data-x="n{n}"]')
        pg.wait_for_function("n=>document.querySelectorAll('.mxx-name')[n].classList.contains('heard')", arg=n, timeout=15000)
        part = pg.evaluate(f"CRATE.explore.now.pages[0].ideas[{n - 1}].part")
        assert json.loads(heard(pg)) == [part["n"], part["taps"]]
        assert "chop" in pg.inner_text(".mxx p").lower() or "bar" in pg.inner_text(".mxx p")
        assert json.dumps(slot(pg)) == was and pg.locator(".sclr").first.locator("[data-sccell]").count() == 32
    pg.click('.mxx [data-x="n0"]')
    pg.wait_for_function("document.querySelectorAll('.mxx-name')[0].classList.contains('heard')", timeout=15000)
    pg.click('.mxx [data-x="close"]')
    assert json.dumps(slot(pg)) == was and not [x for x in sent if '"taps"' in x]


def test_kept_it_is_yours_and_one_undo_takes_it_back(pg):  # noqa: F811
    panel(pg, *CALM)
    was = notes(pg)
    k = pg.evaluate("CRATE.explore.now.pages[0].ideas.findIndex(i=>i.name==='An answer')") + 1
    pg.click(f'.mxx [data-x="n{k}"]')
    part = pg.evaluate(f"CRATE.explore.now.pages[0].ideas[{k - 1}].part")
    pg.click('.mxx [data-x="keep"]')
    assert slot(pg)["taps"] == part["taps"] and slot(pg)["n"] == 4 and slot(pg)["shotTime"] == part["shotTime"] and not pg.locator(".mxx").count()
    assert pg.input_value("[data-sclen]") == "4"
    pg.wait_for_timeout(300)
    pg.evaluate("CRATE.mxUndo(-1)")
    pg.wait_for_function(f"{P}.taps.length==={len(was)}")
    assert notes(pg) == was and slot(pg)["n"] == 2 and "shotTime" not in slot(pg)


def test_a_moved_idea_has_its_pieces_made_while_it_is_only_heard(pg):  # noqa: F811
    pg.evaluate(f"(()=>{{const k=CRATE.chopPitch.keepsAt;CRATE.MX.key=CRATE.MX.key||'C'}})()")
    panel(pg, (0, 2, 8), (16, 5, 8))
    pg.evaluate(f"""()=>{{const t=CRATE.explore.now,b=t.base,x={{id:'up',name:'Up and back',move:'up',say:'x',changed:[],part:{{...b,n:4,taps:[{{s:0,j:2,len:8}},{{s:32,j:2,len:8,d:5}}]}}}};t.pages=[{{seed:1,ideas:[x]}}];CRATE.explore.choose(1)}}""")
    pg.wait_for_function("[...CRATE.chopPitch.PIECES.values()].some(x=>x.buf)", timeout=20000)
    fit = pg.evaluate(f"{P}.song.semis")
    assert [x[2] for x in pg.pieces.asked[-1]["pieces"]] == [fit + 5] and "d" not in json.dumps(slot(pg)["taps"])


def test_where_nothing_fits_it_says_so(pg):  # noqa: F811
    panel(pg, (0, 0, 8, dict(c=dict(ab=[1, 2]))))
    assert names(pg) == ["Yours"] and "nothing is free to change" in pg.inner_text(".mxx p") or "Nothing here" in pg.inner_text(".mxx p")
