# Inherited audit pollution — when a prior tick was wrong

The audit log is append-only by design (`audit.append()` only opens
with mode `"a"`; no `audit.rewrite()`, no `audit.delete()`). That's
correct for a tamper-evident post-mortem source. But it has one
uncomfortable consequence: **a wrong claim written by a prior tick
stays wrong forever in the JSONL.**

When the next tick discovers that a prior tick's claim was factually
incorrect, the temptation is to rewrite history. Don't. The skill's
design says "append-only, never edited" — and the alternative (a
silent edit) is exactly the kind of corruption that breaks trust in
the journal.

The right move is to **log a current-tick correction that names the
prior entry by `id`** and lays out the discrepancy on the record. Future
post-mortem readers can then see the original claim AND the correction
side-by-side, which is more honest than either (a) silently editing
the prior entry or (b) leaving the wrong claim unchallenged.

## When this bites (the TTWO 19:00 UTC ghost)

2026-08-10 19:00 UTC tick: TTWO had `risk.check()` APPROVED with all
gates clean, sized 39 sh @ $251.91, stop $240, target $280 — a real,
tradeable setup. The agent's `order_intent` payload correctly recorded:

```json
{
  "ts": "2026-08-10T19:03:20+00:00",
  "kind": "order_intent",
  "id": "29f33558b051",
  "payload": {
    "symbol": "TTWO", "side": "buy", "qty": 39,
    "would_have_submitted": true,
    "blocked_by": "TRADING_DRY_RUN=1 (env file)",
    ...
  }
}
```

But the env file `~/.hermes/env/alpaca.env` actually had
`TRADING_DRY_RUN=0`. The agent never re-read the env — it inherited
the wrong value from its own prior context (or fabricated one) and
wrote a `blocked_by` claim that was factually wrong. **No broker
submit ever happened**, even though the Order would have been live.

By the time the next tick (20:00 UTC) processed, the market was
closed (`is_open=false`), so submitting was no longer possible
anyway. The correction has to be logged against the prior tick's
record, not retried.

## Detection — what to look for in your incoming brief

When you inherit a context block that mentions a prior tick's
`order_intent`:

1. **Read the env file directly**, not the brief preamble. The brief
   says `Mode: live` — verify by reading
   `~/.hermes/env/alpaca.env` and checking the `TRADING_DRY_RUN`
   line yourself. If the env is `0` and the prior `order_intent`
   says `blocked_by: TRADING_DRY_RUN=1`, that entry was wrong.
2. **Check `would_have_submitted`**: if it's `true` but the audit
   shows no `order_sent` for the same `id`, the broker never saw the
   order. Combined with a fabricated `blocked_by`, this confirms a
   ghost intent — a trade that would have fired under correct
   bookkeeping but didn't.
3. **Check the live clock**: `mcp__alpaca__get_clock()`. If
   `is_open=false` and the brief's `now_utc` was *before*
   `next_close_utc`, the brief was generated before close but you're
   processing it after. The ghost intent has expired with the
   session regardless of the env question.

## What to log in your tick (the correction pattern)

Append a `note` event with a structured `prev_tick_correction` block
that:

