# Stale context data: when the briefing lies about "today"

**Discovered 2026-08-10, 17:00 UTC tick.** Six consecutive heartbeats
(07:00–16:00 UTC) reasoned confidently off numbers that were the *prior*
session's. Nothing errored. Nothing looked wrong. Every note read as
competent analysis. The data was simply the wrong day.

This is the most dangerous class of bug in this system, because the
failure is **silent and confident**. Read this before trusting any Δ%
in the context block.

## The mechanism

Two independent things were individually reasonable and lethal together:

1. `trading-focus-daily` cron fires at **09:00 ET, pre-open**. It calls
   `fetch_history(...)` for every focus symbol, warming `data/cache/`.
   Pre-open, the newest *complete* bar is still **yesterday's**.
2. `data.fetch_history()` defaults to `max_age_hours=24.0`. Both
   `context.top_movers()` and `context.fetch_sector_rotation()` called it
   **without overriding that default**.

So the cache written at 09:00 ET stayed "fresh" for the whole session.
Every heartbeat after it re-read the same pre-open snapshot. `bars[-1]`
never advanced to today. The "1d" column silently meant *yesterday*.

## Measured blast radius (2026-08-10)

| symbol | context block said | actually was | error |
|---|---|---|---|
| XLE (sector) | **−1.13% → flagged COLD** | **+4.10%, hottest sector** | inverted |
| VLO | −1.54% | **+5.14%** (top mover) | 6.7pp, sign flip |
| ABNB | +17.43% | +2.88% | 14.6pp |
| MRNA | +9.86% | +0.79% | 9.1pp |
| ZTS | −5.97% | +1.36% | sign flip |
| XBI | +1.86% "hot" | −0.08% | sign flip |

**10 of 25** focus names had the *sign* of their day move flipped.

## Why this is worse than a normal data bug

1. **It silently inverted the risk gate.** `risk.check()`'s no-chase
   filter keys off `entry_day_chg_pct`. Feeding it yesterday's return
   means the gate blocks names that haven't moved today and *clears
   names that have already run*. The safety mechanism inverts.
2. **It manufactured false theses.** Earlier ticks justified holding
   MRNA partly on "XBI hot-sector rotation +1.86%." XBI was actually
   −0.08%. That reasoning leg was an artifact of stale data — and it
   reads as perfectly sound in the audit log.
3. **It poisons the audit trail.** Post-mortems treat the journal as
   ground truth. Six notes now contain wrong price facts. When you find
   a bug like this, **log an explicit retraction** naming the affected
   events so a future reader doesn't trust them.

## Detection: cross-validate before trading

The context block is **derived** data. The broker is **ground truth**.
They are different sources and they can silently disagree.

Before acting on any Δ% or rotation signal, spot-check with a live quote:

```
mcp__alpaca__get_stock_snapshot(symbols="XLE,VLO,ZTS")
```

Compare `prevDailyBar.c` → `dailyBar.c` against the block's Δ%. Any
material gap means the block is stale — stop and investigate the
instrument before placing a trade.

Cheap tell without any API call — check whether the cache actually
contains today:

```python
import json
bars = json.load(open("data/cache/XLE_6mo.json"))
print(bars[-1]["date"])   # != today → the "1d" column is a lie
```

## The fix applied

`top_movers()` and `fetch_sector_rotation()` now default
`max_age_hours=1.0` (not the inherited 24h), and each row carries
`last_date` / `prev_date`. The renderer calls a pure helper,
`context._comparison_window_line(rows, today)`, which prints the
comparison window under both tables and emits a loud **STALE** banner
when `last_date != today`.

Design note worth reusing: the banner started as an inline `if` block
inside `main()`, which does network I/O and is therefore untestable.
**Extracting it into a pure helper** made it unit-testable, removed a
duplicated block, and let the sector table reuse the same disclosure it
had been missing. When a fix lands in an I/O-bound `main()`, pull the
logic into a pure function.

Regression tests: `tests/test_context_staleness.py` (9 tests) pin the
TTL contract, the exact XLE inversion, and the banner's wording.

## Standing rule

`focus.py` intentionally keeps `max_age_hours=36.0` — it runs pre-open
and ranking on the prior completed session is correct *by design*.
Corollary: **the focus list is inherently a prior-session ranking.**
Fine for generating candidates; never read it as today's move.

**The focus-list numbers specifically will silently mislead you on the
no-chase gate.** Each focus row has an `intraday_chg_pct` field (used
by the scorer), and at first glance it reads as "today's move." It
isn't — it's the change from the prior session's close to the
*current* (pre-open cached) bar, computed at 09:00 ET. Used as
`entry_day_chg_pct` in `risk.check()`, it would block PSX at +3.55%
and MPC at +3.62% even though live prints at 14:02 UTC were +0.55%
and +1.65%. **The brief's STALE banner is printed above the *top
movers* and *sector rotation* tables but NOT above the focus list** —
the focus list is structurally always a day old, so the brief doesn't
flag it.

