"""The page scripts parse, and studio.js's fetch-and-decode cache forgets a failed load (run under JavaScriptCore's
jsc, which ships with macOS; skipped where it isn't there)."""
import json
import re
import subprocess
from pathlib import Path

import pytest

JSC = Path("/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc")
STATIC = Path(__file__).resolve().parent.parent / "digitalcrate" / "static"
pytestmark = pytest.mark.skipif(not JSC.exists(), reason="needs JavaScriptCore's jsc")


def _jsc(tmp_path, src):
    f = tmp_path / "t.js"
    f.write_text(src)
    r = subprocess.run([str(JSC), str(f)], capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr


def _parses(tmp_path, code):
    p = tmp_path / "code.js"
    p.write_text(code)
    return _jsc(tmp_path, f"new Function(readFile({str(p)!r}));print('ok')")


@pytest.mark.parametrize("name", ["studio.js", "shell.js", "shell-tools.js", "shell-places.js", "shell-sketch.js", "shell-playing.js", "mixtape.js", "mixtape-view.js", "mixtape-live.js", "mixtape-deck.js", "mixtape-orders.js", "mixtape-offers.js", "mixtape-set.js", "mixtape-sound.js", "mixtape-timeline.js"] + sorted(p.name for p in STATIC.glob("mx-*.js")))
def test_studio_js_parses(tmp_path, name):
    rc, out = _parses(tmp_path, (STATIC / name).read_text())
    assert rc == 0 and "ok" in out, out


@pytest.mark.parametrize("name", sorted(p.name for p in STATIC.glob("*.js")))
def test_no_function_of_a_file_is_declared_twice(name):
    """The later one takes the place of the first, without a word: a song that was read never came into the Mixtape because of it."""
    names = re.findall(r"^(?:async )?function (\w+)\(", (STATIC / name).read_text(), re.M)
    assert not {n for n in names if names.count(n) > 1}


def test_studio_js_loads_every_mashup_part():
    """The Mashup's parts (static/mx-*.js, docs/plans/component-library.md phase 3) are the files studio.js and the page
    (browser.STUDIO_PARTS) load, in one order, and each adds the function its mount in studio.js calls."""
    js = (STATIC / "studio.js").read_text()
    parts = re.findall(r"'([^']+)'", re.search(r"parts=\[('mx-[^\]]*)\]", js).group(1))
    assert sorted(parts) == sorted(p.name for p in STATIC.glob("mx-*.js"))
    from digitalcrate.browser import STUDIO_PARTS
    assert tuple(parts) == STUDIO_PARTS                     # (the page's list: the same files, the same order)
    for name in parts:
        key = re.search(r"^\(window\.MASHUP=window\.MASHUP\|\|\{\}\)\.(\w+)=function\(", (STATIC / name).read_text(),
                        re.M).group(1)
        assert f"=MASHUP.{key}(" in js, name


@pytest.mark.parametrize("page", ["activity.html", "drumlabel.html", "pairtest.html", "setup.html", "shootout.html",
                                  "taste.html"])
def test_page_scripts_parse(tmp_path, page):
    scripts = re.findall(r"<script>(.*?)</script>", (STATIC / page).read_text(), re.S)
    assert scripts
    for s in scripts:
        rc, out = _parses(tmp_path, s)
        assert rc == 0 and "ok" in out, (page, out)


def test_decoded_once_forgets_a_failed_load(tmp_path):
    js = (STATIC / "studio.js").read_text()
    lru = re.search(r"function lruMap\(max\)\{.*?\n\}\n", js, re.S).group(0)
    once = re.search(r"function decodedOnce\(.*?return cache\.get\(key\)\}", js, re.S).group(0)
    src = lru + once + r"""
let calls=0;
var fetch=u=>{calls++;return Promise.resolve(calls===1?{ok:false,status:500}:{ok:true,arrayBuffer:()=>Promise.resolve('bytes')})};
var AC={decodeAudioData:b=>Promise.resolve('decoded:'+b)};
const C=lruMap(4);
decodedOnce(C,'a','u').then(()=>print('first resolved?!'),e=>{
  print('first failed '+e.message+' cached='+C.has('a'));
  return decodedOnce(C,'a','u',b=>b+'+baked').then(v=>{print('second '+v+' calls='+calls);
    return decodedOnce(C,'a','u').then(v2=>print('third '+v2+' calls='+calls))})});
"""
    rc, out = _jsc(tmp_path, src)
    assert rc == 0, out
    assert "first failed HTTP 500 cached=false" in out
    assert "second decoded:bytes+baked calls=2" in out
    assert "third decoded:bytes+baked calls=2" in out      # a good load is kept


def test_what_is_played_along_a_transition_is_kept_in_few_points(tmp_path):
    """mixPass: a control goes with the hand while it is held; before, between and after that it does what it did: its own way, or what was played before."""
    rc, out = _jsc(tmp_path, "window=globalThis;SHELL={mk:0};" + (STATIC / "mixtape-live.js").read_text() + (STATIC / "mixtape-deck.js").read_text() + """
      const J=JSON.stringify,own=(c,u)=>u;let p=SHELL.mixPass({},own);
      p.put('x',.2,.5,true);for(let i=1;i<=100;i++)p.put('x',.2+i*.002,.5+i*.004);print(J(p.deck()));
      p=SHELL.mixPass({x:[[0,1],[1,0]],al:{at:.1}},own);p.put('x',.4,.9,true);p.put('x',.5,.9);print(J(p.deck()));
      p=SHELL.mixPass({x:{at:.3,auto:[[.2,1],[.6,1]]}},own);p.put('x',.4,.5,true);p.put('x',.5,.5);p.put('x',.8,0,true);p.put('x',.9,0);print(J(p.deck()));
      p=SHELL.mixPass({x:{at:.3}},own);p.put('x',.2,.5,true);p.put('x',.3,.5);p.put('x',.5,.7,true);p.put('x',.6,.7);print(J(p.deck()));
      p=SHELL.mixPass({},own);p.put('x',.5,.9,true);print(J(p.deck()));
      p=SHELL.mixPass({},own);for(let i=0;i<=1000;i++)p.put('x',i/1000,Math.round(i/1000*127)/127,!i);print(p.deck().x.length);
      p=SHELL.mixPass({},own);for(let i=0;i<=9000;i++)p.put('x',i/9000,i%2,!i);print(p.deck().x.length);""")
    assert rc == 0, out
    got = [json.loads(x) for x in out.split("\n") if x]
    assert got[0] == {"x": [[.2, .5], [.4, .9]]}                       # let go: it goes on by itself from there
    assert got[1] == {"al": {"at": .1}, "x": [[0, 1], [.3992, .6008], [.4, .9], [.5, .9], [.5008, .4992], [1, 0]]}
    assert got[2]["x"] == [[.2, 1], [.3992, 1], [.4, .5], [.5, .5], [.5008, 1], [.6, 1], [.6016, .6016], [.7992, .7992], [.8, 0], [.9, 0]]
    assert got[3]["x"] == [[.2, .5], [.3, .5], [.3008, .3008], [.4992, .4992], [.5, .7], [.6, .7]]
    assert got[4]["x"] == [[.5, .9], [.5, .9]]
    assert got[5] <= 12 and got[6] <= 1500                             # the steps of a controller are a line again; and never more than the server takes
