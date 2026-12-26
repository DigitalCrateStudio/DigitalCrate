import sqlite3
from .config import DB_PATH, DATA_DIR

SCHEMA = """
CREATE TABLE IF NOT EXISTS tracks (
    id INTEGER PRIMARY KEY,
    path TEXT UNIQUE,
    artist TEXT, album TEXT, title TEXT, genre TEXT, year TEXT,
    duration REAL, mtime REAL,
    status TEXT DEFAULT 'new', error TEXT,
    bpm REAL, bpm_conf REAL, tempo_ok INTEGER,
    key TEXT, scale TEXT, camelot TEXT, key_strength REAL,
    separated INTEGER, clean_frac REAL, vocal_frac REAL,
    processed_at TEXT
);
CREATE TABLE IF NOT EXISTS samples (
    id TEXT PRIMARY KEY,
    track_id INTEGER REFERENCES tracks(id),
    source TEXT, rendered_from TEXT,
    category TEXT, subtype TEXT, kind TEXT,
    start REAL, dur REAL, bpm REAL, bars INTEGER,
    key TEXT, scale TEXT, camelot TEXT, key_strength REAL, key_from TEXT, note TEXT,
    chroma TEXT, centroid REAL, flatness REAL, pratio REAL, dominance REAL, drum_leak REAL,
    loudness REAL, quality REAL,
    clap BLOB, type_probs TEXT, mood_sims TEXT, instrument TEXT,
    path TEXT, env TEXT, tags TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS samples_track ON samples(track_id);
CREATE INDEX IF NOT EXISTS samples_cat ON samples(category);
CREATE INDEX IF NOT EXISTS samples_path ON samples(path);  -- (looked up by path all over: without it each lookup read the whole table)
-- every other table, all made here: a read can rely on its table being there, and other modules open their own
-- connections, where a CREATE while the main connection holds a write transaction fails with "database is locked"
CREATE TABLE IF NOT EXISTS overrides (sample_id TEXT PRIMARY KEY, category TEXT, subtype TEXT,
    old_category TEXT, old_subtype TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS variants (sample_id TEXT, idx INTEGER, technique TEXT,
    chain TEXT, seed INTEGER, path TEXT, PRIMARY KEY(sample_id, idx));
CREATE TABLE IF NOT EXISTS favorites (path TEXT PRIMARY KEY, sample_id TEXT,
    label TEXT, added_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS sketches (name TEXT PRIMARY KEY, state TEXT, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS trash (sample_id TEXT PRIMARY KEY, path TEXT, track_id INTEGER,
    rows TEXT, files TEXT, deleted_at REAL);
CREATE TABLE IF NOT EXISTS collections (name TEXT PRIMARY KEY, created_at REAL, note TEXT);
CREATE TABLE IF NOT EXISTS collection_items (collection TEXT, path TEXT, sample_id TEXT, added_at REAL,
    PRIMARY KEY (collection, path));
CREATE TABLE IF NOT EXISTS events (ts REAL, path TEXT, sample_id TEXT, type TEXT, value REAL, context TEXT);
CREATE INDEX IF NOT EXISTS events_path ON events(path);
CREATE TABLE IF NOT EXISTS embeddings (path TEXT PRIMARY KEY, clap BLOB);
CREATE TABLE IF NOT EXISTS shootout_votes (clip TEXT, sample TEXT, task TEXT, method TEXT,
    material TEXT, rating INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS yt_scout (id TEXT PRIMARY KEY, query TEXT, url TEXT, title TEXT,
    channel TEXT, duration REAL, views INTEGER, score REAL, vocal REAL, neg REAL, taste REAL,
    best_at REAL, snippet TEXT, status TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS pair_votes (trial TEXT PRIMARY KEY, rating INTEGER, ts REAL);
CREATE TABLE IF NOT EXISTS drum_labels (sample_id TEXT PRIMARY KEY, pieces TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS drum_review (sample_id TEXT PRIMARY KEY, kind TEXT, from_subtype TEXT, to_subtype TEXT,
    reason TEXT, prev_override TEXT, ts REAL, done REAL);  -- the drum check's moves (kind 'auto') and flags ('review')
CREATE TABLE IF NOT EXISTS rack_beats (name TEXT PRIMARY KEY, kit TEXT, kit_name TEXT, state TEXT, bpm REAL, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS mash_layers (id INTEGER PRIMARY KEY, created_at TEXT, updated_at TEXT, role TEXT, kind TEXT,
    name TEXT, key TEXT UNIQUE, part TEXT, bpm REAL, song_key TEXT, source TEXT, tags TEXT, fav INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS mash_defaults (key TEXT PRIMARY KEY, data TEXT, updated_at TEXT);  -- 'skip:<stem>': a new Step Slicer's start
CREATE TABLE IF NOT EXISTS moved (old TEXT PRIMARY KEY, new TEXT);  -- a sample's path before recat moved it, and now
-- what an analysis found of a song or a sample (empty until it has run)
CREATE TABLE IF NOT EXISTS sections (track_id INTEGER PRIMARY KEY, secs TEXT, model TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS styles (track_id INTEGER PRIMARY KEY, top TEXT, probs BLOB, emb BLOB, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS words (sample_id TEXT PRIMARY KEY, text TEXT, words TEXT, how TEXT, model TEXT, lang TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS mb (track_id INTEGER PRIMARY KEY, recordings TEXT, samples TEXT, artist_mbid TEXT,
    checked_at TEXT DEFAULT CURRENT_TIMESTAMP);  -- MusicBrainz: a song's recordings, and an artist's likes
CREATE TABLE IF NOT EXISTS mb_artist (name TEXT PRIMARY KEY, mbid TEXT, similar TEXT, checked_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS sample_notes (path TEXT PRIMARY KEY, fine BLOB, cents REAL, clarity REAL);
CREATE TABLE IF NOT EXISTS track_tuning (track INTEGER PRIMARY KEY, cents REAL, clarity REAL);
CREATE TABLE IF NOT EXISTS song_steps (track_id INTEGER, step TEXT, PRIMARY KEY(track_id, step));  -- (looked: nothing to make)
-- what a check changed, to undo it
CREATE TABLE IF NOT EXISTS key_check (id TEXT PRIMARY KEY, key TEXT, scale TEXT, camelot TEXT, key_from TEXT,
    to_key TEXT, to_scale TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS file_check (kind TEXT, id TEXT, data TEXT, ts REAL, PRIMARY KEY (kind, id));
-- Mashup and Mixtape
CREATE TABLE IF NOT EXISTS stem_mixes (name TEXT PRIMARY KEY, state TEXT, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS stem_events (ts REAL, kind TEXT, stem TEXT, track INTEGER, bar0 INTEGER, n INTEGER, x TEXT, y INTEGER, w REAL);
CREATE TABLE IF NOT EXISTS mixtapes (name TEXT PRIMARY KEY, state TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS mixtape_apart (a INTEGER, b INTEGER, apart INTEGER, at TEXT);
CREATE TABLE IF NOT EXISTS mixtape_songs (track INTEGER PRIMARY KEY, fix TEXT, updated_at TEXT);
-- what the recommenders showed, what came of it, and how well they did
CREATE TABLE IF NOT EXISTS reco_impressions (id INTEGER PRIMARY KEY, ts REAL, surface TEXT, policy TEXT, context TEXT, shown TEXT, chosen TEXT);
CREATE TABLE IF NOT EXISTS reco_outcomes (id INTEGER PRIMARY KEY, ts REAL, imp INTEGER, surface TEXT, item TEXT,
    action TEXT, value REAL, context TEXT);
CREATE TABLE IF NOT EXISTS edit_ratings (ts REAL, path TEXT, sample_id TEXT, source TEXT, move TEXT, family TEXT,
    material TEXT, arm TEXT, params TEXT, delta BLOB, close REAL, rating INTEGER, reason TEXT);
CREATE TABLE IF NOT EXISTS taste_history (ts REAL, n_labels INTEGER, n_pos INTEGER, n_fav INTEGER, n_dislike INTEGER, auc REAL, quality_auc REAL);
-- which model a row of it measured: the rows listed here as "reco.taste" are the shared model's, the rest the earlier one's
CREATE TABLE IF NOT EXISTS taste_history_model (ts REAL PRIMARY KEY, model TEXT);
"""

