---
name: hermes-cron-jobs
description: Create, debug, and tune Hermes scheduled jobs.
version: 0.1.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [Cron, Scheduler, Hermes, Operations, Debugging]
    category: devops
    related_skills: [hermes-agent]
---

# Hermes Cron Jobs

Manage and debug scheduled jobs on a Hermes host. A "cron job" here
means a row in `~/.hermes/cron/jobs.json` plus its execution history in
`~/.hermes/cron/executions.db`. The `cronjob` tool (a core model tool)
and the `hermes cron` CLI both read/write this same store.

## When to use

- User asks to schedule a recurring task (heartbeats, daily briefs, hourly
  watchdogs, weekday-only scans).
- A previously-working cron is failing — need a debugging recipe.
- Need to backfill a missed run or trigger an ad-hoc run.
- Need to pause / resume / remove / edit a job without re-creating it.
- Need to wire a `no_agent` script-only tick that bypasses the LLM.

## Two modes: agent-driven vs script-only

Hermes crons run in one of two modes. Pick deliberately.

**Agent mode (default)** — `cronjob` with a `prompt` and optionally a
`script`. The script runs first, its stdout is fed as context to the LLM,
the LLM reasons, and the LLM's final response is delivered to `deliver`
(Discord / Telegram / etc.). Use for decision loops where judgment is
needed: a heartbeat that decides whether to trade, a daily news briefing
where the LLM picks interesting items.

**Script-only (no_agent)** — `cronjob` with `no_agent=true` and a
`script`. The script runs, its stdout is delivered verbatim. No LLM is
invoked. Use for pure data display or deterministic jobs: status prints,
post-mortem P&L dumps, scan results. The cost is zero — no LLM tokens.

The daily morning brief / post-mortem / weekly review are `no_agent`
because they're markdown dumps. The hourly trading heartbeat is agent
mode because it reasons about whether to place an order. Don't conflate
them; the no_agent flag is what keeps the data-side jobs from burning
tokens.

## Which LLM does a job actually use?

Answering "what model is this job on?" needs three sources, in this
order — `jobs.json` alone cannot answer it.

1. **Explicit pin.** `model` / `provider` in the job dict, when
   non-null, is the model for that job.
2. **Inherited default.** `model: null` / `provider: null` means the job
   takes the global default from `~/.hermes/config.yaml`:
   `model.default` + `model.provider` (+ `model.base_url`).
3. **Ground truth for what actually ran** — `~/.hermes/logs/agent.log`,
   filtered to the cron session:

   ```bash
   grep 'cron_<job_id>_<YYYYMMDD>_<HHMMSS>' ~/.hermes/logs/agent.log \
     | grep 'API call' | tail -3
   ```

   The line reads
   `agent.conversation_loop: API call #43: model=<model> provider=<provider> in=… out=… latency=…`.
   The cron session id is `cron_<job_id>_<timestamp>`; find it from the
   log itself or from the request dump at
   `~/.hermes/sessions/request_dump_cron_<job_id>_*.json`, whose request
   body carries the resolved `"model"`.

**Do not quote `model_snapshot` / `provider_snapshot`.** Those fields
record the model at job-creation time and are never refreshed when the
global default changes or a pin is added. They read as authoritative
because they look like the answer — and they are wrong for any job
created before the last default change.

Reasoning effort is a separate knob: the job's own `reasoning_effort`
field, further rewritten at request time by provider plugins (e.g. a
MiniMax adaptive-effort plugin converting a token budget into a native
effort level). A plugin can change the request shape without changing
the model.

## Creating a job — the `cronjob` tool

The `cronjob` tool is a core model tool. Fields:

