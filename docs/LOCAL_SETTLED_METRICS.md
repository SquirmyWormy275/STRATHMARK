# Local settled-evidence metric evaluator

This source-checkout component supplies the missing local metric evaluator for the V3 factory monitoring protocol. It derives Formula or ML metrics from authenticated, issued forecasts and exact result revisions included in an authenticated settlement. It does not train a model, refit a normalizer, change the installed forecast runtime, grant signing authority, or establish production eligibility. The evaluator, tests, and evidence stay outside the STRATHMARK rc14 package and implementation digest.

## Evidence path

`SQLiteSettledEvidenceSource` supplies settlement events from the V3 event ledger. `AuthenticatedReceiptBundleAuthority` verifies the original issued receipt using the field-projection store. `LocalSettledMetricEvaluator` re-checks each settlement event, its deterministic identity, receipt, issued roster, exact result event and result revision, then scores the selected assessor's original committed distribution against eligible raw completion time. Within one metric window each field appears once. A later correction is a separate settlement window; do not sum the two window means as if they were disjoint cases. DNF/DQ/DNS or other ineligible outcomes are counted as excluded. A window with no eligible completion fails closed instead of receiving a zero-error score.

Before any monitoring window is examined, pin the complete metric definition and its digest, including policy gates, assessor, fixed normalization scale, aggregation and correction rules. Supply both the authenticated receipt authority and event store from the same database. The report is reproducible and content-addressed. It is not signed and does not approve or promote a candidate.

## Reproduce the synthetic rehearsal

From a clean STRATHMARK checkout with its Python 3.13 test environment:

```bash
export STRATHMARK_TEST_DB=1
export STRATHMARK_DB_PATH="$PWD/.tmp/settled-metrics-v2.sqlite3"
export STRATHMARK_V3_DB_PATH="$PWD/.tmp/settled-metrics-v3.sqlite3"
python -m pytest tests/v3/system/test_local_settled_metrics.py -q \
  --basetemp .tmp/settled-metrics-pytest -p no:cacheprovider -p no:randomly
```

The tests issue signed synthetic fields, record synthetic results, settle them, and verify Formula/ML scoring, exact-revision corrections, definition pinning, ineligible outcomes, modified facts, and changes to mutable result projections. Synthetic signatures demonstrate the software path only. They are not operational keys, real race evidence, a release qualification, or a production-monitoring authorization.
