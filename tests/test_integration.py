import asyncio
import importlib.util
import sys
import unittest
from contextlib import asynccontextmanager
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "best-value-xianyu"
FIND_SKILL = PLUGIN / "skills" / "find-best-value"
sys.path.insert(0, str(PLUGIN))

from xianyu_adapter import XianyuAdapter  # noqa: E402


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


MARKET = load_module("integrated_market", FIND_SKILL / "scripts" / "market_evidence.py")
STATE = load_module("integrated_state", FIND_SKILL / "scripts" / "tournament_state.py")


class FakeGate:
    @asynccontextmanager
    async def slot(self):
        yield


class FakeBackend:
    async def probe_login(self):
        return {"logged_in": True, "login_expired": False}

    def filters(self, arguments):
        return arguments

    async def search_page(self, keyword, page, filters):
        return [
            {
                "商品标题": "三星 NX300M 18-55 OIS 套机 功能正常",
                "当前售价": "950",
                "商品链接": "https://www.goofish.com/item?id=101",
                "发货地区": "上海",
            },
            {
                "商品标题": "NX300M 搭配 18-55 镜头 电池充电器齐全",
                "当前售价": "990",
                "商品链接": "https://www.goofish.com/item?id=102",
                "发货地区": "杭州",
            },
            {
                "商品标题": "高价回收 NX300M 18-55 相机",
                "当前售价": "888",
                "商品链接": "https://www.goofish.com/item?id=103",
                "发货地区": "全国",
            },
        ]


class IntegrationTests(unittest.TestCase):
    def test_xianyu_evidence_flows_into_tournament_state(self):
        adapter = XianyuAdapter(backend=FakeBackend(), gate=FakeGate())
        snapshot = asyncio.run(
            adapter.search({"keyword": "NX300M 18-55 套机", "pages": 1})
        )
        report = MARKET.normalize_market(
            snapshot,
            {
                "currency": "CNY",
                "required_groups": [["NX300M"], ["18-55", "1855"]],
                "reject_terms": {"recycling_ad": ["回收"]},
                "min_effective_price": 500,
                "max_effective_price": 1300,
            },
        )
        self.assertEqual(report["summary"]["rule_passed"], 2)
        self.assertEqual(report["summary"]["rejected"], 1)

        benchmark_subject = {
            "name": "Sony A5000 + 16-50 OSS",
            "healthy_range": [1050, 1200],
            "accepted_anchors": [
                {"source": "fixture", "id": "a5000-1", "price": 1100}
            ],
            "rejected_anchors": [],
        }
        passed = [record["item"] for record in report["passed"]]
        rejected = report["rejected"]
        challenger_subject = {
            "name": "Samsung NX300M + 18-55 OIS",
            "healthy_range": [950, 990],
            "accepted_anchors": [
                {"source": "xianyu", "id": item["id"], "url": item["url"], "price": item["price"]}
                for item in passed
            ],
            "rejected_anchors": [
                {
                    "source": "xianyu",
                    "id": entry["item"]["id"],
                    "price": entry["item"]["price"],
                    "reason": entry["reasons"][0]["reason"],
                }
                for entry in rejected
            ],
        }
        config = {
            "requirements": {
                "category": "used camera kit",
                "bundle": "body, autofocus kit lens, battery, charger",
                "budget_target": 1000,
                "budget_ceiling": 1300,
                "currency": "CNY",
                "market": "Mainland China Xianyu",
                "priorities": ["photography", "portrait", "handling"],
            },
            "benchmark": {"name": "Sony A5000 + 16-50 OSS"},
            "price_policy": {"mode": "always-refresh"},
            "run_limits": {"max_rounds": 150},
        }
        state = STATE.create_state(config)
        updated = STATE.append_round(
            state,
            {
                "challenger": {"name": "Samsung NX300M + 18-55 OIS"},
                "normalized_bundle": "body, 18-55 lens, battery, charger",
                "price_evidence": {
                    "status": "fresh",
                    "fetched_at": snapshot["fetched_at"],
                    "currency": "CNY",
                    "queries": ["A5000 16-50 套机", snapshot["query"]],
                    "subjects": {
                        "benchmark": benchmark_subject,
                        "champion": benchmark_subject,
                        "challenger": challenger_subject,
                    },
                },
                "benchmark_comparison": "challenger costs less and adds direct controls",
                "champion_comparison": "challenger wins this round",
                "rationale": "fresh normalized evidence supports the lower healthy range",
                "verdict": "champion_changed",
                "confidence": "medium",
                "champion_after": {"name": "Samsung NX300M + 18-55 OIS"},
                "thresholds": {"buy_at_or_below": 1000, "walk_away_above": 1150},
                "verification_questions": ["Does the control dial skip values?"],
                "next_hypothesis": "test an EVF and IBIS alternative",
            },
        )
        self.assertEqual(len(updated["rounds"]), 1)
        self.assertEqual(updated["champion"]["name"], "Samsung NX300M + 18-55 OIS")


if __name__ == "__main__":
    unittest.main()
