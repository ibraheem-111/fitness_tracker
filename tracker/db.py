import sqlite3
from pathlib import Path

from flask import current_app, g


SCHEMA = """
CREATE TABLE IF NOT EXISTS zone_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    source_label TEXT NOT NULL,
    thresholds_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type TEXT NOT NULL,
    source_name TEXT NOT NULL,
    checksum TEXT NOT NULL UNIQUE,
    imported_at TEXT NOT NULL,
    activity_type TEXT NOT NULL,
    start_time TEXT NOT NULL,
    elapsed_time_sec REAL NOT NULL,
    moving_time_sec REAL NOT NULL,
    distance_m REAL NOT NULL,
    avg_pace_sec_per_km REAL,
    moving_pace_sec_per_km REAL,
    total_ascent_m REAL,
    total_descent_m REAL,
    cadence_spm REAL,
    heart_rate_bpm REAL,
    heart_rate_available INTEGER NOT NULL,
    pace_zone_profile_id INTEGER NOT NULL,
    metrics_json TEXT NOT NULL,
    splits_json TEXT NOT NULL,
    zone_results_json TEXT NOT NULL,
    FOREIGN KEY (pace_zone_profile_id) REFERENCES zone_profiles(id)
);
"""


def get_db():
    if "db" not in g:
        db_path = Path(current_app.config["DATABASE"])
        db_path.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(db_path)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    db_path = Path(app.config["DATABASE"])
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()