| Field            | Required?       | Notes                                                  |
|------------------|-----------------|--------------------------------------------------------|
| `action`         | yes             | `create` / `list` / `update` / `pause` / `resume` / `remove` / `run` |
| `name`           | for create      | Human-friendly label; shown in `hermes cron list`      |
| `schedule`       | for create      | Cron expression: `0 15 * * 1-5` (CEST, local TZ)       |
| `prompt`         | for create (agent mode) | Self-contained task — the cron session has no current-chat context. Include all rules inline. |
| `script`         | for create (script-only) OR agent context-gathering | Path relative to `<HERMES_HOME>/scripts/` — the ACTIVE profile's own scripts dir. For the default profile that is `~/.hermes/scripts/`; for a named profile it is `~/.hermes/profiles/<name>/scripts/` (the dir may not exist yet — create it, put the script there, `chmod +x`). `no_agent` jobs deliver the script's stdout; agent-mode scripts feed stdout as context. |
| `workdir`        | optional        | Absolute path. Injects `AGENTS.md` / `CLAUDE.md` / `.cursorrules` from that dir as project context. The hourly heartbeat sets this so the agent gets the trading-service runtime rules. |
| `no_agent`       | for create      | `true` for script-only; omit for agent mode. |
| `deliver`        | for create      | `origin` / `local` / `all` / `platform:chat_id[:thread_id]`. Use `discord:1532820507722911804` for the trading channel. |
| `enabled_toolsets` | optional, RARELY correct | A list of native toolset names. **Don't pass this unless you have an exact list of allowed toolsets for the job.** Passing it wrong crashes the scheduler (see pitfalls). |
| `skills`         | optional        | Skill names to load before the prompt runs. Use when the cron needs specific knowledge. |
| `context_from`   | optional        | List of job_ids whose last output gets injected as context. Use to chain jobs. |

Cron expression: standard 5-field cron. **All times are in the host's
local timezone** (typically CEST/CET in the German box). Day-of-week 1-5
= Mon-Fri, 0 = Sun. `*/N` for every-N-hours, `0,15,30,45` for quarter-hours.

## Creating a job — prefer the `hermes cron create` CLI over the model tool

The `hermes cron create` CLI writes every field it accepts into
`jobs.json`. The model-facing `cronjob` / `cronjob_manage` tools **drop
undeclared fields** — pass `reasoning_effort` or `enabled_toolsets`
through them and the value silently never lands, which is a class of
"the setting is not taking effect" bug that looks like a scheduler
problem and is not one. Use the CLI for creation and for any field the
tool path is lossy on.

**A cron prompt must be fully self-contained.** The cron session has no
current-chat context and no access to the plan file or the session that
authored it. Every rule, path, threshold and report format the job needs
goes in the prompt text itself. A prompt that says "follow the plan" or
"as described above" is broken — the job has no "above".

Full flag list, the file+subprocess recipe for long prompts, the
jobs.json round-trip check, guard scripts for shared repos, and the
child-ceiling rule are in
[`references/cron-create-cli.md`](references/cron-create-cli.md).

## The `enabled_toolsets` footgun (READ THIS)

`scheduler.py:236` calls `_resolve_cron_enabled_toolsets` which calls
`_merge_mcp_into_per_job_toolsets` which does `set(result) & enabled_mcp`
on `result = list(per_job)`. If any element of `per_job` is a **dict**
(even one), `set(result)` raises `TypeError: unhashable type: 'dict'`
and the cron crashes every run before the agent even starts. The error
is bare — no traceback in `hermes cron runs`, only the message.

**How the dict gets there**: calling `cronjob update` (or `create`) with
`enabled_toolsets=[]` or `enabled_toolsets=[""]` causes the tool to
store a malformed list. The round-tripped value in `jobs.json` is
`[{"enabled_toolsets": ""}]` — a list with a single dict.

**Reproduction (proven 2026-08-03 17:00 CEST)**:
```json
{"id": "46cb844dfc2e", "name": "trading-heartbeat",
 "enabled_toolsets": [{"enabled_toolsets": ""}],
 ...}
```
Next run: `TypeError: unhashable type: 'dict'` at
`scheduler.py:236 → set(result) & enabled_mcp`.

