import pytest

from app.agent import TrackingAssistant
from app.tools import authorize


def test_readiness_summary_cites_every_checklist_item(store):
    report = TrackingAssistant(store).readiness("tracker-assistant", "AGT-002")
    for item in ("security-review", "rollback-plan", "platform-approval-record"):
        assert item in report.text
    assert report.open_items == ["platform-approval-record"]


def test_assistant_cannot_promote(store):
    with pytest.raises(PermissionError):
        authorize("tracker-assistant", "promote")


def test_summary_for_unknown_agent_is_none(store):
    assert TrackingAssistant(store).readiness("tracker-assistant", "AGT-404") is None


def test_summary_is_refused_for_roles_without_summary_permission(store):
    with pytest.raises(PermissionError):
        TrackingAssistant(store).readiness("auditor", "AGT-001")
