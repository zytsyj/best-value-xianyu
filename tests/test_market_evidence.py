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
    / "market_evidence.py"
)
SPEC = importlib.util.spec_from_file_location("market_evidence", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class MarketEvidenceTests(unittest.TestCase):
    def adapter(self):
        return {
            "source": "fixture-market",
            "query": "NX300M 18-55 kit",
            "fetched_at": "2026-08-26T00:00:00+08:00",
            "currency": "CNY",
            "items": [
                {
                    "id": "healthy-1",
                    "title": "Samsung NX300M with 18-55 OIS kit",
                    "description": "Normal functions and clean lens",
                    "price": 950,
                    "shipping": 10,
                },
                {
                    "id": "healthy-1",
                    "title": "Duplicate NX300M 18-55",
                    "price": 950,
                },
                {
                    "id": "broken-1",
                    "title": "NX300M 18-55 broken lens for parts",
                    "price": 650,
                },
                {
                    "id": "body-1",
                    "title": "NX300M body only",
                    "price": 700,
                },
            ],
        }

    def rules(self):
        return {
            "currency": "CNY",
            "required_groups": [["NX300M"], ["18-55", "1855"]],
            "reject_terms": {
                "broken": ["broken", "for parts"],
                "body_only": ["body only"],
            },
            "min_effective_price": 500,
            "max_effective_price": 1300,
        }

    def test_normalizes_deduplicates_and_rejects(self):
        report = MODULE.normalize_market(self.adapter(), self.rules())
        self.assertEqual(report["summary"]["input_items"], 4)
        self.assertEqual(report["summary"]["rule_passed"], 1)
        self.assertEqual(report["summary"]["duplicates"], 1)
        self.assertEqual(report["summary"]["rejected"], 2)
        self.assertEqual(report["passed"][0]["item"]["effective_price"], 960)
        self.assertTrue(report["summary"]["review_required"])

    def test_currency_mismatch_is_rejected(self):
        rules = self.rules()
        rules["currency"] = "USD"
        with self.assertRaisesRegex(MODULE.EvidenceError, "currency"):
            MODULE.normalize_market(self.adapter(), rules)

    def test_sparse_samples_are_labeled(self):
        report = MODULE.normalize_market(self.adapter(), self.rules())
        summary = report["summary"]["rule_passed_prices"]
        self.assertIn("too few", summary["warning"])


if __name__ == "__main__":
    unittest.main()
