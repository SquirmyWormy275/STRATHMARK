"""Exercise operator transports with generated fixtures, never real event data."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from strathmark.events import EventOperations
from strathmark.events.examples import synthetic_event


def run_transport(transport, directory, operation, config=None):
    database = directory / "synthetic-authority.sqlite3"
    if transport == "cli":
        command = [sys.executable, "-m", "strathmark"]
        if operation == "capabilities":
            command += ["capabilities"]
        else:
            source = directory / "generated-fixture.json"
            source.write_text(json.dumps(config))
            command += [
                "event",
                "create",
                "--database",
                str(database),
                "--show",
                config["show_id"],
                "--actor",
                "synthetic-director",
                "--request-id",
                "generated-rehearsal-boundary",
                "--input",
                str(source),
                "--json",
            ]
        payload = None
    else:
        command = [
            sys.executable,
            "-m",
            "strathmark.events.rpc",
            "--database",
            str(database),
        ]
        request = {"operation": operation}
        if config is not None:
            request.update(request_id="generated-rehearsal-boundary", editor="cli", payload=config)
        payload = json.dumps(
            {
                "principal": {
                    "actor_id": "synthetic-director",
                    "shows": ["synthetic:missoula"],
                    "role": "director",
                },
                "request": request,
            }
        )
    return subprocess.run(
        command,
        input=payload,
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=30,
    )


@pytest.mark.parametrize("transport", ["cli", "rpc"])
def test_operator_capabilities_do_not_claim_rehearsal_or_official_qualification(
    tmp_path, transport
):
    completed = run_transport(transport, tmp_path, "capabilities")
    assert completed.returncode == 0, completed.stderr
    response = json.loads(completed.stdout)
    if transport == "rpc":
        assert response["ok"] is True
        response = response["result"]
    assert response["official_use"] is False
    assert response["runtime"]["hosted_production_qualified"] is False
    assert response["engines"] == ["v2"]
    assert response["disciplines"] == ["SB", "UH"]
    assert "synthetic-only" in response["limitation"]


@pytest.mark.parametrize("transport", ["cli", "rpc"])
@pytest.mark.parametrize("synthetic_claim", [False, "true", 1, "missing"])
def test_transports_refuse_non_synthetic_claim_without_event_or_receipt(
    tmp_path, transport, synthetic_claim
):
    config = synthetic_event()  # All people/history are generated fixture values.
    if synthetic_claim == "missing":
        del config["synthetic"]
    else:
        config["synthetic"] = synthetic_claim
    completed = run_transport(transport, tmp_path, "create", config)
    assert completed.returncode == 2
    if transport == "rpc":
        response = json.loads(completed.stdout)
        assert response["ok"] is False
        error = response["error"]
    else:
        assert completed.stdout == ""
        error = completed.stderr
    expected = (
        "invalid_fields" if synthetic_claim == "missing" else "official_use_qualification_required"
    )
    assert expected in error
    # Initialization may create private schema/head files; it must not create
    # an event, root selection, accepted command receipt or issued authority.
    reopened = EventOperations(tmp_path / "synthetic-authority.sqlite3")
    with reopened.store.transaction() as database:
        for table in ("events", "roots", "commands"):
            assert database.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
        assert reopened.store.tip(database) == "0" * 64
