"""Shorter cuts of a vocal one-shot (static/mx-cuts.js), and the voices a one-shot's ideas hear of (static/mx-behind.js), on a real page.
Where the words are and when a voice sings are the server's (tests/test_words.py, tests/test_voice.py): stand-ins here. Muted."""
import json

import pytest

from test_explore_ui import PATTERN, choose, go, heard, pattern  # noqa: F401
from test_mashup_beat1_ui import opened, part, site  # noqa: F401
from test_vary_ui import open_list, slots, snap

pytestmark = pytest.mark.ui


def word(a, b, tail=None, text=None, held=0.0, into=True, out=True):
    return dict(a=a, b=b, tail=tail or b + .02, note=60.0, held=held, into=into, out=out, text=text)


SUNG = dict(secs=4.0, text=None, words=[word(.02, .1), word(.14, .26, held=.45), word(.3, .38), word(.42, .5), word(.55, .7, .78, held=.6), word(.82, .9)])
VOX = dict(stem="vox", sample="hit.wav", cat="Vocals", dur=.5, n=1, every=1, steps=[0, 10], fout=5, db=-2)


@pytest.fixture
def vox(go):
    def start(words=SUNG, snaps=None, **more):
        slot = dict(VOX, **more)
        page = go("oneshot", roles={"a": "vox"}, slots={"a": slot}, **({"snaps": snaps, "sel": 0} if snaps else {}))
        page.asked = []
        page.route("**/api/stems/words", lambda r: (page.asked.append(r.request.post_data_json), r.fulfill(json=words))[1])
        return page
    return start


def of(page, part, words, **o):
    return page.evaluate("([p,w,o])=>CRATE.cuts.of(p,w,o)", [part, words, o])


def test_a_cut_is_whole_words_that_begin_and_end_cleanly(go):
    page = go("oneshot")
    ends = {(w["a"], w["tail"]) for w in SUNG["words"]}
    seen = set()
    for seed in range(1, 40):
        r = of(page, VOX, SUNG, seed=seed)
        assert len(r["ideas"]) == 3 and r == of(page, VOX, SUNG, seed=seed)
        for x in r["ideas"]:
            a, b = x["part"]["trim"]
            assert a in {e[0] for e in ends} and b in {e[1] for e in ends} and b - a < .9
            assert {k for k in x["part"] if x["part"][k] != VOX.get(k)} == {"trim", "fin", "fout"} and x["part"]["fout"] >= 30
            seen.add((a, b))
        assert any("held" in x["say"] for x in r["ideas"])
    assert (.55, .78) in seen                                        # one held note alone
    more = of(page, VOX, SUNG, seed=2, avoid=[x["part"] for x in r["ideas"]])
    assert not {tuple(x["part"]["trim"]) for x in more["ideas"]} & {tuple(x["part"]["trim"]) for x in r["ideas"]}
    # never from or into the middle of what is sung on
    run = dict(SUNG, words=[word(.02, .1, out=False), word(.12, .3, out=False, into=False), word(.32, .5, into=False), word(.6, .9)])
    for seed in range(1, 20):
        assert {tuple(x["part"]["trim"]) for x in of(page, VOX, run, seed=seed)["ideas"]} <= {(.02, .52), (.6, .92)}
    glide = dict(SUNG, words=[word(.02, .4, out=False), word(.4, .9, into=False)])
    assert "run into each other" in of(page, VOX, glide)["why"]


def test_names_and_what_it_says_when_there_is_nothing_to_cut(go):
    page = go("oneshot")
    text = dict(SUNG, words=[dict(w, text=t) for w, t in zip(SUNG["words"], "leave the light on, now, please".split())])
    for x in of(page, VOX, text)["ideas"]:
        assert x["name"][0] == "“" and not x["name"].endswith(",”")
    names = {x["name"] for s in range(1, 60) for x in of(page, VOX, SUNG, seed=s)["ideas"]}
    assert "The last held note" in names and any(n.startswith("The first ") for n in names) and any(n.startswith("Words ") for n in names)
    ends = [x["name"].strip("“”").split()[-1] for s in range(1, 60) for x in of(page, VOX, text, seed=s)["ideas"]]
    assert ends.count("the") < .12 * len(ends)                       # ("leave the" is not said for its own sake)
    assert of(page, VOX, dict(SUNG, words=SUNG["words"][:1]))["why"] == "It is one word already."
    assert of(page, dict(VOX, trim=[.4, .52]), SUNG)["why"] == "It is one word already."      # (cut to one before)
    assert of(page, VOX, dict(SUNG, words=[]))["why"] == "No words were found in it."
    long = of(page, dict(VOX, warp=4), SUNG)["ideas"][0]["part"]
    assert long["warp"] == pytest.approx(4 * (long["trim"][1] - long["trim"][0]), abs=.01)      # (it keeps its speed)


