"""Read exact issued forecasts and authenticated settled outcomes, without fitting.

These injectable components do not select an active bundle, approve a candidate,
create authority, sign anything, or change the frozen rc14 implementation. A
configured application supplies its already-authenticated stores and separately
pins the metric definition. Synthetic rehearsal does not grant operational trust.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType

from strathmark.v3.application.factory import FactoryError
from strathmark.v3.application.factory_monitoring import (
    MonitoringExecutionBoundary,
    MonitoringPolicy,
    SettledEvidenceFact,
)
from strathmark.v3.contracts.canonical import canonical_bytes, canonical_digest
from strathmark.v3.contracts.commands import InlinePayload
from strathmark.v3.contracts.events import EventKind
from strathmark.v3.contracts.forecasts import AssessorForecast, AssessorKind, ForecastState
from strathmark.v3.contracts.identifiers import deterministic_identifier
from strathmark.v3.contracts.receipts import ReceiptSectionKind
from strathmark.v3.contracts.statuses import ResultStatus
from strathmark.v3.domain.credibility import compute_predictive_metrics
from strathmark.v3.domain.evidence import LiveResultSubmission
from strathmark.v3.infrastructure.sqlite.connection import open_v3_connection
from strathmark.v3.infrastructure.sqlite.event_store import SQLiteEventStore
from strathmark.v3.infrastructure.sqlite.projections import SQLiteFieldProjectionStore


class AuthenticatedReceiptBundleAuthority:
    """Adapt the actual field receipt store, including exact event-backed verification."""

    def __init__(self, store: SQLiteFieldProjectionStore) -> None:
        if not isinstance(store, SQLiteFieldProjectionStore):
            raise FactoryError("receipt authority requires an authenticated field projection store")
        self.store = store

    def bundle_digest(self, receipt_id: str) -> str:
        receipt = self.store.verified_receipt(receipt_id)
        bundles = tuple(item.digest for item in receipt.bundles if item.role == "runtime")
        if len(bundles) != 1:
            raise FactoryError("receipt lacks one verified runtime bundle authority")
        return bundles[0]


@dataclass(frozen=True, slots=True)
class SettledMetricDefinition:
    policy: MonitoringPolicy
    assessor: AssessorKind
    normalization_ms: int
    digest: str

    def __post_init__(self) -> None:
        if not isinstance(self.policy, MonitoringPolicy):
            raise FactoryError("metric definition requires a typed monitoring policy")
        if self.assessor not in (AssessorKind.FORMULA, AssessorKind.ML):
            raise FactoryError("local metric definition supports Formula or ML only")
        if type(self.normalization_ms) is not int or self.normalization_ms <= 0:
            raise FactoryError("metric normalization must be a fixed positive millisecond scale")
        supported = {
            f"{self.assessor.value}_{name}"
            for name in (
                "normalized_crps",
                "mae_ms",
                "completion_count",
                "excluded_count",
            )
        }
        if not {gate.name for gate in self.policy.gates} <= supported:
            raise FactoryError("metric policy contains an unsupported metric name")
        if canonical_digest(self.body()) != self.digest:
            raise FactoryError("metric definition digest differs")

    @classmethod
    def create(cls, *, policy, assessor, normalization_ms):
        body = cls._body(policy, assessor, normalization_ms)
        return cls(policy, assessor, normalization_ms, canonical_digest(body))

    @staticmethod
    def _body(policy, assessor, normalization_ms):
        return {
            "schema_version": "strathmark-local-settled-metric-definition-v1",
            "monitoring_policy": policy.body(),
            "assessor": assessor.value,
            "normalization_ms": normalization_ms,
            "forecast_scope": "original_issued_assessor_distribution",
            "target_scope": "exact_settlement_revision_eligible_raw_completion",
            "aggregation": "unweighted_mean_over_eligible_completions",
            "correction_policy": "one_settlement_per_field_per_window",
            "unscorable_policy": "refuse_empty_or_missing_committed_forecast",
            "metric_implementation": "strathmark.v3.domain.credibility.compute_predictive_metrics",
        }

    def body(self):
        return self._body(self.policy, self.assessor, self.normalization_ms)


@dataclass(frozen=True, slots=True)
class SettledMetricReport:
    _body: bytes

    @property
    def definition_digest(self) -> str:
        return json.loads(self._body)["definition_digest"]

    @property
    def metrics(self) -> Mapping[str, float]:
        return MappingProxyType(
            {key: float(value) for key, value in json.loads(self._body)["metrics"].items()}
        )

    @property
    def digest(self) -> str:
        return canonical_digest(json.loads(self._body))

    def canonical_bytes(self) -> bytes:
        return canonical_bytes({**json.loads(self._body), "report_digest": self.digest})


class LocalSettledMetricEvaluator:
    """Configured local metrics, authenticated against the original event history.

    The metric definition (including fixed normalization and gate thresholds) must be
    independently pinned before observing a monitoring window. This is not a fitted
    normalizer, a new forecast, an Accuracy Preview audit, or a pooled-field score.
    """

    execution_boundary = MonitoringExecutionBoundary.CONFIGURED_LOCAL_ONLY

    def __init__(self, *, receipt_authority, events, definition, expected_definition_digest):
        if not isinstance(receipt_authority, AuthenticatedReceiptBundleAuthority):
            raise FactoryError("metrics require the authenticated receipt adapter")
        if not isinstance(events, SQLiteEventStore):
            raise FactoryError("metrics require the authenticated event store")
        if events.database_path != receipt_authority.store.database_path:
            raise FactoryError("metric receipt and event database differs")
        if (
            not isinstance(definition, SettledMetricDefinition)
            or definition.digest != expected_definition_digest
        ):
            raise FactoryError("independently pinned metric definition differs")
        self.receipt_authority = receipt_authority
        self.events = events
        self.definition = definition

    def evaluate(self, facts: tuple[SettledEvidenceFact, ...]) -> Mapping[str, float]:
        return self.derive(facts).metrics

    def derive(self, facts: tuple[SettledEvidenceFact, ...]) -> SettledMetricReport:
        if (
            not isinstance(facts, tuple)
            or not 1 <= len(facts) <= 32
            or any(not isinstance(fact, SettledEvidenceFact) for fact in facts)
        ):
            raise FactoryError("metric facts must contain 1..32 typed immutable settlements")
        sequences = tuple(fact.source_global_sequence for fact in facts)
        if (
            sequences != tuple(sorted(set(sequences)))
            or len({fact.bundle_digest for fact in facts}) != 1
        ):
            raise FactoryError("metric facts must be ordered, unique, and use one runtime bundle")
        seen_fields = set()
        scores = []
        excluded = 0
        bindings = []
        for fact in facts:
            # event_at verifies the authenticated canonical event chain, not just
            # the caller's fact digest or a mutable numeric projection.
            event = self.events.event_at(fact.source_global_sequence)
            if (
                event.kind is not EventKind.LIVE_RACE_SETTLED
                or str(event.aggregate_id) != fact.settlement_id
                or event.event_digest != fact.source_event_digest
                or event.command.payload.digest != fact.settlement_payload_digest
            ):
                raise FactoryError("settlement fact differs from authenticated source event")
            payload = self._inline(event.command.payload)
            settlement = payload.get("settlement", payload)
            if settlement.get("receipt_id") != fact.receipt_id:
                raise FactoryError("settlement receipt differs from fact")
            if self.receipt_authority.bundle_digest(fact.receipt_id) != fact.bundle_digest:
                raise FactoryError("settlement runtime bundle differs from issued receipt")
            receipt = self.receipt_authority.store.verified_receipt(fact.receipt_id)
            field = (str(receipt.field_id), receipt.upstream_field_revision)
            if field in seen_fields:
                raise FactoryError(
                    "multiple settlements for the same field would double-count corrections"
                )
            seen_fields.add(field)
            if (settlement.get("field_id"), settlement.get("field_revision")) != field:
                raise FactoryError("settlement field differs from original receipt")
            results = settlement.get("results")
            if not isinstance(results, list) or sorted(
                item["competitor_id"] for item in results
            ) != sorted(map(str, receipt.ordered_competitor_ids)):
                raise FactoryError("settlement roster differs from original receipt")
            expected_id = deterministic_identifier(
                "settlement",
                {key: value for key, value in settlement.items() if key != "schema_version"},
            )
            if str(expected_id) != fact.settlement_id:
                raise FactoryError("settlement content identity differs")
            forecasts = self._forecasts(receipt)
            issued_marks = {str(item.competitor_id): item.mark for item in receipt.marks}
            for result in results:
                source_event, record = self._result_record(result, fact.source_global_sequence)
                submission = LiveResultSubmission.from_dict(record["submission"])
                if (
                    record.get("claimed_receipt_id") != fact.receipt_id
                    or record.get("field_revision") != field[1]
                    or str(submission.field_id) != field[0]
                    or str(submission.competitor_id) != result["competitor_id"]
                    or submission.result.revision != result["revision"]
                    or submission.context != receipt.target_context
                    or submission.issued_mark != issued_marks[result["competitor_id"]]
                ):
                    raise FactoryError("exact result revision differs from settled issued field")
                eligible = submission.result.status is ResultStatus.COMPLETION
                if record.get("candidate_numeric_eligible") is not eligible:
                    raise FactoryError(
                        "settled completion eligibility differs from authenticated status"
                    )
                binding = {
                    "settlement_event_digest": event.event_digest,
                    "receipt_digest": receipt.content_digest,
                    "result_event_digest": source_event.event_digest,
                    "result_revision": submission.result.revision,
                    "numeric_eligible": eligible,
                }
                if not eligible:
                    excluded += 1
                else:
                    forecast = forecasts[result["competitor_id"]]
                    if (
                        forecast.state is not ForecastState.COMMITTED
                        or forecast.distribution is None
                    ):
                        raise FactoryError(
                            "settled completion lacks a committed original assessor forecast"
                        )
                    scores.append(
                        compute_predictive_metrics(
                            forecast.distribution,
                            actual_time_ms=submission.result.raw_time_ms,
                            robust_context_scale_ms=self.definition.normalization_ms,
                        )
                    )
                    binding["forecast_commit_digest"] = forecast.commit_digest
                bindings.append(binding)
        if not scores:
            raise FactoryError("settlement window contains no eligible completion")
        prefix = self.definition.assessor.value
        all_metrics = {
            f"{prefix}_normalized_crps": sum(Decimal(item.normalized_crps) for item in scores)
            / len(scores),
            f"{prefix}_mae_ms": Decimal(sum(item.median_absolute_error_ms for item in scores))
            / len(scores),
            f"{prefix}_completion_count": Decimal(len(scores)),
            f"{prefix}_excluded_count": Decimal(excluded),
        }
        return SettledMetricReport(
            canonical_bytes(
                {
                    "schema_version": "strathmark-local-settled-metric-report-v1",
                    "definition_digest": self.definition.digest,
                    "policy_digest": self.definition.policy.policy_digest,
                    "bundle_digest": facts[0].bundle_digest,
                    "facts": [fact.body() for fact in facts],
                    "bindings": bindings,
                    "completion_count": len(scores),
                    "excluded_count": excluded,
                    "metrics": {
                        gate.name: str(all_metrics[gate.name])
                        for gate in self.definition.policy.gates
                    },
                    "production_qualification": False,
                    "authority_granted": False,
                }
            )
        )

    @staticmethod
    def _inline(payload):
        if not isinstance(payload, InlinePayload):
            raise FactoryError("authenticated metric source requires a resolved inline payload")
        value = payload.to_value()
        if not isinstance(value, dict):
            raise FactoryError("authenticated metric source payload must be an object")
        return value

    def _forecasts(self, receipt):
        sections = tuple(
            section
            for section in receipt.sections
            if section.kind is ReceiptSectionKind.COMPONENT_OUTPUTS
        )
        if len(sections) != 1:
            raise FactoryError("issued receipt lacks one original component section")
        body = self._inline(sections[0].payload)
        if body.get("schema_version") != "strathmark-v3-receipt-components-v1":
            raise FactoryError("original component section schema differs")
        result = {}
        for row in body["competitors"]:
            matches = tuple(
                AssessorForecast.from_dict(item)
                for item in row["components"]
                if item["assessor"] == self.definition.assessor.value
            )
            if (
                len(matches) != 1
                or row["competitor_id"] in result
                or matches[0].evidence_digest != row["packet_digest"]
            ):
                raise FactoryError("original assessor forecast identity differs")
            result[row["competitor_id"]] = matches[0]
        if set(result) != set(map(str, receipt.ordered_competitor_ids)):
            raise FactoryError("original assessor roster differs")
        return result

    def _result_record(self, result, before_sequence):
        # Live result revisions and their result-aggregate versions are both
        # consecutive from one. Cross-check the signed payload as well as the
        # index, and never substitute a newer correction's target value.
        with open_v3_connection(self.events.database_path, read_only=True) as connection:
            rows = connection.execute(
                "SELECT global_sequence FROM v3_events WHERE aggregate_id=? AND aggregate_version=? "
                "AND global_sequence<? AND event_kind IN (?,?)",
                (
                    result["result_key"],
                    result["revision"],
                    before_sequence,
                    EventKind.RESULT_RECORDED.value,
                    EventKind.RESULT_SUPERSEDED.value,
                ),
            ).fetchall()
        if len(rows) != 1:
            raise FactoryError("settled result lacks one exact authenticated revision")
        event = self.events.event_at(int(rows[0][0]))
        if (
            str(event.aggregate_id) != result["result_key"]
            or event.aggregate_version != result["revision"]
        ):
            raise FactoryError("result event identity differs from settlement")
        body = self._inline(event.command.payload)
        records = body.get("result_submissions", [body.get("result", body)])
        matches = tuple(
            record for record in records if record.get("result_key") == result["result_key"]
        )
        if len(matches) != 1 or matches[0].get("schema_version") != "strathmark-v3-live-result-v1":
            raise FactoryError("result event lacks exact live result payload")
        return event, matches[0]
