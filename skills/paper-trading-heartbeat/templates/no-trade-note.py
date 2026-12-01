"""No-trade tick note template for the paper-trading heartbeat.

Proven across 7 consecutive hourly no-trade ticks on 2026-08-06 +
a 4-consecutive stretch (15:00Z, 16:00Z, 17:00Z, 18:00Z) on 2026-08-13
where the agent held the no-trade line across multi-hour state stability.

The shape is heavier than the trade-note example in SKILL.md because
no-action ticks (the majority of cron fires) need to record WHICH
candidates were considered and WHY they were skipped — otherwise
future-you can't tell whether the agent looked at the focus list
and rejected it (good) or skipped the read entirely (bad).

Drop this file into a /tmp/log_<tick>.py (or ./.tmp_heartbeat_<utc>.py)
via write_file, then `terminal("PYTHONPATH=src python3 /tmp/log_<tick>.py")`
to land the note cleanly. Avoids the bash-quoting and heredoc-escape
pitfalls documented in references/cron-tick-env.md and tick-pitfalls.md
Mode 4. **Do NOT pass multi-line Python as the entire `command=...`
argument to `terminal()`** — the wrapper dispatches to bash, which
chokes on `import`/`print()`/etc. at top level. write_file first,
then exec.
"""
from __future__ import annotations

import sys
sys.path.insert(0, "src")                       # agent default python has trading.* but src/ not on path

from trading.audit import Event, append


def log_no_trade_note(
    *,
    tick_utc: str,                              # e.g. "2026-08-06T17:00Z"
    decision: str,                              # "no_trade_hold_existing" | "no_trade_no_positions"
    mode: str,                                  # "live" | "dry_run"
    market_state: str,                          # "pre_market_open_in_<N>min" | "live_tape_<HH>MM_ET_<weekday>" | "cash_open_<HH>MM_ET_<weekday>" | "after_hours_<HH>MM_ET_<weekday>" | "weekend" | "holiday"
    open_positions: list[str],                  # ["AMZN", "MRNA"]
    held_position_state: list[dict],            # one entry per held sym with qty/entry/current/pnl_pct/mv_pct_of_equity
    drawdown_from_sod_pct: float,               # negative = drawdown (e.g. -0.34)
    cash_pct: float,                            # cash / equity * 100
    exposure_pct: float,                        # sum(market_value) / equity * 100
    focus_list_status: str,                     # e.g. "today_2026-08-06_in_use" | "yesterday_2026-08-05_in_use_no_today_focus_yet" | "missing"
    sector_signals: dict,                       # {"hot": ["XLV","XLB","XLE"], "cold": ["XLC","XLU"]}
    candidates_evaluated: list[dict],           # see shape below — this is the load-bearing field
    news_flow_summary: str,                     # 1-2 sentences synthesizing catalyst landscape
    no_trade_reason: str,                       # explicit "no edge in one sentence" verdict
    session_tick_count: int,                    # consecutive no-trade ticks this UTC day
    # ---- Optional audit-evidence fields (added 2026-08-13) ------------
    mode_env_checked: str | None = None,        # e.g. "TRADING_DRY_RUN=0 in ~/.hermes/env/alpaca.env (confirmed via grep)" — proves the LLM didn't fabricate mode; pairs with pitfall 0a
    per_symbol_paper_violations: list[dict] | None = None,  # [{"sym": "MRNA", "pct": 11.20, "cap": 10.0, "gate_status": "..."}] — recurring when price drift pushes positions over the 10% cap on paper
    open_orders: list[dict] | None = None,      # live GTC stops etc. — keeps journal self-contained for cold readers
    rejected_setups: list[dict] | None = None,  # formal catalog of decisions-considered-but-not-taken; pairs with references/trim-flip-flop-discipline.md
    prior_tick_carry_forward: list[dict] | None = None,  # see trim-flip-flop-discipline.md for shape
    news_watched_this_tick: list[str] | None = None,  # one-line per headline with explicit impact-on-decision
    lessons: str | None = None,                 # 1-3 sentence per-tick learning for cold readers
    data_quality: dict | None = None,           # only fill if movers/focus/snapshots degraded
    next_review: str | None = None,             # default to next cron fire; override for known catalyst windows
    watchlist_next: list[str] | None = None,    # names/states to carry to the next tick
    hour_of_day_utc: int | None = None,
    hour_of_day_et: int | None = None,
    experiment_status: dict | None = None,      # top-level: {"day", "of", "start_equity", "current_equity", "pnl_pct", "deployed_pct", "positions_open"} -- SKILL.md requires this on >=1 tick per RTH session
    extra: dict | None = None,                  # flat passthrough for tick-specific fields the template does not list (e.g. regime_check, trail_check, stop_coverage_check, decision_breakdown). Keys are merged INTO the flat payload -- NEVER nest under payload={...}.
) -> str:
    """Build and append the no-trade note. Returns the event id for verification.

    candidates_evaluated shape — one entry per name considered:
        {"sym": "MRNA", "verdict": "hold"|"skip", "reason": "..."}

    For held symbols the verdict is "hold" with a thesis-consistency reason
    (e.g. "FDA approval digested, sell-the-news, do not add — per-symbol 9.67%
    near 10% cap anyway"). For fresh candidates it's "skip" with the gate that
    blocked the entry (no catalyst, sector-bet-not-single-name, chase, etc.).
    """
    payload: dict = {
        "tick_utc": tick_utc,
        "decision": decision,
        "mode": mode,
        "market_state": market_state,
        "open_positions": open_positions,
        "held_position_state": held_position_state,
        "drawdown_from_sod_pct": round(drawdown_from_sod_pct, 3),
        "cash_pct": round(cash_pct, 2),
        "exposure_pct": round(exposure_pct, 2),
        "focus_list_status": focus_list_status,
        "sector_signals": sector_signals,
        "candidates_evaluated": candidates_evaluated,
        "news_flow_summary": news_flow_summary,
        "no_trade_reason": no_trade_reason,
        "session_tick_count": session_tick_count,
    }
    if hour_of_day_utc is not None:
        payload["hour_of_day_utc"] = hour_of_day_utc
    if hour_of_day_et is not None:
        payload["hour_of_day_et"] = hour_of_day_et
    if mode_env_checked is not None:
        payload["mode_env_checked"] = mode_env_checked
    if per_symbol_paper_violations is not None:
        payload["per_symbol_paper_violations"] = per_symbol_paper_violations
    if open_orders is not None:
        payload["open_orders"] = open_orders
    if rejected_setups is not None:
        payload["rejected_setups"] = rejected_setups
    if prior_tick_carry_forward is not None:
        payload["prior_tick_carry_forward"] = prior_tick_carry_forward
    if news_watched_this_tick is not None:
        payload["news_watched_this_tick"] = news_watched_this_tick
    if lessons is not None:
        payload["lessons"] = lessons
    if data_quality is not None:
        payload["data_quality"] = data_quality
    if next_review is not None:
        payload["next_review"] = next_review
    if watchlist_next is not None:
        payload["watchlist_next"] = watchlist_next
    if experiment_status is not None:
        payload["experiment_status"] = experiment_status
    if extra:
        for _k, _v in extra.items():
            if _k in payload:
                raise ValueError(f"extra key '{_k}' collides with a template field")
            payload[_k] = _v

    ev = Event.now("note", **payload)           # flat kwargs — NOT payload=payload (see pitfall in SKILL.md)
    append(ev)                                  # Event.now does NOT call append itself — see SKILL.md pitfall
    return ev.id


