---
name: find-best-value
description: Find the best-value product within a budget by comparing one challenger at a time against a fixed benchmark and a dynamic champion using fresh, normalized market evidence. Use for used or retail product searches where price, configuration, condition, risk, and practical tradeoffs matter; do not use for securities, unique collectibles, or a simple one-off price lookup with no comparison.
metadata:
  short-description: Iterative, evidence-based product value tournaments
---

# Find Best Value

Run a decision-oriented value tournament. The outcome is not the lowest listing or the highest specification score; it is the strongest purchase under the user's real budget, use case, acceptable risk, and market conditions.

## Choose the mode

- **Quick comparison:** Compare a user-supplied shortlist once.
- **Tournament:** Discover and evaluate one challenger per round against both a fixed benchmark and the current champion.
- **Listing hunt:** The product decision is already made; refresh the market and identify plausible listings and verification questions.
- **Resume:** Continue from a checkpoint, treating price evidence according to its freshness policy.

Every new mode starts behind the confirmation gate below. If the user asks only to align or plan, establish the run contract and stop.

## Establish the run contract

Collect only information that can materially change the result. Read [references/intake.md](references/intake.md) for every new run contract. Infer reasonable low-risk defaults, state consequential assumptions, and avoid turning every optional preference into a blocking question.

At minimum establish:

- product category and comparable bundle;
- target budget, hard ceiling, region, currency, and new/used scope;
- primary use cases, priorities, must-haves, and exclusions;
- fixed benchmark, or permission to select one;
- authorized price sources and freshness policy;
- run limit or stopping condition for tournament mode.

## Open the confirmation gate

Before research, market access, a round start, or checkpoint creation, show the completed run confirmation card from [references/intake.md](references/intake.md). Mark it `waiting_for_confirmation` and stop.

The user must explicitly confirm that displayed card in a subsequent reply. An initial instruction such as “start immediately” does not confirm an unseen contract. Do not treat silence, lack of corrections, prior conversations, or inferred intent as confirmation.

After confirmation, record `contract_confirmed` before the first active event and proceed. Material changes to category, comparable bundle, hard ceiling, priorities, exclusions, benchmark, authorized sources, freshness policy, or stop rule invalidate the confirmation and require a revised card.

On resume, a checkpoint may carry the confirmation only when its saved contract is unchanged and the user explicitly asks to continue. Price freshness is still recalculated normally.

## Preserve these invariants

1. Keep the benchmark fixed for auditability; keep the champion dynamic.
2. In tournament mode, investigate, price, analyze, and decide one challenger before selecting the next. Do not turn the run into an unreviewed batch scrape unless the user requests batch mode.
3. Normalize configuration and condition before comparing prices. A body-only listing, broken unit, deposit, or different bundle is not a valid price anchor for a healthy standard kit.
4. When price affects a verdict, obtain evidence fresh enough for the configured policy. Historical evidence may remain for audit but must not silently become current evidence.
5. Compare every challenger with both the benchmark and current champion. Explain practical consequences, not just specification differences.
6. Select the next challenger from the current uncertainty or champion weakness. Do not follow a rigid prewritten catalog when new evidence changes the search direction.
7. Preserve explicit user choices. A score may summarize judgment but must not override a stated priority or conceal a decisive defect.
8. End every completed round with a checkpoint that another agent can resume.

Read [references/tournament-protocol.md](references/tournament-protocol.md) for verdicts, candidate selection, confidence, checkpoints, and stopping rules.

## Acquire and normalize evidence

Use authoritative primary sources for stable specifications when available. For prices, prefer an authorized purpose-built connector or API, then a public web source, an explicitly authorized signed-in browser, or user-provided listings. Read [references/source-adapters.md](references/source-adapters.md) when choosing or integrating a source.

Never package, print, or store cookies, passwords, authorization headers, QR-login tokens, or account recovery material. Do not bypass access controls or platform protections. Use conservative request rates, respect source restrictions, and stop on login expiry, challenge pages, or risk-control responses.

Read [references/market-evidence.md](references/market-evidence.md) whenever live price evidence is part of the answer. Re-query with better aliases, bundle terms, or filters when results are polluted, contradictory, or too sparse. Label weak evidence instead of manufacturing certainty.

When a source returns adapter JSON and explicit matching rules are available, use `scripts/market_evidence.py` to calculate effective prices, apply auditable exclusions, deduplicate listings, and expose sample-size warnings. Treat rule-passed items as review candidates, not automatically healthy anchors.

## Apply domain knowledge selectively

Load only the relevant domain reference. For cameras, lenses, or camera kits, read [references/domains/cameras.md](references/domains/cameras.md). Do not reuse domain-specific weights or failure assumptions outside that domain.

## Run and report each round

Each round should report:

- challenger and normalized bundle;
- stable specification evidence and practical implications;
- price source, query time, observed range, valid anchors, and rejected anomalies;
- comparison with the fixed benchmark;
- comparison with the current champion;
- condition and ownership risks plus seller verification questions;
- verdict, confidence, champion after the round, and the reason for the next candidate.

Use conditional conclusions when appropriate: for example, “wins at or below X, loses above Y.” A listing can be the best concrete purchase without its model becoming the universal champion.

## Handle long runs and resumption

A skill is not a background daemon. If the user explicitly requests unattended or multi-turn persistence, use an available goal, task, or automation mechanism when supported and authorized. Otherwise checkpoint after every round and explain how to resume.

For file-backed checkpoints, read [references/state-schema.md](references/state-schema.md) and use `scripts/tournament_state.py`. On resume, refresh any prices that the configured policy marks stale before issuing a new price-sensitive verdict.

Stop when the requested limit is reached, the user stops, no material search branch remains, evidence is blocked, or continuing would violate source restrictions. Do not broaden external access or purchases merely because the user requested many rounds.

## Final synthesis

Lead with the purchase recommendation and the conditions that could change it. Include the final champion, best currently actionable listing if requested, reasonable buy threshold, closest alternatives, major risks, confidence, and unresolved evidence. Distinguish “best model in theory” from “best concrete deal now.”
