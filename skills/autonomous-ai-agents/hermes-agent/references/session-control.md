# Observing and steering a running session from outside it

Use when a session you did not start this turn is doing work you want to
inspect, correct, or finish: a desktop/TUI session the user is watching, a
session they ask about by name, or one that is visibly spinning.

The session runs in its own process. You cannot talk to it through your own
tool loop — you reach it over the owner's JSON-RPC channel.

## Standing rules for watching a session

- **Your deliverable is a decision, not the task's output.** You are the
  supervisor: report stuck / looping / ready-to-steer, and steer. Do not
  do the watched session's work — not its code, not its research, not its
  gate run. Reading enough of its repo state to judge whether it is
  progressing is watching; editing the files it is editing is doing its
  job.
- **Budget your attention like tokens.** Every probe against a running
  session costs a full round trip. Spend them on the diagnosis ladder
  below, not on re-deriving what the session already established.
- **Long waits go in the background.** A foreground sleep long enough for
  a multi-minute cadence gets cut off by the tool's own wall-clock limit,
  which aborts the turn and loses the cadence. Run the wait as a
  background process and act when it completes.
- **One decision per cycle.** Read the state, decide (let it run / steer /
  report to the user), act once. Re-reading the same tables repeatedly to
  build confidence is the watcher's own research loop.

## 1. Find the session

Sessions live in `~/.hermes/state.db` (SQLite). The `sessions` table has
one row per session; the `messages` table has the transcript with
`session_id`, `role`, `tool_name`, `timestamp`, `content`.

```bash
sqlite3 ~/.hermes/state.db \
  "select id, source, started_at, ended_at, end_reason, message_count, title
   from sessions where started_at > strftime('%s','now')-86400
   order by started_at desc;"
```

Reading the transcript is the fastest way to answer "what is that session
doing and did it finish":

```bash
sqlite3 ~/.hermes/state.db \
  "select role, tool_name, substr(content,1,200) from messages
   where session_id='<id>' order by timestamp desc limit 20;"
```

Useful signals:
- `end_reason` is NULL → still open. `agent_close` → finished cleanly.
- `last_activity_description` on the session row names the current phase
  ("receiving stream response", "tool running: terminal").
- An assistant message that keeps repeating near-identical text
  ("I have the mechanism mapped, let me confirm the last facts") while
  `tool_name` counts climb and no `write_file`/`patch` ever appears is a
  **research loop**: the agent is re-deriving settled facts and burning
  its tool budget. Count the tool calls before deciding.
- `~/.hermes/runtime/active_sessions.json` lists live sessions with their
  owning pid and surface — useful to tell a running session from a reaped
  one.

## 1a. Diagnose from the store, not from the transcript

Reading the transcript tells you what the session SAID. Reading the
session ROW tells you what it IS. The `sessions` table carries the
numbers that distinguish "working hard" from "looping" from "dead":

```sql
select id, source, model, message_count, tool_call_count, api_call_count,
       input_tokens, output_tokens, cache_read_tokens,
       started_at, ended_at, end_reason,
       last_activity_at, last_activity_description
from sessions where id = '<id>';
```

Read these columns together — any one of them alone misleads:

| signal | column | what it tells you |
|---|---|---|
| alive right now | `last_activity_at` vs `now` | seconds of silence. Under ~90s = working; minutes = think hard or stalled. |
| what phase it is in | `last_activity_description` | "receiving stream response" vs "tool running: terminal". A turn that is *streaming* is not stuck; a turn with no `tool_call_count` growth for minutes is. |
| looping signature | `api_call_count` climbing while `message_count` stalls | many LLM round trips, no new user/tool rows. |
| burned its budget | `api_call_count` vs `agent.max_turns` | a session near the ceiling will end mid-task. |
| finished cleanly | `ended_at` non-NULL + `end_reason` | `agent_close` = done. NULL `ended_at` = still open. |

**Hourly buckets are the cheapest loop detector.** Group `messages` by
hour and look for a flat floor with a high ceiling:

```sql
select strftime('%H', timestamp, 'unixepoch') h, count(*)
from messages where session_id = '<id>' group by h order by h;
```

A long plateau at a low count (the session stopped talking) next to an
earlier spike (it was talking hard) means it died mid-task, not that it
is looping. A high, flat floor across many hours means it is grinding.

