# Tournament Protocol

Use this reference for iterative challenger selection, round decisions, checkpoints, and stopping rules.

## Roles

- **Benchmark:** A fixed, familiar anchor. It remains unchanged so every conclusion has a stable reference.
- **Champion:** The best current option under the run contract. It may change after any completed round.
- **Challenger:** The single product/configuration investigated in the current round.
- **Concrete deal:** A particular listing that may be attractive even when the model is not the abstract champion.

Initialize the champion as the benchmark unless the user supplies a different incumbent.

## Candidate selection

Choose the next challenger because it tests a live hypothesis, such as:

- a cheaper product may preserve the champion's important strengths;
- a similarly priced product may fix the champion's largest usability weakness;
- a discontinued or unpopular system may be undervalued;
- a different product class may fit the use case better;
- current listings suggest an unusual temporary value opportunity.

Diversify the search when repeated challengers fail for the same reason. Do not select near-duplicate models indefinitely merely to increase the round count. Respect explicit scope boundaries.

## Round sequence

1. State the challenger and comparable bundle.
2. Resolve aliases and model variants before price search.
3. Verify stable specifications that matter to the run contract.
4. Query current market evidence under the configured freshness policy.
5. Normalize bundle, condition, mandatory extras, and effective price.
6. Re-query when the result set is polluted, contradictory, or insufficient.
7. Translate differences into practical consequences for the stated use cases.
8. Compare against the benchmark and champion separately.
9. Decide the verdict and confidence.
10. Record the champion after the round and the next search hypothesis.

Do not select the next challenger before the current round has a defensible verdict, unless the round is explicitly marked evidence-blocked.

## Verdict vocabulary

- `champion_changed`: Challenger becomes the new champion.
- `champion_held`: Current champion remains stronger.
- `conditional`: Challenger wins only under a price, condition, configuration, or use-case condition.
- `specialist_branch`: Challenger is best for a distinct priority but not the main contract.
- `insufficient_evidence`: The market or specification evidence cannot support a verdict yet.
- `rejected`: The product is outside constraints or its risk overwhelms plausible value.

Use a conditional verdict instead of false precision. Record both a **buy threshold** and a **walk-away threshold** when the evidence supports them.

## Decision model

Evaluate three layers:

1. **Capability fit:** Can the product perform the user's job, and what differences are actually noticeable?
2. **Ownership-adjusted cost:** Purchase price plus mandatory accessories, likely repairs, transaction costs, and system risk.
3. **Evidence quality:** Are prices and condition claims sufficiently current and comparable?

If scores are useful, show the criteria and user-derived weights. Do not let a small synthetic score difference overrule a decisive must-have, common defect, or weak evidence base.

## Confidence

- **High:** Multiple current comparable anchors, reliable specification sources, and no unresolved variant ambiguity.
- **Medium:** Useful evidence exists but samples are sparse, seller claims dominate, or condition varies materially.
- **Low:** Few valid listings, unclear bundle, stale evidence, or unresolved model identity.

Confidence applies to the verdict, not merely the number of returned search results.

## Round checkpoint

Record at least:

- round number and completion time;
- challenger and normalized bundle;
- price queries and timestamps;
- accepted and rejected anchors with reasons;
- comparison with benchmark and champion;
- verdict, confidence, and thresholds;
- champion before and after;
- next hypothesis;
- unresolved questions and blocking condition, if any.

## Resumption

On resume:

1. Load the contract, benchmark, champion, completed rounds, and next hypothesis.
2. Mark price evidence stale according to the configured policy.
3. Check whether scope or budget changed.
4. Refresh required comparison prices before a new price-sensitive verdict.
5. Continue with the next uncompleted round; do not repeat finished stable-specification work without reason.

## Stop conditions

Stop when any of these applies:

- requested rounds, deadline, or cost budget is reached;
- the user asks to stop or changes the task;
- no materially different candidate branch remains;
- evidence is blocked by login expiry, access restriction, or unavailable data;
- continued querying would violate source restrictions or disproportionate risk;
- the champion has survived the user's chosen convergence rule.

Many rounds do not authorize broader sources, bypassing access controls, purchases, seller messages, or other external mutations.
