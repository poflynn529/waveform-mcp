"""DuckDB connection management and schema for the waveform store."""

from __future__ import annotations

import os
import threading
from pathlib import Path

import duckdb

_DEFAULT_DB_PATH = os.environ.get("WAVEFORM_MCP_DB", "waveform.duckdb")

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS signals (
    signal_id  INTEGER PRIMARY KEY,
    full_path  VARCHAR NOT NULL UNIQUE,
    short_name VARCHAR NOT NULL,
    scope      VARCHAR,
    width      INTEGER NOT NULL,
    var_type   VARCHAR
);

CREATE TABLE IF NOT EXISTS waveform (
    time      UBIGINT NOT NULL,
    signal_id INTEGER NOT NULL,
    value     VARCHAR NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_waveform_signal_time
    ON waveform (signal_id, time);

CREATE TABLE IF NOT EXISTS meta (
    key   VARCHAR PRIMARY KEY,
    value VARCHAR
);
"""

_lock = threading.Lock()
_conn: duckdb.DuckDBPyConnection | None = None
_current_path: str | None = None


def db_path() -> str:
    return _current_path or _DEFAULT_DB_PATH


def get_connection(path: str | None = None) -> duckdb.DuckDBPyConnection:
    """Return a process-wide DuckDB connection, creating tables on first use."""
    global _conn, _current_path
    with _lock:
        target = path or _current_path or _DEFAULT_DB_PATH
        if _conn is None or target != _current_path:
            if _conn is not None:
                _conn.close()
            Path(target).parent.mkdir(parents=True, exist_ok=True) if Path(target).parent.as_posix() not in ("", ".") else None
            _conn = duckdb.connect(target)
            _conn.execute(_SCHEMA_SQL)
            _current_path = target
        return _conn


def reset_tables(conn: duckdb.DuckDBPyConnection) -> None:
    """Clear all rows before ingesting a new waveform (one waveform per session)."""
    conn.execute("DELETE FROM waveform")
    conn.execute("DELETE FROM signals")
    conn.execute("DELETE FROM meta")


def has_waveform(conn: duckdb.DuckDBPyConnection) -> bool:
    row = conn.execute("SELECT COUNT(*) FROM signals").fetchone()
    return bool(row and row[0] > 0)


def get_meta(conn: duckdb.DuckDBPyConnection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", [key]).fetchone()
    return row[0] if row else None


def set_meta(conn: duckdb.DuckDBPyConnection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        [key, value],
    )
