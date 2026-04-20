"""Functional tests for all 5 MCP tools against tests/sample.vcd.

Uses FastMCP.call_tool() to invoke tools directly — no transport layer,
no anyio teardown issues.
"""

from __future__ import annotations

import asyncio

import pytest

from waveform_mcp.loader import ingest, IngestResult


@pytest.fixture(scope="session")
def _loaded(waveform_path) -> IngestResult:
    """Ingest the waveform once for the whole test session."""
    return ingest(waveform_path)


def test_load_waveform(_loaded):
    assert _loaded.num_signals == 33
    assert _loaded.num_events > 0
    assert _loaded.file_format == "VCD"
    assert _loaded.timescale == "1ps"
    assert _loaded.t_min == 0
    assert _loaded.t_max is not None and _loaded.t_max > 0


def _call(mcp_app, name, args=None):
    """Sync helper to call a tool and return the text content."""
    result = asyncio.new_event_loop().run_until_complete(
        mcp_app.call_tool(name, args or {})
    )
    # FastMCP.call_tool returns a list of content blocks
    if isinstance(result, list):
        return "".join(getattr(block, "text", str(block)) for block in result)
    return str(result)


def test_list_tools(mcp_app):
    tools = asyncio.new_event_loop().run_until_complete(mcp_app.list_tools())
    names = {t.name for t in tools}
    assert names == {
        "load_waveform",
        "list_signals",
        "get_transitions",
        "get_snapshot",
        "query",
    }


def test_list_signals(mcp_app, _loaded):
    text = _call(mcp_app, "list_signals")
    assert "$rootio.clk_i" in text
    assert "$rootio.m_tdata_i" in text


def test_list_signals_glob(mcp_app, _loaded):
    text = _call(mcp_app, "list_signals", {"pattern": "*tvalid*"})
    assert "tvalid" in text
    assert "clk_i" not in text


def test_get_transitions(mcp_app, _loaded):
    text = _call(
        mcp_app,
        "get_transitions",
        {"signals": ["$rootio.rst_i"], "t_start": 0, "t_end": 100000},
    )
    assert "$rootio.rst_i" in text
    assert "time" in text


def test_get_snapshot(mcp_app, _loaded):
    text = _call(
        mcp_app,
        "get_snapshot",
        {"signals": ["$rootio.clk_i", "$rootio.rst_i"], "time": 100000},
    )
    assert "$rootio.clk_i" in text
    assert "$rootio.rst_i" in text
    assert "last_transition_time" in text


def test_query_select(mcp_app, _loaded):
    text = _call(mcp_app, "query", {"sql": "SELECT COUNT(*) AS n FROM signals"})
    assert "33" in text


def test_query_rejected(mcp_app, _loaded):
    text = _call(mcp_app, "query", {"sql": "DROP TABLE signals"})
    assert "error" in text.lower()
