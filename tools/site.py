"""The website: static pages from the Markdown in site/pages, for GitHub Pages.

    uv run --with markdown-it-py --with jinja2 --with pyyaml --with 'pagefind[bin]' python tools/site.py build [OUT] [--draft]
    ... python tools/site.py check OLD [NEW]     what changed in the app since a version, as a worklist (tools/site_check.py); --write marks the
                                                 pages that have nothing left to do as checked
    ... python tools/site.py shots TAG [NAME..]  its pictures, clips and sounds again (tools/site_shots.py)
    ... python tools/site.py media pack [DIR]    all of those as one file for GitHub, named in site/media.json; media get: that file, back

A page is Markdown with a few marks of its own:
    [word]{key}            a word explained in site/glossary.yml
    ![what it shows](name) a picture of the page's tag, from site/media/TAG/, with the marks the shot gave it
    ??? Heading            a part that is folded away until the next heading
    ::: compare Heading    sounds to compare, a line each: name | label
    > **In Live, ...**     what a thing is like in Live

How it looks is in site/look: home.html and feature.html (every other page), all.html (the list of them), one look.css; the covers are drawn by
tools/site_covers.py. A page that isn't written yet is left out everywhere; with --draft it is named, without a link.
A page that says draft: true (its pictures or sounds are still to be taken) is only in a draft, with an empty frame for each that is missing.
"""
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_check as K  # noqa: E402
import site_covers  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
MEDIA_AT = "site-media"     # the release on GitHub that holds them
MEDIA_URL = f"https://github.com/DigitalCrateStudio/DigitalCrate/releases/download/{MEDIA_AT}"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", s).lower()).strip("-")


def clock(secs):
    return f"{int(secs) // 60}:{round(secs) % 60:02d}"


def bars(peaks, n=None, gap=.35):
    """A sound's shape as one path of n bars in a box of n by 100."""
    n = n or len(peaks)
    k = len(peaks) / n
    p = [max(peaks[int(i * k):max(int(i * k) + 1, int((i + 1) * k))]) for i in range(n)]
    return "".join(f"M{i + gap / 2:.2f} {50 - max(1.5, v / 2):.1f}h{1 - gap:.2f}v{max(3, v):.1f}h-{1 - gap:.2f}z" for i, v in enumerate(p))


def inside(mark, left, wide):
    return left <= mark["box"][0] / 100 + 1e-3 and (mark["box"][0] + mark["box"][2]) / 100 <= left + wide + 1e-3


def narrow(w, marks, fits=350, most=410):
    """The part of a wide picture for a phone, (left, width) in shares: a little wider if that gets all its marks in, or else the one with
    the most of them. None: all of the picture fits."""
    if w <= most:
        return None
    left, right = (min(m["box"][0] for m in marks) / 100, max(m["box"][0] + m["box"][2] for m in marks) / 100) if marks else (0, 0)
    k = max(fits / w, right - left + .02)
    if k <= most / w:
        return round(min(max(0, left - .01), 1 - k), 4), round(k, 4)
    k = fits / w
    starts = [min(max(0, m["box"][0] / 100 - .03), 1 - k) for m in marks]
    return tuple(round(v, 4) for v in (max(starts, key=lambda x: sum(inside(m, x, k) for m in marks)), k))


