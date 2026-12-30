"""The website's builder and check (tools/site*.py), on a small site and a small git history of their own. No browser, no media, no network."""
import importlib.util
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import site_check as K  # noqa: E402
import site_covers  # noqa: E402
import site_marks as M  # noqa: E402

_spec = importlib.util.spec_from_file_location("site_builder", ROOT / "tools" / "site.py")   # (not "site": Python has one)
B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(B)

FEATURES = """features:
  - {tag: chop, name: Chopper, in: desk, cover: chop, place: "Desk, +", page: chop.md, files: [app/chop.js], controls: [Slice], unsaid: [Hush]}
  - {tag: desk, name: Desk, cover: build, place: Desk, files: [app/desk.js]}
"""
HOME = """start: [{tag: start, title: Start here, text: Soon.}]
goals: [{tag: chop, title: Cut a voice, text: Word by word.}, {tag: desk, title: Build a track, text: From two songs.}]
places: [{tag: desk, title: Desk, text: All of it.}]
credit: Songs by Ada Quill (CC0).
"""
PAGE = """---
tag: chop
title: Chopper
summary: Cut a voice.
next: [desk]
---
## Sounds
::: compare Before and after
one | As it was
two | Cut & moved
:::
## Steps
1. ### Cut it
   Press **Slice** on a [stem]{stem}.
   ![The wave](wave)
2. ### Hear it
   Press **Play**.
## Details
??? The wave
It is long.
"""
JS = '<button data-slice="1">Slice</button><button data-play="1">Play</button><button data-hush="1">Hush</button>'


def png(path, w, h):
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", w, h))


@pytest.fixture
def site(tmp_path, monkeypatch):
    """A repository with a site of one page, committed as version 1.0.0."""
    s = tmp_path / "site"
    for d in ("site/pages", "site/static", "site/media/chop", "app", "digitalcrate/static"):
        (tmp_path / d).mkdir(parents=True)
    (s / "look").symlink_to(ROOT / "site" / "look")
    (s / "features.yml").write_text(FEATURES)
    (s / "home.yml").write_text(HOME)
    (s / "glossary.yml").write_text('stem: {word: Stem, says: "One part of a song."}\n')
    (s / "pages/index.md").write_text("---\ntag: home\ntitle: Home\nsummary: All of it.\nlead: In a word.\n---\n")
    (s / "pages/chop.md").write_text(PAGE)
    (s / "static/site.js").write_text("")
    png(s / "media/chop/wave.png", 1600, 200)
    (s / "media/chop/wave.json").write_text(json.dumps([dict(name="A word", box=[60, 10, 20, 50]), dict(name="Far off", box=[2, 10, 5, 50])]))
    for n in ("one", "two"):
        (s / f"media/chop/{n}.m4a").write_bytes(b"sound")
        (s / f"media/chop/{n}.json").write_text(json.dumps(dict(secs=12.2, peaks=[10, 90, 40, 70] * 60)))
    (tmp_path / "app/chop.js").write_text(JS)
    (tmp_path / "app/desk.js").write_text('<button data-desk="1">Lay out</button>')
    (tmp_path / "digitalcrate/static/icon.svg").write_text("<svg/>")
    (tmp_path / "pyproject.toml").write_text('version = "1.0.0"\n')
    (tmp_path / "README.md").write_text("curl -fsSL https://example.org/install.sh | bash\n")
    for m in (K, B):
        monkeypatch.setattr(m, "ROOT", tmp_path)
        monkeypatch.setattr(m, "SITE", s)
    monkeypatch.setattr(K, "REPO", tmp_path)
    git = lambda *a: subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false", *a], check=True, capture_output=True)
    git("init", "-q")
    git("add", "pyproject.toml", "app")
    git("commit", "-qm", "one")
    git("tag", "v1")
    return tmp_path


def made(site, draft=False):
    B.build(site / "out", draft)
    return [(site / "out" / f).read_text() for f in ("index.html", "chop.html")]


def test_a_page_not_written_yet_is_left_out(site):
    home, page = made(site)
    assert 'href="chop.html"' in home and "Cut a voice" in home
    assert "Build a track" not in home and "Start here" not in home and "What’s in the app" not in home and "Draft" not in home
    assert 'id="next"' not in page and ">Desk<" not in page


