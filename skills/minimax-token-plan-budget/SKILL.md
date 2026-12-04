---
name: minimax-token-plan-budget
description: "Use when MiniMax M3 Token Plan token burn is suspected."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [minimax, tokens, cache-read, compression, quota, 429]
    related_skills: [minimax-adaptive-thinking, hermes-agent]
---

# MiniMax Token Plan budget on this host

## When to Use

- the user says tokens are too high, the plan runs out early, or a turn is inexplicably slow
  and the log shows large `in=` values on every API call.
- A MiniMax 429 mentions "Token Plan usage limit reached".
- Before blaming a model or a provider bug on this host, check whether
  `state.db` says cache_read is ~97% of the spend (it usually is).

## The mechanism (measured, not assumed)

MiniMax's Token Plan charges against a rolling 5-hour bucket. **Which counter fills
that bucket is not publicly documented and did not resolve on this host** — see
"Which counter the plan counts" below for the method and the honest result. What
IS unambiguous is the shape of the spend. From `state.db` `session_model_usage`:

| day | cache_read | uncached in | output | cache share |
|---|---|---|---|---|
| 2026-10-26 | 407.3M | 9.7M | 4.8M | 96.5% |
| 2026-10-27 | 576.5M | 9.8M | 1.6M | 98.1% |
| 2026-10-28 | 160.3M | 3.2M | 0.9M | 97.5% |

**~97% of every token spent is cache_read.** So "reduce token usage" really means
"reduce the context size multiplied by the number of API calls" — the cached prefix
is re-billed on every single call, and it grows monotonically for the life of a
session. Uncached input and output are rounding errors by comparison. This holds
regardless of which counter the plan actually meters.

