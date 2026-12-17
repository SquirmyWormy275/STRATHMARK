# Linux V3 council-unavailable review evidence

The Linux competition profile deliberately operates with Formula and trained ML
while the LLM council is unavailable. This package closes the executable review
policy evidence gap for that disclosed mode. It does not supply or promote a
council, qualify Windows CNG, or improve the Accuracy Preview's historical 2.81%
result against its 5% target.

The producer implementation remains STRATHMARK **3.0.0rc14**, source digest
`81d474f831438a63064d1e3562fedfff76642225fdc67bcbbbf8f2c7bd9ca445`.
There are no production Python, model, dependency-pin, journal, frozen V7 contract
or V2 receipt changes. Existing installations retain their original runtime.

## Review policy

| Formula/ML disagreement class | Ordinary batch | Explicit degraded batch | Individual review |
| --- | --- | --- | --- |
| Green | Refused | Allowed | Allowed |
| Amber | Refused | Allowed | Allowed |
| Red (five or more marks) | Refused | Refused | Required |

Every row includes `llm_council_unavailable`. Accepting a row records a decision
bound to its snapshot, receipt, digest, revision and row identity; it returns
`issued: false`. Exclude/defer returns no approved receipt. Issue remains a
separate exact-receipt command. The full producer remains the authority for these
rules even if a client sends an ordinary approval.

## Executable evidence

- [Policy matrix](../tests/v3/unit/test_linux_degraded_review.py): 11 cases cover
  all three classes, ordinary refusal without mutation, red batch refusal,
  explicit acceptance without issue, and exclude/defer. These are synthetic
  classified policy fixtures, not detector or accuracy measurements.
- [Real-numeric lifecycle](../tests/v3/integration/test_linux_competition_lifecycle.py):
  the new review test trains only a synthetic CatBoost fixture, then checks
  ordinary refusal, changed-row refusal without mutation, durable acceptance,
  exact retry after runtime restart and refusal of a new stale-snapshot command.
  The existing tests exercise actual Formula/ML, separate issue and settlement,
  frozen rounds, correction, restart and backup restoration.

On 2026-12-17, these two files passed **27 tests** on Linux / Python 3.13.15 with
CatBoost 1.2.10 and `requirements/v3-release.lock`. The frozen V7 contract check
also passed. Synthetic fixtures establish workflow behavior, not sporting
accuracy, independent coach review or production-key qualification.

The complete isolated V2/V3 suite then passed **3,515 tests, with 48 skipped** in
299.83 seconds. Skipped checks do not close their gates. Initial local setup had
omitted the workspace extra and the separate evidence-tool lock: that first run
reported 3,496 passed, 49 skipped and 15 failures (missing Werkzeug, an incorrect
Hatchling version and evidence-tool lock mismatches). Installing the already
specified optional extra and exact locks resolved those setup failures without
changing production code or relaxing a check. Both runs were retained in the
handover evidence; the commands below include the corrected setup.

## Reproduce

From this checkout, use a separate Python 3.13 environment. No live workbook or
operator authority is required:

```bash
python3.13 -m venv /private/review-test-env
/private/review-test-env/bin/python -m pip install -e '.[dev,api,workspace,v3-candidate]'
/private/review-test-env/bin/python -m pip install -r requirements/v3-release.lock
/private/review-test-env/bin/python -m pip install -r requirements/v3-evidence-tools.lock
test_root=$(mktemp -d)
export STRATHMARK_TEST_DB=1
export STRATHMARK_DB_PATH="$test_root/v2.sqlite3"
export STRATHMARK_V3_DB_PATH="$test_root/v3.sqlite3"
export STRATHMARK_REQUIRE_FORMULA_ENGINE_VERIFICATION=0
/private/review-test-env/bin/python -m pytest \
  tests/v3/unit/test_linux_degraded_review.py \
  tests/v3/integration/test_linux_competition_lifecycle.py \
  -q --basetemp="$test_root/pytest" -p no:cacheprovider
/private/review-test-env/bin/python scripts/freeze_v3_consumer_contract.py --check
```

Portable formula verification is explicit above; it is not a designated Windows
workbook rebuild. To run the complete V2/V3 regressions, replace the two test
paths with `tests` and use a new `test_root`.
The optional `workspace` extra above is needed by the existing full-suite
credential-path tests; omitting it produces a missing-Werkzeug setup failure.
The evidence-tool lock pins the build and verifier tooling separately from runtime
dependencies. The CI test matrix already includes the workspace extra and exact
verified toolchain. Local regression checks do not replace that byte-verified
toolchain or a designated release attestation.

STRATHEX's corresponding review change shows the unavailable council and exact
field IDs before degraded confirmation, rejects contradictory Linux review lanes,
and retains its separate issue prompt. Its [evidence package](https://github.com/SquirmyWormy275/STRATHEX/blob/handover/v3-degraded-review-20261217/docs/V3_DEGRADED_REVIEW_EVIDENCE.md)
has the consumer commands. Neither side enables a numerical council or changes
the selected engine.
