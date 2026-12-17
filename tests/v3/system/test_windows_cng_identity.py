"""Real disposable Windows keys; never operational identities or authority data."""

from __future__ import annotations

import ctypes
import json
import os
import platform
import subprocess
import sys
import uuid
from contextlib import contextmanager
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name != "nt", reason="requires the native Windows CNG provider")
PROVIDER = "Microsoft Software Key Storage Provider"
SCENARIOS = (
    ("nonexportable", "ECDSA_P256", 0),
    ("exportable", "ECDSA_P256", 3),
    ("wrong_curve", "ECDSA_P384", 0),
)
ROOT = Path(__file__).resolve().parents[3]

# The child exits before deletion so all provider handles opened by the unchanged
# runtime have closed. Only the parent owns key creation and deletion.
PROBE = r"""
import base64
import json
import sys
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from strathmark.v3.infrastructure.integrity import (
    IntegrityError, P256WindowsCNGSigner, require_production_cng_signer,
)

name, scenario = sys.argv[1:]
if scenario == "nonexportable":
    signer = P256WindowsCNGSigner.open(name)
    identity = require_production_cng_signer(signer)
    payload = b"STRATHMARK disposable Windows CNG identity rehearsal"
    signature = signer.sign(payload)
    public = serialization.load_der_public_key(base64.b64decode(identity.public_key_der_b64))
    public.verify(signature, payload, ec.ECDSA(hashes.SHA256()))
    try:
        public.verify(signature, payload + b" altered", ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        pass
    else:
        raise AssertionError("altered payload unexpectedly verified")
    result = {"opened_by_runtime": True, "signature_verified": True,
              "altered_payload_rejected": True, "key_id": identity.key_id}
else:
    expected = "exportable" if scenario == "exportable" else "P-256"
    try:
        P256WindowsCNGSigner.open(name)
    except IntegrityError as exc:
        assert expected in str(exc), str(exc)
        result = {"opened_by_runtime": False, "refusal": str(exc)}
    else:
        raise AssertionError("ineligible key unexpectedly accepted")
print(json.dumps(result, sort_keys=True))
"""


def _native_library():
    """Declare pointer-sized handles; no mocked provider or signer callbacks."""
    from ctypes import wintypes

    library = ctypes.WinDLL("ncrypt.dll", use_last_error=True)
    handle, dword, pointer, text = (
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.LPCWSTR,
    )
    declarations = {
        "NCryptOpenStorageProvider": [ctypes.POINTER(handle), text, dword],
        "NCryptCreatePersistedKey": [handle, ctypes.POINTER(handle), text, text, dword, dword],
        "NCryptSetProperty": [handle, text, pointer, dword, dword],
        "NCryptFinalizeKey": [handle, dword],
        "NCryptExportKey": [
            handle,
            handle,
            text,
            pointer,
            pointer,
            dword,
            ctypes.POINTER(dword),
            dword,
        ],
        "NCryptOpenKey": [handle, ctypes.POINTER(handle), text, dword, dword],
        "NCryptDeleteKey": [handle, dword],
        "NCryptFreeObject": [handle],
    }
    for name, arguments in declarations.items():
        function = getattr(library, name)
        function.argtypes = arguments
        function.restype = ctypes.c_long
    return library


def _succeeded(status: int, operation: str) -> None:
    assert status == 0, f"{operation} failed: 0x{status & 0xFFFFFFFF:08x}"