class Page:
    """A page in parts, for a look to place: lead (what comes before the steps), steps, sounds, sections (the rest), each from the Markdown."""

    def __init__(self, file, glossary, draft=False):
        self.draft = draft
        self.file, self.glossary = file, glossary
        self.facts, self.body, _ = K.front(file)
        self.tag = self.facts["tag"]
        self.media = SITE / "media" / self.tag
        self.terms = []
        self.sections, self.steps, self.sounds = [], [], []
        for part in re.split(r"^## ", self.body, flags=re.M)[1:]:
            title, text = part.split("\n", 1)
            title = title.strip()
            for m in re.finditer(r"^::: compare (.+?)\n(.*?)^:::$", text, re.S | re.M):
                self.sounds.append(self.compare(m[1], m[2]))
            steps = re.findall(r"^\d+\. ### (.+?)\n(.*?)(?=^\d+\. ### |\Z)", text, re.S | re.M)
            kind = "steps" if steps else "sounds" if "::: compare" in text else "text"
            for name, t in steps:
                pic = re.search(r"!\[([^\]]*)\]\((\w[\w-]*)\)", t)
                self.steps.append(dict(n=len(self.steps) + 1, id=slug(name), title=name, html=self.md(re.sub(r"^   ", "", t.replace(pic[0], "") if pic else t, flags=re.M)),
                                       pic=self.picture(pic[1], pic[2]) if pic else None))
            folds = [dict(id=slug(a), title=self.md(a.strip()).removeprefix("<p>").removesuffix("</p>"), html=self.md(b)) for a, b in re.findall(r"^\?\?\? (.+?)\n(.*?)(?=^\?\?\? |\Z)", text, re.S | re.M)]
            self.sections.append(dict(id=slug(title), title=title, kind=kind, html="" if kind != "text" or folds else self.md(text), folds=folds))

    def picture(self, alt, name):
        import struct
        f = self.media / f"{name}.png"
        if not f.exists() and self.draft and self.facts.get("draft"):
            return dict(missing=name, alt=html.escape(alt), marks=[])
        if not f.exists():
            raise SystemExit(f"{self.file}: no picture {f.relative_to(ROOT)}: run site shots {self.tag}")
        w, h = (x // 2 for x in struct.unpack(">II", f.read_bytes()[16:24]))
        marks = json.loads(f.with_suffix(".json").read_text()) if f.with_suffix(".json").exists() else []
        phone = narrow(w, marks)
        if phone:
            marks = [dict(m, off=not inside(m, *phone)) for m in marks]
        return dict(src=f"media/{self.tag}/{f.name}", w=w, h=h, alt=html.escape(alt), marks=marks, phone=phone,
                    low=any(m.get("tag") and m["tag"]["side"] == "b" and m["tag"]["at"][1] > 100 - 100 * 24 / h for m in marks))

    def compare(self, title, text):
        items = []
        for line in text.strip().splitlines():
            name, label = (x.strip() for x in line.split("|"))
            f = self.media / f"{name}.m4a"
            if not f.exists() and self.draft and self.facts.get("draft"):
                items.append(dict(src="", label=html.escape(label), dur="", peaks=[0] * 240))
                continue
            if not f.exists():
                raise SystemExit(f"{self.file}: no sound {name}: run site shots {self.tag}")
            facts = json.loads(f.with_suffix(".json").read_text())
            items.append(dict(src=f"media/{self.tag}/{f.name}", label=html.escape(label), dur=clock(facts["secs"]), peaks=facts["peaks"]))
        return dict(id=slug(title), title=html.escape(title), items=items)

    def term(self, m):
        """A marked word: a button, so that a finger and the keyboard get to it too."""
        if m[2] not in self.glossary:
            raise SystemExit(f"{self.file}: '{m[2]}' is not in glossary.yml")
        g = self.glossary[m[2]]
        self.terms.append(g)
        i = f"t{len(self.terms)}"
        return (f'<span class="term"><button type="button" aria-describedby="{i}">{m[1]}</button>'
                f'<span role="tooltip" id="{i}"><b>{html.escape(g["word"])}: </b>{html.escape(g["says"])}</span></span>')

    def md(self, s):
        from markdown_it import MarkdownIt
        s = re.sub(r"\[([^\]]+)\]\{([\w-]+)\}", self.term, s)
        return MarkdownIt("commonmark", {"html": True}).enable("table").render(s).replace("<blockquote>", '<blockquote class="live">').strip()

    def clip(self):
        name = self.facts.get("clip")
        d = SITE / "media" / self.facts.get("clip_of", self.tag)
        if not name or not (d / f"{name}.mp4").exists():
            if name and not (self.draft and (self.facts.get("draft") or self.tag == "home")):
                raise SystemExit(f"{self.file}: no clip {name}: run site shots {d.name}")
            return None
        if not self.facts.get("clip_says"):
            raise SystemExit(f"{self.file}: say in clip_says what is seen and heard in the clip")
        secs = round(json.loads((d / f"{name}.mp4.json").read_text())["secs"])
        return dict(src=f"media/{d.name}/{name}.mp4", poster=f"media/{d.name}/{name}.jpg", secs=secs, says=html.escape(self.facts["clip_says"]))


    def film(self):
        """The introduction on the home page, once its length is filled in: then its two files must be there."""
        n = self.facts.get("film_length")
        if not n:
            return None
        n = f"{n // 60}:{n % 60:02d}" if isinstance(n, int) else n      # (YAML reads 1:40 without quotes as 100)
        src, poster = (f"media/{self.tag}/{self.facts['film']}.{x}" for x in ("mp4", "jpg"))
        for f in (src, poster):
            if not (SITE / f).exists() and self.draft and self.facts.get("draft"):
                return None
            if not (SITE / f).exists():
                raise SystemExit(f"{self.file}: film_length is filled in, but there is no {f}")
        small = src.replace(".mp4", "-small.mp4")
        return dict(src=src, small=small if (SITE / small).exists() else None, poster=poster, length=n)

    def still(self):
        """What stands in its place until then."""
        name = self.facts.get("still")
        return self.picture(self.facts.get("still_says", ""), name) if name else None


def build(out, draft=False):
    import jinja2
    import yaml
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(SITE / "look"), autoescape=False, trim_blocks=True, lstrip_blocks=True)
    fs = K.features()
    glossary = yaml.safe_load((SITE / "glossary.yml").read_text())
    home = yaml.safe_load((SITE / "home.yml").read_text())
    files = [f for f in sorted((SITE / "pages").glob("*.md")) if draft or not K.front(f.name)[0].get("draft")]
    pages = {K.front(f.name)[0]["tag"]: f.name.replace(".md", ".html") for f in files}
    shown = lambda l: [x for x in l if draft or x["tag"] in pages]
    peaks = SITE / "media/home/lift.json"
    if K.front("index.md")[0].get("remix") and (not draft or peaks.exists()):
        home["mix_peaks"] = peaks.read_text()
        home["bloom_peaks"] = peaks.with_name("bloom.json").read_text()
    home.update({k: shown(home[k]) for k in ("start", "goals", "places")})
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(SITE / "static", out)
    for f in (SITE / "look").iterdir():
        if f.suffix != ".html":
            shutil.copy(f, out)
    shutil.copy(ROOT / "digitalcrate/static/icon.svg", out / "icon.svg")
    env.globals.update(bars=bars, features=shown(fs), by={f["tag"]: f for f in fs}, pages=pages, draft=draft, version=K.version(), says={K.front(f.name)[0]["tag"]: K.front(f.name)[0].get("summary", "") for f in files}, art={f["tag"]: site_covers.draw(f["cover"]) for f in fs if "cover" in f},
                       install=re.search(r"^curl -fsSL .*install\.sh \| bash$", (ROOT / "README.md").read_text(), re.M)[0], **home)
    for f in files:
        p = Page(f.name, glossary, draft)
        name = f.name.replace(".md", ".html")
        (out / name).write_text(env.get_template({"home": "home.html", "all": "all.html"}.get(p.tag, "feature.html")).render(p=p, page=p.facts, clip=p.clip(), film=p.film(), still=None if p.film() else p.still(), here=name))
    for f in out.glob("*.html"):
        for to in set(re.findall(r'href="([\w-]+\.html)', f.read_text())):
            if not (out / to).exists():
                raise SystemExit(f"{f.name}: a link to {to}, which isn't there (is its page a draft?)")
    for m in sorted({m for f in out.glob("*.html") for m in re.findall(r'"(media/[^"]+)"', f.read_text())}):      # (only what these pages show)
        (out / m).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(SITE / m, out / m)
    (out / ".nojekyll").write_text("")
    r = subprocess.run([sys.executable, "-m", "pagefind", "--site", str(out)], capture_output=True, text=True)
    if r.returncode and "No module named" not in r.stderr:
        raise SystemExit("the search: " + (r.stderr or r.stdout)[-600:])
    print(f"{out}: {len(files)} pages, {sum(f.stat().st_size for f in out.rglob('*') if f.is_file()) / 1e6:.1f} MB" + (", without search (pagefind is not installed)" if r.returncode else ""))


