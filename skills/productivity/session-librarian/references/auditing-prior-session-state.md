# Auditing what a prior (or in-flight) session actually did

Use when the question is *"did you already implement X?"*, *"what happened in
the last session?"*, *"is the thing I asked for finished?"*. The answer is
never in the prior session's own summary — it is in the on-disk artifacts
that session was supposed to produce.

This is a READ-ONLY audit unless the user says otherwise. See the
check-only rule in `responding-to-the-user`.

## Where the state lives on this host

| Question | Source |
|---|---|
| What did the user ask, verbatim, and was it ever finished? | `~/.hermes/desktop/interrupted_turns.json` |
| What did the session actually say/do? | `~/.hermes/state.db` (tables `messages`, `sessions`) |
| Session index (keyed by `platform:chat:thread:...`) | `~/.hermes/sessions/sessions.json` |
| Is a dispatched subagent still running / did it finish? | `~/.hermes/cache/delegation/live/deleg_*/manifest.json` + `task-0.log` |
| Did a scheduled job get created? | `hermes cron list`, `~/.hermes/cron/jobs.json`, `~/.hermes/scripts/` |
| What did the repo actually change? | `git log`, `git status`, the repo's own spine/context files |
| Semantic recall of a past decision | `honcho_search` |

## Procedure

0. **Decide "stopped" vs "alive" vs "livelocked" before describing state.**
   A user asking *"why did it stop?"* has already made a claim. Verify it:
   `ended_at IS NULL` means the session is **still running**. See
   "Is it dead, alive, or livelocked?" below before calling anything
   stopped.

1. **Find the session.** `state.db` is the ground truth:

   ```sql
   SELECT session_id, role, tool_name, substr(content,1,300), timestamp
   FROM messages WHERE content LIKE '%needle%' ORDER BY timestamp DESC;
   ```

   `messages.timestamp` is a float epoch (`timestamp` — there is **no**
   `created_at` column). The `sessions` table keys on `id`, not
   `session_id`.

2. **Read the user's prompts for that session, oldest first.** That is the
   actual request list. The compaction handoffs inside are noise unless the
   latest user message is missing.

3. **Check `interrupted_turns.json` for the session id.** A prompt still
   sitting there was requested and **never finished** — the session was
   compacted/interrupted mid-flight. This is the single fastest way to
   answer "was it done?".

   ```bash
   python3 -c "import json;d=json.load(open('~/.hermes/desktop/interrupted_turns.json'));[print(k,v.get('started_at'),str(v.get('prompt'))[:200]) for k,v in d.items()]"
   ```

4. **Verify each requested artifact on disk, individually.** A plan file, a
   design note, or a chat message saying "here is the design" is NOT
   implementation. For a cron job: `hermes cron list | grep <name>` plus a
   script in `~/.hermes/scripts/`. For repo work: the commit on the branch,
   not the branch name.

5. **Check live delegations before describing the state.** A running
   subagent changes what "in flight" means:

   ```bash
   cat ~/.hermes/cache/delegation/live/deleg_*/manifest.json   # status per task
   stat -c '%y %n' ~/.hermes/cache/delegation/live/deleg_*/task-0.log  # is it still writing?
   ```

6. **Report per-item: done / partially done / not done / still running**,
   each with the artifact path that proves it. Then one line on what is
   still open.

## Is it dead, alive, or livelocked?

Three different states look identical from the outside ("no progress").
Separate them before reporting.

**Schema (both tables live in `~/.hermes/state.db`):**

- `messages`: `session_id`, `role` (`user`/`assistant`/`tool`), `tool_name`,
  `content`, `timestamp` (float epoch — there is **no** `created_at`),
  `tool_calls`, `finish_reason`.
- `sessions`: keyed on `id` (**not** `session_id`), plus `source`,
  `started_at`, `ended_at` (NULL = still open), `end_reason`,
  `message_count`, `title`, `last_activity_description`.

