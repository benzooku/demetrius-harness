# Dry-run toggle removal — post-mortem (2026-08-18)

## TL;DR

The heartbeat had a `TRADING_DRY_RUN` env-var flag meant to gate
orders. The dual-path enforcement could not survive the cron → LLM
subshell handoff. **Every tick from 2026-07-31 through 2026-08-18
logged `mode: "dry-run"` (or `mode: "live"` with
`mode_env_drift: true`) but no orders ever fired.** The experiment
never actually traded live.

Resolution: structural removal. No flag, no env var, no
reconciliation. Mode is hardcoded `"live"`. Commit `6eb50cf`.

## What the dual-path looked like

```
cron → bash wrapper (sources ~/.hermes/env/alpaca.env, sets TRADING_DRY_RUN=0)
       └─→ exports TRADING_DRY_RUN=0 to subprocess env
           └─→ trading.context --mode live   ← sees TRADING_DRY_RUN=0
                                                prints "Mode: live" header
           └─→ agent (LLM)
                   └─→ terminal(...)/execute_code(...) spawns fresh Python
                       └─→ os.environ["TRADING_DRY_RUN"] is UNSET
                           └─→ audit.current_mode() returns "dry-run"
                               └─→ audit.append() stamps mode="dry-run"
                                   └─→ agent reads own stamped payload,
                                       decides "I'm in dry-run",
                                       never calls place_stock_order.
```

The bash wrapper's env export does NOT survive into the LLM's nested
Python subprocesses. `terminal()` and `execute_code()` invoke fresh
shells; nothing inherits. Three separate guards were layered on top of
this single broken handoff and none of them caught the drift fast
enough to be useful:

- **Library guardrail (commit `2cf9f86`, 2026-08-13):**
  `audit.enforce_mode()` stamped `mode_env_drift: true` and
  `mode_env: "live"` when the LLM's claim disagreed with the env. It
  caught the drift; it did NOT change the outcome. The agent still
  read its own stamped payload, decided dry-run, and skipped the
  submit. The drift flag is great for post-mortem readers but useless
  for the live path.
- **Re-read-env discipline (pitfall 0a, pre-removal text):** told the
  agent to call `os.environ.get("TRADING_DRY_RUN")` before deciding
  whether to submit. Worked for the LLM's own subprocesses if the
  agent remembered to do it; the wrapper's env export still didn't
  reach them. Three observed failure modes — see the old pitfall 0a
  text archived below for the historical record.
- **Cron wrapper source order:** `set -a; source $ENV_FILE; set +a`
  was already correct. The wrapper itself worked; the LLM's nested
  subprocesses just didn't inherit.

## What was changed

