"""Explore's ideas for Sample Chops (static/mx-ideas.js SCHOP): what must hold for any lane."""
import json
import random
import re

import pytest

from test_ideas import js, pytestmark  # noqa: F401  (jsc)

KEYS = "1234QWERASDFZXCV"
STAYS = [[-19, -17, -12, -7, -5, 0, 5, 7, 12], [-17, -12, -10, -5, 0, 2, 7, 12], [-7, -2, 0, 5, 10, 12], None]


def part(taps, **kw):
    return dict(dict(stem="schop", song=dict(track=1), lines=list(range(0, 128, 8)), n=2, way="hold", taps=taps), **kw)


def known(rnd, **kw):
    lens = [rnd.choice([4, 8, 12, 16]) for _ in range(16)]
    return dict(dict(lens=lens, gap=[*lens[:15], None], coff=[0] * 16, base=[0] * 16, stays=[rnd.choice(STAYS[:3] if rnd.random() < 0.8 else STAYS) for _ in range(16)], key="A minor"), **kw)


def lanes(count, seed=5):
    rnd, out = random.Random(seed), []
    for _ in range(count):
        n = rnd.choice([1, 2, 2, 2, 4, 8])
        at, taps = 0, []
        while at < 16 * n:
            ln = rnd.choice([1, 2, 2, 4, 4, 6, 8])
            if rnd.random() < 0.8:
                taps.append(dict(dict(s=at, j=rnd.choice([0, 1, 2, 4, 5, 9]), len=ln), **rnd.choice([{}, {}, {}, dict(v=70), dict(d=5), dict(c=dict(ab=[1, 2]))])))
            at += ln
        if rnd.random() < 0.2:
            taps.append(dict(s=16 * n + 3, j=15, len=2))                 # (one waiting past the end)
        out.append((part(taps, n=n, way=rnd.choice(["hold", "hold", "shot", "loop"])), known(rnd, **rnd.choice([{}, {}, dict(gap=None), dict(key=None, stays=[None] * 16)]))))
    return out


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """Many lanes, three pages of ideas each: [(part, what is known, idea)] and what was left out"""
    L = lanes(260)
    got = js(tmp_path_factory.mktemp("ideas"), f"const L={json.dumps(L)};print(JSON.stringify(L.map(([p,k])=>{{const was=JSON.stringify(p),r=[1,2,3].map(seed=>IDEAS.ideas(p,{{seed,bpm:100,chops:k}}));if(JSON.stringify(p)!==was)throw Error('changed');return r}})));")
    return [(p, k, r) for (p, k), three in zip(L, got) for r in three]


def plays(p):
    return sorted((t for t in p["taps"] if t["s"] < 16 * p["n"]), key=lambda t: t["s"])


def test_each_idea_turns_up_and_never_more_than_three(made):
    names = {i["name"] for _, _, r in made for i in r["ideas"]}
    assert names == {"An answer", "Longer pieces", "Let it run", "A second half", "More room", "A pickup", "Up and back"}
    assert all(len(r["ideas"]) <= 3 and (len(r["ideas"]) == 3 or r["why"]) for _, _, r in made)


def test_an_idea_is_a_lane_that_can_be_played_and_keeps_what_you_set(made):
    for p, _, r in made:
        for i in r["ideas"]:
            q, T = i["part"], plays(i["part"])
            assert q["n"] in (1, 2, 4, 8) and q["n"] >= p["n"] and {k for k in q if q[k] != p.get(k)} <= {"taps", "n", "shotTime", "shotDynamics", "feelSeed"}
            assert T and len({t["s"] for t in T}) == len(T) and all(0 <= t["j"] < 16 and t["len"] >= 1 and t["s"] + t["len"] <= 16 * q["n"] and -14 <= t.get("d", 0) <= 14 for t in T)
            assert all(a["s"] + a["len"] <= b["s"] for a, b in zip(T, T[1:]))
            for t in plays(p):
                if t.get("c"):                                          # (a note with a rule stays as it is)
                    assert [x.get("c") for x in T if x["s"] == t["s"] and x["j"] == t["j"] and x.get("d") == t.get("d")] == [t["c"]], i["name"]
            assert [t for t in q["taps"] if t["s"] >= 16 * q["n"]] == [t for t in p["taps"] if t["s"] >= 16 * q["n"]]


def test_no_stutter_and_no_run_of_short_hits_is_put_in(made):
    def most(p):
        best = run = 0
        T = plays(p)
        T = T + [dict(t, s=t["s"] + 16 * p["n"]) for t in T]             # (it goes round)
        for a, b in zip([None] + T, T):
            run = run + 1 if a and a["j"] == b["j"] and a.get("d") == b.get("d") and b["s"] - a["s"] <= 2 else 1
            best = max(best, run)
        return best
    for p, _, r in made:
        for i in r["ideas"]:
            assert most(i["part"]) <= max(2, most(p)), i["name"]
            assert len(plays(i["part"])) <= len(plays(p)) * i["part"]["n"] / p["n"] + (16 if i["name"] == "Let it run" else 0)


