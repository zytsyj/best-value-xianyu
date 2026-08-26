# Price Source Adapters

Use the best authorized evidence route available in the current environment. The skill orchestrates sources; it does not assume that every user has the same connector, browser session, or local crawler.

## Preferred order

1. Purpose-built API, connector, marketplace export, or user-provided CLI.
2. Public product or marketplace pages accessible without authentication.
3. A signed-in browser only when the user authorizes using that session and no better semantic interface exists.
4. User-provided URLs, screenshots, exports, or pasted listings.

Use official manufacturer or retailer sources for stable specifications and list prices; use the relevant current marketplace for actual used-market evidence.

## Authorization and safety boundary

- Existing access does not authorize bypassing challenges, rate limits, or account protections.
- Never ask the user to paste passwords or reusable authentication tokens into a report or checkpoint.
- Do not copy a user's authenticated session into the skill package or Git repository.
- Use serial, conservative requests for sensitive marketplaces and stop on authentication expiry, challenge pages, or risk-control responses.
- Seller contact, offers, purchases, and account changes require explicit authorization beyond read-only price research.

## Generic adapter output

An API, connector, or local CLI is easiest to integrate when it returns UTF-8 JSON with this shape:

```json
{
  "source": "marketplace-name",
  "query": "exact query used",
  "fetched_at": "2026-08-25T12:00:00+08:00",
  "currency": "CNY",
  "authenticated": true,
  "items": [
    {
      "id": "listing-id",
      "url": "https://example.test/item/listing-id",
      "title": "listing title",
      "price": 999.0,
      "shipping": 0.0,
      "mandatory_cost": 0.0,
      "location": "region if useful",
      "seller_label": "personal/shop/unknown",
      "published_at": "optional timestamp",
      "description": "condition-relevant excerpt"
    }
  ]
}
```

The adapter may return additional fields, but it must not return credentials. A source error should be explicit, for example `login_expired`, `rate_limited`, `challenge_required`, or `unavailable`, so the agent can stop or switch to an authorized fallback.

## Tool selection behavior

- If the user names a source and a suitable tool exists, use it.
- If the requested authenticated source is unavailable, explain the limitation and offer public or user-supplied evidence; do not silently substitute a different market as though prices were equivalent.
- If source results are semantically poor, revise the query and retry within conservative limits.
- If a browser is used, collect only the visible listing evidence needed for the comparison.

## Portability

A shared skill should contain this adapter contract, not a machine-specific executable path. Optional source-specific tools can be installed separately or exposed through a plugin or MCP server. Keep source integrations replaceable so the tournament logic remains usable across environments.
