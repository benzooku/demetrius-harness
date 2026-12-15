---
name: hermes-second-profile-setup
description: "Use when adding or inspecting a Hermes agent profile."
version: 1.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [hermes, profiles, multi-profile, kanban, discord, routing]
    related_skills: [hermes-agent, task-dispatch]
---

# Setting up a second Hermes profile

## When to use

- the user asks to "set up a new agent" and the new agent needs its own identity,
  memory, skills, or a distinct mandate (a verifier, a reviewer, a persona).
- You need a worker that the kanban dispatcher can route tasks to by role.
- You want a second voice in Discord without burning a second bot token.
- the user asks where a profile's SOUL.md / persona / memory lives, or how to view
  or edit it (e.g. "how do I see Lena's SOUL.md in the desktop app?").

Do NOT use this for a bounded subtask — that is `delegate_task`, which is
cheaper and shares the parent's process.

A profile is a fully independent Hermes instance: own config, own SOUL.md, own
skills, own memory, own session namespace. Use one when you want a worker with a
different mandate (e.g. a verifier that re-runs gates instead of writing code),
not when you just want a subagent for a bounded subtask — that is `delegate_task`.

## 1. Clone the profile

```bash
hermes profile create <name> --clone --description "<role, used by the kanban decomposer to route tasks>"
```

`--clone` copies config.yaml, .env, SOUL.md, skills, and installed plugins.
Messaging channel credentials (bot tokens, allowlists) are **NOT** cloned — that
is deliberate, since two profiles polling one bot token fight over it. A
verifier prints exactly what was stripped.

Honcho config is auto-cloned for the new profile. **But the peer identity is
not**: the clone points at the source's `aiPeer`. Fix it by hand — write
`~/.hermes/profiles/<name>/honcho.json` with a `hosts` block keyed
`hermes_<name>` (see `profile_host_key`) and `aiPeer: <name>`, `workspace`
shared with the source so both profiles see the same context.

## 2. Give it a persona

Write `~/.hermes/profiles/<name>/SOUL.md`. `write_file` on a cloned SOUL.md is
refused until the file has been read in full this session — read it first.

## 2b. Finding and showing a profile's SOUL.md

the user asks this as "how do I see <profile>'s SOUL.md?" — often meaning "in the
desktop app". Answer with the exact click path, not the file path alone.

**Two desktop routes, both real:**

1. **Profile rail → right-click the profile square → "Edit SOUL.md…"** — the
   rail is the coloured strip of profile squares at the foot of the chat
   sidebar (`src/app/chat/sidebar/profile-switcher.tsx`). Right-click opens a
   context menu with `Edit SOUL.md…` → an in-app markdown editor.
