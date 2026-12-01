# Synthesis-instrument design (weekly/monthly attribution crons)

Background — the weekly `edge_synthesis` cron is the canonical example.
It runs no-agent (no LLM in the loop), pulls fills from the broker,
attributes them to strategies, and produces a markdown report for
Discord. The first run reported "need 20 more tagged fills" while the
broker had 20 closed round-trips totaling +$10,925.64, because the
original implementation read `order_sent` events from the audit log
instead of broker fills (pitfall 0l). This reference is the design
recipe for ANY "attribute closed events to categories" instrument —
edge_synthesis-style weekly reviews, monthly performance reviews,
per-symbol tear-sheets, etc. — that future work in this codebase will
need.

## When to use this recipe

- A cron-style script fires on a cadence (Mondays, Sundays, end-of-month).
- The output is a markdown report (Discord-delivered, no LLM in the
  loop).
- The script attributes CLOSED events (trades, fills, transactions) to
  CATEGORIES (strategies, regimes, sectors, instruments).
- Some closed events have an explicit category captured at the time;
  others don't, because the category-tagging instrumentation landed
  after the events happened.
- The reader (the user or the post-mortem) needs to distinguish "we need
  more data" from "we have data, here's the verdict" without
  fabricating categories for the missing cases.

If your cron fits this shape, follow the recipe. If it doesn't (live
ticks with LLM in the loop, or fully-captured categories), this
reference is overkill — pull a simpler pattern from
`references/periodic-audit-and-profit-leak-post-mortem.md` instead.

## The data source — broker truth, with audit-log overlay

**Pull broker fills as the canonical source.** For Alpaca: extend
`src/trading/alpaca.py` with a `get_filled_orders(start, end, limit)`
helper that returns the same shape you build downstream (`ts`, `symbol`,
`side`, `qty`, `avg_price`, `client_order_id`). Filter to filled
orders only (`filled_at` and `filled_qty > 0` and `filled_avg_price`
non-null). The audit log is NOT a substitute — it captures INTENT
events with `est_price`, not actual fills (pitfall 0j).

**Keep the audit-log reader as a fallback** for offline/CI runs. Add a
`source` parameter with values `"broker"` (default for cron) and
`"audit"` (offline tests). The wrapper script can do
`--source broker || --source audit` so a missing API key doesn't
break the cron — degraded report is better than no report.

The audit log still has one thing the broker doesn't: the `strategy`
field captured at entry. JOIN broker fills with audit-log events on
`client_order_id` for that — never substitute one source for the
other.

## The layered strategy-attribution pattern

For each fill, resolve a category tag via this 4-tier cascade. Tiers
fire in priority order; tier 4 is the explicit "I don't know" bucket
that's visible in the table but excluded from sizing decisions.

1. **Audit-log `client_order_id` exact match.** Walk
   `data/audit/YYYY-MM-DD.jsonl` once for `order_sent` events with
   non-empty `strategy` payload; build `{coid: strategy}` dict.
   Highest priority because it was tagged at entry-time by the agent,
   not retroactively by a human.
2. **Backfill file `client_order_id` exact match.** A small JSON like
   `data/backfill/<topic>.json` mapping FILL-overlaps to category +
   one-line reason citing the evidence (post-mortem file, focus-list
   snapshot, client_order_id hint). Higher priority than ts-fallback
   because the operator explicitly chose the category. Each entry
   MUST cite evidence — never backfill a fill you can't point at a
   source for. Example shape:
   ```json
   {
     "fills": {
       "mrna-pre-pdufa-176": {
         "strategy": "pead",
         "reason": "PDUFA binary catalyst per data/POST_MORTEM_*.md"
       }
     }
   }
   ```
3. **Ts-proximity fallback for audit entries with no `client_order_id`.**
   Some audit entries logged the strategy but not the coid (the
   legacy pattern before the per-Order instrumentation caught up).
   For each broker fill, search audit entries within ±10 minutes of
   the fill's `filled_at`, matching on (symbol, side); pick the
   nearest match. Bound the window TIGHTLY — 10 minutes, not "same
   session" — to prevent false positives on same-symbol entries
   minutes apart. Document the source label as
   `audit_log_ts_fallback` so the operator can tell ground-truth
   attribution from fuzzy attribution.
4. **Explicit `legacy_unattributed` bucket.** Fills with no
   attribution evidence land here. The bucket is visible in the
   report with its full realized P&L (visibility for the operator)
   but excluded from per-strategy sizing decisions (no false
   attribution). Report this bucket's percentage in the recommendation
   so the operator can tell a long-tail backfill from a genuine data
   gap.

