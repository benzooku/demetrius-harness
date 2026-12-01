# Focus-list data hazards — delisted / merger-closing tickers

The daily focus list (`data/focus/YYYY-MM-DD.json`) scores every symbol in
the 190-symbol universe by 1d move + 60d momentum + RSI extremes + volume
spike. Yahoo's price feed keeps publishing the last close for some time
after a take-private merger closes, so a recently-delisted name can sit
at #1 on the focus list for days with a "screaming setup" score that's
actually the merger-closing tape. This reference documents the
verification recipe and the signals that should trigger it.

## Worked example: EA on 2026-08-05

Focus list rank #1, score 36.5, top 5 details:

| field | value | what it actually meant |
|---|---|---|
| `close` | 209.70 | last published pre-delisting print (deal price) |
| `intraday_chg_pct` | -0.10 | flat — the deal closed at the agreed price |
| `mom_60d_pct` | 4.41 | stale baseline; no fresh trading |
| `rsi_14` | 75.5 | "overbought" — but only because the deal price is above the recent mean |
| `vol_20d_pct` | 3.9 | meaningless on a symbol that traded for 30 min total |
| `vol_ratio` | 18.09 | merger-closing tape (institutions tendering) |
| `reasons` | `rsi-overbought`, `vol-spike` | both derived from the deal-close, not from market activity |

A naive read: "RSI 75 + 18× volume + focus list #1 → strong setup." A
correct read: "this symbol is no longer a tradable public equity."

## When to verify (trigger conditions)

Run the data-hazard verification before sizing any focus-list name where
**any one** of the following is true:

- `vol_ratio > 5` AND `rsi > 70` AND `mom_60d` near zero or `0.00%`
- `reasons` array contains `vol-spike` AND `rsi-overbought` AND 1d move < 1%
- The symbol isn't in any of the last 7 days of news flow that you'd
  expect for an actively-traded large cap
- The focus list 60d momentum column is `0.00%` (the "broken feed"
  pitfall in the main skill — could be a feed artifact OR a delisted
  ticker that never had a 60d history in the current window)

## Verification recipe (one web_search)

```
web_search("<SYM> merger acquisition take-private announcement 2026")
```

Look for any of the following in the first 5 results:

1. **SEC 8-K filing** (stocktitan.net/sec-filings, sec.gov) —
   "Material Event" or "Completion of Merger" — definitive proof.
2. **Trade publication coverage** (TipRanks, MarketBeat, Investing.com) —
   "goes private", "merger closing", "delisting", "consortium".
3. **Tertiary source** (Wccftech, gurufocus, simplywall.st) — confirms
   the date and the buyer identity.

If 2+ of 3 sources confirm a deal close, drop the name with a
`data_hazards: ['EA: take-private completion 2026-08-04 (PIF-led
Oak-Eagle); no longer tradable public equity']` field in the note's
payload. Subsequent ticks can grep for this string and not re-evaluate
the name.

## What NOT to do

- **Do not** size the order and let `risk.check()` reject it for a
  universe-membership reason. The `ALLOWED_UNIVERSE` is a YAML list
  updated infrequently; a recently-delisted name may still be in the
  list (until the next rebalance) even though it's untradable. The
  data-hazard check is upstream of the universe check.
- **Do not** trust the 60d momentum column as a disambiguator. A
  delisted name can have any 60d value depending on when the deal was
  announced; the `0.00%` value is suggestive but not definitive.
- **Do not** file this as `data_quality` in `watchlist_next` —
  `data_hazards` is the more specific tag, and it tells the next tick
  exactly what was checked.

## When to add a name to the do-not-trade list (permanent)

If the verification confirms a completed merger with no relisting
announced, log it in the note's `data_hazards` field every tick for
**the rest of the week** (the focus list will re-rank it daily until
the universe rebalances). Once the universe rebalances and the symbol
disappears from the focus list, the do-not-trade flag can be retired
from the note.

## Generalization to other "stale" patterns

The same verification recipe catches other focus-list hazards, not
just take-privates:

- **Halted tickers** (SEC investigation, news pending) — the score
  may show "vol-spike" from the halt-day's last prints
- **Reverse splits** that haven't re-stabilized in the price feed
- **Spinoffs** that the index hasn't added to the universe yet (the
  parent drops, the spinoff has a thin 60d history)

For each, the trigger is the same: focus-list score is high but the
underlying data doesn't make sense. The verification is one
`web_search` away.