**The delegation ledger is separate from the session's own transcript.**
`async_delegations` holds every `delegate_task` a session dispatched,
with `state`, `dispatched_at`, `completed_at`, and — crucially — the
child's `result_json` / `event_json` summary. A child that died on a
provider error records the error text there:

```sql
select delegation_id, origin_session, state, dispatched_at, completed_at
from async_delegations where origin_session = '<id>'
order by dispatched_at desc;
```

`origin_session` is the dispatcher. A delegation whose `origin_session`
is NOT the session you are watching means **another dispatcher is running
work against the same repo** — that is the single most common cause of
"the tree changed under me" while you watch. Check it before you
conclude anything about a dirty working tree.

**The live transcript of a child is on disk, not in the parent's DB.**
`~/.hermes/cache/delegation/live/<delegation_id>/task-N.log` is an
append-only stream of the child's turns. It is the only place to read
what a child that has not yet finished is actually doing, and it is
where you find a child's *goal text* — which tells you whether the
brief carried a budget, a partition, and a read-only contract.

**A child that ran long without a verdict is the signature of a missing
budget clause.** Compare the child's `api_call_count` against the
budget it was given: if the brief said "~90 tool calls and ~45 minutes"
and the child is at 170+ calls with no verdict, the brief is not being
followed and the child will keep burning until it is killed by a
provider wall. Check the child's age and call count on every cycle.

## 1b. The repo is shared: check for a second dispatcher before you judge anything

A watched session is rarely alone in its repo. Before you conclude
"the session is stuck" or "the session broke the tree", establish
**who else is writing there**.

```bash
cd <repo>
git status --short
git log --oneline -3
git reflog -8            # shows checkouts AND who moved the branch
```

`git reflog` is the fastest way to see a second actor: a checkout
between two branches in the last few minutes means some dispatcher
switched branches under the review.

**Conflict markers left in a source file are a checkout accident, not
a code bug.** `git checkout <other-branch>` with a dirty tree writes
literal `<<<<<<< Updated upstream` / `=======` / `>>>>>>>` markers into
the file and leaves it uncompilable. The symptom looks like a broken
implementation; the cause is a branch switch. `git diff` shows it as a
combined diff (`diff --cc`) with the markers inline — that is the
fingerprint. The fix is to resolve the markers, not to rewrite the
function around them.

**Report the collision, do not join it.** If another dispatcher holds
the branch, your steer cannot make the tree clean — that dispatcher's
uncommitted work is what the conflict is made of. Say who holds it, on
what SHA, and what the tree looks like; let the human or the owning
session resolve it.

**Never run the repo's build or test suite while you are only
watching.** It is the watched session's job, and running it yourself
races the session's own gate run and can corrupt both — see the
`_build` and shared-database pitfalls in `blackgem-merge-gate`. Reading
`git status` is free; `mix` is not.

## 2. Resolve the runtime id (two ids, and the runtime one rotates)

A session has two identifiers and they are NOT interchangeable:

| id | shape | stable? | used by |
|---|---|---|---|
| stored session id | `20261128_184132_6ea05b` | yes, forever | `state.db`, `session.resume` |
| runtime id | `7236a76c` | **no** — minted per live agent, changes when the session goes idle and a new turn re-attaches | `session.steer`, `prompt.submit` |

Sending the STORED id to `session.steer` returns
`{"code": 4001, "message": "session not found"}`. Resolve the runtime id
from `session.active_list`, matching on `session_key`:

```json
{"id": "c6fd6e85", "session_key": "20261128_184132_6ea05b", "status": "idle"}
```

**Re-resolve it before every send.** After a turn ends the runtime id is
reaped and the next turn gets a new one.

## 3. Authenticate to the owner's WebSocket

The dashboard/serve process serves JSON-RPC at `/api/ws` and gates it with
a single-use ticket. Mint one:

```bash
# 1. Mint a dashboard access token from the configured signing secret
#    (same mechanism as references/dashboard-session-token.md, bearer form)
python3 - <<'EOF'
import json, time, urllib.request, yaml, importlib.util, sys
H = "~/.hermes"; sys.path.insert(0, f"{H}/hermes-agent")
cfg = yaml.safe_load(open(f"{H}/config.yaml")); sect = cfg["dashboard"]["basic_auth"]
spec = importlib.util.spec_from_file_location(
    "basic_auth", f"{H}/hermes-agent/plugins/dashboard_auth/basic/__init__.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
secret = m._resolve_secret(sect)
at = m._sign({"sub": sect["username"], "kind": "access", "exp": int(time.time())+3600}, secret)
req = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/auth/ws-ticket",
                             method="POST", headers={"Authorization": f"Bearer {at}"})
print(json.load(urllib.request.urlopen(req, timeout=10))["ticket"])
EOF

# 2. Dial the owner's WS with the ticket as a query param
```

