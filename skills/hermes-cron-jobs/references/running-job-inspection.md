# Inspecting a job that is RUNNING right now

For "where is it at and how long will it take to finish" on a cron job that
is still executing. Every step here is read-only. The goal is to answer
two questions from evidence: **which step is it on** and **what is left**.

The chain is: `jobs.json` (the contract) → `executions.db` (the run) →
the owning process → the agent session's own messages (the live reasoning).

## 1. Read the job's contract first

The prompt in `jobs.json` IS the spec — it usually has numbered steps
("## 3. Baseline gate", "## 10. Close out"). You cannot say "where it's
at" without knowing the step list, and the step list is also the ETA
denominator (how many steps remain, weighted by how expensive each is).

```bash
python3 -c "
import json
d=json.load(open('~/.hermes/cron/jobs.json'))
for j in d['jobs']:
    if j['id']=='<job_id>':
        print(j.get('prompt',''))
"
```

Also read the job's own guard/state files if it has any. A dispatcher-style
job usually keeps an in-flight marker outside `~/.hermes/cron/`, e.g.
`~/.hermes/state/<domain>/dispatch_in_progress.json` — it carries the task,
branch, SHA, start time and a `phase` field. That `phase` is the single
fastest answer to "where is it at".

## 2. Find the live execution

```python
import sqlite3
con=sqlite3.connect('file:~/.hermes/cron/executions.db?mode=ro',uri=True)
for r in con.execute("""SELECT id,source,pid,status,started_at,finished_at,
                               error,progress_at
                        FROM executions
                        WHERE job_id=? AND status='running'
                        ORDER BY started_at DESC""",('<job_id>',)):
    print(r)
```

- `status='running'` with `finished_at IS NULL` = still in flight.
- `progress_at` is a **heartbeat** that the worker updates as it works.
  If `progress_at` is within a minute or two of now, the job is ALIVE.
  If it is stale by many minutes while `status` still says `running`, the
  worker died without finishing the row — that is a crashed run, not a
  slow one.
- `pid` is the scheduler/worker PID, not the agent's — don't expect the
  agent's own command line there.

## 3. Map the execution to its processes

`~/.hermes/logs/process-results/proc_*.json` records every background
terminal the agent launched, with the owner tagged:

```bash
python3 -c "
import json,glob
for f in glob.glob('~/.hermes/logs/process-results/proc_*.json'):
    d=json.load(open(f))
    if 'cron:<job_id>' in (d.get('owner_task_id') or ''):
        print(d['id'], d.get('started_at'), d.get('exit_code'))
        print(' CMD:', (d.get('command') or '')[:300])
        print(' OUT:', (d.get('output') or '')[:300])
"
```

`owner_task_id` is `cron:<job_id>:<execution_id>` and `parent_session_id`
is the **agent session id** for the run. That session id is the key to
step 4. These files are also where a `mix`/`pytest`-style gate run's real
output lives (`exit_code`, `Finished in ...`, `N tests, 0 failures`) — a
much cheaper read than re-running the gate yourself.

Sort by mtime, not by the embedded `started_at` alone; the newest proc
result is what the job did most recently.

## 4. Read the agent's live reasoning

The session id from step 3 opens the session's own message log in
`~/.hermes/state.db` (table `messages`):

```python
import sqlite3
con=sqlite3.connect('file:~/.hermes/state.db?mode=ro',uri=True)
rows=list(con.execute(
  "SELECT id,role,tool_name,timestamp,content,tool_calls FROM messages "
  "WHERE session_id=? ORDER BY id DESC LIMIT 14",('<session_id>',)))
for r in rows:
    print('===',r[0],r[1],r[2],r[3]); print(str(r[4])[:800])
```

Columns that matter: `role` (`assistant` / `tool` / `user`), `tool_name`,
`timestamp` (epoch seconds), `content` (tool result or assistant text),
`tool_calls` (the assistant's tool-call arguments as JSON).

Read the **assistant** rows: they are a running narration of intent
("about to write the findings into the FW entry", "re-verifying each
finding at the current tip"). Read the **tool** rows: they show what has
actually been done. The newest assistant row plus the newest tool row
gives you the phase and the next action.

`messages` also has no `created_at` — the timestamp column is `timestamp`
and it is epoch seconds, so format it with
`time.strftime('%H:%M:%S', time.localtime(ts))`.

## 5. Cross-check with the agent log

`~/.hermes/logs/agent.log` carries per-call lines tagged with the
session id:

```bash
grep '<session_id>' ~/.hermes/logs/agent.log | grep -E 'API call|tool ' | tail -20
```

`API call #N: model=... in=... out=... latency=...` gives you the current
call number and the per-call latency. Latency is the ETA currency: a
run whose API calls take 120–200s and that still has several tool calls
left is a slow run, not a stuck one. `tool <name> completed` lines show
which tools fired and how long each took.

## 6. Delegated children

If the job dispatched subagents, each child's live transcript and
manifest is under `~/.hermes/cache/delegation/live/<deleg_id>/`:

```bash
python3 -c "
import json,glob
for f in sorted(glob.glob('~/.hermes/cache/delegation/live/*/manifest.json')):
    d=json.load(open(f))
    print(d.get('delegation_id'), d.get('started'), d.get('completed'),
          [(t.get('status'),t.get('exit_reason')) for t in d.get('tasks',[])])
"
```

`completed` + `('completed','completed')` = the child finished cleanly.
`('failed','error')` = it errored (a provider 429 shows up here).
`('interrupted','interrupted')` = it was killed. The manifest's
`started`/`completed` timestamps give you the child's wall time, which
is the best single input to the parent's remaining-work estimate.

The parent's own verdict files, if the job writes them, are usually in
`~/.hermes/cache/scratch/*.json` (`*verdict*.json`) — read them for the
review outcome rather than re-deriving it.

## 7. Derive the ETA — and say it as a range

There is no computed ETA. Build it from the contract plus the observed
state:

- How many contract steps remain, and which of them are expensive
  (a full test gate, a review subagent, a merge) vs cheap (a doc write).
- The observed per-call latency from step 5.
- Whether the job is blocked on a human decision (that makes the ETA
  unbounded — say so instead of guessing).

Give a range with the assumption stated ("20–45 min at its current pace,
its API calls are 120–200s each and it still has the write + spine +
delivery left"). A single number with no basis is a guess dressed as a
measurement.

## 8. Check the job is still obeying its own contract

Before reporting "on track", read the contract's stop rules and check
the evidence against them. A dispatch-style job's contract changes over
time (a workflow may say "escalate at the round cap" instead of "park on
first FAIL", or the reverse) — so quote the rule from the CURRENT prompt
in `jobs.json`, never from memory or from an older session's notes. If the
evidence shows the job doing the forbidden thing (editing the productive
path where the contract says docs only, merging where it says park, or
looping past the cap where it says escalate), that is the single most
useful thing to report — and often the thing the user actually wanted to
know.

State paths in the contract are profile-scoped: a named-profile job reads
its own `~/.hermes/profiles/<name>/cron/jobs.json` and
`~/.hermes/profiles/<name>/state.db`, not the default profile's files the
same prompt text may still mention.

## Reporting shape

```
job name / id | fired at HH:MM | alive (progress_at HH:MM) or stale
phase: <which contract step> — <what it is doing right now>
branch / SHA / park state
what's left: <remaining steps>
ETA: <range> + assumption
one flag if it is deviating from its contract
```

Do not re-run the job's gate to "confirm" — you are inspecting, not
verifying. The proc-result files already hold the gate output.
