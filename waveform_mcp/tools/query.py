"""`query` tool — raw SELECT escape hatch for ad-hoc analysis."""

from __future__ import annotations

import re

from waveform_mcp.db import get_connection, has_waveform
from waveform_mcp.tools.formatting import render_table

_COMMENT_BLOCK = re.compile(r"/\*.*?\*/", re.DOTALL)
_COMMENT_LINE = re.compile(r"--[^\n]*")


def query(sql: str) -> str:
    conn = get_connection()
    if not has_waveform(conn):
        return "error: no waveform loaded. Call load_waveform(path) first."

    stripped = _strip_comments(sql).strip().rstrip(";").strip()
    if not stripped:
        return "error: empty query."

    head = stripped.split(None, 1)[0].lower()
    if head not in {"select", "with"}:
        return (
            "error: only SELECT statements are permitted. "
            "Write access is not allowed via the query tool."
        )

    try:
        cursor = conn.execute(stripped)
    except Exception as exc:  # surface DuckDB errors back to the agent
        return f"error: {exc}"

    headers = [desc[0] for desc in cursor.description] if cursor.description else []
    rows = cursor.fetchall()
    header_line = f"Rows: {len(rows)}"
    return f"{header_line}\n{render_table(headers, rows)}"


def _strip_comments(sql: str) -> str:
    return _COMMENT_LINE.sub("", _COMMENT_BLOCK.sub("", sql))
