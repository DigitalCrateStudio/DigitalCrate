"""What changed in the app between two versions, by the tags of site/features.yml, as a worklist for the website.

    python tools/site_check.py OLD [NEW]        two versions as git knows them (v0.1.1, a commit); NEW: the files as they are now
    python tools/site_check.py OLD --write      and put "checked: <the version now>" on each page with nothing left to do

A control is what a person can press, move or choose: a button, a slider, a choice of a menu, with the words on it (or, without any,
the words for a screen reader). It is found in the app's files by the name the code gives it (data-..., id), which stays when the
words change: so new words on the same control are a renaming, not one control gone and another come. It writes nothing without --write, and never fails a build.
"""
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
REPO = ROOT    # where git looks (another folder: --repo)
TAG = re.compile(r"<(button|input|select|option|output|canvas|div|span|label)\b((?:[^<>`]|`[^`]*`|=>|\$\{(?:[^{}]|\{[^{}]*\})*\})*)>([^<]{0,160})")
NAME = re.compile(r"\b(data-[a-z][\w-]*|id)=\"?([\w-]*)")
SAID = re.compile(r"\baria-label=\"([^\"]+)\"")
# the page's own helpers: item('lock', 'Keep on …'), skNum('vcnew', id, 'New chop', …), TR.num(id, 'skdens', 'density'), one('sca', 'Attack')
CALLS = (re.compile(r"\bitem\('([\w-]+)',\s*'([^']+)'"), re.compile(r"\bskNum\('([\w-]+)',\s*\w+,\s*'([^']+)'"), re.compile(r"\bTR\.num\(\w+,\s*'([\w-]+)',\s*'([^']+)'"),
         re.compile(r"\btoggle\('([\w-]+)',\s*'([^']+)'"), re.compile(r"\bslider\('([\w-]+)',\s*'([^']+)'"), re.compile(r"\['([a-z][\w-]*)',\s*'([A-Z][^']{1,30})'"))


def git(*a):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True).stdout


def read(version, path):
    if version is None:
        f = ROOT / path
        return f.read_text(errors="ignore") if f.exists() else ""
    return git("show", f"{version}:{path}")


def words(s):
    """The words of a label as a person sees them: without the code in it, an arrow or an icon."""
    s = re.sub(r"\$\{[^{}]*\}", " ", s)
    s = re.sub(r"\$\{.*", " ", s)
    s = re.sub(r"&[a-z]+;|[^\w\s'’.,:/+&%()-]", " ", s)
    return re.sub(r"\s+", " ", s).strip(" .:,-")


def controls(text):
    """{the code's name of a control: its words}"""
    out = {}
    for m in TAG.finditer(text):
        kind, attrs, label = m.groups()
        name = NAME.search(attrs)
        if not name or kind in ("div", "span", "label", "canvas", "output") and "role=" not in attrs:
            continue
        said = SAID.search(attrs)
        w = words(label) or words(said[1] if said else "")
        key = name[1] if name[1] != "id" else "#" + name[2]
        if name[1] in ("data-kp", "data-x", "data-cp") and name[2]:
            key += "=" + name[2]
        if re.search(r"[A-Za-z]{3}", w) and not re.search(r"^,| ,", w) and len(w) < 60:   # (" ,": a name put together as it is shown)
            out.setdefault(key, w)
    for i, rx in enumerate(CALLS):
        for m in rx.finditer(text):
            if words(m[2]):
                out.setdefault(f"{i}·{m[1]}", words(m[2]))
    return out


def features():
    return yaml.safe_load((SITE / "features.yml").read_text())["features"]


def front(page):
    """A page's own facts (between the --- lines) and its text with the line numbers of the file."""
    s = (SITE / "pages" / page).read_text()
    _, head, body = s.split("---\n", 2)
    return yaml.safe_load(head), body, head.count("\n") + 2


def said_on(page, label):
    """The lines of a page that speak of a control: its words in bold, as every page writes them."""
    _, body, at = front(page)
    rx = re.compile(r"\*\*" + re.escape(label) + r"(…|\.\.\.)?\*\*", re.I)
    return [at + i for i, l in enumerate(body.splitlines()) if rx.search(l)]


def said_elsewhere(label, but, name):
    """Where else on the site: other pages (in bold; a feature's own name also as a plain word) and the site's lists. -> ['page.md 12, 40', ...]"""
    word = re.compile(r"(?<![\w-])" + re.escape(label) + r"(?![\w-])")
    out = []
    for f in [*sorted((SITE / "pages").glob("*.md")), *sorted(SITE.glob("*.yml")), *sorted((SITE / "look").glob("*.html"))]:
        if f.name == but:
            continue
        rx = word if name or f.suffix != ".md" else re.compile(r"\*\*" + re.escape(label) + r"(…|\.\.\.)?\*\*", re.I)
        at = [str(i) for i, l in enumerate(f.read_text().splitlines(), 1) if rx.search(l)]
        if at:
            out.append(f"{f.name} {', '.join(at)}")
    return out


