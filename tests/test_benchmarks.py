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

from ingest import ingest


def _fresh_db() -> str:
    """Return a path to a fresh (non-existent) DuckDB file."""
    return tempfile.mktemp(suffix=".duckdb")


def test_bench_load_vcd(benchmark):
    """Benchmark ingestion of dump-small.vcd (33 signals, ~19k events)."""
    vcd = str(REPO_ROOT / "dump-small.vcd")

    def do_ingest():
        db = _fresh_db()
        return ingest(vcd, db_path=db)

    result = benchmark.pedantic(do_ingest, rounds=1, iterations=1, warmup_rounds=0)
    assert result.num_signals == 33