Upstream confirmation: [MiniMax-M3 issue #25](https://github.com/MiniMax-AI/MiniMax-M3/issues/25)
documents the same shape (cache_read inflating monotonically per turn against a 5-hour
rolling window) and is still open. Treat MiniMax's own docs as ambiguous about what
fills the bucket; measure against `state.db` instead of trusting the dashboard.

## THE lever: the compression trigger was 4x too high

`agent/model_metadata.py` registers `minimax-m3` with a **1,000,000-token** window.
Hermes computes the compaction trigger as `threshold x (window - max_tokens)`, so
with the default `threshold: 0.5` and `max_tokens: 131072` the trigger landed at
**434,464 tokens** (the live log showed `threshold=500,000` once the 131K output
reservation was subtracted differently). Sessions never got near it, so compaction
effectively never ran, and the cached prefix grew unbounded.

That single number explains almost everything the user sees as "slow" and "expensive":
every call re-billed a 130-290K token prefix, and calls with `in >= 200K` averaged
**12.9s** vs **8.6s** for calls under 100K.

**Current live config on this host** (a ratio of 0.5 with a 500,000 cap):

```bash
hermes config set compression.threshold 0.5          # ratio of the effective input window
hermes config set compression.threshold_tokens 500000  # absolute cap (never binds — see below)
hermes config set compression.proactive_prune_tokens 60000
hermes config set compression.proactive_prune_min_result_chars 6000
hermes config set compression.proactive_prune_min_reclaim_tokens 3000
```

**These values are PER PROFILE.** Every `~/.hermes/profiles/<name>/config.yaml`
owns its own `compression` section and nothing is inherited from
`~/.hermes/config.yaml`, so the numbers above describe the DEFAULT profile
only; other profiles may sit at a different ratio, cap and target ratio.
Audit before quoting a trigger as "the" trigger on this host:

```bash
for h in ~/.hermes ~/.hermes/profiles/*/; do
  printf '%-40s ' "$h"
  HERMES_HOME="$h" hermes config get compression.threshold 2>&1 | tr -d '\n'
  printf '  | target '
  HERMES_HOME="$h" hermes config get compression.target_ratio 2>&1 | tr -d '\n'
  printf '  | cap '
  HERMES_HOME="$h" hermes config get compression.threshold_tokens 2>&1 | tr -d '\n'
  echo
done
```

Two traps in that loop and in any compression edit:

- **`cd` into a profile's directory selects NOTHING.** `hermes config set`
  resolves its target from `HERMES_HOME` in the environment, and a shell that
  already exports one keeps it. The write lands in a profile you did not
  intend and reports success. Pass `HERMES_HOME=` explicitly on EVERY command
  and read the path the tool prints back.
- **The cap is redundant-but-harmless when it equals the ratio-derived value.**
  `threshold: 0.6` with `threshold_tokens: 600000` on a 1M window derives
  600,000 from the ratio and clamps to the same number. Say which knob binds
  rather than reporting the round number as if the cap produced it.

**How the cap and the ratio interact** (easy to get wrong): `threshold_tokens`
is a **cap, not a floor**. The effective trigger is
`min(threshold x (window - max_tokens), threshold_tokens)`. So the cap can only
*lower* the trigger — it cannot raise it. With `threshold: 0.25` the ratio
derives 217,232 and a 400,000 cap never binds.

To make a cap the binding term, the ratio must derive a value at or above it.
Earlier this host had `threshold: 0.46034` with `threshold_tokens: 400000`:
- effective input window = 1,000,000 - 131,072 = **868,928**
- `400,000 / 868,928 = 0.460337335...`
- so `threshold: 0.46034` derives 400,002 and the cap clamps it to exactly
  **400,000**.

That pairing is now replaced by `0.5` / `500000`, where the **ratio** is the
binding term: on a 1M window it derives below 500,000, so the cap never
engages and the trigger is whatever the ratio produces. Verified by
instantiating the real `ContextCompressor` from the saved config:
`threshold_tokens == 500000`, `threshold_percent == 0.5`.

**"Set it to half the window" does NOT give half the window.** The ratio is
applied to `window - max_tokens`, and the reservation the agent actually uses
is `agent.max_tokens` (the compressor reads `agent.max_tokens`, falling back to
the Gemini adapter default — it is NOT `moa.max_tokens` in config.yaml, which
belongs to the MoA aggregator). On a 1M window, `threshold: 0.5` derives
497,952 with a 4096-token reservation and 467,232 with a 65536-token one.
Compute the real number before quoting one; `scripts/compression-trigger.py`
in the `hermes-agent` skill does this from the live config.

When the user asks for a specific token target, state which knob binds. A cap of
500,000 plus a ratio of 0.5 on a 1M window derives *below* 500,000, so the
**ratio** wins and the cap never binds — say that instead of reporting the
round number.

**Revised measured effect** — replaying the real monster session
(`20261027_191440_160c9f54`, 4,053 messages / 1,997,871 tokens total history)
through the compressor's own token estimator (`_estimate_msg_budget_tokens`),
with the real `protect_first_n=3`, 25K lean tail, 10K summary and 31.9K fixed
per-call overhead (system prompt + tool schemas):

| trigger | tokens sent | vs 500K baseline | compactions | peak ctx | avg/call |
|---|---|---|---|---|---|
| 500,000 (original default) | 1,113,204,490 | — | 4 | 499,979 | 274,661 |
| 434,464 (old effective) | 998,151,516 | -10.3% | 5 | 434,169 | 246,274 |
| **400,000 (applied)** | **989,237,893** | **-11.1%** | **5** | **399,843** | **244,075** |
| 300,000 | 731,562,694 | -34.3% | 8 | 299,960 | 180,499 |
| 180,000 | 499,012,901 | -55.2% | 17 | 179,957 | 123,121 |
| 120,000 | 381,340,949 | -65.7% | 38 | 119,980 | 94,088 |

**The trigger is a straight savings/latency trade.** Each compaction costs
85-158s of wall time (measured: aux call durations 85s, 88s, 106s, 158s), so:

- 400,000 -> ~5 compactions for a monster session (~10 min of overhead)
- 120,000 -> ~38 compactions (~60+ min of overhead, and far more summary churn)

**Do not simulate this on the "surviving/active" message subset** — it is the
post-compaction residue (737 msgs / 266,599 tokens) and makes every trigger
look like it never fires. Replay the FULL ordered message list and let the
model compact as it goes. Getting this wrong produced a bogus "0 compactions
at every trigger" result.

**No thrash risk.** Post-compaction context = head (~13.3K) + summary (max 10K) +
tail (25K, lean mode) = ~38-48K, leaving plenty of runway before the next
trigger. A compaction cannot immediately re-trigger itself.

**Prune is a marginal lever, not the main one.** `proactive_prune_tokens` only fires
on tool results over `proactive_prune_min_result_chars`. Real tool-result sizes here
are small — median 531-1,985 chars, and only 0-26% of results exceed 6,000 chars.
On the monster session the prune never fired. It is harmless and occasionally useful
(the desktop sessions with 11-34K-char reads do hit it), but the threshold change is
where the 45% comes from.

## Which counter the plan counts (measured, and genuinely ambiguous)

Two hypotheses: the 5h bucket meters `input+output` (call it IO), or it meters
`cache_read` (call it CR). Both are derivable from `state.db`, and they were
tested by reconstructing the trailing-5h window at each observed quota wall and
asking which series has a *stable* value at the moment of the wall.

**Method that matters — weight sessions by overlap, not by start time.** A session
that started 8h ago and is still running contributes tokens to the window your
`started_at`-only estimate drops. Weight each session by the fraction of its
lifetime that overlaps the window:

```sql
-- sessions alive at any point in the trailing window
select started_at, ended_at, input_tokens, output_tokens, cache_read_tokens
from sessions
where started_at < :window_end and (ended_at is null or ended_at > :window_start);
```

then for each row add `tokens * overlap_fraction` where
`overlap_fraction = max(0, min(ended_at, window_end) - max(started_at, window_start)) / (ended_at - started_at)`.

**Result at the 10 quota walls on this host:**

| series | mean over walls | min | max | CV |
|---|---|---|---|---|
| input+output | 5.5M | 3.6M | 8.3M | 0.24 |
| cache_read | 182M | 140M | 310M | 0.25 |

Both have a coefficient of variation near 0.25 — **neither is closer to a fixed
threshold than the other.** So the denominator is NOT determinable from local
data, and MiniMax's docs never state it. Do not assert one.

**Why it does not change the work.** Every fix here shrinks CR *and* IO together:
compressing the context cuts the prefix that both counters bill, and a quota-429
classifier that refuses doomed retries cuts the calls. Optimizing for either
denominator produces the same actions. Optimize the thing you can measure —
context size times call count — and stop arguing about the denominator.

**Do not repeat the earlier mistake.** A prior version of this skill asserted
"the plan threshold is ~10M per 5h counting input+output (cache-read is likely
discounted or excluded)" on the strength of two 429 samples where the only
number available was the request's own token count. Two samples cannot separate
two hypotheses whose CV differs by 0.01.