**Fix**: re-run `cronjob update` WITHOUT `enabled_toolsets` (or pass
`null` / empty string for that field). Verified result:
`enabled_toolsets: None` in jobs.json → scheduler falls through to the
default per-platform toolset resolution. Manual run via
`cronjob action=run` confirms the fix.

**Rule going forward**: never set `enabled_toolsets` on a job unless you
have a deliberate, specific allowlist and you've verified the round-trip
in `jobs.json` afterward. Default behavior (None) gives the job every
tool the platform allows — usually what you want.

## Jobs in a named profile (profiles have separate cron stores)

Each Hermes profile owns its own cron store: `~/.hermes/profiles/<name>/cron/jobs.json`,
`executions.db`, `output/`, `usage_audit.jsonl`. `hermes cron ...` acts on the
`HERMES_HOME` in effect — a shell running inside profile `hermes2` edits hermes2's
store; to target another store explicitly run `hermes --profile <name> cron ...` or
set `HERMES_HOME` (`~/.hermes` for the default profile). The same job id
often exists in BOTH stores (a distribution install copies the default profile's
jobs into each profile), so confirm which store you just edited by reading that
profile's `jobs.json`, not the default one.

A distribution-installed job arrives paused with
`paused_reason: "Installed from a profile distribution; review it, then resume."`.
Review the prompt, then `hermes cron resume <id>` under the same `HERMES_HOME`.
Resuming re-arms `next_run_at` and leaves the default profile's copy untouched —
do not resume both stores for the same job or two schedulers race the same repo.

When a job is ported from the default profile to a named one, three things break:

- **Scripts are per-profile.** `script` resolves against `<HERMES_HOME>/scripts/`,
  and the profile dir usually has none: the run fails with "Script not found" and
  the default profile's copy is never consulted. Copy the script into
  `<profile>/scripts/` (`chmod +x`) before enabling the job.
- **Prompt paths are not profile-scoped.** `~/.hermes/skills/...`,
  `~/.hermes/state/...` and `~/.hermes/state.db` in a prompt point at the DEFAULT
  profile's files (the terminal's HOME is the real home), while the job itself runs
  from the profile's own cron/state/scripts. Rewrite every profile-local path in the
  prompt to an absolute path under `~/.hermes/profiles/<name>/...` — skills,
  triage script, subagent-prompt template, in-flight marker, state.db.
- **Housekeeping files must agree on one home.** An in-flight marker or watchdog
  dedupe file written under the default profile's state dir is invisible to the
  guard script the job runs if the guard reads `$HERMES_HOME/state/...`. Keep
  marker, guard and watchdog reading the SAME profile state dir.

