"""`get_snapshot` tool — last-value-before-or-at semantics via ASOF JOIN."""

from __future__ import annotations

from collections.abc import Sequence

from waveform_mcp.db import get_connection, has_waveform
from waveform_mcp.tools.formatting import render_table
from waveform_mcp.tools.transitions import _resolve_signal_patterns


def get_snapshot(signals: Sequence[str], time: int) -> str:
    conn = get_connection()
    if not has_waveform(conn):
        return "error: no waveform loaded. Call load_waveform(path) first."
    if not signals:
        return "error: signals parameter is required (full paths or glob patterns)."
    if int(time) < 0:
        return "error: time must be non-negative (simulation ticks are UBIGINT)."

    resolved = _resolve_signal_patterns(conn, signals)
    if not resolved:
        return f"error: no signals matched patterns: {list(signals)}"

    t = int(time)
    placeholders = ", ".join("?" for _ in resolved)
    # DuckDB ASOF JOIN requires the inequality to reference columns from both
    # sides, so we carry the cursor time as a column on the left side.
    sql = f"""
        WITH targets AS (
            SELECT signal_id, full_path, CAST(? AS UBIGINT) AS cursor_time
            FROM signals
            WHERE full_path IN ({placeholders})
        )
        SELECT t.full_path AS signal, w.time AS last_transition_time, w.value
        FROM targets t
        ASOF JOIN waveform w
          ON w.signal_id = t.signal_id AND t.cursor_time >= w.time
        ORDER BY t.full_path
    """
    rows = conn.execute(sql, [t, *resolved]).fetchall()

    present = {r[0] for r in rows}
    missing = [s for s in resolved if s not in present]

    body = render_table(["signal", "last_transition_time", "value"], rows)
    header = f"Snapshot at time {t}:"
    if missing:
        miss_note = (
            "\n\n_Uninitialized (no event at or before this time): "
            + ", ".join(missing)
            + "_"
        )
        return f"{header}\n{body}{miss_note}"
    return f"{header}\n{body}"
