"""Database layer — aiosqlite connection and schema management."""

import logging
from pathlib import Path

import aiosqlite

logger = logging.getLogger(__name__)

DB_FILENAME = "openvelo.db"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS rides (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at REAL NOT NULL,
    duration_sec INTEGER NOT NULL DEFAULT 0,
    tss REAL NOT NULL DEFAULT 0.0,
    avg_power INTEGER NOT NULL DEFAULT 0,
    norm_power INTEGER NOT NULL DEFAULT 0,
    avg_hr INTEGER NOT NULL DEFAULT 0,
    max_hr INTEGER NOT NULL DEFAULT 0,
    avg_cadence INTEGER NOT NULL DEFAULT 0,
    distance_km REAL NOT NULL DEFAULT 0.0,
    workout_name TEXT NOT NULL DEFAULT '',
    device_ids TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS ride_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ride_id INTEGER NOT NULL,
    timestamp REAL NOT NULL,
    elapsed_sec INTEGER NOT NULL,
    power INTEGER NOT NULL DEFAULT 0,
    heart_rate INTEGER NOT NULL DEFAULT 0,
    cadence INTEGER NOT NULL DEFAULT 0,
    speed_kmh REAL NOT NULL DEFAULT 0.0,
    grade_pct REAL NOT NULL DEFAULT 0.0,
    target_power INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (ride_id) REFERENCES rides(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_samples_ride_id ON ride_samples(ride_id);
"""


async def get_db(data_dir: str | Path) -> aiosqlite.Connection:
    """Open (or create) the database and ensure schema exists.

    Returns an aiosqlite Connection. Caller should close it.
    """
    db_path = Path(data_dir).expanduser() / DB_FILENAME
    db_path.parent.mkdir(parents=True, exist_ok=True)

    db = await aiosqlite.connect(str(db_path))
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    await db.executescript(SCHEMA_SQL)
    await db.commit()

    logger.info(f"Database opened: {db_path}")
    return db


async def close_db(db: aiosqlite.Connection) -> None:
    """Close the database connection."""
    await db.close()
