# Audit Event construction: the `Event.now(**payload)` double-wrap trap

Discovered 2026-08-07 07:00 UTC tick. Burned one trade event cycle (COR
entry) rewriting three corrupted audit entries before catching it. The
trap is **silent**: writes succeed, exit code is 0, but the payload
is nested under `payload.payload` so every downstream reader
(`trading.audit.read()`, JSONL dump, post-mortem grep) sees
`{...} -> {"payload": {...}}` instead of `{...}`.

**Re-observed 2026-08-07 12:00 UTC tick** — the agent (LLM) built an
ad-hoc no-trade note script and called `Event.now(kind="note",
payload=payload)` instead of `Event.now("note", **payload)`. The
corruption persisted across the whole chain of recent audit entries
because the trap is silent and the per-tick detection assert was not
run. The fix recipe below was already documented; the agent didn't
follow it.

## What the API looks like (deceptively inviting)

```python
@dataclass
class Event:
    ts: str
    kind: Literal[...]
    id: str = field(default_factory=...)
    payload: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def now(cls, kind: str, **payload: Any) -> "Event":
        return cls(
            ts=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            kind=kind,
            payload=payload,        # <-- the trap
        )
```

`Event.now` is written as `payload=payload` — so any kwargs you pass
get spread into a dict and assigned to `Event.payload`. **The kwargs
become the keys of `payload`.** This is correct only if your kwargs
*are* the payload contents.

## The two failure modes

### Mode A: you forget and pass `payload={...}` as a kwarg

```python
# WRONG — common mistake when copying Event() construction patterns
ev = Event.now(
    kind="order_sent",
    payload={"symbol": "COR", "qty": 30, "status": "accepted"},
)
print(ev.payload)
# {'payload': {'symbol': 'COR', 'qty': 30, 'status': 'accepted'}}   # nested!
```

The kwarg `payload={...}` becomes the *value* of `Event.payload['payload']`.
The actual payload fields (`symbol`, `qty`, `status`) are gone from
where downstream readers look.

### Mode B: you correctly spread the dict (right path for `Event.now`)

```python
# RIGHT — when using Event.now, spread the dict via **
ev = Event.now(
    kind="order_sent",
    symbol="COR", qty=30, status="accepted",
)
# Or equivalently:
payload = {"symbol": "COR", "qty": 30, "status": "accepted"}
ev = Event.now("order_sent", **payload)
```

This works because `**payload` unpacks the dict into kwargs, and
`Event.now`'s `payload=payload` reassembles them as the top-level
payload keys. Both shapes produce `payload == {"symbol": ..., "qty": ...}`.

### Mode C (preferred when payload is already a dict variable): direct constructor

```python
# RIGHT — also valid, bypasses the ** trap entirely
from datetime import datetime, timezone
ev = Event(
    ts=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    kind="order_sent",
    payload={"symbol": "COR", "qty": 30, "status": "accepted"},
)
print(ev.payload)
# {'symbol': 'COR', 'qty': 30, 'status': 'accepted'}
```

This is the **safest** path when you already have a payload dict
literal — there is no `**` ambiguity. Use this for trade-tick events
that have a multi-line payload you want to keep readable.

### Mode D (preferred for no-trade hourly notes): use the template

`templates/no-trade-note.py` exposes `log_no_trade_note(...)` which
takes explicit keyword args (`tick_utc`, `decision`, `candidates_evaluated`,
etc.) and internally calls `Event.now("note", **payload)` (Mode B). The
function signature forces correct construction; there is no way to
call it with `payload=` as a kwarg because that name isn't a parameter.

**The template is the highest-safety path for no-trade ticks** because
the agent typically writes an ad-hoc note script for each tick and
that ad-hoc path is exactly where Mode A bites. Always reach for the
template; if you need fields the template doesn't expose, add them to
the template (and re-run the worked example to confirm Mode B
preserved). The template also enforces a structured schema
(`held_position_state`, `candidates_evaluated`, `sector_signals`,
`data_quality`) that makes post-mortem queries greppable in a way
free-form prose payloads are not.

## Why the bug is so easy to make

The dataclass pattern `Event(ts=..., kind=..., payload={...})` is
idiomatic — agents reach for it naturally. The classmethod
`Event.now(kind, **kwargs)` was added later for convenience but the
parameter name `**payload` is misleading: it looks like an arg named
`payload`, not a kwargs-spreader. The two patterns look interchangeable
when they aren't.