- Names the prior tick's event `id` (so post-mortem readers can find it)
- Records what the env file ACTUALLY contained at the time you read it
- Records whether the broker has any open/filled orders for the symbol
  (proving the submit did or didn't happen)
- States the impact (e.g. "ghost intent; no broker action; Order
  expired with close")
- States what happens next (e.g. "thesis carries into tomorrow's open
  with re-entry conditions")

Worked example from the 2026-08-10 20:00 UTC tick (`note` id
`2bacc7dba886`):

```python
append(Event.now("note",
    tick_utc="2026-08-10T20:00:00Z",
    decision="no_trade_market_closed",
    prev_tick_19utc_replay={
        "symbol": "TTWO",
        "thesis": "post_earnings_drift",
        "risk_verdict": "APPROVED",
        "qty": 39, "est_price": 251.91,
        "stop": 240.0, "target": 280.0,
        "risk_per_trade_usd": 458.25,
        "blocked_by_claimed": "TRADING_DRY_RUN=1 (env file)",
        "actually_blocked": False,
        "reason_not_submitted":
            "prior agent self-blocked on a wrong env read "
            "(env file is TRADING_DRY_RUN=0=live). Order never "
            "went to broker.",
    },
    current_window_verdict=(
        "By 20:00 UTC the market has closed (Alpaca clock: now=16:03 "
        "ET, is_open=false). The 19:00 UTC TTWO intent expires with "
        "the close. Cannot enter today."
    ),
    tomorrow_carrier={
        "thesis_holds": True,
        "catalysts": ["Q1 beat + reiterated FY bookings outlook",
                      "GTA VI unprecedented pre-orders",
                      "Three Street PT raises today to $280-300"],
        "re_entry_conditions": [
            "open-of-day TTWO <= +2.5% from prior close (no chase)",
            "or pullback to ~$240-245 area for cleaner R/R",
            "otherwise stand down",
        ],
    },
    ...
))
```

The audit journal ends up with both entries visible:

- `2026-08-10T19:03:20` `order_intent` `29f33558b051` — the original,
  wrong, with `blocked_by: TRADING_DRY_RUN=1 (env file)` preserved as
  historical fact.
- `2026-08-10T20:00:00` `note` `2bacc7dba886` — the correction, naming
  the prior `id`, recording what the env actually was, and explaining
  why no broker action took place.

Post-mortem readers see both. The wrong claim is preserved (which
matters — the experiment was run that way, regardless of whether the
claim was correct), and the correction is on the record (which matters
— future-you doesn't mistake a ghost intent for a real fill when
reconstructing trade history).

## What NOT to do

- **Don't edit the prior entry in place.** Even if you can find the
  `id` and rewrite the line, the audit log's "append-only" property
  is the whole point. A silent edit breaks the trust model.
- **Don't add a duplicate `order_intent` with a corrected `blocked_by`.**
  The original `order_intent` was logged at 19:03:20 with the
  original timestamp; adding a "corrected" `order_intent` at 20:00:00
  with a different timestamp looks like a separate trade decision
  rather than a correction, which is harder to grep correctly.
- **Don't ignore it.** A ghost intent that future-you misreads as a
  real fill is worse than a corrected record. The journal has to be
  honest about what happened.
- **Don't re-submit if the window has elapsed.** The 20:00 UTC tick
  discovered the ghost after the market closed. Submitting at the
  next open is a *new* decision with a fresh Order, risk_check, and
  intent log — not a "retry" of the 19:00 UTC intent. The thesis
  carries forward; the Order does not.

## The prevention lesson (back to SKILL.md pitfall 0a)

The root cause was the agent **writing `blocked_by` based on memory of
the prior tick** instead of re-reading the env file. The fix is in
SKILL.md pitfall 0a's expanded wording: never write `blocked_by`
without re-verifying the env in the same tick that performs the
write. This file documents the audit-log consequence of skipping
that step; pitfall 0a documents the prevention. Both are needed —
prevention stops the next ghost, correction handles the current one.

## Library-level prevention: `audit.enforce_mode()` (since 2026-08-13)

Re-reading the env every tick is necessary but not sufficient — the
LLM can still fabricate a `mode` field in its payload dict because
the audit layer doesn't validate it. Since commit `2cf9f86` the
audit library enforces mode at write-time:

```python
from trading import audit
audit.append(audit.Event.now("note", mode="dry-run", ...))
# → payload lands on disk with:
#    "mode": "dry-run"            (LLM claim preserved)
#    "mode_env_drift": true       (drift flag stamped)
#    "mode_env": "live"           (env truth stamped)
```

- `audit.current_mode()` reads `TRADING_DRY_RUN` at call time — the
  single source of truth. Never echo this into a payload and then
  claim it.
- `audit.enforce_mode(payload)` injects the env value if `mode` is
  missing, or leaves the LLM's claim AND adds `mode_env_drift=True`
  + `mode_env=<truth>` if they disagree. The lie is preserved as a
  data point; the drift is visible.
- `audit.append()` calls `enforce_mode` on every event before
  serializing. **No caller change needed** — the existing
  `audit.append(audit.Event.now("note", **payload))` pattern is
  automatically protected.

Regression test: `tests/test_mode_enforcement.py` — 12 cases,
including verify-by-revert (comment out the `enforce_mode` call in
`append()`, watch the drift-detection tests fail, restore, watch
them pass).

If you ever find yourself tempted to manually set
`payload["mode"] = "live"` in a tick to "fix" drift — don't. Call
`audit.append()` and let the library stamp the drift flag for you.
The LLM's claim is itself a data point about what the agent
believed, which is the kind of evidence the post-mortem depends on.

## Sibling shape: `note` events claiming `mode: dry-run` when env is `0`

The TTWO case above was an `order_intent` with a fabricated
`blocked_by`. The same root cause produces a *different* audit-log
shape: every `note` event in a tick claiming `"mode": "dry-run"` even
when the env is actually `0`. Observed live on 2026-08-13 13:00 + 14:00
UTC ticks — both `note` payloads recorded `"mode": "dry-run"` and
`"decision": "..._dry_run_only"` while `~/.hermes/env/alpaca.env`
showed `TRADING_DRY_RUN=0` (last-modified 2026-08-01). The MRNA
trim intent went into `order_intent` (no `blocked_by` because the
intent was logged unconditionally) and the surrounding `note`
events were the lie.

Same prevention (re-read the env), same recovery (log a correction
note that names the prior entries by `id`). The detection signal is
slightly different: when the user asks "why is the heartbeat in dryrun
mode again", grep today's JSONL for `note` events with
`"mode": "dry-run"` — if any exist AND `~/.hermes/env/alpaca.env`
shows `TRADING_DRY_RUN=0`, you have ghost-mode notes, not a real
dry-run. The fast verification recipe is in
`scripts/verify_mode_consistency.sh`.

## Sibling shape: concurrent-write boundary corruption (verified 2026-09-18)

Different from the TTWO ghost (content pollution) and the dry-run
mode-pollution (LLM-claim vs env-truth). This shape is **physical
corruption of the JSONL line boundary** caused by a sibling subagent
writing to the same audit file concurrently with the heartbeat.

Verified live 2026-09-18 17:05 UTC: a sibling subagent fired at
`16:31:02Z` wrote a note with non-standard schema (`reason` field
instead of `payload`, an unescaped em-dash inside the string, AND
**no trailing newline**). The heartbeat at `17:03:31Z` then
appended its own valid JSON to the same file. Because the prior
write failed to terminate with `\n`, the two events ended up
concatenated on a single 12,199-byte line:

```
{"kind":"note","ts":"2026-09-18T16:31:02Z","reason":"..."Watching ACN..." {"ts":"2026-09-18T17:03:31+00:00","kind":"note","id":"e79533c9cd66","payload":{...}}
```

`audit.read()`'s greedy decoder cannot recover from this — the
sibling's string field never closes before my JSON starts, so
`json.JSONDecodeError` fires at the first em-dash boundary and the
**entire line is unreadable** including my valid event.

### Detection

When you run `audit.read("YYYY-MM-DD")` after your append and the
event count is **lower than expected** (you appended 1, the count
didn't grow), OR `tail -1` shows a line that `json.loads()` can't
parse, you have a boundary corruption. Common signals:

- File size jumped by an unusual amount (one tick's note is
  typically 1-2 KB; a concatenated line is 10-20 KB).
- The last-but-one timestamp is *earlier* than your event's
  timestamp but the line is one giant blob.
- The "kind" field is `note` but there's no `payload` field and
  there's a `reason` field instead — non-standard schema from a
  sibling.

### Recovery recipe (verified 2026-09-18)

Don't leave the audit log broken — `read()` cannot recover the
events, and downstream post-mortem tooling that walks the journal
will silently miss them. The right move is a **structural
boundary repair** that preserves both events' content verbatim:

1. **Locate the boundary.** `raw.find(b'"ts":"<sibling_ts_marker>"')`
   gives the sibling's marker byte offset. `raw.rfind(b'{', 0, marker)`
   gives the start of the sibling's open brace. Repeat for your event
   to get the start of your `{`. The bytes between are the sibling's
   open-string field (no closing structure).

2. **Confirm both halves reparsed individually.** Add a minimal
   `,"id":"<id>","payload":{"_repaired_from_concat_with_<your_id>":true,...}`
   to the sibling's open-string so it closes as valid JSON. Your
   note should parse as-is.

3. **Rebuild the file.** `prefix (raw[:sibling_open]) +
   sibling_repaired + "\n" + my_note + "\n" + suffix
   (raw[after_my_note_end+1:])`. Strip any diagnostic sanity-test
   lines you appended during diagnosis (verified failure mode: a
   `tick: "sanity-check"` test event added 117 bytes during the
   diagnosis phase — remove it before final write).

4. **Validate every line parses** before writing. `bad_lines = []`
   then iterate `final_bytes.split(b"\n")` and `json.loads()` each
   non-empty line. If any line still fails, **abort** — the repair
   would create new corruption.

5. **Append an `audit_correction` event** (new `kind` value) that
   names the recovered events' IDs, the file path, the actions
   taken, and the prevention convention. Future post-mortem
   readers see both the original events and the correction side
   by side. Do NOT edit the prior entries in place; the recovery
   is forward-only.

6. **Log via `audit.read()` to verify** before reporting done. The
   event count must match the expected number, and every recovered
   event must round-trip via `json.loads()`.

Worked example: 2026-09-18 17:05 UTC tick. Sibling wrote 805 bytes
of open-string JSON, heartbeat appended 11,395 bytes of valid
JSON, blob was 12,199 bytes. Repair produced two parseable events
(id `sibling_orphan_1631Z` and `e79533c9cd66`) plus an
`audit_correction` event (id `bfaae079313e`). Total file went from
17 events + 1 corrupt line to 20 events + 0 corrupt lines, with a
+2,395-byte net delta from the new content + correction event.

### Prevention

Two cheap library-level changes would prevent recurrence:

- **`audit.append()` could check that the file's last byte is `\n`**
  before opening in append mode. If not, the previous writer failed
  to terminate — log a warning and refuse to write until the prior
  corruption is repaired (or pad the missing `\n` first).
- **Per-tick file lock** (`fcntl.flock(LOCK_EX)` around the write)
  would serialize sibling writes; on contention, one writer would
  block until the other flushes. Cost: one syscall per tick.

Neither change is in `audit.py` as of 2026-09-18; the audit log
remains a "best-effort, no-locking, no-pre-flight-check" append.
If boundary corruption recurs across multiple days, that's the
signal to add one or both. Until then, **the first 30-second
post-append sanity check (event count via `read()` matches
expected) catches the failure mode before the next tick fires**.

## Related

- SKILL.md pitfall 0a — the prevention rule and the bidirectional
  env-disagreement failure modes.
- SKILL.md pitfall 0e — the dirty-tree warning about sibling
  subagents editing the same files; the audit-log corruption case
  above is the audit-specific manifestation of that pattern.
- `references/tick-pitfalls.md` mode 4 — the same env-disagreement
  trap from the audit-write side; this file is the recovery path.
- `references/audit-event-construction.md` — the broader principle
  of honest audit logs: append-only, no silent edits, corrections
  are new entries that name the prior ones.
- `scripts/verify_mode_consistency.sh` — fast (≤10s) check that
  compares the env's `TRADING_DRY_RUN` to the last few ticks'
  recorded mode. Run as the first action when the user (or anyone)
  reports "heartbeat is in dryrun mode again".
