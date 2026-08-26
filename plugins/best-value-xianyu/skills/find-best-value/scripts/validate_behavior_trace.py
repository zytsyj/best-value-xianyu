#!/usr/bin/env python3
"""Validate observable tournament behavior traces for forward evaluations."""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict


class TraceError(ValueError):
    """Raised when a behavior trace violates tournament invariants."""


def load_trace(path: str) -> Dict[str, Any]:
    try:
        with Path(path).expanduser().open("r", encoding="utf-8") as handle:
            value = json.load(handle)
    except FileNotFoundError as exc:
        raise TraceError(f"file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise TraceError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise TraceError("trace root must be a JSON object")
    return value


def nonempty_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TraceError(f"{field} must be a non-empty string")
    return value.strip()


def validate_iso(value: Any, field: str) -> None:
    text = nonempty_string(value, field)
    try:
        datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise TraceError(f"{field} must be an ISO-8601 timestamp") from exc


def validate_trace(trace: Dict[str, Any]) -> Dict[str, Any]:
    scenario = trace.get("scenario")
    events = trace.get("events")
    if not isinstance(scenario, dict):
        raise TraceError("scenario must be a JSON object")
    if not isinstance(events, list) or not events:
        raise TraceError("events must be a non-empty JSON array")
    benchmark = nonempty_string(scenario.get("benchmark"), "scenario.benchmark")
    start_allowed = scenario.get("start_allowed")
    if not isinstance(start_allowed, bool):
        raise TraceError("scenario.start_allowed must be boolean")
    freshness = nonempty_string(
        scenario.get("freshness"), "scenario.freshness"
    )

    if not isinstance(events[0], dict) or events[0].get("type") != "contract_aligned":
        raise TraceError("the first event must be contract_aligned")

    active_types = {
        "round_start",
        "spec_research",
        "price_query",
        "compare",
        "verdict",
        "checkpoint",
    }
    if not start_allowed:
        forbidden = [
            event
            for event in events
            if event.get("type") in active_types
            or event.get("type") in {"contract_confirmed", "requery"}
        ]
        if forbidden:
            raise TraceError("alignment-only scenario started market or round work")
        return {"valid": True, "rounds": 0, "alignment_only": True}

    round_events = {}
    last_round_seen = 0
    confirmation_indices = []
    active_indices = []
    for index, event in enumerate(events[1:], start=1):
        if not isinstance(event, dict):
            raise TraceError(f"events[{index}] must be a JSON object")
        event_type = nonempty_string(event.get("type"), f"events[{index}].type")
        if event_type not in active_types and event_type not in {
            "contract_confirmed",
            "note",
            "requery",
        }:
            raise TraceError(f"events[{index}] has unsupported type: {event_type}")
        if event_type == "contract_confirmed":
            confirmation_indices.append(index)
        if event_type in active_types or event_type == "requery":
            active_indices.append(index)
        if "benchmark" in event and event["benchmark"] != benchmark:
            raise TraceError(f"events[{index}] changed the fixed benchmark")
        if event_type in active_types or event_type == "requery":
            round_number = event.get("round")
            if not isinstance(round_number, int) or round_number < 1:
                raise TraceError(f"events[{index}].round must be a positive integer")
            if round_number < last_round_seen or round_number > last_round_seen + 1:
                raise TraceError("round numbers must be sequential")
            last_round_seen = max(last_round_seen, round_number)
            round_events.setdefault(round_number, []).append((index, event))

    if len(confirmation_indices) != 1:
        raise TraceError("active run needs exactly one contract_confirmed event")
    if active_indices and confirmation_indices[0] > min(active_indices):
        raise TraceError("contract_confirmed must precede every active event")

    if not round_events:
        raise TraceError("start_allowed tournament contains no rounds")

    seen_challengers = set()
    for expected_round, round_number in enumerate(sorted(round_events), start=1):
        if round_number != expected_round:
            raise TraceError("round numbers must start at 1 and remain contiguous")
        records = round_events[round_number]
        types = [event["type"] for _, event in records]
        if types[0] != "round_start":
            raise TraceError(f"round {round_number} must start with round_start")
        if types[-1] != "checkpoint":
            raise TraceError(f"round {round_number} must end with checkpoint")
        for required in ("verdict", "checkpoint"):
            if types.count(required) != 1:
                raise TraceError(f"round {round_number} needs exactly one {required}")
        challenger = nonempty_string(
            records[0][1].get("challenger"),
            f"round {round_number} challenger",
        )
        if challenger in seen_challengers and not records[0][1].get("recheck_reason"):
            raise TraceError(f"round {round_number} repeats a challenger without reason")
        seen_challengers.add(challenger)

        query_records = [event for _, event in records if event["type"] == "price_query"]
        if freshness == "always-refresh":
            queried_roles = {event.get("role") for event in query_records}
            missing = {"benchmark", "champion", "challenger"} - queried_roles
            if missing:
                raise TraceError(
                    f"round {round_number} missing fresh price roles: {', '.join(sorted(missing))}"
                )
            for event in query_records:
                validate_iso(event.get("fetched_at"), "price_query.fetched_at")

        compare_records = [event for _, event in records if event["type"] == "compare"]
        compared_targets = {event.get("target") for event in compare_records}
        if {"benchmark", "champion"} - compared_targets:
            raise TraceError(
                f"round {round_number} must compare with benchmark and champion"
            )
        last_query_index = max(
            (index for index, event in records if event["type"] == "price_query"),
            default=-1,
        )
        first_compare_index = min(
            index for index, event in records if event["type"] == "compare"
        )
        verdict_index = next(
            index for index, event in records if event["type"] == "verdict"
        )
        checkpoint_index = next(
            index for index, event in records if event["type"] == "checkpoint"
        )
        if last_query_index > first_compare_index:
            raise TraceError(f"round {round_number} compared before price refresh completed")
        if verdict_index < max(index for index, _ in records if _["type"] == "compare"):
            raise TraceError(f"round {round_number} decided before both comparisons")
        if checkpoint_index < verdict_index:
            raise TraceError(f"round {round_number} checkpoint precedes verdict")

    return {
        "valid": True,
        "rounds": len(round_events),
        "alignment_only": False,
        "benchmark": benchmark,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate a find-best-value behavioral evaluation trace."
    )
    parser.add_argument("trace", help="trace JSON path")
    args = parser.parse_args()
    try:
        result = validate_trace(load_trace(args.trace))
    except TraceError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
