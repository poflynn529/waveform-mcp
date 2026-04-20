"""Benchmark tests for waveform-mcp.

pytest-benchmark doesn't natively support async, so we benchmark the
sync ``ingest()`` function directly — this is where all the real work
happens (pywellen parsing + DuckDB inserts). The MCP protocol layer
adds negligible overhead on top.

Run with:
    uv run python3 -m pytest tests/test_benchmarks.py -v --benchmark-enable
    uv run python3 -m pytest tests/test_benchmarks.py --benchmark-save=baseline
"""

from __future__ import annotations

import tempfile

from tests.conftest import REPO_ROOT

from waveform_mcp.loader import ingest


def _fresh_db() -> str:
    """Return a path to a fresh (non-existent) DuckDB file."""
    return tempfile.mktemp(suffix=".duckdb")


def test_bench_load_fst(benchmark):
    """Benchmark ingestion of dump.fst (33 signals, ~3.1M events)."""
    fst = str(REPO_ROOT / "dump.fst")

    def do_ingest():
        db = _fresh_db()
        return ingest(fst, db_path=db)

    result = benchmark.pedantic(do_ingest, rounds=5, iterations=1, warmup_rounds=0)
    assert result.num_signals == 33