def test_a_draft_names_it_without_a_link(site):
    home, page = made(site, draft=True)
    assert "Build a track" in home and "Start here" in home and "Draft" in home and 'href="desk.html"' not in home + page
    assert re.search(r'id="next".*Desk', page, re.S)


def test_a_page_in_its_parts(site):
    _, page = made(site)
    assert page.count('class="play"') == 2 and "Cut &amp; moved" in page and "0:12" in page
    assert 'id="cut-it"' in page and 'id="hear-it"' in page and "Figure 2.1" in page
    assert re.search(r'<details id="the-wave"><summary>The wave</summary><div><p>It is long', page)
    assert "<b>Stem: </b>One part of a song." in page and "Checked against" not in page


def test_a_wide_picture_on_a_phone_shows_the_part_with_its_marks(site):
    pic = B.Page("chop.md", {"stem": dict(word="", says="")}).steps[0]["pic"]
    left, wide = pic["phone"]
    assert (pic["w"], pic["h"]) == (800, 100) and left <= .6 and left + wide >= .8 and [m["off"] for m in pic["marks"]] == [False, True]
    assert B.narrow(400, []) is None
    near = [dict(box=[0, 0, 10, 10]), dict(box=[41, 0, 9, 10])]     # (half of 760 is more than usual, but it holds both)
    left, wide = B.narrow(760, near)
    assert all(B.inside(m, left, wide) for m in near)


@pytest.mark.parametrize("a, b, said", [("{stem}", "{stam}", "'stam' is not in glossary.yml"), ("](wave)", "](wive)", "no picture"), ("one |", "won |", "no sound")])
def test_what_is_missing_stops_the_build(site, a, b, said):
    f = site / "site/pages/chop.md"
    f.write_text(f.read_text().replace(a, b))
    with pytest.raises(SystemExit, match=said):
        made(site)


def test_every_cover_is_a_drawing_with_one_piece_that_stands_out():
    import xml.etree.ElementTree as ET
    for name in site_covers.DRAWINGS:
        svg = ET.fromstring(f"<svg>{site_covers.draw(name)}</svg>")
        assert {e.get("class") for e in svg.iter() if e is not svg} <= set("abcsghm") and [e for e in svg.iter() if e.get("class") == "s"], name
        for e in svg.iter("rect"):
            x, y, w, h = (float(e.get(k)) for k in ("x", "y", "width", "height"))
            assert (x, y, w, h) == (0, 50, 100, 50) or w > 0 and h > 0 and 9 < x and x + w < 94 and 5 < y and y + h < 97, (name, x, y, w, h)


def test_the_check_tells_a_new_name_from_a_new_control(site):
    (site / "app/chop.js").write_text(JS.replace(">Slice<", ">Cut up<").replace('<button data-play="1">Play</button>', '<button data-loop="1">Loop it</button>'))
    said = K.check("v1")
    assert "- [ ] **Slice** is now **Cut up**: put the new words in lines" in said
    assert "- [ ] **Play** is gone: take it out of lines" in said
    assert "- [ ] **Loop it** is new: say what it is for" in said
    assert "Hush" not in said and "`desk`" not in said and "## No page yet (1 of 2)\n\nDesk." in said and "No feature has these" not in said
    (site / "digitalcrate/static/new.js").write_text("")
    assert "- [ ] `digitalcrate/static/new.js`" in K.check("v1")
    with pytest.raises(SystemExit, match="no version v9"):
        K.check("v9")


def test_only_the_check_marks_a_page_and_only_with_nothing_left(site):
    f = site / "site/pages/chop.md"
    before = f.read_text()
    (site / "app/chop.js").write_text(JS.replace(">Slice<", ">Cut up<"))
    (site / "pyproject.toml").write_text('version = "1.1.0"\n')
    assert "not marked" in K.mark("v1")[0] and f.read_text() == before
    (site / "app/chop.js").write_text(JS)
    assert K.mark("v1") == ["chop.md: checked against 1.1.0"]
    assert f.read_text() == before.replace("next: [desk]\n", "next: [desk]\nchecked: 1.1.0\n") and "Checked against DigitalCrate 1.1.0" in made(site)[1]
    f.write_text(f.read_text().replace("checked: 1.1.0", "checked: 0.9.0"))
    assert "check from there first" in K.mark("v1")[0] and "checked: 0.9.0" in f.read_text()


