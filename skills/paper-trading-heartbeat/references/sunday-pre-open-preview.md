# Sunday pre-open preview tick — planning tick, not a same-day no-op

The cron schedule contains a single weekend slot beyond the weekday
cash-session range: `0 15 * * 0` Sunday pre-open preview, firing at
15:00 CEST = 13:00 UTC every Sunday. This is **NOT** a generic weekend
overnight tick — it is a **PLANNING tick** for Monday's 13:30 UTC open.
The decision label is `no_trade_planning_tick`, not
`no_trade_market_closed_weekend_overnight`.

Verified 2026-08-16 13:04Z tick: today is Sunday, market closed, but
the cron wrapper still fired and the agent had to do forward-looking
work — review held positions for Monday open, evaluate fresh candidates
from weekend news, defer the actual decision to the live tape at 13:30
UTC Monday. The previous tick's `no_trade_market_closed_weekend_overnight`
label was wrong because the planning content differs structurally from
the same-day no-op.

## The structural difference vs. `weekend-market-closed-ticks.md`

| Aspect | Weekend overnight (Sat/Sun daytime) | Sunday pre-open preview |
|---|---|---|
| Decision label | `no_trade_market_closed_weekend_overnight` | `no_trade_planning_tick` |
| Looks backward? | yes (carry state forward) | no (carry plan forward) |
| Position review? | brief ("thesis intact, hold") | explicit (`position_review_monday: [{sym, thesis_status, rationale}, ...]`) |
| Candidate evaluation? | typically skip | required — every weekend headline mapped to a candidate or a position |
| News flow summary | "identical to last tick" | explicit (`weekend_news_impact: [{headline, impact, action_taken}, ...]`) |
| `next_action` | "next Monday" | "Monday 13:30 UTC open — re-evaluate X / Y / Z" |
| `risk_check` calls? | none | at least one — required to document the math even when no order is submitted |
| `experiment_status` | optional but recommended | strongly recommended — this is the right place to evaluate "is the experiment still going?" |

The shape is heavier than the weekend overnight pattern because the
agent is doing the Monday morning brief's work one day early. The audit
log becomes the source of truth for Monday's first tick.

## Why not just label it `no_trade_market_closed_weekend`?

The existing `weekend-market-closed-ticks.md` reference is explicit about
the discipline: "What it should NOT be: a new candidate list with
different verdicts just to look fresh ... a fabricated 'fresh catalyst'
interpretation of stale news." The Sunday preview violates this
discipline if it labels itself as a same-day no-op — because the
*whole point* is forward-looking evaluation. The risk is the opposite
of weekend overnight: not "fabricating variation," but "missing the
forward-looking work the cron was scheduled to do."

The `no_trade_planning_tick` label resolves the tension: the decision
is still "no trade," but the structured payload documents the
forward-looking analysis that the cron fired for. If a future agent
greps the journal and sees a Sunday note with `decision:
no_trade_planning_tick` and a full `candidates_evaluated` array, the
signal is "this is when the Sunday preview ran." Compare to 21
consecutive `no_trade_market_closed_weekend_overnight` notes on a
Saturday — the count itself is the signal.

## Canonical shape (verified 2026-08-16 13:04Z tick)

Flat-payload `note` event with these top-level keys:

