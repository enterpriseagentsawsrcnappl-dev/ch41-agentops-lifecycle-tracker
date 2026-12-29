"""Lifecycle tools: register agents, attach checklist evidence, check it, promote, and keep history.

Rules enforced in code, not by the model:
- stages move one step at a time: design -> build -> release -> operate -> retire;
- promotion from a stage is blocked while any checklist item for that stage has no evidence;
- only a platform-lead can promote, and every stage change records the actor and the decision;
- the tracker assistant can read, check and summarise, but cannot promote.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.store import Store

STAGES = ["design", "build", "release", "operate", "retire"]
CHECKLISTS: dict[str, list[str]] = {
    "design": ["risk-assessment", "data-sources"],
    "build": ["eval-results", "unit-tests"],
    "release": ["security-review", "rollback-plan", "platform-approval-record"],
    "operate": ["monitoring-dashboard", "oncall-owner"],
    "retire": ["data-deletion-confirmed"],
}
ROLE_ACTIONS = {
    "agent-owner": {"register", "attach_evidence", "read"},
    "platform-lead": {"register", "attach_evidence", "read", "promote", "summary", "history", "checklist"},
    "tracker-assistant": {"read", "summary", "checklist"},
    "auditor": {"read", "history", "checklist"},
}


class PromotionBlocked(Exception):
    def __init__(self, open_items: list[str]) -> None:
        super().__init__("open checklist items")
        self.open_items = open_items


def authorize(role: str | None, action: str) -> None:
    """Deny by default: unknown roles and actions not granted to the role raise PermissionError."""
    if not role or action not in ROLE_ACTIONS.get(role, set()):
        raise PermissionError(f"role {role!r} may not {action}")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def register_agent(store: Store, role: str, name: str, owner: str) -> dict[str, Any]:
    authorize(role, "register")
    agent = store.put("agent", {"name": name, "owner": owner, "stage": "design"})
    store.put("transition", {"id": f"{agent['id']}-0", "agent_id": agent["id"], "from": None, "to": "design",
                             "actor": role, "at": _now(), "decision": "registered"})
    return agent


def attach_evidence(store: Store, role: str, agent_id: str, item_key: str, uri: str) -> dict[str, Any] | None:
    authorize(role, "attach_evidence")
    if store.get("agent", agent_id) is None:
        return None
    if item_key not in {i for items in CHECKLISTS.values() for i in items}:
        raise ValueError(f"unknown checklist item {item_key}")
    return store.put("evidence", {"id": f"{agent_id}|{item_key}", "agent_id": agent_id, "item_key": item_key,
                                  "uri": uri, "attached_by": role})


def checklist_status(store: Store, role: str, agent_id: str, stage: str | None = None) -> list[dict[str, Any]] | None:
    authorize(role, "checklist")
    agent = store.get("agent", agent_id)
    if agent is None:
        return None
    stage = stage or agent["stage"]
    evidence = {e["item_key"]: e["uri"] for e in store.list("evidence") if e["agent_id"] == agent_id}
    return [{"item": item, "status": "evidenced" if item in evidence else "open", "evidence_uri": evidence.get(item)}
            for item in CHECKLISTS.get(stage, [])]


def open_items(store: Store, agent_id: str, stage: str) -> list[str]:
    return [row["item"] for row in (checklist_status(store, "platform-lead", agent_id, stage) or []) if row["status"] == "open"]


def promote(store: Store, role: str, agent_id: str, decision: str) -> dict[str, Any] | None:
    """Move an agent to the next stage. Raises PromotionBlocked while the current stage has open items."""
    authorize(role, "promote")
    agent = store.get("agent", agent_id)
    if agent is None:
        return None
    current = agent["stage"]
    if current == "retire":
        raise ValueError("retired agents cannot be promoted")
    blocked = open_items(store, agent_id, current)
    if blocked:
        raise PromotionBlocked(blocked)
    nxt = STAGES[STAGES.index(current) + 1]
    agent["stage"] = nxt
    store.put("agent", agent)
    store.put("transition", {"id": f"{agent_id}-{len(history(store, 'auditor', agent_id))}", "agent_id": agent_id,
                             "from": current, "to": nxt, "actor": role, "at": _now(), "decision": decision})
    return agent


def history(store: Store, role: str, agent_id: str) -> list[dict[str, Any]]:
    authorize(role, "history")
    return sorted([t for t in store.list("transition") if t["agent_id"] == agent_id], key=lambda t: t["at"])


def tracker_rows(store: Store) -> list[dict[str, Any]]:
    """Every agent with its stage and the count of open items for that stage. Built from one read of each kind."""
    evidence = store.list("evidence")
    rows = []
    for agent in sorted(store.list("agent"), key=lambda a: a["id"]):
        have = {e["item_key"] for e in evidence if e["agent_id"] == agent["id"]}
        required = CHECKLISTS.get(agent["stage"], [])
        rows.append({"id": agent["id"], "name": agent["name"], "owner": agent["owner"], "stage": agent["stage"],
                     "open_items": len([i for i in required if i not in have])})
    return rows
