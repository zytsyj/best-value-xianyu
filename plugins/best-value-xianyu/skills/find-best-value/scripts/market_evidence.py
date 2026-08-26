#!/usr/bin/env python3
"""Normalize adapter JSON and apply explicit, auditable marketplace rules."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import tempfile
import unicodedata
from pathlib import Path
from statistics import median
from typing import Any, Dict, Iterable, Mapping, Optional, Tuple


class EvidenceError(ValueError):
    """Raised when market evidence or its rules are invalid."""


def read_json(path: str) -> Dict[str, Any]:
    if path == "-":
        value = json.load(__import__("sys").stdin)
    else:
        try:
            with Path(path).expanduser().open("r", encoding="utf-8") as handle:
                value = json.load(handle)
        except FileNotFoundError as exc:
            raise EvidenceError(f"file not found: {path}") from exc
        except json.JSONDecodeError as exc:
            raise EvidenceError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise EvidenceError(f"expected a JSON object in {path}")
    return value


def write_json(path: Optional[str], value: Mapping[str, Any]) -> None:
    if not path or path == "-":
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return
    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, target)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def normalized_text(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return re.sub(r"[^\w]+", "", text, flags=re.UNICODE)


def number(value: Any, field: str, default: Optional[float] = None) -> float:
    if value is None and default is not None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise EvidenceError(f"{field} must be a number")
    result = float(value)
    if not math.isfinite(result):
        raise EvidenceError(f"{field} must be finite")
    return result


def string_list(value: Any, field: str) -> list:
    if not isinstance(value, list):
        raise EvidenceError(f"{field} must be a JSON array")
    result = []
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            raise EvidenceError(f"{field}[{index}] must be a non-empty string")
        result.append(item.strip())
    return result


def validate_rules(value: Dict[str, Any]) -> Dict[str, Any]:
    rules = dict(value)
    required_groups = rules.get("required_groups", [])
    if not isinstance(required_groups, list):
        raise EvidenceError("required_groups must be a JSON array")
    for index, group in enumerate(required_groups):
        aliases = string_list(group, f"required_groups[{index}]")
        if not aliases:
            raise EvidenceError(f"required_groups[{index}] must not be empty")
    reject_terms = rules.get("reject_terms", {})
    if not isinstance(reject_terms, dict):
        raise EvidenceError("reject_terms must be a JSON object")
    for reason, terms in reject_terms.items():
        if not isinstance(reason, str) or not reason.strip():
            raise EvidenceError("reject_terms reason keys must be non-empty strings")
        string_list(terms, f"reject_terms.{reason}")
    if "min_effective_price" in rules:
        number(rules["min_effective_price"], "min_effective_price")
    if "max_effective_price" in rules:
        number(rules["max_effective_price"], "max_effective_price")
    if (
        "min_effective_price" in rules
        and "max_effective_price" in rules
        and rules["min_effective_price"] > rules["max_effective_price"]
    ):
        raise EvidenceError("min_effective_price must not exceed max_effective_price")
    return rules


def duplicate_key(source: str, item: Mapping[str, Any]) -> Tuple[str, str]:
    identity = item.get("id") or item.get("url")
    if identity:
        return source, str(identity)
    fallback = f"{normalized_text(item.get('title'))}|{item.get('price')}"
    return source, fallback


def match_required_groups(text: str, groups: Iterable[Iterable[str]]) -> list:
    missing = []
    for group in groups:
        aliases = list(group)
        if not any(normalized_text(alias) in text for alias in aliases):
            missing.append(aliases)
    return missing


def matched_reject_reasons(text: str, reject_terms: Mapping[str, Iterable[str]]) -> list:
    reasons = []
    for reason, terms in reject_terms.items():
        matched = [term for term in terms if normalized_text(term) in text]
        if matched:
            reasons.append({"reason": reason, "matched_terms": matched})
    return reasons


def range_summary(prices: list) -> Optional[Dict[str, Any]]:
    if not prices:
        return None
    ordered = sorted(prices)
    result = {
        "min": ordered[0],
        "median": median(ordered),
        "max": ordered[-1],
        "sample_size": len(ordered),
    }
    if len(ordered) < 3:
        result["warning"] = "too few rule-passed samples for a reliable market range"
    return result


def normalize_market(adapter: Dict[str, Any], rules_value: Dict[str, Any]) -> Dict[str, Any]:
    rules = validate_rules(rules_value)
    source = adapter.get("source")
    query = adapter.get("query")
    fetched_at = adapter.get("fetched_at")
    currency = adapter.get("currency")
    if not isinstance(source, str) or not source.strip():
        raise EvidenceError("adapter.source must be a non-empty string")
    if not isinstance(query, str) or not query.strip():
        raise EvidenceError("adapter.query must be a non-empty string")
    if not isinstance(fetched_at, str) or not fetched_at.strip():
        raise EvidenceError("adapter.fetched_at must be a non-empty timestamp")
    if not isinstance(currency, str) or not currency.strip():
        raise EvidenceError("adapter.currency must be a non-empty string")
    if rules.get("currency") and currency != rules["currency"]:
        raise EvidenceError("adapter currency does not match rules currency")
    items = adapter.get("items")
    if not isinstance(items, list):
        raise EvidenceError("adapter.items must be a JSON array")

    passed = []
    rejected = []
    duplicates = []
    seen = set()
    observed_prices = []

    for index, raw_item in enumerate(items):
        if not isinstance(raw_item, dict):
            rejected.append({"index": index, "reasons": [{"reason": "invalid_item"}]})
            continue
        item = dict(raw_item)
        try:
            listed_price = number(item.get("price"), f"items[{index}].price")
            shipping = number(item.get("shipping"), f"items[{index}].shipping", 0.0)
            mandatory_cost = number(
                item.get("mandatory_cost"), f"items[{index}].mandatory_cost", 0.0
            )
        except EvidenceError as exc:
            rejected.append(
                {"index": index, "item": item, "reasons": [{"reason": str(exc)}]}
            )
            continue
        effective_price = listed_price + shipping + mandatory_cost
        item["effective_price"] = effective_price
        observed_prices.append(effective_price)

        key = duplicate_key(source, item)
        if key in seen:
            duplicates.append(
                {"index": index, "item": item, "reason": "duplicate_source_identity"}
            )
            continue
        seen.add(key)

        searchable = normalized_text(
            f"{item.get('title', '')} {item.get('description', '')}"
        )
        reasons = []
        missing_groups = match_required_groups(
            searchable, rules.get("required_groups", [])
        )
        if missing_groups:
            reasons.append(
                {"reason": "missing_required_group", "groups": missing_groups}
            )
        reasons.extend(
            matched_reject_reasons(searchable, rules.get("reject_terms", {}))
        )
        minimum = rules.get("min_effective_price")
        maximum = rules.get("max_effective_price")
        if minimum is not None and effective_price < minimum:
            reasons.append({"reason": "below_min_effective_price", "limit": minimum})
        if maximum is not None and effective_price > maximum:
            reasons.append({"reason": "above_max_effective_price", "limit": maximum})

        record = {"index": index, "item": item}
        if reasons:
            record["reasons"] = reasons
            rejected.append(record)
        else:
            passed.append(record)

    passed_prices = [record["item"]["effective_price"] for record in passed]
    return {
        "source": source,
        "query": query,
        "fetched_at": fetched_at,
        "currency": currency,
        "rules": rules,
        "summary": {
            "input_items": len(items),
            "rule_passed": len(passed),
            "rejected": len(rejected),
            "duplicates": len(duplicates),
            "observed_prices": range_summary(observed_prices),
            "rule_passed_prices": range_summary(passed_prices),
            "review_required": True,
            "review_note": (
                "Rule-passed listings are not automatically healthy comparable anchors; "
                "review configuration, condition, seller evidence, and contradictions."
            ),
        },
        "passed": passed,
        "rejected": rejected,
        "duplicates": duplicates,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Normalize market adapter JSON with explicit auditable rules."
    )
    parser.add_argument("--input", required=True, help="adapter JSON path or - for stdin")
    parser.add_argument("--rules", required=True, help="normalization rules JSON path")
    parser.add_argument("--output", help="report JSON path; omit or use - for stdout")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        report = normalize_market(read_json(args.input), read_json(args.rules))
        write_json(args.output, report)
    except EvidenceError as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
