# Execution, Validation and Broker-Fidelity Pitfalls

Split out of `SKILL.md` on 2026-10-27 to keep the skill file under
its size limit. These are the long-form pitfalls that used to sit
inline.

3c. **A GTC protective stop HOLDS the entire position qty as `held_for_orders`.
    A market sell of a partial of that position gets 403 "insufficient qty"
    (existing_qty=N, held_for_orders=N).** Hit on MRNA 2026-08-13 14:23 UTC:
    tried to market-sell 100 of 176 MRNA sh while a $52 GTC stop held the
    full 176 → rejected with `available=0, held_for_orders=176`. The broker
    treats the open stop as reserving all the qty for its conditional sell,
    not just enough to cover the trigger. **Two correct levers**:
    (a) `replace_order_by_id` to retighten the stop itself (atomic: cancels
    the old stop, creates the new one — qty stays reserved the whole time,
    no naked gap). This is the right move when the existing stop is just
    under-calibrated. (b) Reduce qty on the stop first (cancel + replace with a
    smaller stop leaving the rest naked — risky), then market-sell the rest.
    **The wrong move**: market-selling through the held qty and hoping — it
    403s every time. **Detection on every tick**: when you intend a partial
    sell, first call `mcp__alpaca__get_orders(status="open")` for the symbol;
    if a stop exists, the held qty tells you the ceiling for any market
    sell is 0. Full atomic-replace recipe + verified payload in
    `references/stop-attached-discipline.md` § "Stop holds qty as held_for_orders".

## Files in this skill

- `references/after-hours-reaction-and-gap-history.md` — the `overnight` feed's "today" bar is YESTERDAY's session (off by one; cannot be the post-print reaction), empty-side quote artifacts are NO data about the MARKET (find another instrument — the default `get_stock_trades` feed DOES carry extended-hours prints where `feed="iex"` returns zero), the brief's movers table can carry a price that NO session produced (re-read the broker's `dailyBar` for any large mover), a search engine answers "Q3 beat" with LAST YEAR's print, and a print-gap history is a MEASUREMENT (sample size + individual observations) not an inherited "+/-N%" figure. Verified 2026-10-22 (NEM print).
- `references/tick-pitfalls.md` — the audit/wrapper/guard failure modes
  with detection asserts, plus the cheap MCP clock + GTC-stops check.
- `references/position-cap-and-preopen-stops.md` — the position cap as
  binding constraint (`no_trade_at_position_cap` label), the
  workflow for bumping it (config → boundary test → pytest → commit,
  verified 2026-08-21 5→10), the **stop-with-entry rule** (every buy
  `Order` must have a protective stop or the gate rejects — verified
  2026-08-21 17:00Z when three open positions sat without GTC stops),
  the `stops_in_strike_range` audit field, the FIFO closed-trade P&L
  recipe, and the rule against touching stops in pre-market thin tape.
- `references/extended-pulse-rejection.md` — the RSI > 70 + price > 5%
  above SMA20 rule for live-data chase rejection. The multi-day
  extension gate the single-day `entry_day_chg_pct > 3%` chase
  filter leaves open (5 rejections on one 2026-08-17 18:00Z pulse).
  Includes a no-pandas stdlib analyzer.
- `references/three-filter-block.md` — when three filters land on the
  same candidate at once (per-symbol cap via appreciation + sub-threshold
  freshness + counter-signal piece), the add thesis fails by
  construction. Worked MRNA 2026-08-17 15:00Z tick. Also covers the
  sector-lead-vs-sector-avg divergence signal.
- `references/stale-context-data.md` — the context block silently
  showing the prior session's prices. Mechanism (pre-open cache warm +
  24h TTL), measured blast radius, how it inverts the no-chase gate and
  manufactures false theses, cross-validation recipe against the broker,
  and the fix. Read when any Δ%/rotation number drives a decision. Also
  covers two sister failures: MCP snapshot timestamps that are
  themselves pre-open stale, and universe members with broken
  microstructure (10x+ bid/ask spread, days-old `latestTrade.t`).
- `references/stale-focus-indicators.md` — **sister failure to
  `intraday_chg_pct` staleness, but for the indicator columns.**
  The focus list reports `rsi(14)`, `mom_60d_pct`, 20d relvol
  computed at 09:00 ET pre-open; reading them as live at 17:00 UTC
  inverts the trade in the *opposite* direction (chase into names
  that look "buyable on a pullback" but are overbought). Worked
  example: ETN 2026-08-17 17:00Z (brief RSI 63.0 vs live 74.7 — chase
  saved by a `fetch_history` re-check). Same 5s detection recipe as
  the 1d staleness, plus an audit field convention
  (`decision: no_trade_stale_indicator_setup_exhausted`).
- `references/inherited-audit-pollution.md` — what to do when a prior
  tick's `blocked_by` claim was factually wrong (e.g. agent wrote
  `TRADING_DRY_RUN=1` when env was actually `0`, leaving a ghost
  `would_have_submitted=true` order that never fired). The audit log is
  append-only, so you can't edit the prior entry — but you CAN log a
  current tick that names the prior entry by `id`, records what the env
  actually was, and corrects the record without rewriting history.
- `references/cron-tick-env.md` — Python venv dance, env-source patterns,
  weekend/overnight submit semantics, wrapper-object surface, and the
  "**grep is not the source**" rule for standalone one-shot scripts
  (verified 2026-08-14 14:00 UTC — the discipline is to source
  `os.environ` before `audit.append()` is called).
- `hermes-cron-jobs` — the umbrella for the heartbeat's delivery
  mechanism (cron jobs, schedules, debugging). It also carries the
  procedure for answering "which LLM does the heartbeat actually run
  on?": the job's `model`/`provider` fields are null so it inherits the
  global `config.yaml` default, the `model_snapshot` in `jobs.json` is a
  stale creation-time value, and the ground truth is the `API call ...
  model=` lines in `~/.hermes/logs/agent.log` for the
  `cron_<job_id>_<timestamp>` session.
- `references/cross-tick-escalation-check.md` — for any candidate that
  survived the prior tick, check whether it has gotten cheaper or more
  expensive since. The no-chase filter is point-in-time; this catches
  "valid catalyst, but the entry is worse than it was an hour ago."
- `references/event-payload-convention.md` — the FLAT-payload rule with
  worked examples and a `jq` verification one-liner.
