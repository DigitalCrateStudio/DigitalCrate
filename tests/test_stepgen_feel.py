"""Only attack indices can receive the phrase's seeded accents when supplied."""
import pytest

from test_stepgen import JSC, js

pytestmark = pytest.mark.skipif(not JSC.exists(), reason="needs JavaScriptCore's jsc")


def test_legacy_draw_is_unchanged_without_attacks(tmp_path):
    assert js(tmp_path, """
    print(JSON.stringify([1,16,32].map(steps=>G.feel({steps,res:16,seed:42}).acc
      .flatMap((x,i)=>x?[i]:[]))));
    """) == [[], [0, 5, 6, 12, 14], [0, 5, 6, 10, 12, 14, 15, 16, 22, 27, 31]]


def test_feel_uses_distinct_valid_attacks_only(tmp_path):
    got = js(tmp_path, """
    const feel=attacks=>G.feel({steps:16,res:16,seed:42,attacks}).acc.flatMap((x,i)=>x?[i]:[]);
    const hits=Object.freeze([1,4,7,10,13,15]);
    print(JSON.stringify([feel([]),feel([2]),feel(hits),feel([...hits].reverse()),
      feel([...hits,4,4,4,1.5,-1,16,'2',null])]));
    """)
    assert got[:2] == [[], [2]]
    assert got[2] == got[3] == got[4]
    assert len(got[2]) == 2 and set(got[2]) <= {1, 4, 7, 10, 13, 15}


@pytest.mark.parametrize("res", [8, 16, 32])
def test_feel_repeats_the_accent_across_a_repeated_motif(tmp_path, res):
    draws = js(tmp_path, f"const res={res};" + """
    const attacks=[0,2,5,res,res+2,res+5];
    print(JSON.stringify(Array.from({length:64},(_,seed)=>
      G.feel({steps:2*res,res,seed,attacks}).acc.flatMap((x,i)=>x?[i]:[]))));
    """)
    assert all(len(row) == 2 and row[1] == row[0] + res for row in draws)
    assert {row[0] for row in draws} == {0, 2, 5}
