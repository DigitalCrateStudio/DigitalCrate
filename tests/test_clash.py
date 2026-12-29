"""clash(): the note "May clash" at the top of Studio. By what is heard alone, and for the page alone."""
import copy
import json

import numpy as np
import pytest

from test_reco import mashup  # noqa: F401  (the throwaway stem mixer)

C, FS = (0, 4, 7), (6, 10, 1)      # C major and F sharp major: as far apart as two chords can be


@pytest.fixture
def mix(mashup, monkeypatch):  # noqa: F811
    """Songs 1 and 2 play C, song 3 F sharp, all in C on file, loud in every bar. -> (stems, its database, a mix of the three)"""
    stems, con = mashup
    lib = stems.library()
    for t, notes, name in ((1, C, "C"), (2, C, "C"), (3, FS, "F#")):
        m, nb = lib[t], len(lib[t]["bars"]) - 1
        row = np.full(12, 0.02)
        row[list(notes)] = 1
        for k, v in dict(chroma=[(row / np.linalg.norm(row)).tolist()] * nb, chords=[name] * nb, pc=0, scale="major", keys=None,
                         act={**m["act"], **{s: [1.0] * nb for s in ("bass", "vocals", "other")}}).items():
            monkeypatch.setitem(m, k, v)
    part = lambda stem, t, **kw: dict(dict(stem=stem, track=t, bar0=0, n=4, k=1, off=0), **kw)
    all_ = dict(a=part("other", 1), b=part("bass", 2), c=part("vocals", 3), d=part("drums", 4))
    return stems, con, lambda **kw: copy.deepcopy(dict(bpm=100, key="C", slots={k: v for k, v in {**all_, **kw}.items() if v}))


def test_it_says_which_two_rub_most_and_nothing_when_all_is_well(mix):
    stems, _, state = mix
    got = stems.clash(state(b=None))
    assert got["score"] < stems.MAY_CLASH and set(got["pair"]) == {"a", "c"}
    fine = stems.clash(state(c=None))
    assert fine["score"] > 0.8 and fine["pair"] is None
    three = stems.clash(state())                                            # one track of three that is off is not hidden by the two that fit
    assert three["score"] < stems.MAY_CLASH and three["pair"][0] == "c"
    off = stems.clash(state(c=dict(state()["slots"]["c"], off=6)))          # shifted onto the others
    assert off["score"] > 0.8 and off["pair"] is None


def test_only_what_is_heard_counts(mix, monkeypatch):
    stems, _, state = mix
    c = state()["slots"]["c"]
    without = stems.clash(state(c=None))
    assert stems.clash(state(c=dict(c, mute=True))) == without
    s = state()
    for k in "ab":
        s["slots"][k]["solo"] = True
    assert stems.clash(s) == without                                        # soloed away
    nb = len(stems.library()[3]["bars"]) - 1
    monkeypatch.setitem(stems.library()[3]["act"], "vocals", [0.0] * nb)
    assert stems.clash(state()) == without                                  # nobody sings in those bars
    none = dict(score=None, pair=None)
    assert stems.clash(state(b=None, c=None)) == none                       # one track of notes, and drums
    s = state()
    for p in s["slots"].values():
        p["mute"] = True
    assert stems.clash(s) == none and stems.clash(dict(bpm=100, key=None, slots={})) == none


def test_the_key_stays_the_one_of_the_whole_mix(mix, monkeypatch):
    """With no key set the mix is in that of its first track, muted or not: muting it moves no other track."""
    stems, _, state = mix
    monkeypatch.setitem(stems.library()[1], "pc", 5)
    s = dict(state(), key=None)
    s["slots"]["a"]["mute"] = True
    want = stems.info(s)["slots"]
    seen = {}
    real = stems._stem_area_fits
    monkeypatch.setattr(stems, "_stem_area_fits", lambda m, p, a, b, sh, *r: seen.setdefault(p["stem"], sh) and False or real(m, p, a, b, sh, *r))
    stems.clash(s)
    assert seen == {"bass": want["b"]["semis"], "vocals": want["c"]["semis"]} and want["b"]["semis"]


def test_a_shifted_area_and_a_slicer_are_read_as_they_sound(mix):
    stems, _, state = mix
    c = state()["slots"]["c"]
    whole = stems.clash(state(b=None, c=dict(c, off=6)))["score"]
    assert stems.clash(state(b=None, c=dict(c, pr=[[0, 64, 6]])))["score"] == pytest.approx(whole, abs=1e-6)
    half = stems.clash(state(b=None, c=dict(c, pr=[[0, 32, 6]])))["score"]
    assert stems.clash(state(b=None))["score"] < half < whole
    layers = {"s~0": dict(c, stem="other"), "s~1": dict(c, stem="other", track=1)}
    got = stems.clash(state(b=None, c=None, **layers))                      # its layers are one track
    assert got["pair"] is None or {x.split("~")[0] for x in got["pair"]} == {"a", "s"}
    assert stems.clash(state(a=None, b=None, c=None, **layers)) == dict(score=None, pair=None)


def test_the_choice_under_taste_does_not_change_it(mix, monkeypatch):
    from digitalcrate.reco import live
    stems, _, state = mix
    want, real = stems.clash(state()), live.policy
    for old in ("old", "chords"):
        monkeypatch.setattr(live, "policy", lambda k: old if k == "stemfit" else real(k))
        assert stems.clash(state()) == want


def test_nothing_is_changed_by_it(mix):
    """The mix asked about, the saved mixes, the logs and what the dice deals: all as without it."""
    stems, con, state = mix
    s = state(e=dict(stem="oneshot", sample="Vocals/s1.wav", n=1, steps=[0], semis=0, off=0))
    stems.save("one", dict(state(), snaps=[state(c=None)]), state())
    dump = lambda: list(con.iterdump())
    was, kept, opened = dump(), copy.deepcopy(s), json.dumps(stems.mixes("one"))
    deal = lambda k: stems.pick("bass", state(b=None), slot="b", rng=np.random.default_rng(k))
    before = [deal(k) for k in range(12)]
    for x in (s, state(), state(c=None)):
        stems.clash(x)
    assert s == kept and dump() == was and json.dumps(stems.mixes("one")) == opened
    after = []
    for k in range(12):
        stems.clash(s)
        after.append(deal(k))
    assert after == before and dump() == was
