# Scheduler File Layout and Schema

All paths below are absolute on a default Hermes install.

## File map

| Path | Role | Format |
|------|------|--------|
| `~/.hermes/cron/jobs.json` | Job definitions (the source of truth) | JSON: `{"jobs": [...], "updated_at": "..."}` |
| `~/.hermes/cron/executions.db` | Run history (per-job attempts) | SQLite: single `executions` table |
| `~/.hermes/cron/.jobs.lock` | Mutation lock during job edits | empty file, fcntl-flavored |
| `~/.hermes/cron/.tick.lock` | Tick lock (one scheduler at a time) | empty file |
| `~/.hermes/cron/output/<job_id>/<UTC>_<HH-MM-SS>.md` | Per-run markdown transcript | markdown |
| `~/.hermes/cron/ticker_heartbeat` | Last-tick mtime marker | timestamp text |
| `~/.hermes/cron/ticker_last_success` | Last-successful-tick mtime marker | timestamp text |
| `~/.hermes/logs/agent.log` | Full agent stdout/stderr (incl. tracebacks) | line-delimited JSON-ish logs |
| `~/.hermes/scripts/<script_name>.sh` | Where cron jobs actually find their scripts | bash |

## `jobs.json` schema

The top-level structure is `{"jobs": [...], "updated_at": "<iso8601>"}`.
Each entry in `jobs` is a job dict. Known keys (observed in production,
not guaranteed complete):

```json
{
  "id": "46cb844dfc2e",                // short hash, also the schedule name
  "name": "trading-heartbeat",          // human label
  "schedule": "0 * * * *",              // 5-field cron, local TZ
  "prompt": "...",                      // for agent-mode jobs
  "script": "trading_heartbeat_agent.sh",
  "workdir": "~/repos/trading-service",
  "deliver": "discord:1532820507722911804",
  "no_agent": false,
  "repeat": "forever",
  "enabled": true,
  "state": "scheduled",
  "next_run_at": "2026-08-03T18:00:00+02:00",
  "last_run_at": "2026-08-03T17:55:00.276824+02:00",
  "last_status": "ok",
  "last_delivery_error": null,
  "enabled_toolsets": null,             // ← see footgun; default null
  "skills": [],                          // attached skills (loaded before prompt)
  "context_from": [],                    // chained job IDs
  "source": "builtin",                   // "builtin" = cron, "direct" = manual run
  "paused_at": null,
  "paused_reason": null
}
```

For a `no_agent=true` script-only job, `prompt` is usually absent or
empty; `script` is required; `no_agent=true`.

## `executions.db` schema

Single table. Inspect with the standard library:

```python
import sqlite3
con = sqlite3.connect("~/.hermes/cron/executions.db")
con.row_factory = sqlite3.Row
for row in con.execute("SELECT id, status, error, started_at, finished_at "
                       "FROM executions WHERE job_id = ? "
                       "ORDER BY started_at DESC LIMIT 10", ("46cb844dfc2e",)):
    print(dict(row))
```

Columns:
- `id` — execution attempt ID (short hash)
- `progress_at` — heartbeat the worker updates while it works. Fresh =
  alive; stale while `status='running'` = the worker died without
  finishing the row. Also present: `handoff_pending`,
  `handoff_started_at`, `delivery_outcome`, `scheduled_instant`.
- `job_id` — FK to jobs.json `id`
- `source` — `"builtin"` (cron-fired) or `"direct"` (manual via `cronjob action=run`)
- `process_id` — internal
- `pid` — process ID of the worker
- `process_started_at` — epoch seconds
- `status` — `"completed"` / `"failed"` / `"interrupted"`
- `claimed_at` — when the scheduler picked up the job
- `started_at` / `finished_at` — ISO 8601
- `error` — bare exception text, NOT a traceback (the full traceback is in `agent.log`)

## `output/<job_id>/` markdown files

The cron system writes one `.md` per run with this structure:

```markdown
# Cron Job: <name>

**Job ID:** <id>
**Run Time:** <local-time>

## Prompt
[The cron prompt verbatim]

## Script Output
[Whatever the `script` printed, wrapped in a code fence]

## <Agent's response OR the failure block>
[If completed: the agent's final message]
[If failed:
## Error
\`\`\`
<bare exception text>
\`\`\`
]
```

For a `no_agent=true` job, the "## Script Output" block IS the
deliverable — no agent response section, no prompt section. The whole
file is just the script's stdout.

## `agent.log` traceback hunting

The full Python traceback for a cron failure is in `agent.log`. The
runs DB only stores the exception text, not the chain. Pattern:

```bash
# Find the most recent ERROR for a job
grep -A 30 "ERROR.*cron.*<job_name>" ~/.hermes/logs/agent.log | tail -40

# Or by execution ID if you have it
grep -A 30 "ERROR.*<execution_id>" ~/.hermes/logs/agent.log | tail -40
```

The line above the `TypeError: ...` will show the file:line, e.g.
`File ".../cron/scheduler.py", line 236, in _merge_mcp_into_per_job_toolsets`.

## Other files that answer "what is the job doing right now"

| Path | Role |
|------|------|
| `~/.hermes/state.db` | SQLite. Table `messages` holds every session's conversation: `session_id`, `role`, `tool_name`, `timestamp` (epoch seconds), `content`, `tool_calls`. The live agent session's rows narrate the current phase. |
| `~/.hermes/logs/process-results/proc_*.json` | One file per background terminal the agent launched. Carries `owner_task_id` (`cron:<job_id>:<execution_id>`), `parent_session_id` (the agent session id), `command`, `output`, `exit_code`. This is where a gate run's real output lives — read it instead of re-running the gate. |
| `~/.hermes/cache/delegation/live/<deleg_id>/manifest.json` | Per-child delegation record: `started`, `completed`, per-task `status` / `exit_reason`. |
| `~/.hermes/state/<domain>/*.json` | Job-specific in-flight markers a dispatch-style job writes itself (task, branch, SHA, `phase`). Not part of the cron system, but the fastest "where is it at" answer when it exists. |

## `ticker_*` files

These are mtime markers used by the cron scheduler to detect
heartbeat / liveness. Don't read them for diagnostic data — `hermes
cron runs` and `~/.hermes/cron/executions.db` are the right sources.

## Common `jobs.json` smells

- `enabled_toolsets: [{"enabled_toolsets": ""}]` — bug, see SKILL.md footgun
- `script: null` for a `no_agent=true` job — job will fail every run
- `schedule: "every 2h"` — invalid; use cron expression `0 */2 * * *`
- `workdir: "/path/that/doesnt/exist"` — fails the per-job file injection
  but the cron still runs; the agent just gets no AGENTS.md
- `deliver: "discord:invalid_id"` — fails delivery after the agent
  succeeds; job still marked `completed` but with
  `last_delivery_error` set
