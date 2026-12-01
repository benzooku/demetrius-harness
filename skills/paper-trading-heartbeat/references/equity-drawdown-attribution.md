# Drawdown attribution: "how did equity get from X to Y?"

Recipe for answering a human question of the form *"how did you get from
112000 to 105000?"* on the paper-trading account. This is the
MARK-TO-MARKET sibling of
`references/periodic-audit-and-profit-leak-post-mortem.md` (that file
answers "where is profit leaking over the whole experiment"; this one
answers "explain THIS equity move, and make the numbers tie").

Verified end-to-end on a live 15-trading-session drawdown: per-symbol
reconstruction summed to -7514 against a broker equity delta of -7540,
a $26 residual against fees and IEX-vs-SIP close differences.

## Rule 0: the answer must tie out

A drawdown explanation that does not reconcile to the broker's equity
delta is a story, not an answer. Build the attribution so that

```
sum(per_symbol_contribution) == equity_now - equity_then
```

to within roughly 0.05% of equity (fees + feed differences). Say the
residual out loud if you quote the number. the user reads these.

## Step 1: anchor the two dates from the broker's equity curve

```
mcp__alpaca__get_portfolio_history(period="3M", timeframe="1D", pnl_reset="no_reset")
```

Returns parallel `timestamp` / `equity` arrays (midnight-UTC stamps).
Convert stamps to dates and pick:

- `then` = the last session BEFORE the move you are explaining
- `now` = the current broker equity, read from
  `mcp__alpaca__get_account_info()` — **not** the last point of the
  history array, which is the previous close and will not match the
  live number.

Print the daily curve alongside: the user asks "how did you get from A to
B" because a chart he saw jumped, so name the sessions that carried the
move (in the verified run: a single session carried -2.7k of the -7.5k
because a whole sleeve was liquidated into a gap).

## Step 2: pull the full fill history yourself, do not page the MCP tool

The MCP `get_account_activities` is fine for a quick look but painful
for a window with hundreds of fills: `after=<date>` returns only the
rows after that date up to a small page, and `date=<day>` returns only
that one day's rows.

Use the REST endpoint directly — it pages cleanly on `page_token`:

```bash
set -a; . ~/.hermes/env/alpaca.env; set +a
cd ~/repos/trading-service && .venv/bin/python - <<'PY'
import os, json, urllib.request, urllib.parse
key=os.environ['ALPACA_API_KEY']; sec=os.environ['ALPACA_SECRET_KEY']
def get(u):
    r=urllib.request.Request(u, headers={"APCA-API-KEY-ID":key,"APCA-API-SECRET-KEY":sec})
    return json.load(urllib.request.urlopen(r))
rows=[]; tok=None
while True:
    p={"activity_types":"FILL,DIV","direction":"asc","page_size":100,"until":"2026-11-20"}
    if tok: p["page_token"]=tok
    d=get("https://paper-api.alpaca.markets/v2/account/activities?"+urllib.parse.urlencode(p))
    if not d: break
    rows+=d; tok=d[-1]["id"]
    if len(d)<100: break
json.dump(rows, open('/tmp/fills_all.json','w'))
print(len(rows))
PY
```

The repo venv (`.venv/bin/python`) has `alpaca-py`; the raw REST path
needs only stdlib, so it works with either interpreter. `activity_types=FILL,DIV`
keeps dividends in the series — a dividend is cash you must not lose
when you net cash flows.

Rows that are not fills have no `qty` key. Filter on
`activity_type == "FILL"` before any arithmetic.

## Step 3: mark the window start with a price you can defend

For every symbol held at the window start you need the close of the
LAST SESSION BEFORE the window. Get it from the broker's market data:

```
mcp__alpaca__get_stock_bars(symbols="A,B,C", timeframe="1Day",
                            start="<d-1>", end="<d+1>",
                            feed="iex", adjustment="raw")
```

Two traps here, both of which silently produce wrong marks:

