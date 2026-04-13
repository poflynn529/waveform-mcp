"""`load_waveform` tool — ingest a VCD/FST file into DuckDB."""

from __future__ import annotations

from ingest import ingest


def load_waveform(path: str) -> str:
    result = ingest(path)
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
