# Durable & Background Systems

Four systems run alongside the main conversation loop. Quick reference
here; full developer notes live in `AGENTS.md`, user-facing docs under
`website/docs/user-guide/features/`.

### Delegation (`delegate_task`)

Spawn a subagent with an isolated context + terminal session.

- **Single:** `delegate_task(goal, context)`.
- **Batch:** `delegate_task(tasks=[{goal, ...}, ...])` runs children in
  parallel, capped by `delegation.max_concurrent_children` (default 3).
- **Background:** `delegate_task(background=true)` returns a handle
  immediately and keeps the parent loop going; the child's result
  re-enters the conversation as a new turn when it finishes.
- **Roles:** `leaf` (default; cannot re-delegate) vs `orchestrator`
  (can spawn its own workers, bounded by `delegation.max_spawn_depth`).
- **Not durable.** A backgrounded child is still process-local — if the
  parent process exits, the child is lost. For work that must outlive
  the process, use `cronjob` or
  `terminal(background=True, notify_on_complete=True)`.

Config: `delegation.*` in `config.yaml`.

#### Inspecting subagent runs (model, prompt, transcript)

Every `delegate_task` child IS a row in `state.db` with `source='subagent'` and
`parent_session_id` = the parent conversation's id. That is the answer to "show
me what the subagent got and what model ran it" — no plugin exists or is needed
for the raw data:

```bash
# find the child
sqlite3 "$HERMES_HOME/state.db" "select id, model, started_at from sessions where source='subagent' order by started_at desc limit 10;"
# whole child conversation: model, model_config, stored system prompt, every message
hermes sessions export --session-id <child-id> --format jsonl -   # `-` is required for stdout
```

- `sessions.model` is the model actually used; `sessions.model_config` is JSON
  with `_delegate_from`, `_subagent_id`, `reasoning_config`.
- `sessions.system_prompt` is NULL on subagent rows. The prompt lives in the
  `system_prompts` table keyed by `sessions.system_prompt_hash` (hash -> prompt,
  ~20 KB for a child) — join on it, do not look for a column on `sessions`.
- The first `user` message of the child is `CONTEXT:\n<context>\n\nGOAL:\n...`
  verbatim, because `context` and `goal` are sent as the child's first turn.

What the UIs show, in case the question is "can I see this in the desktop app":

| Surface | Shows | Gap |
|---|---|---|
| Desktop delegate card (`components/assistant-ui/tool/delegate.tsx`) | per-child goal, model, duration; clicking the goal opens the child's own session window (needs `child_session_id` in the live payload) | goal only, not `context` or the system prompt |
| Desktop live **Subagents** frame above composer | goal, model, elapsed, tool count, tokens, Steer/Stop | live only |
| TUI `Ctrl+T` / `/agents` | tree, per-child transcript tail, `d` rich detail | tail, not full prompt |
| Sidebar/dashboard/list | subagent runs nested under parent, only when `sessions.show_subagents: true` (default `false`, per-profile) | off by default; they are hidden as machinery |

`hermes config set sessions.show_subagents true` turns the sidebar listing on.
The key is read per request from the profile's OWN config (`show_subagent_sessions`
in `hermes_cli/session_listing.py`), and only the gateway surface honours it:
`tui_gateway/methods_session.py` passes it to the store as `include_subagents`,
so the desktop sidebar and dashboard nest the children under their parent.
`hermes sessions list` on the CLI does not consult the key, so after enabling it
the CLI still shows only parent rows. Do not read that as the setting failing to
apply and do not go hunting in the CLI path to "make it work" — say it takes
effect in the desktop sidebar, not the CLI.

**A desktop on another machine is a CLIENT and needs no local change.** It
connects over the network to the backend process on the host that owns the
profile (`hermes serve` or `hermes dashboard`, plus the gateway running as
`hermes gateway run`), and the sidebar it renders is that host's session list.
The flag is read on the host, per request, from the host's profile config
(signature-keyed by mtime, and the sidebar cache key includes the flag), so
toggling it there applies to every remote desktop on reload — no restart, no
edit on the client machine. Tell which host a desktop is pointed at before
answering: `dashboard-auth.log` records `ws_ticket_minted` with the client IP,
the dashboard listens on 9119, and `ss -ltnp | grep 9119` names the process.
The only case needing a client-side change is a desktop running a profile
LOCAL to its own machine; that profile's config decides then.

