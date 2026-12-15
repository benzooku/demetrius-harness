---
name: minimax-model-pairing
description: "Use when routing work between M4, DeepSeek and M3.1 Flash."
version: 2.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [minimax, m4, deepseek, m3.1-flash, model-pairing, advisor, reasoning-effort, tokens, delegation]
    related_skills: [minimax-adaptive-thinking, minimax-token-plan-budget, hermes-agent, advanced-delegation:model-routing]
---

# Three models, three jobs

the user's call, 2026-12-14. The pattern is Anthropic's advisor strategy: a cheap executor
drives the task end to end and consults a stronger advisor at the moments that decide
the outcome.

| role | model | route name | effort | what it does |
|---|---|---|---|---|
| advisor | `MiniMax-M4` | `advisor` | high | hard questions, planning an approach, getting unstuck, final review |
| executor | `DeepSeek-Flash` | `executor` (default) | high | coding, tests, refactors, anything complicated but manageable, everything else |
| middleware | `MiniMax-M3.1-Flash` | `middleware` | medium | benign lookups: find a website or URL, search documents, fetch and summarise a page, trivial renames |

The session model is the executor. DeepSeek-Flash runs the work; M4 is consulted, it
does not do the work; M3.1 Flash never designs, debugs or writes code that matters.

## When to Use

- You are about to dispatch a subagent and have to pick a route.
- A task is stuck, or the approach is not settled, or you are about to declare done on
  something that lands on `development`.
- You are about to spend tokens finding the right website or document.
- Model spend looks wrong for the work being done.

## The advisor rules (Anthropic's pattern)

- The executor runs the task end to end and calls the advisor mid-run. Frontier
  reasoning applies only at the moments the executor needs it, so the run stays at
  executor cost.
- Consult at four moments: before committing to an approach on hard work, when stuck
  on a recurring failure, before declaring a task complete, and for the hard questions
  nobody else can answer.
- The advisor reads the whole conversation and returns a plan, a correction or a stop
  signal. It never calls tools and never produces user-facing output.
- The advisor must rank at or above the executor. M4 over DeepSeek-Flash qualifies.
- Subagents inherit the advisor in Claude Code. Hermes has no advisor tool, so a child
  consults it by delegating one more level, which is why `delegation.max_spawn_depth`
  is 2 on this profile.

## How it maps to Hermes

There is no `advisor` tool. The consultation is a `delegate_task` child on the
`advisor` route, carrying the full context:

```
delegate_task(tasks=[{
  "goal": "I am stuck on X. Here is the full context, what I tried, and the exact
           failure. Give me a plan or a correction. Do not edit files.",
  "option": "advisor"
}])
```

Give the advisor the transcript conclusions, not a summary of a summary. It has no
memory of the session and no tools, so the brief carries everything.

**Middleware is for lookups, not for thinking.** The cheapest use is web search: send
`middleware` to find the right URL and return it with a two-line summary, then extract
or read the page yourself. That keeps the search loop off the executor's context.

**Never let a child commit.** It cannot close tracked work, and committer identity
drifts in a child shell. Take the report, verify the artifact, commit yourself.

## Where the policy lives (and does not)

Model choice is a host-level routing decision: it belongs in this skill and in the
profile's `config.yaml`. It does **not** belong in a project's dispatch prompts,
cron prompts, or project skills (blackgem or otherwise). the user's rule: when and how
to use which model must not be written into blackgem prompts at all, so a future
model switch needs no edit to any project file.

- Do not edit, and do not leave behind, lines like "the reviewer runs on M4",
  "M3.1 Flash codes", "pass `option: advisor`", or "children inherit the parent's
  model" in a project SKILL.md, a `cron/prompts/*.txt`, a `jobs.json` prompt, or
  the project notes. Project skills point at `minimax-model-pairing` and stop there.
- A cron prompt lives in two places: the `cron/prompts/*.txt` file and the inline
  `prompt` string in `cron/jobs.json`. Grep both, or your edit only half-lands.
- A profile has its own copy of the installed skills (`~/.hermes/skills/` for the
  default profile, `~/.hermes/profiles/<name>/skills/` for the rest). A rule about
  what project skills may say has to land in every copy where the text exists.