# ---------- clips, pictures and sounds: made again often, so git keeps only what they are called and their checksum (site/media.json)

def media_pack(to):
    """What the pages show (drafts too) of site/media, with what is written down about each, as one file named after what is in it, and site/media.json.
    -> what to do with it"""
    import hashlib
    import tempfile
    import zipfile
    with tempfile.TemporaryDirectory() as d:
        build(Path(d) / "all", True)
        shown = [SITE / f.relative_to(Path(d) / "all") for f in (Path(d) / "all/media").rglob("*") if f.is_file()]
    files = sorted({g for f in shown for g in (f, f.with_suffix(".json"), f.with_name(f.name + ".json")) if g.is_file()})
    if not files:
        raise SystemExit("site/media is empty")
    part = Path(to) / "site-media.zip"
    with zipfile.ZipFile(part, "w") as z:      # (always the same bytes for the same files)
        for f in files:
            z.writestr(zipfile.ZipInfo(f.relative_to(SITE / "media").as_posix(), (2020, 1, 1, 0, 0, 0)), f.read_bytes())
    sha = hashlib.sha256(part.read_bytes()).hexdigest()
    out = part.rename(part.with_name(f"site-media-{sha[:12]}.zip"))
    (SITE / "media.json").write_text(json.dumps(dict(file=out.name, sha256=sha, bytes=out.stat().st_size, files=len(files)), indent=1) + "\n")
    return f"""{out}: {len(files)} files, {out.stat().st_size / 1e6:.1f} MB. Put it on GitHub before the site is built there:
    gh release upload {MEDIA_AT} {out}
The first time, make the place for it:
    gh release create {MEDIA_AT} --prerelease --latest=false --title "Website: clips, pictures and sounds" --notes "Used to build the website. Not a version of the app." """.rstrip()


