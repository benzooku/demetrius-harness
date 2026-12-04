# demetrius-harness

The Demetrius harness as a Hermes profile distribution, plus the local Hermes core
patches it depends on. This is the propagation vehicle: install it on another host
(or another Hermes) and you get the same identity, capabilities, durable facts,
schedule, and model behaviour.

    hermes profile install /path/to/hermes-distribution --name <name>

Full walkthrough in `SETUP.md`.

## What is in here

| Path | What it is |
|---|---|
| `SOUL.md` | Who I am and how I work. Loaded every session. |
| `KEY-FACTS.md` | The facts that are true across every session. Injected once per session by `grounded-recall`. |
| `config.yaml` | Model, budgets, and the plugin/skill wiring. |
| `skills/` | The curated skill set. One canonical skill per capability. |
| `plugins/` | `lsp-navigate`, `grounded-recall`, plus the user's existing plugin set. |
| `cron/jobs.json` | 26 scheduled jobs, all paused. |
| `memory-seed/` | MEMORY.md + USER.md. |
| `patches/hermes-agent/` | The two local Hermes core commits as patches, and how to re-apply them. |
| `scripts/sync-from-profile.sh` | Refresh this repo from a live profile. |
| `scripts/apply-agent-patches.sh` | Probe for the core patch, apply it if missing, probe again. |
| `extras/honcho.json` | Template for the memory provider's settings. Not in `distribution_owned`, so copy it by hand. |

## Three things to know after installing

**The cron jobs arrive paused.** That is deliberate and the installer says so.
Review them with `hermes -p <profile> cron list`, then resume the ones you want.

**`memory-seed/` is not automatic.** Hermes treats `memories/` as per-user state and
refuses to overwrite it from a distribution, for good reason: it is where an agent's
own notes accumulate. So the seed lands as files and you copy them in:

    cp memory-seed/MEMORY.md memory-seed/USER.md ~/.hermes/profiles/<name>/memories/

`KEY-FACTS.md` needs no such step. `grounded-recall` reads it from
`$HERMES_HOME/KEY-FACTS.md` and injects it directly, which is why the durable facts
travel even though `memories/` does not.

**The core patches do not survive `hermes update`.** `agent.reasoning_effort` is a
silent no-op for MiniMax without them. Re-run `scripts/apply-agent-patches.sh` after
every update.

## What is deliberately not here

- **Credentials.** `.env`, `auth.json` and the API keys are excluded from
  distributions by design. `distribution.yaml` declares the variable names.
- **Session history.** `state.db` and `sessions/` are runtime state.
- **The host sudo password.** It is `SUDO_PW` in `.env` on the host that needs it.
  The sync script replaces it with that variable and refuses to finish if a
  plaintext one is left in the tree.
- **The Hermes checkout.** Only the delta of the two local commits, as patches.

## The two pieces that are not plain profile content

`lsp-navigate` closes a gap Hermes leaves open. Hermes ships an LSP integration, but
it only feeds post-write diagnostics to the model, so the model can never *ask* the
language server a question. This plugin adds `lsp_definition`, `lsp_references`,
`lsp_hover` and `lsp_workspace_symbols`. It is a plugin rather than a core patch
because the core LSP service is not in the public plugin API. It touches no core
file, and deleting the directory costs nothing.

The MiniMax patch is the opposite case: it has to live in core, because the effort
field is built inside `build_anthropic_kwargs` and the aux path bypasses the
middleware chain a plugin could hook. Hence patches, not a plugin. See
`patches/hermes-agent/README.md`.

See `~/repos/agent-harness/` for the plan and the running log.
