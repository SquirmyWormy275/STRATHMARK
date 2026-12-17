# Result-to-ready execution from the exact wheel

The historical five-run Windows benchmark measured a maximum of 3.414 seconds
against the 120-second result-to-ready limit. Its driver imported STRATHMARK from
the source checkout. A separate installed-package probe did not establish that
the timed path executed the exact wheel intended for release.

The new installed driver closes that artifact-binding gap. The existing release
runner installs its candidate wheel without cached bytecode, then passes that
same target directory and wheel to
[`benchmark_v3_installed_result_to_ready.py`](../scripts/benchmark_v3_installed_result_to_ready.py).
Before import and after execution, the driver compares every package file and
resource with the wheel, rejects extra code, links, cached bytecode and unexpected
import roots, and checks all wheel Python source against the candidate checkout.
It loads the verified package before admitting the source benchmark and synthetic
fixtures. After all five trials, every loaded STRATHMARK module must originate
inside that installation and match the wheel bytes.
The application remains outside the checkout during the installed regression;
bootstrap reads the already digest-bound capacity file by its absolute candidate
path, so a same-name file in the caller's working directory cannot replace it.

The v2 benchmark receipt binds the wheel SHA256, complete package inventory,
loaded module origins, timings and existing source/authority digests. The release
verifier requires that wheel to equal the release candidate, requires the critical
settlement-to-approval modules, and rejects changed installation paths or a
substituted source-only command. Historical v1 timing receipts remain retained
component evidence; they cannot satisfy this exact-wheel release check.

The driver requires `--synthetic-rehearsal` and a fresh isolated trial directory.
It explicitly invokes the existing ephemeral-only, unwitnessed rehearsal API for
that directory; no environment variable grants event-write permission. This
preserves the source benchmark's synthetic fixtures and population while making
its previously pytest-local opt-in explicit in the installed child process. The
receipt and exact command both bind `synthetic_unwitnessed_rehearsal`; changing or
omitting that scope is refused. Independent witness durability/latency and
operational event authority are not measured by this focused benchmark.

## Reproduce on Windows

Use a fresh checkout and the designated Python 3.13 environment with the existing
verified dependency/toolchain setup. The complete release command remains
`python -I scripts/run_v3_release_evidence.py`; its result-to-ready step now runs
the installed driver automatically. It still needs every other release proof.

For a focused synthetic check, build and install the candidate in a new target:

```powershell
$work = Join-Path $env:TEMP ("strathmark-wheel-proof-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory $work | Out-Null
$env:STRATHMARK_TEST_DB = '1'
$env:STRATHMARK_DB_PATH = Join-Path $work 'v2.sqlite3'
$env:STRATHMARK_V3_DB_PATH = Join-Path $work 'v3.sqlite3'
python -m build --wheel --no-isolation --outdir "$work/dist"
$wheel = (Get-ChildItem "$work/dist/*.whl").FullName
python -m pip install --no-deps --no-compile --target "$work/installed-wheel" $wheel
python -I -B scripts/benchmark_v3_installed_result_to_ready.py `
  --wheel $wheel --installed-root "$work/installed-wheel" `
  --work-root "$work/trials" --output "$work/result-to-ready-installed.json" `
  --synthetic-rehearsal
```

Do not alter either installation while the check runs. Linux can exercise the
binding and refusal tests, but the real timing driver continues to refuse it as
a non-Windows host. Hosted Windows CI runs the actual five-trial installed test
and retains its JSON receipt together with the exact wheel as an artifact.

## Gates and limits

This change modifies release tooling and tests only. The reviewed rc14 runtime,
V2 calculation and receipts, frozen V7 contract, models and consumer source pins
are unchanged. Source fixture code remains a declared benchmark input; the test
does not claim live Formula/ML/council operation or measured sporting accuracy.

The focused artifact-binding and release-verifier suite passed 51 tests locally
on Linux/Python 3.13.15. That includes building and installing the actual wheel,
reaching the preserved Windows-host refusal, substituted-wheel/source/module
refusals, package/resource tampering, injected dependency shadows, and the existing
installed-contract and toolchain checks, plus explicit rehearsal/scope refusals.
No Linux timing or CNG proof is claimed.

Hosted timing and a successful installed-wheel test are regression evidence.
The final designated-machine exact-wheel release run, remaining machine/model
proofs, separately provisioned non-exportable Windows CNG identities and manual
eligibility/promotion decisions remain required. The old 3.414-second result is
not relabeled as a new-wheel qualification.
