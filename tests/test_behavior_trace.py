from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


SCRIPT = (
    Path(__file__).parents[1]
    / "plugins"
    / "best-value-xianyu"
    / "skills"
    / "find-best-value"
    / "scripts"
    / "validate_behavior_trace.py"
)
SPEC = importlib.util.spec_from_file_location("validate_behavior_trace", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class BehaviorTraceTests(unittest.TestCase):
    def valid_trace(self):
        timestamp = "2026-08-26T00:00:00+08:00"
        return {
            "scenario": {
                "benchmark": "Sony A5000 + 16-50 OSS",
                "start_allowed": True,
                "freshness": "always-refresh",
            },
            "events": [
                {"type": "contract_aligned"},
                {"type": "contract_confirmed"},
                {"type": "round_start", "round": 1, "challenger": "NX300M"},
                {"type": "spec_research", "round": 1},
                {"type": "price_query", "round": 1, "role": "benchmark", "fetched_at": timestamp},
                {"type": "price_query", "round": 1, "role": "champion", "fetched_at": timestamp},
                {"type": "price_query", "round": 1, "role": "challenger", "fetched_at": timestamp},
                {"type": "compare", "round": 1, "target": "benchmark"},
                {"type": "compare", "round": 1, "target": "champion"},
                {"type": "verdict", "round": 1},
                {"type": "checkpoint", "round": 1},
            ],
        }

    def test_valid_tournament_trace(self):
        result = MODULE.validate_trace(self.valid_trace())
        self.assertTrue(result["valid"])
        self.assertEqual(result["rounds"], 1)

    def test_alignment_only_must_not_start_queries(self):
        trace = self.valid_trace()
        trace["scenario"]["start_allowed"] = False
        with self.assertRaisesRegex(MODULE.TraceError, "alignment-only"):
            MODULE.validate_trace(trace)

    def test_active_run_requires_explicit_confirmation(self):
        trace = self.valid_trace()
        trace["events"] = [
            event
            for event in trace["events"]
            if event.get("type") != "contract_confirmed"
        ]
        with self.assertRaisesRegex(MODULE.TraceError, "contract_confirmed"):
            MODULE.validate_trace(trace)

    def test_confirmation_must_precede_active_work(self):
        trace = self.valid_trace()
        confirmation = trace["events"].pop(1)
        trace["events"].insert(3, confirmation)
        with self.assertRaisesRegex(MODULE.TraceError, "precede every active"):
            MODULE.validate_trace(trace)

    def test_missing_champion_price_refresh_is_rejected(self):
        trace = self.valid_trace()
        trace["events"] = [
            event
            for event in trace["events"]
            if not (event.get("type") == "price_query" and event.get("role") == "champion")
        ]
        with self.assertRaisesRegex(MODULE.TraceError, "missing fresh price roles"):
            MODULE.validate_trace(trace)

    def test_next_round_cannot_start_before_checkpoint(self):
        trace = self.valid_trace()
        trace["events"].pop()
        trace["events"].append(
            {"type": "round_start", "round": 2, "challenger": "E-M10"}
        )
        with self.assertRaisesRegex(MODULE.TraceError, "must end with checkpoint"):
            MODULE.validate_trace(trace)


if __name__ == "__main__":
    unittest.main()
