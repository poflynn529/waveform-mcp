"""`list_signals` tool — list signals in the loaded waveform."""

from __future__ import annotations

from waveform_mcp.db import get_connection, has_waveform
from waveform_mcp.tools.formatting import render_table


def list_signals(pattern: str | None = None, limit: int = 200) -> str:
    conn = get_connection()
    if not has_waveform(conn):
        return "error: no waveform loaded. Call load_waveform(path) first."

    if pattern:
        rows = conn.execute(
            "SELECT signal_id, full_path, width, var_type FROM signals "
            "WHERE full_path GLOB ? ORDER BY full_path LIMIT ?",
            [pattern, limit],
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT signal_id, full_path, width, var_type FROM signals "
            "ORDER BY full_path LIMIT ?",
            [limit],
        ).fetchall()

    return render_table(["signal_id", "full_path", "width", "var_type"], rows)