- `references/weekend-market-closed-ticks.md` — recurring Sunday/holiday
  pattern where 4-12 consecutive ticks see identical context; how to log
  them honestly without inventing variation. **Also covers the weekday
  pre-open 07:00-13:00 UTC window** with the `no_trade_market_closed_pre_open`
  label — same discipline, but `next_action` is "today's 09:30 ET open".
- `references/sunday-pre-open-preview.md` — the **Sunday pre-open preview
  tick** (`0 15 * * 0` cron) is a *planning* tick for Monday open, NOT a
  same-day no-op. Decision label `no_trade_planning_tick`, explicit
  position review for Monday open, candidate evaluations deferred to
  13:30 UTC live tape, and `experiment_status_note` for the
  PLAN-vs-cron deadline ambiguity. Verified 2026-08-16 13:04Z tick.
- `references/pre-open-nochase-corollary.md` — the pre-open variant of
  no-chase: don't queue MOO orders on +N% gap candidates pre-open.
  **Now also covers the sibling case** of fresh positive catalyst +
  stock opens DOWN (contrarian fade — risk gate passes but strategy
  gate declines, log as `PASS_GATE` not `REJECTED` to disambiguate
  from the gate-rejected no-chase case), and the diagnostic
  pre-trade pattern (run `risk.check()` on candidates before
  `order_intent` for evidence-rich `candidates_considered`).
- `references/data-hazard-focus-list.md` — empty/zero-byte focus files
  fall back to movers only; how to detect and document.