When the user asks for "subagent info in a better way", give him the three above
first and name the true gap (no UI renders `context`), then offer a small
desktop-plugin page over `state.db` rather than claiming a plugin exists.

### Cron (scheduled jobs)

Durable scheduler — `cron/jobs.py` + `cron/scheduler.py`. Drive it via
the `cronjob` tool, the `hermes cron` CLI (`list`, `add`, `edit`,
`pause`, `resume`, `run`, `remove`), or the `/cron` slash command.

- **Schedules:** duration (`"30m"`, `"2h"`), "every" phrase
  (`"every monday 9am"`), 5-field cron (`"0 9 * * *"`), or ISO timestamp.
- **Per-job knobs:** `skills`, `model`/`provider` override, `script`
  (pre-run data collection; `no_agent=True` makes the script the whole
  job), `context_from` (chain job A's output into job B), `workdir`
  (run in a specific dir with its `AGENTS.md` / `CLAUDE.md` loaded),
  multi-platform delivery.
- **Invariants:** 3-minute hard interrupt per run, `.tick.lock` file
  prevents duplicate ticks across processes, cron sessions pass
  `skip_memory=True` by default, and cron deliveries are framed with a
  header/footer instead of being mirrored into the target gateway
  session (keeps role alternation intact).

User docs: https://hermes-agent.nousresearch.com/docs/user-guide/features/cron

### Curator (skill lifecycle)

Background maintenance for agent-created skills. Tracks usage, marks
idle skills stale, archives stale ones, keeps a pre-run tar.gz backup
so nothing is lost.

- **CLI:** `hermes curator <verb>` — `status`, `usage`, `run`, `pause`,
  `resume`, `pin`, `unpin`, `archive`, `restore`, `list-archived`, `prune`,
  `backup`, `rollback`.
- **Slash:** `/curator <subcommand>` mirrors the CLI.
- **Scope:** only touches skills with `created_by: "agent"` provenance.
  Bundled + hub-installed skills are off-limits. **Never deletes** —
  max destructive action is archive. Pinned skills are exempt from
  every auto-transition and every LLM review pass.
- **Cost:** the deterministic inactivity/prune sweep runs for free. The
  aux-model "consolidate overlapping skills into umbrellas" pass is
  **off by default** — opt in with `curator.consolidate: true` or
  `hermes curator run --consolidate`. Routine background curation costs
  zero tokens.
- **Telemetry:** sidecar at `~/.hermes/skills/.usage.json` holds
  per-skill `use_count`, `view_count`, `patch_count`,
  `last_activity_at`, `state`, `pinned`.

Config: `curator.*` (`enabled`, `interval_hours`, `min_idle_hours`,
`stale_after_days`, `archive_after_days`, `backup.*`).
User docs: https://hermes-agent.nousresearch.com/docs/user-guide/features/curator

### Kanban (multi-agent work queue)

Durable SQLite board for multi-profile / multi-worker collaboration.
Users drive it via `hermes kanban <verb>`; dispatcher-spawned workers
see a focused `kanban_*` toolset gated by `HERMES_KANBAN_TASK`, and
orchestrator profiles can opt into the broader `kanban` toolset. Normal
sessions still have zero `kanban_*` schema footprint unless configured.

- **CLI verbs (common):** `init`, `create`, `list` (alias `ls`),
  `show`, `assign`, `link`, `unlink`, `comment`, `complete`, `block`,
  `unblock`, `archive`, `tail`. Less common: `watch`, `stats`, `runs`,
  `log`, `dispatch`, `daemon`, `gc`.
- **Worker/orchestrator toolset:** `kanban_show`, `kanban_complete`,
  `kanban_block`, `kanban_heartbeat`, `kanban_comment`, `kanban_create`,
  `kanban_link`; profiles that explicitly enable the `kanban` toolset
  outside a dispatcher-spawned task also get `kanban_list` and
  `kanban_unblock` for board routing.
- **Dispatcher** runs inside the gateway by default
  (`kanban.dispatch_in_gateway: true`) — reclaims stale claims,
  promotes ready tasks, atomically claims, spawns assigned profiles.
  Auto-blocks a task after `failure_limit` consecutive spawn failures
  (default 2; configurable via `kanban.failure_limit` or per-task
  `max_retries`).
- **Isolation:** board is the hard boundary (workers get
  `HERMES_KANBAN_BOARD` pinned in env); tenant is a soft namespace
  within a board for workspace-path + memory-key isolation.

User docs: https://hermes-agent.nousresearch.com/docs/user-guide/features/kanban
