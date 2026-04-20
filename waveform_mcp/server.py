"""MCP server entry point for the waveform-mcp project.

Exposes tools over stdio using the `mcp` Python SDK's FastMCP façade. The
server description contains agent-facing guidance about how waveform data is
structured so an LLM can reason about signals effectively.
"""

from __future__ import annotations

import time

from mcp.server.fastmcp import Context, FastMCP

from waveform_mcp.loader import ingest
from waveform_mcp.tools.query import query as _query
from waveform_mcp.tools.signals import list_signals as _list_signals
from waveform_mcp.tools.snapshot import get_snapshot as _get_snapshot
from waveform_mcp.tools.transitions import get_transitions as _get_transitions

_SERVER_INSTRUCTIONS = """\
You have access to a digital simulation waveform database.
Waveforms record how hardware signals change over simulation time.

Key concepts:
- Signals only have entries when their value changes (sparse/event-driven).
- Use get_transitions() to explore what happened and when — prefer this for causal reasoning.
- Use get_snapshot() to find the state of signals at a specific moment in time.
- Use list_signals() with glob patterns to discover signal names before querying.
- Timestamps are integer simulation ticks. Ask the user for timescale if absolute time matters.
- Vector signal values are hex-encoded strings (e.g. "0a3f" = 16-bit value).
- '1' means logic high, '0' logic low, 'x' unknown, 'z' high-impedance.

Database schema (DuckDB, ASOF JOIN supported):
- signals(signal_id, full_path, short_name, scope, width, var_type)
- waveform(time, signal_id, value) — indexed on (signal_id, time)
"""


mcp = FastMCP("waveform-mcp", instructions=_SERVER_INSTRUCTIONS)


@mcp.tool()
async def load_waveform(path: str, ctx: Context) -> str:
    """Ingest a VCD or FST file into the waveform database.

    Replaces any previously loaded waveform. Runs synchronously.

    Args:
        path: Absolute path to the .vcd or .fst file.

    Returns:
        Summary — number of signals and events ingested, timescale if available.
    """
    await ctx.info(f"Loading waveform: {path}")
    t0 = time.perf_counter()
    result = ingest(path)
    elapsed = time.perf_counter() - t0
    await ctx.info(f"Loaded {result.num_signals} signals, {result.num_events} events in {elapsed:.1f}s")

    parts = [
        f"Loaded {result.file_format} waveform: {result.path}",
        f"signals: {result.num_signals}",
        f"events:  {result.num_events}",
    ]
    if result.t_min is not None and result.t_max is not None:
        parts.append(f"time range: {result.t_min} .. {result.t_max} ticks")
    if result.timescale:
        parts.append(f"timescale: {result.timescale}")
    return "\n".join(parts)


@mcp.tool()
def list_signals(pattern: str | None = None, limit: int = 200) -> str:
    """List signals in the loaded waveform, optionally filtered by a glob pattern.

    Args:
        pattern: Optional GLOB pattern matched against full_path
            (e.g. ``tb.dut.alu.*`` or ``*valid*``). If omitted, returns all signals.
        limit: Maximum number of results (default 200).

    Returns:
        Markdown table of signal_id, full_path, width, var_type.
    """
    return _list_signals(pattern=pattern, limit=limit)


@mcp.tool()
def get_transitions(
    signals: list[str],
    t_start: int | None = None,
    t_end: int | None = None,
) -> str:
    """Return all value-change events for one or more signals within a time window.

    This is the primary tool for causal / sequential reasoning. Every row
    represents something that actually happened — there are no repeated
    unchanged values.

    Args:
        signals: Signal full paths or GLOB patterns.
        t_start: Start of time window (inclusive). Defaults to 0.
        t_end: End of time window (inclusive). Defaults to end of simulation.

    Returns:
        Markdown table of (time, signal, value) ordered by (time, signal).
    """
    return _get_transitions(signals, t_start=t_start, t_end=t_end)


@mcp.tool()
def get_snapshot(signals: list[str], time: int) -> str:
    """Return the value of every requested signal at a single point in time.

    Uses last-value-before-or-at semantics (like placing a cursor in a
    waveform viewer). Signals with no event at or before ``time`` are
    reported as uninitialised.

    Args:
        signals: Signal full paths or GLOB patterns.
        time: The simulation timestamp to snapshot.

    Returns:
        Markdown table of (signal, last_transition_time, value).
    """
    return _get_snapshot(signals, time)


@mcp.tool()
def query(sql: str) -> str:
    """Execute a raw SELECT against the waveform database.

    Prefer the named tools (list_signals, get_transitions, get_snapshot) for
    most tasks and fall back to this only for complex or ad-hoc analysis.
    Only SELECT / WITH statements are permitted — writes are rejected.

    Schema:
    - signals(signal_id, full_path, short_name, scope, width, var_type)
    - waveform(time, signal_id, value) — indexed on (signal_id, time)
    - DuckDB SQL dialect; ASOF JOIN is supported.

    Args:
        sql: A SELECT statement.

    Returns:
        Query results as a markdown table with row count.
    """
    return _query(sql)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
