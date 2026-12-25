"""
Offline buffer (§9, §5.8-5.10). If the network / broker / backend is
unreachable, readings are stored here instead of lost, and re-sent once
connectivity returns. Backed by a local SQLite file (stdlib -- zero extra
dependencies) so the buffer survives a gateway restart too.
"""
import json
import sqlite3
import logging
from pathlib import Path
from typing import List, Tuple

from iot_gateway import config

logger = logging.getLogger("solardna.buffer")


def _connect() -> sqlite3.Connection:
    Path(config.BUFFER_DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.BUFFER_DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pending_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            payload TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    return conn


def enqueue(reading: dict) -> None:
    conn = _connect()
    try:
        conn.execute("INSERT INTO pending_readings (payload) VALUES (?)", (json.dumps(reading),))
        conn.commit()
        logger.info("Buffered 1 reading locally (network/backend unavailable).")
    finally:
        conn.close()


def pending_count() -> int:
    conn = _connect()
    try:
        return conn.execute("SELECT COUNT(*) FROM pending_readings").fetchone()[0]
    finally:
        conn.close()


def fetch_batch(limit: int = 50) -> List[Tuple[int, dict]]:
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT id, payload FROM pending_readings ORDER BY id ASC LIMIT ?", (limit,)
        ).fetchall()
        return [(row[0], json.loads(row[1])) for row in rows]
    finally:
        conn.close()


def mark_sent(record_id: int) -> None:
    conn = _connect()
    try:
        conn.execute("DELETE FROM pending_readings WHERE id = ?", (record_id,))
        conn.commit()
    finally:
        conn.close()