- `references/focus-list-blindspot-de-rated-catalyst.md` — **the focus
  list is momentum-scored, so it structurally cannot surface a de-rated
  name with a fresh catalyst.** Union the candidate set with the
  universe earnings calendar (read *today's* reporters, not just
  tomorrow's). "Not on the focus list" is no information, not a negative
  signal. Worked example: RTX on 2026-10-20 — +27% EPS beat, third
  guidance raise, record $340B backlog, absent from the focus top-30
  because 60d momentum was -10.5%. Also carries the same-ticker
  contrast against the failed 2026-08-18 RTX entry.
- `references/thesis-reassessment.md` — when to walk away from an open
  position even though the original thesis still "works".
- `references/ratio-ceiling-and-condition-preconditions.md` — the R:R
  entry ceiling (`max_entry = (2*stop + target)/3`) so a gap up on GOOD
  news becomes an automatic skip, and re-reading a queued condition's
  *news* leg (not just its price leg) against new information before
  carrying it forward. Verified 2026-10-25 (REGN/NVDA).
- `references/stop-attachment.md` / `stop-attached-discipline.md` —
  TIF=DAY bracket order pitfalls and the market-order-with-manual-stop
  workaround.
- `references/broker-reconciliation.md` / `audit-broker-reconciliation.md` —
  comparing audit journal vs broker fills to find dropped events.
- `references/oco-bracket-lifecycle.md` — what happens to the stop side
  when the entry leg fills.
- `references/verifying-code-changes.md` — pre-commit checklist.
- `references/trim-flip-flop-discipline.md` — same-thesis
  consecutive-tick flip-flop on trims/sells: if the prior tick
  explicitly deferred a candidate and nothing material has changed,
  carry the decision forward. Don't re-build the Order on inertia.
  Includes the MRNA 2026-08-13 worked example (trim wanted 13:00Z,
  blocked by stop 14:25Z, no_trade 15:00Z, must-resist at 16:00Z)
  and the `prior_tick_carry_forward` audit field convention.
- `references/no-news-edge-trap.md` — a name can pass every hard filter
  (universe, no-chase, position count, exposure) and still have no
  thesis. TA-only signals are not a thesis; the news block must carry
  a fresh, market-moving reason. Decision: no_trade_no_catalyst_above_chase_filter.
- `references/squeeze-escape-live-price-check.md` — the inverse of the
  squeeze: same name, same catalyst, day move has eased from "blocked"
  to "passes" within the session. How to validate `entry_day_chg_pct`
  from a live source (Yahoo chart API via curl, used because
  `mcp__alpaca__*` is not reachable from `execute_code`) and the
  decision rule for acting on the easing. Worked example: TTWO 2026-08-10
  19:00 UTC (+3.06% blocked at 17:00 → +2.76% passes at 19:00).
- `references/binary-catalyst-mrna-2026-08-03.md` — case study on a binary
  catalyst (FDA) where the trade was right and the timing was wrong.
- `references/post-mortem-2026-08-09.md` — full 10-day experiment review:
  the 4 fills, the backtest verdict (-1.42% vs SPY +20.16%), what worked,
  what didn't, the structural fixes applied. Pair with the MRNA case
  above for the complete empirical record.
- `references/current-state-2026-09-17.md` — broker-verified snapshot
  of the system as of 2026-10-09 (day 67, +12.72%, MRNA closed for
  +$14,120 carrying 83% of realized profit, 6 positions, 51% cash).
  **Read this FIRST** before any review session: the 8/9 and 8/26
  post-mortems are *what went wrong and how we fixed it*; 9/5 is the
  ADBE/RTX shape-of-thesis lesson; this file is *where the system
  actually is now*. Filename kept across refreshes so future agents
  load the same path; bump-check the frontmatter `as_of` field for
  currency. Includes closed-trade FIFO attribution, a "what changed
  since 9/17" delta table, and pushback for "the portfolio looks
  bad / no recent trades" sessions (the answer is usually "the agent
  is waiting for the next catalyst window — verify before
  overhauling").
- `references/post-mortem-2026-08-26.md` — broker-verified post-mortem
  on day 26 (+12.54% closed-equity, +$12,544 realized P&L from 5
  closed trades). **Re-verifies the 2026-08-09 numbers against the
  broker** and finds the 8/21 follow-up was under-reporting MRNA by
  16x (claimed +$904, actual +$14,130). Documents the trail-stop
  module, extension gate, 30-min cadence, earnings calendar, and the
  80% exposure cap. Required reading before any future post-mortem —
  it establishes the broker-truth workflow the periodic-audit recipe
  now requires.
- `references/post-mortem-2026-09-05-adbe-rtx.md` — post-mortem on
  the ADBE pre-stage (−$684 in 21 hours) and RTX 17-day hold
  (−$1,134). Same root cause: a chase dressed as a pre-stage or
  post-event entry. Codifies the **shape-of-thesis check** (now in
  `SKILL.md` Strategy rule 2) and documents the audit-log
  `stop_filled` integrity gap (now in `SKILL.md` pitfall 0j). The
  ADBE loss was contained by the 8/21 stop-required gate fix; the RTX
  loss pre-dates it.
- `references/periodic-audit-and-profit-leak-post-mortem.md` — the
  reusable 4-phase methodology for "what's actually happening" sessions
  (live snapshot → audit-log inventory → pattern audit → recommendation
  report). Verified 2026-08-21 on day 14 (+12.7% closed-equity). Use
  whenever the user asks "evaluate the system" or "look at the trades".
- `templates/no-trade-note.py` — `log_no_trade_note()` enforces
  the flat-payload convention by construction; the safest path for any
  no-trade tick (weekend or live session).

**When `terminal()` rejects a multi-line Python script with "embedded
null byte" but `bash -lc "..."` also trips the same guard on long
content, the verified 2026-08-17 13:00Z tick pattern is:
`execute_code` + `subprocess.run(["bash", "-lc", "set -a; source
~/.hermes/env/alpaca.env; set +a; PYTHONPATH=... exec python3 /tmp/<file>"])` —
write the script to `/tmp/<file>` via `write_file`, then exec via
subprocess.run. Pass `env=env_dict_populated_from_env_file` so the
child Python sees the keys regardless of how bash parsed them.
Documented at `references/cron-tick-env.md` § "MCP server unreachable
but alpaca-py SDK still works" — the same recipe covers both the
heredoc failure mode and the env-source failure mode.

0z. **The ticker that made your money becomes a LURE when it hosts a differently-SHAPED catalyst.** Added 2026-10-21 (20:30Z tick). MRNA is 83% of this experiment's realized profit (the 8/3 PDUFA entry, +$14,130) and the #1 name on every momentum focus list. On 10/21 the MarketWatch block carried "Moderna is about to release the trial results for its cancer vaccine. A lot is riding on this data," and Moderna's own ESMO release confirmed LBA1-INTerpath-001 on Sat Oct 24 — a 3-day lead, a named catalyst, +340% 60d momentum, on the exact ticker the book remembers. It was still the wrong trade: the INTerpath-001 topline (RFS and DMFS both met) has been PUBLIC since 2026-08-19, so Oct 24 is detailed subgroup data on a DECIDED trial — a poster, not a binary. **Rule: pattern-match the CATALYST SHAPE, not the ticker.** Ask specifically: *is the primary outcome still unknown?* If no, the familiarity of the ticker is evidence of nothing and the MRNA-8/3 lesson (pre-stage a KNOWN-OUTCOME BINARY) does not transfer to a poster. The tell is the shape test applied to the CATALYST rather than the chart: what binary defends the position if it gaps 5% before the event? For a poster on a decided trial, nothing does. This was the third instance of the same shape today (MRK ESMO, BIIB ASN, GILD IDWeek) — the first two were declined without this temptation; MRNA needed the extra guard precisely because it is the name the book remembers.

0aa. **A STALE focus-list RSI can flip the EXTENSION GATE, and the stale value is the permissive one.** Added 2026-10-21 (20:30Z tick). `data/focus/YYYY-MM-DD.json` is built pre-open (09:00 ET) from the PRIOR session's close. For MRNA on 10/21 it carried `rsi_14: 68.3` computed at the 10/20 close of $242.34; the live Wilder RSI(14) on the 10/21 raw IEX close of $245.81 is **71.20**. The extension gate fires on `rsi_14 > 70 AND mom_20d_pct > +10%`, so the stale 68.3 would have PASSED it and the live 71.20 FAILS it. The same tick's prior note recorded MRNA at "+4.40% on the day" when the broker's close-to-close was +1.54%. **Rule: recompute RSI and momentum from live bars before you let the gate decide anything; the focus file is a candidate GENERATOR, never a gate input.** This is the same class as `references/stale-focus-indicators.md` (ETN 2026-08-17), but the mechanism matters: a merely-wrong stale indicator loses a trade, whereas one that is wrong in the PERMISSIVE direction can let a chase through the very gate designed to catch it. **Detection assert:** if a candidate's gate verdict would differ between the focus value and a live recompute, the live value governs and the focus value is logged as stale in the audit payload.

0bb. **A protective GTC stop submitted in the same breath as a market BUY can be rejected 403 "potential wash trade detected / opposite side market-stop order exists" — and the position is then NAKED.** Added 2026-10-22. The Alpaca paper account's wash-trade guard rejects an opposite-side (sell stop) order when it lands while the market order on the same symbol is still fresh/pending. Verified live on the HON entry: the market buy filled 45 sh @ $215.77 and the immediately-following `StopOrderRequest` (45 sh @ $203.50, GTC) was rejected 403 `potential wash trade detected / opposite side market-stop order exists`. The position existed at the broker with NO protective stop for a measured **42.4s** until a retry after the market order reached `FILLED` was accepted on the first attempt. **Why this matters:** the stop-attached discipline says "submit the market order, then immediately submit the GTC stop" — that instruction is CORRECT in intent but the implementation can fail open and leave a real position with undefined max loss, which is exactly the 2026-08-21 RTX failure mode the stop-required gate was built to prevent. **Rules:** (a) treat the first 403 as a TRANSIENT retry — back off, then retry the SAME stop (read `get_orders(status=OPEN)` first so you never double-cover); (b) the guard releases once the market order is `FILLED`, not merely submitted — poll `get_order_by_id` until `filled_qty > 0` and status ends with `FILLED` before submitting the stop; (c) submit via the SDK (`StopOrderRequest`, `TimeInForce.GTC`, `side=SELL`) — the MCP `place_stock_order` path additionally has the `qty`-as-string coercion bug (pitfall 3d); (d) **VERIFY by read-back** (`get_order_by_id`: `type=stop`, `side=sell`, `time_in_force=gtc`, `status=new`, `qty == position qty`) and confirm `position.qty_available == 0`; (e) log the measured naked window in `order_sent` — a future-me reading only "APPROVED" + "filled" would never know the gap existed. **Detection assert:** after any market entry, assert that an OPEN sell-stop for the full position qty exists BEFORE doing any thesis evaluation; if it doesn't, stop everything and attach it first.

0dd. **"No after-hours discovery on this feed" is usually a FEED-CHOICE error, and the brief's movers table can carry a price that NO session produced.** Added 2026-10-22 (22:05Z tick). Two instrument-level errors in the same tick, both of which would have changed a decision. **(1) The NEM print reaction WAS readable.** The 20:30Z tick journalled "There is NO after-hours price discovery on this feed" (an empty-side IEX quote artifact) and carried the decision forward as unobservable — both halves true, conclusion wrong: `get_stock_trades(symbols="NEM")` on the **DEFAULT feed** returns 14 after-hours prints at $115.70-$115.84, while `feed="iex"` returns zero post-20:00Z trades and `feed="sip"` returns 403. The snapshot's `latestQuote` is not an extended-hours source; cross-confirmed against three independent web sources. **(2) The brief's movers table showed NEM "close $202.63, prev $245.81, -17.57%"** - a price matching no session on the tape: the broker's IEX daily bar reads close **$113.94**, prev close $117.18, i.e. the real session was **-2.76%** (the Yahoo cache independently reads $114.11). A fabricated -17.57% print would have looked like a crash worth catching. **Rules:** (a) before journaling "no after-hours discovery", call `get_stock_trades` on the DEFAULT feed with an explicit post-close `start`/`end` window; (b) an empty-side quote artifact is evidence about the QUOTE, not about the MARKET - "no data from this instrument" is not "no data exists", so find another instrument; (c) cross-confirm every after-hours print against two independent web sources before it drives a decision; (d) **re-read the broker's `dailyBar`/`prevDailyBar` for any name the brief ranks as a large mover** - a brief row matching no session is a data error, not a signal; (e) a reaction that is readable but AMBIGUOUS is still a finding: NEM's $115.80 is +1.63% off the $113.94 close but **-1.18% below the $117.18 pre-print close** - a partial claw-back, not the market paying up - which converted the tape leg from "unknown" to "observed and NOT satisfied" and added a sharper condition leg: **do not enter if the live price is already above the pre-print close**, because a gap past it means the catalyst is paid for and the R:R is gone. **Detection assert:** if a note says "no after-hours discovery", grep the audit log for a default-feed `get_stock_trades` covering the post-close window; if there is none, absence was concluded from the wrong instrument. Full recipe in `references/after-hours-reaction-and-gap-history.md`.0ee. **A fresh-catalyst entry has a PRICE CEILING set by the R:R requirement, and a queued exit condition has a NEWS LEG that can invert between ticks.** Added 2026-10-25 (Sunday preview). **(a) The R:R ceiling:** the only entry satisfying 2:1 reward:risk is at or below `(2*stop + target)/3` — REGN with stop $778 / target $859.34 (52w high) caps at **$805.11**, on Friday's $805.02 close, so the trade was live only on a flat-to-DOWN open. A gap up to $820 (+1.9% day) still passes the 3% no-chase gate while collapsing R:R to 1.39:1 — the no-chase filter is far too loose to catch this, and the headline gets MORE attractive exactly when the trade gets WORSE. Make the ceiling part of the entry trigger; a gap up then becomes an automatic skip because the ratio broke. The same arithmetic can kill a candidate outright: ABBV's post-close FDA approval gave **0.75:1** against any structural target — so compute R:R against STRUCTURAL levels (prior swing low, 52w high) before arguing about a candidate. **(b) The news leg:** the standing NVDA rule was "close below $206.89 with NO fresh positive catalyst → manual exit". Carrying it forward as a pure price rule imports a stale conclusion, because three fresh POSITIVE NVDA catalysts landed over the weekend (AI-RAN, HUMAIN, Higgsfield) — the news leg had INVERTED while the price leg had not fired. For every queued condition, list its legs and re-verify each against NEW information, not just the price leg; any clause containing "no fresh catalyst" / "catalyst intact" is news-dependent and must be re-read. Where two legs pull in opposite ways (SLB: "no de-escalation" requires escalation while "≤ $51.04" requires a sell-off), label it `carried_forward_not_fireable` rather than live. Corollary: a rating **maintained** at the same rating and target (Seaport NVDA Sell, $180) is not a rating action — the mirror of pitfall 0t. Full recipe: `references/ratio-ceiling-and-condition-preconditions.md`.

0w. **A RATE LIMIT (HTTP 429) can silently delete a trading session, and the audit log CANNOT distinguish a dead slot from a no-trade.** Added 2026-10-21. The trading-heartbeat cron (job `46cb844dfc2e`) dispatched at 21:00 and 21:30 CEST on 2026-10-21 and BOTH runs died with `RuntimeError: HTTP 429: Token Plan usage limit reached` — the final 90 minutes of the session ran with NO agent, including the 19:30Z slot that the skill designates as "the last one with a live, fillable market." The audit log contains **zero** events for those slots, which is byte-for-byte indistinguishable from "the agent considered everything and chose not to act." The 20:00Z tick discovered this only because it cross-checked `hermes cron runs`. **Detection assert (run this at the START of every tick):** compare the audit log's tick timestamps against `hermes cron runs <heartbeat_job_id>`. A slot with NEITHER an audit event NOR a completed run record is a **DEAD SLOT** — a rate-limit death, not a no-trade. A slot with an audit event but a failed run record is a partial. **Consequences to handle when a dead slot is found:** (a) re-derive EVERY queued rule from live state rather than assuming the blackout was harmless — read live IEX minute bars for the blackout window and check each position's band trigger and stop against the high/low; (b) explicitly record whether the blackout cost anything (on 2026-10-21 it cost nothing mechanically: TMO's blackout high $698.48 was below the $702.4916 trigger and no stop was hit); (c) state in the note what the blackout COULD have cost, because "it was harmless this time" is luck plus a derivation, not a guarantee. **Note the cadence is a red herring:** the 30-minute schedule was also running at roughly half rate from slot coalescing (ticks take 35-40 min), so a missing slot is not automatically a failure — but a *failed* run record always is. Do NOT change the cron cadence (owner decision, approved 2026-08-26); report the gap.

0w2. **A tick that OVERRUNS its slot silently consumes the following slots, and the journal cannot distinguish a consumed slot from a considered-and-declined one.** Added 2026-10-22. On 2026-10-22 the 13:00Z tick ran 13:00:44Z → 15:19:56Z (2h19m) and this 15:30Z tick ran 15:30:44Z → ~17:47Z (2h16m) — against a `*/30` schedule. That is EIGHT slots (13:30/14:00/14:30/15:00 and 16:00/16:30/17:00/17:30Z) consumed across two sessions, each one leaving **zero** audit events and looking exactly like "the agent considered everything and chose not to act". This is the same blind spot as 0w (a dead slot) but caused by the agent being too slow rather than by a 429 — and it is much harder to notice, because a rate-limit death leaves a FAILED run record in `hermes cron runs` while an overrun leaves a SUCCESSFUL one that simply started earlier than its slot and finished long after the next slot's dispatch. **Detection assert:** at the START of every tick, read `hermes cron runs <heartbeat_job_id>` and compare the run's START and END timestamps against its scheduled slot. A run whose end is more than ~40 min after its start is an overrun, and every slot in between was consumed. **Consequences to handle:** (a) re-derive every queued rule from live state, because the queued conditions were written for a state that is now hours old; (b) price the blackout explicitly in the note — on 2026-10-22 the FCX stop filled at $65.00 during the 15:19:56Z → 15:30:44Z dead window, and the best exit available inside that window was $65.53, so the blackout cost $66.78 of paper on 126 sh ($797.58 realized vs $864.36 at the best in-window exit); (c) record the overrun in the note so a post-mortem can tell a slow tick from a skipped one. **Mitigation:** a tick that has already burned >40 min on research should STOP adding candidates and write the note — the marginal tick is worth less than the slot you just consumed, and every extra web_search is another slot lost. The 2026-10-22 15:30Z tick spent most of its budget on the MRNA/GOOGL/UNP/REGN sweep and on re-deriving the FCX fill, and the mechanical blackout was ~$67 — but the same 2 hours spent on a single live tape would have caught a 4% gap. Also note: an LLM-backed cron can be killed by a token-plan limit while no-agent script jobs run fine — so "the daily briefs ran" does NOT prove the heartbeat was healthy.

3f. **A stop-replace issued AFTER the regular-session close can leave the old order stuck in `pending_replace`, and the broker will not let you cancel it.** Verified 2026-10-20 23:13Z (ISRG): `replace_order_by_id` created the new $390 GTC stop normally (`status=new`, `replaces=<old id>`) but the old $419.61 stop parked at `status=pending_replace`, and `cancel_order_by_id` on it returns `42210000 "order pending replacement"`. Known Alpaca **paper-account** bug (community threads 19148 / 19347) — at the time of the replace, the order can be neither replaced nor cancelled. **The position stays protected** (the new order holds the qty and can still trigger; `trading.trail.evaluate_all` is unaffected because `pending_replace` is not in its `ACTIVE_STATUSES`), and the leftover order cannot open a short (it is `position_intent=sell_to_close`, so it is REJECTED rather than shorting — thread 5794). But the stale order may still fire and close the position at market, so the next tick MUST re-verify with `get_orders(status="open", symbols=...)` before acting on that symbol.

  **Correction (verified 2026-10-21 13:00Z, ~13.5h after the replace):** "only Alpaca support can clear it" is OVERSTATED — the broker reconciles it on its own: the order stuck in `pending_replace` was found the next morning with `status="replaced"`, `replaced_by` pointing at the replacement, and `get_orders(status="open")` listing exactly ONE order for that symbol (both `updated_at` 2026-10-21T08:00:08Z, i.e. server-side overnight reconciliation). **Consequence:** a tick that predicts "the stale crossed stop may fire at the next open and close the position at market" is predicting a broker state it has not re-read, and being wrong in the direction of "the position will be force-closed" justifies a trade that shouldn't happen. **Do not carry a predicted broker state forward: re-read `get_orders(status="all", symbols=[...])` before acting on any symbol whose order state was logged as unresolved, and if the prior tick's prediction is contradicted, log an `audit_correction` naming the prior event id (the log is append-only — correct forward, never rewrite).** Verified case: the 2026-10-20 23:30Z ISRG note `d7c3251e1d99` predicted a ~-$717 market-exit at the open; it never materialised because the order was already `replaced`. **Prefer replacing a stop BEFORE the bell**; the same call after 16:00 ET is what triggers the stuck state. Full branch analysis + the audit-write failures that accompanied it (UUIDs are not JSON-serializable; `OrderStatus.NEW` is not the string `"order_status.NEW"` — a guard written against the lowercase spelling silently aborts a healthy order): `references/stop-attached-discipline.md` "Lever 1 failure mode" and "Audit-write failure modes".

0s. **A "missing GTC stop" trail signal is the most destructive thing `trading.trail.evaluate_all` can emit — and it fires on a MALFORMED order dict, not only on a genuinely missing stop.** Added 2026-10-21. `evaluate_all(positions, open_orders_by_symbol)` matches a protective stop with `o.get("type") == "stop" and o.get("side") == "sell" and o.get("time_in_force") == "gtc" and o.get("status") in ACTIVE_STATUSES`. Pass order dicts MISSING any of those keys (e.g. only `stop_price`/`status`/`qty`) and **every position silently matches no protective stop**, so the missing-stop override fires for all of them and the suggested replacement is `entry * 1.005` — BELOW most real stops. Verified 2026-10-21: a local call with the malformed shape returned 6 phantom "missing GTC stop" signals, and for TMO the suggested stop was **$613.92 against a real live stop of $671.95** that had just been raised to lock $1,099 of paper profit. Acting on that output would have LOWERED the biggest winner's protection by $58 and converted a 15%-band position into a near-breakeven one. The correct shape is exactly what `trading.context` builds (lines ~466-474): `{"id","type","side","time_in_force","status","stop_price","qty"}` with the alpaca-py enums coerced via `getattr(x, "value", str(x))`. **Detection assert:** if the trail module reports a missing stop on a position you KNOW has a live GTC stop, your input shape is wrong — not the broker. ALWAYS cross-check against `mcp__alpaca__get_orders(status="open", nested=True)` before acting on any trail signal, and re-derive the band floors by hand from entry/current/stop (the arithmetic is 3 lines) before issuing a replace. Re-running with the correct shape returned 0 signals, matching the brief.

0t. **A HEADLINE THAT NAMES A FIRM IS NOT A RATING ACTION — a queued exit trigger wired to "a downgrade" must be checked against the per-firm rating text, never the headline.** Added 2026-10-21. The 16:30Z tick queued an ISRG exit conditioned on "a genuine sell-side RATING ACTION (not a PT trim)". At the 18:00Z tick the top search result was MarketBeat's *"Intuitive Surgical Shares Gap Down After Analyst Downgrade"* — which reads as the trigger firing. It is not. The article's own body says RBC "currently has an outperform rating"; RBC merely trimmed the PT $575→$550, while UBS and Erste UPGRADED to Buy and Barclays/Wells Fargo/Baird/TD Cowen all maintained or raised. Acting on the headline would have sold 26 sh at the low of an −8% gap that then recovered $28 — a textbook false-alarm exit on a name whose whole sell-side set was positive. **Rule:** when a queued exit trigger names a rating condition, build the per-firm table (firm → rating → action → PT) from primary rating text before deciding, and treat a PT trim with an intact rating as a NON-event. Automated alerts are written for clicks, not for gates. **Detection assert:** if the only evidence you have is a headline, you do not have evidence — go read the primary text for every firm in the set, and re-derive the trigger from that table (pitfall 0q's "re-derive from live state", applied to the rating axis). Corollary: log the false alarm explicitly in the audit note, because a future-me reading only the headline (or only the prior tick's verdict) will otherwise re-litigate it. Also: **"no rating action anywhere in the set" is itself the evidence** — a trigger that fires on ABSENCE-of-upgrade is not a thing; the trigger fires only on a specific downgrade to a specific rating.

0u. **The trail module SHORT-CIRCUITS an already-protected position below the 15% band — a hand-derivation of the 8% band trigger price is WRONG for any position whose stop is already at/above breakeven.** Added 2026-10-21. `trading.trail.evaluate_position` returns `None` early when `current_stop >= entry and gain_pct < _BANDS[1][0]` ("Already protected … and gain has not yet crossed the second band: nothing to do", trail.py:167). So the 8% band (`entry + 1/3 * unrealized`) NEVER applies to a position whose stop is already above breakeven — the only raise that can ever fire on such a position is the **15% band** (`entry + 2/3 * unrealized`). The failure mode: the prior tick hand-derived "MDT raises above $93.55" from the 1/3-lock floor crossing the $88.83 stop, and declared MDT "THE most likely mechanical action next tick" — but MDT's stop $88.83 > entry $86.47, so it is short-circuited and the correct trigger is **$99.4405** (floor $95.12). Same error on CRM ($243.81 claimed → actually $259.4745). The brief's "Trail signals (0)" and the module both said 0; only the hand-derivation was off, and it pointed the next tick at a phantom action. **Detection assert:** never re-implement a band trigger by hand for a position whose stop is already above breakeven — instead ASK THE MODULE, and verify with a counterfactual price sweep (`evaluate_all` at the claimed threshold and just below it). If the module returns None at both, the claimed threshold is fiction. When the stop is at/above breakeven, the real question is "does the 15% band clear the existing stop?" — for TMO, at $702.4916 the 2/3 floor equals the $671.95 stop to the cent, so a raise needs price STRICTLY above it.

0v. **A pre-print entry's modeled per-trade risk understates real risk by ~2x when the print gaps — and the correct way to size a pre-print is to read the NAME'S OWN print reactions, not to assume the ATR stop binds.** Added 2026-10-21. `risk.check()` measures per-trade risk as `qty * (est_price - stop)`, which assumes the stop fills at the stop price. On an earnings print the stock gaps through the stop: LMT's own two 2026 prints were 2026-04-23 (gap -3.87%, close -4.62%, -7.56% over two sessions) and 2026-07-23 (gap +5.96%, close +10.54%). A 2x-ATR stop (-4.19%) filled materially BELOW the stop on the Q1 print. So the gate's 0.41% "risk" on a 20-sh LMT probe was really ~0.8%. **This is the risk-side twin of the metric-checklist parity rule (2026-10-20):** when the thesis is an upcoming print, read (a) the print's CASH-FLOW statement for quality and timing artifacts, and (b) the NAME'S OWN gap history for the last 2-4 prints. Then treat a pre-print entry as a binary gap bet, and size it as such rather than letting the ATR stop imply a bounded loss. For LMT the checklist also failed on quality: Q2 OCF $201M→$3.2B and FCF -$150M→$2.9B were attributed by the company to "the timing of customer receipts and lower tax payments" (Q1 FCF was -$291M), leaving ~$4.4-4.6B of the $7.0-7.2B FY guide to land in H2 — a headline inflection that is timing, not operating improvement.

0x. **The `no_trade_note.py` template must be COPIED to an underscore filename before it can be imported, and `trading.audit`'s file path is relative to the repo CWD.** Added 2026-10-21. The template lives at `~/.hermes/skills/paper-trading-heartbeat/templates/no-trade-note.py` — the HYPHEN in the filename makes it un-importable as a Python module (`from no_trade_note import log_no_trade_note` -> `ModuleNotFoundError`). Fix: `cp .../no-trade-note.py <scratch>/no_trade_note.py` and put the scratch dir on `sys.path`. Second trap in the same run: the template's `append()` writes to `data/audit/<date>.jsonl` **relative to the process CWD**, so the script must be executed from the repo root or the event lands in the wrong place (or is silently lost). Third: `alpaca-py`'s `Position.market_value` and `Position.qty` are **strings** on the SDK object, not floats — `sum(p.market_value for p in positions)` raises `TypeError: unsupported operand type(s) for +: 'int' and 'str'`. Wrap every one of them in `float()`. All three are cheap to hit and produce a traceback *after* earlier `append()` calls have already landed — so **make the append step idempotent** (grep the day's audit file for an existing event with the same `kind` + `symbol` before appending) or a re-run silently double-logs the probe. **Two refinements, added 2026-10-22:** (i) make the guard PRICE-AWARE — a candidate probed at a materially different live price is a NEW evaluation and must be journalled; only an identical `(symbol, est_price)` is a duplicate. Stamp your own probes with a marker field (e.g. `est_price_source`) so the guard can tell YOUR probes from a prior tick's. (ii) `Event.now("order_filled", ...)` with raw SDK ids raises `TypeError: Object of type UUID is not JSON serializable` — cast every id to `str()` BEFORE appending. Also: `trading.audit.append` RETURNS THE PATH, not an event id — don't print it as an id.

0y. **The no-chase ceiling depends on WHICH prior close you use — and the two live sources disagree by ~0.5%.** Added 2026-10-21 (20:30Z tick). META's 10/21 regular close read $697.52 on the adjusted IEX daily bar but $693.91 on the broker's raw `prevDailyBar`. The 3.00% no-chase ceiling is therefore $718.45 or $714.73 depending on the reference, and the after-hours mark was $725.42 — above BOTH, so the gate rejected under either convention. But a queued condition written against one convention can silently flip between satisfiable and unsatisfiable under the other. **Rule:** when a queued condition names a price ceiling ("enter only if <= $X"), state the CEILING, not the prior close it was derived from, and derive it under the STRICTER (lower) of the two prior-close conventions. **Detection assert:** when a queued condition's price leg is near its boundary, recompute the ceiling from BOTH `prevDailyBar.c` (raw) and the adjusted daily bar, use the lower, and record both in the audit.

0l. **`edge_synthesis` reads fills from the audit log, which doesn't
    have broker fills — the weekly recommendation will always undercount
    and be structurally unsatisfiable.** `edge_synthesis._load_window()`
    walks `data/audit/*.jsonl` for `order_sent` events. Per pitfall 0j,
    the audit log captures only the agent's intents (with `est_price`)
    plus protective-stop submissions; it does NOT log actual broker
    fills when GTC stops fire asynchronously. **Consequence:** with
    positions held for weeks and exits via protective stops, the
    synthesis sees 0–3 fills per 7-day window while the broker has 1–4
    closed round-trips in the same window and 20+ all-time. The
    hardcoded `if total_fills < 20: "need N more fills"` recommendation
    is unreachable from the audit-log source — it fires every week
    until someone swaps the data source. **Detection:** when the synthesis
    recommends something based on fill count, cross-check by pulling
    `mcp__alpaca__get_orders(status="all", after=<window_start>)` and
    counting fills there. If the broker shows >2× the audit-log count,
    the audit-log source is the bug. **Fix shape:** rewrite
    `_load_window()` to pull from `get_orders(status="all")` and walk
    `filled_qty`/`filled_avg_price`. Keep the audit-log read ONLY for
    `strategy` tag lookup joined on `client_order_id` (the broker
    doesn't carry that field). Even after the swap, most historical
    round-trips will read as `unclassified` until strategy tags are
    propagated — surface the unclassified percentage in the
    recommendation instead of just the fill count, so the warning is
    meaningful. The fix landed: `edge_synthesis` now reads from the
    broker by default (`source="broker"`) with the audit-log reader
    kept only for tests + offline fallback. Strategy attribution is
    layered (audit coid → backfill file → ts-proximity fallback for
    audit entries with no coid → explicit `legacy_unattributed`
    bucket). Recipe in `references/synthesis-instrument-design.md`.

0j. **Stop-fill events are NOT logged by the heartbeat — they are
*discovered* by the next tick.** The audit log has zero
`stop_filled` entries across the entire experiment (8/18 →
9/5/2026). What actually happens: GTC stops fill at the broker
asynchronously; the next pre-open brief shows the position is
gone; the 9/4 13:33:44Z tick logged this as a `note` event with
`event: "stop_fills_discovered_mid_tick"` — a discovery event,
not a fill event. RTX's 9/4 exit is invisible in the audit log
entirely (the closest thing is a 9/4 13:33Z note saying
*"RTX was already exited before today"* inside another tick's
payload). **Two consequences:** (a) a future post-mortem that
walks `stop_filled` events for round-trip P&L would miss
RT-style exits — use the broker-truth Phase 0 recipe in
`references/periodic-audit-and-profit-leak-post-mortem.md`
instead. (b) The audit log is silently incomplete; the broker
has the fills, but the journal doesn't reflect them. Fix
candidates in `references/post-mortem-2026-09-05-adbe-rtx.md`
§3 (reconcile against `get_orders(status="all")` on every
tick, or add a daily post-close reconciliation pass).

0j2. **IMPLEMENTED 2026-10-22 — log the stop fill as an
`order_filled` event, reconciled from broker truth.** The fix
above is cheap and should be the DEFAULT, not an optional
post-mortem exercise. On the 15:30Z tick the FCX protective
GTC stop filled at exactly $65.00 (126 sh, 2026-10-22
15:29:59Z, -$797.58 realized) and the position was GONE from
the broker book. Do this every tick a position has vanished:

```python
from alpaca.trading.requests import GetOrdersRequest
from alpaca.trading.enums import QueryOrderStatus
stopo = [o for o in T.get_orders(GetOrdersRequest(status=QueryOrderStatus.ALL))
         if o.symbol == sym and o.type.value == "stop"][0]
buyo  = [o for o in T.get_orders(GetOrdersRequest(status=QueryOrderStatus.ALL))
         if o.symbol == sym and o.side.value == "buy"][0]
append(Event.now("order_filled", symbol=sym, side="sell",
    qty=int(stopo.filled_qty), filled_qty=int(stopo.filled_qty),
    filled_avg_price=float(stopo.filled_avg_price),
    order_id=str(stopo.id), parent_order_id=str(buyo.id),
    cost_basis_per_share=float(buyo.filled_avg_price),
    realized_pl=round(int(stopo.filled_qty) *
        (float(stopo.filled_avg_price) - float(buyo.filled_avg_price)), 2),
    filled_at=str(stopo.filled_at), order_type="stop", tif="gtc",
    event="stop_fill_discovered_mid_tick",
    note="... the position is gone from the broker book ..."))
```

Use `kind="order_filled"` (the Literal already allows it) — the
journal then carries the full round trip and a P&L walk over
`order_filled` stops missing exits. **Cast every id to
`str()`** (`order_id`, `parent_order_id`): the SDK returns
`UUID` objects and `json.dumps` raises `TypeError: Object of
type UUID is not JSON serializable` — and that traceback fires
AFTER earlier `append()` calls have already landed, so a
re-run double-logs. Guard with a pre-append check for an
existing `order_filled` event with the same symbol+side.
`trading.audit.append` RETURNS THE PATH, not an event id — do
not print it as an id.

0e. **The shared repo's working tree may be dirty from a sibling
    subagent when you arrive.** On this repo, other agents run in
    parallel (cron-fired and dispatched) and may leave untracked or
    modified-not-staged files on `master`. Common pattern on
    `~/repos/trading-service` (verified 2026-08-21):

    ```
    $ git status -s
     M data/audit/2026-08-01.jsonl        # sibling added audit events
     M src/trading/context.py             # sibling edited the brief renderer
    ?? data/audit/2026-08-{02..21}.jsonl  # sibling committed day-files
    ?? tests/test_context_staleness.py    # sibling added tests
    ?? pytest.ini                         # sibling added pytest config
    ```

    **What this means for you:**
    - The dirty `data/audit/*.jsonl` files are append-only audit logs.
      Leave them alone unless your task explicitly is to backfill or
      rewrite them. New audit entries are written by the heartbeat,
      not by hand.
    - The dirty `src/trading/context.py` is the file you'll most
      likely need to touch. **Before any patch, re-read the whole
      file** — the `patch` tool warns "file modified by sibling
      subagent but this agent never read it" when this happens, and
      that warning is signal, not noise. If your edits would
      overwrite the sibling's changes, cut a clean branch from
      `git checkout master && git stash push --include-untracked &&
      git checkout -b phase/<name>-clean` and re-apply the sibling's
      work on top.
    - The `pytest.ini` and `tests/test_context_staleness.py` are the
      sibling's setup for their tests — don't claim ownership of
      their commits.
    - Always run `git log --oneline -3` and `git diff --stat` before
      staging so you see what's actually yours vs the sibling's.

0a. **The brief's `Mode: live` line and the env can disagree in BOTH
    directions — and this was unrecoverable, so the toggle was killed
    entirely (2026-08-18).** The original design was: bash wrapper
    sources `~/.hermes/env/alpaca.env`, computes `MODE`, passes it
    as `--mode` to `trading.context`, which prints `Mode: live` in
    the briefing header. The LLM-driven heartbeat then spawns Python
    subprocesses from a fresh shell where `TRADING_DRY_RUN` is unset.
    `audit.enforce_mode()` was meant to reconcile the drift, but
    enforcement lived in TWO places that could not stay in sync:
    the wrapper's MODE arg and the audit-layer env read. Every tick
    flipped to dry-run regardless of what the bash wrapper set.

    **Resolution (commit `6eb50cf`):** no flag, no env var, no
    reconciliation. Mode is hardcoded `"live"` in
    `audit.current_mode()`; `enforce_mode` is gone; the wrapper
    passes no `--mode`; `trading.context` prints `Mode: live`
    unconditionally. The Alpaca wrapper keeps `paper=True`, so
    "live" still means "submit to the paper broker" — same account
    the experiment has used from day one.

    **The general lesson:** when a config flag has caused repeated
    drift incidents across process boundaries (cron → subshell → LLM
    → nested subprocess), the right move is structural removal of the
    flag, not another reconciliation layer. Reconciliation layers
    multiply failure modes; single-source-of-truth removes them.
    Full post-mortem transcript in
    `references/dry-run-removal-post-mortem-2026-08-18.md`.

2. **`Position` wrapper only exposes `(symbol, qty, market_value)`.**
   `.current_price`, `.avg_entry_price`, `.unrealized_pl` don't exist.
   Same for `Account` — only `cash`, `equity`, `last_equity`.
## 4. `terminal(command=...)` with multi-line Python content — never works

When you compose a Python audit appender inline and pass it as the
entire `command` argument to `terminal(...)`, the wrapper dispatches
the string to bash. Bash then chokes on the very first Python
construct:

```text
$ terminal(command="""
import sys, json                          # bash: "import: command not found"
sys.path.insert(0, "src")
...
""")
```

The "embedded null byte" guard isn't the cause here — that was Mode 3.
This is Mode 5: **the wrapper expects a bash command, not a Python
script.** `import` becomes a bash keyword (unknown command), and
multi-line constructs like `dict = {` confuse the parser before Python
ever sees the code. Same failure pattern for `print()`, `with`,
`if/elif/else`, etc. — every Python keyword at top level is a bash
syntax error.

**Fix: same as Mode 3 — write the Python to a file via `write_file`,
then exec.** Use a project-relative path (`.tmp_heartbeat_<utc>.py`)
and `rm` after a successful `tail -1 data/audit/...jsonl` verification.

```python
# Step 1 — write_file a one-shot appender
write_file(path="~/repos/trading-service/.tmp_heartbeat_18.py",
           content="<valid python>")
# Step 2 — exec via terminal with the env var the script needs
terminal(command="cd ~/repos/trading-service && "
                  "TRADING_DRY_RUN=0 python3 .tmp_heartbeat_18.py")
# Step 3 — verify and clean up
terminal(command="tail -1 data/audit/2026-08-13.jsonl && "
                  "rm .tmp_heartbeat_18.py")
```

When the one-shot grows beyond a few lines, prefer
`templates/no-trade-note.py` (Mode D) — `log_no_trade_note(**kwargs)`
enforces the flat-payload convention by construction and avoids the
need for a custom inline script entirely.

Verified pattern (2026-08-13 18:00Z tick): 4-step flow
`write_file` → `terminal` → `tail` verify → `rm` ran in one shot,
68/68 tests still pass after, audit JSONL received exactly one new
line, no leftover files.

## 3. `terminal()` lifecycle_guard "embedded null byte" on clean paths
   interpreter paths. Use `execute_code` + `subprocess.run` with env
   injected from `~/.hermes/env/alpaca.env` parsed in Python. **For
   audit-log writes specifically, also avoid `terminal("PYTHONPATH=src
   python3 -c '...'")` with embedded single quotes — they break the
   shell parser before Python even runs. The template's documented
   pattern (`write_file` → `/tmp/log_<tick>.py` → `PYTHONPATH=src python3
   <file>`) sidesteps both failure modes.** See
   `references/cron-tick-env.md` and `references/tick-pitfalls.md` mode 3.

3d. **`mcp__alpaca__place_stock_order` types `qty` as a STRING, but `tool_call` coerces it to an int — the MCP path fails argument validation for every order.** The schema declares `"qty": {"type": "string", "nullable": true}`, but passing `"55"` through `tool_call` arrives as the number `55` and the tool rejects it with `arguments.qty (type): 55 is not of type 'string'` — **twice**, before the order is ever sent, so nothing hits the broker. Verified 2026-10-20 on the RTX exit. The fix is not to keep retrying the MCP tool: **submit through the alpaca-py SDK** (`trading.alpaca.submit_market_order(symbol, qty, side=..., client_order_id=...)`, using the MCP venv python and creds parsed from `~/.hermes/env/alpaca.env` — see `references/cron-tick-env.md`). Keep the SAME `client_order_id` you logged in `order_intent` so the SDK submission is idempotent against the MCP attempt: Alpaca rejects the duplicate client_order_id rather than double-filling. **Detection:** if the MCP tool returns an argument-validation error mentioning `qty (type)`, the order was NOT submitted — check `get_orders(status="all", symbols=[...])` to confirm nothing landed before you retry down the SDK path, and log which path actually sent it.

3a. **`trading.alpaca` wrapper exposes a STRIPPED attr surface — don't
    trust it for risk checks.** `Account` exposes only `cash, equity,
    last_equity`; `Position` exposes only `symbol, qty, market_value`.
    No `buying_power`, `avg_entry_price`, `current_price`,
    `unrealized_pl` — `AttributeError` on these is expected. Pull the
    rich data from MCP (`mcp__alpaca__get_account_info`,
    `mcp__alpaca__get_all_positions`) and build the dataclasses
    yourself for risk-gate work. Full surface + verification recipe in
    `references/cron-tick-env.md` "Wrapper-object surface".
