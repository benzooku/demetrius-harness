# Squeeze-escape: when the same catalyst passes the gate 2h later

The `references/no-news-edge-trap.md` "two-sided squeeze" section
describes the common case: every catalyst name is already up >3% and
cleared names have no catalyst, so {passes no-chase} ∩ {has catalyst} is
empty for the whole session. The honest answer is `no_trade`.

**The escape**: the same catalyst name, blocked at the start of the
session, can drift *back under* +3% as the gap is absorbed. The thesis
is unchanged but `entry_day_chg_pct` has eased past the gate. This is
the tradeable version of the squeeze, and it happened in production on
**2026-08-10 19:00 UTC with TTWO**.

## The pattern (TTWO, 2026-08-10)

| time UTC | source | TTWO day chg | gate verdict |
|---|---|---|---|
| 17:00 | prior tick's analysis | +3.06% | blocked (margin 0.06pp over) |
| 19:00 | yahoo chart API live | **+2.76%** | passes (0.24pp under) |
| 19:00 | from today's open | +1.76% | passes with room |

The thesis was unchanged in those two hours: Q1 beat, FY bookings
reiterated, "unprecedented" GTA VI pre-orders, three Street PT raises
to $280-300 (Wells Fargo, Roth, Oppenheimer). What changed was the
price — the initial gap-up got partially absorbed, and the same
catalyst that would have been a chase at 17:00 was a real entry at 19:00.

The trade was sized 39 shares at $251.91 = $9,818 (9.83% of equity),
risk $458 (0.46% of equity), stop $240 (-4.7%), target $280 (+11.2%,
R/R 2.4). Approved by `risk.check()`. Logged as `order_intent` only —
DRY-RUN env was `1`.

## How to detect a squeeze-escape in your tick

1. The brief lists a focus name with a real catalyst whose
   `Δ%` from prior close is between **+2% and +3%** — the band where
   the no-chase gate decision is most fragile.
2. Look at the prior tick's audit note. If the same name was rejected
   there with "blocked by no-chase" and the catalyst is unchanged,
   today's tick may have moved the day chg the other side of 3%.
3. The brief's Δ% is `close - prev`, where `prev` is the prior trading
   session's close. If today's intraday has eased (price drifted back
   toward `prev`), the day chg has eased too — and the brief's static
   Δ% may understate how much room there now is.

**Action**: re-check the live day chg before calling `risk.check()`,
because the brief is one snapshot from the moment the script ran. If
the live figure is under 3% and the catalyst is intact, build the
Order and let the gate decide.

## The live-price check (Yahoo chart API via curl)

`mcp__alpaca__get_stock_snapshot` is the right tool but is not
reachable from inside `execute_code` (no MCP binding in the
in-sandbox Python). The Yahoo Finance unofficial chart endpoint is
the in-sandbox substitute. It returns the current price, prior close,
and the last daily bar (open/close/high/low) — everything you need
to compute `entry_day_chg_pct` fresh.

```python
import json, subprocess

r = subprocess.run(
    ["curl", "-s", "-A", "Mozilla/5.0",
     "https://query1.finance.yahoo.com/v8/finance/chart/<SYM>?interval=1d&range=5d"],
    capture_output=True, text=True, timeout=15,
)
data = json.loads(r.stdout)
result = data["chart"]["result"][0]
meta = result["meta"]
prior_close = meta.get("chartPreviousClose") or meta.get("previousClose")
current     = meta.get("regularMarketPrice")
day_chg     = (current - prior_close) / prior_close

last = result["indicators"]["quote"][0]
last_bar = {
    "open":  last["open"][-1],
    "close": last["close"][-1],
    "high":  last["high"][-1],
    "low":   last["low"][-1],
}
from_open_pct = (last_bar["close"] - last_bar["open"]) / last_bar["open"]
```

**Why two different chg figures matter:**

- `day_chg` (current vs prior close) — this is what the no-chase gate
  keys off. The +2.76% figure for TTWO.
- `from_open_pct` (current vs today's open) — a "where is the stock
  *now* relative to where it started *today*" sanity check. The +1.76%
  figure for TTWO. Useful for catching names that opened weak and
  ramped all day (high `from_open_pct`, low `day_chg`) vs names that
  gapped and held (high `day_chg`, low `from_open_pct`).

The TTWO case is a *gap-and-hold* pattern: opened at $247.56, current
$251.91. `day_chg=+2.76%` overstates the *fresh* intraday move because
the gap-up happened at the open. A pure intraday chase would have
`from_open_pct ≈ day_chg`. When they diverge substantially with
`from_open_pct < day_chg`, the open was the chase and the current
price is *not* an extension of the move — it's the gap filling or
holding, which is structurally different.

## When NOT to act on a squeeze-escape

- **The catalyst has decayed.** A PT raise from yesterday is still a
  PT raise; an FDA approval that was announced 6 hours ago has been
  absorbed. Re-read the news block in the current brief, not the prior
  tick's. If the catalyst is no longer in the news, you're chasing a
  memory, not an edge.
- **The price eased into the open, not out of a chase.** If
  `from_open_pct` is negative (opened high, sold off into the close),
  a small `day_chg` is not a squeeze-escape — it's mean reversion into
  a gap. The thesis question is "why did it sell off," not "the gate
  happens to be clear."
- **The day chg eased because the stock is broken, not absorbed.** If
  the news block shows a fresh negative (downgrade, lawsuit,
  guidance cut, sector rotation against it) and the day chg eased as
  a result, the catalyst *is* the price action in the other direction.
  Same rule as the no-news-edge-trap corollary: a falling knife on
  deteriorating fundamentals is not a thesis.

## Tick log conventions

- Decision label: `squeeze_escape_entry` (or `no_trade_squeeze_escape_*`
  if the live check disqualifies it).
- In the `risk_check` event, include the source of the `entry_day_chg_pct`:
  `"entry_day_chg_source": "yahoo_chart_api" | "focus_file" | "brief_inline"`.
  Future post-mortems should be able to tell which figures came from
  which path.
- The `order_intent` payload should record both `day_chg_vs_prior_close`
  AND `chg_from_open` so the structural pattern (gap-and-hold vs chase)
  is preserved in the audit.

## Related

- `references/no-news-edge-trap.md` § "The two-sided squeeze" — the
  parent pattern. This file is its inverse: same catalyst, gate
  moved, trade became available.
- `references/stale-context-data.md` — when the day-chg figure in
  the brief is *yesterday's*, the squeeze-escape question is moot
  because the gate was being applied to the wrong day.
- `references/cron-tick-env.md` — why `execute_code` cannot reach
  `mcp__alpaca__*` and the yahoo curl path is the substitute.
- SKILL.md strategy-rules section 1 — the no-chase rule itself.
