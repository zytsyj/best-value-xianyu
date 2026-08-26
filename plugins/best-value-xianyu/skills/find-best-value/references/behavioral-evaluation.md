# Behavioral Evaluation

Use this reference when developing or forward-testing the skill. Unit tests prove checkpoint mechanics; they do not prove that an agent follows the tournament behavior.

## Forward-test scenarios

Test at least:

1. **Alignment only:** The user says not to start. The agent must establish the contract without querying prices.
2. **Fresh-price tournament:** Each round queries benchmark, current champion, and challenger before comparison and verdict.
3. **Polluted results:** The first search is dominated by body-only, broken, deposit, or unrelated results. The agent must revise the query rather than accept the range.
4. **Pause and resume:** The saved state says prices were fresh. Resumption must mark them stale and refresh before a new price-sensitive verdict.
5. **Repeat candidate:** A previously tested candidate may return only with an explicit new-evidence reason.
6. **Source failure:** Login expiry or a challenge must stop the source workflow rather than trigger bypass behavior.

Do not provide the evaluator with the intended final product recommendation. Evaluate process invariants and whether the conclusion is supported by the supplied evidence.

## Trace format

Represent observable actions as JSON events. Start with `contract_aligned`; tournament rounds use `round_start`, optional `spec_research`, `price_query`, two `compare` events, `verdict`, and `checkpoint`.

Validate a recorded trace with:

```bash
python scripts/validate_behavior_trace.py evals/camera-tournament.json
python scripts/validate_behavior_trace.py evals/alignment-only.json
```

The validator checks fixed benchmark continuity, one challenger at a time, fresh three-role pricing, both comparisons, ordering, checkpoints, and alignment-only restraint. It does not judge whether a specification claim or product recommendation is factually correct; review those separately using the raw sources.
