"""SQLite storage. Every player-owned row carries player_id and cascades on player deletion."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS players (
    player_id TEXT PRIMARY KEY,          -- maishift's per-app id (stable; handles can change)
    handle TEXT, region TEXT, profile_json TEXT,
    access_token_enc TEXT, refresh_token_enc TEXT, token_expires_at REAL,
    needs_relogin INTEGER NOT NULL DEFAULT 0,
    relogin_since REAL,                   -- when maishift access stopped working (purged after a grace period)
    access_checked_at REAL,               -- last daily check that maishift still grants access
    upload_token_hash TEXT UNIQUE,
    records_synced_at TEXT,               -- maishift syncedAt of the records we hold
    created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS sessions (
    id_hash TEXT PRIMARY KEY,
    player_id TEXT NOT NULL REFERENCES players(player_id) ON DELETE CASCADE,
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS oauth_pending (
    state TEXT PRIMARY KEY, verifier TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS plays (
    player_id TEXT NOT NULL REFERENCES players(player_id) ON DELETE CASCADE,
    key TEXT NOT NULL,                    -- playedAt|track|title|chartType|difficulty (rebuilt server-side)
    source TEXT, region TEXT, played_at TEXT, track INTEGER,
    title TEXT, chart_type TEXT, difficulty TEXT, level TEXT, jacket_hash TEXT,
    achievement REAL, dx_score INTEGER, dx_score_max INTEGER,
    combo_flag TEXT, sync_flag TEXT, ach_new_record INTEGER, dx_new_record INTEGER,
    fast INTEGER, late INTEGER, max_combo INTEGER, total_combo INTEGER,
    max_sync INTEGER, total_sync INTEGER, rating INTEGER, rating_delta INTEGER, place TEXT,
    imported_at TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (player_id, key)
);
CREATE INDEX IF NOT EXISTS plays_by_time ON plays (player_id, played_at);
CREATE TABLE IF NOT EXISTS judgments (
    player_id TEXT NOT NULL, play_key TEXT NOT NULL, note_type TEXT NOT NULL,
    critical INTEGER, perfect INTEGER, great INTEGER, good INTEGER, miss INTEGER,
    PRIMARY KEY (player_id, play_key, note_type),
    FOREIGN KEY (player_id, play_key) REFERENCES plays(player_id, key) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS play_loss (
    player_id TEXT NOT NULL, play_key TEXT NOT NULL,
    tap REAL, hold REAL, slide REAL, touch REAL, break REAL,   -- achievement % lost per note type
    total_notes INTEGER, check_dx_score INTEGER, check_note_count INTEGER, check_break_range INTEGER,
    PRIMARY KEY (player_id, play_key),
    FOREIGN KEY (player_id, play_key) REFERENCES plays(player_id, key) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS charts (
    region TEXT NOT NULL, chart_id INTEGER NOT NULL, song_id INTEGER,
    title TEXT, artist TEXT, genre TEXT, chart_type TEXT, difficulty TEXT,
    level TEXT, internal_level REAL, internal_level_source TEXT, version INTEGER, jacket_hash TEXT,
    PRIMARY KEY (region, chart_id)
);
CREATE INDEX IF NOT EXISTS charts_join ON charts (region, jacket_hash, chart_type, difficulty);
CREATE TABLE IF NOT EXISTS records (
    player_id TEXT NOT NULL REFERENCES players(player_id) ON DELETE CASCADE,
    region TEXT NOT NULL, chart_id INTEGER NOT NULL,
    title TEXT, chart_type TEXT, difficulty TEXT, level TEXT, internal_level REAL,
    achievement REAL, combo TEXT, sync TEXT, dx_score INTEGER, dx_score_max INTEGER,
    rating INTEGER, rating_accurate INTEGER, in_best TEXT,
    PRIMARY KEY (player_id, region, chart_id)
);
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
-- maishift aggregate statistics: how players in one rating band scored on each chart (no player data)
CREATE TABLE IF NOT EXISTS chart_stats (
    region TEXT NOT NULL, band_from INTEGER NOT NULL, band_to INTEGER NOT NULL, chart_id INTEGER NOT NULL,
    players INTEGER NOT NULL, suppressed INTEGER NOT NULL, counts TEXT NOT NULL, fetched_at REAL NOT NULL,
    PRIMARY KEY (region, band_from, chart_id)
);
CREATE VIEW IF NOT EXISTS plays_charted AS
SELECT p.*, c.chart_id, c.internal_level, c.internal_level_source, c.version
FROM plays p
LEFT JOIN charts c
  ON c.region = p.region AND c.jacket_hash = p.jacket_hash
 AND c.chart_type = p.chart_type AND c.difficulty = p.difficulty;
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=10, check_same_thread=False, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=10000")
    return con


# Columns added after the first deploy: CREATE TABLE IF NOT EXISTS won't add them to old databases.
ADDED_COLUMNS = {"players": {"relogin_since": "REAL", "access_checked_at": "REAL"}}


def init(path: Path) -> None:
    con = connect(path)
    con.executescript(SCHEMA)
    for table, cols in ADDED_COLUMNS.items():
        have = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        for name, typ in cols.items():
            if name not in have:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {name} {typ}")
    # Players already locked out before relogin_since existed: start their grace period now.
    con.execute("UPDATE players SET relogin_since=? WHERE needs_relogin=1 AND relogin_since IS NULL", (time.time(),))
    con.close()


def region_of_source(source: str | None) -> str:
    return "intl" if source and "maimaidx-eng" in source else "jp"