Edit the prompt through `hermes cron edit <id> --prompt <text>` (argv list, with the
profile's `HERMES_HOME`); it preserves schedule, state and `next_run_at`. Re-read
`jobs.json` in that profile to confirm the new text landed and `enabled: true`.

## Debugging a failing cron — the 4-step recipe

When `hermes cron list` shows a job with `last_status: error` or a user
reports "the cron isn't running":

1. **Get the bare error**: `hermes cron runs <job_id> | head -5`. The
   `runs` view shows last status + the exception message (without
   traceback). The most common failures: `HTTP 429: Token Plan usage
   limit reached`, `Gateway shutdown killed the tool subprocess`,
   `TypeError: unhashable type: 'dict'` (the footgun above), or
   timeout from `HERMES_CRON_TIMEOUT` (default 600s inactivity).

2. **Get the full traceback**: `grep -A 20 'ERROR.*<job_name>' ~/.hermes/logs/agent.log | tail -40`. The actual file:line lives
   here. The `runs` view is just the exception text; `agent.log` is
   where the stack trace is. This is the difference between knowing
   "TypeError" and knowing "scheduler.py:236, set(result) & enabled_mcp".

3. **Inspect the job definition**: `python3 -c "import json; print(json.dumps(next(j for j in json.load(open('~/.hermes/cron/jobs.json'))['jobs'] if j['id']=='<job_id>'), indent=2))"`.
   Check `enabled_toolsets`, `script`, `workdir`, `no_agent`. Verify
   the `script` exists at `~/.hermes/scripts/<script_name>` (the cron
   system runs scripts from there, not from the repo — the repo's
   `scripts/` is the canonical source and that repo's own
   `scripts/sync_to_hermes.sh` copies to `~/.hermes/scripts/`).

4. **Read the actual stdout/response**: `ls -t ~/.hermes/cron/output/<job_id>/ | head -3` then `read_file` the latest `.md`. The
   cron system writes a complete markdown file per run with the prompt,
   script stdout, and agent response (or the error block for a
   failure). The failure block is at the end of the file under `## Error`.

5. **Trigger a manual run to verify the fix**:
   `cronjob action=run job_id=<job_id>`. This bypasses the schedule and
   runs immediately, so you can confirm `last_status: ok` without
   waiting for the next hour. **Do not forget to verify** — a fix that
   wasn't actually exercised is a fix you don't have.

## Debugging "agent ran but didn't log"

If the cron shows `completed: ok` but the audit/log file has no new
entry, the agent either responded with `[SILENT]` (suppresses delivery
and short-circuits) or the agent's `audit.append(...)` call failed in
its own sandbox. The cron output `.md` file shows what the agent
actually said — if it's empty under "## Heartbeat tick" or similar, the
agent went `[SILENT]`. If the agent's tool calls show an `execute_code`
error, the audit append crashed.

**The cron output `.md` is your ground truth**, not `last_status`. Read
it.

## Common patterns

**Heartbeat every hour, agent-driven, with project context**:
```python
cronjob(action="create",
    name="my-heartbeat",
    schedule="0 * * * *",
    prompt="...",  # self-contained
    script="my_heartbeat_agent.sh",  # copies to ~/.hermes/scripts/
    workdir="~/repos/my-service",  # injects AGENTS.md
    deliver="discord:CHANNEL_ID",
)
```

**Daily brief, script-only (no LLM)**:
```python
cronjob(action="create",
    name="my-morning-brief",
    schedule="30 15 * * 1-5",  # 09:30 ET, weekdays
    script="my_morning_brief.sh",
    no_agent=True,
    deliver="discord:CHANNEL_ID",
)
```

**Weekday-only focus scan, runs before the morning brief**:
- Schedule: `0 15 * * 1-5` (15 min before a 15:30 brief)
- `no_agent=True`
- `script=focus_scan.sh` that writes a JSON file the brief + heartbeat
  both read

**Chain jobs via `context_from`**:
- The morning brief can pass `--context_from=<focus_scan_id>` to inject
  the focus scan's last output. The cron system appends it to the
  prompt before delivery. Useful when one job's output is the input to
  another (heartbeat reads focus scan's selection, briefing cites the
  heartbeat's last decision).

## Inspecting a job that is running right now

When the user asks "where is it at / how long will it take", the job is
usually mid-flight and `hermes cron list` only shows the last *finished*
run. The live chain is: `jobs.json` (the contract, with its numbered
steps) → `executions.db` (the `status='running'` row) → the owning
process (`~/.hermes/logs/process-results/proc_*.json`, tagged
`owner_task_id = cron:<job_id>:<exec_id>`, carrying `parent_session_id`)
→ that session's own messages in `~/.hermes/state.db` (`messages` table).

Key facts:

- `executions.progress_at` is a **heartbeat** the worker updates as it
  works. Fresh `progress_at` = alive. Stale `progress_at` with
  `status='running'` = the worker died mid-run; that is a crashed run,
  not a slow one. Distinguishing the two is the whole question behind
  "is it stuck?".
- The assistant's `messages` rows narrate the intent ("about to write
  the findings into the FW entry"); the `tool` rows show what has
  actually happened. The newest pair gives you the phase.
- `API call #N ... latency=...` lines in `~/.hermes/logs/agent.log`
  give per-call latency, which is the currency of the ETA.
- Delegated children leave a manifest at
  `~/.hermes/cache/delegation/live/<deleg_id>/manifest.json` with
  `started`/`completed` and a per-task status
  (`completed` / `failed` / `interrupted`).
- The job's own prompt usually contains the STOP rules (escalate instead
  of looping, don't fix findings, park the branch). Check the evidence
  against them before calling the run "on track" — a job quietly
  violating its own contract is the most useful thing to report.

Give the ETA as a range with the assumption stated, and say "unbounded,
waiting on you" when it is waiting on a human decision. Full recipe:
[`references/running-job-inspection.md`](references/running-job-inspection.md).

## Removing / pausing jobs

- `pause` keeps the job definition, skips runs. Use for seasonal
  jobs (e.g. suspend the heartbeat during maintenance).
- `resume` re-enables. The next run is at the next scheduled tick, not
  the one that was missed.
- `remove` deletes the job entirely. The execution history in
  `executions.db` is kept (no cascade) — useful for post-mortems on
  jobs that no longer exist.
- If a job keeps failing and you can't fix it now, **pause, don't
  remove**. The bare error in `runs` view is a good breadcrumb.

## Backfilling a missed run

If the gateway was down at the scheduled tick (visible in `agent.log`
as `Gateway shutdown (final-cleanup) killed the job's tool subprocess
before the run finished`), the run is marked `error` and the job does
NOT auto-retry. To backfill: `cronjob action=run job_id=<job_id>`. The
`run` action bypasses the schedule; check `next_run_at` afterwards to
confirm the regular schedule is still healthy.

## Pitfalls

- **`model_snapshot` / `provider_snapshot` are creation-time snapshots,
  not current state.** They are never refreshed when the global default
  model changes or a per-job pin is added, so they silently disagree with
  what the job runs. Resolve the model from `model`/`provider` (or
  `config.yaml`) and confirm against the `API call` lines in
  `agent.log` — see "Which LLM does a job actually use?" above.
- **The `enabled_toolsets` footgun** (see section above). Most common
  cause of a cron that worked yesterday and fails today with a bare
  `TypeError: unhashable type: 'dict'`.
- **Cron expressions are in the host's local TZ**, not UTC. The German
  box is CEST (UTC+2 in summer, UTC+1 in winter). Schedule your
  09:30 ET brief as `30 15 * * *` (15:30 CEST = 09:30 ET). **Verify
  the next_run_at in `hermes cron list` after every edit** — confirm
  the timestamp matches the expected clock (host / UTC / ET). A
  wrong-timezone edit is silent: the cron fires, looks fine, but at
  the wrong wall-clock time. See `references/cron-tz-gotcha.md` for
  the 2026-08-09 incident: `0 9-22 * * 1-5` written in UTC fires
  03:00-16:00 ET and missed pre-market for an entire week's worth of
  session.
- **Scripts in the repo are NOT auto-synced to `<HERMES_HOME>/scripts/`**.
  The cron system runs from the active profile's scripts dir
  (`~/.hermes/scripts/` for the default profile;
  `~/.hermes/profiles/<name>/scripts/` for a named profile — which
  usually does not exist until you create it), and Hermes rejects
  symlinks that resolve outside that dir. Edit the script in the repo,
  then `bash ~/repos/<service>/scripts/sync_to_hermes.sh` (or copy by
  hand) into the dir of the profile that owns the job. Drift between
  repo and cron scripts is a real footgun.
- **Don't combine `[SILENT]` with content** in the agent's final
  response. The cron system will deliver `[SILENT]` as the entire
  message — anything after it gets cut. The cron prompt should make
  this rule explicit so the LLM doesn't try to "be helpful" with a
  one-line note after the sentinel.
- **The `1 job per hour` rule** is enforced by the user, not the
  scheduler. The trading-service has 5 jobs: focus-daily (15:00),
  heartbeat (any :00), morning-brief (15:30), post-mortem (22:30),
  weekly-review (Sun 23:59). All on different hours, satisfying the
  rule. If you add a new hourly cron, pick a different minute.
- **Timeouts are inactivity-based, not wall-clock**. Default 600s (10
  min) of NO activity = kill. Long-running jobs that call tools every
  few minutes are fine. A job that sits idle for 11 min mid-execution
  gets killed. Override with `HERMES_CRON_TIMEOUT=0` (unlimited) for
  known-long jobs.
- **`workdir` injection loads project context files**. If `workdir`
  points to a dir with an `AGENTS.md` that's stale or wrong, the agent
  will follow that file's rules, not the cron prompt's. Verify the
  `AGENTS.md` is current.
- **The `runs` view shows a bare error, not a traceback**. For the
  full stack trace, `grep` `~/.hermes/logs/agent.log`. The `runs` DB
  stores `error` as a TEXT column with just the exception text, not
  the full chain.
- **Rotating daily-content crons need a rotation ledger.** Nudge-style
  crons (daily study reminders, weekly cultural facts, "today's quote"
  bots) often include an explicit "rotate, don't repeat within a week"
  rule in the prompt. The agent has no memory of what it said yesterday,
  so before drafting today's content: `ls -t ~/.hermes/cron/output/<job_id>/`
  and read the last 5–7 `.md` files (skip ones with `## Error` and no
  `## Response`). Extract the three rotating slots (opener / fact /
  goal) from each, then pick a fresh one for each slot. The cron
  output `.md` files are the only reliable ledger — `last_run_at` tells
  you *when*, not *what*. Encode this in the cron prompt itself if
  you're authoring the job ("before drafting, read the last 5 outputs
  under `~/.hermes/cron/output/<job_id>/` and pick a fresh slot for
  opener / fact / goal"); the agent cannot infer it.
- **A prompt that names a tool the session does not have degrades into a tool-loop.** A cron
  prompt told the agent to use `browser_navigate` + `browser_console` for article text, but the
  profile disabled the `browser` toolset — so those tools did not exist in the session. The agent
  called `tool_search` to find them, got zero matches, and compensated by firing more and more
  `web_search` calls until the loop guardrail hard-stopped it at 12 searches. The delivered
  message was "I stopped retrying because I kept running web_search 12 times without making
  progress" — a status message delivered as the briefing, with `last_status: ok` because the run
  itself succeeded.
  **The tell is a `tool_search`/`tool_describe` call in the transcript asking for tools the prompt
  named.** Read the cron session's tool list from `state.db` (`sessions.tool_names`) and compare it
  against every tool the prompt names. A name in the prompt that is not in `tool_names` is a bug in
  the prompt, not a runtime failure.
  **Two rules that prevent it:** (1) every tool the prompt names must be in the session's
  `tool_names`; (2) when a toolset is unavailable, say so in the prompt and route the agent to a
  tool that exists instead of letting it improvise.
  Symptom in the output: `## Response` starts with the guardrail halt text, or the run used
  `max_web_searches` calls without extracting anything. Diagnose with the message trace:
  `SELECT role, tool_name, tool_calls FROM messages WHERE session_id LIKE 'local-%' ORDER BY id`
  around the run's timestamp in `state.db`.
- **A per-job `enabled_toolsets` list that names a disabled toolset is a silent no-op.**
  `agent.disabled_toolsets` in `config.yaml` layers on TOP of the per-job list
  (`_resolve_cron_disabled_toolsets`), so a job asking for `browser` under a profile that disables
  `browser` gets no browser tools and no warning. Fix both sides: drop the toolset from the job's
  `enabled_toolsets` AND remove the instructions from the prompt. `hermes cron edit` has no
  `--enabled-toolsets` flag — use the module API: `update_job('<id>', {'enabled_toolsets': ['web']})`,
  then verify the round-trip in `jobs.json` (the list must be plain strings, never `[{"..."}]`).
- **`web_extract` failing inside a cron is a silent failure, and the cause is BACKEND selection, not a missing capability.** When the extract capability points at a search-only vendor, every `web_extract` call returns `{"success": false, "error": "... is a search-only backend and cannot extract URL content"}`. It does NOT crash the run: the agent compensates with more `web_search` calls until it hits the per-turn cap of 50 and the job dies with a status message instead of a briefing. Symptom: cron `last_status: ok` but the delivered message is "I stopped retrying because I kept running web_search 50 times without making progress". Diagnose with `grep 'cron_<job_id>' ~/.hermes/logs/errors.log` and `hermes --profile <p> doctor` — the `web search (vendor)` / `web extract (vendor)` lines name the vendors actually in use.
  **Fix the backend first.** Point the capability at a vendor that can extract (`hermes --profile <p> config set web.extract_backend <vendor>`), and check the credential for the currently configured vendor: a key the vendor rejects makes it look selected while failing every call. Do NOT paper over it by rewriting the prompt to avoid `web_extract` — the browser workaround costs an extra round-trip per article and hides the real fault.
  **Then harden the prompt**: cap searches explicitly ("at most 10 web_search calls"), and add a rule that the agent always delivers something, never a status message.
  **Also check `enabled_toolsets`** — if it is `["web"]` the browser tools are NOT available in the cron session, so the browser workaround needs the toolset widened too (see next pitfall).
  **Fix stale prompts in the same pass.** A job whose prompt says "NEVER call `web_extract`, it is disabled on this host" keeps paying the workaround cost forever once the backend is repaired — the prompt and the backend have to be corrected together, and a job prompt that asserts a broken capability is itself a bug.
- **`enabled_toolsets` must include every toolset the prompt names.** A job restricted to `["web"]` has no `browser_*` tools, so a prompt that says "use browser_navigate" silently cannot. The `cronjob` tool's array arguments sometimes get mangled by the tool-call wrapper (`{'item': [...]}` instead of a list of strings) and fail schema validation — fall back to the cron module's own API via the venv python: `cd <workspace> && <venv>/bin/python3 -c "from cron.jobs import update_job; update_job('<id>', {'enabled_toolsets': ['web','browser']})"`. Verify the round-trip in `~/.hermes/cron/jobs.json` afterwards.
- **`script: None` after a no_agent update is harmless**. If a job was
  agent-mode and you re-update it to `no_agent=true` but forget to pass
  a script, the next run is `error: script not found` and the bare
  message is the only signal. Always pass both `no_agent` AND `script`
  together.
- **Agent-mode cron Python does NOT have the repo's `src/` package on
  `sys.path` by default.** If the agent's prompt tells it to do
  `from trading.risk import Order` (or any package-style import from
  the repo), the agent will hit `ModuleNotFoundError: No module named
  'trading'` on the very first Python invocation. There is no
  `setup.py` / `pip install -e .` step that wires it globally — the
  repo uses a flat `src/<package>/` layout that only the wrapper
  scripts (which explicitly `PYTHONPATH=src` or `cd` into the repo)
  know about. **Two fixes, pick one:**
  1. Tell the agent to always prepend `PYTHONPATH=src` to its
     python invocations in the cron prompt itself: e.g.
     `"PYTHONPATH=src python3 -c 'from trading.risk import Order'"`.
  2. Run `pip install -e .` in the cron wrapper script so the package
     is globally available; this costs ~1s of setup but eliminates
     the `ModuleNotFoundError` class of failures entirely.
  Without one of these, the agent spends the first turn of every cron
  rediscovering the path. The fix is the same in every cron session
  and should be encoded in  the prompt, not re-derived from scratch.
- **A cron tick that blocks on a child dies and takes the child with it.** In a cron session `delegate_task` does not return a handle and continue; it blocks until the child finishes. The tick's inactivity timeout (default 600s) then kills the run mid-wait, and the child goes with it. A supervisor job must therefore never dispatch long work. Put the rule in the prompt as an explicit prohibition, and give the tick a queue file it reads, does one bounded step from, and appends a log line to. Work too big for a tick gets recorded as `needs-long-session` for the interactive session to pick up, which is a reported outcome, not a failure.
- **A tick that finds something must write it down before it investigates further.** Ticks hit a tool-call cap like any other agent turn, and a cap hit mid-write loses the finding entirely: the tick reports it in its final message, the message goes to an inbox nobody reads at 03:30, and the next tick rediscovers the same thing. When a tick discovers a correction to the dispatcher's own instructions, a defect in a tool, or a fact that changes the queue, its next action is the write, not another probe. Budget for the write first and treat remaining investigation as optional.
- **A supervisor cron needs a liveness recipe, not a status check.** Whether work is happening is answered by the mtime of a live delegation's transcript against the clock, not by any status field. Give the prompt the exact commands (`stat -c '%y' ~/.hermes/profiles/hermes2/cache/delegation/live/<id>/task-0.log`, plus a read of the last lines of that same file) and the thresholds, so the tick judges rather than guesses. Without thresholds a tick either interferes with healthy work or ignores a wedged child.
- **A cron cannot run while the host sleeps, and a missed tick is skipped, not queued.** `catch_up` defaults to false for recurring jobs. Before promising unattended overnight coverage, check that the machine will stay awake (`systemctl is-active sleep.target suspend.target`), and say plainly when the coverage is best-effort rather than reliable.
- **An unattended run needs a queue file, not a long prompt.** The prompt states the hard rules and the liveness recipe; a separate file in a git repo holds the queue, the constraints, and an append-only log. Each tick reads both, does one bounded step, appends one factual line, and commits. This keeps the prompt stable while the queue moves, gives the human one file to read in the morning, and leaves an auditable trail when a tick is wrong. Worked shape: [`references/supervisor-queue-pattern.md`](references/supervisor-queue-pattern.md).
- **Cron sessions are one-shot and are charged against
  `delegation.oneshot_max_children`.** The default ceiling of 2 leaves zero
  slack. Size it for the WORST case path of the job's workflow: with the
  blackgem fix loop (binding F6: implementer + 2 round-1 reviewers + up to
  3 delta reviewers + 1 confirm = ~7) 12 leaves headroom. See
  `references/cron-create-cli.md`.
- **A scheduled agent job that touches a shared repo needs a no-op
  guard**, and the no-op must be a REPORTED outcome, not a silent skip —
  see `references/cron-create-cli.md`.

## Verification

After creating a job:

```bash
hermes cron list 2>&1 | grep -A 4 'Name:.*<your-job-name>'
```

Confirm `Schedule`, `Last run: ok`, `Next run:` is in the future, and
`Deliver:` is the right channel.

After fixing a failing job:

```bash
cronjob action=run job_id=<job_id>   # immediate run
hermes cron runs <job_id> | head -3  # confirm last_status: ok
```

After editing a script in the repo:

```bash
bash ~/repos/<service>/scripts/sync_to_hermes.sh   # or cp by hand
ls -la ~/.hermes/scripts/<script>                  # confirm mtime is fresh
```

## See also

- `paper-trading-heartbeat` — a domain-specific skill that uses cron
  jobs as its delivery mechanism. Good worked example of agent-mode
  crons with `workdir`, `prompt`, and `script`.
- `references/cron-create-cli.md` — creating jobs with the
  `hermes cron create` CLI (the field-complete path), long-prompt
  handling, the jobs.json round-trip check, guard scripts for jobs that
  touch a shared repo, the child ceiling a fanning-out job must clear,
  and stateful watchdog scripts.
- `references/scheduler-paths.md` — file locations and the
  `jobs.json` / `executions.db` schema. Covers the SQLite
  introspection recipe, the `output/` markdown file structure, and
  common `jobs.json` smells to spot before debugging.
- `references/cron-tz-gotcha.md` — the 2026-08-09 timezone bug
  (UTC cron expression interpreted as CEST, missed pre-market). The
  three-clock verification recipe, the symptom→diagnosis map, and the
  canonical cron expressions that have survived on the west-1 box.