**Worked example — 2026-08-12 14:00 UTC tick:**

| sym  | focus `intraday_chg_pct` | focus `close` | live `dailyBar.c` | live day chg | no-chase verdict |
|------|--------------------------|---------------|-------------------|--------------|------------------|
| PSX  | +3.55%                   | 223.17        | 225.59            | +0.55%       | PASS  (blocked on stale → passes live) |
| MPC  | +3.62%                   | 331.92        | 341.92            | +1.65%       | PASS  (same pattern; this is the one I traded) |
| VLO  | +2.31%                   | 320.95        | 327.08            | +1.00%       | PASS  (same pattern) |

All three would have been **incorrectly rejected** if the focus file's
`intraday_chg_pct` had been fed straight into `risk.check()`. They were
the strongest refiner names, already at ATH, with fresh catalysts. The
correct recipe:

1. Pull live `dailyBar.c` and `prevDailyBar.c` from
   `mcp__alpaca__get_stock_snapshot(symbols=...)`.
2. Compute `entry_day_chg_pct = (dailyBar.c - prevDailyBar.c) / prevDailyBar.c`.
3. Pass *that* number to `Order.entry_day_chg_pct`.

The focus list is fine for *ranking* (momentum, RSI, vol spike — all
computed on the prior session by design). It is NOT fine for the
no-chase gate. Two different data products, two different freshness
contracts.

Any new code that computes an intraday/1d figure must pass an explicit
short `max_age_hours`. Inheriting the 24h default across a pre-open
cache warm is the bug.

## Third hop: the brief's top-movers table is itself a ~20-minute-old
## snapshot, and the STALE banner does NOT catch it

The banner above only fires when `last_date != today` — a *date*
mismatch. During a live session the movers table is a same-date
intraday snapshot taken when the brief was rendered, and it can be
**20+ minutes behind the tape** with no banner at all.

**Verified 2026-10-20 15:30Z tick** (brief rendered 11:30 ET,
processed 11:56 ET):

| sym | brief movers table | live snapshot | consequence |
|-----|--------------------|---------------|--------------|
| MRNA | 224.20 (-1.19%) | 234.26 (+3.26%) | brief value would have **passed** the no-chase gate; live value **REJECTS** |
| BIIB | 241.53 (+3.45%) | 244.36 (+4.66%) | both reject, but the magnitude was wrong |
| USO  | 156.07 (-2.95%) | 159.31 (-0.96%) | macro read (oil down) inverted by 2pp |

MRNA is the dangerous one: on the brief's number it looked like a
"washed-out name at -1.19%" and on the live number it was a +3.26%
chase that the gate rejects outright. **Two no-chase verdicts in one
tick would have been wrong in opposite directions.**

**Standing rule (extends the existing one):** the brief's movers table
is fine for *orientation* — which names are moving, roughly how much.
It is **not** a valid `entry_day_chg_pct` source, and it is not a valid
source for the cross-tick escalation deltas either. Re-fetch every
symbol you intend to gate from `mcp__alpaca__get_stock_snapshot` and
compute `(dailyBar.c - prevDailyBar.c) / prevDailyBar.c` yourself.
Do this for the *whole candidate set*, not just the obvious names —
the stale rows are the ones you didn't plan to trade.

**Detection:** if the brief shows a name you are considering as
down/flat but your live snapshot shows it up materially, the brief is
stale — not the market. Also note the brief's table omits names it
does not rank (TXN was absent from the 10/20 table entirely but live
+1.70% with a 3% intraday run), so absence from the table is not a
signal either.

**Quote-side artifacts:** several snapshots returned a stale/wide quote
side (TXN ask 293.37 vs last trade 280.76; AMT ask 195.50 vs trade
185.00; BIIB ask 254.06 vs trade 243.04). Compute day change from
`dailyBar.c` vs `prevDailyBar.c`, or from `latestTrade.p` — never from
`latestQuote.ap`.

## Sister failure: MCP snapshot timestamps are pre-open stale too

The brief-tables problem above is the "first hop" — the cron script
reads from `data/cache/` and prints a Δ%. The "second hop" is **what
`mcp__alpaca__get_stock_snapshot` returns when called pre-open or on
a closed session**. The snapshot's `latestTrade.t` and `latestQuote.t`
will also be the prior session's close, with a uniform
`t: "<prev_session>T19:59:..."` stamp across the whole batch.

**Detection (one glance, no extra API calls):**

```python
import json
snap = mcp__alpaca__get_stock_snapshot(symbols="XLE,VLO,MRNA").data
for sym, s in snap.items():
    print(sym, "latestTrade.t =", s["latestTrade"]["t"])
# If every timestamp is the previous session's 19:59 UTC, the whole
# snapshot is yesterday's close. The Δ% you compute from
# (dailyBar.c vs prevDailyBar.c) is *prior session*, not today.
```

