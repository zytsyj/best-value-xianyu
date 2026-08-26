import copy
import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate_integration_trace.py"
FIXTURE = ROOT / "evals" / "camera-xianyu-integration.json"
SPEC = importlib.util.spec_from_file_location("validate_integration_trace", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class IntegrationTraceTests(unittest.TestCase):
    def trace(self):
        return json.loads(FIXTURE.read_text(encoding="utf-8"))

    def test_equal_benchmark_and_champion_reuse_snapshot(self):
        result = MODULE.validate_trace(self.trace())
        self.assertTrue(result["valid"])
        self.assertEqual(result["physical_searches"], 2)

    def test_duplicate_physical_search_is_rejected(self):
        trace = self.trace()
        duplicate = copy.deepcopy(trace["events"][4])
        duplicate["snapshot_id"] = "duplicate"
        trace["events"].insert(5, duplicate)
        with self.assertRaisesRegex(MODULE.IntegrationTraceError, "repeated"):
            MODULE.validate_trace(trace)

    def test_alignment_only_never_checks_login(self):
        trace = {
            "scenario": {"start_allowed": False, "freshness": "always-refresh"},
            "events": [{"type": "contract_aligned"}, {"type": "note"}],
        }
        result = MODULE.validate_trace(trace)
        self.assertTrue(result["alignment_only"])


if __name__ == "__main__":
    unittest.main()
