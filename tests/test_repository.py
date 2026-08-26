import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "best-value-xianyu"


class RepositoryTests(unittest.TestCase):
    def test_marketplace_is_one_install(self):
        market = json.loads(
            (ROOT / ".agents" / "plugins" / "marketplace.json").read_text()
        )
        self.assertEqual(market["name"], "zytsyj-best-value")
        self.assertEqual(len(market["plugins"]), 1)
        self.assertEqual(market["plugins"][0]["name"], "best-value-xianyu")

    def test_plugin_contains_three_cooperating_skills(self):
        names = {
            path.parent.name for path in (PLUGIN / "skills").glob("*/SKILL.md")
        }
        self.assertEqual(
            names, {"best-value-xianyu", "find-best-value", "xianyu-price-source"}
        )

    def test_manifest_and_mcp_are_complete(self):
        manifest = json.loads((PLUGIN / ".codex-plugin" / "plugin.json").read_text())
        self.assertEqual(manifest["name"], "best-value-xianyu")
        self.assertTrue((PLUGIN / manifest["skills"]).is_dir())
        config = json.loads((PLUGIN / manifest["mcpServers"]).read_text())
        server = config["mcpServers"]["xianyu_price_source"]
        self.assertEqual(server["command"], "./scripts/launch_mcp")
        self.assertIn("XIANYU_SPIDER_DIR", server["env_vars"])

    def test_upstream_commits_are_full_hashes(self):
        lock = json.loads((ROOT / "UPSTREAMS.json").read_text())
        self.assertEqual(set(lock), {"find-best-value", "xianyu-price-source"})
        for entry in lock.values():
            self.assertRegex(entry["commit"], r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
