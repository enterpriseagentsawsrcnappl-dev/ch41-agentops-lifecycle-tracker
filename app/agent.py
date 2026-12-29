"""Tracking assistant: reads stage evidence, checks the checklist, drafts the readiness summary.

Plain loop (no LangGraph). The assistant has no promote permission at all: it can only read and summarise,
so it cannot move an agent to production.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.llm import draft_readiness
from app.store import Store
from app.tools import authorize, checklist_status


@dataclass
class ReadinessReport:
    text: str
    open_items: list[str]
    trace: list[str] = field(default_factory=list)


class TrackingAssistant:
    def __init__(self, store: Store) -> None:
        self._store = store

    def readiness(self, role: str, agent_id: str) -> ReadinessReport | None:
        authorize(role, "summary")
        trace = ["agent_lookup"]
        agent = self._store.get("agent", agent_id)
        if agent is None:
            return None
        rows = checklist_status(self._store, role, agent_id) or []
        trace.append(f"checklist:{len(rows)}")
        text = draft_readiness(agent["name"], agent["stage"], rows)
        missing = [r["item"] for r in rows if r["status"] == "open"]
        for item in [r["item"] for r in rows]:
            if item not in text:  # every checklist item must be cited in the summary
                raise AssertionError(f"summary omits {item}")
        trace.append("summary:drafted")
        return ReadinessReport(text=text, open_items=missing, trace=trace)