def test_a_cut_is_heard_kept_and_undone(vox):
    page = vox()
    sig, stored = page.evaluate("[CRATE.mxSig(),localStorage.dcStems]")
    page.click('[data-xopen="a"]')
    assert not page.asked                                             # (only looked for when you ask)
    page.click('.mxx [data-x="side"]')
    page.wait_for_selector(".mxx-words i")
    assert page.asked == [{"sample": "hit.wav"}] and page.locator(".mxx-grid").count() == 0
    choose(page, 1)
    trim = page.evaluate("CRATE.explore.heard('a',CRATE.MX.slots.a,1e6).trim")
    assert trim == page.evaluate("CRATE.explore.now.pages[0].ideas[0].part.trim") and page.evaluate("CRATE.MX.slots.a.trim") is None
    assert page.evaluate("[CRATE.mxSig(),localStorage.dcStems]") == [sig, stored]
    lit = page.locator(".mxx-words i.on").count()
    assert 0 < lit < 6
    page.click('.mxx [data-x="more"]')
    page.click('.mxx [data-x="back"]')
    page.click('.mxx [data-x="side"]')                                # and back to the pattern: yours again
    assert page.locator(".mxx-grid").count() == 1 and page.locator('.mxx-name[aria-pressed="true"]').inner_text() == "Yours"
    page.click('.mxx [data-x="side"]')
    choose(page, 1)
    was = pattern(page)
    page.click('.mxx [data-x="keep"]')
    assert page.evaluate("CRATE.MX.slots.a.trim") == trim and pattern(page) == was
    saved = json.loads(page.evaluate("localStorage.dcStems"))["slots"]["a"]
    assert saved["trim"] == trim and saved["db"] == -2 and saved["steps"] == [0, 10]
    page.wait_for_timeout(700)
    page.click("#mxundo")
    page.wait_for_function("s=>CRATE.mxSig()===s", arg=sig)


def test_a_fitted_cut_waits_for_its_own_render(vox):
    page = vox(warp=1.5)
    page.wait_for_function("CRATE.MX.slots.a.wbuf")
    page.click('[data-xopen="a"]')
    page.click('.mxx [data-x="side"]')
    page.wait_for_selector(".mxx-words i")
    page.click('.mxx [data-x="n1"]')
    page.wait_for_function("document.querySelectorAll('.mxx-name')[1].classList.contains('heard')", timeout=15000)
    a, b, warp = page.evaluate("(p=>[p.wbuf.duration,CRATE.MX.slots.a.wbuf.duration,p.warp])(CRATE.explore.heard('a',CRATE.MX.slots.a,1e6))")
    assert a == pytest.approx(warp * .5, abs=.06) and a < b


def test_no_words_side_where_nothing_sings(go):
    page = go("oneshot")
    page.click('[data-xopen="a"]')
    assert not page.locator('.mxx [data-x="side"]').count()


def test_vary_offers_cuts_too(vox):
    v = lambda: dict(snap("oneshot"), roles={"a": "vox"}, slots={"a": dict(VOX)})
    page = vox(snaps=[v(), v(), v()])
    open_list(page)
    page.wait_for_selector('.mxv option[value="c0"]', state="attached")
    page.select_option('.mxv [data-vk="1"]', "c0")
    page.select_option('.mxv [data-vk="2"]', "same")
    page.click('.mxv [data-v="hear:1"]')
    page.wait_for_selector('.mxv-row.on[data-vrow="1"]')
    trim = page.evaluate("CRATE.explore.heard('a',CRATE.MX.slots.a,1e6).trim")
    assert trim and page.evaluate("CRATE.MX.slots.a.trim") is None
    page.click('.mxv [data-v="keep"]')
    assert page.evaluate("CRATE.MX.snaps.map(s=>s.slots.a.trim||null)") == [None, trim, None]


