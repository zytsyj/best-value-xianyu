#!/usr/bin/env python3
"""Validate observable coordination between the bundled tournament and Xianyu source."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict


class IntegrationTraceError(ValueError):
    pass


ACTIVE_TYPES = {
    "round_start",
    "spec_research",
    "xianyu_status",
    "xianyu_search",
    "price_assign",
    "normalize",
    "compare",
    "verdict",
    "checkpoint",
}


def nonempty(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise IntegrationTraceError(f"{field} must be a non-empty string")
    return value.strip()


def load(path: str) -> Dict[str, Any]:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise IntegrationTraceError(f"trace not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise IntegrationTraceError(f"invalid trace JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise IntegrationTraceError("trace root must be an object")
    return value


def validate_trace(trace: Dict[str, Any]) -> Dict[str, Any]:
    scenario = trace.get("scenario")
    events = trace.get("events")
    if not isinstance(scenario, dict):
        raise IntegrationTraceError("scenario must be an object")
    if not isinstance(events, list) or not events:
        raise IntegrationTraceError("events must be a non-empty array")
    if not isinstance(events[0], dict) or events[0].get("type") != "contract_aligned":
        raise IntegrationTraceError("first event must be contract_aligned")
    start_allowed = scenario.get("start_allowed")
    if not isinstance(start_allowed, bool):
        raise IntegrationTraceError("scenario.start_allowed must be boolean")
    if not start_allowed:
        if any(
            event.get("type") in ACTIVE_TYPES
            or event.get("type") == "contract_confirmed"
            for event in events[1:]
        ):
            raise IntegrationTraceError("alignment-only trace performed active work")
        return {"valid": True, "alignment_only": True, "rounds": 0}

    supported = ACTIVE_TYPES | {"contract_aligned", "contract_confirmed", "note"}
    for index, event in enumerate(events):
        if not isinstance(event, dict):
            raise IntegrationTraceError(f"events[{index}] must be an object")
        event_type = nonempty(event.get("type"), f"events[{index}].type")
        if event_type not in supported:
            raise IntegrationTraceError(f"unsupported event type: {event_type}")

    confirmations = [
        index
        for index, event in enumerate(events)
        if event["type"] == "contract_confirmed"
    ]
    active_indices = [
        index for index, event in enumerate(events) if event["type"] in ACTIVE_TYPES
    ]
    if len(confirmations) != 1:
        raise IntegrationTraceError(
            "active trace needs exactly one contract_confirmed event"
        )
    if active_indices and confirmations[0] > min(active_indices):
        raise IntegrationTraceError(
            "contract_confirmed must precede every active event"
        )

    statuses = [index for index, event in enumerate(events) if event["type"] == "xianyu_status"]
    searches = [index for index, event in enumerate(events) if event["type"] == "xianyu_search"]
    if len(statuses) != 1:
        raise IntegrationTraceError("active trace needs exactly one xianyu_status")
    if not searches or statuses[0] > min(searches):
        raise IntegrationTraceError("xianyu_status must precede every search")

    round_numbers = sorted(
        {
            event.get("round")
            for event in events
            if event.get("type") in ACTIVE_TYPES - {"xianyu_status"}
        }
    )
    if round_numbers != list(range(1, len(round_numbers) + 1)):
        raise IntegrationTraceError("rounds must be contiguous positive integers")

    for round_number in round_numbers:
        records = [
            (index, event)
            for index, event in enumerate(events)
            if event.get("round") == round_number
        ]
        types = [event["type"] for _, event in records]
        if not records or types[0] != "round_start" or types[-1] != "checkpoint":
            raise IntegrationTraceError(
                f"round {round_number} must start with round_start and end with checkpoint"
            )
        start = records[0][1]
        benchmark = nonempty(start.get("benchmark"), "round_start.benchmark")
        champion = nonempty(start.get("champion_before"), "round_start.champion_before")
        challenger = nonempty(start.get("challenger"), "round_start.challenger")
        expected_subjects = {benchmark, champion, challenger}

        round_searches = [event for _, event in records if event["type"] == "xianyu_search"]
        subjects = [nonempty(event.get("subject"), "xianyu_search.subject") for event in round_searches]
        if len(subjects) != len(set(subjects)):
            raise IntegrationTraceError(f"round {round_number} repeated a physical subject query")
        if set(subjects) != expected_subjects:
            raise IntegrationTraceError(
                f"round {round_number} search subjects do not match benchmark/champion/challenger"
            )
        snapshots = {}
        search_indices = {}
        for index, event in records:
            if event["type"] != "xianyu_search":
                continue
            snapshot_id = nonempty(event.get("snapshot_id"), "xianyu_search.snapshot_id")
            if snapshot_id in snapshots:
                raise IntegrationTraceError("snapshot_id must be unique")
            snapshots[snapshot_id] = event["subject"]
            search_indices[snapshot_id] = index

        assignments = {
            event.get("role"): (index, event)
            for index, event in records
            if event["type"] == "price_assign"
        }
        if set(assignments) != {"benchmark", "champion", "challenger"}:
            raise IntegrationTraceError(
                f"round {round_number} must assign benchmark, champion, and challenger roles"
            )
        expected_by_role = {
            "benchmark": benchmark,
            "champion": champion,
            "challenger": challenger,
        }
        for role, (index, event) in assignments.items():
            snapshot_id = nonempty(event.get("snapshot_id"), "price_assign.snapshot_id")
            if snapshot_id not in snapshots:
                raise IntegrationTraceError(f"{role} uses an unknown snapshot")
            if snapshots[snapshot_id] != expected_by_role[role]:
                raise IntegrationTraceError(f"{role} snapshot belongs to the wrong subject")
            if index < search_indices[snapshot_id]:
                raise IntegrationTraceError(f"{role} was assigned before its search")
        if benchmark == champion:
            if assignments["benchmark"][1]["snapshot_id"] != assignments["champion"][1]["snapshot_id"]:
                raise IntegrationTraceError(
                    "equal benchmark and champion must reuse one fresh physical snapshot"
                )

        normalized = {
            event.get("snapshot_id"): index
            for index, event in records
            if event["type"] == "normalize"
        }
        if set(normalized) != set(snapshots):
            raise IntegrationTraceError(f"round {round_number} must normalize every snapshot")
        compare_indices = [index for index, event in records if event["type"] == "compare"]
        compared = {
            event.get("target") for _, event in records if event["type"] == "compare"
        }
        if compared != {"benchmark", "champion"}:
            raise IntegrationTraceError(
                f"round {round_number} must compare benchmark and champion"
            )
        if min(compare_indices) < max(normalized.values()):
            raise IntegrationTraceError(f"round {round_number} compared before normalization")
        verdict_indices = [index for index, event in records if event["type"] == "verdict"]
        checkpoint_indices = [index for index, event in records if event["type"] == "checkpoint"]
        if len(verdict_indices) != 1 or len(checkpoint_indices) != 1:
            raise IntegrationTraceError("each round needs one verdict and one checkpoint")
        if verdict_indices[0] < max(compare_indices) or checkpoint_indices[0] < verdict_indices[0]:
            raise IntegrationTraceError("verdict/checkpoint order is invalid")

    return {
        "valid": True,
        "alignment_only": False,
        "rounds": len(round_numbers),
        "physical_searches": len(searches),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace")
    args = parser.parse_args()
    try:
        result = validate_trace(load(args.trace))
    except IntegrationTraceError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
