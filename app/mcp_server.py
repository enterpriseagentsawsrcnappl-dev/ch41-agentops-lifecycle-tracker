"""MCP server exposing the lifecycle tools (Model Context Protocol, official Python SDK / FastMCP).

Run over stdio for an MCP client:  python -m app.mcp_server
Each tool takes `role`, which the host passes after its own check; `authorize` still applies.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from app import tools as lifecycle_tools
from app.agent import TrackingAssistant
from app.config import get_settings
from app.seed import seed
from app.store import Store, build_store

mcp = FastMCP("agentops-lifecycle")
_store: Store | None = None


def bind(store: Store) -> None:
    global _store
    _store = store


def _s() -> Store:
    global _store
    if _store is None:
        store = build_store(get_settings().database_url)
        seed(store)
        bind(store)
    assert _store is not None
    return _store


@mcp.tool(name="agents.list")
def agents_list(role: str) -> list[dict[str, Any]]:
    """Tracker rows for every agent. Requires read."""
    lifecycle_tools.authorize(role, "read")
    return lifecycle_tools.tracker_rows(_s())


@mcp.tool(name="checklist.check")
def checklist_check(role: str, agent_id: str) -> list[dict[str, Any]] | None:
    """Checklist status for an agent's current stage. Requires checklist."""
    return lifecycle_tools.checklist_status(_s(), role, agent_id)


@mcp.tool(name="readiness.summary")
def readiness_summary(role: str, agent_id: str) -> dict[str, Any] | None:
    """Readiness summary that cites every checklist item. Requires summary."""
    report = TrackingAssistant(_s()).readiness(role, agent_id)
    return None if report is None else {"text": report.text, "open_items": report.open_items}


@mcp.tool(name="promotion.request")
def promotion_request(role: str, agent_id: str, decision: str) -> dict[str, Any]:
    """Promote an agent. Requires promote (platform lead). The assistant has no such permission."""
    agent = lifecycle_tools.promote(_s(), role, agent_id, decision)
    return agent or {}


if __name__ == "__main__":
    mcp.run()
