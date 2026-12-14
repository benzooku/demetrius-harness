---
name: ai-subscription-plan-comparison
description: "Compare AI/LLM subscription plans by cost efficiency."
version: 0.1.0
platforms: [linux, macos, windows]
author: the user the user, Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [research, comparison, ai, llm, pricing, tokens]
    category: research
    related_skills: [comparative-service-testing, grounded-citations, blocked-page-recovery, subagent-claim-verification, obsidian]
---

# AI Subscription Plan Comparison

Rank flat-rate AI/LLM plans by the usage they actually deliver to *this* user.
A plan's headline quota ("1M requests / month", "38B credits", "$55/month") is not
comparable across providers: the units differ, the reset windows differ, and the
included models differ. The comparison becomes decidable only after normalizing
every candidate onto one axis — **tokens delivered per euro, at this user's token
mix, inside the window their workload actually bursts in.**

**Why:** a plan chosen on headline quota is routinely 3-10x worse in delivered
tokens than a plan that looked smaller. The binding constraint is almost never
the monthly pool — it is the reset window and the unit arithmetic.

**Scope:** token/credit/seat *subscription* plans from AI providers. Not pay-as-you-go
API pricing (use that only as a fallback comparison), not capability ranking of
models, not physical products.

## When to Use

- "Compare the token plans from X, Y, Z" / "which AI plan gives me the most usage"
- "I have a €N/month budget for model access — what should I subscribe to?"
- "Is plan tier A worth it over tier B for my workload?"
- Re-checking a plan comparison when a provider changes pricing or quotas.

Do NOT use for:

- Ranking models by intelligence → that is a separate question; see the
  "model quality is not tokens" rule below.
- Physical product pricing → `product-price-monitor`.
- Ranking web services by measured capability → `comparative-service-testing`.
- Setting up a price alert → `product-price-monitor`.

## Always-On Rules

**1. Never compare raw quota numbers across providers.** Convert every candidate
to tokens delivered per euro at the user's mix before ranking anything. If a
provider publishes credits instead of tokens, its burn-rate table (credits per
token, per model) is the input — a credit is worth a different number of tokens
per provider and per model.

**2. The reset window is the real ceiling, not the monthly pool.** Model three
constraints per plan separately: monthly pool, weekly cap, and the short burst
window (5h/3h). For a bursty agent workload the burst window binds first and the
monthly pool is nearly irrelevant. State which constraint binds.

**3. Reconstruct the user's workload profile before comparing anything.** Tokens
per burst window, tokens per month, and the input/cached/output mix are the
denominators of the whole exercise. Get them from the user's own usage data or
ask — never assume a generic mix, because cached-input-heavy workloads and
output-heavy workloads invert the ranking.

**4. Verify the unit, not just the number.** A figure that is off by a power of
ten almost always means the *rate table's* unit header was misread (per token vs
per 1K vs per 1M), not that the pool is wrong. Transcribe the unit from the
primary doc and recompute. When a rate table's unit is genuinely ambiguous in
the source, publish the range and name the check that would collapse it — do not
silently pick the reading that makes the plan look best.

**5. Recompute every subagent-supplied figure from the primary source before it
enters the report.** Research fan-outs return numbers with transcription slips
(a dropped exponent is the common one). Recompute from the vendor's own rate
table; treat a subagent's arithmetic as a hypothesis, not a finding.

**6. Report a range when the primary source publishes only a multiplier.** When a
vendor has stopped publishing absolute quotas, derive the range from two
independent bases (a legacy published figure and the user's own measured
baseline), show both, and label the result as a range. A single derived number
inherits all the error of the baseline it was scaled from.

**7. Gate on eligibility before cost.** A plan that forbids non-interactive /
automated API use is disqualified for an agent fleet regardless of price, and a
China-region plan requiring a local account is a different product, not a
discount. Check: automation policy, region/account requirements, payment method
constraints, seat minimums, and whether the flagship model is excluded from the
cheap tier.

**8. Separate promotional from recurring price.** A first-month discount is not
the plan's price. Compare recurring prices, then list the promo separately as a
one-time saving.

**9. Model quality per token is a different axis.** Volume ranking and quality
ranking can disagree completely. If a plan wins on tokens but excludes its
flagship model, say that the win is volume, not capability, and let the user
decide which axis binds.

**10. State what was not measured.** No controlled cross-provider benchmark was
run unless one actually was. Say plainly that "performance" was assessed through
model positioning, breadth, and window shape — never imply a benchmark.