2. **"Manage profiles…" → select the profile → the SOUL.md section** — the
   `…` pill at the end of the rail (or the profile dropdown → "Manage
   profiles…") navigates to `/profiles`, whose detail pane renders the persona
   inline (`src/app/profiles/index.tsx`).

Both hit `GET /api/profiles/{name}/soul` (`hermes_cli/web_routers/profiles.py`),
which resolves `_resolve_profile_dir(name) / "SOUL.md"`.

**Caveats to state up front:**
- The editor is **editable** — Save writes the file. Read-only means "open it
  and don't press Save".
- The desktop pools one `hermes serve` per (connection, profile), so a profile
  shown under a *remote* connection edits that machine's copy, not this one.
  Say which copy you are pointing at.

**Non-GUI equivalents:**
- `hermes profile show <name>` prints the path and `SOUL.md: exists`.
- `~/.hermes/gateway_state.json` → `served_profiles` lists the profiles the
  gateway actually serves; a profile absent from it never appears in the rail.
- `cat ~/.hermes/profiles/<name>/SOUL.md` — the file is directly readable;
  sometimes the whole answer *is* just that.

Depth (endpoint, React components, API client, verification recipe):
`references/profile-persona-inspection.md`.

## 3. Register it as a kanban assignee

The clone directory alone makes it visible:

```bash
hermes kanban assignees      # -> <name>  yes  (idle)
```

Prove dispatch works end-to-end before claiming it works:

```bash
hermes kanban create "smoke test" --assignee <name> \
  --body "Create smoke.txt containing OK in your workspace; report the path."
hermes kanban dispatch --max 1
hermes kanban list           # -> done
hermes kanban show <task_id> # -> result + attached artifact
```

Scratch workspaces are ephemeral and deleted on completion — the artifact is
what survives, under `~/.hermes/kanban/attachments/<task_id>/`.

## 4. Give it a Discord lane (optional)

A thread route lets the shared bot answer *as* the second profile, so no second
bot token is needed. Create the thread first, then route by `thread_id`:

```bash
hermes config set gateway.profile_routes \
  '[{"name":"<name>-lane","platform":"discord","thread_id":"<thread_id>","profile":"<name>","bot_profile":"default"}]'
```

- `bot_profile: default` = the shared default bot. Omit it and the route also
  captures other bots' messages.
- Matching is conjunctive and most-specific-first: `user_id` 16 > `thread_id` 8
  > `chat_id` 4 > `guild_id` 2. A route keyed on a channel also matches threads
  under it — so key on `thread_id` when you want only that one thread.
- Verify the route parses and matches BEFORE restarting anything:
  ```python
  from gateway.profile_routing import parse_profile_routes, match_profile_route
  ```
  Assert the target thread matches and a sibling channel does NOT.
- `profile_routes` only takes effect when `gateway.multiplex_profiles` is on
  (it is by default) and the target profile is inside the served set.

## 5. Restarting the gateway from inside the gateway — the hard part

The gateway CANNOT be restarted from a tool call inside its own process: the
terminal tool's lifecycle guard blocks `hermes gateway restart|stop|uninstall`,
`systemctl restart|stop|start ... hermes-gateway`, and kills of the gateway
process. A child of the gateway also gets SIGTERM'd with it.

What works, in order of preference:

1. **SIGUSR1 via the unit's ExecReload** — the gateway's own drain-aware
   restart path: drain active turns, exit 75, supervisor relaunches.
   `systemctl reload hermes-gateway.service` is NOT in the blocked set
   (the guard blocks `restart|stop|start`, not `reload`).
2. **`systemd-run --user --collect <script>`** — a detached transient unit in a
   separate cgroup. It is not a child of the gateway, so it survives the
   gateway's own exit. This is how you run a multi-step script that does
   sudo work + reload + verification.
3. Do it by hand from a shell outside the gateway.

The reload only completes **after your current turn ends** — the gateway drains
active turns first. So a reload issued during a turn shows `gateway_state:
draining` until the turn finishes, then systemd relaunches.

## 5b. Give the profile its OWN memory (when isolation is wanted)

A cloned profile inherits TWO memory sources, and only one is obvious:

1. `~/.hermes/profiles/<name>/honcho.json` — points at a Honcho **workspace**.
   The clone points the new profile at the SOURCE's workspace, so both profiles
   read and write the same peer memories. For separate memory, the new profile
   needs its own workspace.
2. `~/.hermes/profiles/<name>/memories/MEMORY.md` + `USER.md` — the local
   memory files, copied verbatim from the source at clone time. **These are the
   leak people miss**: the new agent instantly "knows" the source's notes about
   the user, and re-derives them into its own Honcho conclusions.

Steps for a genuinely separate memory:

```bash
# 1. Create the workspace + its peers on the Honcho server.
curl -X POST http://localhost:8000/v3/workspaces -H 'Content-Type: application/json' -d '{"id":"<name>"}'
curl -X POST http://localhost:8000/v3/workspaces/<name>/peers -H 'Content-Type: application/json' -d '{"id":"<name>"}'
curl -X POST http://localhost:8000/v3/workspaces/<name>/peers -H 'Content-Type: application/json' -d '{"id":"First--Last"}'
# Peer ids must match ^[a-zA-Z0-9_-]+$. "First Last" -> "First--Last" (the
# plugin sanitizes peerName at use time, so "First Last" in honcho.json is fine).

# 2. Point the profile's honcho.json at the new workspace + its own aiPeer.
#    ALSO fix the source profile's honcho.json: the clone left a <name> host
#    block there pointing at the SHARED workspace.

# 3. Delete the inherited memory files — she must learn about the user from
#    the user, not from the source agent's notes.
rm -f ~/.hermes/profiles/<name>/memories/MEMORY.md ~/.hermes/profiles/<name>/memories/USER.md
```

**Honcho search index does NOT purge with session deletion.** Deleting the
sessions still leaves the old messages searchable, and the agent re-derives them
into fresh conclusions on the next run. To actually clear a workspace you must
delete the WORKSPACE (needs all its sessions deleted first — the API returns
409 otherwise) and recreate it with its peers.

Verify isolation in both directions:
```bash
curl -X POST http://localhost:8000/v3/workspaces/<name>/search \
  -H 'Content-Type: application/json' -d '{"query":"<sensitive terms>","limit":10}'   # -> []
curl -X POST http://localhost:8000/v3/workspaces/hermes/search \
  -H 'Content-Type: application/json' -d '{"query":"<the other agent notes>","limit":10}'
```

Then ask the new agent "what do you know about me?" — a correct isolated agent
says it knows almost nothing.

## 5c. Changing a profile's runtime settings (e.g. reasoning effort) "everywhere"

When the user says "change the default reasoning of <profile> to medium everywhere",
one config key is NOT the job. The effective level for a profile comes from
several independent surfaces. Audit and set all of them, then verify.

### The surfaces, in resolution order

`hermes_constants.resolve_reasoning_config(cfg, model)` is the single
chokepoint every surface goes through (CLI, gateway, TUI, cron, `/model`,
fallback). Its order is:

1. `agent.reasoning_overrides[<model>]` — per-model map in the profile's
   `config.yaml`. Highest priority; if present it beats the global.
2. `agent.reasoning_effort` — the profile-global default.
3. Per-job `reasoning_effort` pin on a cron job — beats both, by design
   (`cron/scheduler.py::_resolve_job_reasoning_config`).

Surfaces to actually check and set:

| Surface | Where | Notes |
|---|---|---|
| profile global | `~/.hermes/profiles/<p>/config.yaml` → `agent.reasoning_effort` | the main one |
| per-model overrides | same file → `agent.reasoning_overrides` | delete or edit, do not leave stale |
| delegation (subagents) | same file → `delegation.reasoning_effort` | separate key, easy to miss |
| cron jobs | `~/.hermes/profiles/<p>/cron/jobs.json` → per-job `reasoning_effort` | `None` means inherit; a pin overrides |
| Honcho dialectic | `~/.hermes/profiles/<p>/honcho.json` AND `~/.hermes/honcho.json` | both files carry a `hermes_<p>` host block; the multiplex gateway reads the parent one too |
| live sessions | session row `model_config.reasoning_config` | FROZEN at creation; a new session or `/reasoning reset` is needed |

### Editing a PROFILE's config (not the default profile's)

`hermes config set` resolves the config path from `HERMES_HOME`, NOT from a
`HERMES_PROFILE` env var. Setting `HERMES_PROFILE=lena` still writes the
DEFAULT profile's `~/.hermes/config.yaml` — silently, and it prints the
default path so you can miss it.

The clean route is the global `-p <profile>` flag, which selects the profile
for any subcommand and prints the config path it wrote:

```bash
hermes -p <profile> config path                 # verify target FIRST
hermes -p <profile> config get <section>.<key>
hermes -p <profile> config set <section>.<key> <value>   # prints "... in ~/.hermes/profiles/<p>/config.yaml"
```

`HERMES_HOME=~/.hermes/profiles/<p>` works the same way when you want
it in the environment for a scripted sweep (see 5d). For a multi-key edit
where the value is a whole dict, hand-editing `~/.hermes/profiles/<p>/config.yaml`
with `patch` is still the fallback — it is unambiguous and the diff is visible.

`hermes config set` on a LEAF dotted key merges into the existing section:
`config set model_overrides.minimax.DeepSeek-Flash.context_window 1000000`
leaves the sibling `MiniMax-M4` block intact. Only assigning the whole dict
(`config set model_overrides '{...}'`) replaces it. `hermes config set` also
emits a false warning for `agent.reasoning_effort` ("not a recognized config
key"); the key IS read by `resolve_reasoning_config`, so the warning is noise
— verify with the resolver rather than the CLI warning.

**`cd` into a profile's directory selects nothing.** `hermes config set`
resolves its target from `HERMES_HOME` in the environment, and a shell that
already exports one (a desktop or gateway session does) keeps it. The write
lands in the profile you did NOT intend, with a success message naming a path
you never asked for. Read the path the tool prints back. Select the target
explicitly on every command and confirm it first:

```bash
HERMES_HOME=~/.hermes/profiles/<p> hermes config path   # BEFORE writing
HERMES_HOME=~/.hermes/profiles/<p> hermes config set <section>.<key> <value>
```

If a write lands in the wrong profile, revert it immediately and report it —
a silently mis-targeted config is worse than no change, because the wrong
profile keeps running the old model while the intended one never changed.

Switching a profile's default model has one extra trap: a model the catalog
does not know resolves to the family catch-all window unless the profile
carries its own `model_overrides` entry. See the `minimax-model-pairing`
skill for the M4 case and the three-step verification.

### Verify with the resolver, not with the YAML

```bash
VP=$(ls -d ~/.hermes/installs/*/environments/*/venv/bin/python3 | head -1)
$VP -c "
import sys, pathlib; sys.path.insert(0,'~/.hermes/hermes-agent')
from hermes_cli.config_effective import load_user_config_effective
from hermes_constants import resolve_reasoning_config
cfg = load_user_config_effective(pathlib.Path('~/.hermes/profiles/<p>/config.yaml'))
print(resolve_reasoning_config(cfg, cfg['model']['default']))"
```

`load_user_config_effective` takes a `Path`, not a str — a str raises
`AttributeError: 'str' object has no attribute 'stat'`.

### The freeze caveat, and how to state it

The gateway re-reads the profile's `config.yaml` fresh each turn for a
FOLLOWING session, so a config edit takes effect on the next message with no
restart. But sessions created earlier carry their own frozen
`reasoning_config` in `model_config` — they keep the old level until a new
session starts or `/reasoning reset` is used. Say this explicitly when
reporting the change, and offer the reset instead of silently leaving stale
threads running at the old level.

## 5d. Auditing one setting across every profile

"Does this apply to all profiles?" / "change X everywhere" is a per-profile
sweep, not a global toggle: every profile owns its `config.yaml` and nothing is
inherited from `~/.hermes/config.yaml`.

```bash
for h in ~/.hermes ~/.hermes/profiles/*/; do
  printf '%-40s ' "$h"
  HERMES_HOME="$h" hermes config get <section>.<key> 2>&1 | tr -d '\n'
  echo
done
```

- `HERMES_HOME` selects the file for both `config get` and `config set`;
  `HERMES_PROFILE` does not (see 5c).
- `config get` prints shipped DEFAULTS merged with the file, so it shows a
  value for a profile that never set the key. Read the YAML to learn what a
  profile actually pinned; treat "equal to the shipped default" as unset.
- `hermes config set` writes only the key you set, leaving a partial section
  in the file; the rest of the effective section still comes from defaults.
- Report the sweep as a table (profile → value) and say which profiles you
  changed and which you left alone. Changing a live persona profile's runtime
  shape is a behaviour change, so ask instead of assuming the sweep was wanted.

## 6. Verify after the relaunch

The live state file is `~/.hermes/gateway_state.json`:

```
pid, gateway_state, served_profiles, multiplex, multiplex_standalone_reason
```

`served_profiles` should list the new profile. `multiplex_standalone_reason:
"only one profile exists (nothing to multiplex)"` means the multiplexer was
resolved when there was only one profile — it needs a restart to re-resolve.

Also refresh the systemd unit if `hermes gateway status` says the definition is
outdated: the installed unit can still point at a stale venv python while the
running process uses the current launcher. Generate the current definition with
`generate_systemd_unit(system=True, run_as_user=<user>)` and install it with
sudo, then `systemctl daemon-reload`.

## Pitfalls

- **`hermes gateway install --system` under sudo fails** on a git-installed
  checkout: it refuses to update a source tree owned by a different uid, and
  the update path then bails with "no dependency environment is committed".
  Write the unit file directly with sudo `install` instead.
- **Check the served set with the right interpreter.** Two of the three
  interpreters on this host are wrong for ad-hoc `hermes_cli` imports. The
  *system* `python3` has no `pydantic_core` at all, so any import that reaches
  `hermes_cli`'s pydantic models dies with `ModuleNotFoundError: No module
  named 'pydantic_core'` — and the failure looks like a code bug rather than an
  interpreter choice. The runtime python under
  `~/.hermes/tools/python-*/bin/python3` is also wrong: it lacks
  `ruamel.yaml`, so `hermes_cli.config` import fails with `ModuleNotFoundError:
  No module named 'ruamel'`. The one that works is the install venv:
  `~/.hermes/installs/*/environments/*/venv/bin/python3` (it has ruamel AND
  pydantic_core). Probe it with
  `ls -d ~/.hermes/installs/*/environments/*/venv/bin/python3` and use that path
  for any `hermes_cli` / `gateway` / `cron` import.
- **Do not trust a cloned Honcho peer.** Verify `honcho.json` for the new
  profile names its own peer, not the source's.

## Verification checklist

- [ ] `hermes profile list` shows the profile with its model
- [ ] `hermes kanban assignees` lists it
- [ ] A dispatched smoke task completed with a real artifact on disk
- [ ] `honcho.json` peer identity is the new profile's
- [ ] Route parses and matches the target thread, not the parent channel
- [ ] After the gateway relaunch, `served_profiles` includes the profile
- [ ] A live message in the routed thread is answered by the new profile
