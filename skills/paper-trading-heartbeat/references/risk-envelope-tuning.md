# Risk envelope tuning: LIMITS + tests + docs

How to change any value in `src/trading/config.py`'s `LIMITS` dict and
ship it without breaking the existing tests, the agent's behavior, or
the audit. Verified workflow from the 2026-08-21 max_positions bump
(5→10) and stop-required gate (added 2026-08-21).

## The four places that must move together

1. **`src/trading/config.py`** — the value (plus a comment explaining the
   why + a date stamp + the post-mortem that triggered it).
2. **`tests/test_risk.py`** — the existing test that asserted the OLD
   value (often hard-coded positions list) MUST be replaced with a
   parametric version driven by `LIMITS["<key>"]`, so the test follows
   the config instead of pinning it. See the max_positions example.
3. **`PLAN.md`** — the "Risk envelope (per trade)" table at the top of
   the file. Add a row if it's a brand-new gate; update an existing row
   if it's a value change.
4. **`AGENTS.md`** — hard-rule #1 ("Every order goes through
   `trading.risk.check()`") lists the constraints inline. Update the
   list to match.

Skipping any of the four leaves drift between code, tests, and docs.
The drift will eventually fail a rebase or confuse a future agent
mid-tick.

## The parametric-test pattern

```python
from trading.config import LIMITS

def test_max_positions_cap():
    """At LIMITS['max_positions'] open positions, adding a NEW symbol is rejected."""
    cap = int(LIMITS["max_positions"])
    a = make_account(equity=10_000_000, cash=10_000_000)
    pos = [Position(symbol=f"SYM{i}", qty=1, market_value=10_000)
           for i in range(cap)]
    d = check(make_order(symbol="TSLA", qty=1, est_price=100, stop=95), a, pos)
    assert d.verdict == Verdict.REJECTED
    assert "concurrent" in d.reason.lower()


def test_max_positions_below_cap_allows_new_symbol():
    """With fewer than cap open, a fresh symbol APPROVES."""
    cap = int(LIMITS["max_positions"])
    a = make_account(equity=10_000_000, cash=10_000_000)
    pos = [Position(symbol=f"SYM{i}", qty=1, market_value=10_000)
           for i in range(cap - 1)]
    d = check(make_order(symbol="TSLA", qty=1, est_price=100, stop=95), a, pos)
    assert d.verdict == Verdict.APPROVED, d.reason
```

Two tests: one at the cap (rejects), one below (approves). Both
parametrize on `LIMITS["max_positions"]` so flipping the config doesn't
flip a hard-coded `5` to a lie.

For gates that aren't a count (e.g. `max_entry_day_chg_pct`, the new
stop-required gate) you don't need the below-cap mirror — but you do
need a sanity test that proves a valid input still APPROVES.

## Adding a new gate: "stop with entry" (worked example)

Post-mortem 2026-08-21: three names (ABBV/MPC/RTX) sat open with NO
stop orders; RTX was -6.69% with undefined max loss because the entry
Order had no embedded stop and the protective-stop discipline ran on a
separate tick. "Stop with entry" needed to be structural, not a TODO.

Gate logic (insert into `risk.py:check()` as rule 1b, right after the
universe check so it fails fast):

```python
# 1b. Stop required on every Order (post-mortem 2026-08-21).
if order.side == "buy":
    if order.stop is None or order.stop <= 0 or order.stop >= order.est_price:
        return Decision(Verdict.REJECTED,
            f"buy requires stop < est_price ({order.stop} vs {order.est_price})")
else:  # sell
    if order.stop is None or order.stop <= 0 or order.stop <= order.est_price:
        return Decision(Verdict.REJECTED,
            f"sell requires stop > est_price ({order.stop} vs {order.est_price})")
```

Test matrix for a brand-new gate:

| case | input | expected |
|---|---|---|
| degenerate buy, stop=0 | `stop=0` | REJECTED, reason mentions "stop" |
| degenerate buy, stop==entry | `stop=est_price` | REJECTED |
| degenerate buy, stop>entry | `stop=110, est_price=100` | REJECTED (it's a take-profit, not a stop) |
| degenerate sell, stop=0 | `side=sell, stop=0` | REJECTED |
| degenerate sell, stop==exit | `side=sell, stop=exit` | REJECTED |
| degenerate sell, stop<exit | `side=sell, stop=95, est=100` | REJECTED (nonsense for a sell) |
| valid buy | `stop=90, est=100` | APPROVED |
| valid sell | `side=sell, stop=295, est=290` | APPROVED ("sell if it ripps through") |

Eight cases is overkill for one gate; six is enough. Always end with at
least one APPROVED case so a future test refactor can't quietly delete
the happy path.

## The "stricter gate exposes upstream nonsense" trap

Tightening a gate can break pre-existing tests that were passing by
accident. Worked example, 2026-08-21: adding the stop-required gate
broke `test_no_chase_does_not_apply_to_sells` because it was passing a
sell Order with `stop=270, est_price=290` — a stop *below* the exit
price, which is a nonsense order (it means "sell if price drops to
270", which is a limit, not a stop). The test's intent was to verify
sells bypass the no-chase filter; the malformed Order was unrelated to
that intent.

**When this happens:**

1. Confirm the pre-existing test was actually broken (its inputs don't
   match the gate's semantics), not that your new gate is wrong.
2. Fix the test by giving it semantically-valid inputs, not by
   weakening the new gate to accommodate the bad input.
3. In the commit message, name the pre-existing test explicitly so the
   reviewer knows it's a correction, not a workaround.

In this case the test was rewritten to `stop=295, est_price=290, target=300`
— the "sell if it ripps through" semantics — which is what the test's
docstring always claimed it was testing.

The same pattern can hit production callers. If `trading.runner.py` or
`trading.signals.py` builds Orders with degenerate stops, the new gate
will start rejecting them at runtime. Both signal builders were
already passing valid stops (ATR-based for momentum, -3% for
mean-reversion), but verify by grepping:

```bash
grep -rn "Order(" src/trading/ | grep -v "test_"
```

If you find a caller passing `stop=0` or no stop, fix the caller, not
the gate. The gate is the new source of truth.

## Workflow checklist

Before committing a LIMITS change:

- [ ] `LIMITS` value updated with a date stamp + post-mortem ref in the comment
- [ ] Parametric test added (or existing hard-coded test rewritten)
- [ ] Pre-existing tests that exercise the gate still pass with valid inputs
- [ ] PLAN.md risk-envelope table updated
- [ ] AGENTS.md hard-rule #1 updated
- [ ] `pytest.ini`-driven `~/.hermes/mcp-venvs/alpaca/bin/python3 -m pytest` is GREEN
- [ ] No production-data files touched (`git status -s data/`)
- [ ] Commit message cites the post-mortem tick that motivated the change

If all green, one commit. Don't split "config bump" + "test fix" + "docs"
into three — they form one logical change. The next agent that picks
up the repo will read one commit and get the full picture.