import pytest

from app.tools import (CHECKLISTS, STAGES, PromotionBlocked, attach_evidence, authorize, checklist_status, history,
                       promote, register_agent, tracker_rows)


def test_promotion_is_blocked_when_evidence_is_missing(store):
    with pytest.raises(PromotionBlocked) as exc:
        promote(store, "platform-lead", "AGT-002", "try")
    assert exc.value.open_items == ["platform-approval-record"]
    assert store.get("agent", "AGT-002")["stage"] == "release"


def test_promotion_succeeds_after_evidence_is_attached(store):
    attach_evidence(store, "platform-lead", "AGT-002", "platform-approval-record", "s3://synthetic-evidence/AGT-002/approval.md")
    agent = promote(store, "platform-lead", "AGT-002", "Approved after release review")
    assert agent["stage"] == "operate"


def test_stages_move_one_step_only_and_retired_agents_stay_retired(store):
    assert [s for s in STAGES] == ["design", "build", "release", "operate", "retire"]
    with pytest.raises(ValueError):
        promote(store, "platform-lead", "AGT-004", "try")


def test_history_shows_every_stage_change_with_actor(store):
    attach_evidence(store, "platform-lead", "AGT-001", "risk-assessment", "s3://x/risk.pdf")
    promote(store, "platform-lead", "AGT-001", "Design sign-off")
    rows = history(store, "auditor", "AGT-001")
    moves = [r for r in rows if r["from"] is not None]
    assert moves and moves[-1]["actor"] == "platform-lead" and moves[-1]["decision"] == "Design sign-off"


def test_checklist_marks_items_open_or_evidenced(store):
    rows = {r["item"]: r["status"] for r in checklist_status(store, "auditor", "AGT-002")}
    assert rows == {"security-review": "evidenced", "rollback-plan": "evidenced", "platform-approval-record": "open"}


def test_tracker_lists_all_agents_with_open_counts(store):
    rows = {r["id"]: r for r in tracker_rows(store)}
    assert set(rows) == {"AGT-001", "AGT-002", "AGT-003", "AGT-004"}
    assert rows["AGT-002"]["open_items"] == 1 and rows["AGT-001"]["open_items"] == 0


def test_tracker_shows_many_agents_quickly(store):
    import time

    for i in range(200):
        register_agent(store, "agent-owner", f"bulk-bot-{i:03d}", "team-load")
    started = time.monotonic()
    rows = tracker_rows(store)
    assert len(rows) >= 204 and time.monotonic() - started < 2.0


def test_register_then_evidence_for_unknown_agent_returns_none(store):
    assert attach_evidence(store, "agent-owner", "AGT-404", "unit-tests", "s3://x") is None


def test_unknown_checklist_item_is_rejected(store):
    with pytest.raises(ValueError):
        attach_evidence(store, "agent-owner", "AGT-001", "made-up-item", "s3://x")


def test_only_platform_lead_can_promote_and_assistant_cannot():
    authorize("platform-lead", "promote")
    with pytest.raises(PermissionError):
        authorize("tracker-assistant", "promote")
    with pytest.raises(PermissionError):
        authorize("agent-owner", "promote")


def test_every_checklist_item_is_defined_once():
    items = [i for v in CHECKLISTS.values() for i in v]
    assert len(items) == len(set(items))
