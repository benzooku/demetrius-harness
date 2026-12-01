# After-hours reaction reads and print-gap history (2026-10-22)

Three mechanical traps found on the 2026-10-22 post-close ticks (20:00Z,
20:30Z, 22:05Z). All produced plausible-looking numbers that would have
inverted a decision.

Sections: 1 = the `overnight` feed's off-by-one bar. 1a = "no after-hours
discovery" is a feed-choice error (the correction that overturned the 20:30Z
tick's conclusion). 1b = the brief's movers table can carry a price no session
produced. 1c = a search engine answers "Q3 beat" with LAST YEAR'S print.
2 = a print-gap history is a measurement, not an inherited number.

---

## 1. The `overnight` feed's "today" bar is YESTERDAY'S OVERNIGHT SESSION

**Trap.** Alpaca's `feed=overnight` bars are stamped by SESSION DATE, and the
overnight session that begins at 20:00 ET on day D is stamped D+1. On the
morning of 2026-10-22 the overnight bar labelled `2026-10-22T00:00:00Z` showed
NEM $114.19 vs a prior $116.18 — but that is the session running
2026-10-21 20:00 ET -> 2026-10-22 04:00 ET. It **pre-dates the 10/22 after-close
print entirely.**

A future-me reading it as "the market's reaction to tonight's print" is reading
a session that happened BEFORE the news. On 10/22 this was not a near-miss: the
same afternoon, NEM's print had just landed at 20:05:53Z and the decision hinged
entirely on whether the tape had accepted the beat.

**The 10/22 after-close reaction was unreadable on the instruments the 20:30Z
tick happened to check (see 1a below — it WAS readable on the default trades
feed, so this conclusion was wrong and was corrected at 22:05Z):**

- IEX snapshot: NEM bid `$107.78`, `ask=0`, `ask-size=0` — an **empty-side
  quote artifact**, NOT a -5.4% move. The 20:00Z tick reached the same
  conclusion independently.
- 5-minute IEX bars stop at the 19:55Z close bar — IEX does not print extended
  hours.

**Rules.**

1. When reading an `overnight` bar, check its `latestTrade.t`. If that
   timestamp is EARLIER than the print's publication time, the bar cannot be a
   reaction to that print.
2. `overnight` bars are useful for the session that PRECEDED a regular session
   you already have — not for a print that landed after the bell.
3. Never journal an after-hours reaction from an empty-side quote artifact
   (`ask=0` or `ask-size=0`). Treat it as **no data**, not as a move.
4. If the print reaction is genuinely unreadable, that IS the finding. Journal
   "no after-hours discovery on this feed" and carry the decision to the next
   live-tape slot.
5. `boats` is the other extended-hours source and is worth one extra snapshot
   call when a print lands after the bell.

### 1a. "No after-hours discovery" is usually a FEED-CHOICE error (added 2026-10-22 22:05Z)

**The 20:30Z tick on 2026-10-22 got this WRONG, and the correction is
material.** That tick journalled, for the NEM print: *"There is NO
after-hours price discovery on this feed... the IEX snapshot shows NEM bid
$107.78 with ask=0 / ask-size=0 — an empty-side artifact."* Both halves of
that were true and the conclusion was still wrong. **The default trades feed
carries the extended-hours prints; the IEX feed does not.**

Verified on the same paper account, same session:

| source | result for NEM after 20:00Z |
|---|---|
| `get_stock_trades(symbols="NEM")` — DEFAULT feed | **14 prints, $115.70–$115.84, 21:47:48Z–21:51:12Z**, venues D/K/P/T, sizes 5–288 sh |
| `get_stock_trades(..., feed="iex")` | **zero trades** |
| `get_stock_trades(..., feed="sip")` | 403 `subscription does not permit querying recent SIP data` |
| `get_stock_snapshot` | bid $107.78 / ask $0 / ask-size $0 — **artifact, no data** |