## Procedure

① **Fix the decision frame.** Budget ceiling in EUR, the user's workload profile
(tokens/burst-window, tokens/month, token mix), and the hard constraints
(automation policy, region, payment, seat minimums). Write these down first —
every later step is a comparison against this frame, and a comparison without a
frame is a survey.

② **Enumerate candidates and their product shapes.** Per provider, find *every*
subscription shape, and label the shape: flat token pool · request/message quota
· seat/agent-credit pool · prepaid one-off top-up (not a subscription — exclude
it and say so). Shape determines how you normalize it, and a prepaid top-up
mistaken for a subscription is a category error that flips the recommendation.

③ **Extract authoritative numbers from primary sources.** Official pricing page,
official docs (prefer the `.md` doc endpoints and `llms.txt` indexes), and the
provider's own public JSON pricing API when one exists. Vendor APIs beat
marketing pages; see `references/provider-data-extraction.md` for the concrete
extraction routes and the known endpoint shapes.

④ **Normalize to tokens at the user's mix.** Use the rate tables, not the
headline. Formula and the worked arithmetic: `references/quota-normalization.md`.

⑤ **Model the window shape.** For each plan compute tokens available in the
burst window, per week, and per month, then state which binds for this user.

⑥ **Compute value per euro and rank.** Tokens delivered per euro at the mix.
Report the ranking with the binding constraint named per plan.

⑦ **Verify every number** — recompute from primary rate tables, check exponents
and unit headers, and confirm that any quoted absolute quota really is published
rather than inferred. Flag figures that are third-party-only.

⑧ **Report.** Winner first with the one number that justifies it, the runner-up
with the condition under which it wins, the disqualifications with their
reasons, the promotional pricing called out separately, and an explicit note on
what was not measured.

**Output shape:** a comparison table (plan, €/month, tokens/month, tokens per
euro, models included, binding constraint) plus a per-provider detail section
carrying the traps a reader would otherwise hit. When the deliverable is a
report file, write it to disk and state the path.

## Pitfalls

- **Comparing a request-quota plan to a token-quota plan as if the units
  matched.** A "6,000 requests / 5h" plan and a "38B credits / month" plan
  cannot be ranked until both become tokens at the user's context length. The
  request-count plan looks huge until you multiply by a 100K-token context.
- **Letting the monthly pool decide.** The monthly pool is the number the
  vendor advertises and the number the user compares. For bursty workloads it
  is the least binding of the three constraints.
- **Reading a rate table without its unit header.** "300" means 300 credits per
  token, per 1K tokens, or per 1M tokens depending on the table — a 1000x swing
  that decides the recommendation. Copy the unit into your notes.
- **Trusting a fan-out's arithmetic.** Research subagents transcribe exponents
  and mix up per-token and per-1M rates. Recompute every load-bearing number.
- **Publishing a single scaled estimate where the source publishes a
  multiplier.** Scale it from two independent bases and show the range.
- **Treating a shared credit pool as a coding quota.** When a pool is shared
  with web search, slides, or other features, the effective coding allowance is
  smaller than the headline pool — sometimes by an order of magnitude. Model the
  split or label the number unquantified.
- **Comparing international and China-region prices in one column.** Different
  quotas, different accounts, often different accounting. Separate rows.
- **Letting a cheap tier's flagship exclusion pass unnoticed.** If the tier you
  recommend excludes the model the user actually wants, the recommendation is
  wrong for a different reason than price.
- **Reading a promo as the price.** Compare the recurring price; list the promo
  as a saving.

## Verification

- Every quoted price carries a source and a currency, and a EUR conversion with
  the rate used.
- Every plan's tokens/month is derived from a published rate table, and the
  derivation is reproducible from the notes.
- Every load-bearing figure was recomputed from the primary source, not taken
  from a fan-out or a blog.
- Units are transcribed, not assumed; a power-of-ten discrepancy was resolved or
  explicitly reported as a range with the disambiguating check named.
- Binding constraint named per plan; the ranking says why the winner won.
- Eligibility gates (automation policy, region, payment, seat minimums,
  flagship inclusion) were checked and are stated in the output.
- Recurring vs promotional pricing separated.
- An explicit statement of what was NOT measured.

## Files

- `references/provider-data-extraction.md` — getting authoritative numbers out of
  JS-rendered pricing pages and vendor APIs; the extraction ladder and known
  endpoint shapes.
- `references/quota-normalization.md` — the credit→token formula, the
  unit-header trap, window modelling, and a worked example.