`PORT` is the listening dashboard/serve port: `ss -tlnp | grep hermes`, or
`~/.local/state/hermes/gateway-locks/host-serve.json`.

Tickets are single-use with a short TTL — mint a fresh one per connection.

Frame size: `session.active_list` and `session.resume` can exceed the
default 1 MB WebSocket frame limit and the server will close the socket
with `1009 message too big`. Pass `max_size=64*1024*1024` to the client, or
avoid the bulk verbs and use `session.list` / a targeted `session.active_list`.

### Which channel owns the session — check before you dial

A desktop session and a gateway session are reached over DIFFERENT
sockets, and using the wrong one looks like "the session does not
exist" when it actually does.

**The gateway's JSON-RPC is not the desktop's JSON-RPC.** The gateway
(`hermes_cli.gateway_client.connect_gateway`, the `hermes-gateway-v1`
subprotocol) owns the **messaging-platform and cron** sessions. A
desktop session is owned by the desktop app's own backend process and is
reachable only over that backend's `/api/ws`.

Symptom of using the wrong channel:

- `session.list` succeeds but the session is absent from it, and
  `session.resume` / `session.info` return `not_found` for it.
- `session.active_list` shows 140 sessions whose `source` is only
  `discord` and `cron` — a `source` of `desktop` never appears.
- `prompt.submit` returns `permission_denied` (the gateway will not
  accept a submission for a session it does not own) while
  `session.resume` returns `not_found` (it does not know the id).

**Decide by the session's `source` column in `state.db`, not by
guessing.** `source='desktop'` → the desktop app's backend. `source`
in (`discord`, `cron`, `telegram`, …) → the gateway.

**The owner ticket is not a session ticket.** `_session_ticket()` from
`hermes_cli.gateway_client` mints a grant for the GATEWAY's own
authority. Dialing the desktop backend with it gets `403 Forbidden` at
the WebSocket handshake, and using it against the gateway gets
`not_found` for a desktop session id. They are different authorities.

**Minting a ticket needs the dashboard's own signing secret**, which
lives in `config.yaml` under `dashboard.basic_auth` — see
`references/dashboard-session-token.md` for the bearer form. The
`X-Hermes-Session-Token` header path (`HERMES_DASHBOARD_SESSION_TOKEN`,
or the in-process `_SESSION_TOKEN`) is for the dashboard's REST API,
not the WS handshake.

**Do not burn a monitoring cycle on injection plumbing.** If you cannot
open the channel, the read-only path in §1a still tells you whether the
session is alive, looping, or dead — report that, and say plainly that
the steer channel was not established. A watcher that reports honest
state is useful even without the ability to steer; a watcher that
fakes a steer is not.

## 4. The verbs that matter

| verb | params | use |
|---|---|---|
| `session.list` | — | stored ids + titles + counts |
| `session.active_list` | — | **runtime ids**, `session_key`, `status`, `preview` |
| `session.steer` | `session_id` (runtime), `text` | inject text into the RUNNING turn; no new user turn, no role-alternation break |
| `session.redirect` | `session_id` (runtime), `text` | redirect the active model turn, preserving work/context |
| `prompt.submit` | `session_id` (runtime), `text` | start a NEW turn in that session |
| `session.control.read` | `session_id` (runtime) | read control state (takes NO `text` — sending one is `invalid_params`) |
| `session.resume` | `session_id` (STORED id) | re-attach a detached session; returns a big history frame |

`session.steer` on an **idle** session returns `{"status": "rejected"}` and
does nothing — the agent only drains steers mid-turn. To continue an idle
session, use `prompt.submit`.

## 5. Write the steer as a directive, not a suggestion

A steer is the only context the other session will get. Four parts, in this
order:

1. **The settled facts, stated flatly.** "The gate is X. The file is Y.
   The terminal vector is not gated." — the point of the steer is to stop
   re-derivation, so hand over the conclusions you already reached.
2. **The exact deliverable**, named concretely: the command to run, the
   file to write, the fields to set.
