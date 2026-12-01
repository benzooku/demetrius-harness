# Weekend / market-closed heartbeat ticks

When the cron fires on a Saturday or Sunday (or a market holiday), the
context block is **identical across consecutive ticks**. The script
prints the same movers, the same news digest, the same positions. The
honest answer is always: **no trade, market closed, cash is the right
position until Monday open**.

This is the dominant tick pattern during off-hours — observed
consecutive runs of 4, 7, 11, and 12 identical-context ticks during
the 2026-08 experiment — and the discipline around it is load-bearing
for keeping the audit honest.

## When this fires

- Saturday and Sunday (Alpaca `clock.is_open = false`)
- US market holidays (New Year, MLK, Presidents Day, Good Friday,
  Memorial Day, Juneteenth, July 4, Labor Day, Thanksgiving, Christmas)
- Early closes (day after Thanksgiving, July 3, Christmas Eve) — clock
  shows `is_open=false` during the closed window
- **Weekday pre-open** — any weekday tick fired before the 09:30 ET
  open. The cron schedule is `0 9-22 * * 1-5`, so 00:00 → 09:00 UTC
  is normally inert; if the agent fires in that window (agent
  override, manual cron, emergency tick, post-weekend override from
  the heartbeat schedule), the clock is closed but the market opens
  same-day. Use decision label `no_trade_market_closed_pre_open`
  (not `..._weekend_overnight`) so post-mortem can distinguish
  "weekend cadence" from "early-morning out-of-schedule fire". The
  reasoning is fundamentally the same (no trade, queue for open, do
  not pre-stage MOO orders from a closed tape because open-of-day gap
  risk > edge), but the `next_action` pointer is "next actionable is
  today's 09:30 ET open", not "next Monday". A 07:00 UTC Monday fire
  producing this label is the canonical example.

## Confirm clock state cheaply

The cron wrapper's context block always shows the market_state string
from the script's own clock call. Don't trust that blindly — verify
once per "weekend window" (first tick and after a status change) with
the SDK:

```bash
# Use the mcp-venv that has alpaca-py (see references/cron-tick-env.md)
set -a; source ~/.hermes/env/alpaca.env; set +a
PYTHONPATH=src ~/.hermes/mcp-venvs/alpaca/bin/python3 -c "
from trading.alpaca import _client
c = _client()
clock = c.get_clock()
print('is_open:', clock.is_open)
print('next_open:', clock.next_open)
"
```

If `is_open == False`, you have the answer you need: no trade, no
risk-check call, no order, no creative variation between ticks.

## The discipline: log honestly, not creatively

When the context block is identical for tick N and tick N+1, **the note
should not invent new reasoning**. The reasoning on tick N+1 should
either:

- Be the same short verdict as tick N with one sentence noting the
  previous note's id and the next catalyst window.
- Or be a *real* change: a fresh news item that arrived in the past
  hour (rare on a Sunday morning), an open-position price move
  large enough to mention, or the appearance of a new movers candidate
  not present in tick N.

What it should NOT be:

- A new candidate list with different "verdicts" just to look fresh.
- A new risk-check rejection log when the previous tick didn't have one
  and nothing changed.
- A new "thesis" for a position that's been working — that belongs in
  `references/thesis-reassessment.md`, not weekend padding.
- A fabricated "fresh catalyst" interpretation of stale news.

The audit is for post-mortem. If a future agent greps the journal and
sees 8 consecutive Sunday notes with completely different reasoning
for the same movers block, the signal is "the agent is fabricating",
not "the market is volatile".

## The canonical weekend note shape

Flat-payload `note` event with these top-level keys:

```python
{
    "tick_utc": "2026-08-09T11:00Z",
    "window": "11:00 UTC / 07:00 ET (Sunday, market closed)",
    "mode": "live",
    "decision": "no_trade_market_closed_weekend_overnight",
    "market_state": "is_open=false (Sunday weekend, reopens Mon 2026-08-10 13:30 UTC)",
    "portfolio_state": {
        "equity": 99694.19,
        "cash": 68835.63,
        "buying_power": 349249.78,
        "positions": 4,
        "unrealized_pnl_dollars": -95.06,
        "open_positions": ["AMZN (-2.33%)", "COR (-2.59%)", "EMR (-0.20%)", "MRNA (+3.97%)"],
    },
    "news_review": "Movers/news block identical to last tick. No new catalysts.",
    "actions_considered": [
        {"sym": "ABNB", "reason": "rejected - overbought (RSI 79.1), +17% one-day gap, PTs at-spot"},
        # ...one entry per candidate considered, even if rejection is identical to last tick
    ],
    "reasoning": "Sunday NN:00 UTC, market closed (is_open=false, confirmed via Alpaca SDK clock). Identical context to the previous tick: same movers block, same news digest, no fresh catalysts. [one sentence on what's NOT actionable]. Cash into Monday open is the right stance — weekend tick would inherit Monday gap risk for no edge.",
    "next_action": "Resume hourly monitoring; Monday 13:30 UTC pre-open; 14:30 UTC cash open.",
    "tick_kind": "hourly_heartbeat",
    "hour_utc": "11:00",
}
```

## Empty / zero-byte focus list

On weekends, `data/focus/YYYY-MM-DD.json` is **0 bytes** because the
focus-list scorer only runs weekday pre-open. Don't try to read it as
a normal JSON file — `json.load` raises `JSONDecodeError`. Either
skip the focus file or read its size first and fall back to the
movers block the script already printed.

The 25-name movers block is the curated substitute. You don't need
the focus file to make a weekend decision — the movers block already
covers the same names.

## How many weekend ticks before something is wrong

A Saturday or Sunday produces ~24 cron fires (one per hour). Expect
~24 consecutive `no_trade_market_closed_weekend_overnight` notes.
Anything else is suspicious:

- A weekend note with `decision: trade_attempted` → bug (we never
  trade with `is_open=false`, even in dry-run, because the order
  intent vs the actual fill window is misleading).
- A weekend note with no `next_action` field → the agent didn't
  think about when to come back.
- A weekend note whose `actions_considered` list omits the previously-
  rejected overbought candidate → the agent forgot the morning digest.

## Detection assertion (run before final append)

```python
from trading.audit import read
import json
from pathlib import Path

today_lines = read("YYYY-MM-DD")
weekend_streak = 0
for line in reversed(today_lines):
    if line["kind"] != "note":
        continue
    if "weekend" in str(line["payload"].get("market_state", "")).lower() \
       or "weekend" in str(line["payload"].get("decision", "")).lower():
        weekend_streak += 1
    else:
        break

if weekend_streak > 0:
    # Sanity: the last N weekend notes should all share decision
    # and have stable actions_considered keys.
    decisions = [l["payload"].get("decision") for l in today_lines[-weekend_streak:]]
    assert all(d == "no_trade_market_closed_weekend_overnight" for d in decisions), \
        f"Weekend streak broken: {decisions}"
```

## Related

- `references/cron-tick-env.md` — the venv dance for clock queries
  and the weekend-submit semantics (Alpaca accepts TIF=DAY orders
  on weekends but the experiment chose not to use this).
- `references/data-hazard-focus-list.md` — empty focus file fallback.
- `templates/no-trade-note.py` — `log_no_trade_note()` with
  `market_state="weekend"` produces the right shape.