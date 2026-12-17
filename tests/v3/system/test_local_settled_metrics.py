"""Real signed issuance/settlement, with synthetic forecasts and results only."""

from dataclasses import replace
from pathlib import Path

import pytest

from scripts.factory_components.settled_metrics import (
    AuthenticatedReceiptBundleAuthority,
    LocalSettledMetricEvaluator,
    SettledMetricDefinition,
)
from strathmark.v3.application.factory import FactoryError
from strathmark.v3.application.factory_monitoring import (
    MonitoringPolicy,
    SQLiteSettledEvidenceSource,
)
from strathmark.v3.application.issuance import IssuanceService
from strathmark.v3.application.settlement import SettlementCommand, SettlementService
from strathmark.v3.contracts.forecasts import AssessorKind
from strathmark.v3.contracts.identifiers import IdempotencyKey, StableIdentifier
from strathmark.v3.contracts.statuses import OfficialResult, ResultStatus
from strathmark.v3.factory.evaluator import EvaluationGate
from strathmark.v3.infrastructure.integrity import CriticalIssueCoordinator, CriticalJournal
from strathmark.v3.infrastructure.sqlite.connection import open_v3_connection
from tests.v3.integration.test_issue_acknowledgment import _approved_command
from tests.v3.integration.test_live_settlement import _submissions


def _settled(tmp_path: Path, *, status=ResultStatus.COMPLETION):
    store, issue, lifecycle = _approved_command(tmp_path / "evidence.sqlite3")
    IssuanceService(
        store,
        coordinator=CriticalIssueCoordinator.for_rehearsal(
            CriticalJournal(
                tmp_path / "journal", signer=store._signer, trust_store=store._trust_store
            )
        ),
    ).acknowledge(issue)
    selection = issue.selections[0]
    submissions = _submissions(issue, selection, store.verified_receipt(selection.receipt_id))
    if status is not ResultStatus.COMPLETION:
        submissions = tuple(
            replace(
                item,
                completion_clock_ms=None,
                placing=None,
                gap_ms=None,
                result=OfficialResult(status, None, None, 1, None),
            )
            for item in submissions
        )
    command = SettlementCommand.create(
        field_id=selection.field_id,
        field_revision=selection.upstream_field_revision,
        receipt_id=selection.receipt_id,
        command_id="command:metrics-settle",
        actor_id="actor:judge",
        occurred_at="2026-08-25T18:00:04.000Z",
        monotonic_elapsed_ms=70,
    )
    SettlementService(lifecycle).record_and_settle(command, submissions)
    return store, lifecycle, selection, submissions


def _components(store, *, assessor=AssessorKind.FORMULA, normalization_ms=10_000):
    policy = MonitoringPolicy.create(
        gates=(
            EvaluationGate(f"{assessor.value}_normalized_crps", "lte", 1.0),
            EvaluationGate(f"{assessor.value}_mae_ms", "lte", 10_000),
            EvaluationGate(f"{assessor.value}_completion_count", "gte", 1),
        )
    )
    definition = SettledMetricDefinition.create(
        policy=policy,
        assessor=assessor,
        normalization_ms=normalization_ms,
    )
    authority = AuthenticatedReceiptBundleAuthority(store)
    evaluator = LocalSettledMetricEvaluator(
        receipt_authority=authority,
        events=store._events,
        definition=definition,
        expected_definition_digest=definition.digest,
    )
    source = SQLiteSettledEvidenceSource(
        store.database_path,
        receipt_authority=authority,
        policy=policy,
        metric_evaluator=evaluator,
    )
    return source, evaluator, definition


