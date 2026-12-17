# Disposable Windows CNG identity rehearsal

The Windows factory evaluator can open an existing CNG key by name. Earlier tests
replaced the provider adapter with synthetic keys; they did not establish that
the shipped adapter can open, attest and sign through Windows itself. The
[native provider tests](../tests/v3/system/test_windows_cng_identity.py) exercise
that boundary without changing the reviewed rc14 runtime or provisioning an
operational identity.

## Operator identity preflight

[`preflight_v3_evaluator_identity.py`](../scripts/preflight_v3_evaluator_identity.py)
is a read-only, one-shot check outside the reviewed package. Run it under the
intended evaluator account with expected IDs supplied independently from your
installation inventory. It reads the actual process token SID using the existing
Windows adapter, opens the existing named CNG key, invokes the existing provider
re-attestation, and compares exact expected IDs. It does not discover or save
trusted defaults, sign a payload, create/delete a key, run an evaluator request,
change an account/ACL, or generate authority evidence.

From the checkout, using the already installed reviewed rc14 environment:

```powershell
# Supply these from the separately reviewed installation inventory. Do not
# populate expected IDs from the preflight's observed identity.
$expectedSid = '<expected evaluator process SID>'
$expectedKeyId = '<expected integrity-key:cng-... public identity ID>'
$existingKeyName = '<existing evaluator diagnostic/report key name>'
python -I scripts/preflight_v3_evaluator_identity.py --expected-process-sid "$expectedSid" --expected-cng-key-id "$expectedKeyId" --cng-key-name "$existingKeyName"
```

The Windows command requires a separate process with `-I`, so Python uses the installed package.
Its output contains only closed status/reason codes and boolean checks, never
SID, key name, public key ID or key bytes. Invalid arguments also produce a generic
redacted error. Exit zero means both identities matched and the provider was
re-attested. Mismatches, malformed expected IDs, provider refusal and non-Windows
hosts fail closed. Avoid shell tracing/transcripts when supplying private inventory
values as command arguments; the script cannot control an invoking shell's logs.

This checks the **current preflight process**, not a later evaluator or a different
PID. The evaluator's diagnostic/report key is distinct from the privileged bundle
signing role. No account separation, ACL access matrix, signing operation, TPM
acceptance, independently trusted execution or production eligibility is inferred.
The unsigned report uses its own schema and explicitly refuses to claim a
`FactoryIsolationAttestation`. Re-run under the actual intended account after an
installation change; the evaluator/runtime gates remain unchanged.

## Evidence produced

The tests create unique current-user keys in Microsoft Software Key Storage
Provider, with no overwrite or machine-key flag. Each scenario exercises the real
`ncrypt.dll` provider and then deletes its key and verifies that reopening returns
`NTE_BAD_KEYSET` or `NTE_NOT_FOUND`:

| Scenario | Required observation |
| --- | --- |
| Nonexportable ECDSA P-256, export policy zero | Existing runtime opens and re-attests the identity; signature verifies; altered payload fails; native private-key export fails. |
| Exportable ECDSA P-256 | Native export succeeds as a negative control; the runtime refuses the export policy. Private bytes are zeroed and never written to evidence. |
| Nonexportable ECDSA P-384 | Native private export fails; the runtime refuses the wrong curve. |
| Deliberate exception, repeated for all three configurations | Cleanup still deletes the key and proves absence. |

The runtime probe runs in a child process so its provider handles close before
the parent deletes the test key. Cleanup executes in `finally`, including a probe
failure or timeout. A hard host/process termination cannot run Python cleanup;
use disposable Windows runners for these tests. They accept no operator key name
and never inspect or delete existing identities.

Only passing identity scenarios with verified cleanup write JSON under pytest's
`native-cng-identity-evidence` directories. Reports contain provider, algorithm,
policy, public key identifier where applicable, native export status, runtime
observations, platform, Python and source commit. Each explicitly records
`production_qualification=false` and `operational_identity_provisioned=false`.
The dedicated [native identity workflow](../.github/workflows/native-cng-identity.yml)
runs Windows/Python 3.13 after exact-lock and private-storage setup. It always retains
pytest's JUnit success/failure results and any completed redacted reports as
`native-cng-identity-windows`. Setup failures remain visible in workflow logs; there
is no synthetic pass artifact for a setup failure. The original full V3 CI suite
continues to run every test unchanged. The separate
interruption tests must also pass; three JSON files alone are not a passing suite.

## Reproduce on Windows

Use the designated Python 3.13 development environment and exact V3 dependencies
from [onboarding](../ONBOARDING.md). From a disposable checkout, in PowerShell:

```powershell
$scratch = Join-Path $env:TEMP ("strathmark-cng-rehearsal-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $scratch | Out-Null
$env:STRATHMARK_TEST_DB = "1"
$env:STRATHMARK_DB_PATH = Join-Path $scratch "v2.sqlite3"
$env:STRATHMARK_V3_DB_PATH = Join-Path $scratch "v3.sqlite3"
$env:STRATHMARK_REQUIRE_FORMULA_ENGINE_VERIFICATION = "0"
python -m pytest tests/v3/system/test_windows_cng_identity.py -v --basetemp="$scratch/tests" -p no:cacheprovider
```

All nine native tests must pass on Windows. The three additional preflight tests
check matching IDs, wrong SID, wrong public key ID, exportable and wrong-curve
refusals through real subprocesses, then verify cleanup. They retain only redacted
reports. Linux skips native tests; a Linux skip supplies no
native-provider qualification evidence. Provider errors fail the Windows tests
instead of converting to skips or accepting a mock fallback.

Portable expected-ID parsing, output redaction and unsupported-host refusal:

```powershell
python -m pytest tests/v3/system/test_evaluator_identity_preflight.py -v --basetemp="$scratch/portable-tests" -p no:cacheprovider
```

## Remaining production gates

This rehearsal covers one factory identity boundary: actual Windows provider
open/attestation/signing, key-policy refusal, curve refusal, and disposable-key
cleanup. It does not supply designated operational OS accounts, builder/evaluator/
signer/application ACL separation, a production CNG identity, TPM/platform-provider
acceptance, full exact-wheel release qualification, or the formula/ML/LLM family
executors and settled-evidence evaluator. See [deployment](DEPLOYMENT.md) and
[factory and promotion contract](PREDICTION_ENGINE_V3.md) for those independent gates.

The public identity class returned by the existing provider adapter is a local
cryptographic property, not permission to operate a production competition. No
production selection, eligibility receipt, signed runtime identity, frozen V7
contract, V2 receipt, or package source changes in this work.

Native API references:
[key creation](https://learn.microsoft.com/en-us/windows/win32/api/ncrypt/nf-ncrypt-ncryptcreatepersistedkey),
[export policies](https://learn.microsoft.com/en-us/windows/win32/seccng/key-storage-property-identifiers),
[key export](https://learn.microsoft.com/en-us/windows/win32/api/ncrypt/nf-ncrypt-ncryptexportkey),
and [key deletion and handle ownership](https://learn.microsoft.com/en-us/windows/win32/api/ncrypt/nf-ncrypt-ncryptdeletekey).
