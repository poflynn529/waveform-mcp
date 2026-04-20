"""Load a VCD or FST file into DuckDB using pywellen.

pywellen is a Python binding to the Rust-based `wellen` waveform library, which
supports VCD, FST, and GHW formats through a single API. We iterate the
hierarchy once to populate the `signals` table, then stream value changes per
signal into the `waveform` table in batches.
"""

from __future__ import annotations

import csv
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import duckdb
import pywellen

from waveform_mcp.db import get_connection, reset_tables, set_meta


@dataclass
class IngestResult:
    path: str
    file_format: str
    num_signals: int
    num_events: int
    timescale: str | None
    t_min: int | None
    t_max: int | None


def ingest(path: str, db_path: str | None = None) -> IngestResult:
    src = Path(path)
    if not src.exists():
        raise FileNotFoundError(f"waveform file not found: {path}")

    conn = get_connection(db_path)
    reset_tables(conn)

    wf = pywellen.Waveform(str(src), multi_threaded=True, remove_scopes_with_empty_name=False)
    hier = wf.hierarchy

    timescale = hier.timescale()
    timescale_str = str(timescale) if timescale is not None else None
    file_format = hier.file_format()

    signals_by_path = _collect_signals(hier)
    _insert_signals(conn, signals_by_path.values())

    num_events, t_min, t_max = _insert_events(conn, wf, signals_by_path)

    set_meta(conn, "file", str(src))
    set_meta(conn, "file_format", file_format)
    if timescale_str:
        set_meta(conn, "timescale", timescale_str)
    if t_min is not None:
        set_meta(conn, "t_min", str(t_min))
    if t_max is not None:
        set_meta(conn, "t_max", str(t_max))

    return IngestResult(
        path=str(src),
        file_format=file_format,
        num_signals=len(signals_by_path),
        num_events=num_events,
        timescale=timescale_str,
        t_min=t_min,
        t_max=t_max,
    )


@dataclass
class _SignalRow:
    signal_id: int
    full_path: str
    short_name: str
    scope: str | None
    width: int
    var_type: str
    var: pywellen.Var  # kept so we can fetch events afterwards


def _collect_signals(hier: pywellen.Hierarchy) -> dict[str, _SignalRow]:
    """Walk all variables and assign a signal_id per unique full_path."""
    out: dict[str, _SignalRow] = {}
    next_id = 0
    for var in hier.all_vars():
        full_path = var.full_name(hier)
        if full_path in out:
            continue  # same signal exposed under multiple names — keep first
        short_name = var.name(hier)
        scope = full_path.rsplit(".", 1)[0] if "." in full_path else None
        width = var.bitwidth() or 1
        var_type = var.var_type()
        out[full_path] = _SignalRow(
            signal_id=next_id,
            full_path=full_path,
            short_name=short_name,
            scope=scope,
            width=width,
            var_type=var_type,
            var=var,
        )
        next_id += 1
    return out


def _insert_signals(conn: duckdb.DuckDBPyConnection, rows: Iterable[_SignalRow]) -> None:
    conn.executemany(
        "INSERT INTO signals (signal_id, full_path, short_name, scope, width, var_type) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [(r.signal_id, r.full_path, r.short_name, r.scope, r.width, r.var_type) for r in rows],
    )


def _insert_events(
    conn: duckdb.DuckDBPyConnection,
    wf: pywellen.Waveform,
    signals: dict[str, _SignalRow],
) -> tuple[int, int | None, int | None]:
    """Stream all value-change events into the waveform table via CSV COPY.

    We write events to a temporary CSV and let DuckDB's native CSV parser
    bulk-load them. This avoids the per-row Python→C overhead of executemany
    (~367x faster in benchmarks).
    """
    num_events = 0
    t_min: int | None = None
    t_max: int | None = None

    fd, csv_path = tempfile.mkstemp(suffix=".csv")
    try:
        with os.fdopen(fd, "w", newline="") as f:
            writer = csv.writer(f)
            for row in signals.values():
                signal = wf.get_signal(row.var)
                width = row.width
                for time, raw_value in signal.all_changes():
                    value = _format_value(raw_value, width)
                    writer.writerow([time, row.signal_id, value])
                    num_events += 1
                    if t_min is None or time < t_min:
                        t_min = time
                    if t_max is None or time > t_max:
                        t_max = time

        conn.execute(f"COPY waveform FROM '{csv_path}' (FORMAT CSV)")
    finally:
        os.unlink(csv_path)

    return num_events, t_min, t_max


def _format_value(raw: int | str, width: int) -> str:
    """Normalise pywellen's `int | str` value into the spec's string encoding.

    - Scalars (width == 1): return one of `'0'`, `'1'`, `'x'`, `'z'`.
    - Vectors: return a lowercase hex string padded to ceil(width / 4) nibbles,
      unless the value contains x/z bits, in which case return the raw 4-state
      string as-is (lowercased).
    """
    if isinstance(raw, int):
        if width == 1:
            return "1" if raw else "0"
        nibbles = (width + 3) // 4
        return f"{raw:0{nibbles}x}"

    s = raw.lower()
    if width == 1:
        return s
    # pywellen returns vectors as binary strings of width length when any bit
    # is x/z. If the string is pure binary, compress to hex; otherwise keep
    # it verbatim so the agent can see which bits are unknown.
    if all(c in "01" for c in s):
        try:
            nibbles = (width + 3) // 4
            return f"{int(s, 2):0{nibbles}x}"
        except ValueError:
            return s
    return s
