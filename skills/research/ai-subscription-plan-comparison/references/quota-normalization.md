# Normalizing quotas to tokens

The whole comparison reduces to one number per plan: **tokens delivered per
euro, at the user's token mix, inside the window that binds.**

## Step 1 — the user's workload profile

Three inputs, all of which change the ranking:

| Input | Why it matters |
|---|---|
| Tokens per burst window (5h/3h) | The burst window is usually the binding constraint, not the monthly pool. |
| Tokens per month (or per week) | Sets how much of the monthly pool must survive. |
| Token mix: fresh input / cached input / output | Cached input is often 10-100x cheaper than fresh input, and output is usually the most expensive class. A cache-heavy workload and an output-heavy workload produce different winners. |

Get these from the user's own usage data when available. A plan the user
already runs is the best baseline: their measured throughput on it, multiplied by
a vendor's published tier multiplier, gives a normalization anchor that needs
no external source.

## Step 2 — the credit→token formula

For a plan that publishes a credit pool and a burn-rate table:

```
credits_per_1M_tokens = (f_fresh * rate_fresh
                       + f_cached * rate_cached
                       + f_output * rate_output) * 1_000_000

tokens_per_month = monthly_credits / credits_per_1M_tokens * 1_000_000
```

where `f_*` are the fractions of the user's mix and `rate_*` are the vendor's
published rates **in the unit the table's header states**.

Equivalently, per 100M tokens of the user's mix:

```
credits_per_100M = 100_000_000 * (f_fresh*rate_fresh + f_cached*rate_cached + f_output*rate_output)
```

Z.ai's GLM-5.3 table publishes rates per 10K tokens (6.9 fresh / 1.7 cached /
24 output), so:

```
credits_per_100M = 10_000 * (f_fresh*6.9 + f_cached*1.7 + f_output*24)
```

At a 5 / 85 / 10 mix that is 10,000 * 4.19 = **41,900 credits per 100M tokens**.

## Step 3 — the unit-header trap

The single most expensive mistake in this workflow. A rate table's numbers are
meaningless without its unit header:

- "300 credits per **token**"
- "300 credits per **1K tokens**"
- "300 credits per **1M tokens**"

These differ by 1000x each, and a plan's ranking can hinge entirely on which one
is right. Consequences:

- Transcribe the header verbatim into your notes next to the number.
- When a computed figure looks absurd (a plan yielding a trillion tokens a
  month, or a rounding error of three orders of magnitude), suspect the unit
  before suspecting the pool size.
- Cross-check against a second, independent anchor: the vendor's own
  "tasks" / "rounds" / "requests" figure. If the plan also advertises "≈200
  medium-complex rounds per month", divide the credit pool by the round count
  to get credits per round, divide by the mix-weighted rate to get tokens per
  round, and ask whether that is a plausible size for one agentic task. A
  plausible result confirms the unit reading; an absurd one flips it.
- If the source is genuinely ambiguous, report the range and name the check
  that would collapse it. Do not silently choose the reading that flatters a
  plan.

## Step 4 — window modelling

Compute tokens available under each constraint separately:

```
tokens_in_window = window_credits / credits_per_1M_tokens * 1_000_000
```

Then compare against the user's profile:

- Does the burst window cover the user's tokens per burst window? If not, the
  plan throttles them mid-task and the monthly pool is irrelevant.
- Does the weekly cap cover the user's weekly volume?
- Does the monthly pool cover the user's monthly volume?

Name the binding constraint per plan in the output. A plan whose monthly pool
is huge but whose burst window is small is a bad plan for a bursty workload even
when its token count looks competitive.

For vendors that publish multipliers instead of absolute quotas, scale the
user's own measured baseline on a comparable plan by the multiplier. Publish a
range when two independent bases disagree, showing both.

## Step 5 — value per euro

```
tokens_per_euro = tokens_per_month / monthly_price_eur
```

Divide by the recurring price, not a promotional one. Convert to EUR with a
timestamped rate and keep the original currency in the output — a reader
checking your work needs to see the number they can find on the vendor's page.

## Worked shape of a comparison row

| Plan | €/mo | Tokens/mo | Tokens/€ | Models | Binding constraint |
|---|---|---|---|---|---|
| A | 49.30 | ~5–7B | 0.103–0.136 | flagship | burst window (3× baseline) |
| B | 44.80 | ~1.42B | 0.032 | one family | monthly pool |

The "Binding constraint" column is what makes the table readable. Without it,
every row looks like a token count and the reader has to guess why the rows
sort the way they do.