@contextmanager
def _persisted_key(algorithm: str, export_policy: int):
    """Create only a unique current-user key, then delete and prove absence."""
    from ctypes import wintypes

    library = _native_library()
    provider, key = wintypes.HANDLE(), wintypes.HANDLE()
    name = "strathmark-disposable-cng-rehearsal-" + uuid.uuid4().hex
    record = {"key_name": name, "cleanup_verified": False}
    _succeeded(
        library.NCryptOpenStorageProvider(ctypes.byref(provider), PROVIDER, 0), "open provider"
    )
    created = False
    try:
        # No overwrite flag and no machine-key flag: this cannot replace an
        # existing identity or create a machine-wide operational key.
        _succeeded(
            library.NCryptCreatePersistedKey(provider, ctypes.byref(key), algorithm, name, 0, 0),
            "create disposable key",
        )
        created = True
        policy = wintypes.DWORD(export_policy)
        _succeeded(
            library.NCryptSetProperty(
                key, "Export Policy", ctypes.byref(policy), ctypes.sizeof(policy), 0
            ),
            "set export policy",
        )
        _succeeded(library.NCryptFinalizeKey(key, 0x40), "finalize disposable key")
        yield library, key, record
    finally:
        try:
            if created:
                status = library.NCryptDeleteKey(key, 0x40)
                if status != 0:
                    library.NCryptFreeObject(key)
                _succeeded(status, "delete disposable key")
                reopened = wintypes.HANDLE()
                absent = library.NCryptOpenKey(provider, ctypes.byref(reopened), name, 0, 0x40)
                if reopened.value:
                    library.NCryptFreeObject(reopened)
                # BAD_KEYSET / NOT_FOUND, rather than accepting any native error
                # as evidence that cleanup succeeded.
                assert absent & 0xFFFFFFFF in {0x80090016, 0x80090011}, (
                    f"key absence unproven: 0x{absent & 0xFFFFFFFF:08x}"
                )
                record["cleanup_verified"] = True
        finally:
            _succeeded(library.NCryptFreeObject(provider), "close provider")