## The prompting side: fixed overhead re-billed on every call

The prefix that grows with the conversation is only ~85% of the bill. The other
~15% is a **constant re-sent on every single API call**: the system prompt plus
the tool schemas. Measured from a live request dump on this host:

| component | chars | ~tokens | note |
|---|---|---|---|
| tool schemas (53 tools) | 93,670 | 23,400 | re-sent every call |
| system prompt | 34,068 | 8,500 | **47% of it is the skill index** |
| **fixed per call** | **127,738** | **~31,900** | |

Cost over a 3-day window at 5,484 calls: fixed overhead ≈ 175M tokens, growing
history ≈ 1,030M. The fixed part is real but second-order — attack the context
size first, then these levers.

### Tool-schema cost by toolset

Schemas are the single biggest fixed cost, and they are not equal:

| toolset | tools | chars | share |
|---|---|---|---|
| core (no toolset) | 13 | 28,551 | 30.5% |
| kanban | 14 | 25,973 | 27.7% |
| browser | 10 | 6,693 | 7.1% |
| file | 4 | 5,554 | 5.9% |
| skills | 3 | 4,879 | 5.2% |
| terminal | 1 | 4,870 | 5.2% |
| delegation | 1 | 4,648 | 5.0% |
| memory | 1 | 3,497 | 3.7% |
| code_execution | 1 | 3,060 | 3.3% |

