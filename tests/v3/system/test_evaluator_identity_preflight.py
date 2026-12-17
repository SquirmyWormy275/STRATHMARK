from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.preflight_v3_evaluator_identity import PROVIDERS, validate_expected_ids

ROOT = Path(__file__).resolve().parents[3]
SID = "S-1-5-21-1-2-3-1001"
KEY_ID = "integrity-key:cng-" + "a" * 64


@pytest.mark.parametrize(
    "sid,key_id",
    [
        ("", KEY_ID),
        ("alice", KEY_ID),
        ("S-1-5-01", KEY_ID),
        ("S-1-5-4294967296", KEY_ID),
        ("S-1-281474976710656-1", KEY_ID),
        ("S-1-5" + "-1" * 16, KEY_ID),
        (SID + "\n", KEY_ID),
        (SID, "integrity-key:cng-" + "g" * 64),
        (SID, "integrity-key:local-" + "a" * 64),
        (SID, KEY_ID + "\n"),
    ],
)
def test_preflight_rejects_malformed_expected_ids_without_echo(sid, key_id):
    with pytest.raises(ValueError, match="^invalid_expected_") as caught:
        validate_expected_ids(sid, key_id)
    assert str(caught.value) in {"invalid_expected_process_sid", "invalid_expected_cng_key_id"}


def test_preflight_accepts_canonical_expected_id_syntax():
    validate_expected_ids(SID, KEY_ID)


def test_preflight_cli_parser_does_not_echo_unknown_private_argument():
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            str(ROOT / "scripts/preflight_v3_evaluator_identity.py"),
            "--unexpected-private-identity",
            SID,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 2 and not result.stdout
    assert result.stderr == "invalid preflight arguments; use --help\n"


@pytest.mark.skipif(os.name == "nt", reason="unsupported-host refusal requires a non-Windows host")
def test_preflight_cli_refuses_unsupported_host_and_redacts_inputs():
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            str(ROOT / "scripts/preflight_v3_evaluator_identity.py"),
            "--expected-process-sid",
            SID,
            "--expected-cng-key-id",
            KEY_ID,
            "--cng-key-name",
            "private-evaluator-key-name",
            "--cng-provider",
            PROVIDERS[0],
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 1 and not result.stderr
    report = json.loads(result.stdout)
    assert report["reason"] == "unsupported_host"
    assert report["status"] == "refused"
    assert report["production_qualification"] is False
    assert not report["process_sid_matches"] and not report["provider_reattested"]
    assert all(
        secret not in result.stdout for secret in (SID, KEY_ID, "private-evaluator-key-name")
    )
