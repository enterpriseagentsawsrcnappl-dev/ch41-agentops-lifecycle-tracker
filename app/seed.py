"""Demo data: four synthetic internal agents at different lifecycle stages. No real personnel data."""

from __future__ import annotations

from app.store import Store

AGENTS = [
    {"id": "AGT-001", "name": "support-triage-bot", "owner": "team-support", "stage": "build"},
    {"id": "AGT-002", "name": "claims-intake-bot", "owner": "team-claims", "stage": "release"},
    {"id": "AGT-003", "name": "order-status-bot", "owner": "team-orders", "stage": "operate"},
    {"id": "AGT-004", "name": "legacy-quote-bot", "owner": "team-sales", "stage": "retire"},
]

EVIDENCE = [
    ("AGT-001", "risk-assessment", "s3://synthetic-evidence/AGT-001/risk.pdf"),
    ("AGT-001", "data-sources", "s3://synthetic-evidence/AGT-001/sources.md"),
    ("AGT-001", "eval-results", "s3://synthetic-evidence/AGT-001/evals.json"),
    ("AGT-001", "unit-tests", "s3://synthetic-evidence/AGT-001/junit.xml"),
    ("AGT-002", "security-review", "s3://synthetic-evidence/AGT-002/security.pdf"),
    ("AGT-002", "rollback-plan", "s3://synthetic-evidence/AGT-002/rollback.md"),
    # AGT-002 has no platform-approval-record: promotion to operate is blocked.
    ("AGT-003", "monitoring-dashboard", "s3://synthetic-evidence/AGT-003/dashboard.json"),
    ("AGT-003", "oncall-owner", "s3://synthetic-evidence/AGT-003/oncall.md"),
    ("AGT-004", "data-deletion-confirmed", "s3://synthetic-evidence/AGT-004/deletion.json"),
]


def seed(store: Store) -> None:
    if store.list("agent"):
        return
    for agent in AGENTS:
        store.put("agent", agent)
        store.put("transition", {"id": f"{agent['id']}-0", "agent_id": agent["id"], "from": None, "to": "design",
                                 "actor": "seed", "at": "2026-01-01T00:00:00+00:00", "decision": "registered"})
    for agent_id, key, uri in EVIDENCE:
        store.put("evidence", {"id": f"{agent_id}|{key}", "agent_id": agent_id, "item_key": key, "uri": uri, "attached_by": "seed"})