```python
{
    "tick_utc": "2026-08-16T13:04Z",
    "window": "13:04 UTC / 15:04 CEST (Sunday, pre-open preview for Monday 13:30 UTC open)",
    "decision": "no_trade_planning_tick",
    "mode": "live",  # or "dry-run" — let audit.current_mode() populate, see cron-tick-env.md
    "market_state": "weekend_pre_open_preview_monday",
    "weekend_news_impact": [
        {"headline": "...", "impact": "tier-1 / tier-2 / tier-3 — see scale below",
         "action_taken": "None — informational / Add to Monday open watchlist / Skip"},
        # ... 6-10 entries covering every weekend headline in the news block
    ],
    "open_positions": ["EMR", "MPC", "MRNA"],
    "held_position_state": [
        # SAME shape as the live-tick variant — qty, entry, current, pnl_pct,
        # mv_pct_of_equity, stop, stop_status. Positions carry at the most
        # recent close (Friday 20:00Z last print).
    ],
    "position_review_monday": [
        {"sym": "MRNA", "verdict": "HOLD", "thesis_status": "INTACT",
         "rationale": "Best position ... stop status ... weekend news impact ..."},
        # ... one entry per held position
    ],
    "drawdown_from_sod_pct": -0.04,
    "cash_pct": 77.56,
    "exposure_pct": 22.44,
    "slots_free": 2,
    "focus_list_status": "friday_YYYY-MM-DD_in_use_no_weekend_focus",
    "sector_signals": {"hot": ["XLE"], "cold": ["XBI"]},
    "candidates_evaluated": [
        {"sym": "ORCL", "verdict": "skip_for_monday",
         "reason": "Risk gate PASSES on conservative variant (2.98:1 R/R) but strategy gate: value-trap risk in -17.05% 60d mom name. Defer to Monday 13:30 UTC open with live price.",
         "risk_check_verdict": "APPROVED",
         "risk_check_reason": "all gates passed",
         "risk_dollar_amount": 54.24,
         "risk_pct_of_equity": 0.054,
         "rr_ratio": "2.98:1"},
        # ... one entry per candidate considered, with risk-check math
    ],
    "news_flow_summary": "Weekend headline stack: ... (categorical synthesis)",
    "no_trade_reason": "The honest answer for Monday open: defer to 13:30 UTC live tape. ...",
    "session_tick_count": 1,
    "hour_of_day_utc": 13,
    "hour_of_day_et": 9,
    "mode_env_checked": "TRADING_DRY_RUN=0 in ~/.hermes/env/alpaca.env (verified via cat at tick start). os.environ[...] is set in the script. audit.current_mode() returns 'live'. No drift expected.",
    "open_orders": [{"id": "...", "sym": "MRNA", "side": "sell", "qty": 176,
                     "type": "stop", "stop": 60.0, "tif": "gtc",
                     "note": "..."}],
    "rejected_setups": [
        {"idea": "long_ORCL_Soros_stake", "why_no": "..."},
        # ... one entry per setup considered but not taken
    ],
    "prior_tick_carry_forward": [
        {"item": "MRNA trim deferred", "status": "carried_forward", "rationale": "..."},
        # ... every carry-forward item from the last close of week
    ],
    "news_watched_this_tick": ["...", "..."],
    "lessons": "Sunday pre-open ticks are the calmest hour of the week — but they also force the agent to map every weekend headline to a position or a candidate. ...",
    "data_quality": {
        "live_tape": "unavailable on weekend; positions carry at Friday 20:00Z close",
        "movers_table": "STALE per brief banner (Friday close, not today)",
        "alpaca_news": "fresh — last 7 days, watchlist of 12 symbols",
        "focus_list": "friday_YYYY-MM-DD_in_use_no_weekend_focus",
        "open_orders_verified": "yes (MRNA $60 GTC, EMR $148 GTC both intact)",
    },
    "next_review": "Monday 13:30 UTC / 09:30 ET open — first live tick (cron: trading-heartbeat). Re-evaluate X / Y / Z.",
    "watchlist_next": ["ORCL — ...", "MRNA — ...", "MPC — ..."],
    "experiment_status": {
        "day": 11, "of": 14,
        "start_equity": 100000,
        "current_equity": 99962.32,
        "pnl_pct": -0.04,
        "deployed_pct": 22.44,
        "positions_open": 3,
        "best_position": "MRNA +11.26%",
        "worst_position": "EMR +2.89% (still green)",
        "open_pnl_usd": 1532.79,
        "open_pnl_on_deployed_pct": 6.83,
        "experiment_status_note": "PLAN.md deadline was 8/14; cron schedule extends through 8/23. Sunday preview is the final pre-open for the formal experiment window. Subsequent crons are post-experiment or extension.",
    },
}
```

## The Tier system for `weekend_news_impact`

The agent must map every weekend headline in the news block to one
of three impact tiers. This is the Sunday preview's whole job — without
it, the tick is just a duplicate of the Friday close.

- **Tier 1 — direct trade signal / thesis-flip candidate.** Specific
  institutional action (Druckenmiller ++ / --, Soros stake raise,
  activist 13D), management confirmation (Project Jupiter on schedule),
  rating change with target delta >10%, or breaking M&A / regulatory
  announcement. Action: "Add to Monday open watchlist" or "Skip (with
  reason)" — never "None."
- **Tier 2 — slow-burn signal / context-affecting.** Major sell-side
  PT raise but at single-digit upside, earnings calendar pre-announce
  for next week, sector-rotation context (XLE +1.39% on geopolitical
  risk premium), early-stage research (Hantavirus vaccine pre-print).
  Action: "Continue to hold" or "Watch for follow-through" — "None"
  is acceptable if the position is already working.
- **Tier 3 — context / market background.** Geopolitical risk premium
  (US/Iran, Yemen), macro themes (yields multiyear highs, S&P off
  record), consumer health pre-earnings peek (WMT/TGT pre-earnings
  coverage). Action: "Monitor" or "Add to Tuesday watchlist" — these
  are *not* direct trade signals.

If a headline is in the news block but doesn't fit any tier, the
agent has stopped reading the news and should re-read before declaring
`no_trade_planning_tick`.

## Risk-check math on the planning tick

