"""How loud the website's clips and sounds are, and how a sound is written (tools/site_shots.py)."""
import json
import sqlite3
import subprocess
import tempfile

import numpy as np
import soundfile as sf

import trailer as T

LOUD, LIMITED = -16, 4      # how loud everything on the site is (LUFS), and how far at most a limiter may hold the peaks for it (dB)


def gain_to(x, sr):
    """How many dB bring this to LOUD, or as near to it as its peaks allow."""
    peak = 20 * np.log10(max(float(np.abs(x).max()), 1e-6))
    return min(LOUD - T.loudness(x, sr), -1.5 - peak + LIMITED)


def leveled(x, sr, db):
    """At that level, its peaks held, and eased in and out so that nothing clicks."""
    x = np.array(x, np.float32) * 10 ** (db / 20)
    k = int(.01 * sr)
    x[:k] *= np.linspace(0, 1, k)[:, None]
    x[-k * 3:] *= np.linspace(1, 0, k * 3)[:, None]
    return T.limit(x, -1.5, sr)


def save_sound(out, x, sr):
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        sf.write(f.name, x, sr)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f.name, "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", f"{out}.m4a"], check=True)
    write_peaks(out.parent / f"{out.name}.m4a")
    print(f"  {out.name}.m4a {len(x) / sr:.1f} s, {T.loudness(x, sr):.1f} LUFS")


def write_peaks(sound, n=240):
    """A sound's length and its shape, n heights of 0 to 100, beside it: a look can draw it without decoding anything."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(sound), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.abs(np.frombuffer(raw, np.float32))
    k = len(x) // n
    p = x[:k * n].reshape(n, k).max(1)
    sound.with_suffix(".json").write_text(json.dumps(dict(secs=round(len(x) / 16000, 2), peaks=(100 * p / max(p.max(), 1e-6)).round().astype(int).tolist())))


# ---------- a song as it is on the record, or a part of it, without the app

def library_db():
    """The video's library, only read, and the folder it keeps its data in."""
    env = dict(line.removeprefix("export ").split("=", 1) for line in T.ENV.read_text().splitlines() if line.startswith("export "))
    data = T.Path(env["DIGITALCRATE_LIBRARY"]) / "_data"
    return sqlite3.connect(f"file:{data}/samples.sqlite?mode=ro", uri=True), data


def song(track):
    """What the video's library knows of a song: its file, where its bars start (seconds), and the folder of its parts."""
    con, data = library_db()
    path = con.execute("SELECT path FROM tracks WHERE id=?", (track,)).fetchone()[0]
    d = data / "stems" / f"t{track}"
    return path, json.loads((d / "meta.json").read_text())["bars"], d


def read(path, a, b, sr=48000):
    """A file's sound from a to b (seconds), in stereo."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ss", f"{a:.4f}", "-t", f"{b - a:.4f}", "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def record(track, bar, n, part=None):
    """n bars of a song from its bar (counted from 0), as recorded; part: only its vocals, drums, bass or other."""
    path, bars, d = song(track)
    return read(d / f"{part}.flac" if part else path, bars[bar], bars[bar + n])