- **The SIP feed 403s on recent data** ("subscription does not permit
  querying recent SIP data"). `feed="iex"` is the working path. IEX
  closes differ slightly from the broker's SIP marks, which is most of
  the residual in the tie-out — say so rather than fudging the table.
- **The repo's own price cache (`data/cache/<SYM>_1y.json`) is stale
  and adjusted.** In the verified run its last bar was 6-13 sessions
  behind the window and its closes are dividend-adjusted, so it does
  not match broker marks. Use it only for long-run context, never for
  the window's anchor marks.

## Step 4: the attribution identity

For each symbol, contribution over the window is:

```
contribution = (end_value + net_cash_flow) - start_value
```

where

- `start_value` = qty held at window start x start close
- `net_cash_flow` = sum over window fills of `+price*qty` for sells and
  `-price*qty` for buys
- `end_value` = qty still open x current price (0 for fully closed)

Sum over all symbols = equity delta, because cash and position value
are the two halves of equity. Symbols bought AND sold inside the window
have `start_value = 0` and contribute pure round-trip P&L.

Reconstruct holdings by replaying the fill stream with average-cost
basis; do not rely on the broker's `avg_entry_price` for a window that
contains re-entries (MPC was bought, sold, re-bought and sold again
inside one session in the verified run).

**Sanity-check the cash side separately:** implied cash at window start
= `equity_then - sum(start_value)`; implied cash now = broker cash
from `get_account_info()`. The change must equal the net fill cash flow
minus fees. If it does not, your fill set is incomplete — go back to
Step 2 before reporting anything.

## Step 5: two views, both required

- **Round-trip realized P&L per trade episode** — the narrative view.
  Pair buys and sells per symbol and list each episode with entry date,
  entry price, exit date, exit price, P&L. This is what shows
  "bought 10/28 at the high of the oil premium, sold 11/04 into the
  gap" and "bought again 90 minutes later, sold lower".
- **Mark-to-market window contribution** — the tie-out view (Step 4).

Reporting only one of them is how a drawdown gets misdescribed.
Realized-only misses the open-book mark; mark-to-market-only misses
the churn story.

## Step 6: beta decomposition

Pull SPY over the same window and state how much of the account move is
market beta versus selection. In the verified run: account -6.7%,
SPY -5.3% over the same window, so roughly four-fifths was beta and
the sleeve amplified it by ~1.4 points. the user wants this separation —
it decides whether the fix is "the strategy" or "the market".

Also quote the peak-to-date number, not "since inception": the
since-inception figure is the flattering one.

## Step 7: the "what made it worse than it had to be" section

After the arithmetic, name the PROCESS failures the audit journal
shows, each tied to dollars. The verified run produced four:

1. The agent explicitly declined to exit a sleeve on a catalyst
   inversion ("a directional macro call here is close to a coin flip")
   while the sleeve was 68% of equity — and the sleeve was what lost.
2. The executor logged fills as `order_rejected`, so positions were
   born with no attached stop and had to be repaired by hand.
3. The engine was concurrency-frozen (`max_new = cap - open = 0`), so
   it approved none of 40 candidates while losing slots stayed occupied.
4. The stop was 16% below entry on a high-ATR name, so a single gap
   decided the whole position.

Cite the journal for each (the audit files under `data/audit/` are
JSONL with `kind` / `payload` / `ts`; `payload.decision`,
`payload.reasoning` carry the text). Then state the concrete fix as a
gate, not a vibe: "cap max ATR-based stop distance and refuse
re-entries within 3 sessions of an exit on the same symbol".

## Step 8: state what you did NOT do

If the question was analysis ("how did you get from X to Y?"), you did
not trade. Say so explicitly in the reply, with the equity/cash/stops
as they stand. the user asks analysis questions in a thread next to a live
heartbeat; silence on whether the book was touched reads as "it was".

## Output shape that worked

Markdown in the Discord thread, no table syntax (Discord does not
render tables):

- one-line headline with the move, the dollar delta, the percent
- the per-symbol contribution list, worst first, as labeled lines
- a short thematic split of the same dollars (energy sleeve, new-entry
  churn, stop-outs, winners)
- the beta line
- the process-failure section
- the fix proposals
- the "did not touch the book" line

Cite numbers from the reconstruction, not from the heartbeat's prose
summary — the heartbeat quotes "since inception" and peak-to-date
figures and does not break the window down per symbol.

## Related

- `references/periodic-audit-and-profit-leak-post-mortem.md` — the
  whole-experiment post-mortem (Phase 0 broker cross-check through
  Phase 4 report). This file is the single-window drill-down and
  reuses its broker-truth discipline.
- SKILL.md rule 5a — broker is ground truth for closed-trade P&L; the
  audit log is the intent journal. Same rule, applied to a window.
