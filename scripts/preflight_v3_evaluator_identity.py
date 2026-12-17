"""Read-only Windows evaluator account/key check; never an authority attestation.

Run under the intended evaluator account with independently supplied expected IDs.
No SID, key name, key ID, public/private key bytes or native error text is emitted.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Sequence

sys.dont_write_bytecode = True

SCHEMA = "strathmark-v3-evaluator-identity-preflight-v1"
PROVIDERS = (
    "Microsoft Software Key Storage Provider",
    "Microsoft Platform Crypto Provider",
)


class RedactedArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.exit(2, "invalid preflight arguments; use --help\n")


def validate_expected_ids(process_sid: str, key_id: str) -> None:
    if (
        not isinstance(process_sid, str)
        or len(process_sid) > 184
        or re.fullmatch(r"S-1-(?:0|[1-9][0-9]*)(?:-(?:0|[1-9][0-9]*)){1,15}", process_sid) is None
    ):
        raise ValueError("invalid_expected_process_sid")
    components = [int(item) for item in process_sid.split("-")[2:]]
    if components[0] > (1 << 48) - 1 or any(item > (1 << 32) - 1 for item in components[1:]):
        raise ValueError("invalid_expected_process_sid")
    if (
        not isinstance(key_id, str)
        or re.fullmatch(r"integrity-key:cng-[0-9a-f]{64}", key_id) is None
    ):
        raise ValueError("invalid_expected_cng_key_id")


def preflight(
    *, expected_process_sid: str, expected_key_id: str, key_name: str, provider: str
) -> dict:
    report = {
        "schema_version": SCHEMA,
        "scope": "current_process_evaluator_identity_only",
        "status": "refused",
        "process_sid_matches": False,
        "cng_key_id_matches": False,
        "provider_reattested": False,
        "production_qualification": False,
        "factory_isolation_attestation": False,
    }
    try:
        validate_expected_ids(expected_process_sid, expected_key_id)
    except ValueError as exc:
        report["reason"] = str(exc)  # Closed redacted codes from validation above.
        return report
    if os.name != "nt":
        return {**report, "reason": "unsupported_host"}
    if not sys.flags.isolated:
        return {**report, "reason": "isolated_python_required"}
    if (
        provider not in PROVIDERS
        or not isinstance(key_name, str)
        or not key_name
        or len(key_name) > 512
        or "\x00" in key_name
    ):
        return {**report, "reason": "invalid_provider_or_key_name"}
    try:
        from strathmark._windows_storage import WindowsStorage

        observed_sid = WindowsStorage().sid  # Native process token; no storage methods called.
    except Exception:
        return {**report, "reason": "process_identity_unavailable"}
    if observed_sid != expected_process_sid:
        return {**report, "reason": "process_sid_mismatch"}
    report["process_sid_matches"] = True
    try:
        from strathmark.v3.infrastructure.integrity import (
            P256WindowsCNGSigner,
            require_production_cng_signer,
        )

        signer = P256WindowsCNGSigner.open(key_name, provider_name=provider)
        identity = require_production_cng_signer(signer)
    except Exception:
        return {**report, "reason": "provider_attestation_failed"}
    report["provider_reattested"] = True
    if identity.key_id != expected_key_id:
        return {**report, "reason": "cng_key_id_mismatch"}
    return {**report, "status": "passed", "cng_key_id_matches": True, "reason": "identities_match"}


def main(argv: Sequence[str] | None = None) -> int:
    parser = RedactedArgumentParser(description=__doc__)
    parser.add_argument("--expected-process-sid", required=True)
    parser.add_argument("--expected-cng-key-id", required=True)
    parser.add_argument("--cng-key-name", required=True)
    parser.add_argument("--cng-provider", default=PROVIDERS[0])
    arguments = parser.parse_args(argv)
    report = preflight(
        expected_process_sid=arguments.expected_process_sid,
        expected_key_id=arguments.expected_cng_key_id,
        key_name=arguments.cng_key_name,
        provider=arguments.cng_provider,
    )
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