The `templates/no-trade-note.py` file uses `Event.now("note", **payload)`
correctly (spread the dict), and has an inline comment to remind
maintainers. That comment is easy to miss and only helps if you reach
for the template — ad-hoc trade-tick scripts written from the SKILL.md
example code are where the trap fires.

## Detection (catch it before it goes to the broker)

After ANY `append(ev)` in a tick, run this two-line sanity check
**before** submitting the order:

```python
from trading.audit import read
events = read("YYYY-MM-DD")
last = events[-1]
assert "payload" not in last["payload"], (
    f"NESTED PAYLOAD in {last['kind']} (id={last['id']}): "
    f"{list(last['payload'].keys())}"
)
```

If `payload` shows up as a key inside `payload`, the entry is
Mode-A-broken. Rewrite it via Mode C (direct Event constructor) and
append again. **Also rewrite the prior entries in the same tick**:
the whole chain (risk_check → order_sent → note) gets the same bug
because the same mistake is made three times in a row.

### Catch-it-at-write-time pattern (preferred for ad-hoc scripts)

If you really must write the Event inline (skipping the template),
build the Event first, then inspect `ev.payload` BEFORE appending:

```python
ev = Event.now("note", **payload)
assert "payload" not in ev.payload, "Mode-A trap fired — use **payload or Event(...)"
append(ev)
```

This catches the bug at construction time (1 line, no JSONL read
needed) rather than after the fact. Combine with Mode D (use the
template) and the bug class disappears.

## Cleanup recipe when you find a corrupted chain

Three steps:

1. **Read the file, identify the broken event ids** (the ones where
   `payload["payload"]` exists and contains the real data).
2. **Rewrite the file in place, dropping the broken lines.**
3. **Append the corrected events** with Mode C (direct Event constructor).

```python
import json
from datetime import datetime, timezone
from trading.audit import Event, append, _day_path

# 1. find broken events
path = _day_path("2026-08-07")
broken_ids = {"abc123...", "def456...", "ghi789..."}   # from read() above
kept = []
with open(path, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            kept.append(line); continue
        if obj.get("id") in broken_ids:
            print(f"  dropping: {obj['kind']} id={obj['id']}")
            continue
        kept.append(line)

# 2. rewrite
with open(path, "w", encoding="utf-8") as f:
    for line in kept:
        f.write(line + "\n")

# 3. append corrected events (Mode C — direct constructor)
ev = Event(
    ts=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    kind="risk_check",
    payload={"symbol": "COR", "verdict": "APPROVED", ...},
)
append(ev)
```

Note: this mutates the audit log. The skill's design says "append-only,
never edited", but in this corner case the edit *is* the correction —
the original entries are objectively broken (key-nested-under-itself
is invalid JSONL structure for a downstream consumer), and a
post-mortem reader needs the corrected version. Tag the rewritten
entries' `ts` with the original timestamp if you can recover it,
otherwise the rewrite shows up as the new tick timestamp — acceptable,
better than corrupted data.

**Backfill scope**: if you discover Mode-A corruption in *prior* ticks
(not just this tick), the cleanup should backfill **all** events on
the affected UTC day, not only the current one. The 2026-08-07 12:00
UTC audit shows a long history of Mode-A nesting — every note in
`data/audit/2026-08-07.jsonl` with a top-level `payload` key whose
value is itself a dict with the actual fields is corrupted. A single
backfill pass at end-of-experiment is cheaper than tick-by-tick
rewrites.

## Prevention checklist

For every `Event` construction in a tick:

- [ ] **Default to `templates/no-trade-note.py`'s `log_no_trade_note()`** for
      no-trade ticks. It enforces Mode B by construction.
- [ ] If using `Event.now(...)` and payload is a dict literal, **spread
      it with `**`**, do not pass `payload=` as a kwarg.
- [ ] If payload is already a multi-line dict you want to keep
      readable, use `Event(...)` constructor directly (Mode C) OR
      `Event.now(kind, **payload)` (Mode B) — never `Event.now(kind, payload=payload)`.
- [ ] After every `append(...)`, run the detection assert above
      **before** submitting the broker order. Catching the bug here
      costs seconds; catching it after the post-mortem reader chokes
      on nested-payload cost hours.

## What this trap does NOT affect

- `Event.ts`, `Event.kind`, `Event.id` — set by the classmethod
  correctly regardless of which mode you use.
- `Event.now("note")` with NO extra kwargs — produces
  `payload == {}`, which is harmless even if you'd meant Mode A.
- `append(ev)` itself — writes the line as-is, including the nested
  payload. The bug is in construction, not persistence.