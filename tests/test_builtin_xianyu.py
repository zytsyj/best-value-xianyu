import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path


PLUGIN_DIR = Path(__file__).resolve().parents[1] / "plugins" / "best-value-xianyu"
sys.path.insert(0, str(PLUGIN_DIR))

from builtin_xianyu import (  # noqa: E402
    BuiltinXianyuBackend,
    normalized_saved_cookies,
    save_browser_cookies,
    secure_read_json,
    secure_write_json,
)


class BuiltinXianyuTests(unittest.TestCase):
    def test_private_session_is_atomic_and_owner_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state" / "session.json"
            secure_write_json(path, {"cookies": []})
            self.assertEqual(secure_read_json(path), {"cookies": []})
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)

    def test_insecure_owned_session_is_repaired(self):
        if os.name == "nt":
            self.skipTest("POSIX permission check")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "session.json"
            path.write_text(json.dumps({"cookies": {"unb": "private"}}))
            path.chmod(0o644)
            payload = secure_read_json(path)
            self.assertIn("cookies", payload)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_legacy_cookie_header_normalizes_without_identity_fields(self):
        cookies = normalized_saved_cookies(
            {
                "cookies": "unb=123; cookie2=secret; _m_h5_tk=token_1",
                "user_id": "must-not-copy",
                "user": {"name": "must-not-copy"},
            }
        )
        self.assertEqual({item["name"] for item in cookies}, {"unb", "cookie2", "_m_h5_tk"})
        self.assertTrue(all(item["domain"] == ".goofish.com" for item in cookies))

    def test_browser_cookie_save_filters_foreign_domains(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "session.json"
            count = save_browser_cookies(
                path,
                [
                    {"name": "unb", "value": "1", "domain": ".goofish.com"},
                    {"name": "evil", "value": "2", "domain": ".example.com"},
                ],
            )
            payload = secure_read_json(path)
            self.assertEqual(count, 1)
            self.assertEqual([item["name"] for item in payload["cookies"]], ["unb"])

    def test_saved_foreign_cookie_is_not_promoted_to_goofish(self):
        cookies = normalized_saved_cookies(
            {
                "cookies": [
                    {"name": "unb", "value": "1", "domain": ".goofish.com"},
                    {"name": "foreign", "value": "secret", "domain": ".example.com"},
                ]
            }
        )
        self.assertEqual([item["name"] for item in cookies], ["unb"])

    def test_search_payload_is_small_and_deterministic(self):
        payload = BuiltinXianyuBackend._search_payload(
            "NX300M 套机",
            1,
            {
                "sort": "newest",
                "min_price": 700,
                "max_price": 1300,
                "city": "深圳",
                "publish_days": 30,
            },
        )
        self.assertEqual(payload["rowsPerPage"], 30)
        self.assertEqual(payload["sortField"], "create")
        self.assertIn("priceRange:700,1300", payload["propValueStr"]["searchFilter"])
        self.assertIn("深圳", payload["extraFilterValue"])

    def test_result_parser_keeps_only_market_fields(self):
        payload = {
            "data": {
                "resultList": [
                    {
                        "data": {
                            "item": {
                                "main": {
                                    "exContent": {
                                        "title": "相机套机",
                                        "price": [{"text": "当前价"}, {"text": "¥999"}],
                                        "area": "上海",
                                        "userNickName": "must-not-leak",
                                    },
                                    "targetUrl": "fleamarket://item?id=123&secret=x",
                                    "clickParam": {"args": {"publishTime": "1700000000000"}},
                                }
                            }
                        }
                    }
                ]
            }
        }
        items = BuiltinXianyuBackend._parse_results(payload)
        self.assertEqual(items[0]["商品链接"], "https://www.goofish.com/item?id=123")
        self.assertEqual(items[0]["当前售价"], "¥999")
        self.assertNotIn("卖家昵称", items[0])


if __name__ == "__main__":
    unittest.main()
