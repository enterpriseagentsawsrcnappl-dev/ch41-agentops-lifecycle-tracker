import pytest
from fastapi.testclient import TestClient

from app import main
from app.seed import seed
from app.store import MemoryStore

OWNER = {"X-Role": "agent-owner"}
LEAD = {"X-Role": "platform-lead"}
ASSIST = {"X-Role": "tracker-assistant"}


@pytest.fixture
def client():
    store = MemoryStore()
    seed(store)
    main._state["store"] = store
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health/live").json() == {"status": "ok"}


def test_missing_role_is_unauthenticated(client):
    r = client.get("/v1/agents")
    assert r.status_code == 401 and r.json()["code"] == "unauthenticated"


def test_tracker_lists_agents(client):
    rows = client.get("/v1/agents", headers=ASSIST).json()
    assert len(rows) == 4 and {"stage", "open_items"} <= set(rows[0])


def test_promotion_blocked_returns_409_with_open_items(client):
    r = client.post("/v1/agents/AGT-002/promotions", json={"decision": "try now"}, headers=LEAD)
    assert r.status_code == 409 and r.json()["code"] == "promotion_blocked"
    assert "platform-approval-record" in r.json()["message"]


def test_assistant_cannot_promote(client):
    assert client.post("/v1/agents/AGT-001/promotions", json={"decision": "x"}, headers=ASSIST).status_code == 403


def test_evidence_then_promotion_succeeds(client):
    client.post("/v1/agents/AGT-002/evidence", json={"item_key": "platform-approval-record",
                                                     "uri": "s3://synthetic-evidence/AGT-002/approval.md"}, headers=OWNER)
    r = client.post("/v1/agents/AGT-002/promotions", json={"decision": "Approved"}, headers=LEAD)
    assert r.status_code == 200 and r.json()["stage"] == "operate"


def test_unknown_evidence_item_is_422(client):
    r = client.post("/v1/agents/AGT-001/evidence", json={"item_key": "nope-item", "uri": "s3://x"}, headers=OWNER)
    assert r.status_code == 422


def test_register_agent_starts_in_design(client):
    r = client.post("/v1/agents", json={"name": "new-helper-bot", "owner": "team-new"}, headers=OWNER)
    assert r.status_code == 201 and r.json()["stage"] == "design"


def test_checklist_and_summary_and_history(client):
    assert client.get("/v1/agents/AGT-002/checklist", headers=ASSIST).json()[2]["status"] == "open"
    summary = client.get("/v1/agents/AGT-002/readiness-summary", headers=ASSIST).json()
    assert "rollback-plan" in summary["text"]
    assert client.get("/v1/agents/AGT-001/history", headers=ASSIST).status_code == 403


def test_not_found_for_unknown_agent(client):
    assert client.get("/v1/agents/AGT-404/checklist", headers=ASSIST).status_code == 404


def test_openapi_documents_routes(client):
    spec = client.get("/openapi.json").json()
    for path in ("/v1/agents", "/v1/agents/{agent_id}/promotions", "/v1/agents/{agent_id}/readiness-summary"):
        assert "summary" in next(iter(spec["paths"][path].values()))
