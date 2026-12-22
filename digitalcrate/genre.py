"""Clean genre families for tracks.

Order of evidence, per track:
  1. your overrides: [genres] in digitalcrate.toml, artist = family (file tags are often just wrong);
  2. the file's genre tag, mapped by keyword; Ambient and Electronic win in compound tags ("Disco/Deep House/Funk");
  3. the artist's consensus: the most common family among their tagged tracks anywhere in the collection;
  4. the Discogs styles heard in the audio (styles.py), the artist's most common one across their songs;
  5. "Other": nothing says what it is. (CLAP used to guess here from the average of the song's samples. Against songs
     with known tags its guess was right 42% of the time, 12% when it said "Choral & Sacred": a stem of anyone singing
     sounds like a choir to it.)
"""
import re
from collections import Counter

FAMILIES = {  # family: tag keywords
    "Choral & Sacred": ["choral", "sacred", "chant", "gospel", "mass", "requiem"],
    "Classical": ["classical", "baroque", "opera", "symphon", "romantic", "chamber", "orchestr", "concerto"],
    "Jazz": ["jazz", "bebop", "bebob", "swing", "fusion", "bossa"],
    "Soul & R&B": ["r&b", "rnb", "soul", "funk", "motown", "neo soul", "quiet storm"],
    "Hip-Hop": ["hip-hop", "hip hop", "rap"],
    "Folk": ["folk", "singer-songwriter", "americana", "country", "bluegrass", "blues"],
    "World": ["world", "african", "ethnic", "latin", "brazil", "mpb", "reggae", "chinese", "japanese", "indian", "afro"],
    "Soundtrack": ["soundtrack", "score", "film", "game", "library", "exotica", "mall"],
    "Ambient": ["ambient", "new age", "drone", "meditat", "kankyo", "chillout"],
    "Electronic": ["electronic", "electronica", "techno", "house", "idm", "dub", "minimal", "dance", "trance",
                    "footwork", "juke", "bass", "garage", "electro", "trip hop", "trip-hop", "disco", "edits",
                    "downtempo", "breaks", "breakbeat", "jungle", "drum and bass", "drum & bass", "dnb", "synth",
                    "leftfield", "glitch", "broken beat", "acid", "balearic", "krautrock", "kosmische"],
    "Experimental": ["experimental", "noise", "avant", "musique concrete"],
    "Rock & Indie": ["rock", "indie", "alternative", "punk", "psych", "shoegaze", "alt."],
    "Pop": ["pop"],
}
ORDER = list(FAMILIES) + ["Other"]
PRIORITY = ["Ambient", "Electronic"] + [f for f in FAMILIES if f not in ("Ambient", "Electronic")]


# Whole tags whose words point the wrong way (garage rock isn't Electronic, lovers rock isn't Rock): checked first.
EXACT = {"garage rock": "Rock & Indie", "acid rock": "Rock & Indie", "symphonic rock": "Rock & Indie",
         "blues rock": "Rock & Indie", "country rock": "Rock & Indie", "funk metal": "Rock & Indie",
         "acid jazz": "Soul & R&B", "future jazz": "Electronic",
         "dancehall": "World", "lovers rock": "World", "rocksteady": "World", "gamelan": "World",
         "new jack swing": "Soul & R&B", "swingbeat": "Soul & R&B", "rnb/swing": "Soul & R&B",
         "rhythm & blues": "Soul & R&B", "minimalism": "Classical", "trap": "Hip-Hop",
         "samba": "World", "highlife": "World", "chill out": "Ambient"}
WORD = {"rap", "mall", "mass", "game"}  # short keywords that count only at the start of a word ("therapy" isn't rap);
#                                         "mass" only as the whole word ("massive" isn't sacred)


def from_tag(tag):
    t = (tag or "").lower().strip()
    if not t or t in ("other", "unknown", "general", "misc"):
        return None
    if t in EXACT:
        return EXACT[t]
    def has(k):
        if k not in WORD:
            return k in t
        return re.search(r"\b" + re.escape(k) + (r"(es)?\b" if k == "mass" else ""), t)
    for fam in PRIORITY:
        if any(has(k) for k in FAMILIES[fam]):
            return fam
    return "Other"


def _norm(a):
    return " ".join((a or "").lower().split())


def overrides():
    """[genres] in digitalcrate.toml: artist = family. Matching ignores case and extra spaces."""
    from . import config as C
    out = {}
    for a, f in (C._cfg.get("genres") or {}).items():
        if f in FAMILIES or f == "Other":
            out[_norm(a)] = f
        else:
            print(f"digitalcrate.toml [genres]: unknown family {f!r} for {a!r} (use one of: {', '.join(ORDER)})")
    return out


def artist_consensus():
    """Most common tag family per artist across the whole collection (not just mined tracks)."""
    from .db import connect
    votes = {}
    for r in connect().execute("SELECT artist, genre, count(*) n FROM tracks GROUP BY artist, genre"):
        f = from_tag(r["genre"])
        if f and f != "Other":
            votes.setdefault(_norm(r["artist"]), Counter())[f] += r["n"]
    return {a: c.most_common(1)[0][0] for a, c in votes.items()}


def family(artist, tag, ov=None, cons=None, tid=None, sty=None):
    """Family for one track, or None when nothing says. sty: styles.families() (track id -> family)."""
    ov = overrides() if ov is None else ov
    a = _norm(artist)
    if a in ov:
        return ov[a]
    f = from_tag(tag)
    if f and f != "Other":
        return f
    cons = artist_consensus() if cons is None else cons
    return cons.get(a) or (sty or {}).get(tid) or f


def assign(rows, emb=None):
    """rows: sample rows with track_id + genre tag. Returns the family per row, "Other" when nothing says. (emb, the
    rows' CLAP embeddings, is not used: see the note at the top.)"""
    from .styles import families
    ov, cons, sty = overrides(), artist_consensus(), families()
    fam = {}
    for r in rows:
        if r["track_id"] not in fam:
            fam[r["track_id"]] = family(r["artist"], r["genre"], ov, cons, r["track_id"], sty) or "Other"
    return [fam[r["track_id"]] for r in rows]