def test_the_media_come_back_as_they_were(site):
    m = site / "site/media/chop/one.m4a"
    (m.parent / "old.m4a").write_bytes(b"on no page any more")
    B.media_pack(site)
    named = json.loads((site / "site/media.json").read_text())
    B.media_pack(site)
    assert json.loads((site / "site/media.json").read_text()) == named and named["files"] == 6
    m.write_bytes(b"something else")
    B.media_get(site.as_uri())
    assert m.read_bytes() == b"sound"
    (site / named["file"]).write_bytes(b"not that one")
    with pytest.raises(SystemExit, match="is not the file"):
        B.media_get(site.as_uri())
    assert m.read_bytes() == b"sound"


def test_the_real_site_fits_together():
    """What can go wrong by hand: a file moved, a tag misspelled, a word without its sentence."""
    import yaml
    fs = K.features()
    tags = [f["tag"] for f in fs]
    home, words = (yaml.safe_load((ROOT / "site" / f).read_text()) for f in ("home.yml", "glossary.yml"))
    assert len(tags) == len(set(tags)) and K.loose() == []
    for f in fs:
        assert all((ROOT / p).is_file() for p in f["files"]), f["tag"]
        assert f["place"] and ("cover" not in f or f["cover"] in site_covers.DRAWINGS), f["tag"]
        assert {*f.get("depends", []), *([f["in"]] if "in" in f else [])} <= set(tags), f["tag"]
    assert {x["tag"] for x in home["goals"] + home["places"]} <= set(tags) and all(x["text"] and "cover" in fs[tags.index(x["tag"])] for x in home["goals"])
    pages = {K.front(f.name)[0]["tag"]: f.name for f in (ROOT / "site/pages").glob("*.md")}
    assert {f["tag"]: f["page"] for f in fs if "page" in f} == {t: p for t, p in pages.items() if t in tags}
    for p in pages.values():
        facts, body, _ = K.front(p)
        assert set(re.findall(r"\[[^\]]+\]\{([\w-]+)\}", body)) <= set(words) and set(facts.get("next", [])) <= set(tags), p
    assert all(x["title"] and x["artist"] and x["from"].startswith("https://") and x["license"] in ("by/4.0", "by/3.0", "cc0", "public domain") for x in home["songs"])
    want = json.loads((ROOT / "site/media.json").read_text())
    assert want["file"] == f"site-media-{want['sha256'][:12]}.zip"


# www.ableton.com/en/legal/trademark-list: looked for as they are written there, but not the ones that are everyday words here ("Live" and "Link" are always named)
MARKS = ("Ableton", "Amp", "Collision", "Drum Rack", "Electric", "Granulator", "Impulse", "Link", "Live", "Live Pack", "Max for Live", "Operator", "Push", "Sampler", "Tension")


def test_whose_names_they_are_is_said(tmp_path):
    """Names of Ableton's products only say what the app works with: each that is used is acknowledged in the footer, and no page is called after one."""
    import yaml
    home = yaml.safe_load((ROOT / "site/home.yml").read_text())
    said = re.search(r"</a>\. (.*) are trademarks of Ableton AG\.$", home["apart"])[1].replace(" and ", ", ").split(", ")
    assert "not affiliated, associated, authorized, endorsed by, or in any way officially connected with Ableton AG" in home["apart"] and "{{ apart }}" in (ROOT / "site/look/base.html").read_text()
    used, titles = set(), []
    for f in [*(ROOT / "site/pages").glob("*.md"), ROOT / "site/glossary.yml"]:
        t = f.read_text()
        used |= {m for m in MARKS if re.search(rf"\b{m}\b", t)}
        titles += re.findall(r"^title: (.*)$", t, re.M)
    assert used <= set(said), used - set(said)
    assert not [t for t in titles if t in MARKS or t.startswith("Ableton")]


def test_a_link_to_a_draft_stops_the_build(site):
    p = site / "site/pages/chop.md"
    p.write_text(p.read_text() + "\n\nSee [another](nowhere.html).\n")
    with pytest.raises(SystemExit, match="a link to nowhere.html"):
        made(site)


