# `Event.now()` payload convention (FLAT, not double-nested)

The on-disk audit JSONL convention is **flat**:

```json
{"ts": "...", "kind": "note", "id": "abcd...", "payload": {"tick_utc": "...", "decision": "...", ...}}
```

The `Event` dataclass is `Event(ts, kind, id, payload)` and the audit
reader (`trading.audit.read()`) and every grep pattern downstream expect
this layout. The top-level `payload` is the dataclass field; its value is
your flat dict of named fields.

## The rule

```python
from trading.audit import append, Event

note_fields = {
    "tick_utc": "2026-08-09T11:00Z",
    "decision": "no_trade_market_closed_weekend_overnight",
    "market_state": "is_open=false (Sunday weekend)",
    "reasoning": "Cash is a position; market closed; no edge.",
    # ...all your reasoning fields
}

# CORRECT — flat kwargs (Mode B in references/tick-pitfalls.md)
ev = Event.now("note", **note_fields)
append(ev)

# ALSO CORRECT — direct constructor (Mode C)
ev = Event(
    ts=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    kind="note",
    payload=note_fields,
)
append(ev)

# ALSO CORRECT — use the template (Mode D)
from templates.no-trade-note import log_no_trade_note
log_no_trade_note(tick_utc=..., decision=..., ...)
```

## The trap (do NOT do this)

```python
# WRONG — double-nests your payload, breaks every grep pattern
ev = Event.now("note", payload={"payload": note_fields})
# on disk: {"ts": ..., "kind": "note", "payload": {"payload": {"tick_utc": ...}}}
# jq '.payload.decision' returns null forever after.

# WRONG — silently nests the payload under key "payload"
ev = Event.now("note", payload=note_fields)
# on disk: {"ts": ..., "kind": "note", "payload": {"payload": {"tick_utc": ...}}}
```

Both forms put your fields one level too deep. This file's previous
revision called the first form the convention — that was the bug. The
on-disk truth (verified by reading every `data/audit/*.jsonl`) is flat
kwargs or the direct `Event(...)` constructor.

## Why this matters

When post-mortem grep runs at the end of the 14-day experiment, the
script will do:

```bash
jq '.payload | select(.decision != null) | .decision' data/audit/*.jsonl
```

If your note is double-nested, the jq expression returns null and the
script silently treats every decision as "unknown". A whole day of
audit notes becomes invisible.

## Verification (run after every `append(ev)`)

```python
from trading.audit import read
last = read("YYYY-MM-DD")[-1]
assert isinstance(last["payload"].get("payload"), dict), \
    f"NESTED PAYLOAD on kind={last['kind']} — fix before continuing"
# expected: AssertionError only if you fell into the trap
```

Or from the shell:

```bash
tail -1 data/audit/YYYY-MM-DD.jsonl | python3 -c "
import json, sys
d = json.loads(sys.stdin.read())
nested = isinstance(d['payload'].get('payload'), dict)
print('OK (flat)' if not nested else 'BROKEN (double-nested)')
"
```

## Historical note

Earlier ticks (2026-08-07 and earlier) were sometimes logged with the
double-nested form. The grep patterns in the post-mortem script and the
`Event.now` examples in this skill were updated to match the FLAT form.
If you encounter historical double-nested notes during a backfill or
audit cleanup, see `references/audit-event-construction.md` for the
detection-and-rewrite recipe.