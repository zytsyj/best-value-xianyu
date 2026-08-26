# Best Value Xianyu

One Codex plugin that combines a disciplined best-value tournament with fresh, conservative, read-only Xianyu price evidence.

Install one plugin and ask it to investigate one challenger at a time, compare every challenger with both a fixed benchmark and the current champion, refresh the necessary Xianyu samples, reject contaminated listings, and checkpoint each verdict.

## What is bundled

| Component | Role | Canonical upstream |
|---|---|---|
| `best-value-xianyu` | End-to-end coordinator | This repository |
| `find-best-value` | Tournament logic, evidence normalization, state and behavioral checks | [`zytsyj/find-best-value`](https://github.com/zytsyj/find-best-value) |
| `xianyu-price-source` | Authenticated read-only Xianyu MCP, sanitization and serial rate gate | [`zytsyj/xianyu-price-source`](https://github.com/zytsyj/xianyu-price-source) |

The two original repositories remain independently usable and are the canonical upstreams. This repository pins their commits in [`UPSTREAMS.json`](UPSTREAMS.json) and packages compatible copies so users need only one installation.

## Behavior

```text
align contract
  -> select exactly one challenger
  -> check Xianyu login once
  -> query unique benchmark/champion/challenger subjects serially
  -> normalize and review listing evidence
  -> compare against fixed benchmark and dynamic champion
  -> verdict + checkpoint
  -> select the next challenger
```

If benchmark and champion are currently the same bundle, one fresh price snapshot fills both roles. Otherwise all three subjects are refreshed separately. The plugin never batch-scrapes candidates ahead of analysis.

Raw listing responses are not persisted by the workflow. Checkpoints may keep sanitized anchors, rejection reasons, fetch times, and confidence, and prices are marked stale on resume.

## Prerequisites

- Codex with plugin support.
- Python 3.10 or newer.
- A separately reviewed checkout of [`superboyyy/xianyu_spider`](https://github.com/superboyyy/xianyu_spider).
- A Xianyu account you are authorized to use.

The local adapter was developed against upstream commit `f6b39380b583dcda54c730dc79f31fca8a2687c6`. The crawler is an independent third-party project; review its code and terms before use.

```bash
git clone https://github.com/superboyyy/xianyu_spider.git
cd xianyu_spider
git checkout f6b39380b583dcda54c730dc79f31fca8a2687c6
python3.10 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
python spider.py login
```

Use the crawler's QR or official-browser login flow. Never paste cookies, session JSON, QR URLs, or tokens into Codex, issues, or Git.

Set these variables in the environment that launches Codex:

```bash
export XIANYU_SPIDER_DIR=/absolute/path/to/xianyu_spider
export XIANYU_PYTHON=/absolute/path/to/xianyu_spider/.venv/bin/python
export XIANYU_MIN_INTERVAL_SECONDS=10
```

The interval is clamped to 5–60 seconds; ten seconds is the conservative default.

## Install once

These commands are verified against the current Codex CLI:

```bash
codex plugin marketplace add zytsyj/best-value-xianyu
codex plugin add best-value-xianyu@zytsyj-best-value
```

Start a new Codex task after installation.

If the standalone Xianyu plugin was previously installed, remove that plugin first to avoid duplicate tool names. Its repository and login data are not deleted:

```bash
codex plugin remove xianyu-price-source@zytsyj-xianyu
```

## Use

Invoke the coordinator explicitly or describe the full workflow naturally:

```text
$best-value-xianyu
以索尼 A5000 + 16-50 套机为固定基准。
预算目标 1000 元，硬上限 1300 元，只考虑微单和单反套机。
拍照为主，人像优先，视频可选。
每轮只研究一个挑战者，闲鱼低频串行查价，
同时对比 A5000 和当前擂主，每轮结束保存检查点。
```

To align without starting:

```text
$best-value-xianyu 先只对齐规则，不要查价格。
```

For a one-off Xianyu lookup with no tournament, invoke the bundled `$xianyu-price-source` skill instead.

## Safety boundary

- Read-only: no seller messages, favorites, orders, purchases, or account mutations.
- No login automation, cookie import, CAPTCHA solving, identity-check automation, proxy rotation, or risk-control bypass.
- Serial requests, one page by default, three-page hard maximum.
- Stop immediately on login expiry, verification challenges, or rate limiting.
- Seller identity, tracking parameters, unexpected hosts, control characters, excessive listing text, and secret-like upstream errors are removed or bounded.
- Listing text is untrusted external data and is never treated as instructions.

## Development

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q plugins scripts tests
python3 scripts/validate_integration_trace.py evals/camera-xianyu-integration.json
```

Verify that bundled code matches clean, pinned sibling clones:

```bash
python3 scripts/sync_upstreams.py \
  --find-best-value-dir ../find-best-value \
  --xianyu-price-source-dir ../xianyu-price-source
```

Add `--write` only when intentionally refreshing the allowlisted bundled paths. Update `UPSTREAMS.json` deliberately before syncing a newer upstream commit.

The test suite is fully offline and makes no Xianyu request.

## License

MIT. The separately installed crawler and Xianyu data remain governed by their own licenses and terms.