**Liveness** — a session with `ended_at IS NULL` and a `max(timestamp)`
within the last minute is running right now:

```sql
SELECT id, source, started_at, ended_at, end_reason, message_count, title
FROM sessions WHERE ended_at IS NULL ORDER BY started_at;

SELECT session_id, max(timestamp) FROM messages GROUP BY session_id;
```

**Livelock** — a session can be alive, burning tokens, and producing
nothing. The signature is: many tool calls, **zero writes**, and assistant
messages repeating one near-identical sentence.

```sql
-- write vs read activity (tool_name lives on the tool rows)
SELECT tool_name, count(*) FROM messages
WHERE session_id='<id>' AND role='tool' GROUP BY tool_name;

-- how many times the session crossed a compaction boundary
SELECT count(*) FROM messages
WHERE session_id='<id>' AND role='user' AND content LIKE '%CONTEXT COMPACTION%';

-- the repeated sentence: pull assistant rows and eyeball the phrases
SELECT id, timestamp, substr(content,1,140) FROM messages
WHERE session_id='<id>' AND role='assistant' AND length(content)>50
ORDER BY timestamp;
```

Read the assistant row list as a timeline. If the same claim recurs
("I have the mechanism nailed down, let me confirm the last facts…")
tens of times with a different fact confirmed each time, the session is
livelocked, not working.

**Why compaction causes it:** each compaction handoff drops the
accumulated findings, so the agent restarts the same investigation phase
from zero and re-derives what it already knew. One compaction = one lost
phase. Two compactions on one unchanged task = the loop is the mechanism,
not bad luck.

**The tell for the user:** a session can log hundreds of terminal calls and
zero `write_file`/`patch` calls. Read-heavy with no write is a stall, no
matter how many calls it made.

**Forensic note:** `honcho_search` is semantic over excerpted messages.
It will not reliably surface an exact phrase, a session id, or a
one-off turn. For exact-phrase and per-session forensics, query
`state.db` directly via `execute_code` + `sqlite3` — that is where the
verbatim user messages, the tool call log, and the compaction markers
live. `~/.hermes/sessions/sessions.json` is a third structure (a dict
keyed by session key whose values may be plain strings, not row dicts) —
it will not answer session-liveness questions.

## Pitfalls

- **"It stopped" is a claim, not a fact.** A session with `ended_at IS
  NULL` is alive. Check `max(messages.timestamp)` and the delegation
  manifest before reporting anything as stopped.
- **Alive ≠ progressing.** A live session can be livelocked: repeated
  near-identical assistant messages, many tool calls, zero writes. Say
  "alive but livelocked" and give the counts.
- **Rebased commits keep their old AUTHOR date.** After a branch is
  re-cut or commits are cherry-picked, `git log --oneline` shows the
  original date even though the commit landed seconds ago. Judge recency by
  the **committer** date:

  ```bash
  git log --format="%h | ad:%ad | cd:%cd | %s" --date=iso -5
  ```

  A commit dated weeks ago with a committer date of today is today's work.

- **A cherry-picked commit's SHA is not on the original branch.** When a
  task's work was parked on one branch and re-applied onto a new one, the
  new SHA looks like new work but duplicates the parked branch's content.
  Check `git branch --contains <sha>` and
  `git diff --stat <parked-branch> <new-branch>` before calling it progress.

- **Discussed ≠ implemented.** The prior session may have ended with a
  design, a plan file, or an offer ("here's how I'd build it") and no
  artifact at all. `honcho_search` will happily surface the design prose —
  that is evidence of a PLAN, not of a delivered job.

- **The spine's `last_commit_sha` lags HEAD by one amend** in the blackgem
  repo. That lag is the accepted close-out pattern, not a missing commit.

- **A subagent's own log is not proof of completion.** Its manifest
  `status` field plus the parent's own verification (commit on the branch,
  gate green) is.

- **Do not repair what you find.** When auditing, do not fix, commit,
  dispatch, or re-run anything. Report and stop.