# ------------------------------------------------------------------ right behind the voice

VOICE = dict(beats=16, phrases=[[0, 5.5], [8, 13]], loud=-20)


@pytest.fixture
def sung(go):
    """A one-shot beside other tracks, and what the server was asked about voices."""
    def start(slots, roles, answer=VOICE, **me):
        a = dict(stem="oneshot", sample="hit.wav", dur=.4, n=4, every=1, steps=[4, 20], db=-3, **me)
        page = go("oneshot", order=["a", *slots], roles={"a": "oneshot", **roles}, slots={"a": a, **slots})
        page.wait_for_function("CRATE.MX.order.every(i=>!CRATE.MX.slots[i]?._loading)")
        page.voices = []
        page.route("**/api/stems/voice", lambda r: (page.voices.append(r.request.post_data_json), r.fulfill(json=answer(r.request.post_data_json) if callable(answer) else answer))[1])
        return page
    return start


def test_the_voices_are_asked_for_once_and_nothing_waits(sung):
    page = sung({"vocals": part("vocals", 4, db=-4), "bass": part("bass", 4)}, {"vocals": "vocals", "bass": "bass"})
    page.click('[data-xopen="a"]')
    assert page.locator(".mxx-name").count() >= 2                    # at once
    page.wait_for_function("CRATE.behind.now('a').length===1")
    assert [v["what"] for v in page.voices] == ["stem"] and page.voices[0]["stem"] == "vocals" and page.voices[0]["bar0"] == 4
    assert page.evaluate("CRATE.behind.now('a')")[0] == dict(VOICE, loud=-24)
    me = page.evaluate("CRATE.behind.sound(CRATE.MX.slots.a)")
    assert 0 < me["rings"] <= .5 and -60 < me["loud"] < 0
    names = page.locator(".mxx-name").all_inner_texts()
    assert "Right behind the voice" in names and len(names) <= 4 and names[0] == "Yours"
    page.click('.mxx [data-x="close"]')
    page.click('[data-xopen="a"]')
    assert "Right behind the voice" in page.locator(".mxx-name").all_inner_texts() and len(page.voices) == 1


def test_only_the_one_shot_that_sings_most_and_never_itself(sung):
    v = lambda steps: dict(stem="vox", sample="hit.wav", dur=.5, n=1, every=1, steps=steps, db=0)
    page = sung({"b": v([0]), "c": v([8]), "d": dict(v([4]), mute=True)}, {"b": "vox", "c": "vox", "d": "vox"},
                lambda q: dict(beats=4, phrases=[[0, 1]] if q["slot"]["steps"] == [0] else [[2, 3.5]], loud=-18))
    page.click('[data-xopen="a"]')
    page.wait_for_function("CRATE.behind.now('a').length===1")
    page.wait_for_function("CRATE.behind.now('a')[0].phrases[0][0]===2")
    assert sorted(q["slot"]["steps"][0] for q in page.voices) == [0, 8] and {q["what"] for q in page.voices} == {"shot"}


def test_a_name_you_are_hearing_stays_when_the_voices_come(sung):
    page = sung({"vocals": part("vocals", 4)}, {"vocals": "vocals"})
    held = []
    page.route("**/api/stems/voice", lambda r: held.append(r))
    page.click('[data-xopen="a"]')
    choose(page, 1)
    names = page.locator(".mxx-name").all_inner_texts()
    held[0].fulfill(json=VOICE)
    page.wait_for_function("CRATE.behind.now('a').length===1")
    assert page.locator(".mxx-name").all_inner_texts() == names


def test_a_pad_does_not_ask(sung):
    page = sung({"vocals": part("vocals", 4)}, {"vocals": "vocals"}, hold=True)
    page.click('[data-xopen="a"]')
    page.wait_for_timeout(300)
    assert not page.voices
