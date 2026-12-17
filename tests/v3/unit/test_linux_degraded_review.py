"""Synthetic approval-policy evidence; not council or model qualification."""

from copy import deepcopy

import pytest

from strathmark.v3.linux_lifecycle import LinuxCompetitionRuntime
from strathmark.v3.linux_lifecycle_store import LinuxLifecycleError

NOW = "2026-12-17T12:00:00.000Z"


def review_case(classification):
    runtime = object.__new__(LinuxCompetitionRuntime)
    root = {
        "selection": {"scope_id": "tournament:synthetic"},
        "decisions": {},
        "fields": {
            "field:synthetic": {
                "receipt": {
                    "receipt_id": "receipt:synthetic",
                    "receipt_digest": "a" * 64,
                    "upstream_field_revision": 1,
                    "competitor_ids": ["competitor:synthetic"],
                    "numeric": {"classification": classification},
                },
                "decision": None,
                "issue": None,
            }
        },
    }
    page = runtime._page(root, offset=0, limit=100)
    row = page["rows"][0]
    payload = {
        "schema_version": "strathmark-v3-approval-decision-request-v1",
        "tournament_id": "tournament:synthetic",
        "snapshot_id": page["snapshot_id"],
        "action": "individual_accept",
        "selected": [
            {
                "field_id": row["field_id"],
                "receipt_id": row["receipt_id"],
                "receipt_digest": row["receipt_content_digest"],
                "receipt_revision": row["receipt_revision"],
                "upstream_field_revision": row["upstream_field_revision"],
                "row_digest": row["row_digest"],
                "call_order": row["call_order"],
            }
        ],
        "excluded": [],
        "actor_metadata": {
            "asserted_actor_id": "synthetic-judge",
            "trust_model": "local_os_user",
        },
        "reason_code": "synthetic_council_unavailable_review",
        "superseded_receipt_id": None,
        "decided_at_utc": NOW,
        "deadline_ms": 10000,
    }
    return runtime, root, row, payload


@pytest.mark.parametrize("classification", ["green", "amber", "red"])
def test_council_absence_never_allows_ordinary_approval(classification):
    runtime, root, row, payload = review_case(classification)
    assert row["ordinary_batch_eligible"] is False
    assert "llm_council_unavailable" in row["causal_rule_codes"]
    assert row["lane"] == ("red" if classification == "red" else "degraded")
    before = deepcopy(root)
    payload["action"] = "ordinary_batch_accept"
    with pytest.raises(LinuxLifecycleError, match="explicit degraded or individual review"):
        runtime._approve(root, payload, NOW)
    assert root == before


@pytest.mark.parametrize("classification", ["green", "amber", "red"])
@pytest.mark.parametrize("action", ["degraded_batch_accept", "individual_accept"])
def test_explicit_review_matrix_never_issues_marks(classification, action):
    runtime, root, row, payload = review_case(classification)
    payload["action"] = action
    assert row["degraded_batch_eligible"] is (classification != "red")
    if classification == "red" and action == "degraded_batch_accept":
        before = deepcopy(root)
        with pytest.raises(LinuxLifecycleError, match="red disagreement"):
            runtime._approve(root, payload, NOW)
        assert root == before
    else:
        result = runtime._approve(root, payload, NOW)
        assert result["issued"] is False
        assert result["approved_receipt_ids"] == ["receipt:synthetic"]
        assert root["fields"]["field:synthetic"]["issue"] is None
        assert root["decisions"][result["decision_id"]] == payload


@pytest.mark.parametrize("action", ["exclude", "defer"])
def test_individual_nonacceptance_has_no_approved_receipts(action):
    runtime, root, _row, payload = review_case("red")
    payload["action"] = action
    result = runtime._approve(root, payload, NOW)
    assert result["approved_receipt_ids"] == []
    assert result["issued"] is False
    assert root["fields"]["field:synthetic"]["issue"] is None
