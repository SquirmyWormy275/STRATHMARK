# Remaining gates for a managed-event rehearsal with real observations

**Status: blocked before data import.** The current managed contract supports
generated synthetic individual SB/UH handicap events using V2. It rejects
`synthetic: false`, even for a local rehearsal. There is no supported flag,
credential or director role that enables a non-synthetic managed run. The
[managed runbook](MANAGED_EVENTS.md) and [ownership agreement](MODULAR_ECOSYSTEM.md)
remain binding. This checklist records the work needed for a future separately
reviewed rehearsal; it neither changes that contract nor authorizes official use.

Changing real records to say `synthetic: true` would misrepresent the evidence.
The software cannot establish that an operator's synthetic declaration is true.
Do not import production/operator databases or identifying data to try the gates.
Keep any future authorized source mapping and consent/ownership records private.

## What has been demonstrated

At source `f0550d0f96e5e1c45542d08b94f016845d1927f0`, the existing managed tests
exercise real V2 calculations, root selection, separate review/issue, complete
outcomes, explicit acceptance, corrections, browser scope/CSRF, retries and local
recovery using generated fixtures. The added transport regressions launch real
CLI and RPC subprocesses and prove that non-synthetic claims are refused with
exit `2`, with no event, root selection or command receipt recorded. Initialization
may create empty private schema/head files; refusal is not a no-I/O claim.