def test_up_and_back_stays_in_the_key_and_is_not_offered_where_that_is_unsure(made):
    n = 0
    for p, k, r in made:
        used = {t["j"] for t in plays(p)}
        for i in r["ideas"]:
            if i["name"] == "Up and back":
                assert k["key"] and all(k["stays"][j] for j in used)
                assert all(t.get("d", 0) in k["stays"][t["j"]] for t in plays(i["part"]) if t["s"] >= 8 * i["part"]["n"])
                n += 1
        if any(not k["stays"][j] for j in used) and p["n"] < 8:
            assert "key" in r["short"]["up"]
    assert n > 5


def test_let_it_run_plays_the_song_on_as_it_was_recorded(made):
    n = 0
    for p, k, r in made:
        for i in r["ideas"]:
            if i["name"] != "Let it run":
                continue
            bar = int(re.search(r"In bar (\d)", i["say"])[1]) - 1
            T = [t for t in plays(i["part"]) if bar * 16 <= t["s"] < bar * 16 + 16]
            assert T[0]["s"] == bar * 16 and all(b["j"] == a["j"] + 1 and b["s"] - a["s"] == k["gap"][a["j"]] == a["len"] for a, b in zip(T, T[1:]))
            assert f"chop {KEYS[T[0]['j']]} " in i["say"]
            n += 1
    assert n > 10


def test_what_it_says_names_the_chops_it_put_in(made):
    for p, _, r in made:
        for i in r["ideas"]:
            if i["name"] == "An answer":
                new = {t["j"] for t in plays(i["part"])} - {t["j"] for t in plays(p)}
                said = set(re.search(r"chops? (.*?), which", i["say"])[1].replace(" and ", ", ").split(", "))
                assert said == {KEYS[j] for j in new} and new


def test_an_empty_or_locked_lane_says_so(tmp_path):
    a = js(tmp_path, f"print(JSON.stringify([{json.dumps(part([]))},{json.dumps(part([dict(s=0, j=0, len=2)], lock=True))}].map(p=>IDEAS.ideas(p,{{seed:1}}).why)));")
    assert a == ["There is nothing in the pattern yet.", "This track is locked. Unlock it to look for ideas."]


def test_every_idea_gets_its_turn_on_one_lane(tmp_path):
    calm = part([dict(s=0, j=0, len=6), dict(s=6, j=4, len=4), dict(s=10, j=2, len=4), dict(s=16, j=0, len=6), dict(s=22, j=6, len=4), dict(s=26, j=2, len=6)])
    info = dict(lens=[16] * 16, gap=[16] * 15 + [None], coff=[0] * 16, base=[0] * 16, stays=[STAYS[0]] * 16, key="A minor")
    names = js(tmp_path, f"const c={{}};for(let s=1;s<=40;s++)IDEAS.ideas({json.dumps(calm)},{{seed:s,bpm:100,chops:{json.dumps(info)}}}).ideas.forEach(i=>c[i.name]=(c[i.name]||0)+1);print(JSON.stringify(c));")
    assert set(names) == {"An answer", "Longer pieces", "Let it run", "A second half", "Up and back"} and min(names.values()) >= 3, names   # (a pickup and more room would hardly be heard on it)


def test_let_it_run_is_among_the_first_three_where_it_fits_and_the_others_take_turns(tmp_path, made):
    first = [r for _, _, r in made if any(i["move"] == "run" for i in r["ideas"]) or "run" in r["short"]]
    assert all(any(i["move"] == "run" for i in r["ideas"]) or r["short"]["run"] in (
        "the song has a tempo of its own", "there are too few cuts to come back to", "none of its chops runs on into the next", "there is nowhere free for it", "you would hardly hear it", "its song is still loading") for r in first)
    assert len(first) == len(made)                                      # (on every lane: offered, or it doesn't fit)
    at = {[i["move"] for i in r["ideas"]].index("run") for _, _, r in made if any(i["move"] == "run" for i in r["ideas"])}
    assert at == {0, 1, 2}                                              # (its place among them is drawn)
    p, k = lanes(1, seed=8)[0]
    p, k = dict(p, n=2, taps=[dict(s=0, j=0, len=6), dict(s=6, j=4, len=4), dict(s=10, j=2, len=4), dict(s=16, j=0, len=6), dict(s=22, j=9, len=4), dict(s=26, j=2, len=6)]), dict(k, gap=[16] * 15 + [None], coff=[0] * 16, lens=[16] * 16)
    pages = js(tmp_path, f"const p={json.dumps(p)},k={json.dumps(k)},out=[];let avoid=[];for(let s=1;s<=5;s++){{const r=IDEAS.ideas(p,{{seed:s,bpm:100,chops:k,avoid}});out.push(r.ideas.map(i=>i.move));avoid=avoid.concat(r.ideas.map(i=>i.part))}}print(JSON.stringify(out));")
    assert "run" in pages[0] and len({m for x in pages for m in x}) >= 4 and sum("run" in x for x in pages[1:]) < 4   # (More ideas: the others too)
