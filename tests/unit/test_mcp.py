import asyncio

import pytest

from app import mcp_server


@pytest.fixture(autouse=True)
def bound(store):
    mcp_server.bind(store)


def test_mcp_server_exposes_the_four_lifecycle_tools():
    names = {t.name for t in asyncio.run(mcp_server.mcp.list_tools())}
    assert names == {"agents.list", "checklist.check", "readiness.summary", "promotion.request"}


def test_mcp_readiness_summary_call():
    result = asyncio.run(mcp_server.mcp.call_tool("readiness.summary", {"role": "tracker-assistant", "agent_id": "AGT-001"}))
    assert "eval-results" in str(result)


def test_mcp_assistant_cannot_request_promotion():
    with pytest.raises(Exception, match="may not promote"):
        asyncio.run(mcp_server.mcp.call_tool("promotion.request", {"role": "tracker-assistant", "agent_id": "AGT-001", "decision": "x"}))
