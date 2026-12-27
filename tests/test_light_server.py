"""The app answers its page without the models: what mines, separates or listens loads torch, essentia and more, hundreds of MB that stay in the
server's memory for as long as it runs. A fresh Python answers what the page asks at its start and on the Import page, and is looked at."""
import subprocess
import sys

HEAVY = ("torch", "essentia", "librosa", "demucs", "allin1", "transformers", "madmom", "tensorflow", "onnxruntime", "audio_separator")
PAGE = r"""
import sys, sqlite3
HEAVY = %r
def light(what):
    got = [m for m in HEAVY if m in sys.modules]
    assert not got, (what, got)
from digitalcrate import serve
from digitalcrate.db import connect
con = connect()
con.execute("INSERT INTO tracks(id, path, artist, title, duration, status) VALUES (1, 'a.wav', 'A', 'T', 200, 'done')")
con.execute("INSERT INTO samples(id, track_id, path, category, subtype, kind, created_at, mood_sims) VALUES ('x', 1, 'Vocals/VoxPhrase_x.wav', 'Vocals', 'Phrases', 'free', '2030-01-01 00:00:00', '[]')")
con.commit()
light("starting")
from digitalcrate import browser, build, drumcheck, live, recat, sets, ready, batches
light("the library's page")
drumcheck.status(); recat.overrides(); light("the drum check's count")
recat.new_path(dict(con.execute("SELECT * FROM samples").fetchone()), "Percussion", "Kick"); light("moving a sample")
serve.analysis(); light("Library analysis")
ready.behind(con); ready.both([200, None]); light("what an import costs")
batches.coverage(con); light("how much is mined")
from digitalcrate.mixtape import web
web.songs({}); web.reading(); light("the Mixtape's songs")
from digitalcrate import stems
stems.library(); light("Mashup's songs")
print("LIGHT")
"""


def test_the_page_is_answered_without_the_models(tmp_path):
    import os
    r = subprocess.run([sys.executable, "-c", PAGE % (HEAVY,)], capture_output=True, text=True, timeout=120, env=dict(os.environ, DIGITALCRATE_LIBRARY=str(tmp_path / "lib")))
    assert "LIGHT" in r.stdout, r.stderr[-1500:]


def test_the_names_are_the_same_everywhere():
    from digitalcrate import percussion, process, recat, vocab
    assert process.MOOD_PROMPTS is vocab.MOOD_PROMPTS and process.SUBTYPE_PREFIX is vocab.SUBTYPE_PREFIX
    assert percussion.SUBTYPES is vocab.SUBTYPES is recat.SUBTYPES["Percussion"] and percussion.PREFIX is vocab.PREFIX


def test_the_words_vectors_are_kept_so_the_model_is_loaded_once(tmp_path, monkeypatch):
    import numpy as np
    from digitalcrate import config as C, models, taste_report as R
    asked = []

    class Clap:
        def embed_text(self, words):
            asked.append(len(words))
            return np.arange(len(words) * 3, dtype=np.float32).reshape(-1, 3)
    monkeypatch.setattr(C, "DATA_DIR", tmp_path)
    monkeypatch.setattr(models, "clap", lambda: Clap())
    monkeypatch.setattr(R, "_WORDS_T", {})
    a = R._words_text()
    monkeypatch.setattr(R, "_WORDS_T", {})                          # (the app started again)
    assert np.array_equal(a, R._words_text()) and asked == [len(R.WORDS)]
    monkeypatch.setattr(R, "_WORDS_T", {})
    monkeypatch.setattr(R, "WORDS", list(R.WORDS)[:2])              # other words: made again
    assert len(R._words_text()) == 2 and asked[1:] == [2]