3. **The boundaries** — what NOT to touch, and why (another live session
   holds it, a branch is mid-flight, a gate is open).
4. **An explicit stop-research clause.** "Every fact you need is already
   above. Do not re-derive it. If something is ambiguous, decide, proceed,
   and note the assumption."

Without part 1 the session restarts the same investigation loop. Without
part 4 it will keep doing diligence after the deliverable.

## 6. Verify the steer landed

A steer is queued, not applied. Confirm by reading the session's new
messages: the next assistant message should reference the steer's content,
and the tool calls should change shape (research calls → write calls).

If the session's turn ends without finishing the deliverable (it hit the
tool-iteration ceiling), that is not a failed steer — it is a turn-budget
exhaustion. Start a NEW turn with `prompt.submit` against a freshly
resolved runtime id, and put the remaining work in the prompt along with
a pointer to where the finished artifacts live, so it does not redo them.

## 7. The watch loop: cadence and exit conditions

A monitoring task has a contract with the user. Pin it down before the
first check and do not renegotiate it mid-run.

**Cadence.** The user names an interval ("check on it every 15 minutes").
Run the wait as a BACKGROUND process, not a foreground sleep: a
foreground wait long enough to cover the interval gets cut by the
tool's own wall-clock limit, which aborts the turn and — with it — the
cadence. `terminal(command="sleep 900", background=true)` plus a
heartbeat keeps the loop alive.

**Do the work the user asked for and nothing else.** "Watch this session
and bring it to the finish line" means: observe, decide, steer. It does
NOT mean: fix the code, run the project's test suite, or finish the
watched session's task yourself. The moment the watcher starts doing
the session's work, it stops being a watcher, the session's own state
gets ambiguous, and two agents end up writing the same repo. If the
watcher finds a real problem, REPORT it — the user decides who fixes it.

**Exit as soon as the session says it is done.** The exit condition is
a MESSAGE from the watched session, not your own inference that the work
looks finished. Concretely: an assistant message saying it finished, is
stuck, or needs input; a user-role turn asking for something; or
`ended_at` set with `end_reason` populated. When the exit condition
fires, report and stop — do not keep polling, and do not open a fresh
turn to "just confirm".

**Report at a useful altitude.** Each cycle's report should carry the
decision and the evidence for it, not a transcript dump: is it alive,
what is it doing, what changed since last cycle, is it looping, what
would you steer, and is anything outside the session's control (another
dispatcher, a provider wall) at risk of derailing it. Say plainly when
you could NOT steer and why.

## Pitfalls

- **Stored id vs runtime id.** `4001 session not found` on `session.steer`
  almost always means you sent the stored id. Look up the runtime id.
- **Runtime ids rotate.** Resolve before every send.
- **`session.control.read` rejects a `text` param.** Verbs have fixed
  param shapes; sending one verb's params to another is `invalid_params`,
  not a missing session.
- **Bulk verbs blow the frame limit.** `session.resume` and
  `session.active_list` are the big ones.
- **A steer does not interrupt a runaway turn.** It is delivered at the
  next iteration boundary, so a session that is mid-tool-call keeps going
  until that call returns. `session.redirect` is the sharper instrument
  when the current turn itself is the problem.
- **Steering a session another agent owns** means two agents can write the
  same repo concurrently. Say in the steer exactly which paths are off
  limits, and check `git status` in the shared repo afterwards to confirm
  the other session's files were not touched.
- **The steered session's tool budget is not yours.** It may be nearly
  exhausted; a steer that asks for a big remaining chunk of work will be
  cut off. Prefer steering it to a small, finishable step.
- **A provider credit wall can end the session without ending the
  session.** When the provider returns HTTP 402 (insufficient balance)
  mid-turn, the child delegation records `state='error'` with the
  provider error in `result_json`, and the parent sits idle waiting for
  a result that will never come — `ended_at` stays NULL, so the session
  looks alive in `state.db` while making zero progress. The tell is
  `last_activity_at` frozen while `api_call_count` stops moving. A
  session that has been silent for a long stretch with a completed-error
  child needs a NEW turn (or a provider with credit), not a steer.
- **Two sessions in one repo can both be "working" while the tree is
  unbuildable.** A second dispatcher's uncommitted edit plus a branch
  checkout produces conflict markers and a compile error that neither
  agent caused alone. Before reporting "the session broke the build",
  run `git status` and `git reflog` and look for a second actor.
