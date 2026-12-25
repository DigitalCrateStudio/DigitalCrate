"""Explore's ideas (static/mx-ideas.js) and how far two patterns are apart by ear: pure, a serialized part in."""
import json

import pytest

from test_stepgen import JSC, STATIC, js as run

pytestmark = pytest.mark.skipif(not JSC.exists(), reason="needs JavaScriptCore's jsc")
FLOOR = dict(shot=0.4, rack=0.3, slice=0.4)

SHOT = dict(sample="x.wav", dur=0.4, n=2, steps=[0, 3, 6, 10, 12, 16, 19, 22, 26, 28])
ONE = dict(sample="v.wav", dur=1.2, n=4, steps=[32])
PAD = dict(sample="p.wav", stem="pad", dur=9.0, n=4, steps=[0], hold=True)
RACK = dict(n=1, pads=[dict(sample="k", kind="kick", steps=[0, 8, 10], vel={"10": 0.5}), dict(sample="s", kind="snare", steps=[4, 12]), dict(sample="h", kind="hat", steps=list(range(0, 16, 2)))])
SLICER = {"loops": [{}, {}, {}], "from": "drums", "n": 1, "res": 16, "seq": [0, 0, 1, 1, 0, 2, 2, 0, 1, 1, 0, 0, 2, 0, 1, 1]}
CHOPPER = {"loops": [{}], "from": "vocals", "n": 2, "res": 16, "chops": [[0, .1], [.2, .3], [.4, .5], [.6, .7]],
           "seq": [0, 0, 0, 1, 1, -1, 2, 2, 3, 3, 3, -1, 0, 0, 1, 1, 0, 0, 0, 1, 1, -1, 2, 2, 3, 3, 3, -1, 0, 0, 1, 1]}
ALL = dict(shot=SHOT, one=ONE, pad=PAD, rack=RACK, slicer=SLICER)


def js(tmp_path, body):
    return run(tmp_path, f"const window=globalThis;load({str(STATIC / 'mx-ideas.js')!r});const {{IDEAS}}=window.MASHUP.ideas();Math.random=()=>{{throw Error('unseeded draw')}};\n" + body)


def put_in(idea):
    out = {}
    for c in idea["changed"]:
        if c["what"] == "in":
            out.setdefault(c["lane"], set()).add(c["s"])
    return out


def ideas(tmp_path, part, *options):
    return js(tmp_path, f"""const p={json.dumps(part)},was=JSON.stringify(p),r={json.dumps(options or [{}])}.map(o=>IDEAS.ideas(p,o));
    if(JSON.stringify(p)!==was)throw Error('the part was changed');print(JSON.stringify(r));""")


def apart(tmp_path, *pairs):
    return js(tmp_path, f"print(JSON.stringify({json.dumps(pairs)}.map(([a,b])=>IDEAS.apart(IDEAS.hear(a,{{bpm:100}}),IDEAS.hear(b,{{bpm:100}})))));")


# ------------------------------------------------------------------ the ear

def test_apart_is_nothing_for_the_same_and_grows_with_what_changes(tmp_path):
    late = dict(SHOT, steps=[0, 3, 6, 10, 13, 16, 19, 22, 26, 28])
    a = apart(tmp_path, [SHOT, SHOT], [SHOT, late], [SHOT, dict(SHOT, steps=[0, 3, 6, 10, 12])], [SHOT, dict(SHOT, steps=[2, 8, 14, 24, 30])], [SHOT, dict(SHOT, steps=[])])
    assert a[0] == 0 and 0 < a[1] < 0.2 < a[2] < a[3] and a[4] == 1
    b = apart(tmp_path, [late, SHOT], [SHOT, dict(SHOT, n=4, steps=SHOT["steps"] + [s + 32 for s in SHOT["steps"]])])
    assert b[0] == a[1] and b[1] == 0                                           # (either way round; said twice over, it is the same loop)


def test_a_bar_that_is_all_new_counts_for_more_than_the_same_hits_spread_out(tmp_path):
    base = dict(SHOT, n=4, steps=[b * 16 + s for b in range(4) for s in (0, 4, 8, 12)])
    out = [s for s in base["steps"] if s < 48 or s == 48]
    spread = [s for s in base["steps"] if s not in (4, 24, 44)]
    one, few = apart(tmp_path, [base, dict(base, steps=out)], [base, dict(base, steps=spread)])
    assert one > 1.5 * few


