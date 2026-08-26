#!/usr/bin/env python3
"""Create and update resumable find-best-value tournament checkpoints."""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping


SCHEMA_VERSION = 2
STATUSES = {"active", "paused", "complete"}
VERDICTS = {
    "champion_changed",
    "champion_held",
    "conditional",
    "specialist_branch",
    "insufficient_evidence",
    "rejected",
}
CONFIDENCE_LEVELS = {"low", "medium", "high"}
PRICE_STATUSES = {"unset", "fresh", "stale"}
PRICE_POLICY_MODES = {"always-refresh", "session-fresh", "ttl", "manual"}
PRICE_SENSITIVE_VERDICTS = {
    "champion_changed",
    "champion_held",
    "conditional",
    "specialist_branch",
}
REQUIRED_REQUIREMENTS = {
    "category",
    "bundle",
    "budget_target",
    "budget_ceiling",
    "currency",
    "market",
    "priorities",
}
FORBIDDEN_KEYS = {
    "password",
    "passwd",
    "cookie",
    "cookies",
    "authorization",
    "authorization_header",
    "auth_header",
    "access_token",
    "refresh_token",
    "qr_token",
    "havana_iv_token",
    "api_key",
    "apikey",
    "client_secret",
    "private_key",
}


class StateError(ValueError):
    """Raised when a checkpoint operation is invalid."""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def read_json(path: Path) -> Dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            value = json.load(handle)
    except FileNotFoundError as exc:
        raise StateError(f"file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise StateError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise StateError(f"expected a JSON object in {path}")
    return value


def write_json_atomic(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, path)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def normalized_key(value: Any) -> str:
    return str(value).strip().lower().replace("-", "_").replace(" ", "_")


def reject_secrets(value: Any, location: str = "root") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = normalized_key(key)
            if normalized in FORBIDDEN_KEYS or normalized.endswith("_password"):
                raise StateError(f"secret-bearing key is not allowed at {location}.{key}")
            reject_secrets(child, f"{location}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            reject_secrets(child, f"{location}[{index}]")


def require_mapping(value: Any, field: str) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise StateError(f"{field} must be a JSON object")
    return dict(value)


def require_nonempty_mapping(value: Any, field: str) -> Dict[str, Any]:
    result = require_mapping(value, field)
    if not result:
        raise StateError(f"{field} must not be empty")
    return result


def require_choice(value: Any, field: str, choices: Iterable[str]) -> str:
    if not isinstance(value, str) or value not in choices:
        allowed = ", ".join(sorted(choices))
        raise StateError(f"{field} must be one of: {allowed}")
    return value


def require_nonempty_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise StateError(f"{field} must be a non-empty string")
    return value.strip()


def require_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise StateError(f"{field} must be a number")
    return float(value)


def require_string_list(value: Any, field: str, *, allow_empty: bool = False) -> list:
    if not isinstance(value, list) or (not allow_empty and not value):
        suffix = "" if allow_empty else " and must not be empty"
        raise StateError(f"{field} must be a JSON array of strings{suffix}")
    for index, item in enumerate(value):
        require_nonempty_string(item, f"{field}[{index}]")
    return list(value)


def require_iso_timestamp(value: Any, field: str) -> str:
    timestamp = require_nonempty_string(value, field)
    try:
        datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise StateError(f"{field} must be an ISO-8601 timestamp") from exc
    return timestamp


def validate_requirements(value: Any) -> Dict[str, Any]:
    requirements = require_nonempty_mapping(value, "requirements")
    missing = sorted(REQUIRED_REQUIREMENTS - requirements.keys())
    if missing:
        raise StateError(f"requirements missing fields: {', '.join(missing)}")
    for field in ("category", "bundle", "currency", "market"):
        require_nonempty_string(requirements.get(field), f"requirements.{field}")
    target = require_number(requirements.get("budget_target"), "requirements.budget_target")
    ceiling = require_number(
        requirements.get("budget_ceiling"), "requirements.budget_ceiling"
    )
    if target < 0 or ceiling < 0:
        raise StateError("budget values must be non-negative")
    if target > ceiling:
        raise StateError("requirements.budget_target must not exceed budget_ceiling")
    require_string_list(requirements.get("priorities"), "requirements.priorities")
    return requirements


def validate_price_policy(value: Any) -> Dict[str, Any]:
    policy = require_mapping(value, "price_policy")
    mode = require_choice(policy.get("mode"), "price_policy.mode", PRICE_POLICY_MODES)
    if mode == "ttl":
        ttl_hours = require_number(policy.get("ttl_hours"), "price_policy.ttl_hours")
        if ttl_hours <= 0:
            raise StateError("price_policy.ttl_hours must be greater than zero")
    return policy


def validate_run_limits(value: Any) -> Dict[str, Any]:
    limits = require_mapping(value, "run_limits")
    if "max_rounds" in limits:
        maximum = require_number(limits["max_rounds"], "run_limits.max_rounds")
        if maximum < 1 or not maximum.is_integer():
            raise StateError("run_limits.max_rounds must be a positive integer")
    if "convergence_rounds" in limits:
        convergence = require_number(
            limits["convergence_rounds"], "run_limits.convergence_rounds"
        )
        if convergence < 1 or not convergence.is_integer():
            raise StateError("run_limits.convergence_rounds must be a positive integer")
        if "max_rounds" in limits and convergence > float(limits["max_rounds"]):
            raise StateError("convergence_rounds must not exceed max_rounds")
    return limits


def canonical_candidate_key(challenger: Mapping[str, Any], bundle: str) -> str:
    identity = challenger.get("key") or challenger.get("name", "")
    raw = f"{identity}|{bundle}"
    normalized = unicodedata.normalize("NFKC", str(raw)).casefold()
    normalized = re.sub(r"[^\w]+", "-", normalized, flags=re.UNICODE).strip("-")
    if not normalized:
        raise StateError("challenger must yield a non-empty canonical key")
    return normalized


def canonical_name(value: Any) -> str:
    normalized = unicodedata.normalize("NFKC", str(value)).casefold()
    return re.sub(r"[^\w]+", "-", normalized, flags=re.UNICODE).strip("-")


def validate_anchor(anchor: Any, field: str) -> Dict[str, Any]:
    item = require_mapping(anchor, field)
    require_nonempty_string(item.get("source"), f"{field}.source")
    require_number(item.get("price"), f"{field}.price")
    if not item.get("id") and not item.get("url"):
        raise StateError(f"{field} must include id or url")
    if item.get("url") is not None:
        require_nonempty_string(item["url"], f"{field}.url")
    return item


def validate_subject_evidence(value: Any, field: str, *, require_anchors: bool) -> Dict[str, Any]:
    subject = require_mapping(value, field)
    require_nonempty_string(subject.get("name"), f"{field}.name")
    accepted = subject.get("accepted_anchors")
    rejected = subject.get("rejected_anchors")
    if not isinstance(accepted, list):
        raise StateError(f"{field}.accepted_anchors must be a JSON array")
    if not isinstance(rejected, list):
        raise StateError(f"{field}.rejected_anchors must be a JSON array")
    for index, anchor in enumerate(accepted):
        validate_anchor(anchor, f"{field}.accepted_anchors[{index}]")
    for index, anchor in enumerate(rejected):
        rejected_item = validate_anchor(anchor, f"{field}.rejected_anchors[{index}]")
        require_nonempty_string(
            rejected_item.get("reason"), f"{field}.rejected_anchors[{index}].reason"
        )
    healthy_range = subject.get("healthy_range")
    if healthy_range is not None:
        if not isinstance(healthy_range, list) or len(healthy_range) != 2:
            raise StateError(f"{field}.healthy_range must be [low, high] or null")
        low = require_number(healthy_range[0], f"{field}.healthy_range[0]")
        high = require_number(healthy_range[1], f"{field}.healthy_range[1]")
        if low > high:
            raise StateError(f"{field}.healthy_range lower bound exceeds upper bound")
    if require_anchors and (not accepted or healthy_range is None):
        raise StateError(f"{field} needs accepted anchors and a healthy_range")
    return subject


def validate_price_evidence(
    value: Any,
    requirements: Mapping[str, Any],
    verdict: str,
) -> Dict[str, Any]:
    evidence = require_mapping(value, "price_evidence")
    status = require_choice(
        evidence.get("status", "unset"), "price_evidence.status", PRICE_STATUSES
    )
    price_sensitive = verdict in PRICE_SENSITIVE_VERDICTS
    if price_sensitive and status != "fresh":
        raise StateError(f"verdict {verdict} requires fresh price evidence")
    if status != "fresh":
        return evidence

    require_iso_timestamp(evidence.get("fetched_at"), "price_evidence.fetched_at")
    currency = require_nonempty_string(
        evidence.get("currency"), "price_evidence.currency"
    )
    if currency != requirements.get("currency"):
        raise StateError("price_evidence.currency must match requirements.currency")
    require_string_list(evidence.get("queries"), "price_evidence.queries")
    subjects = require_mapping(evidence.get("subjects"), "price_evidence.subjects")
    for role in ("benchmark", "champion", "challenger"):
        if role not in subjects:
            raise StateError(f"price_evidence.subjects missing role: {role}")
        validate_subject_evidence(
            subjects[role],
            f"price_evidence.subjects.{role}",
            require_anchors=price_sensitive,
        )
    return evidence


def validate_price_roles(
    evidence: Mapping[str, Any],
    benchmark: Mapping[str, Any],
    champion: Mapping[str, Any],
    challenger: Mapping[str, Any],
    field: str = "price_evidence",
) -> None:
    if evidence.get("status") != "fresh":
        return
    subjects = evidence["subjects"]
    expected = {
        "benchmark": benchmark,
        "champion": champion,
        "challenger": challenger,
    }
    for role, product in expected.items():
        actual_name = subjects[role].get("name")
        if canonical_name(actual_name) != canonical_name(product.get("name")):
            raise StateError(f"{field}.subjects.{role}.name does not match its role")


def validate_state(state: Dict[str, Any]) -> None:
    if state.get("schema_version") != SCHEMA_VERSION:
        raise StateError(f"unsupported schema_version: {state.get('schema_version')!r}")
    require_choice(state.get("status"), "status", STATUSES)
    validate_requirements(state.get("requirements"))
    require_nonempty_mapping(state.get("benchmark"), "benchmark")
    initial_champion = require_nonempty_mapping(
        state.get("initial_champion"), "initial_champion"
    )
    require_nonempty_mapping(state.get("champion"), "champion")
    validate_price_policy(state.get("price_policy"))
    validate_run_limits(state.get("run_limits"))
    require_choice(
        state.get("price_evidence_status"), "price_evidence_status", PRICE_STATUSES
    )
    rounds = state.get("rounds")
    if not isinstance(rounds, list):
        raise StateError("rounds must be a JSON array")
    maximum = state["run_limits"].get("max_rounds")
    if maximum is not None and len(rounds) > int(maximum):
        raise StateError("round history exceeds run_limits.max_rounds")
    expected_champion = initial_champion
    derived_keys = []
    for index, record in enumerate(rounds, start=1):
        round_field = f"rounds[{index - 1}]"
        stored = require_mapping(record, round_field)
        if stored.get("round_number") != index:
            raise StateError(f"{round_field}.round_number must equal {index}")
        challenger = require_nonempty_mapping(
            stored.get("challenger"), f"{round_field}.challenger"
        )
        bundle = require_nonempty_string(
            stored.get("normalized_bundle"), f"{round_field}.normalized_bundle"
        )
        candidate_key = require_nonempty_string(
            stored.get("candidate_key"), f"{round_field}.candidate_key"
        )
        if candidate_key != canonical_candidate_key(challenger, bundle):
            raise StateError(f"{round_field}.candidate_key is not canonical")
        if candidate_key not in derived_keys:
            derived_keys.append(candidate_key)
        champion_before = require_nonempty_mapping(
            stored.get("champion_before"), f"{round_field}.champion_before"
        )
        if canonical_name(champion_before.get("name")) != canonical_name(
            expected_champion.get("name")
        ):
            raise StateError(f"{round_field}.champion_before breaks champion history")
        verdict = require_choice(
            stored.get("verdict"), f"{round_field}.verdict", VERDICTS
        )
        require_choice(
            stored.get("confidence"),
            f"{round_field}.confidence",
            CONFIDENCE_LEVELS,
        )
        stored_evidence = validate_price_evidence(
            stored.get("price_evidence", {}), state["requirements"], verdict
        )
        validate_price_roles(
            stored_evidence,
            state["benchmark"],
            champion_before,
            challenger,
            f"{round_field}.price_evidence",
        )
        for field in ("benchmark_comparison", "champion_comparison", "rationale"):
            require_nonempty_string(stored.get(field), f"{round_field}.{field}")
        require_mapping(stored.get("thresholds"), f"{round_field}.thresholds")
        require_string_list(
            stored.get("verification_questions"),
            f"{round_field}.verification_questions",
            allow_empty=True,
        )
        champion_after = require_nonempty_mapping(
            stored.get("champion_after"), f"{round_field}.champion_after"
        )
        if verdict == "champion_changed":
            if canonical_name(champion_after.get("name")) != canonical_name(
                challenger.get("name")
            ):
                raise StateError(
                    f"{round_field}.champion_after must be the challenger"
                )
        elif canonical_name(champion_after.get("name")) != canonical_name(
            champion_before.get("name")
        ):
            raise StateError(
                f"{round_field}.champion_after changed without champion_changed"
            )
        expected_champion = champion_after
    seen_candidate_keys = state.get("seen_candidate_keys")
    if not isinstance(seen_candidate_keys, list):
        raise StateError("seen_candidate_keys must be a JSON array")
    if len(seen_candidate_keys) != len(set(seen_candidate_keys)):
        raise StateError("seen_candidate_keys must not contain duplicates")
    if seen_candidate_keys != derived_keys:
        raise StateError("seen_candidate_keys does not match round history")
    if canonical_name(state["champion"].get("name")) != canonical_name(
        expected_champion.get("name")
    ):
        raise StateError("champion does not match the final round history")
    reject_secrets(state)


def create_state(config: Dict[str, Any]) -> Dict[str, Any]:
    reject_secrets(config)
    requirements = validate_requirements(config.get("requirements"))
    benchmark = config.get("benchmark", config.get("baseline"))
    benchmark = require_nonempty_mapping(benchmark, "benchmark")
    champion = require_nonempty_mapping(config.get("champion", benchmark), "champion")
    price_policy = validate_price_policy(
        config.get("price_policy", {"mode": "session-fresh"})
    )
    run_limits = validate_run_limits(config.get("run_limits", {}))
    now = utc_now()
    state = {
        "schema_version": SCHEMA_VERSION,
        "session_id": str(uuid.uuid4()),
        "created_at": now,
        "updated_at": now,
        "status": "active",
        "requirements": requirements,
        "benchmark": benchmark,
        "initial_champion": champion,
        "champion": champion,
        "price_policy": price_policy,
        "run_limits": run_limits,
        "price_evidence_status": "unset",
        "rounds": [],
        "seen_candidate_keys": [],
        "next_hypothesis": config.get("next_hypothesis"),
        "pause_reason": None,
        "completion_reason": None,
    }
    validate_state(state)
    return state


def append_round(state: Dict[str, Any], round_data: Dict[str, Any]) -> Dict[str, Any]:
    validate_state(state)
    reject_secrets(round_data)
    if state["status"] != "active":
        raise StateError("rounds can only be appended while status is active")

    max_rounds = state["run_limits"].get("max_rounds")
    if max_rounds is not None and len(state["rounds"]) >= int(max_rounds):
        raise StateError("run_limits.max_rounds has already been reached")

    challenger = require_nonempty_mapping(round_data.get("challenger"), "challenger")
    challenger_name = require_nonempty_string(challenger.get("name"), "challenger.name")
    normalized_bundle = require_nonempty_string(
        round_data.get("normalized_bundle"), "normalized_bundle"
    )
    candidate_key = canonical_candidate_key(challenger, normalized_bundle)
    if candidate_key in state["seen_candidate_keys"]:
        require_nonempty_string(round_data.get("recheck_reason"), "recheck_reason")
    champion_after = require_nonempty_mapping(
        round_data.get("champion_after"), "champion_after"
    )
    champion_after_name = require_nonempty_string(
        champion_after.get("name"), "champion_after.name"
    )
    verdict = require_choice(round_data.get("verdict"), "verdict", VERDICTS)
    confidence = require_choice(
        round_data.get("confidence"), "confidence", CONFIDENCE_LEVELS
    )
    evidence = validate_price_evidence(
        round_data.get("price_evidence", {}), state["requirements"], verdict
    )
    validate_price_roles(
        evidence, state["benchmark"], state["champion"], challenger
    )
    evidence_status = evidence.get("status", "unset")
    require_nonempty_string(
        round_data.get("benchmark_comparison"), "benchmark_comparison"
    )
    require_nonempty_string(
        round_data.get("champion_comparison"), "champion_comparison"
    )
    require_nonempty_string(round_data.get("rationale"), "rationale")
    require_mapping(round_data.get("thresholds"), "thresholds")
    require_string_list(
        round_data.get("verification_questions"),
        "verification_questions",
        allow_empty=True,
    )

    challenger_is_after = canonical_name(challenger_name) == canonical_name(
        champion_after_name
    )
    current_is_after = canonical_name(state["champion"].get("name", "")) == canonical_name(
        champion_after_name
    )
    if verdict == "champion_changed" and not challenger_is_after:
        raise StateError("champion_changed requires champion_after to be the challenger")
    if verdict != "champion_changed" and not current_is_after:
        raise StateError("champion_after must remain unchanged unless verdict is champion_changed")

    now = utc_now()
    stored_round = dict(round_data)
    stored_round.update(
        {
            "round_number": len(state["rounds"]) + 1,
            "completed_at": now,
            "challenger": challenger,
            "candidate_key": candidate_key,
            "normalized_bundle": normalized_bundle,
            "champion_before": state["champion"],
            "champion_after": champion_after,
            "verdict": verdict,
            "confidence": confidence,
            "price_evidence": evidence,
        }
    )
    state["rounds"].append(stored_round)
    if candidate_key not in state["seen_candidate_keys"]:
        state["seen_candidate_keys"].append(candidate_key)
    state["champion"] = champion_after
    state["price_evidence_status"] = evidence_status
    state["next_hypothesis"] = round_data.get("next_hypothesis")
    state["updated_at"] = now
    validate_state(state)
    return state


def load_state(path: Path) -> Dict[str, Any]:
    state = read_json(path)
    validate_state(state)
    return state


def state_summary(state: Dict[str, Any], state_path: Path) -> Dict[str, Any]:
    return {
        "state": str(state_path),
        "session_id": state["session_id"],
        "status": state["status"],
        "rounds_completed": len(state["rounds"]),
        "benchmark": state["benchmark"],
        "champion": state["champion"],
        "price_policy": state["price_policy"],
        "run_limits": state["run_limits"],
        "price_evidence_status": state["price_evidence_status"],
        "seen_candidates": len(state["seen_candidate_keys"]),
        "next_hypothesis": state.get("next_hypothesis"),
        "pause_reason": state.get("pause_reason"),
        "completion_reason": state.get("completion_reason"),
        "updated_at": state["updated_at"],
    }


def resume_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """Resume a paused state and invalidate retained live-price status."""
    validate_state(state)
    if state["status"] != "paused":
        raise StateError("only a paused tournament can be resumed")
    state["status"] = "active"
    state["pause_reason"] = None
    if state["price_evidence_status"] != "unset":
        state["price_evidence_status"] = "stale"
    state["updated_at"] = utc_now()
    validate_state(state)
    return state


def emit(value: Mapping[str, Any]) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def command_init(args: argparse.Namespace) -> None:
    state_path = Path(args.state).expanduser().resolve()
    if state_path.exists():
        raise StateError(f"refusing to overwrite existing state: {state_path}")
    state = create_state(read_json(Path(args.config).expanduser().resolve()))
    write_json_atomic(state_path, state)
    emit(state_summary(state, state_path))


def command_append(args: argparse.Namespace) -> None:
    state_path = Path(args.state).expanduser().resolve()
    state = load_state(state_path)
    state = append_round(state, read_json(Path(args.round).expanduser().resolve()))
    write_json_atomic(state_path, state)
    emit(state_summary(state, state_path))


def command_status(args: argparse.Namespace) -> None:
    state_path = Path(args.state).expanduser().resolve()
    emit(state_summary(load_state(state_path), state_path))


def command_pause(args: argparse.Namespace) -> None:
    state_path = Path(args.state).expanduser().resolve()
    state = load_state(state_path)
    if state["status"] != "active":
        raise StateError("only an active tournament can be paused")
    state["status"] = "paused"
    state["pause_reason"] = args.reason
    state["updated_at"] = utc_now()
    write_json_atomic(state_path, state)
    emit(state_summary(state, state_path))


def command_resume(args: argparse.Namespace) -> None:
    state_path = Path(args.state).expanduser().resolve()
    state = resume_state(load_state(state_path))
    write_json_atomic(state_path, state)
    emit(state_summary(state, state_path))


def command_finish(args: argparse.Namespace) -> None:
    state_path = Path(args.state).expanduser().resolve()
    state = load_state(state_path)
    if state["status"] == "complete":
        raise StateError("tournament is already complete")
    state["status"] = "complete"
    state["completion_reason"] = args.reason
    state["pause_reason"] = None
    state["updated_at"] = utc_now()
    write_json_atomic(state_path, state)
    emit(state_summary(state, state_path))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage resumable find-best-value tournament checkpoints."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="initialize a new checkpoint")
    init_parser.add_argument("--state", required=True, help="output state JSON path")
    init_parser.add_argument("--config", required=True, help="run configuration JSON")
    init_parser.set_defaults(handler=command_init)

    append_parser = subparsers.add_parser("append", help="append one completed round")
    append_parser.add_argument("--state", required=True, help="state JSON path")
    append_parser.add_argument("--round", required=True, help="completed round JSON")
    append_parser.set_defaults(handler=command_append)

    status_parser = subparsers.add_parser("status", help="show a compact checkpoint summary")
    status_parser.add_argument("--state", required=True, help="state JSON path")
    status_parser.set_defaults(handler=command_status)

    pause_parser = subparsers.add_parser("pause", help="pause an active tournament")
    pause_parser.add_argument("--state", required=True, help="state JSON path")
    pause_parser.add_argument("--reason", required=True, help="why the run paused")
    pause_parser.set_defaults(handler=command_pause)

    resume_parser = subparsers.add_parser("resume", help="resume a paused tournament")
    resume_parser.add_argument("--state", required=True, help="state JSON path")
    resume_parser.set_defaults(handler=command_resume)

    finish_parser = subparsers.add_parser("finish", help="mark a tournament complete")
    finish_parser.add_argument("--state", required=True, help="state JSON path")
    finish_parser.add_argument("--reason", required=True, help="completion reason")
    finish_parser.set_defaults(handler=command_finish)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.handler(args)
    except StateError as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