def check(old, new=None):
    """-> the worklist, as Markdown"""
    if subprocess.run(["git", "-C", str(REPO), "rev-parse", "--verify", "-q", f"{old}^{{commit}}"], capture_output=True).returncode:
        raise SystemExit(f"git knows no version {old}")
    fs = features()
    by = {f["tag"]: f for f in fs}
    was_all = {p for f in fs for p in f["files"]}
    old_text = {p: read(old, p) for p in was_all}
    new_text = {p: read(new, p) for p in was_all}
    out = [f"# What to look at on the site: {old} to {new or 'now'}", ""]
    for f in fs:
        a, b = {}, {}
        for p in f["files"]:
            a.update({k: v for k, v in controls(old_text[p]).items() if k not in a})
            b.update({k: v for k, v in controls(new_text[p]).items() if k not in b})
        changed = [p for p in f["files"] if old_text[p] != new_text[p]]
        page = f.get("page")
        lines = []
        for x, y in dict.fromkeys((a[k], b[k]) for k in sorted(a.keys() & b.keys()) if a[k].lower() != b[k].lower()):
            lines.append(("renamed", x, f"**{x}** is now **{y}**"))
        moved = {v.lower() for v in b.values()}
        for k in sorted(a.keys() - b.keys()):
            if a[k].lower() not in moved:
                lines.append(("gone", a[k], f"**{a[k]}** is gone"))
        had = {v.lower() for v in a.values()}
        for k in sorted(b.keys() - a.keys()):
            if b[k].lower() not in had:
                lines.append(("new", b[k], f"**{b[k]}** is new"))
        texts = " ".join(new_text[p] for p in f["files"]).lower()
        for c in f.get("controls", []):
            if c.lower() not in texts:
                lines.append(("gone", c, f"**{c}** is listed in features.yml and in none of its files any more"))
        on_purpose = {x.lower() for x in f.get("unsaid", [])}
        lines = [x for x in lines if not (x[0] == "new" and x[1].lower() in on_purpose)]
        if not lines and not changed:
            continue
        out.append(f"## {f['name']}  `{f['tag']}`")
        if page:
            facts, body, _ = front(page)
            out.append(f"Page: `{page}`, last checked against {facts.get('checked', 'nothing')}. {len(changed)} of its {len(f['files'])} files changed.")
        else:
            out.append(f"**No page yet.** {len(changed)} of its {len(f['files'])} files changed.")
        for kind, label, text in lines:
            at = said_on(page, label) if page else []
            other = said_elsewhere(label, page, label == f["name"]) if kind != "new" and (label == f["name"] or len(label) > 3) else []
            do = {"renamed": f"put the new words in lines {', '.join(map(str, at))}" if at else "the page doesn't name it: nothing to do, unless it should",
                  "gone": f"take it out of lines {', '.join(map(str, at))}" if at else "the page doesn't name it",
                  "new": "the page has it" if at else "say what it is for, or put it under unsaid in features.yml"}[kind]
            if other:
                do = (do + "; also " if at else "put the new words in " if kind == "renamed" else "take it out of ") + "; ".join(other)
            open_ = at and kind != "new" or kind == "new" and not at or other
            out.append(f"- [{' ' if open_ else 'x'}] {text}: {do}" if page or other else f"- {text}")
        out.append("")
        needs = [by[d]["name"] for d in f.get("depends", []) if d in by and any(old_text[p] != new_text[p] for p in by[d]["files"])]
        if needs:
            out += [f"It depends on what changed too: {', '.join(needs)}.", ""]
        if changed:
            mine = [l for l in git("log", "--format=%h %s", f"{old}..{new or 'HEAD'}", "--", *f["files"]).splitlines()]
            out += ["Commits: " + "; ".join(x[:100] for x in mine[:8]) + (f"; and {len(mine) - 8} more" if len(mine) > 8 else ""), ""]
    if new is None and (left := loose()):
        out += ["## No feature has these", "", *(f"- [ ] `{f}`: put it under a feature in features.yml" for f in left), ""]
    if none := [f["name"] for f in fs if not f.get("page")]:
        out += [f"## No page yet ({len(none)} of {len(fs)})", "", ", ".join(none) + ".", ""]
    return "\n".join(out)



ASIDE = {"shell-hosted.css", "shell-look.css", "shell.css", "beat1.css", "pairtest.html", "shootout.html", "icon.png", "icon.svg"}    # (how it looks; tests by ear)


def loose():
    """The page's files that belong to no feature: a new one would never be asked about."""
    there = {f"digitalcrate/static/{f.name}" for f in (ROOT / "digitalcrate/static").iterdir() if f.is_file() and f.name not in ASIDE and not f.name.startswith(".")}
    return sorted(there - {p for f in features() for p in f["files"]})


def version(at=None):
    m = re.search(r'^version = "(.+?)"', read(at, "pyproject.toml"), re.M)
    return m[1] if m else None


def mark(old):
    """Put the version now on every page with nothing open since OLD. Only the check writes it: a page last checked before OLD is left as it is,
    for what changed in between has not been looked at. -> what was done, a line for each page"""
    was, now = version(old), version()
    if not (was and now):
        return [f"Nothing written: no version found at {old if now else 'pyproject.toml'}."]
    parts = {m[1]: m[0] for m in re.finditer(r"^## .*?`([\w-]+)`$.*?(?=^## |\Z)", check(old), re.M | re.S)}
    out = []
    for f in features():
        if not f.get("page"):
            continue
        file = SITE / "pages" / f["page"]
        has = str(front(f["page"])[0].get("checked", ""))
        left = parts.get(f["tag"], "").count("- [ ]")
        if left:
            out.append(f"{f['page']}: {left} still to do, not marked")
        elif has not in ("", was, now):
            out.append(f"{f['page']}: last checked against {has}, so check from there first")
        else:
            head, body = file.read_text().split("---\n", 2)[1:]
            head = re.sub(r"^checked:.*\n", "", head, flags=re.M) + f"checked: {now}\n"
            file.write_text(f"---\n{head}---\n{body}")
            out.append(f"{f['page']}: checked against {now}")
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--repo" in args:
        i = args.index("--repo")
        REPO = Path(args[i + 1])
        del args[i:i + 2]
    if not args:
        raise SystemExit(__doc__)
    write = "--write" in args
    args = [a for a in args if a != "--write"]
    print("\n".join(mark(args[0])) if write else check(*args[:2]))