These are source-checkout checks, not proof of an installed wheel, a hosted
deployment, an independent human rehearsal or accuracy on real performances.
The exact commands and observed results are [recorded below](#repeat-the-software-checks).
The test fixtures contain no real participant identities or results.

## Gate record

For each row, retain the evidence filename/hash, source and installed-artifact
identities, observer/approver, UTC timestamp, outcome (`blocked`, `failed`, or
`observed-pass`) and remaining limitation. An unchecked row is blocked. A future
local-only plan may explicitly mark remote-hosting subchecks not applicable; it
must not imply hosted qualification. No aggregate score grants authority.

| Gate | Evidence needed before a non-synthetic rehearsal | Current result / software anchor |
| --- | --- | --- |
| R0: supported purpose and authorization | A separately reviewed, versioned non-synthetic **non-authoritative** rehearsal contract and implementation, defining allowed data, isolation, outputs and stop conditions. Record owner authorization for the specific private copy; no real marks, official writes, publication, points or payouts. | **Blocked: no such profile exists.** `validate_config` in [contracts.py](../strathmark/events/contracts.py) accepts only literal `true`. [Transport regressions](../tests/test_managed_rehearsal_boundaries.py) cover CLI/RPC refusal, including truthy string/integer substitutions and the missing required declaration. |
| R1: exact installation and consumer | Pin producer/consumer versions and wheel/source/dependency hashes in fresh private storage, record OS/interpreter and runtime identity, and run the installed CLI/consumer proof. Keep each older installation on its selected runtime; no fallback. | Source tests are available. They do not qualify a new installed non-synthetic profile. [verification.py](../strathmark/events/verification.py) currently generates synthetic events only. |
| R2: lawful source provenance and causal input | The authorized curator supplies a deidentified non-production copy, stable scoped entry/host/engine mappings, dated source references, event/wood context and a private mapping custody record. Define permitted use and retention. Independently check each historical result is strictly before `prediction_as_of`; record missingness and exclusions. | No real input supplied or inspected by this work. Names alone cannot link participants; bytes/pseudonyms alone do not establish provenance. `test_identity_history_and_quality_fail_closed` covers the implemented identity/cutoff/quality rejection paths. |
| R3: frozen numerical and event policy | Record deliberate root engine/mark-policy selection, selection reason, exact V2 runtime identity, event/rule version, wood, stands, timer policy and advancement/tie rules. Have the event owner review association-specific rules. Freeze the comparison method and numeric criteria before observing results. | Only V2, SB/UH handicap, `record_only_v2` are supported. Root/child selection tests prohibit engine/runtime/policy substitution. No 5% accuracy, same-day learning or V3 qualification claim follows. |
| R4: operator identity and host boundary | Name the actual local OS authority and authorized operators privately; preserve private-file permissions, scoped workspace accounts, current registry revocation and CSRF. Qualify the chosen network/identity deployment if any. Show that the host alone owns registration, scheduling, resources, points/payouts and outward publication. | CLI/RPC trust the private OS process; `--actor` is attribution, not remote authentication. The loopback workspace is not hosted-production-qualified. [Workspace tests](../tests/test_managed_workspace.py) prove software scope/CSRF behavior, not identity provisioning. |
| R5: independent operator observation | An independent operator follows the full synthetic lifecycle first and records field/stand setup, mark review, separate issue confirmation, complete dual/partial timer outcomes, acceptance, advancement ties, correction and re-acceptance. Retain exact requests, revisions, issue/result bindings and observed errors. Any future real-data rehearsal must use R0's approved non-authoritative output path. | [Event tests](../tests/test_managed_events.py) exercise these transitions on fixtures. No human observation or future non-synthetic output path is supplied. A generated report cannot sign the operator's record. |
| R6: one authority, outage and recovery | Save an issued synthetic sheet independently, stop the service, record manual observations against that exact issue identity, and reconcile by exact retry. Demonstrate stale editor/retry rejection, fenced transfer to pristine storage and no parallel writer. Separately supply independently retained current-head and external fencing evidence for source-machine loss. | [Process-kill tests](../tests/test_managed_process_recovery.py) cover pre/post-commit interruption; event tests cover copied DB/head refusal, stale backup and destination collisions. They do **not** establish recovery after losing the source machine or restoring both old files at their original path. |
| R7: host acceptance and publication boundary | Record independent source attempts and correction predecessors, current accepted summary, durable delivery intent and host reconciliation in an isolated consumer. Keep rehearsal outputs excluded from official marks, MNEMEX, career history, points and payouts. Verify explicit outage/retry behavior of that actual consumer. | Source export tests preserve attempt history and distinguish acceptance from delivery. They are not a live provider/consumer rehearsal. Missoula remains default-off for new managed events until its own gates pass. |
| R8: review of the retained package | Have the designated reviewer compare the immutable inputs, logs, failures, hashes and actual observations against the predeclared criteria. Report every unobserved case and unresolved gate. Keep a separate authorization record for any later activation decision. | **Blocked.** This document and synthetic tests do not enable official use. Current capabilities explicitly report `official_use=false` and `hosted_production_qualified=false`. |

## Observation packet to prepare after R0 is resolved

Use a new private directory for each approved rehearsal. Record the following
before execution; leave missing observations empty rather than filling in a pass:

| Artifact | Contents |
| --- | --- |
| `plan.md` | Approved purpose and contract revision; owner/observer; local/hosted boundary; allowed deidentified sources; exclusions; predeclared criteria; stop/recovery policy; no official/publication authority |
| `identities.json` | Source/consumer commit and installed-wheel hashes, interpreter/dependency/OS identity, capabilities, root runtime/mark-policy identity; private participant mapping stays separately controlled |
| `inputs.sha256` | Exact authorized input/configuration hashes, frozen cutoff, provenance record hashes and baseline/comparison specification |
| `observations.md` | Per-step UTC observer record with expected/actual result, exact request ID/revision and issue/result identity; errors, retries and unresolved items |
| `recovery/` | Independently retained synthetic issued sheet, pre/post-recovery heads, fenced-source proof and exact replay outcomes; distinguish local transfer from source-machine loss |
| `outputs/` | Requests/responses, append-only source revisions, accepted summary and isolated delivery-intent states; no official export or identifying data in public evidence |
| `review.md` | Each R0–R8 decision, linked evidence/hash, limitations and reviewer signoff; no automated promotion or activation |

This is a proposed evidence layout, not a new executable contract. Source hashes
bind files; they do not authenticate people, prove consent or establish an
independent observer. The local managed DB/head pair is private authority material,
not a portable proof that it is the current authority.

## Repeat the software checks

From this checkout, use a supported Python 3.10–3.13 environment with the project's
`dev` and `workspace` dependencies. All paths below are newly allocated; no operator
or production database is selected. Tests use generated fixtures, including the
negative requests whose `synthetic` declaration is deliberately invalid.

```sh
SM_REHEARSAL_CHECK="$(mktemp -d "${TMPDIR:-/tmp}/managed-rehearsal-gates.XXXXXX")"
export STRATHMARK_TEST_DB=1
export STRATHMARK_DB_PATH="$SM_REHEARSAL_CHECK/v2.sqlite3"
export STRATHMARK_V3_DB_PATH="$SM_REHEARSAL_CHECK/v3.sqlite3"
python -m pytest \
  tests/test_managed_events.py \
  tests/test_managed_workspace.py \
  tests/test_managed_process_recovery.py \
  tests/test_managed_rehearsal_boundaries.py \
  -q --basetemp "$SM_REHEARSAL_CHECK/pytest" -p no:cacheprovider
python scripts/check_docs.py
python -m ruff check tests/test_managed_rehearsal_boundaries.py
python -m ruff format --check tests/test_managed_rehearsal_boundaries.py
git diff --check
```

Observed on December 17, 2026 with Python 3.13.15: **39 tests passed**, including
ten new subprocess boundary cases. The source runtime is unchanged from the
base above; no numerical engine, receipt, frozen V7 contract, synthetic-only
guard, credentials, CI gate or activation setting was changed.

For a later exact-installed-artifact synthetic proof, use the existing
`python -I -m strathmark.events.verification --output /new/private/path` command
only after independently verifying that installation. It still generates
synthetic evidence; renaming its output does not satisfy any real-data gate.

V3 Linux competition eligibility and Windows CNG qualification are separate
profiles. A V3 development or Linux local signature cannot qualify Windows CNG,
and neither grants authority to this managed V2 boundary. Keep the
[deployment rules](DEPLOYMENT.md) and existing V2 receipts intact.