| File                                       | Change                                                                                                            |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| `src/trading/audit.py`                     | `current_mode()` always returns `"live"`. `enforce_mode()` deleted. `append()` no longer mutates payloads.         |
| `src/trading/runner.py`                    | `--dry-run` / `--live` CLI args removed. `submit()` and `run_cycle()` no longer branch.                            |
| `src/trading/context.py`                   | `--mode` arg dropped. Briefing header prints `Mode: live` unconditionally.                                        |
| `scripts/trading_heartbeat_agent.sh`       | No longer sources `TRADING_DRY_RUN`, no longer passes `--mode`.                                                    |
| `~/.hermes/env/alpaca.env`                 | `TRADING_DRY_RUN` line removed.                                                                                   |
| `PLAN.md`                                  | "Dry-run / live toggle" section replaced with a "Mode" note.                                                      |
| `tests/test_mode_enforcement.py`           | Rewritten — 5 tests locking in the new behavior (mode always live; `enforce_mode` gone; append doesn't touch payloads). |
| Cron prompt `46cb844dfc2e` (heartbeat)     | Dropped dry-run language. Now reads: "The briefing header shows `Mode: live` unconditionally — there is no dry-run toggle anymore." |
| Cron prompt `068f2cf9e53a` (sunday-preview)| Dropped dry-run framing for the no-orders-today rule (it's because the market is closed, not because of a toggle). |
| `AGENTS.md` rule 4                         | **NOT updated.** File is in Hermes' protected list and requires explicit user consent to edit. Surface as a deviation. |

`scripts/trading_heartbeat_agent.sh` was synced to
`~/.hermes/scripts/trading_heartbeat_agent.sh` (md5 match) — Hermes
rejects symlinks that resolve outside its scripts dir, so the
canonical copy must be mirrored.

## Verification

- **61 tests pass** (`~/.hermes/mcp-venvs/alpaca/bin/python3 -m pytest
  tests/ -q`), exit 0.
- `bash ~/.hermes/scripts/trading_heartbeat_agent.sh` runs end-to-end
  and the briefing prints `**Mode:** \`live\``.
- `audit.current_mode()` returns `"live"` for `TRADING_DRY_RUN` set to
  any of `unset`, `"0"`, `"1"`, `"false"`, `"off"`, or any junk
  string.
- A direct `audit.append(audit.Event.now("note", decision="x"))`
  writes a payload WITHOUT a `mode` field — the layer doesn't mutate
  anymore.

## General lesson (the part that outlives this skill)

When a config flag has caused repeated drift incidents across process
boundaries (cron → subshell → LLM → nested subprocess), the right move
is **structural removal** of the flag, not another reconciliation
layer. Reconciliation layers multiply failure modes — each new guard
catches one path but the next drift still gets through somewhere else.
Single-source-of-truth removes them.

The diagnostic test: if you've added three or more guards and the
incident is still happening, you are reconciling a design that
shouldn't exist. Step back. Either the flag is necessary (in which
case put it in ONE place and trust that one place), or it isn't (kill
it). The "trust the env file" / "grep the env" / "library-level
guardrail" / "source the env yourself" sequence is what three
attempts at the same broken reconciliation looks like.

## Legacy data

JSONL audit entries from 2026-07-31 through 2026-08-18 contain
`mode: "dry-run"`, `mode: "live"`, and `mode_env_drift: true` /
`mode_env: "live"` fields. **These are accurate to their era and
should NOT be rewritten.** Post-mortem readers seeing
`mode_env_drift: true` should read it as "the experiment had a config
flag that kept drifting; we removed it 2026-08-18; see commit
`6eb50cf`." Anything after 2026-08-18 14:30 UTC should be uniformly
`mode: "live"` (or absent entirely, since `audit.append` no longer
auto-injects).

---

## Archive: pre-removal pitfall 0a text (for the historical record)

> **0a. The brief's `Mode: live` line and the actual env can disagree
> in BOTH directions — and the LLM can fabricate the wrong one.** The
> wrapper computes `MODE=...` from `TRADING_DRY_RUN` correctly, but
> the brief preamble can lag (or always read "live" if the rendering
> path doesn't re-read the env). **The source of truth is the env
> file**, not the preamble.
>
> **Brief says live but env=1**: log `order_intent` with
> `would_have_submitted=true` and `blocked_by` set; do NOT submit.
> (Seen 2026-08-10 19:00 UTC brief AND 2026-08-13 14:00 UTC brief —
> the briefing header can read "live" while the env is unset.)
>
> **Brief says live and env=0, but LLM invents `TRADING_DRY_RUN=1` in
> the audit log**: never write `blocked_by` based on memory — re-read
> the env file directly.
>
> **The grep is not the source.** A common trap (verified 2026-08-14
> 14:00 UTC tick): agent grep'd `~/.hermes/env/alpaca.env` to confirm
> `TRADING_DRY_RUN=0`, wrote `mode: "live"` in the payload, but the
> standalone one-shot script's `os.environ["TRADING_DRY_RUN"]` was
> unset. Cron wrapper sources the env via `set -a` before invoking
> Python; ad-hoc one-shot scripts from `terminal()` run under a fresh
> shell with no inherited env.

This whole block is the kind of guidance the general lesson above is
a reaction to. If you find yourself writing it again — or worse,
adding a fourth bullet — that is the signal to kill the flag, not
document the next drift.