def test_level_length_and_who_plays_are_heard_too(tmp_path):
    soft = dict(SHOT, vel={str(s): 0.5 for s in SHOT["steps"]})
    long_ = dict(sample="p", dur=9.6, n=4, steps=[0])
    swap = json.loads(json.dumps(RACK))
    swap["pads"][0]["steps"], swap["pads"][1]["steps"] = [4, 12], [0, 8, 10]
    a = apart(tmp_path, [SHOT, soft], [long_, dict(long_, gate={"0": 0.25})], [RACK, swap], [dict(PAD, every=1), dict(PAD, every=2)])
    assert 0.1 < a[0] < 0.35 and a[1] > 0.4 and a[2] > 0.5 and a[3] > 0.6
    muted = json.loads(json.dumps(RACK))
    muted["pads"].append(dict(sample="m", kind="clap", steps=[1, 5], mute=True))
    assert apart(tmp_path, [RACK, muted]) == [0]


# ------------------------------------------------------------------ the ideas

@pytest.mark.parametrize("name", ALL)
def test_ideas_differ_from_the_pattern_and_from_each_other(tmp_path, name):
    part = ALL[name]
    kind = "slice" if name == "slicer" else "rack" if name == "rack" else "shot"
    got = ideas(tmp_path, part, *[dict(seed=s, bpm=100) for s in range(1, 13)])
    assert got == ideas(tmp_path, part, *[dict(seed=s, bpm=100) for s in range(1, 13)])
    assert max(len(r["ideas"]) for r in got) == (2 if name in ("slicer", "rack", "one") else 3) and len({json.dumps(r["ideas"]) for r in got}) > 4
    pairs = []                                                                  # (this slicer hops too evenly for a third)
    for r in got:
        assert r["ideas"] and (len(r["ideas"]) == 3) == (r["why"] is None)
        assert len({i["move"] for i in r["ideas"]}) == len(r["ideas"]) == len({i["id"] for i in r["ideas"]})
        for k, i in enumerate(r["ideas"]):
            assert i["name"] and i["say"].endswith(".") and i["changed"] and i["differs"] >= FLOOR[kind]
            pairs += [[i["part"], part]] + [[i["part"], x["part"]] for x in r["ideas"][:k]]
    assert min(apart(tmp_path, *pairs)) >= FLOOR[kind] - 1e-3


@pytest.mark.parametrize("name", ALL)
def test_only_the_pattern_changes(tmp_path, name):
    part = dict(ALL[name], db=-3, shotSwing=0.1, off=2, eq=[1, 0, 0], anything=dict(new=1))
    mine = {"steps", "vel", "gate", "every", "n", "pads", "seq"} | ({"human", "seed"} if name == "rack" else set())
    for r in ideas(tmp_path, part, *[dict(seed=s) for s in range(1, 9)]):
        for i in r["ideas"]:
            out = i["part"]
            assert {k: v for k, v in out.items() if k not in mine} == {k: v for k, v in part.items() if k not in mine}
            if name == "rack":
                assert [{k: v for k, v in x.items() if k not in ("steps", "vel")} for x in out["pads"]] == [{k: v for k, v in x.items() if k not in ("steps", "vel")} for x in part["pads"]]
            cyc = 16 * out["n"]
            lit = out.get("steps") or [s for x in out.get("pads", []) for s in x["steps"]]
            assert all(isinstance(s, int) and 0 <= s < cyc for s in lit) and len(out.get("seq", [0] * cyc)) == cyc


