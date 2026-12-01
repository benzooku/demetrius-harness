# Getting authoritative plan numbers out of vendor sites

Pricing pages for AI subscriptions are almost always JS-rendered, and the raw
HTML frequently contains no prices at all. The numbers live somewhere, but
finding them reliably is the work.

## The extraction ladder

Go down this list; each rung is cheaper and more authoritative than the next.

1. **A public JSON pricing API on the vendor's own domain.** The best case —
   machine-readable, stable, often carries promotional pricing the rendered
   page hides. Look for paths like `/api/.../pricing`, `/public/api/.../products`,
   `/subscribe/product/public_pricing`, `/bundle/products`. Common query
   parameters: `cycle_type` (monthly/quarterly/annual), `resource_package_type`,
   `region`.
2. **Markdown doc endpoints.** Most doc sites expose the same content as `.md`
   (e.g. `docs.example.com/pricing.md`) and an `llms.txt` index at the domain
   root listing every doc. `llms.txt` is the single highest-yield fetch in
   this whole ladder — it hands you the doc inventory for free.
3. **The static JS bundle.** When a page renders prices client-side, the data
   is in the page's `__NEXT_DATA__` payload or in a static chunk under
   `/_next/static/chunks/`. Grep those for price-shaped keys and plan
   identifiers. Plan objects (tiers, quotas, features) are frequently
   serialized in full here, including fields the visible page never renders.
4. **A server-side render proxy.** `https://r.jina.ai/<url>` returns the
   rendered page as markdown and handles JS SPAs. It is the fastest way to read
   a pricing page's prose (plan names, feature lists, terms) when the numbers
   themselves are also available via a better route.
5. **The rendered page via the browser tool.** Last resort: slow, and the
   snapshot still may not contain the numbers if they load from the API.
6. **Third-party comparison posts.** Use only to cross-check or to discover
   providers you missed. Never as the source of a price or a quota — label any
   figure that rests only on these, or drop it.

## Rules

- **The vendor's own API beats the vendor's own marketing page** when they
  disagree, but say so explicitly when they do — a marketing page showing a
  first-month promo while the API shows list price is a normal, reportable
  state, not an error to smooth over.
- **A price with no unit is unusable.** If you cannot find the rate table that
  gives the unit (credits per token per model), the plan cannot be normalized
  and must be reported as unquantified rather than estimated.
- **Transcribe the rate table with its header.** A bare "300" is meaningless.
  Copy the column header verbatim next to the number.
- **Re-verify at fetch time.** Quotas, tier names, and promo pricing change
  without announcement. Note the retrieval date on every figure.
- **Do not smooth over a gap.** "Alibaba publishes no credit→token table" is a
  finding; state it and label the affected figures as estimates.
- **Prefer the plan the user already runs as the baseline.** Their own measured
  usage on an existing plan is the most reliable normalization anchor available
  and needs no external source at all.

## What to capture per provider

- Every subscription shape, with its shape labelled (flat token pool / request
  quota / seat pool / prepaid top-up / none).
- Price, currency, billing period, and whether it is promotional or recurring.
- The quota and, crucially, the reset windows (short burst window, weekly cap,
  monthly pool) stated separately.
- The rate table: units per token class (fresh input / cached input / output)
  per included model.
- Which models are included, and whether the flagship is excluded from cheaper
  tiers.
- Eligibility gates: automation / non-interactive-use policy, region and
  account requirements, payment methods, seat minimums.
- The retrieval date and the exact URL or API path.

## Fan-out notes

Splitting providers across parallel research subagents works well here — each
provider is a self-contained extraction problem. Two rules:

- **Require source URLs and exact quotes in the returned summary.** A subagent
  that returns "Pro is $80/month" without a URL cannot be verified, and the
  number will need re-fetching anyway.
- **Recompute every load-bearing figure yourself.** Transcription slips are
  common and they are expensive here: a dropped exponent in a rate table
  silently changes a plan's ranking by three orders of magnitude.
