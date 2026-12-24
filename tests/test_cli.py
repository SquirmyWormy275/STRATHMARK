"""Tests for the top-level STRATHMARK CLI entry point."""

from __future__ import annotations

import json

import pytest

from strathmark.cli import main


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_top_level_help_lists_demo_and_events(capsys, flag):
    with pytest.raises(SystemExit) as exc:
        main([flag])

    assert exc.value.code == 0
    output = capsys.readouterr().out
    assert "demo" in output
    assert "events" in output
    assert "evaluate" in output


def test_demo_command_outputs_synthetic_v2_json(capsys):
    main(["demo"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["purpose"] == "synthetic_v2_demo"
    assert len(payload["results"]) == 2
    assert all(not row["degraded"] for row in payload["results"])
