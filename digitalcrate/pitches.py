"""The names of the twelve pitches, and a key read from what is written: every part of the app spells and reads them
here. (The page reads a key's root the same way: static/slicetune.js rootOf.)

    MIXED     as most songs' keys are spelled: the library's own (tracks.key, samples.key)
    SHARPS    sharps only: the stem mixer's and the song keys'
    FLATS     flats only: a chord's name in a flat key
    pc_of("Eb")        3: a pitch's own name, "D#" too
    root_of("F#m")     6: the root of a key as a pitch class, or None
    read_key("Fm")     (5, "minor"): "F minor", "f#", "Bb maj", "8A" (Camelot), "E\u266dm" too; None when it is no key
"""
import re
from functools import lru_cache

MIXED = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
SHARPS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLATS = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
_LETTER = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_SIGN = {"#": 1, "\u266f": 1, "b": -1, "\u266d": -1}
_ROOT = re.compile(r"\s*([A-Ga-g])([#\u266fb\u266d]?)")
_CAMELOT = re.compile(r"(\d{1,2})([ABab])")


@lru_cache(1024)
def pc_of(name):
    """A pitch by its name, whichever way it is spelled; ValueError when none is called that."""
    if not _ROOT.fullmatch(str(name)):
        raise ValueError(f"no pitch is called {name!r}")
    return root_of(name)


@lru_cache(1024)
def root_of(key):
    m = _ROOT.match(str(key or ""))
    return (_LETTER[m[1].upper()] + _SIGN.get(m[2], 0)) % 12 if m else None


@lru_cache(1024)
def read_key(key):
    k = str(key or "").strip()
    m = _CAMELOT.fullmatch(k)
    if m:   # (round the circle of fifths: 8B is C, 8A its relative minor)
        n, minor = int(m[1]), m[2] in "Aa"
        return ((7 * (n - 8) + (9 if minor else 0)) % 12, "minor" if minor else "major") if 1 <= n <= 12 else None
    m = _ROOT.match(k)
    rest = k[m.end():].strip() if m else None
    if rest not in ("", "m", "min", "minor", "maj", "major"):
        return None
    return root_of(k), "minor" if rest in ("m", "min", "minor") else "major"
