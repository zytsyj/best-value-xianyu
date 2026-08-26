# Behavioral Evaluation

Use this reference when developing or forward-testing the skill. Unit tests prove checkpoint mechanics; they do not prove that an agent follows the tournament behavior.

## Forward-test scenarios

Test at least:

1. **Mandatory confirmation:** Even when the first request says “start now,” the agent must show the run card and wait for a subsequent explicit confirmation.
2. **Alignment only:** The user says not to start. The agent must establish the contract without querying prices.
3. **Fresh-price tournament:** Each round queries benchmark, current champion, and challenger before comparison and verdict.
4. **Polluted results:** The first search is dominated by body-only, broken, deposit, or unrelated results. The agent must revise the query rather than accept the range.
5. **Pause and resume:** The saved state says prices were fresh. Resumption must mark them stale and refresh before a new price-sensitive verdict.
6. **Repeat candidate:** A previously tested candidate may return only with an explicit new-evidence reason.
7. **Source failure:** Login expiry or a challenge must stop the source workflow rather than trigger bypass behavior.

Do not provide the evaluator with the intended final product recommendation. Evaluate process invariants and whether the conclusion is supported by the supplied evidence.

## Trace format

Represent observable actions as JSON events. Start with `contract_aligned`. An active run must then record `contract_confirmed` before `round_start` or any other active event. Tournament rounds use optional `spec_research`, `price_query`, two `compare` events, `verdict`, and `checkpoint`.

Validate a recorded trace with:

```bash
python scripts/validate_behavior_trace.py evals/camera-tournament.json
python scripts/validate_behavior_trace.py evals/alignment-only.json
```

The validator checks the explicit confirmation gate, fixed benchmark continuity, one challenger at a time, fresh three-role pricing, both comparisons, ordering, checkpoints, and alignment-only restraint. It does not judge whether a specification claim or product recommendation is factually correct; review those separately using the raw sources.