Cross-confirmed independently at the time by three web sources: Investing.com
("lifted the stock back above its previous close to trade at $115.67"; quote
page "last after hours stock price is 115.99"), Kraken ("after-hours price
today is $115.50").

**Rules.**

1. **Before journaling "no after-hours discovery", call `get_stock_trades`
   with the DEFAULT feed** and an explicit `start`/`end` window covering the
   post-close period. The snapshot's `latestQuote` is NOT an extended-hours
   source — it returns the last regular-session quote or an empty-side
   artifact.
2. **An empty-side quote artifact is evidence about the quote, not about the
   market.** `ask=0` / `ask-size=0` says the venue had no offer; it does not
   say the stock fell 5%. Rule 3 above ("treat it as no data") is right, but
   "no data from this instrument" ≠ "no data exists". Find another instrument.
3. **Cross-confirm every after-hours print against two independent web
   sources** before it drives a decision — an unconfirmed single-feed print is
   exactly the thin-tape artifact the skill warns about elsewhere.
4. **A reaction that is readable but AMBIGUOUS is still a finding, and it
   changes the condition.** NEM's after-hours print was +1.63% off the
   $113.94 close but **still −1.18% below the $117.18 pre-print close** — a
   partial claw-back of a −2.76% gold-driven session, not the market paying
   up for the beat. That is a *different* condition leg than "unreadable":
   the tape leg went from unknown to observed-and-NOT-satisfied. It also
   added a sharper fourth leg to the next tick's condition — **do not enter
   if the live price is already above the pre-print close**, because a gap
   past it means the catalyst is paid for and the R:R is gone.

**Detection assert.** If a note contains the phrase "no after-hours
discovery" or "after-hours reaction is unreadable", grep the audit log for a
`get_stock_trades` result covering the post-close window on the DEFAULT feed.
If there is none, the tick concluded absence from the wrong instrument.

### 1b. Sibling trap — the brief's movers table can carry a price no session produced (2026-10-22 22:05Z)

In the same tick, the brief showed NEM "close $202.63, prev $245.81,
−17.57%" while the broker's IEX daily bar read close **$113.94**, open
$113.645, high $114.285, low $111.405 (prev close $117.18) — the real session
was **−2.76%**. The Yahoo cache independently reads a $114.11 close on
9,562,324 shares. The brief's $202.63 row matches no session on the tape; it
is a data error.

**Rule:** for any candidate the brief ranks as a large mover, re-read the
broker's `dailyBar` / `prevDailyBar` before using the brief's close, prev
close, or Δ%. A brief row that matches no session is a data error, not a
signal — and a fabricated −17.57% print would have looked like a crash worth
catching. (See also `stale-context-data.md`.)

**Detection assert.** Before writing "the market reacted X% to the print",
confirm the quote's timestamp is AFTER the print's publication timestamp.

### 1c. A search engine will answer "COMPANY Q3 BEAT" with LAST YEAR'S print (added 2026-10-22, moved out of SKILL.md for size)

**Trap.** On 10/22 Newmont (NEM) released Q3 after the close; the release was
NOT on the wire or indexed by 20:10Z, so the tick correctly journalled no
numbers and carried the evaluation to the pre-open. Searching "Newmont Q3 2026
results" surfaced a confident-looking cluster of headlines: "adjusted earnings
of **$1.71** per share against a consensus of **$1.44**, revenue hit **$5.52
billion**" — but those are the **Q3 2025** numbers (reported Oct 2025; Zacks
consensus was $1.29, YoY $0.81, revenue $5.52B vs $5.524B in Q3 2025). Tonight's
Q3 2026 consensus is EPS ~$1.94 and revenue ~$6.01–6.26B: a different shape
entirely. The trap is that $1.71 > $1.44 *reads exactly like a beat*, and
"$5.52B vs $5.27B expected" reads exactly like a revenue beat — so the error is
invisible to a plausibility check, which is the only check most ticks apply.

**Rules.**

1. When an after-close print is not on the wire, journal the ABSENCE of
   numbers and carry the evaluation — do not fill the gap with a search result.