@pytest.mark.parametrize("scenario,algorithm,policy", SCENARIOS)
def test_native_cng_identity_and_verified_cleanup(scenario, algorithm, policy, tmp_path):
    from ctypes import wintypes

    with _persisted_key(algorithm, policy) as (library, key, record):
        # A real output buffer proves refusal to export private material. The
        # exportable control proves that the same API invocation can succeed.
        size = wintypes.DWORD()
        private_buffer = (ctypes.c_ubyte * 256)()
        status = library.NCryptExportKey(
            key,
            None,
            "ECCPRIVATEBLOB",
            None,
            private_buffer,
            len(private_buffer),
            ctypes.byref(size),
            0x40,
        )
        try:
            if scenario == "exportable":
                _succeeded(status, "exportable negative control")
                assert size.value == 104
            else:
                assert status != 0, "nonexportable key allowed private export"
            record["private_export_status"] = f"0x{status & 0xFFFFFFFF:08x}"
        finally:
            # No private bytes are serialized, printed, or retained in evidence.
            ctypes.memset(private_buffer, 0, len(private_buffer))
        child = subprocess.run(
            [sys.executable, "-B", "-c", PROBE, record["key_name"], scenario],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert child.returncode == 0, child.stdout + child.stderr
        record["runtime_probe"] = json.loads(child.stdout)

    assert record["cleanup_verified"]
    record.update(
        {
            "schema": "strathmark-native-cng-identity-rehearsal-v1",
            "scenario": scenario,
            "provider": PROVIDER,
            "algorithm": algorithm,
            "export_policy": policy,
            "platform": platform.platform(),
            "python": sys.version,
            "source_commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
            ).strip(),
            "production_qualification": False,
            "operational_identity_provisioned": False,
        }
    )
    evidence = tmp_path / "native-cng-identity-evidence"
    evidence.mkdir()
    (evidence / f"{scenario}.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


@pytest.mark.parametrize("scenario,algorithm,policy", SCENARIOS)
def test_native_cng_cleanup_after_interrupted_probe(scenario, algorithm, policy):
    with pytest.raises(RuntimeError, match="deliberate rehearsal interruption"):
        with _persisted_key(algorithm, policy) as (_library, _key, record):
            raise RuntimeError("deliberate rehearsal interruption")
    assert record["cleanup_verified"]


def _redacted_identity_process(arguments):
    try:
        return subprocess.run(
            arguments, cwd=ROOT, capture_output=True, text=True, check=False, timeout=60
        )
    except (subprocess.TimeoutExpired, OSError):
        # Native SID/key arguments and captured output must not appear in a
        # TimeoutExpired/OSError traceback or pytest's assertion introspection.
        raise AssertionError("native identity subprocess unavailable or timed out") from None


def _redacted_json(raw):
    try:
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError
        return result
    except (ValueError, TypeError):
        raise AssertionError("native identity subprocess returned invalid JSON") from None


@pytest.mark.parametrize("scenario,algorithm,policy", SCENARIOS)
def test_native_evaluator_identity_preflight_and_refusals(scenario, algorithm, policy, tmp_path):
    """Separate test metadata supplies expected IDs; the tool never learns defaults."""
    metadata_probe = """
import json, sys
from strathmark._windows_storage import WindowsStorage
from strathmark.v3.infrastructure.integrity import P256WindowsCNGSigner
key_id = "integrity-key:cng-" + "f" * 64
if sys.argv[2] == "nonexportable":
    key_id = P256WindowsCNGSigner.open(sys.argv[1]).identity.key_id
print(json.dumps({"sid": WindowsStorage().sid, "key_id": key_id}))
"""
    with _persisted_key(algorithm, policy) as (_library, _key, record):
        metadata = _redacted_identity_process(
            [sys.executable, "-I", "-B", "-c", metadata_probe, record["key_name"], scenario],
        )
        if metadata.returncode != 0 or metadata.stderr:
            raise AssertionError("native test identity setup failed")
        expected = _redacted_json(metadata.stdout)
        cases = [
            (
                expected["sid"],
                expected["key_id"],
                "identities_match"
                if scenario == "nonexportable"
                else "provider_attestation_failed",
            )
        ]
        if scenario == "nonexportable":
            other_id = expected["key_id"][:-1] + ("0" if expected["key_id"][-1] != "0" else "1")
            cases += [
                ("S-1-0-0", expected["key_id"], "process_sid_mismatch"),
                (expected["sid"], other_id, "cng_key_id_mismatch"),
            ]
        observations = []
        for sid, key_id, reason in cases:
            completed = _redacted_identity_process(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(ROOT / "scripts/preflight_v3_evaluator_identity.py"),
                    "--expected-process-sid",
                    sid,
                    "--expected-cng-key-id",
                    key_id,
                    "--cng-key-name",
                    record["key_name"],
                ],
            )
            # Explicit raises prevent pytest from repr'ing CompletedProcess,
            # whose argument/output fields contain the private test inventory.
            if completed.stderr or completed.returncode != (
                0 if reason == "identities_match" else 1
            ):
                raise AssertionError("preflight exit status or stderr differs")
            if any(
                value in completed.stdout
                for value in (expected["sid"], expected["key_id"], sid, key_id, record["key_name"])
            ):
                raise AssertionError("preflight disclosed an identity")
            observation = _redacted_json(completed.stdout)
            if (
                observation.get("reason") != reason
                or observation.get("production_qualification") is not False
                or observation.get("factory_isolation_attestation") is not False
            ):
                raise AssertionError("preflight result or authority boundary differs")
            observations.append(observation)
        if scenario == "nonexportable":
            nonisolated = _redacted_identity_process(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "scripts/preflight_v3_evaluator_identity.py"),
                    "--expected-process-sid",
                    expected["sid"],
                    "--expected-cng-key-id",
                    expected["key_id"],
                    "--cng-key-name",
                    record["key_name"],
                ],
            )
            if nonisolated.returncode != 1 or nonisolated.stderr:
                raise AssertionError("nonisolated preflight exit status or stderr differs")
            if any(
                value in nonisolated.stdout
                for value in (expected["sid"], expected["key_id"], record["key_name"])
            ):
                raise AssertionError("nonisolated refusal disclosed an identity")
            refused = _redacted_json(nonisolated.stdout)
            if (
                refused.get("reason") != "isolated_python_required"
                or refused.get("process_sid_matches") is not False
                or refused.get("provider_reattested") is not False
            ):
                raise AssertionError("nonisolated refusal opened an identity boundary")
            observations.append(refused)
    assert record["cleanup_verified"]
    evidence = tmp_path / "native-cng-identity-evidence"
    evidence.mkdir()
    (evidence / f"preflight-{scenario}.json").write_text(
        json.dumps(
            {"scenario": scenario, "cleanup_verified": True, "observations": observations}, indent=2
        )
        + "\n",
        encoding="utf-8",
    )
