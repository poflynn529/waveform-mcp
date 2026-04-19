"""Functional tests for all 5 MCP tools against the real dump.fst file."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio(loop_scope="session")


async def test_list_tools(loaded_session):
    result = await loaded_session.list_tools()
    names = {t.name for t in result.tools}
    assert names == {
        "load_waveform",
        "list_signals",
        "get_transitions",
        "get_snapshot",
        "query",
    }


async def test_list_signals(loaded_session):
    result = await loaded_session.call_tool("list_signals", {})
    text = result.content[0].text
    assert "$rootio.clk_i" in text
    assert "$rootio.m_tdata_i" in text


async def test_list_signals_glob(loaded_session):
    result = await loaded_session.call_tool(
        "list_signals", {"pattern": "*tvalid*"}
    )
    text = result.content[0].text
    assert "tvalid" in text
    # Should not contain signals without 'tvalid'
    assert "clk_i" not in text


async def test_get_transitions(loaded_session):
    result = await loaded_session.call_tool(
        "get_transitions",
        {"signals": ["$rootio.rst_i"], "t_start": 0, "t_end": 100000},
    )
    text = result.content[0].text
    # rst_i should have some transitions in this window
    assert "$rootio.rst_i" in text
    assert "time" in text  # table header


async def test_get_snapshot(loaded_session):
    # Snapshot at a time after reset should return values for all requested signals
    result = await loaded_session.call_tool(
        "get_snapshot",
        {"signals": ["$rootio.clk_i", "$rootio.rst_i"], "time": 100000},
    )
    text = result.content[0].text
    assert "$rootio.clk_i" in text
    assert "$rootio.rst_i" in text
    assert "last_transition_time" in text


async def test_query_select(loaded_session):
    result = await loaded_session.call_tool(
        "query", {"sql": "SELECT COUNT(*) AS n FROM signals"}
    )
    text = result.content[0].text
    assert "33" in text  # dump.fst has 33 signals


async def test_query_rejected(loaded_session):
    result = await loaded_session.call_tool(
        "query", {"sql": "DROP TABLE signals"}
    )
    text = result.content[0].text
    assert "error" in text.lower()
    assert "SELECT" in text or "select" in text.lower()
