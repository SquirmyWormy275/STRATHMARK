"""Top-level CLI for STRATHMARK offline V2 demos, evaluations, and managed events."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import date
from typing import Sequence

_EVENT_COMMANDS = (
    "capabilities",
    "example",
    "calculate",
    "event",
    "workspace",
    "workspace-account",
    "workspace-key",
)


def _top_level_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="strathmark",
        description=(
            "STRATHMARK offline woodchopping handicap engine CLI.\n\n"
            "Subcommands:\n"
            "  demo                  Run an offline synthetic V2 handicap calculation demo.\n"
            "  evaluate              Run offline synthetic evaluation workflows.\n"
            "  events / <event-cmd>  Managed event operations "
            f"({', '.join(_EVENT_COMMANDS)})."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "command",
        choices=("demo", "evaluate", "events", *_EVENT_COMMANDS),
        help="Command to execute. Pass '<command> --help' for subcommand options.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    args_list = list(sys.argv[1:] if argv is None else argv)
    if not args_list or args_list[0] in {"-h", "--help"}:
        _top_level_parser().parse_args(args_list or ["--help"])
        return
    if args_list[0] == "evaluate":
        from strathmark.events.evaluation import main as evaluate_main

        evaluate_main(args_list[1:])
        return
    if args_list[0] == "events":
        from strathmark.events.cli import main as event_main

        event_main(args_list[1:] or ["--help"])
        return
    if args_list[0] != "demo":
        from strathmark.events.cli import main as event_main

        event_main(args_list)
        return
    parser = argparse.ArgumentParser(
        prog="strathmark demo",
        description="STRATHMARK portable offline V2 calculation demo.",
    )
    parser.parse_args(args_list[1:])
    from strathmark import HandicapCalculator, __version__
    from strathmark.predictor import (
        CompetitorRecord,
        HistoricalResult,
        PredictionContext,
        WoodProfile,
    )

    competitors = [
        CompetitorRecord(
            name="Alice",
            competitor_id="demo-alice",
            gender="F",
            history=[HistoricalResult("SB", 28.4, "S01", 300, 5, date(2025, 3, 1))],
        ),
        CompetitorRecord(
            name="Bob",
            competitor_id="demo-bob",
            gender="M",
            history=[HistoricalResult("SB", 35.2, "S01", 300, 5, date(2025, 3, 1))],
        ),
    ]
    results = HandicapCalculator().calculate(
        competitors,
        WoodProfile(species="S01", diameter_mm=300, quality=5),
        event_code="SB",
        context=PredictionContext(prediction_as_of=date(2026, 9, 30)),
    )
    print(
        json.dumps(
            {
                "package_version": __version__,
                "purpose": "synthetic_v2_demo",
                "results": [asdict(result) for result in results],
            },
            default=str,
            indent=2,
        )
    )