def test_every_page_reads_as_written_and_no_two_parts_share_a_name(tmp_path, monkeypatch):
    """The real site with its drafts: nothing of the Markdown is left standing, and each id is there once (a step called Search once took the search
    box's)."""
    s, out = tmp_path / "site", tmp_path / "all"
    shutil.copytree(ROOT / "site", s, ignore=shutil.ignore_patterns("media"))     # (the pictures and sounds are not in git: every page a draft)
    (s / "media").mkdir()
    for f in (s / "pages").glob("*.md"):
        if "\ndraft: true\n" not in f.read_text():
            f.write_text(f.read_text().replace("\ntitle:", "\ndraft: true\ntitle:", 1))
    for m in (K, B):
        monkeypatch.setattr(m, "SITE", s)
    B.build(out, True)
    for f in sorted(out.glob("*.html")):
        t = f.read_text()
        ids = re.findall(r'\bid="([^"]+)"', t)
        assert sorted(ids) == sorted(set(ids)), (f.name, [i for i in set(ids) if ids.count(i) > 1])
        words = re.sub(r"<(script|style|code)\b.*?</\1>|<[^>]+>", " ", t, flags=re.S)
        assert not re.findall(r"\*\*|\?\?\?|:::|\]\(", words), f.name


def test_a_number_stands_where_nothing_is_written():
    """Beside its mark where it is free, above it, or outside the picture at the end of a line that crosses no text; never on another mark."""
    free = lambda marks, taken, w=600, h=40: M.place(marks, taken, w, h, 24)
    m = (100, 8, 60, 24)
    assert free([m], []) == [dict(side="l", at=(98, 6), line=None)]
    # a button close on either side, in a row as high as the picture: above it, on the edge
    row = [(40, 8, 57, 24), m, (165, 8, 60, 24)]
    p, = free([m], row)
    assert p["side"] == "t" and p["line"] is None and p["at"][0] == 130
    # under another row: a line goes up through the gap above the mark, past the text that is over its middle
    above = [(0, 0, 90, 24), (118, 0, 300, 24)]
    low = (100, 60, 60, 24)
    q, = free([low], [*above, (40, 60, 57, 24), low, (106, 64, 48, 16), (165, 60, 60, 24), (0, 30, 600, 26), (0, 88, 600, 10)], h=100)
    assert q is None                                                          # shut in on every side: the shot says so
    q, = free([low], [*above, (40, 60, 57, 24), low, (106, 64, 48, 16), (165, 60, 60, 24)], h=120)
    assert q["line"] is None and q["side"] in "tb"
    # a line of a list, with others close all around: inside it, between its name and its plus
    rows = [(x, y, 270, 30) for x in (10, 282) for y in (0, 32, 64)]
    words = [b for x, y, *_ in rows for b in ((x + 30, y + 6, 70, 18), (x + 250, y + 6, 14, 18))]
    q, = free([rows[4]], [*rows, *words], w=560, h=94)
    box = M.cover(q["side"], q["at"], 24)
    assert q["line"] is None and M.x_in(box, rows[4]) and not any(M.hit(box, b) for b in words)
    # every number clear of everything, whatever is beside it
    marks = [(110 * k + 10, 8, 100, 24) for k in range(5)]
    got = free(marks, marks)
    boxes = [M.cover(x["side"], x["at"], 24) for x in got]
    assert all(got) and not any(M.hit(a, b, .5) for i, a in enumerate(boxes) for b in (*marks, *boxes[:i]))
    assert M.shares(dict(side="t", at=(150, 0), line=(150, 0, 150, 20)), 600, 40) == dict(side="t", at=[25.0, 0.0], line=[25.0, 0.0, 25.0, 50.0])


def test_a_number_and_its_line_are_drawn(site):
    f = site / "site/media/chop/wave.json"
    marks = json.loads(f.read_text())
    marks[0]["tag"] = dict(side="b", at=[70, 100], line=[70, 60, 70, 100])
    f.write_text(json.dumps(marks))
    _, page = made(site)
    assert '<b class="tag b" style="left:70%;top:100%">1</b>' in page and 'class="line" style="left:70%;top:60%;width:0%;height:40%"' in page
    assert 'class="shot low"' in page and re.search(r'class="mark off old[^"]*"[^>]*><b>2</b>', page)


def test_only_what_the_pages_show_goes_online(site):
    """Pictures and sounds of a page that isn't out yet stay at home; everything a page names is there."""
    png(site / "site/media/chop/later.png", 100, 100)
    (site / "site/media/desk").mkdir()
    (site / "site/media/desk/secret.m4a").write_bytes(b"sound")
    made(site)
    assert sorted(f.relative_to(site / "out/media").as_posix() for f in (site / "out/media").rglob("*.*")) == ["chop/one.m4a", "chop/two.m4a", "chop/wave.png"]


