# Tournament State Schema

Use a checkpoint for long runs, handoffs, or tasks likely to span conversations. The state is an audit and resumption record, not a live price cache. Schema version 2 rejects incomplete price-sensitive rounds.

## Initialize a run

The configuration requires a complete comparable-purchase contract:

```json
{
  "requirements": {
    "category": "used mirrorless camera kit",
    "bundle": "body, autofocus kit lens, battery, charger",
    "budget_target": 1000,
    "budget_ceiling": 1300,
    "currency": "CNY",
    "market": "Mainland China used market",
    "priorities": ["photography", "portrait", "handling"]
  },
  "benchmark": {"name": "Sony A5000 + 16-50 OSS"},
  "champion": {"name": "Sony A5000 + 16-50 OSS"},
  "price_policy": {"mode": "always-refresh"},
  "run_limits": {"max_rounds": 20, "convergence_rounds": 5},
  "next_hypothesis": "Find a similarly priced kit with better portrait handling"
}
```

Supported price policy modes are `always-refresh`, `session-fresh`, `ttl`, and `manual`. A `ttl` policy also requires a positive `ttl_hours` value.

`max_rounds` and `convergence_rounds` are optional positive integers. The helper enforces `max_rounds`; the agent evaluates convergence using the tournament protocol.

## Append a completed round

A price-sensitive verdict requires fresh evidence for the fixed benchmark, champion before the round, and challenger:

```json
{
  "challenger": {"name": "Samsung NX300M + 18-55 OIS"},
  "normalized_bundle": "body, 18-55 OIS, battery, charger",
  "price_evidence": {
    "status": "fresh",
    "fetched_at": "2026-08-26T00:00:00+08:00",
    "currency": "CNY",
    "queries": ["A5000 16-50 kit", "NX300M 18-55 kit"],
    "subjects": {
      "benchmark": {
        "name": "Sony A5000 + 16-50 OSS",
        "healthy_range": [1050, 1200],
        "accepted_anchors": [
          {"source": "authorized-market", "id": "a1", "price": 1100}
        ],
        "rejected_anchors": []
      },
      "champion": {
        "name": "Sony A5000 + 16-50 OSS",
        "healthy_range": [1050, 1200],
        "accepted_anchors": [
          {"source": "authorized-market", "id": "a1", "price": 1100}
        ],
        "rejected_anchors": []
      },
      "challenger": {
        "name": "Samsung NX300M + 18-55 OIS",
        "healthy_range": [900, 1000],
        "accepted_anchors": [
          {"source": "authorized-market", "id": "n1", "price": 950}
        ],
        "rejected_anchors": [
          {
            "source": "authorized-market",
            "id": "n2",
            "price": 650,
            "reason": "broken lens"
          }
        ]
      }
    }
  },
  "benchmark_comparison": "Compared with the fixed benchmark...",
  "champion_comparison": "Compared with the current champion...",
  "rationale": "Why the evidence supports this verdict...",
  "verdict": "champion_changed",
  "confidence": "medium",
  "champion_after": {"name": "Samsung NX300M + 18-55 OIS"},
  "thresholds": {
    "buy_at_or_below": 1000,
    "walk_away_above": 1150
  },
  "verification_questions": ["Does either control dial skip values?"],
  "next_hypothesis": "Test an EVF and IBIS alternative"
}
```

Accepted and rejected anchors require `source`, `price`, and either `id` or `url`. Rejected anchors also require a reason. A healthy range is `[low, high]`.

`champion_changed` requires `champion_after` to identify the challenger. Every other verdict keeps the existing champion. Repeating the same canonical challenger and bundle requires a non-empty `recheck_reason`, such as newly posted evidence or a corrected configuration.

`insufficient_evidence` and `rejected` may record non-fresh evidence when no price-sensitive winner is declared. Other verdicts require `fresh` evidence.

## State behavior

The helper automatically records:

- schema and session identifiers;
- created and updated timestamps;
- immutable benchmark and initial champion;
- champion before and after every round;
- canonical candidate keys and first-seen order;
- price evidence status, next hypothesis, and pause/completion reasons.

It validates champion history when loading a state file. Resuming a paused run marks retained live-price status `stale`; refresh required prices before appending another price-sensitive verdict.

## Commands

```bash
python scripts/tournament_state.py init --state run.json --config config.json
python scripts/tournament_state.py append --state run.json --round round.json
python scripts/tournament_state.py status --state run.json
python scripts/tournament_state.py pause --state run.json --reason "source login expired"
python scripts/tournament_state.py resume --state run.json
python scripts/tournament_state.py finish --state run.json --reason "requested rounds completed"
```

Writes are atomic. Initialization refuses to overwrite an existing state file.

## Secret handling

State documents must not contain passwords, cookies, authorization headers, access or refresh tokens, QR-login tokens, API keys, or private keys. The helper rejects common secret-bearing keys, but the agent must still review free-form text and listing excerpts.