The *only* timestamps that are genuinely intraday are the ones stamped
with today's UTC date. In the 2026-08-11 13:00 UTC (Tuesday pre-open)
tick, only **USO** (one trade) and **INTC** (two prints) had today's
timestamps — both essentially flat to Friday close. Everything else
was Friday's close presented as if it were live.

**Rule of thumb:** if more than half the batch's `latestTrade.t` is
stamped the same second and that second is `< 09:30 ET today`, the
batch is **closed-session data, not intraday**. Don't compute Δ% off
of it as if it were today's move. The cross-validation still works
(compare against the brief's reported Δ% to detect the brief's
staleness), but don't *act* on a name whose only "today" signal is
an overnight print that contradicts the prior-session move.

## Sister failure: universe members with broken market microstructure

A name can pass every hard filter (universe, no-chase, position
count, exposure) and still be untradeable because the broker's tape
itself is broken. Watch for these telltales in the snapshot:

- `latestQuote.ap` (ask) and `latestQuote.bp` (bid) differ by **> 10x**
  with both sides showing non-zero size. This is a halted, stale, or
  structurally broken quote — not a tradable spread.
- `latestTrade.t` is **days** old with `dailyBar.t` from a different
  date. The symbol hasn't actually traded in the current session.
- `dailyBar.n` (number of trades) is in the single digits for the
  current day. The "1d" return is meaningless on 2 prints.

**Worked example — 2026-08-11 13:00 UTC:** the movers block flagged
`INT` as the day's biggest loser (−8.05%, close $17.47 vs prev $19.00).
The snapshot told a different story:
- `latestQuote.ap = 102.70`, `latestQuote.bp = 13.58` — 7.6x spread
- `dailyBar.t = 2026-08-06`, only 2 trades total, at $18.80
- `prevDailyBar.t = 2026-07-31`
- `INT` is a leveraged single-stock ETF (Corgi 2x INTC daily) — the
  underlying moves, but the wrapper itself trades on a quote-driven
  basis with extremely thin liquidity

The "−8.05%" was the prior *month's* stale print. The current market
is a non-functional quote. **Decision rule: if microstructure is
broken, do not trade even if the Δ% signal looks clean.** Log
`decision: no_trade_data_quality_untradeable` so post-mortem can
distinguish "no edge" from "edge exists but execution is impossible".

This is structurally similar to the brief-tables staleness — both
are "the data looked actionable but isn't" — but the source is
different (broker-side quote vs. server-side cache) and the
remediation is different (no snapshot is going to fix it; the name
just has to be skipped on this day).

## Sister failure: the brief can fabricate positions that don't exist

Stale prices and broken microstructure are "the data is wrong" failures
on fields the brief got right (it knew about MRNA, the price was just
yesterday's). A third class — observed 2026-08-14 13:07 UTC tick — is
"the brief *invents* a position list that has no relationship to the
broker state." The pre-market note logged at 13:07 UTC explicitly
listed `NFLX`, `CRM`, `CSCO` as open positions alongside `AMZN`,
`COR`, `MRNA`, `EMR`, `MPC`, citing a "5/5 position cap." The broker
showed only `EMR`, `MPC`, `MRNA` (3/5). The other five were never in
the book — `NFLX` / `CRM` / `CSCO` had not been entered in any prior
tick across the entire experiment, and the `AMZN` / `COR` positions
that did exist yesterday had stopped out or closed between 8/13 close
and 8/14 pre-market.

**Why this happens:** the cron script's pre-market brief is generated
from cached state that the LLM renderer may have invented or
hallucinated rather than queried the broker for. The
`focus_list_built` event from the prior tick is real data; the
position list is reconstructed by the LLM (or its renderer) and can
silently drift. **The broker is ground truth** — cross-check every
position list against `mcp__alpaca__get_all_positions()` before
trusting it.

**Detection — one MCP call:**

```
mcp__alpaca__get_all_positions
```

Compare the broker's symbols to the brief's claimed positions. Any
mismatch means the brief is fabricated. Do not reason about a
"5/5 position cap" or "let the AMZN stop fill" if the position
isn't on the broker.

**Decision rule:** treat the brief as a *suggestion* about what
candidates to consider, never as a statement of fact about positions
or account state. The MCP tools (`get_all_positions`,
`get_account_info`, `get_orders(status="open")`) are the source of
truth. This is the same discipline as the cross-validation rule for
Δ% numbers — extend it to every field the brief reports.

**Audit convention:** when a fabricated brief entry lands in the
JSONL, do NOT rewrite it. The append-only journal preserves the
event as a data point about what the prior agent believed. The
*next* tick should log a `note` event that names the prior entry's
`id`, records what the broker actually showed, and flags the
fabrication. This is the same correction recipe used in
`references/inherited-audit-pollution.md` for ghost intents.

## Related

- `references/verifying-code-changes.md` — how to verify a fix like this
  and report it honestly.
- `references/no-news-edge-trap.md` — the *other* reason a clean-looking
  candidate isn't tradeable.
