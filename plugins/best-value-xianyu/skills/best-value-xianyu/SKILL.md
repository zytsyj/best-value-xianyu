---
name: best-value-xianyu
description: Run an end-to-end, one-challenger-at-a-time best-value tournament using fresh Xianyu listing evidence, a fixed benchmark, and a dynamic champion. Use when the user asks to find the optimal used-market purchase on Xianyu through iterative comparison, especially when every round must refresh prices and compare against both the original benchmark and current leader. Do not use for seller contact, purchasing, or a simple one-off lookup with no comparison.
---

# Best Value Xianyu

Coordinate the bundled decision workflow and price source as one process.

Before taking task actions, read the bundled [find-best-value skill](../find-best-value/SKILL.md) and [Xianyu price-source skill](../xianyu-price-source/SKILL.md) completely. Their evidence, state, rate-limit, privacy, and stop rules are mandatory.

## Require confirmation before starting

For every new run contract, establish the product category, comparable bundle, target budget, hard ceiling, priorities, exclusions, fixed benchmark, region, currency, price freshness, and stopping condition. Infer only low-risk defaults and label them as assumptions.

Present these fields as a compact **run confirmation card** before any task action. End with status `waiting_for_confirmation` and ask the user to confirm the displayed contract or correct it. The initial request does not confirm a contract the user has not seen, even if it says “start now.”

Until the user explicitly confirms the displayed card:

- do not call `xianyu_status`, `xianyu_search`, or any market source;
- do not begin a round, research a challenger, normalize prices, or create a run checkpoint;
- return only the confirmation card, consequential assumptions, and unresolved choices.

Only a reply that refers to the displayed contract—such as “确认开始”, “按这个来”, or an unambiguous equivalent—opens the gate. Record that confirmation before the first active event. If the category, comparable bundle, budget ceiling, priorities, exclusions, benchmark, authorized sources, freshness policy, or stop rule changes materially, close the gate and present the revised card again.

A resume may reuse a recorded confirmation when the checkpoint contains the same contract and the user explicitly asks to continue. Refresh prices according to policy, but do not repeat the full intake merely because the task resumed.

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
