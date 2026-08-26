---
name: best-value-xianyu
description: Run an end-to-end, one-challenger-at-a-time best-value tournament using fresh Xianyu listing evidence, a fixed benchmark, and a dynamic champion. Use when the user asks to find the optimal used-market purchase on Xianyu through iterative comparison, especially when every round must refresh prices and compare against both the original benchmark and current leader. Do not use for seller contact, purchasing, or a simple one-off lookup with no comparison.
---

# Best Value Xianyu

Coordinate the bundled decision workflow and price source as one process.

Before taking task actions, read the bundled [find-best-value skill](../find-best-value/SKILL.md) and [Xianyu price-source skill](../xianyu-price-source/SKILL.md) completely. Their evidence, state, rate-limit, privacy, and stop rules are mandatory.

## Align before starting

Establish the product category, comparable bundle, target budget, hard ceiling, priorities, exclusions, fixed benchmark, region, currency, price freshness, and stopping condition.

If the user says to align, plan, or not start yet, do not call `xianyu_status`, `xianyu_search`, or any market source. Return only the aligned contract and unresolved choices.

## Run exactly one challenger per round

1. Select one challenger from the current uncertainty or champion weakness.
2. Research stable specifications and explain practical consequences for the user's priorities.
3. Before the first Xianyu search in a task or resumed run, call `xianyu_status` once.
4. Build the unique set of subjects needed this round: fixed benchmark, current champion, and challenger. If benchmark and champion are the same configuration, one fresh snapshot may satisfy both roles. Otherwise query all three separately.
5. Call `xianyu_search` serially, one subject at a time and one page by default. A repeated benchmark or champion query is allowed only because the configured freshness policy requires a new round snapshot; record that reason. Never parallelize Xianyu calls or bypass the adapter's interval.
6. Use the bundled `find-best-value/scripts/market_evidence.py` with explicit per-subject rules to normalize bundle, condition, price, duplicates, advertisements, recycling posts, deposits, parts, body-only listings, and other named contamination. Do not persist raw listing responses. A checkpoint may retain only sanitized anchors, rejection reasons, query time, and confidence, and those prices become stale on resume.
7. Compare the challenger with both the fixed benchmark and current champion. Cover price, practical strengths, condition risk, system risk, verification questions, and the user's priorities.
8. Issue the verdict, update or retain the champion, explain the next hypothesis, and write the checkpoint before selecting another challenger.

Do not batch-discover and price many candidates ahead of analysis. Finish the current round before choosing the next candidate.

## Stop conditions

Stop immediately on `login_required`, `login_expired`, `challenge_required`, or `rate_limited`. Never attempt CAPTCHA, identity-check, cookie, or access-control workarounds. If login is the only issue, offer the bundled official-page login flow, but call `xianyu_login` only after the user explicitly authorizes signing in or switching accounts.

When the user asks for a long unattended run, use an available goal, task, or automation mechanism only when explicitly authorized. Otherwise checkpoint after the completed round and return control.
