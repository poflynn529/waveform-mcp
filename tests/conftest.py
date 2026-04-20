"""Shared fixtures for waveform-mcp tests.

Uses ``FastMCP.call_tool()`` to invoke tools directly (no transport layer),
with ``tests/sample.vcd`` (a time-sliced extract of dump.fst) as test data.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

# Point the DB at a temp file before importing any server code, because
# db.py reads WAVEFORM_MCP_DB at module-import time.
_test_db = tempfile.mktemp(suffix=".duckdb")
os.environ["WAVEFORM_MCP_DB"] = _test_db

from waveform_mcp.server import mcp as server_app  # noqa: E402

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent


@pytest.fixture(scope="session")
def waveform_path() -> str:
    """Absolute path to the sample VCD test file."""
    p = TESTS_DIR / "sample.vcd"
    assert p.exists(), f"Test file not found: {p}"
    return str(p)


@pytest.fixture(scope="session")
def mcp_app() -> object:
    """Return the FastMCP server instance for direct tool calls."""
    return server_app