def media_get(base=None):
    """What site/media.json names, into site/media: nothing is taken over unless it is exactly that file."""
    import hashlib
    import io
    import urllib.request
    import zipfile
    want = json.loads((SITE / "media.json").read_text())
    data = urllib.request.urlopen(f"{base or MEDIA_URL}/{want['file']}", timeout=120).read()
    if hashlib.sha256(data).hexdigest() != want["sha256"]:
        raise SystemExit(f"{want['file']} is not the file site/media.json names")
    shutil.rmtree(SITE / "media", ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        z.extractall(SITE / "media")
    print(f"site/media: {want['files']} files")


if __name__ == "__main__":
    what, args = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if what == "build":
        draft = "--draft" in args
        args = [a for a in args if a != "--draft"]
        build(Path(args[0] if args else ROOT / "site_out").resolve(), draft)
    elif what == "check" and args:
        if "--repo" in args:
            i = args.index("--repo")
            K.REPO = Path(args[i + 1])
            del args[i:i + 2]
        write = "--write" in args
        args = [a for a in args if a != "--write"]
        print("\n".join(K.mark(args[0])) if write else K.check(*args[:2]))
    elif what == "media" and args and args[0] == "get":
        media_get()
    elif what == "media" and args and args[0] == "pack":
        print(media_pack(args[1] if len(args) > 1 else "."))
    elif what == "shots" and args:
        raise SystemExit(subprocess.run([sys.executable, str(ROOT / "tools/site_shots.py"), *args]).returncode)
    else:
        raise SystemExit(__doc__)