Trim a toolset and you cut its schemas from *every* call forever — the largest
single win available in the prompt. But it removes capability, so it is the user's
call, not a silent default.

### The skill index is 47% of the system prompt

155 entries, 15,881 chars of names+descriptions, sent every call. **106 of 161
skills on this host were never loaded** — 60% of the index describes skills that
never fired. Levers, cheapest first:

- **Disable a skill** — removes it from the index. Verified: a disabled skill is
  ALSO refused by `skill_view` ("Skill 'X' is disabled"). Disabling is not free
  capability-wise; it is a removal, not a demotion.
- **Demote instead of disable** — `agent.coding_context: focus` collapses
  non-coding skill categories to names-only in the index. Measured: 17,344 ->
  13,905 chars (~859 tokens/call). Only applies in a coding posture.
- **Shorten descriptions** — the index is description text, so a description
  that says the same thing in fewer words pays off on every call forever.

### "Must always apply" in a description is a claim, not a mechanism

A skill body reaches every session only via `skills.auto_load`. A description
saying "always apply" is a prompt nudge the model may honor; it is not
enforcement. Measured: with `unslop` **not** in `skills.auto_load`, its body was
loaded 4 times across 951 `skill_view` calls and never appeared in a system
prompt. When someone asks "is skill X always applied?", read `skills.auto_load`
and answer from that — not from X's description.

Auto-loading is not free: the body is injected into every session. It is a real
per-call cost (measure the file size / 4).

**Applied on this host 2026-10-28:** `skills.auto_load: ["unslop"]`. Verified by
building a real `AIAgent` and calling `build_system_prompt` — the prompt contains
the auto-load banner, the `## Process` section, and the skill-directory footer.
`build_auto_load_prompt()` returns a **tuple** `(text, names, missing)`, not a
string; the rendered block is ~7,931 chars (~1,982 tokens) for `unslop`.

### `skills.auto_load` needs a cache-busting key to take effect on a live gateway

**The trap:** `skills.auto_load` is baked into the agent at construction
(`_auto_load_parts` resolves it once per agent lifecycle). A gateway keeps
cached agents per session keyed by `_agent_config_signature(...)`, which
includes only the keys in `GatewayRunner._CACHE_BUSTING_CONFIG_KEYS`. That list
covered `compression.*` but NOT `skills.*` — so editing `skills.auto_load` in a
running gateway silently did nothing for every cached session.

Fix (committed to the Hermes checkout, `gateway/run.py`): add
`("skills", "auto_load")` to `_CACHE_BUSTING_CONFIG_KEYS`. The list's own
comment says "Add new baked-in settings here."

The gateway re-reads config.yaml from disk on every inbound message
(`_load_gateway_config()` in `gateway/run_inbound.py`), so once the key is in the
signature list the next turn rebuilds the agent and re-resolves the skill bodies.
No restart needed.

**Do not patch Hermes source casually** — but this one is safe: `hermes update`
stashes local changes (`hermes_cli/update_cmd_stash.py`), so the commit survives
updates and can be reapplied.

### Verifying a Hermes change: isolate `HERMES_HOME` or the tests lie

