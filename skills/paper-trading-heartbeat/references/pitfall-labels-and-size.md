# Pitfall labels and SKILL.md size — read before editing either file

Two constraints on this skill. Both were violated by accident at some
point and the fixes are destructive if you attempt them blind.

## 1. SKILL.md's size — keep it UNDER the spill threshold, do not shrink it to nothing

**Corrected 2026-10-29.** This section used to say the size was load-bearing
and that shrinking it was a token regression. The reasoning was backwards and
the measurement disproved it.

`skill_view` returns the skill inline if the serialized result fits under
`DEFAULT_RESULT_SIZE_CHARS` (100,000, `tools/budget_config.py:13`) and spills
it to `~/.hermes/cache/spillover/` if it does not. The threshold applies to the
**serialized** result, so the raw file can be ~98K before it crosses.

**Spilling does not save tokens. It multiplies them.** Once the result spills,
the agent gets a ~2 KB pointer and then pages the content back in with
`read_file`, and every page is re-sent as fresh context on every subsequent API
call. Measured on the trading cron (`cron_46cb844d*`, 1010 sessions):

| Era | Raw SKILL.md | avg fresh input/fire | avg cache read/fire | avg API calls |
|-----|-------------:|---------------------:|-------------------:|--------------:|
| Aug–Oct 19 (inlined) | 40–57 KB | 60,317 | 683,705 | 15.7 |
| Oct 20–27 (spilled) | 136 KB | 191,544 | 4,619,691 | 32.2 |

The spill era cost **3.2× the fresh input** and **6.8× the cache reads** and
doubled the API calls. (The old note claimed "only 1 of 41 sampled skill lines
reached the tick's context" — true of the *lines*, and it missed that the rest
came back anyway, in pieces, repeatedly.)

**Current state.** `SKILL.md` is 41,301 chars (serializes to 43,217 — well
under the threshold, so it injects inline as one block). The 107 KB
`## Pitfalls` block was moved to `references/pitfalls.md` on 2026-10-29; the
inline section is now a 66-entry title index. Every entry body was moved
verbatim and verified byte-for-byte against the original.

**The rule:** a skill should sit *under* the threshold so it injects in one
piece. Over it means the agent pays for the same content repeatedly. Do not
treat "it spills to disk" as a savings mechanism, and do not compress the file
"for token savings" either — the win came from moving the bulk out, not from
compressing what stayed.

Note the historical `skill_manage` rejection ("content is N characters, limit:
100,000") was a *symptom* of being over the limit, not a reason to keep the
file big. At 41 KB patches work normally.

## 2. Pitfall labels are cross-referenced and COLLIDE across files

`SKILL.md` held 25 pitfall entries (~43.8K chars) before the 2026-10-29
split. The `## Pitfalls` section header reads "TOP 4 — read
`references/tick-pitfalls.md` for full detail", but
`references/tick-pitfalls.md` holds a *different*, 13.6K-char "Top-3" set.
The split is inverted relative to the header's promise.

**The two files reuse the same labels for DIFFERENT pitfalls.** Verified
collisions:

| label | in SKILL.md | in references/tick-pitfalls.md |
|---|---|---|
| `0o` | queued condition whose blocker is MECHANICAL (RSI, price ceiling) | queued condition whose blocker is MECHANICAL (RSI, price level) |
| `0q` | a queued rule naming a specific future tick can be ORPHANED | `trail.evaluate_all` reports "missing GTC stop" for EVERY position |
| `1` | every order runs through `trading.risk.check()` | `Event.now(kind, payload={...})` silently nests the payload |
| `2` | universe is `trading.config.ALLOWED_UNIVERSE` | `Position` wrapper only exposes `(symbol, qty, market_value)` |
| `3` | mode is always live | `terminal()` `lifecycle_guard` "embedded null byte" on clean paths |

There are ~30 cross-references to pitfall labels across SKILL.md, 8
reference files, and `scripts/verify_mode_consistency.sh`, plus audit-log
prose that cites them ("Pitfall 0a", "pitfall 0h", ...). The audit log is
the durable record and is read cold by later ticks, so those citations
must keep resolving.

Consequences:

- **Do not dedupe** the two files by moving entries between them. That
  changes which set is authoritative for any given label.
- **Do not renumber.** Labels were also reused over time for genuinely
  different lessons (`0q` vs `0r` vs `0s` are not a sequence). A naive
  "sort and renumber" is destructive and silently breaks every
  cross-reference above.
- If a new pitfall needs a label, use a fresh one that is unused in BOTH
  files, and append the entry to SKILL.md only if it fits under the
  limit — otherwise put it in a NEW `references/*.md` file.