def test_a_clip_says_what_is_seen_and_how_long_it_is(site):
    f, d = site / "site/pages/chop.md", site / "site/media/chop"
    f.write_text(PAGE.replace("next: [desk]", 'next: [desk]\nclip: cut\nclip_says: "A word is cut & moved."'))
    with pytest.raises(SystemExit, match="no clip cut"):
        made(site)
    for x in ("mp4", "jpg"):
        (d / f"cut.{x}").write_bytes(b"clip")
    (d / "cut.mp4.json").write_text('{"secs": 13.8}')
    _, page = made(site)
    assert 'poster="media/chop/cut.jpg"' in page and "14 seconds, with sound" in page and "A word is cut &amp; moved." in page and " muted" not in page and " autoplay" not in page
    assert (site / "out/media/chop/cut.mp4").exists() and (site / "out/media/chop/cut.jpg").exists()
    f.write_text(PAGE.replace("next: [desk]", "next: [desk]\nclip: cut"))
    with pytest.raises(SystemExit, match="clip_says"):
        made(site)


def test_the_introduction_needs_its_two_files_and_its_length(site):
    """Until the film is there the home page shows a still and no button; a length without its files stops the build."""
    p, d = site / "site/pages/index.md", site / "site/media/home"
    d.mkdir()
    png(d / "still.png", 2560, 1440)
    p.write_text(p.read_text().replace("lead: In a word.\n", "lead: In a word.\nstill: still\nstill_says: The app.\nfilm: intro\nfilm_length:\n"))
    home, _ = made(site)
    assert 'src="media/home/still.png" width="1280" height="720" alt="The app."' in home and "data-film" not in home and "<video" not in home
    p.write_text(p.read_text().replace("film_length:", "film_length: 1:40"))
    with pytest.raises(SystemExit, match="there is no media/home/intro.mp4"):
        made(site)
    for x in ("mp4", "jpg"):
        (d / f"intro.{x}").write_bytes(b"film")
    home, _ = made(site)
    assert "data-film" in home and ">1:40<" in home and "still.png" not in home and "intro-small" not in home and (site / "out/media/home/intro.mp4").exists()
    (d / "intro-small.mp4").write_bytes(b"small film")
    (d / "still.png").rename(d / "not-needed.png")
    home, _ = made(site)
    assert home.index("intro-small.mp4") < home.index("intro.mp4") and (site / "out/media/home/intro-small.mp4").exists()      # (the first that suits is taken)


def test_mix_on_home_page_and_in_media_pack(tmp_path, monkeypatch):
    """A site built from the release zip must include both arrangements and the drum sounds."""
    content = tmp_path / "site"
    shutil.copytree(ROOT / "site", content, ignore=shutil.ignore_patterns("media"))
    for page in (content / "pages").glob("*.md"):
        if page.name != "index.md":
            page.write_text(page.read_text().replace("\ntitle:", "\ndraft: true\ntitle:", 1))
    for module in (K, B):
        monkeypatch.setattr(module, "SITE", content)
    media = content / "media"
    home = media / "home"
    home.mkdir(parents=True)
    (media / "drum-rack").mkdir()
    for name in ("intro.mp4", "intro-small.mp4", "intro.jpg", "bloom.mp4", "bloom.jpg", "bloom.js", "lift.js", "kit.js"):
        (home / name).write_bytes(b"media")
    for name in ("lift.json", "bloom.json"):
        (home / name).write_text("[[1,2,3]]")
    for suffix in ("mp4", "jpg"):
        (media / "drum-rack" / f"clip.{suffix}").write_bytes(b"clip")
    (media / "drum-rack/clip.mp4.json").write_text('{"secs": 22.33}')
    B.media_pack(tmp_path)
    B.media_get(tmp_path.as_uri())
    out = tmp_path / "out"
    B.build(out, True)
    page = (out / "index.html").read_text()
    assert '<select data-mix><option value="lift">' in page
    assert 'data-bloom-film="media/home/bloom.mp4"' in page
    assert 'data-edit aria-controls="rack"' in page and 'src="remix.js"' in page
    assert (out / "remix.js").is_file()
    assert all((out / "media/home" / f"{part}.js").is_file() for part in ("lift", "bloom", "kit"))
    assert 'src="remix.js"' not in (out / "drum-rack.html").read_text()
