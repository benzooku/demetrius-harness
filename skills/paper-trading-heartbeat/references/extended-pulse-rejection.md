# Extended-pulse rejection: RSI > 70 + price > 5% above SMA20

**Discovered 2026-08-17 18:00 UTC tick.** A focus-list candidate
that *reads* like a pullback entry — recent intraday drop, 60d
momentum still positive, sector context supportive — but the live
indicator state says "fully extended." The rejection is not
catalyst-missing; it's a **chase-after-bounce** failure mode that
the brief's indicator columns actively hide
(see `references/stale-focus-indicators.md`).

## The two-number rule

For any candidate the brief surfaces as a potential entry, fetch
the live tape (`fetch_history(symbol, range_="6mo")`) and check:

- **Live RSI(14) > 70**
- **Live close > 105% of live SMA(20)**

If both are true, the trade is a chase regardless of what the brief
says. A name that prints RSI 74.7 and +7.3% above SMA20 is **not**
a "buy the dip" candidate — it's a momentum leader that bounced
into overbought. The pullback would have been two days ago, before
the bounce. Today is not the entry.

This is more than just "RSI is overbought." The +5%-above-SMA20
half is the structural piece: it proves the name has already moved,
not just that the velocity is hot. RSI alone can flag a freshly
strong name that just printed a one-day rip — but RSI + price-vs-SMA
together say "this is a multi-day winner that bounced into the
overbought zone."

## Worked example — 2026-08-17 18:00 UTC tick

Five focus-list names all rejected on this same pattern (live data
from `fetch_history`, all from the same pulse script):

| Symbol | Close | vs SMA20 | RSI(14) | 60d mom | Verdict |
|---|---|---|---|---|---|
| ETN | $457.74 | +7.30% | 74.7 | +20.0% | chase (was yesterday's "RSI 63" per stale brief) |
| VLO | $349.08 | +11.07% | 79.4 | +44.8% | deeply extended |
| PSX | $240.01 | +12.67% | 77.9 | +33.8% | 5-day winner into overbought |
| LYFT | $17.39 | +7.95% | 68.2 | +29.0% | small-cap chase (also rv 51% — too hot) |
| ABNB | $180.43 | +12.71% | 75.0 | +34.4% | overbought, today -1.97% is a pullback OF a pullback |

Five rejections, one rule. The pulse ran as one `execute_code`
script with a 30-line no-pandas analyzer (sma / RSI Wilder /
realized vol from primitives) on 6mo Yahoo history. ~3 seconds per
symbol, all in one round-trip.

## Companion pattern — RSI < 35 + price below SMA20 + no catalyst

The inverse failure mode: a name has RSI 32 and is -1.3% below
SMA20 (AJG 2026-08-17 18:00Z), but no fresh news. That's a
**falling knife** — not an entry. The +5%/-5% SMA20 half of the
rule still triggers, just on the other side:

- **Extended rejection** (this file): RSI > 70 AND price > +5% SMA20
- **Falling-knife rejection** (sister): RSI < 35 AND price < -2% SMA20 AND no fresh positive catalyst

Both are "the indicator pattern looks tradable but the price action
disagrees." The audit convention is the same
(`decision: no_trade_*`), just different `blocked_by` strings.

## Audit convention

When the rejection is the +5%-above-SMA20 chase, log with a
distinct label so post-mortem can split "no edge" from "edge but
extended":

```python
audit.append(Event.now(
    kind="note",
    decision="no_trade_extended_chase",      # vs no_trade_no_edge
    extended_check={
        "symbol": "VLO",
        "live_rsi": 79.4,
        "live_pct_above_sma20": 11.07,
        "threshold_rsi": 70,
        "threshold_above_sma20_pct": 5.0,
    },
    # ... rest of payload
))
```

Greppable with:
`jq 'select(.decision == "no_trade_extended_chase") | .extended_check'`

This separates the cases where a real catalyst (Trane+Eaton AI
product for ETN) was correctly preserved on the watchlist from
the cases where no thesis existed at all (BKNG/ABNB/COF today).

## Why this didn't surface before

The previous ticks that hit the chase trap (AMZN +15% on 8/5,
AMGN +3.7% on 8/9) were caught by `entry_day_chg_pct > 3%` in
the risk gate — they had already printed a big day. Today's batch
is different: ETN printed +1.38%, VLO +2.17%, PSX +2.74%, LYFT
-0.51%, ABNB -1.97% — all **under the 3% chase gate** because
the big move was the *prior* day(s). The single-day gate passes,
but the multi-day extension doesn't. RSI + price-vs-SMA is the
multi-day extension gate the single-day check leaves open.

If this pattern shows up again on multiple candidates in the same
session, the audit should explicitly count it:
`extended_chase_count: 5` in the top-level payload, so a future
session's first read can decide "this is a chase tape, sit on
hands" before walking through each candidate.

## Detection recipe (no-pandas, ~30 lines)

```python
import sys; sys.path.insert(0, "src")
import trading.data as d

def analyze(sym, range_="6mo"):
    bars = d.fetch_history(sym, range_=range_)
    closes = [b.close for b in bars]
    sma20 = sum(closes[-20:]) / 20
    deltas = [closes[i] - closes[i-1] for i in range(-14, 0)]
    gains = sum(max(d, 0) for d in deltas) / 14
    losses = sum(max(-d, 0) for d in deltas) / 14
    rs = gains / losses if losses else 100
    rsi = 100 - 100 / (1 + rs)
    return {
        "close": closes[-1],
        "sma20": sma20,
        "pct_above_sma20": (closes[-1] / sma20 - 1) * 100,
        "rsi14": rsi,
    }

# Run on the watchlist, print JSON, no audit writes
for s in ["ETN", "VLO", "PSX", "LYFT", "ABNB"]:
    print(s, analyze(s))
```

Works inside `execute_code` (no pandas required, no bash, no
terminal lifecycle_guard). Verified 2026-08-17 18:00Z tick.

## Companion reference

- `references/stale-focus-indicators.md` — the upstream cause
  (focus list's RSI / SMA columns are structurally day-old)
- `references/cron-tick-env.md` § "When the agent is running
  inside `execute_code`" — the no-bash subprocess pattern for
  audit-log writes; the recipe here uses `execute_code`'s
  in-process append directly, since `trading.audit` IS importable
  from the sandbox (it's on PYTHONPATH src/).
