"""The place where a mix is built is called Studio (Mashup until December 2026), and what is made there is a mix: nothing a person reads in the
app says Mashup any more. The old word lives on where nobody reads it (names in the code, saved data, the server's addresses), in the folder
Mashups people have on their disks, and in the links of before."""
import ast
import json
import re
import subprocess
from pathlib import Path

import pytest

from test_js_names import node, pages

ROOT = Path(__file__).resolve().parent.parent
READ = """const a=require('internal/deps/acorn/acorn/dist/acorn'),out=[];
for(const {name,code} of JSON.parse(require('fs').readFileSync(0,'utf8')))a.parse(code,{ecmaVersion:'latest',allowReturnOutsideFunction:true,
  onToken:k=>{if((k.type.label==='string'||k.type.label==='template')&&/mashup/i.test(k.value))out.push([name+':'+code.slice(0,k.start).split('\\n').length,String(k.value)])}});
process.stdout.write(JSON.stringify(out))"""
# not read by anybody: a word alone (a key), a dotted name, an attribute's value, the folder, the parts' own name
UNREAD = re.compile(r'^\s*mashup\s*$|\bmashup[._]\w+|"mashup"|Mashups/|\bMASHUP\b')


def left(text):
    return "mashup" in UNREAD.sub("", text).lower()


def test_no_text_of_the_page_says_mashup():
    scripts = [s for p in pages().values() for s in p]
    r = subprocess.run([node(), "--expose-internals", "-e", READ], input=json.dumps(scripts), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-800:]
    assert not [(where, t[:120]) for where, t in json.loads(r.stdout) if left(t)]


@pytest.mark.parametrize("page", sorted(p.name for p in (ROOT / "digitalcrate" / "static").glob("*.html")))
def test_no_page_of_its_own_does(page):
    text = re.sub(r"<script>.*?</script>|<!--.*?-->|<style>.*?</style>", "", (ROOT / "digitalcrate" / "static" / page).read_text(), flags=re.S)
    assert "mashup" not in text.lower()


def test_no_message_of_the_server_does():
    """Its errors, its lines in a job's log and the command line's help. (Strings with a capital: Mashup, as a person writes the place.)"""
    said = []
    for f in sorted((ROOT / "digitalcrate").rglob("*.py")):
        if f.name == "livecal.py":      # (the calibration of the effects against Live: its folder)
            continue
        tree = ast.parse(f.read_text())
        docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)}
        said += [f"{f.name}:{n.lineno}: {n.value[:80]}" for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs
                 and re.search(r"\bMashup\b|\b(a|the) mashup\b", re.sub(r"\n--.*", "", n.value))]
    assert not said


def test_a_link_of_before_still_lands_there():
    for doc in ("README.md", "docs/guide.md"):
        s = (ROOT / doc).read_text()
        assert '<a id="mashup"></a>\n\n## Studio\n' in s and "## Mashup" not in s
    guide = (ROOT / "docs/guide.md").read_text()
    anchors = {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in re.findall(r"^#+ (.+)$", guide, re.M)} | set(re.findall(r'<a id="([\w-]+)">', guide))
    assert not {a for a in re.findall(r"\]\(#([\w-]+)\)", guide) if a not in anchors}