@pytest.mark.parametrize(
    "assessor,expected_mae", [(AssessorKind.FORMULA, 4_500), (AssessorKind.ML, 4_500)]
)
def test_real_issued_settlement_produces_exact_local_metrics(tmp_path, assessor, expected_mae):
    store, _, _, _ = _settled(tmp_path)
    source, evaluator, definition = _components(store, assessor=assessor)
    windows = source.load_after(0, limit=10)
    assert len(windows) == 1
    report = evaluator.derive(windows[0].facts)
    assert report.metrics[f"{assessor.value}_mae_ms"] == expected_mae
    assert report.metrics[f"{assessor.value}_completion_count"] == 2
    assert 0 < report.metrics[f"{assessor.value}_normalized_crps"] < 1
    assert report.definition_digest == definition.digest
    assert evaluator.evaluate(windows[0].facts) == windows[0].metrics
    assert report == evaluator.derive(windows[0].facts)
    (tmp_path / "settled-metrics.json").write_bytes(report.canonical_bytes())


def test_correction_uses_exact_revision_and_original_receipt(tmp_path):
    store, lifecycle, selection, submissions = _settled(tmp_path)
    source, evaluator, _ = _components(store)
    original = source.load_after(0, limit=1)[0]
    before = evaluator.derive(original.facts)
    corrected = replace(
        submissions[0],
        completion_clock_ms=50_000,
        result=OfficialResult(ResultStatus.COMPLETION, 50_000, None, 2, 1),
    )
    lifecycle.record_live_result(
        corrected,
        field_revision=selection.upstream_field_revision,
        claimed_receipt_id=StableIdentifier(selection.receipt_id),
        command_id=IdempotencyKey("command:metrics-correction"),
        actor_id=StableIdentifier("actor:judge"),
        occurred_at_utc="2026-08-25T18:00:05.000Z",
        monotonic_elapsed_ms=80,
    )
    correction = source.load_after(original.through_global_sequence, limit=10)[0]
    after = evaluator.derive(correction.facts)
    assert evaluator.derive(original.facts) == before
    assert after.metrics["formula_mae_ms"] == 9_000
    assert after.digest != before.digest
    assert correction.facts[0].receipt_id == original.facts[0].receipt_id
    with pytest.raises(FactoryError, match="same field"):
        evaluator.derive(original.facts + correction.facts)


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_event_digest", "f" * 64),
        ("settlement_payload_digest", "f" * 64),
        ("bundle_digest", "f" * 64),
        ("settlement_id", "settlement:wrong"),
        ("receipt_id", "receipt:wrong"),
    ],
)
def test_caller_fact_drift_is_rejected(tmp_path, field, value):
    store, _, _, _ = _settled(tmp_path)
    source, evaluator, _ = _components(store)
    fact = source.load_after(0, limit=1)[0].facts[0]
    with pytest.raises((FactoryError, KeyError), match="differs|wrong"):
        evaluator.derive((replace(fact, **{field: value}),))


def test_metric_definition_requires_independent_pin(tmp_path):
    store, _, _, _ = _settled(tmp_path)
    _, evaluator, definition = _components(store)
    with pytest.raises(FactoryError, match="definition"):
        LocalSettledMetricEvaluator(
            receipt_authority=evaluator.receipt_authority,
            events=store._events,
            definition=definition,
            expected_definition_digest="f" * 64,
        )


def test_unscorable_settlement_does_not_become_a_zero_error(tmp_path):
    store, _, _, _ = _settled(tmp_path, status=ResultStatus.DNF)
    source, _, _ = _components(store)
    with pytest.raises(FactoryError, match="metric evaluation failed closed"):
        source.load_after(0, limit=1)


def test_mutated_result_projection_cannot_change_metric(tmp_path):
    store, _, _, _ = _settled(tmp_path)
    source, evaluator, _ = _components(store)
    facts = source.load_after(0, limit=1)[0].facts
    before = evaluator.derive(facts)
    with open_v3_connection(store.database_path) as connection:
        connection.execute("UPDATE v3_result_revisions SET observation_json='{}'")
    # Only the authenticated source event's exact revision contributes a value.
    assert evaluator.derive(facts) == before


def test_no_receipt_store_duck_typing():
    with pytest.raises(FactoryError, match="field projection"):
        AuthenticatedReceiptBundleAuthority(object())