- Historical records (a spine's review-round history, an FW entry, a dated log line)
  are records of what ran, not directives. Leave them unless asked.
- The runtime's own `delegate_task` description still says "Children inherit the
  parent model unless pinned via delegation.provider / delegation.model". In
  `model_map` mode that is false: a task with no `option` runs the mode's default
  (`executor`), never the parent's model. Trust the config, not the tool blurb.

### Sweeping model names out of a project's files

A "remove the model guidance from X" request is a text sweep across EVERY copy,
and each copy is a separate place to forget:

- the project skills in this profile and in the default profile
  (`~/.hermes/profiles/<p>/skills/`, `~/.hermes/skills/`);
- `cron/prompts/*.txt` AND the inline `prompt` in `cron/jobs.json` — the prompt
  is a single JSON string there, so load the JSON in python and print only the
  matched keyword set per job; grepping the raw file floods the output with one
  job's whole prompt;
- the project's notes file and any dated doc the cron prompt reads.

Grep with word boundaries and name the models explicitly:
`grep -rnwE 'MiniMax|DeepSeek|M4|M3\.1|M2\.x|model_map|delegation\.(model|provider)'`.
A bare `model` matches data-model, Ecto schema prose and "model-readable";
`flash` matches Phoenix `<.flash_group>`; `option` matches ordinary options.
Those false positives cost a round of triage on a tree you are not editing.

Leave historical records (spine review-round history, closed FW entries, dated
log lines) alone unless asked — they record what ran, they are not directives.

## Config on this host (profile `hermes2`)

```yaml
model:
  default: DeepSeek-Flash
  provider: minimax
  base_url: https://api.minimax.io/anthropic
  api_mode: anthropic_messages
delegation:
  backend: model_map
  max_spawn_depth: 2
  backends:
    model_map:
      default: executor
      options:   # order is the ladder, cheapest first; no base_url, see the trap below
        - {name: middleware, provider: minimax, model: MiniMax-M3.1-Flash, reasoning_effort: medium}
        - {name: executor,   provider: minimax, model: DeepSeek-Flash,     reasoning_effort: high}
        - {name: advisor,    provider: minimax, model: MiniMax-M4,         reasoning_effort: high}
model_aliases:
  m4:       {model: MiniMax-M4,     provider: minimax, key_env: MINIMAX_API_KEY}
  deepseek: {model: DeepSeek-Flash, provider: minimax, key_env: MINIMAX_API_KEY}
```

In `model_map` mode `delegation.model` and `delegation.provider` are INACTIVE. A task
that names no `option` runs the mode's default, which is `executor`. Flipping
`delegation.model` to pin a reviewer does nothing any more; pass `option: advisor`.

- **Never name a `base_url` in an alias or a model route.** It resolves the route to
  `provider=custom`, which skips the MiniMax provider plugin entirely. The routes above
  carry only provider, model and effort and inherit the session's endpoint; a real
  dispatch on them logs `provider=minimax base_url=https://api.minimax.io/anthropic`.
- **Route changes apply to NEW sessions**: the `option` enum is built when a session starts.

## Traps

- **A top-level `option` is silently ignored; the child still runs `executor`.**
  `option` is a key of the TASK dict (`tasks=[{"goal": ..., "option": "advisor"}]`),
  not an argument of `delegate_task`. A top-level one comes back as
  `_warning: "option: not a parameter of delegate_task and was probably ignored"`
  on the dispatch result and the child takes the default route. Read the
  `_warning` key in the dispatch response and the completion's `Model:` line:
  a reviewer that had to be `advisor` and silently ran on `executor` is the
  failure this causes, and the only sign is the warning line plus the model
  name you have to look for.
- **Effort on DeepSeek-Flash needs the gate patch.** The adaptive gate
  (`_MINIMAX_ADAPTIVE_MODEL_PREFIXES` in `agent/anthropic_endpoints.py`) carries
  `deepseek-flash` only while the local patch is applied, and `hermes update` clobbers
  it. Without the entry Hermes sends legacy `budget_tokens`, which DeepSeek accepts and
  ignores: measured flat at 725/702/758 thinking tokens across budgets of
  200/2000/16000. With the adaptive shape the knob binds: low 390/456 vs max 788/845 on
  the same three-box puzzle. Probe, do not grep:
  `_model_name_is_minimax_adaptive("DeepSeek-Flash")` must be True. An `ImportError`
  there means the whole gate is gone from the tree, not just this prefix; the
  `minimax-adaptive-thinking` skill carries the re-author procedure for that case.
- **M3.1 Flash at `effort: low` returns empty text on this host.** The middleware floor
  is `medium`. Do not port a guide's `low` rows literally.
- **M4 effort is wired but barely moves its cost** (medians 4630 vs 4366 reasoning
  tokens low vs high). Context length and step count are the levers on M4.
- **DeepSeek-Flash CAN disable thinking, M3.1 and M4 cannot.** The gate's explicit-off
  path sends `effort: low`, not off, so an off request on DeepSeek still thinks a
  little.
- **The gate matches on model id only.** A `deepseek-flash` id pointed at DeepSeek's own
  endpoint now also gets the adaptive shape. No DeepSeek key is configured here, so
  nothing on this host changes.
- **DeepSeek-Flash is not in the picker catalog** (`_MINIMAX_MODELS`). The `deepseek`
  alias is the route to it, the same way `m4` is for M4.
- **`model_overrides` is per profile, and a profile that never had the block is easy
  to miss.** A profile that runs M4 or DeepSeek-Flash without its own block gets the
  204,800 family catch-all, the model answers normally, and the compression trigger
  fires far too early. Every profile that runs them needs both entries:
  `{"minimax": {"MiniMax-M4": {"context_window": 1000000, ...}, "DeepSeek-Flash":
  {"context_window": 1000000, ...}}}`. Setting a leaf dotted key
  (`hermes -p <p> config set model_overrides.minimax.DeepSeek-Flash.context_window
  1000000`) merges and keeps siblings; assigning the whole dict with `config set` REPLACES
  the section, so only do that with the complete set.
- **Copy the whole `model:` block, not just `default:`.** A profile cloned before
  DeepSeek-Flash was the default lacks `api_mode: anthropic_messages` (and the
  DeepSeek-Flash overrides). On the MiniMax Anthropic route the wire mode is detected
  from `base_url`, so the switch can look fine and still go out on the wrong wire — set
  `model.default`, `model.api_mode: anthropic_messages`, and the `model_overrides` entry.
  Prove it with a one-word turn: `hermes -p <profile> chat -q "Reply with exactly: pong"`
  and read the response, not the YAML.
- **Switching models in place costs a full context recompute.** The cache is bound to
  model AND effort. Prefer a child over a mid-run switch; when the context is already
  long, start a new session from a handoff brief.
- **Each subagent costs credits.** Context isolation is the point, not splitting for
  its own sake.
- **DeepSeek-Flash is capable on real blackgem fixes at `effort: high`.** Measured on
  a 7-finding FW-068 round-6 fix task: 6 of 7 findings landed in atomic commits with
  revert-verified tests, each fix root-caused at the right layer (guard placement,
  changeset validation, exception struct construction), author identity correct. It
  hit the ~100 tool-call PER-TURN cap mid-finding-7 and left the tree non-compiling.
  The limit is the dispatch bundle size (split above ~4 findings per leaf child), not
  the model. See `dispatcher-absorbs-closeout` for the absorption moves.

## Verifying

```bash
HERMES_HOME=~/.hermes/profiles/hermes2 hermes delegation config --show
python3 ~/.hermes/profiles/hermes2/plugins/advanced-delegation/skills/model-routing/scripts/route_ledger.py ladder
```

A real dispatch reports the route it ran on, which is the only proof that counts:

```
{"backend": "model_map", "label": "middleware", "provider": "minimax",
 "model": "MiniMax-M3.1-Flash", "reasoning_effort": "medium", "service_tier": "normal"}
```

**After the fact, the manifest is the record.** Each delegation writes
`~/.hermes/profiles/<profile>/cache/delegation/live/<delegation_id>/manifest.json`
(`delegation_id`, `started`, `model`, `provider`, per-task `status`); the
completion line also carries `Model:`. Chat history does not carry the route,
so read the manifest to answer "which model ran which delegation" or "how often
was X asked". To walk them all:

```bash
for d in ~/.hermes/profiles/hermes2/cache/delegation/live/deleg_*; do
  python3 -c "import json; m=json.load(open('$d/manifest.json')); print(m['delegation_id'], m['started'], m['model'], m.get('provider'))"
done | sort -k2
```

**You cannot prove a route from the session that just configured it.** The `option`
enum is pinned when a session is built, so a session that started before the config
change has no `option` parameter at all and its dispatch would quietly take the old
path. Prove it from a fresh subprocess, which builds the schema from the new config:

```bash
HERMES_HOME=<profile> hermes chat -q "Call delegate_task once with one task: goal
'Reply with exactly ROUTE_OK', option 'middleware'. Then report the child's route
field verbatim."
```

Keep that probe's task trivial: it exists to read the route back, not to do work.

Switching a profile's default model is a three-step check: the context window resolves
under the TARGET profile's `HERMES_HOME`, the wire shape carries `output_config.effort`,
and a real turn logs `model=<id> provider=minimax`. Step 3 alone passes on a mis-sized
window too.