The user explicitly asks the agent to "Use trading.risk.check() before
any order (no orders today, but document the math)." This is the
canonical pattern for the Sunday preview: even though no order is
submitted, run `risk.check()` on every plausible candidate and embed
the verdict + reason + dollar risk + R/R ratio in the payload. The
on-disk evidence lets the Monday 13:30 UTC open tick pick up the
candidate directly without re-deriving the math.

```python
from trading.risk import Order, check, Account, Position

# Account/positions at Friday 20:00Z close (last verified state)
account = Account(cash=77531.80, equity=99962.32, last_equity=99962.32)
positions = [
    Position(symbol="EMR", qty=6, market_value=979.02),
    Position(symbol="MPC", qty=29, market_value=10307.18),
    Position(symbol="MRNA", qty=176, market_value=11144.32),
]

# Candidate variants — pick 2-3 distinct setups to document
candidate_orcl = Order(
    symbol="ORCL", side="buy", qty=12,
    est_price=150.52, stop=146.00, target=164.00,
    strategy="post_news_entry_institutional_staking",
    thesis="Soros +29.7% (8/14) + Project Jupiter on schedule (8/14) + SA pick (8/16). -3.65% Friday / -17.05% 60d mom = washout. R/R = 2.98:1.",
    entry_day_chg_pct=-3.65,
)
result = check(candidate_orcl, account, positions)
# Embed result.verdict.name, result.reason, dollar risk, R/R in the payload
```

The `result` is OPPORTUNITY EVIDENCE, not a broker interaction. It
satisfies the experiment's documentation requirement and lets the
Monday 13:30 UTC tick jump straight to "ORCL prints >$152 with volume
→ execute on this Order" without re-running the gate.

## The PLAN-vs-cron deadline ambiguity

The 2026-08-16 tick surfaced a real ambiguity: PLAN.md deadline was
2026-08-14 (Friday), but the cron schedule still has jobs queued
through 2026-08-23+. The honest interpretation is: **the experiment
formally ended on 8/14, but the cron infrastructure continues to fire
indefinitely until manually disabled.** The Sunday preview tick should
surface this in `experiment_status.experiment_status_note` rather than
picking one or the other:

```python
"experiment_status_note": (
    "PLAN.md deadline was 8/14; cron schedule extends through 8/23. "
    "Sunday preview is the final pre-open for the formal experiment "
    "window. Subsequent crons are post-experiment or extension."
)
```

This is critical for post-mortem accuracy: a future agent greping
`experiment_status.day` doesn't get a false "day 14 of 14 ended" when
the cron actually fired through 8/23+. The note disambiguates.

## A common variant: "Sunday post-mortem" tick

The `0 23 30 * * 0` weekly review cron (Sunday 23:30 UTC after US
close) is **distinct** from the Sunday pre-open preview. It's a
post-mortem of the just-completed week, not a preview of the next.
If the cron fires at 23:30 UTC Sunday, the decision label should be
`weekly_review_post_mortem`, not `no_trade_planning_tick`. The
shape is also distinct: `week_post_mortem` includes per-day P&L,
trade counts, win rates, drawdown progression, and lessons-forward
for the next week. See `scripts/cleanup_mode_a_2026-08-14.py` and
the weekly cron definition for the post-mortem variant.

## Verifying the tick landed

After `audit.append(Event.now("note", **payload))`, verify with:

```bash
cd ~/repos/trading-service
tail -1 data/audit/2026-08-16.jsonl | python3 -c "
import json, sys
d = json.loads(sys.stdin.read())
assert d['kind'] == 'note'
assert d['payload']['decision'] == 'no_trade_planning_tick'
assert 'weekend_news_impact' in d['payload']
assert 'position_review_monday' in d['payload']
assert len(d['payload']['candidates_evaluated']) >= 3
assert d['payload']['mode'] in ('live', 'dry-run')
print('OK:', d['id'], d['payload']['decision'])
"
```

If the verification fails on any of the asserts, the tick is incomplete
and the Sunday preview work has not been done — fix the script and
re-append. Append-only discipline means it's better to append a corrected
second line than to leave the first incomplete.

## Related

- `references/weekend-market-closed-ticks.md` — same-day no-op pattern,
  the gap-fill that a Sunday preview correctly avoids.
- `references/cron-tick-env.md` — env-source discipline for the
  standalone one-shot script that the Sunday preview uses.
- `references/no-news-edge-trap.md` — what "no edge" looks like when
  the news block has nothing; the Sunday preview should NEVER hit
  this since it has 6-10 weekend headlines to map.
- `templates/no-trade-note.py` — base shape, but the Sunday preview
  payload is heavier (adds `weekend_news_impact`, `position_review_monday`,
  risk-check evidence per candidate, `experiment_status_note`).
