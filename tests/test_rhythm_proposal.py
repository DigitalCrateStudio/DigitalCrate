"""Explore rhythm is a pure, bounded operation on a serialized one-shot."""
import json

import pytest

from test_stepgen import JSC, STATIC, js

pytestmark = pytest.mark.skipif(not JSC.exists(), reason="needs JavaScriptCore's jsc")


def proposals(tmp_path, part, *options):
    return js(tmp_path, f"""
    const window=globalThis;
    load({str(STATIC / 'mx-generate.js')!r});
    const {{GEN}}=window.MASHUP.generate({{}});
    Math.random=()=>{{throw Error('unseeded draw')}};
    const input={json.dumps(part)},before=JSON.stringify(input);
    const results={json.dumps(options)}.map(o=>GEN.propose(input,o));
    if(JSON.stringify(input)!==before)throw Error('input changed');
    print(JSON.stringify(results));
    """)


@pytest.mark.parametrize("intent", ["develop", "simplify"])
def test_proposals_are_nested_bounded_and_replayable(tmp_path, intent):
    steps = [0, 3, 4, 7, 8, 10, 11, 12, 16, 19, 20, 22, 24, 26, 27, 28]
    part = dict(sample="voice.wav", n=2, steps=steps, shotSwing=.2, warp=1, hold=True)
    opts = [dict(intent=intent, seed=seed, amount=amount, version=1)
            for seed in range(1, 17) for amount in [0, .5, 1, .5]]
    results = proposals(tmp_path, part, *opts)
    key = "added" if intent == "develop" else "removed"
    for start in range(0, len(results), 4):
        zero, half, full, again = results[start:start + 4]
        assert zero["part"] == part and not zero["added"] and not zero["removed"]
        assert half == again
        assert 0 < len(half[key]) < len(full[key])
        assert full[key][:len(half[key])] == half[key]
        out = full["part"]
        assert out["steps"] == sorted(set(out["steps"]))
        assert set(out["steps"]) == set(steps).union(full["added"]).difference(full["removed"])
        assert all(s in out["steps"] for s in [0, 4, 8, 10, 12, 16, 20, 24, 26, 28])
        assert out["shotSwing"] == .2 and out["warp"] == 1 and out["hold"]
        assert full["reason"]
    assert len({tuple(r[key]) for r in results[2::4]}) > 1


def test_edits_pins_and_pitch_edges_survive_simplify(tmp_path):
    part = dict(sample="x.wav", steps=[0, 1, 2, 3, 5, 7, 9, 11, 13, 15],
                gate={"1": .5}, handVel={"2": 1}, vel={"3": .4, "11": .62},
                rseed=7, pr=[[7, 9, 2]], shotCond=[None]*5 + [{"w": .5}] + [None]*10)
    result, = proposals(tmp_path, part, dict(intent="simplify", range=[0, 15], pins=[13]))
    assert result["removed"] == [11]
    assert result["part"] == dict(part, steps=[s for s in part["steps"] if s != 11], vel={"3": .4})


def test_develop_preserves_pinned_rests_and_range(tmp_path):
    part = dict(sample="x.wav", steps=[0, 4, 8, 12], pr=[[9, 11, 5]], handVel={"14": 1})
    result, = proposals(tmp_path, part, dict(intent="develop", range=[8, 16], pins=[10, 15]))
    assert result["added"] == [13]
    assert result["part"] == dict(part, steps=[0, 4, 8, 12, 13], vel={"13": .62})


@pytest.mark.parametrize("changes", [dict(lock=True), dict(steps=[]), dict(sample=None)])
def test_ineligible_parts_remain_unchanged(tmp_path, changes):
    part = dict(dict(sample="x.wav", steps=[0, 1, 5]), **changes)
    for r in proposals(tmp_path, part, dict(intent="simplify"), dict(intent="develop")):
        assert r["part"] == part and not r["added"] and not r["removed"] and r["reason"]
