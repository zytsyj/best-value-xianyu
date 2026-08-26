# Market Evidence and Price Normalization

Read this reference whenever live or recent prices affect a recommendation.

## Define the comparable unit first

Build a comparison key from fields that materially change value:

- exact model and regional variant;
- new, used, refurbished, repaired, untested, or broken condition;
- body-only, kit, storage/RAM, lens, trim, capacity, or other configuration;
- essential included accessories;
- shipping, tax, platform fee, required adapter, and missing-item replacement cost;
- disclosed defects and return/inspection terms.

Never present a mixed result set as one clean market range. Separate materially different bundles or normalize them with explicit adjustments.

## Evidence record

For each useful listing retain only the fields needed for audit:

```text
source, listing ID, URL, query, fetched_at, title,
listed price, effective price, bundle, condition tags,
seller type if observable, accepted/rejected, reason, notes
```

Do not store page cookies, authorization headers, login URLs, QR tokens, private messages, addresses, phone numbers, or unnecessary personal data.

## Common rejection or separation reasons

- body-only or incomplete bundle;
- known-broken, untested, for-parts, or core function failure;
- deposit, tail payment, auction placeholder, recycling offer, or wanted ad;
- wrong model, generation, capacity, mount, region, or lens;
- mandatory accessory omitted from the effective price;
- duplicate or likely duplicate listing;
- contradictory description or title-price mismatch;
- template spam, keyword stuffing, or multi-model bait pricing;
- stale or sold listing when the task requires an actionable purchase;
- implausible price without enough condition evidence.

Rejection from the healthy-price range does not require hiding the listing. Mention unusually cheap rejected items when they could mislead the user.

## Derive a market range

Prefer a defensible cluster of current comparable listings over the absolute minimum. Use median, trimmed ranges, or a qualitative cluster only when the sample supports it. Do not claim statistical precision from a handful of marketplace posts.

Distinguish:

- **observed range:** all returned asking prices after basic identity filtering;
- **healthy comparable range:** listings that plausibly meet the standard bundle and condition;
- **reasonable buy threshold:** a price with enough margin for age, risk, and alternatives;
- **exceptional deal threshold:** unusually strong value requiring stricter verification;
- **walk-away threshold:** price above which a better alternative dominates.

Asking price is not transaction price. State when negotiation is assumed.

## Freshness policies

- `always-refresh`: Refresh every configuration whose price materially affects each verdict. Historical records remain audit-only.
- `session-fresh`: Reuse evidence within the active session while the relevant listings and configuration remain unchanged.
- `ttl`: Reuse until a declared maximum age expires.
- `manual`: Use only evidence supplied by the user and label its date and limitations.

On resume, enforce the policy rather than treating the checkpoint as a live price cache.

## Re-query triggers

Re-query instead of forcing a conclusion when:

- results are dominated by unrelated products or recycling ads;
- most prices are deposits, body-only units, or broken units;
- model aliases or generations are mixed;
- the apparent market contradicts a recent reliable anchor without explanation;
- too few listings describe the required bundle;
- a single suspicious low price controls the conclusion.

Useful query changes include exact aliases, generation markers, bundle components, capacity, lens, negative terms, a plausible price band, or a different sort order. Keep queries serial and conservative when the source is sensitive.

## Listing-level recommendation

A “worth buying” listing should have:

- a plausible complete bundle and effective price;
- specific condition claims rather than only promotional adjectives;
- no disclosed core defect that defeats the user's priority;
- enough identity and seller evidence to request a meaningful verification video or inspection;
- a price advantage that justifies its remaining uncertainty.

Provide verification questions tailored to the product and disclosed condition. Never guarantee authenticity or function from a listing description alone.

## Deterministic normalization helper

Use `scripts/market_evidence.py` when a source returns the adapter JSON described in `source-adapters.md`. Supply explicit rules rather than hiding exclusions in code:

```json
{
  "currency": "CNY",
  "required_groups": [["NX300M"], ["18-55", "1855"]],
  "reject_terms": {
    "broken": ["故障", "坏机", "for parts"],
    "body_only": ["单机身", "body only"],
    "deposit": ["定金", "尾款"]
  },
  "min_effective_price": 500,
  "max_effective_price": 1300
}
```

Run:

```bash
python scripts/market_evidence.py \
  --input adapter-results.json \
  --rules rules.json \
  --output normalized-report.json
```

The helper normalizes Unicode text, adds shipping and mandatory costs, deduplicates source identities, applies required alias groups and named rejection terms, and reports observed and rule-passed price summaries. It deliberately labels all passed results `review_required`: semantic condition review remains necessary before promoting listings to accepted healthy anchors.
