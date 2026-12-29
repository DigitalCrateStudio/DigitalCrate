"""No page script uses a name that isn't there where it uses it: `decode is not defined` and `setTab is not defined` were found by people, as a
script with such a name parses, and fails only when that line runs. The names are looked up as the browser does it: in the functions and blocks
around, in the page's other scripts, in the browser (KNOWN below). tests/js_names.js, run by the Node that comes with Playwright."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from digitalcrate import browser

HERE = Path(__file__).resolve().parent
STATIC = HERE.parent / "digitalcrate" / "static"
# what the browser itself has, of what the scripts use (Node knows the language's own: Array, Math, fetch, URL ...). A new one is added here on purpose
KNOWN = set("""window document location localStorage sessionStorage history innerWidth innerHeight devicePixelRatio scrollTo scrollBy scrollX scrollY getComputedStyle
    requestAnimationFrame cancelAnimationFrame matchMedia addEventListener removeEventListener confirm alert prompt open close parent top self
    Audio Image FileReader MutationObserver ResizeObserver IntersectionObserver PointerEvent MouseEvent KeyboardEvent Node NodeFilter Element HTMLElement HTMLMediaElement CSS Path2D
    AudioContext OfflineAudioContext AudioBuffer AudioNode GainNode BiquadFilterNode DynamicsCompressorNode DelayNode ConvolverNode StereoPannerNode AudioWorkletNode OscillatorNode AudioParam
    HTMLAudioElement Worker WorkerGlobalScope""".split())
# a file used by two pages, with a part that only runs on the other one: {page: names}
ELSEWHERE = {"activity.html": {"imports.js: SERVED", "imports.js: modal"}}     # (the library page's dialog: behind its button, #addsrc)


def node():
    playwright = pytest.importorskip("playwright")
    f = Path(playwright.__file__).parent / "driver" / "node"
    return str(f) if f.is_file() else shutil.which("node") or pytest.skip("Node unavailable")


def inline(html):
    return [s for s in re.findall(r"<script>(.*?)</script>", html, re.S) if s.strip()]


def pages():
    """{page: its scripts}. The app's page is its template and every file but those of other pages; a page of its own is itself and the files it names."""
    file = lambda f: dict(name=f.name, code=f.read_text())
    out = {"app": [dict(name=f"browser.py script {i + 1}", code=s) for i, s in enumerate(inline(browser.TEMPLATE))] + [file(f) for f in sorted(STATIC.glob("*.js"))]}
    for f in sorted(STATIC.glob("*.html")):
        text = f.read_text()
        out[f.name] = [file(STATIC / Path(s).name) for s in re.findall(r'<script src="([^"]+)"', text)] + [dict(name=f.name, code=s) for s in inline(text)]
    return out


def missing(scripts):
    r = subprocess.run([node(), "--expose-internals", str(HERE / "js_names.js")], input=json.dumps(scripts), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return {p: [f"{file}:{line}: {name}" for file, line, name, _ in found if name not in KNOWN and f"{file}: {name}" not in ELSEWHERE.get(p, ())] for p, found in json.loads(r.stdout).items()}


def test_every_name_is_there():
    assert not {p: f for p, f in missing(pages()).items() if f}


def test_it_finds_one_that_is_not():
    code = """(function(){const a=1;function f({b,c:d=a},...e){for(const x of e)b+=x;try{g(d)}catch(err){h(err)}return y=>y+z}
      const {k=missingDefault}=f;label:for(;;){break label}return typeof maybe==='undefined'?{notUsed:1}.notUsed:f(k)})();function g(){return shared}"""
    got = missing(dict(page=[dict(name="a.js", code=code), dict(name="b.js", code="let shared=2;window.h=x=>x")]))
    assert got == {"page": ["a.js:1: z", "a.js:2: missingDefault"]}