Why an explicit bucket (vs. silently merging into `unclassified`):
silently merging destroys information. The operator needs to know
"X% of fills pre-date my instrumentation" vs. "Y% of fills were
in-post-tagging-but-I-just-forgot-to-tag." Both look like
"unclassified" in the bucket; only an explicit naming keeps the
distinction actionable.

## The recommendation logic — distinguish "need data" from "have data"

The recommendation field is the highest-value output of the report.
Two distinct states:

**State A: tagged fills < threshold (default 20).** Recommend
"N more TAGGED fills needed before per-strategy sizing decisions
are meaningful." Surface the legacy_unattributed percentage
explicitly: "Current window has T closed round-trips total — A carry
a known strategy, L (X%) are `legacy_unattributed` (pre-instrumentation
fills without audit-log tag or backfill entry; add them to
`data/backfill/<topic>.json` to reclaim them for sizing)." This
tells the operator two things at once: (1) how far from actionable,
(2) the specific action that closes the gap.

**State B: tagged fills ≥ threshold.** Switch to per-strategy
verdict. Pick the worst CANONICAL strategy by realized P&L; report
its fills, win rate, and P&L. Exclude `legacy_unattributed` from the
worst-strategy calculation — legacy fills aren't part of the active
strategy stack.

Hard-coded thresholds (like "need 20 fills") only work if the data
source can actually reach them. With broker-truth source + backfill +
ts-fallback, 20 fills is realistic over the experiment window.
With audit-log source (the broken state), the recommendation is
unreachable (pitfall 0l). Verify the threshold is reachable from the
data source before committing to it.

## The wrapper script

Pattern: prefer broker-truth, fall back to audit on broker failure.
The wrapper keeps the cron runnable in offline / CI environments
without API access; the degraded report still says "broker source
failed, falling back to audit" so the operator can see why numbers
look thin.

```bash
PYTHONPATH=src:apps "$VENV" -m trading.edge_synthesis --source broker || {
    rc=$?
    echo "broker source failed (exit=$rc); falling back to audit-log source" >&2
    PYTHONPATH=src:apps "$VENV" -m trading.edge_synthesis --source audit
}
```

Don't silently fall back — surface the rc and the fallback reason
so a broker outage is visible in the cron logs.

## Tests

Three tests cover the synthesis module:

1. **Audit-source happy path** (offline). Three trades with
   pead/momentum/unclassified strategies. Asserts each strategy's
   fills/winners/losers/P&L. The legacy test that pinned this module
   before the broker refactor; keep it for offline CI runs.
2. **Broker-source happy path with layered attribution.** Mock
   `trading.alpaca.get_filled_orders` (via `sys.modules` patch — see
   pitfall 0i on the wrapper-object surface for why we patch the
   module, not the function). Inject a small audit log + backfill
   JSON. Verify fills land in the right strategy bucket based on
   which tier of the cascade fired.
3. **Broker-source ts-fallback.** Same as (2) but with the audit-log
   entry deliberately missing `client_order_id`. Verify the
   ts-proximity fallback catches the broker fill via the audit entry
   at the same (symbol, side) within ±10 minutes.

ALSO: a smoke test that calls `_render_markdown(report)` with an
empty / single-bucket / multi-bucket report and asserts the output
is a non-empty string with no exception. Renderer bugs (key-name
drift like `b['losses']` vs `b['losers']`, format-string typos,
column-width overflow) are invisible to data-shape tests; they only
surface in the Discord-delivered markdown on cron fire. Hit once on
the edge_synthesis refactor when `b['losses']` was typed as
`b['losses']` instead of `b['losers']` — passed every synthesize()
test, crashed at first cron invocation. Pitfall 0n.

## Anti-patterns

- **Don't read fills from the audit log.** See pitfall 0j / 0l for
  the mechanism. The fix is broker-truth; this reference is the
  fix.
- **Don't use `audit-log est_price` as a P&L proxy.** The audit log
  stores what the agent expected to fill at; the broker stores what
  actually filled. These are not the same. P&L derived from
  `est_price` systematically overstates order / understates slippage.
- **Don't collapse legacy fills into `unclassified`.** Separate
  bucket. Visibility for cost.
- **Don't silently fall back to audit source on broker failure.**
  Surface the rc in stderr; degrade visibly, not invisibly.
- **Don't ship a recommendation with a hard-coded threshold without
  verifying the data source can reach it.** Threshold should be
  realistic given the actual fill rate the source delivers.

## Related pitfalls in SKILL.md

- 0j — stop-fill events not logged; the data-source problem
- 0l — `edge_synthesis` audit-log source bug; the fix recipe
- 0m — Alpaca SDK enum locations (`Sort` is in `alpaca.common.enums`)
- 0n — render-test coverage rule (data-shape tests don't catch
  renderer bugs)
- 0p — documented pitfall ≠ production fix (verify the actual code
  matches the rule)