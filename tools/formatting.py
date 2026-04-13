"""Shared helpers for rendering tool output as compact markdown tables."""

from __future__ import annotations

from collections.abc import Sequence

TRUNCATION_THRESHOLD = 500


def render_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
    *,
    truncate_at: int = TRUNCATION_THRESHOLD,
) -> str:
    total = len(rows)
    truncated = total > truncate_at
    visible = rows[:truncate_at] if truncated else rows

    if not visible:
        return "| " + " | ".join(headers) + " |\n| " + " | ".join("---" for _ in headers) + " |\n_(no rows)_"

    body_rows = [[_cell(c) for c in r] for r in visible]
    widths = [len(h) for h in headers]
    for row in body_rows:
        for i, cell in enumerate(row):
            if len(cell) > widths[i]:
                widths[i] = len(cell)

    def fmt(row: Sequence[str]) -> str:
        return "| " + " | ".join(c.ljust(widths[i]) for i, c in enumerate(row)) + " |"

    lines = [
        fmt(list(headers)),
        "| " + " | ".join("-" * w for w in widths) + " |",
    ]
    lines.extend(fmt(r) for r in body_rows)

    if truncated:
        lines.append(
            f"\n[Truncated: {total} total rows. Refine your query or add a time window to reduce results.]"
        )
    return "\n".join(lines)


def _cell(value: object) -> str:
    if value is None:
        return ""
    return str(value)