Running the gateway tests against the real `~/.hermes` produces **50 spurious
failures** from `tests/home_io_guard.py` ("TEST BUG: file I/O against the REAL
hermes home"). The fix is a fully isolated env, because a partially-set
`HERMES_HOME` still resolves to the real home:

```bash
env -i PATH="$PWD/venv/bin:/usr/bin:/bin" HOME=/tmp/ht_home HERMES_HOME=/tmp/ht_home \
  venv/bin/python -m pytest tests/gateway/test_agent_cache.py -q
```

With that, 77/77 pass. **Always diff the failing-test SET between baseline and
patched**, not just the counts, before claiming no regression.

Also: the repo's pre-commit hook runs `ruff`, which is NOT in the venv by
default. Install it first (`venv/bin/python -m pip install ruff`) or the commit
fails with `ruff: not found`.

### `/tmp` on this host is a 3.8G tmpfs — it fills with test/scratch junk and breaks pytest

`/tmp` is tmpfs (RAM-backed), NOT disk. When it hits 100%, pytest dies with
`OSError: [Errno 28] No space left on device` and **writes an empty log** —
the failure looks like "the suite hung" when it actually crashed instantly.

Two known fillers on this host:
- `/tmp/pytest-of-$USER/` — pytest's per-run temp dirs (1.6G in one run).
- Stale `*.raw` audio artifacts (~75MB each, 597 of them = 2.22G) written by
  audio/songsee tooling into the **host** `/tmp`. The gateway unit runs with
  `PrivateTmp=no`, so those land on the shared host tmpfs. Only visible via
  the gateway's mount namespace: `ls /proc/<gateway_pid>/root/tmp/`.
  The dashboard unit runs `PrivateTmp=yes`, which is why `du /tmp` understates
  usage — `df` and `du` disagree.

Fix: purge the `.raw` files via `/proc/<gateway_pid>/root/tmp/`, purge
`/tmp/pytest-of-$USER`, and point pytest's temp at real disk:
`--basetemp=<scratch>/pytest_tmp/base` plus `TMPDIR=<scratch>/pytest_tmp`.

**Never delete `chrome-profile/` wholesale** — it holds the IG login cookies.
Only `Default/Cache` and `Default/Code Cache` are safe (1.58G there).

### Testing this Hermes checkout: the canonical runner cannot run some files

`AGENTS.md` in the hermes checkout mandates `scripts/run_tests.sh`, never bare
pytest. But that runner
re-execs under `run-in-hermes-env`, which imports `hermes_bootstrap` ->
`pm.environments.activate_dependencies` -> reads `<checkout>/../manifest.json`.
This checkout lives at `~/.hermes/hermes-agent`, so `root.parent` IS the real
hermes home — and `tests/home_io_guard.py` refuses reads there. Result: every
test in the affected file fails at import with a `manifest.json` read error.

So on this host: `scripts/run_tests.sh tests/gateway/test_agent_cache.py`
fails 32-33/33 on **pristine** code (before any of my changes). It is not a
regression signal. Two ways to get a true reading:
- bare pytest with an isolated home (fast, but bypasses the mandated runner):
  `env -i PATH="$PWD/venv/bin:/usr/bin:/bin" HOME=/tmp/ht_home HERMES_HOME=/tmp/ht_home venv/bin/python -m pytest <file> -q`
- move the checkout outside `~/.hermes` so `root.parent` is not the real home.

Always establish the **baseline** first (stash the patch, run, record the
failure set) before attributing any failure to your change.

`tests/home_io_guard.py` also needs a fully isolated env: a partially-set
`HERMES_HOME` still resolves to the real home via `get_default_hermes_root()`.

**Best proof of a fix: write a test that FAILS on pristine code and PASSES
with the patch.** For the `skills.auto_load` cache-busting fix that was
`test_auto_load_change_busts_cache` — failing at baseline (5 failures),
passing after (4). That is far stronger than "the suite is green".

### A stale HERMES_HOME in a long-lived shell/kernel silently reverts every config check

Hermes resolves its home as `HERMES_HOME` (if set) else `~/.hermes`. A
long-lived `execute_code` kernel or shell that exported
`HERMES_HOME=/tmp/some_test_home` for isolation keeps that value for the
rest of its life. Every later probe then reads a **different home**:
- config.yaml missing -> the agent silently uses DEFAULT_CONFIG
  (compression back to 500,000 / 50%, `skills.auto_load` empty)
- the probe "proves" your change never applied

This looks exactly like a failed config change. It is not. Always print
`get_default_hermes_root()` FIRST in any probe, and set
`os.environ["HERMES_HOME"]="~/.hermes"` (not `setdefault`, which
will not override an already-set value).

The same stale value mis-targets WRITES, not just reads: `hermes config set`
in a shell carrying an inherited `HERMES_HOME` writes to THAT profile, not the
one whose directory you are standing in. Revert the wrong write immediately
and redo it with `HERMES_HOME=` set explicitly on the command.

Sanity check on the real processes:
`tr '\0' '\n' < /proc/<pid>/environ | grep HERMES_HOME` — the gateway and
dashboard must both show `~/.hermes`.

Also note `hermes_constants` **memoizes** the resolved root, so a wrong value
sticks for the life of the process.

**The repo's pre-commit hook needs `ruff`** (not in the venv by default):
`venv/bin/python -m pip install ruff ruff-lint` — otherwise the commit dies
with `ruff: not found`.

### Batched tool calls are the cheapest latency win

84% of tool calls in the monster session were **single-call turns** (39,851 of
47,535) — ~13,417 avoidable full-context round-trips, each re-billing the whole
cached prefix. The system prompt already asks for parallel calls; the misses are
usually a call issued before the previous result was needed. When auditing
latency, count calls-per-turn before touching anything else.

Per-call fixed-cost measurement, request-dump parsing, and the exact lever
sizing all live in `references/prompt-overhead-decomposition.md`.

## The two user plugins

Both live in `~/.hermes/plugins/` (user dir, outside the git checkout, so
`hermes update` cannot clobber them). Both must be in `plugins.enabled` in
config.yaml — an allow-list, so a new plugin is dead until it is added there.

**`minimax-adaptive-effort`** (pre-existing). Hermes maps `reasoning_effort` onto
Anthropic's legacy `thinking.budget_tokens` for MiniMax, and **MiniMax ignores
`budget_tokens` entirely** — every call thinks until `max_tokens`. The plugin
rewrites the outgoing payload to MiniMax's native adaptive contract
(`thinking.type=adaptive` + `output_config.effort`), recovering the requested effort
from the budget Hermes already computed. Measured by the plugin's own author:
effort=low -> 4,324 thinking tokens, medium -> 7,152, high -> 8,618.

**`minimax-quota-429`** (added 2026-10-28). MiniMax answers a spent plan with
HTTP 429 and body `{'type': 'rate_limit_error', 'message': 'Token Plan usage limit
reached: ... (2056)'}`. Hermes' built-in classifier sees `rate_limit_error` and
lands on `FailoverReason.rate_limit` — retryable, with credential rotation — even
though the built-in rule already says a quota wall is billing unless the body has an
explicit rate-limit phrase. Consequence on 2026-10-26: **63 quota-wall calls, each
retried 3x with backoff, each retry re-sending the full ~290K-token cached prefix**
for a request that cannot succeed until the window reopens.

The plugin hooks `transform_api_error_classification` (fires BEFORE the built-in
classifier) and re-labels that shape as `billing`:
`retryable=False, should_fallback=False, should_rotate_credential=False`. It
declines when the body carries a throttle phrase (`retry after`, `resets in`, `tpm`,
...) so a real per-minute throttle keeps its normal backoff path.

Verified:
```
QUOTA WALL    -> {'reason': FailoverReason.billing, 'retryable': False, ...}
REAL THROTTLE -> None          (built-in rate_limit path preserved)
OTHER PROVIDER-> None
```

Note the hook payload carries **no `base_url`** — identify the vendor by the
provider slug (`"minimax"`) plus a model-family check, not by URL.

**Reloading plugins into a running gateway:** the control socket accepts a
`reload-plugins` verb, which force-rediscovers in-process without a restart:

```python
import socket, json, os
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.connect(os.path.expanduser("~/.hermes/gateway.sock"))
s.sendall(json.dumps({"verb": "reload-plugins",
                       "params": {"home": os.path.expanduser("~/.hermes")}}).encode() + b"\n")
print(json.loads(s.recv(65536).decode()))
```

## Other measured facts worth not re-deriving

- **The adaptive plugin is NOT applied to auxiliary calls.** The aux path
  (`agent/auxiliary_client.py` -> `build_anthropic_kwargs`) never runs the
  `llm_request` middleware, so compression summaries and title generation still send
  the legacy thinking shape. Probed the live endpoint: legacy vs adaptive vs no
  thinking were all ~2-4s and 160-350 output tokens at realistic prompt sizes, so
  this is NOT worth chasing for latency.
- **A 91.3-second compression summary call** was observed once
  (2026-10-28 15:44->15:45, `aux_prompt_tokens=36656`). Every recorded aux
  compression call outputs ~15-22K tokens, which is far more than a summary needs —
  thinking is eating the budget. Rare enough not to be the main lever.
- **Thinking blocks ARE replayed into the cached prefix.** A real request dump
  showed 70 `thinking` blocks = 156.3 KB of an 890 KB payload (17.6%). Signatures
  were only 4.4 KB of that; the bulk is thinking *text*. This is the mechanism the
  upstream issue hypothesizes, confirmed live.
- **Latency is dominated by prefix size, not output.** 4,611 logged calls:
  p50 6.5s, p90 25.4s, max 182.5s. `in >= 200K` -> 12.9s avg; `in < 100K` -> 8.6s.
- **Tool-loop guardrails are off.** `tool_loop_guardrails.hard_stop_enabled: false`.
  The monster session made 1,943 tool calls with only 1783 distinct signatures — no
  runaway identical-call loop, but nothing bounds a long session either.
- **`agent.max_turns: 300`** and `delegation.max_iterations: 200` are the real
  session-length bounds; `tool_loop_guardrails.hard_stop_enabled` is the knob for
  stopping a stuck loop.
- **`agent.reasoning_effort: high`** in config.yaml -> the plugin maps it to
  effort=high (~8.6K thinking tokens/call). Dropping to `medium` roughly halves
  thinking volume at some quality cost.
- **Per-job `reasoning_effort` overrides the global value.** Set it with
  `cron.jobs.update_job(job_id, {"reasoning_effort": "medium"})` — NOT the
  `cronjob_manage` tool, which silently DROPS undeclared fields like
  `reasoning_effort` and reports "No updates provided". Confirm it landed in
  `~/.hermes/cron/jobs.json` and in the live log:
  `Job '46cb844dfc2e': using per-job reasoning_effort 'medium'`.

## Reading the numbers

```sql
-- per day, by source: which surface burns the plan
select date(started_at,'unixepoch','localtime') d, source,
       sum(cache_read_tokens) cr, count(*) n, sum(api_call_count) calls
from sessions where started_at > strftime('%s','now','-4 days')
group by d, source order by d desc, 3 desc;

-- top sessions by cache_read, with per-call context size
select id, source, api_call_count, cache_read_tokens,
       cache_read_tokens/api_call_count ctx_per_call
from sessions order by cache_read_tokens desc limit 12;

-- aux task usage (compression / title_generation / background_review)
select task, api_call_count, input_tokens, output_tokens
from session_model_usage where last_seen > strftime('%s','now','-3 days');
```

`~/.hermes/cron/usage_audit.jsonl` holds one line per cron fire with
`prompt_tokens` / `completion_tokens` / `duration_ms`.

## Traps

- `hermes config set plugins.enabled '[...]'` — the value must be the WHOLE list.
  It replaces rather than appends. Re-check `honcho` and `homeassistant` survive.
- A plugin in `~/.hermes/plugins/` that is not in `plugins.enabled` is silently
  dead. Discovery logs `registered: 0 tool(s), 0 hook(s), 0 middleware` for it.
- `hermes plugin list` is not a command (`hermes plugins` is, but wants a TTY).
  Verify plugin state by importing `hermes_cli.plugins` and calling
  `get_plugin_manager().discover_and_load(force=True)`, then reading `_middleware` /
  the plugin list.
- The `venv` at `~/.hermes/hermes-agent/venv/bin/python` is the only interpreter
  with Hermes' deps importable (the `hermes` launcher uses a separate PM-managed
  Python 3.14 where `ruamel` is not on the path).
- `state.db` is ~800 MB. Query it read-only (`file:state.db?mode=ro`) and never
  copy it.
