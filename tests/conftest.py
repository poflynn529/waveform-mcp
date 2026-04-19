"""Shared fixtures for waveform-mcp tests.

Uses the MCP SDK's in-memory transport to stand up a full client ↔ server
pair without stdio or HTTP, and ``dump-small.vcd`` (a time-sliced extract of
dump.fst) as test data.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio
from mcp.shared.memory import create_connected_server_and_client_session

# Point the DB at a temp file before importing any server code, because
# db.py reads WAVEFORM_MCP_DB at module-import time.
_test_db = tempfile.mktemp(suffix=".duckdb")
os.environ["WAVEFORM_MCP_DB"] = _test_db

from server import mcp as server_app  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def waveform_path() -> str:
    """Absolute path to the small VCD test file."""
    p = REPO_ROOT / "dump-small.vcd"
    assert p.exists(), f"Test file not found: {p}"
    return str(p)


@pytest_asyncio.fixture(scope="session")
async def loaded_session(waveform_path: str):
    """An MCP ClientSession connected to the server with dump-small.vcd already loaded."""
    async with create_connected_server_and_client_session(
        server_app, raise_exceptions=True
    ) as session:
        result = await session.call_tool("load_waveform", {"path": waveform_path})
        assert not result.isError, f"load_waveform failed: {result}"
        yield session
