---
name: minimax-model-pairing
description: "Use when splitting work between M4 and M3.1 Flash."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [minimax, m4, m3.1-flash, model-pairing, reasoning-effort, tokens, delegation]
    related_skills: [minimax-adaptive-thinking, minimax-token-plan-budget, hermes-agent]
---

# Pairing MiniMax M4 with M3.1 Flash

Source: MiniMax's own Model Pairing Guide, fetched 2026-12-03
(https://platform.minimax.io/docs/m-plan/model-pairing-guide). The guide is written
for **MiniMax Code**, not Hermes. The logic transfers; the UI does not. Full German
write-up in the vault: `~/vault/coding/ai-token-plans/Model-Pairing-Guide.md`.

## When to Use

- A task has a thinking part and a doing part, and you are deciding which model runs which.
- M Plan credits run out early and the session log shows long runs on the expensive model.
- You are about to switch models or reasoning level mid-task.
- You want M4 to review work M3.1 Flash produced.

## The split

M4 thinks and reviews. M3.1 Flash looks up and builds.

| Stage | Model | Effort |
|---|---|---|
| Settle the approach, weigh trade-offs | M4 | high / max |
| Hard bug, flaky failure | M4 | max |
| Find callers, read logs, locate tests | M3.1 Flash, subagent | medium (see trap) |
| Implement a settled plan plus tests | M3.1 Flash | medium / high |
| Small config or single-file change | M3.1 Flash | medium |
| Pre-commit review | M4, fresh session | high / max |
| Scheduled / batch work | M3.1 Flash | medium |

The effort column is live for M3.1 Flash and, for M4, names the intent rather than a
setting that currently changes its spend. See the trap below.

## Why switching is expensive

The cache is bound to **both** the model and the reasoning level. Switch either one and
the next request recomputes the full context. A task runs dozens of steps, so the
savings from a cheap model per step are real, but one switch costs a full recompute and
the cost grows with context length.

- One switch per stage is usually worth it. Plan on M4, then switch to Flash once.
- Switching back and forth mid-run is not. In the second half of a run the context is
  hundreds of thousands of tokens; every return to M4 pays a recompute plus M4 prices.
- Same for effort: change it at a stage boundary, not repeatedly mid-run.
- When the context is already long, do not switch in place. Start a new session from a
  handoff brief. The new model needs the conclusions, not the whole discussion.

## Escalation ladder

Start cheap, go up one rung only when the result is not good enough:

1. M3.1 Flash, medium. Default for everyday work.
2. M3.1 Flash, high / max. Result too thin or edge cases missed. Raise effort first.
3. M4, high / max. Same ground reworked again, or the task needs cross-module trade-offs.
   With a long context, hand off to a new session first, then switch.

It runs the other way too: once M4 has settled the approach, hand execution to Flash.
If only a few small fixes remain, finish them on M4. Switching for that costs more than
it saves.

## Handoff brief

The cheap alternative to an in-place model switch. Ask the current model:

> Write the current conclusions up as a handoff brief: goal, agreed approach, change
> scope, acceptance criteria.

Then start a new session, pick the model and effort there, paste the brief, and give the
order. Use the same brief plus the diff and test results when M4 does the final review.

In Hermes this is `/new` with the brief as the first message, or a `delegate_task` child
whose context carries the brief.

## Hermes mapping

| MiniMax Code | Hermes |
|---|---|
| Model selector | `model.default`, or `-m` / `/model <alias>` |
| Reasoning level | `agent.reasoning_effort`, `--reasoning`, `/reasoning` |
| Flash subagent for lookup | `delegate_task`, model pinned via `delegation.model` |
| Review in a new session | independent reviewer subagent, own context |
| Cross-session handoff | `/new` plus brief |
| Advisor, Side Chat, Fork, Compact model, `/goal budget` | no equivalent |

Hermes is structurally poorer in exactly one place: the **advisor**, which lets one
session consult a second model without switching. Hermes pays with a handoff or a
subagent instead. Everything else is a rename.

## M4 facts (docs, 2026-12-03)

- Flagship, 2.74T parameters, natively multimodal, 1M context, built for long-horizon coding.
- Available on **every** paid M Plan tier.
- **Thinking is always on and cannot be disabled.** Levels: `low`, `medium`, `high`,
  `xhigh`, `max`. The API defaults to `max` when effort is omitted. Never send `none`
  or `minimal`.
- The docs' "defaults to `max`" is not a cost lever you can act on: effort reaches M4
  through Hermes now, but the API did not separate reasoning tokens by level when
  measured. See the trap below before planning spend around M4 effort levels.

Verified on this host 2026-12-03: M4 answers on **both** routes, the OpenAI
`/v1` chat_completions route and the Anthropic `/anthropic` route. The empty-text
failure on the Anthropic route is M3/M2.x-specific, not M4.

## Config on this host

M4 is absent from the models.dev catalog, so Hermes had no context window for it. Both
gaps are closed in `~/.hermes/profiles/hermes2/config.yaml` — and in EVERY other
profile that uses M4, because `model_overrides` is per profile (see below):

```yaml
model_aliases:
  m4:
    model: MiniMax-M4
    provider: minimax
    key_env: MINIMAX_API_KEY
model_overrides:
  minimax:
    MiniMax-M4:
      context_window: 1000000
      supports_tools: true
      supports_reasoning: true
```

`/model m4` and `-m m4` work. The alias names no `base_url` on purpose: with no
endpoint of its own it inherits the session route (the Anthropic one) and stays
on its declared provider. Naming a `base_url` there re-points it at
`provider=custom` and bypasses the provider profile's per-model wiring.

`hermes config set model_aliases.m4.model ...` warns that the key is not recognized and
suggests `model_overrides`. The warning is the key-schema guardrail, not a failure.
`model_aliases` is read by `hermes_cli/model_switch.py::_load_direct_aliases()`, and
`model_overrides` is a different section with a different schema. Both are correct here.

Set keys with `hermes config set`, never by hand-editing config.yaml.

### `model_overrides` is PER PROFILE — copy it into every profile that uses M4

The catalog has no M4 entry, so `get_model_context_length` falls back to the
`minimax` family catch-all, **204,800**. `_model_name_suggests_minimax_m3("MiniMax-M4")`
is False, so M4 does not inherit the M3 1M entry either. A profile that sets
`model.default: MiniMax-M4` WITHOUT its own `model_overrides` block therefore
runs M4 in a 204,800-token window — it answers normally, so nothing looks
broken, but the compression trigger fires at a fraction of the real window and
the plan burns cache-read on a shorter prefix than you think.

`model_overrides` lives in each profile's own `config.yaml`; nothing is
inherited from `~/.hermes/config.yaml` or from another profile. Give EVERY
profile that uses M4 the same block:

```bash
HERMES_HOME=~/.hermes/profiles/<p> hermes config set model_overrides \
  '{"minimax": {"MiniMax-M4": {"context_window": 1000000, "supports_tools": true, "supports_reasoning": true}}}'
```

`config set` on a dict section REPLACES the whole section, it does not merge.
If the target profile already has `model_overrides` entries for other models,
read them first and re-send the complete set, or you silently drop them.

### Switching a profile's default model — the three-step check

1. **The window resolves where the profile will run it** (under the TARGET
   profile's `HERMES_HOME`, not the profile you are editing from):
   ```bash
   cd ~/.hermes/hermes-agent && HERMES_HOME=~/.hermes/profiles/<p> venv/bin/python -c "
   import agent.model_metadata as mm
   print(mm.get_model_context_length('MiniMax-M4', base_url='https://api.minimax.io/anthropic', provider='minimax'))"
   ```
   1000000 = correct. 204800 = the profile is missing its `model_overrides`.
2. **The effort level binds on the wire.** Build the payload the way the
   adapter does, with the profile's own resolved config:
   ```bash
   cd ~/.hermes/hermes-agent && HERMES_HOME=~/.hermes/profiles/<p> venv/bin/python -c "
   from hermes_constants import resolve_reasoning_config
   from hermes_cli.config import load_config
   from agent.anthropic_adapter import build_anthropic_kwargs
   cfg=load_config(); rc=resolve_reasoning_config(cfg,'MiniMax-M4')
   kw=build_anthropic_kwargs(model='MiniMax-M4', messages=[{'role':'user','content':'hi'}],
       tools=None, max_tokens=4096, reasoning_config=rc,
       context_length=1000000, base_url='https://api.minimax.io/anthropic')
   print(rc, kw.get('thinking'), kw.get('output_config'))"
   ```
   Expect `{'enabled': True, 'effort': '<level>'}`, `thinking.type == 'adaptive'`,
   `output_config.effort == <level>`. `build_anthropic_kwargs` requires
   `tools` positionally — omitting it raises `TypeError`.
3. **A real turn on the real profile**:
   ```bash
   cd ~/.hermes/profiles/<p> && HERMES_HOME=~/.hermes/profiles/<p> hermes chat -q "Reply with exactly: probe"
   ```
   Then confirm in that profile's `logs/agent.log`: `conversation turn: ... model=MiniMax-M4`
   plus the `API call #N: model=MiniMax-M4` line.

Step 3 alone is not enough — it passes on a 204,800 window too. Step 1 is what
catches the mis-sized profile.

## Traps

- **`low` is not a saving on this host.** The guide recommends M3.1 Flash at `low` for
  lookup subagents and batch work. On the user's routes M3.1 Flash at `low` returns empty
  text. Use `medium` as the floor. Do not port the guide's `low` rows literally.
- **Effort is wired for M4 but does not move its cost.** The gate covers M4 now, so
  Hermes sends `reasoning_effort` on `/v1` and `output_config.effort` on `/anthropic`,
  and an explicit off clamps to `low` instead of landing on the server default. Measured
  against the live API afterwards, low and high still overlapped: medians 4630 vs 4366
  reasoning tokens, with a spread inside each arm larger than the gap between them and
  one sample hitting the output cap. Treat the M4 effort column as intent, not a saving,
  until a measurement says otherwise; context length and step count are the levers that
  actually move M4 cost. Re-measure after a provider-side change rather than reading the
  wiring as proof of effect.
- **Effort binding for M3.1 depends on a local patch** that `hermes update` clobbers.
  Probe the gate function rather than grepping for `output_config` in
  `anthropic_endpoints.py`, which reads 0 on a healthy tree. The
  `minimax-adaptive-thinking` skill has the probe script and the re-apply procedure.
- Each subagent costs credits. Context isolation is the point of a subagent, not splitting
  for its own sake.
