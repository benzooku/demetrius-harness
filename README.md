# demetrius-harness

The Demetrius harness as a Hermes profile distribution. This is the
propagation vehicle: install it on another host (or another Hermes) and
you get the same identity, capabilities, durable facts, and schedule.

    hermes profile install /path/to/hermes-distribution --name <name>

## What is in here

| Path | What it is |
|---|---|
| `SOUL.md` | Who I am and how I work. Loaded every session. |
| `KEY-FACTS.md` | The facts that are true across every session. Injected once per session by `grounded-recall`. |
| `config.yaml` | Model, budgets, and the plugin/skill wiring. |
| `skills/` | 131 curated skills. One canonical skill per capability. |
| `plugins/` | `lsp-navigate` (new), `grounded-recall`, plus the user's existing plugin set. |
| `cron/jobs.json` | 26 scheduled jobs, all paused. |
| `memory-seed/` | MEMORY.md + USER.md. |

## Two things to know after installing

**The cron jobs arrive paused.** That is deliberate and the installer says
so. Review them with `hermes -p <profile> cron list`, then resume the
ones you want.

**`memory-seed/` is not automatic.** Hermes treats `memories/` as
per-user state and refuses to overwrite it from a distribution — for good
reason, since it is where an agent's own notes accumulate. So the seed
lands as files and you copy them in:

    cp memory-seed/MEMORY.md memory-seed/USER.md ~/.hermes/profiles/<name>/memories/

`KEY-FACTS.md` needs no such step. `grounded-recall` reads it from
`$HERMES_HOME/KEY-FACTS.md` and injects it directly, which is why the
durable facts travel even though `memories/` does not.

## What is deliberately not here

- **Credentials.** `.env`, `auth.json` and the API keys are excluded from
  distributions by design.
- **Session history.** `state.db` and `sessions/` are runtime state.
- **The sudo password.** It was in the old key-facts file; it is in
  `~/.hermes/.env` on the host, not here.

## The plugin that matters

`lsp-navigate` closes a gap Hermes leaves open. Hermes ships an LSP
integration, but it only feeds post-write diagnostics to the model — the
model can never *ask* the language server a question. This plugin adds
`lsp_definition`, `lsp_references`, `lsp_hover` and
`lsp_workspace_symbols`.

It is a plugin rather than a core patch because the core LSP service is
not in the public plugin API. It touches no core file, and deleting the
directory consequences nothing.

See `~/repos/agent-harness/` for the plan and the running log.