# ---------- Worked example: 2026-08-06 17:00 UTC (13:00 ET) no-trade tick ----------

if __name__ == "__main__":
    eid = log_no_trade_note(
        tick_utc="2026-08-06T17:00Z",
        decision="no_trade_hold_existing",
        mode="live",
        market_state="live_tape_13:00_ET_Thu_midday",
        open_positions=["AMZN", "MRNA"],
        held_position_state=[
            {"sym": "AMZN", "qty": 36, "entry": 281.03, "current": 272.22, "pnl_pct": -3.13, "mv_pct_of_equity": 9.89},
            {"sym": "MRNA", "qty": 176, "entry": 56.91, "current": 54.44, "pnl_pct": -4.34, "mv_pct_of_equity": 9.67},
        ],
        drawdown_from_sod_pct=-0.34,
        cash_pct=80.4,
        exposure_pct=19.6,
        focus_list_status="yesterday_2026-08-05_in_use_no_today_focus_yet",
        sector_signals={"hot": ["XLV", "XLB", "XLE"], "cold": ["XLC", "XLU"]},
        candidates_evaluated=[
            {"sym": "HON", "verdict": "skip", "reason": "21% post-guidance selloff = catching knife; XLB rotation not strong enough to override single-name dislocation"},
            {"sym": "MPC", "verdict": "skip", "reason": "refiner play + XLE hot but no single-name catalyst; would be pure sector bet"},
            {"sym": "VLO", "verdict": "skip", "reason": "same as MPC - sector bet without idiosyncratic catalyst"},
            {"sym": "FCX", "verdict": "skip", "reason": "copper/XLB hot but no fundamental catalyst; gold price context unclear"},
            {"sym": "LLY", "verdict": "skip", "reason": "GLP-1 ecosystem expansion via Amazon Pharmacy $50/mo Medicare deal is bullish for GLP-1 TAM broadly; LLY already at premium multiple, news is tangential not thesis-confirming"},
            {"sym": "MRNA", "verdict": "hold", "reason": "mFLUSIVA FDA approval is genuine fundamental positive but classic sell-the-news price action; -4.34% drawdown manageable, do not add (per-symbol 9.67% near 10% cap anyway)"},
            {"sym": "AMZN", "verdict": "hold", "reason": "consolidating post-$3T milestone; Greg Abel 2.3M share sale is noise not signal; AI-spend debate (Burry/Eisman) is macro not AMZN-specific; do not add (per-symbol 9.89% near 10% cap)"},
        ],
        news_flow_summary=(
            "MRNA: mFLUSIVA FDA approval (first mRNA flu vaccine 50+) digested as "
            "sell-the-news. AMZN: $3T cap milestone, insider sale noise, broader "
            "AI-spend debate (Burry top-call vs Eisman pushback). HON: 21% "
            "guidance-miss selloff. Refiners/energy: sector rotation tailwind "
            "without single-name catalyst. Healthcare (XLV): rotation beneficiary "
            "but no specific catalyst."
        ),
        no_trade_reason=(
            "No thesis articulates a clear edge in one sentence. Both held "
            "positions per-symbol capped at ~9.9% / 10% threshold so no scale-in "
            "possible. XLV/XLB/XLE rotation provides sector tailwind but no "
            "universe member has paired it with a single-name news catalyst that "
            "defines both stop and target with >1.5:1 R/R. Cash is a position. "
            "7th consecutive hourly tick with no action."
        ),
        session_tick_count=7,
        hour_of_day_utc=17,
        hour_of_day_et=13,
    )
    print("appended note id:", eid)