def test_what_is_said_to_have_changed_is_what_changed(tmp_path):
    for r in ideas(tmp_path, SHOT, *[dict(seed=s) for s in range(1, 9)]):
        for i in r["ideas"]:
            was = {s + 32 * k for k in range(i["part"]["n"] // 2) for s in SHOT["steps"]}
            now = set(i["part"]["steps"])
            assert {c["s"] for c in i["changed"] if c["what"] == "in"} == now - was and {c["s"] for c in i["changed"] if c["what"] == "out"} == was - now


# ------------------------------------------------------------------ what stays

def test_the_first_hit_stays_and_the_kit_keeps_its_backbeat_unless_the_idea_moves_it(tmp_path):
    for part in (SHOT, ONE, PAD):
        for r in ideas(tmp_path, part, *[dict(seed=s) for s in range(1, 13)]):
            assert all(part["steps"][0] in i["part"]["steps"] and str(part["steps"][0]) not in (i["part"].get("vel") or {}) for i in r["ideas"])
    for r in ideas(tmp_path, RACK, *[dict(seed=s) for s in range(1, 13)]):
        for i in r["ideas"]:
            kick, snare = i["part"]["pads"][0]["steps"], i["part"]["pads"][1]["steps"]
            assert 0 in kick
            bars = i["part"]["n"]
            if i["move"] == "kick":
                assert snare == [s + 16 * b for b in range(bars) for s in (4, 12)]
            if i["move"] == "out":
                assert {4, 12} <= set(snare)


def test_a_kit_is_played_by_a_hand(tmp_path):
    """Strengths by drum and place in the bar on every hit that has none of its own, and the rack's humanize; what was set stays."""
    from collections import defaultdict
    level = defaultdict(list)
    for r in ideas(tmp_path, RACK, *[dict(seed=s) for s in range(1, 13)]):
        for i in r["ideas"]:
            kick, snare, hat = i["part"]["pads"]
            assert i["hand"] == "played softer and a little loose" and i["part"]["human"] == 0.35 and i["part"]["seed"] > 0
            assert all(0.2 <= v < 1 for x in (kick, snare, hat) for v in x["vel"].values())
            assert all(x["vel"][str(s)] == 0.5 for x in (kick,) for s in x["steps"] if s % 16 == 10 and s < 16 and i["move"] == "out")      # (yours)
            for s in hat["steps"]:
                level["on" if s % 4 == 0 else "off"].append(hat["vel"].get(str(s), 1))
            level["back"] += [snare["vel"].get(str(s), 1) for s in snare["steps"] if s % 4 == 0]
    mean = {k: sum(v) / len(v) for k, v in level.items()}
    assert mean["off"] < mean["on"] - 0.15 < mean["back"] - 0.15 and mean["back"] > 0.9 and len(set(level["off"])) > 10
    loose = dict(RACK, human=0.8, seed=7, swing=0.2)
    for r in ideas(tmp_path, loose, dict(seed=1), dict(seed=1, range=[8, 16])):
        assert all((i["part"]["human"], i["part"]["seed"], i["part"]["swing"]) == (0.8, 7, 0.2) for i in r["ideas"])
    for i in ideas(tmp_path, RACK, *[dict(seed=s, range=[8, 16]) for s in range(1, 9)]):
        assert all("human" not in x["part"] for x in i["ideas"])                      # (part of the bar: the whole kit isn't loosened for it)


def test_no_run_of_16ths_is_put_in(tmp_path):
    for part in (SHOT, RACK, SLICER, dict(sample="t.wav", dur=0.1, n=1, steps=[0, 4, 8, 12])):
        for r in ideas(tmp_path, part, *[dict(seed=s, bpm=100) for s in range(1, 25)]):
            for i in r["ideas"]:
                new = put_in(i)
                assert not any({s, s + 1, s + 2} <= v for v in new.values() for s in v), i["say"]


def test_what_you_set_is_never_touched(tmp_path):
    part = dict(SHOT, rseed=5, handVel={"6": 0.9}, vel={"6": 0.9, "3": 0.6}, gate={"10": 0.5}, shotCond=[None] * 12 + [{"w": 0.5}] + [None] * 19, pr=[[18, 23, 3]])
    keep = {6, 10, 12, 19, 22}
    for r in ideas(tmp_path, part, *[dict(seed=s, pins=[26, 1]) for s in range(1, 25)]):
        for i in r["ideas"]:
            out = i["part"]
            assert keep | {26} <= set(out["steps"]) and 1 not in out["steps"] and out["n"] == 2
            assert out["vel"]["6"] == 0.9 and out["gate"]["10"] == 0.5 and out["handVel"] == {"6": 0.9} and out["shotCond"] == part["shotCond"] and out["pr"] == part["pr"]
    kit = json.loads(json.dumps(RACK))
    kit["pads"][2]["mute"] = True
    kit["pads"][0].update(pins={"8": 1}, flam=[10])
    for r in ideas(tmp_path, kit, *[dict(seed=s) for s in range(1, 13)]):
        for i in r["ideas"]:
            k, _, h = i["part"]["pads"]
            n = i["part"]["n"]
            assert h["steps"] == [s + 16 * b for b in range(n) for s in RACK["pads"][2]["steps"]] and h["mute"]
            assert all({16 * b + 8, 16 * b + 10} <= set(k["steps"]) for b in range(n)) and k["pins"] == {str(16 * b + 8): 1 for b in range(n)} and k["flam"] == [16 * b + 10 for b in range(n)]


def test_a_range_is_all_that_changes_and_the_length_stays(tmp_path):
    part = dict(SHOT, n=4, steps=SHOT["steps"] + [s + 32 for s in SHOT["steps"]])
    some = 0
    for r in ideas(tmp_path, part, *[dict(seed=s, range=[32, 64]) for s in range(1, 13)]):
        for i in r["ideas"]:
            some += 1
            assert i["part"]["n"] == 4 and [s for s in i["part"]["steps"] if s < 32] == SHOT["steps"]
    assert some


def test_when_there_is_nothing_to_do_it_says_why(tmp_path):
    say = lambda part, **o: ideas(tmp_path, part, o)[0]
    for part, word in ((None, "Put a sound"), (dict(SHOT, lock=True), "locked"), (dict(SHOT, steps=[]), "nothing in the pattern"), (CHOPPER, "no ideas for a Vocal Chopper"),
                       (dict(SHOT, steps=[40]), "past its end")):
        r = say(part)
        assert not r["ideas"] and word in r["why"]
    r = say(SHOT, pins=list(range(32)))
    assert not r["ideas"] and "pinned" in r["why"]


def test_a_hit_copied_in_a_drawn_line_keeps_its_note(tmp_path):
    line = dict(sample="v.wav", dur=1.0, n=4, hold=True, steps=[0, 6, 16, 24], pr=[[0, 6, 7], [6, 16, 5], [16, 24, 3], [24, 40, 0], [40, 64, 7]])
    note = lambda s: next((r for a, b, r in line["pr"] if a <= s < b), 0)
    some = 0
    for r in ideas(tmp_path, line, *[dict(seed=s) for s in range(1, 25)]):
        for i in r["ideas"]:
            new = set(i["part"]["steps"]) - set(line["steps"])
            some += len(new)
            assert set(line["steps"]) <= set(i["part"]["steps"]) and i["part"]["pr"] == line["pr"]
            if i["move"] == "answer":
                assert {note(s) for s in new} <= {note(s) for s in line["steps"][:2]}
    assert some


# ------------------------------------------------------------------ kind by kind

def test_more_ideas_brings_back_nothing_like_what_was_shown(tmp_path):
    got = js(tmp_path, f"""const p={json.dumps(RACK)},shown=[],out=[];for(let seed=1;seed<6;seed++){{const r=IDEAS.ideas(p,{{seed,avoid:shown}});
    r.ideas.forEach(i=>{{out.push(shown.length?Math.min(...shown.map(x=>IDEAS.apart(IDEAS.hear(x),IDEAS.hear(i.part)))):1)}});r.ideas.forEach(i=>shown.push(i.part));out.push(r.why||'')}}
    print(JSON.stringify(out));""")
    assert min(x for x in got if not isinstance(x, str)) >= FLOOR["rack"] / 2 and got[-1] and sum(not isinstance(x, str) for x in got) >= 3


def test_a_slicers_layer_is_put_only_where_it_sounds(tmp_path):
    sounds = [[True] * 16, [s % 4 < 2 for s in range(16)], [s >= 8 for s in range(16)]]
    was = SLICER["seq"]
    for r in ideas(tmp_path, SLICER, *[dict(seed=s, sounds=sounds) for s in range(1, 25)]):
        for i in r["ideas"]:
            assert i["part"]["n"] == 1 and all(j < 0 or j == was[s] or sounds[j][s] for s, j in enumerate(i["part"]["seq"])), i["move"]
            assert len({j for j in i["part"]["seq"] if j >= 0}) > 1


def test_an_answer_goes_where_the_others_leave_room(tmp_path):
    at = lambda busy: [s for r in ideas(tmp_path, dict(ONE, n=8), *[dict(seed=s, bpm=100, busy=busy) for s in range(1, 30)]) for i in r["ideas"] if i["move"] == "answer" for s in i["part"]["steps"] if s != 32]
    first, second = at([0] * 96 + [1] * 32), at([1] * 96 + [0] * 32)
    late = lambda a: sum(s >= 96 for s in a) / len(a)
    assert late(first) < 0.2 < 0.7 < late(second)


def test_half_a_bar_each_never_holds_the_same_layer_twice_while_another_plays(tmp_path):
    part = dict(loops=[{}, {}, {}], n=1, res=16, seq=[0, 0, 1, 1, 2, 2, 0, 0, 0, 1, 2, 2, 2, 0, 0, 1])
    got = [i for i in ideas(tmp_path, part, dict(seed=1))[0]["ideas"] if i["move"] == "halves"]
    assert got and got[0]["part"]["seq"] == [0] * 8 + [2] * 8