# columns a table got after libraries with it were in use: added to an older library when it is next opened
COLUMNS = dict(
    samples="""env TEXT, tags TEXT, parent_id TEXT, root_id TEXT, ops TEXT, edit_params TEXT, via TEXT,
               chords TEXT, pad_still REAL, pad_steady REAL, grain REAL, quality_raw REAL, recut TEXT,
               loop_start REAL, loop_end REAL, loop_q REAL, loop_xf REAL""",  # (via: 'pads' for what the pad finder added)
    tracks="""policy TEXT, scout_vocal REAL, scout_sparse REAL, scout_ref REAL, scout_ref_match TEXT, scout_done INTEGER,
              scout_pad REAL, scout_score REAL, pads_done INTEGER, drums_done INTEGER""",
    # queries: every search a video turned up in; mode: voice / pads / guided scoring; emb: CLAP of its best moments
    # (what ✕ and add source learn from); moments: up to 3 previews; auto, seen: the daily inbox
    yt_scout="""queries TEXT, mode TEXT, style TEXT, emb BLOB, moments TEXT, channel_id TEXT, auto INTEGER, seen INTEGER,
                via TEXT, expanded INTEGER""",
    taste_history="auc_regression REAL, auc_trees REAL, se REAL")  # (the two models on their own; se: the measurement's own wobble)


def _columns(con):
    for table, cols in COLUMNS.items():
        have = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        for c in cols.split(","):
            if c.split()[0] not in have:
                try:
                    con.execute(f"ALTER TABLE {table} ADD COLUMN {c}")
                except sqlite3.OperationalError as e:
                    if "duplicate column" not in str(e):  # (another process opened the library at the same moment and added it)
                        raise


def _wal(con):
    """Write-ahead logging: the app reads while mining runs and analyses write, instead of waiting on their locks.
    It's a setting of the database file, so this switches it once; commits then only need synchronous=NORMAL."""
    try:
        if con.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
            con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=NORMAL")
    except sqlite3.OperationalError:  # busy right now: try again on the next connection
        pass


def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=60)
    con.row_factory = sqlite3.Row
    _wal(con)
    con.executescript(SCHEMA)
    _columns(con)
    return con
