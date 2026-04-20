"""`get_transitions` tool — event-log view for causal/sequential reasoning."""

from __future__ import annotations

from collections.abc import Sequence

import duckdb

from waveform_mcp.db import get_connection, has_waveform
from waveform_mcp.tools.formatting import render_table


def get_transitions(
    signals: Sequence[str],
    t_start: int | None = None,
    t_end: int | None = None,
) -> str:
    conn = get_connection()
    if not has_waveform(conn):
        return "error: no waveform loaded. Call load_waveform(path) first."
    if not signals:
        return "error: signals parameter is required (full paths or glob patterns)."

    resolved = _resolve_signal_patterns(conn, signals)
    if not resolved:
        return f"error: no signals matched patterns: {list(signals)}"

    t_start_val = 0 if t_start is None else int(t_start)
    t_end_val = _simulation_end(conn) if t_end is None else int(t_end)

    placeholders = ", ".join("?" for _ in resolved)
    sql = (
        "SELECT w.time, s.full_path AS signal, w.value "
        "FROM waveform w JOIN signals s USING (signal_id) "
        f"WHERE s.full_path IN ({placeholders}) AND w.time BETWEEN ? AND ? "
        "ORDER BY w.time, s.full_path"
    )
    params: list[object] = [*resolved, t_start_val, t_end_val]
    rows = conn.execute(sql, params).fetchall()

    header = (
        f"Transitions for {len(resolved)} signal(s), t=[{t_start_val}, {t_end_val}]:"
    )
    table = render_table(["time", "signal", "value"], rows)
    return f"{header}\n{table}"


def _resolve_signal_patterns(
    conn: duckdb.DuckDBPyConnection, patterns: Sequence[str]
) -> list[str]:
    resolved: list[str] = []
    seen: set[str] = set()
    for pat in patterns:
        if any(ch in pat for ch in "*?[]"):
            rows = conn.execute(
                "SELECT full_path FROM signals WHERE full_path GLOB ? ORDER BY full_path",
                [pat],
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT full_path FROM signals WHERE full_path = ?",
                [pat],
            ).fetchall()
        for (fp,) in rows:
            if fp not in seen:
                seen.add(fp)
                resolved.append(fp)
    return resolved


def _simulation_end(conn: duckdb.DuckDBPyConnection) -> int:
    row = conn.execute("SELECT COALESCE(MAX(time), 0) FROM waveform").fetchone()
    return int(row[0]) if row else 0
