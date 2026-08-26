from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = (
    Path(__file__).parents[1]
    / "plugins"
    / "best-value-xianyu"
    / "skills"
    / "find-best-value"
    / "scripts"
    / "tournament_state.py"
)
SPEC = importlib.util.spec_from_file_location("tournament_state", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class TournamentStateTests(unittest.TestCase):
    def config(self):
        return {
            "requirements": {
                "category": "used camera kit",
                "bundle": "body, autofocus kit lens, battery, charger",
                "budget_target": 1000,
                "budget_ceiling": 1300,
                "currency": "CNY",
                "market": "Mainland China used market",
                "priorities": ["photography", "portrait", "handling"],
            },
            "benchmark": {"name": "Sony A5000 + 16-50 OSS"},
            "price_policy": {"mode": "always-refresh"},
            "run_limits": {"max_rounds": 3},
        }

    def round_data(self):
        return {
            "challenger": {"name": "Samsung NX300M + 18-55 OIS"},
            "normalized_bundle": "body, lens, battery, charger",
            "price_evidence": {
                "status": "fresh",
                "fetched_at": "2026-08-26T00:00:00+08:00",
                "currency": "CNY",
                "queries": ["A5000 16-50", "NX300M 18-55"],
                "subjects": {
                    "benchmark": {
                        "name": "Sony A5000 + 16-50 OSS",
                        "healthy_range": [1050, 1200],
                        "accepted_anchors": [
                            {"source": "fixture", "id": "a5000-1", "price": 1100}
                        ],
                        "rejected_anchors": [],
                    },
                    "champion": {
                        "name": "Sony A5000 + 16-50 OSS",
                        "healthy_range": [1050, 1200],
                        "accepted_anchors": [
                            {"source": "fixture", "id": "a5000-1", "price": 1100}
                        ],
                        "rejected_anchors": [],
                    },
                    "challenger": {
                        "name": "Samsung NX300M + 18-55 OIS",
                        "healthy_range": [900, 1000],
                        "accepted_anchors": [
                            {"source": "fixture", "id": "nx300m-1", "price": 950}
                        ],
                        "rejected_anchors": [
                            {
                                "source": "fixture",
                                "id": "nx300m-broken",
                                "price": 650,
                                "reason": "broken lens",
                            }
                        ],
                    },
                },
            },
            "benchmark_comparison": "better handling for less money",
            "champion_comparison": "wins this round",
            "rationale": "The challenger preserves image quality and costs less.",
            "verdict": "champion_changed",
            "confidence": "medium",
            "champion_after": {"name": "Samsung NX300M + 18-55 OIS"},
            "thresholds": {"buy_at_or_below": 1000, "walk_away_above": 1150},
            "verification_questions": ["Does either control dial skip values?"],
            "next_hypothesis": "test an EVF and IBIS alternative",
        }

    def test_create_and_append_round(self):
        state = MODULE.create_state(self.config())
        self.assertEqual(state["champion"], self.config()["benchmark"])
        updated = MODULE.append_round(state, self.round_data())
        self.assertEqual(len(updated["rounds"]), 1)
        self.assertEqual(updated["rounds"][0]["round_number"], 1)
        self.assertEqual(
            updated["rounds"][0]["champion_before"], self.config()["benchmark"]
        )
        self.assertEqual(updated["champion"], self.round_data()["champion_after"])
        self.assertEqual(updated["price_evidence_status"], "fresh")

    def test_atomic_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "run.json"
            state = MODULE.create_state(self.config())
            MODULE.write_json_atomic(path, state)
            self.assertEqual(MODULE.load_state(path)["session_id"], state["session_id"])

    def test_reject_secret_bearing_key(self):
        config = self.config()
        config["source"] = {"cookie": "secret"}
        with self.assertRaisesRegex(MODULE.StateError, "secret-bearing key"):
            MODULE.create_state(config)

    def test_invalid_verdict_is_rejected(self):
        state = MODULE.create_state(self.config())
        round_data = self.round_data()
        round_data["verdict"] = "definitely_best"
        with self.assertRaisesRegex(MODULE.StateError, "verdict must be one of"):
            MODULE.append_round(state, round_data)

    def test_price_sensitive_verdict_rejects_stale_evidence(self):
        state = MODULE.create_state(self.config())
        round_data = self.round_data()
        round_data["price_evidence"] = {"status": "stale"}
        with self.assertRaisesRegex(MODULE.StateError, "requires fresh price evidence"):
            MODULE.append_round(state, round_data)

    def test_duplicate_candidate_requires_recheck_reason(self):
        state = MODULE.append_round(
            MODULE.create_state(self.config()), self.round_data()
        )
        duplicate = self.round_data()
        duplicate["verdict"] = "champion_held"
        duplicate["champion_after"] = {"name": "Samsung NX300M + 18-55 OIS"}
        duplicate["price_evidence"]["subjects"]["champion"] = {
            "name": "Samsung NX300M + 18-55 OIS",
            "healthy_range": [900, 1000],
            "accepted_anchors": [
                {"source": "fixture", "id": "nx300m-1", "price": 950}
            ],
            "rejected_anchors": [],
        }
        with self.assertRaisesRegex(MODULE.StateError, "recheck_reason"):
            MODULE.append_round(state, duplicate)

        duplicate["recheck_reason"] = "A newly posted listing changed the market range."
        updated = MODULE.append_round(state, duplicate)
        self.assertEqual(len(updated["rounds"]), 2)
        self.assertEqual(len(updated["seen_candidate_keys"]), 1)

    def test_incomplete_run_contract_is_rejected(self):
        config = self.config()
        del config["requirements"]["bundle"]
        with self.assertRaisesRegex(MODULE.StateError, "requirements missing fields"):
            MODULE.create_state(config)

    def test_resume_marks_existing_prices_stale(self):
        state = MODULE.append_round(
            MODULE.create_state(self.config()), self.round_data()
        )
        state["status"] = "paused"
        state["pause_reason"] = "overnight pause"
        self.assertEqual(state["price_evidence_status"], "fresh")
        resumed = MODULE.resume_state(state)
        self.assertEqual(resumed["status"], "active")
        self.assertEqual(resumed["price_evidence_status"], "stale")
        self.assertIsNone(resumed["pause_reason"])

    def test_config_accepts_legacy_baseline_key(self):
        config = self.config()
        config["baseline"] = config.pop("benchmark")
        state = MODULE.create_state(config)
        self.assertEqual(state["benchmark"]["name"], "Sony A5000 + 16-50 OSS")

    def test_cli_full_lifecycle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "config.json"
            round_path = root / "round.json"
            state_path = root / "run.json"
            config_path.write_text(
                json.dumps(self.config(), ensure_ascii=False), encoding="utf-8"
            )
            round_path.write_text(
                json.dumps(self.round_data(), ensure_ascii=False), encoding="utf-8"
            )

            def run(*arguments):
                completed = subprocess.run(
                    [sys.executable, str(SCRIPT), *arguments],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                return json.loads(completed.stdout)

            initialized = run(
                "init", "--state", str(state_path), "--config", str(config_path)
            )
            self.assertEqual(initialized["rounds_completed"], 0)

            appended = run(
                "append", "--state", str(state_path), "--round", str(round_path)
            )
            self.assertEqual(appended["rounds_completed"], 1)
            self.assertEqual(
                appended["champion"]["name"], "Samsung NX300M + 18-55 OIS"
            )

            paused = run(
                "pause",
                "--state",
                str(state_path),
                "--reason",
                "overnight pause",
            )
            self.assertEqual(paused["status"], "paused")

            resumed = run("resume", "--state", str(state_path))
            self.assertEqual(resumed["status"], "active")
            self.assertEqual(resumed["price_evidence_status"], "stale")

            finished = run(
                "finish",
                "--state",
                str(state_path),
                "--reason",
                "requested round completed",
            )
            self.assertEqual(finished["status"], "complete")


if __name__ == "__main__":
    unittest.main()