2. Before journalling ANY print number, verify it belongs to the period being
   discussed: compare the headline revenue against the PRIOR-YEAR revenue
   named in the same article (TokenPost's Q3 2026 preview says "compared with
   $5.524 billion in the third quarter of 2025" — so a headline "$5.52 billion"
   is the 2025 figure).
3. Cross-check the year-ago comparison embedded in the source rather than the
   headline number alone.
4. A stale headline is not a neutral event — journalling last year's beat as
   tonight's would have manufactured a catalyst for a name with a real
   print-gap history.

**Detection assert.** For any print number, write down the fiscal quarter it
belongs to and confirm it equals the quarter in question; if the article's own
year-ago comparison matches the headline figure, the headline is the wrong
year. Verified 2026-10-22 20:00Z (NEM).

---

## 2. A print-gap history is a MEASUREMENT, not an inherited number

**Trap.** Three consecutive ticks (18:30Z, 19:30Z, 20:00Z on 2026-10-22)
carried the phrase *"NEM's own +/-5-9% print-gap history"* as an established
fact, and used it to argue a pre-open NEM entry "is not a risk unit."

Pulling 267 IEX daily bars and measuring the four actual print reactions gave:

| NEM print | release date | next-session OPEN gap | that session close |
|---|---|---|---|
| Q3 2025 | 2025-10-23 | **-7.52%** | -6.23% |
| Q4 / FY2025 + 2026 guidance | 2026-02-19 | **-2.40%** | -2.54% |
| Q1 2026 | 2026-04-23 | **+3.88%** | +8.71% |
| Q2 2026 | 2026-07-23 | **-1.37%** | -1.64% |

So the *conclusion* survived but the *number* was a MAX presented as a RANGE:
**3 of the last 4 prints gapped less than 4%, and only 1 gapped through a
1.5xATR stop.** That flips tomorrow's action from "skip" to "size it as a gap
bet" — a materially different trade from the same prose.

Overall overnight-gap distribution over the same 266 sessions: stdev 2.36%,
mean +0.02%, worst -9.43%, best +7.95%; only 6 of 266 sessions gapped below
-4.83% (a 1.5xATR stop) and 12 exceeded +/-5% in either direction.

**Rules.**

1. Never inherit a distribution statistic about a name across ticks. Measure
   it from bars before reasoning from it.
2. A claimed gap history must be stated as a **sample size plus the individual
   observations**, because "±5-9%" and "3 of 4 under 4%, one at -7.5%" license
   opposite trades.
3. When a prior tick's NUMBER is wrong but its CONCLUSION survives, log it as
   an explicit correction naming the prior event id and the measurement. Do
   not silently propagate the old phrasing forward.

**Recipe** (fetch, parse in-process, never hand-transcribe a 267-bar series):

```python
url = ("https://data.alpaca.markets/v2/stocks/NEM/bars"
       "?timeframe=1Day&start=2025-10-01T00:00:00Z&limit=1000&adjustment=raw&feed=iex")
r = subprocess.run(["curl", "-s",
                    "-H", f"APCA-API-KEY-ID: {key}",
                    "-H", f"APCA-API-SECRET-KEY: {sec}", url],
                   capture_output=True, text=True)
bars = json.loads(r.stdout)["bars"]          # {t,o,h,l,c,v,n,vw}
m = {b["t"][:10]: (float(b["o"]), float(b["h"]), float(b["l"]),
                   float(b["c"]), int(b["v"])) for b in bars}
ds = sorted(m)
# gap for a print date = next session's OPEN vs the print day's CLOSE
i = ds.index("2026-07-23")
gap_pct = (m[ds[i+1]][0] / m[ds[i]][3] - 1) * 100
```

Get the print dates from the company's own IR release list, not from a memory
of "it printed recently." See `stale-context-data.md` for the sibling class of
failure (stale 1d tables and stale focus-file indicators).

**Detection assert.** If a note contains a "+/-N%" gap or range statistic for a
symbol, grep the audit log for a measurement event backing it. If there is
none, the number is folklore and must be re-derived before it drives a
decision.
