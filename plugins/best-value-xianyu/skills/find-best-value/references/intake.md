# Intake and Run Contract

Use this reference for every new run contract, when the request is underspecified, or when a long run needs a resumable contract. Ask only for missing information that could materially redirect the search.

## Required decision inputs

| Field | Meaning | Example |
|---|---|---|
| `category` | Product family and intended comparison scope | Used mirrorless camera kit |
| `bundle` | What counts as a comparable purchase | Body, autofocus kit lens, battery, charger |
| `budget_target` | Price around which value is optimized | CNY 1000 |
| `budget_ceiling` | Hard maximum including mandatory extras | CNY 1300 |
| `market` | Region, currency, new/used/refurbished | Mainland China, CNY, used |
| `use_cases` | What the product must do | Portrait-first photography, video optional |
| `constraints` | Must-haves and exclusions | Interchangeable lens; reject broken units |
| `benchmark` | Fixed comparison anchor | Sony A5000 with 16–50 OSS |
| `price_sources` | Authorized sources available in this environment | Signed-in marketplace connector |
| `freshness` | When old price evidence expires | Refresh before every price-sensitive verdict |

If the user has not selected a benchmark, choose a familiar market reference near the budget and explain why. Do not change it later without the user's agreement; the champion may change freely.

## Optional inputs that often matter

- priority weights or an ordered priority list;
- acceptable cosmetic wear, repair history, seller type, shipping, and return policy;
- tolerance for discontinued systems or scarce spare parts;
- ownership horizon and resale importance;
- willingness to buy accessories, lenses, storage, batteries, or adapters later;
- candidate seeds, models the user thinks are inflated, and known deal links;
- desired round count, time budget, confidence target, or stop condition;
- per-round output detail and whether a final report or checkpoint file is wanted;
- whether historical price evidence may be retained for audit.

Do not force numeric weights. An ordered statement such as “portrait first, portability second, video unimportant” is enough. Use numeric scores only when they improve transparency.

## Recommended defaults

Use these only when the user has not supplied a preference and the assumption is low-risk:

- Include mandatory shipping and missing essential accessories in the effective price.
- Exclude known-broken, untested, deposit-only, and mismatched-bundle listings from healthy-market anchors.
- For volatile used marketplaces, refresh compared configurations before each price-sensitive verdict.
- Retain listing IDs, URLs, timestamps, prices, and rejection reasons for audit, but never retain authentication secrets.
- Prefer reversible checkpoint files for long runs; keep short comparisons in conversation only.

## Run confirmation card

Before any quick comparison, tournament, or listing hunt becomes active, summarize the contract compactly:

```text
Mode:
Category/bundle:
Target / ceiling:
Market:
Use priorities:
Must-haves / exclusions:
Fixed benchmark:
Initial champion:
Price sources and freshness:
Round or stop rule:
Checkpoint mode:
Consequential assumptions:
Unresolved choices:
Status: waiting_for_confirmation
```

End with one direct instruction: “请确认这张需求卡，或指出要修改的字段。” Do not start research, status checks, price queries, normalization, or checkpoint creation in the same response.

Confirmation is valid only after the card has been shown and the user replies with “确认开始”, “按这个来”, or another unambiguous reference to that card. An initial request to start immediately is not confirmation of an unseen card.

If a confirmed field that can materially change the result is revised, issue a new card with `waiting_for_confirmation`. A resumed checkpoint may retain `confirmed` only when the saved contract is unchanged and the user explicitly asks to continue.

## Minimal invocation example

```text
Use $find-best-value for a 20-round tournament.
Find a used mirrorless kit around CNY 1000, hard limit CNY 1300.
Photography first, portraits slightly prioritized, video optional.
Use A5000 + 16–50 as the fixed benchmark. Query my authorized
marketplace source afresh each round and reject broken or body-only listings.
```
