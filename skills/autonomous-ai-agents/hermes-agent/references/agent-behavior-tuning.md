# Stopping the agent from spiraling

The agent over-verifies, re-runs, re-reads, and never converges. It is not
narrating the spiral much — it is burning tool calls. Diagnose volume, not
words, then fix four layers in order.

## The four layers, and why the order matters

| Layer | Where | Effect |
|---|---|---|
| 1. Prompt mandate | `agent/prompt_builder.py` | removes the *reason* to keep going |
| 2. Guardrails | `tool_loop_guardrails` in config.yaml | halts a repeated call deterministically |
| 3. Budgets | `agent.max_turns`, `agent.run_budget_seconds` | bounds a runaway turn |
| 4. Stop condition | `SOUL.md`, auto-loaded skills | gives the judgment layer a positive stopping rule |

Fix 1 and 2 first. Layers 3-4 bound the damage; they do not remove the pull.

## Layer 1: the prompt mandate

`OPENAI_MODEL_EXECUTION_GUIDANCE` in `agent/prompt_builder.py` is injected
for models in `EXECUTION_GUIDANCE_MODELS`. One line in it is the spiral
engine:

```
- Keep calling tools until: (1) the task is complete, AND (2) you have verified the result.
```

A conjunction whose second operand ("verified") has no definition and no
stop condition, so the loop is unbounded by construction. The sibling
`<verification>` block reinforces it ("every named acceptance criterion is
verified — never a plausible subset").

**Scope it per model with the config gate.** `agent.execution_guidance` takes
`auto` / `true` / `false` / a list, where a list is a case-insensitive
model-name substring match. A list that omits the model strips the whole
block from that model's prompt and leaves every other model untouched:

```yaml
agent:
  execution_guidance:
    - gpt        # list = substring match; omit the model you want to exclude
    - codex
    - minimax   # <- delete this line to drop the block for minimax
```

The gate is read per agent init (`agent/system_prompt.py`), so a new session
picks it up. Every other model keeps the block.

**The list is not a deny-list, it is an allow-list, and upstream grows it.**
Upstream adds new model families to `EXECUTION_GUIDANCE_MODELS` in
`prompt_builder.py` as they benchmark them, so a model you never chose can
start receiving the mandate after an `hermes update`. When a new model
family starts behaving differently, diff that tuple against your
`execution_guidance` list before hunting anywhere else.

**Removing the block removes its good rules with it.** It carries
`<mandatory_tool_use>`, `<act_dont_ask>`, `<prerequisite_checks>`,
`<external_state_verification>`, `<literal_preservation>`, `<missing_context>`.
Restore the keepers deliberately into `SOUL.md` — do not assume a rule you
remembered is still present. See "Proving a change landed" for how to check
which survived.

## Layer 2: native guardrails

Hermes ships loop detection. On interactive surfaces it is **advisory only**
by default, so the detector warns and the loop runs to the iteration budget:

```yaml
tool_loop_guardrails:
  warnings_enabled: true
  hard_stop_enabled: true        # false = warn only; the loop still runs out
  warn_after:
    exact_failure: 2
    same_tool_failure: 3
    idempotent_no_progress: 2
  hard_stop_after:
    exact_failure: 4
    same_tool_failure: 6
    idempotent_no_progress: 4
  loop_caps:
    max_web_searches: 12
    max_subagents: 12
```

Mechanism (`agent/tool_guardrails.py`):

- `observe_call()` tracks the consecutive identical `(tool, args, result)`
  streak. At `no_progress_block_after` with `hard_stop_enabled`, it sets
  `_halt_decision`.
- `agent/turn_tool_round.py` consumes the decision: exit reason
  `guardrail_halt`, the turn breaks, and the agent emits a controlled halt
  response instead of continuing.
- `terminal` is in `FAILURE_TOLERANT_TOOL_NAMES`. A run of *different*
  failing commands warns but never halts — only an identical-args streak
  halts. Repeated identical calls of any tool do halt.
- `terminal` is also in `PROGRESS_RESET_TOOL_NAMES`, so a successful terminal
  call resets the no-progress counter. That is why a build loop evades the
  no-progress detector while the identical-streak detector still catches it.

## Layer 3: budgets

```yaml
agent:
  max_turns: 400             # iterations per TURN, not per session
  run_budget_seconds: 10800  # wall clock per turn
```

`agent.max_turns` resolves through `resolve_turn_limit` from
`CLI_CONFIG["agent"]["max_turns"]` and feeds `agent.max_iterations`. A turn
that hits it ends mid-deliverable and reports what is done — a graceful
truncation, not a crash.

`run_budget_seconds` is a **SOFT nudge, not a kill.** At 80% of the budget
Hermes appends a "run time budget nearly exhausted — stop new discovery,
produce the final deliverable" notice to the newest tool result and the
model finishes from what it has. It does not terminate the turn.

### Size the cap from the measured distribution, never from a round number

A cap is only safe if it sits above the real distribution of turn lengths on
this host. A round number chosen by intuition truncates working jobs — and the
failure is silent, because a truncated turn still reports success.

Measure first (see "Diagnosing" for the SQL), then compute the percentiles
and set the cap above p99. On this host over 21 days of real sessions (888
tool-using turns): p50=23, p75=49, p90=94, p95=128, p99=200, max=300.
`max_turns: 60` cut **19.6% of real turns** mid-work; the daily blackgem
dispatch alone spent 89 budgeted iterations in its first turn. A cap of 400
sits above every observed turn while still bounding a genuine runaway.

The tight brake on loops is layer 2, not layer 3 — do not use the budget to
do layer 2's job.

Same for wall clock: measure per-turn minutes and set `run_budget_seconds`
above the observed maximum (longest observed single turn was 136 min, so
10800s = 3h). `run_budget_seconds: 1800` (30 min) sat below p90 of real turns
and would have cut working turns short.

### Count BUDGETED iterations, not assistant messages

An assistant message whose ONLY tool was `execute_code` has its iteration
**refunded** (`agent/turn_tool_round.py`), so it does not consume the cap.
Counting assistant messages overstates budget consumption by 2-4x on
tool-heavy work: one real dispatch turn showed 587 assistant iterations but
only 156 budgeted ones. Subtract execute_code-only iterations before
comparing a turn against a cap.

### Ask what "done" looks like before choosing a cap

A cap answers "does this turn finish, or does it stop?". Two different
outcomes, and the user asks about both:

- **Budget exhausted** -> graceful truncation. The agent makes ONE extra
  toolless request asking for a summary of what it found and accomplished,
  then the turn ends. Work already on disk (commits, files) is kept; the
  remaining work is reported as not done.
- **Wall-clock budget** -> a nudge at 80%, then the model wraps up by itself.

So a long job does NOT hard-return empty at the cap, but it DOES stop early
with a partial result. If the job must complete, the fix is to split it
across turns or raise the cap — not to accept a truncated deliverable.

## Layer 4: the stop condition

`SOUL.md` and skills listed in `skills.auto_load` carry the replacement
rule. Give a *positive* stopping condition plus the escape valve "if no real
check can run, say which one you did not run and why" — that converts an
unbounded verify-everything demand into a finite, disclosable obligation.
A negative rule ("don't over-verify") sitting next to an existing positive
mandate loses.

## Diagnosing: is it actually a spiral?

The narration rarely says "let me check". The volume does. Query
`~/.hermes/state.db`:

```sql
-- tool mix per session
select tool_name, count(*) from messages
where session_id='<id>' group by tool_name order by 2 desc;

-- worst sessions by tool calls
select id, source, message_count, tool_call_count, api_call_count
from sessions where started_at > strftime('%s','now')-21*86400
order by tool_call_count desc limit 10;
```

Three signatures separate a spiral from hard work:

1. One tool dominates (terminal at 70-80% of calls).
2. No parallelism — every assistant turn requests one tool.
3. A long consecutive run of the same command shape.

`scripts/agent-behavior-audit.py` computes all three across recent sessions
and prints the offenders. Run it before changing anything.

## Proving a change landed

A config write is not evidence. The rendered system prompt is persisted per
session hash, so you can assert on the exact text a live session received:

```python
import sqlite3
con = sqlite3.connect("file:~/.hermes/state.db?mode=ro", uri=True)
h = con.execute("select system_prompt_hash from sessions "
                "order by started_at desc limit 1").fetchone()[0]
p = con.execute("select prompt from system_prompts where hash=?", (h,)).fetchone()[0]
assert "you have verified the result" not in p   # mandate gone
assert "## Pace" in p                            # replacement present
```

To prove a guardrail, provoke it and read the transcript back:

```python
h = con.execute("select content from messages where session_id=? "
                "and content like '%Tool loop hard stop%' limit 1", (sid,)).fetchone()
```

The marker to look for is `Tool loop hard stop: identical_call_streak_halt;
count=N`.

For a prompt-level change, run a real one-shot, then assert on the newest
session's persisted prompt. For a config-level change that needs a
restart (plugins), see `references/troubleshooting.md` — plugin discovery is
cached per process, and the serving process must be force-rescanned.

## Pitfalls

- **Reach for config.yaml, not a plugin, to change agent behavior.** Config
  and `SOUL.md` are read per agent init and survive `hermes update`. A
  plugin hook registers at discovery time in the process that discovers it,
  and a long-lived serving process that discovered before your change never
  sees it. Unit tests on the plugin prove the code works, not that the live
  agent calls it — assert on the persisted prompt instead.
- **Check which sub-blocks survived a block removal** by grepping the
  persisted prompt for each block's marker string. Reading the config tells
  you what you set, not what the model received.
- **Verify a limit's code path actually runs in the serving process — and
  check the profile that serves you.** A config block no running code reads
  is not a brake: before believing a limit is enforced, confirm the code path
  that consumes the key runs in the live process. The `verification-budget`
  plugin IS loaded in the hermes2 profile and enforces
  `verification_budget.max_tool_calls_per_turn`: it hard-blocks the turn
  mid-work at the configured value ("Blocked by verification-budget: this
  turn has already made N tool calls (budget N)"). It reads the raw config
  dict via `load_config_readonly`, so raise it with
  `hermes config set verification_budget.max_tool_calls_per_turn N` — the CLI
  prints "'...' is not a recognized config key — it was saved anyway" because
  the key is not in the defaults schema, and that warning is cosmetic for a
  plugin-read key. The hooks do not register in every profile; check the
  profile's own config before assuming the block is inert or enforced. The
  other brakes that fire are `agent.execution_guidance` (strips the mandate
  from the prompt) and `tool_loop_guardrails.hard_stop_enabled: true`. A key
  that nothing reads looks exactly like a working limit until you assert on
  a live session.
- **A run of different failing commands never halts**, only identical args
  do. If the spiral varies its command, layer 2 will not catch it; layer 3
  (budgets) is the backstop.
- **`max_turns` is per turn.** Long sessions need no change; a single turn
  that runs 300 commands does.
- **A config change does not alter the current session's cached prompt.**
  Assert on a NEW session's prompt, never the one you are typing in.
- **Do not diagnose from the assistant's narration.** "Let me check" is rare
  in stored text. Count calls.
- **Removing the verification mandate can cost correctness, and the
  literature does not settle it for your model.** The "no quality loss" result
  is measured on Claude Opus 5 / Sonnet 5.5, which self-correct well. It does
  not transfer automatically to a different model. PROBE the behaviour
  instead of asserting it: give the model code with a bug and a green-but-hollow
  test, and check whether it still catches them with the mandate removed. If it
  stops catching real defects, re-add a BOUNDED version ("verify the thing
  that would hurt if wrong"), not the unbounded original.
- **A truncation looks like success.** A turn cut off by the iteration cap
  still reports "done" in its final message. Compare a turn's budgeted
  iteration count against the cap to know whether it finished or was cut, and
  read the final message for the "reached maximum iterations" shape.
- **A long job that ends in "I stopped retrying because I kept running X N
  times" has FAILED, not finished.** That is the guardrail (or the model)
  breaking the work, and it is a quality bug, not a speed one. A dispatched
  job whose final response is a tool-loop notice delivered an empty report.
  Judge a job run by whether it produced its deliverable, not by whether it
  exited cleanly.

## Research behind this

- Anthropic's Opus 5 prompting guide: explicit verification instructions
  ("include a final verification step", "use a subagent to verify") cause
  over-verification on a model that already self-corrects, and removing them
  reduces wasted tokens with no quality loss. The same guidance calls out
  legacy harness scaffolding that adds separate verification steps — which is
  exactly what a prompt block of this shape is.
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5
- Anthropic's Sonnet 5.5 guide gives the replacement stop condition, and
  reports it stopped reviewer-subagent launches and cut session cost by about
  a third at no quality change.
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-5
- Loop detection as a framework feature, not a prompt rule: OpenRouter's
  `doomLoop` fingerprints calls and ladders observe -> block -> stop
  (314 -> 64 tool calls measured);
  https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/
- oh-my-pi normalizes call args (digits, paths, cursor-like args treated as
  progress) before fingerprinting;
  https://raw.githubusercontent.com/can1357/oh-my-pi/main/packages/ai/src/utils/tool-call-loop-guard.ts
- Overthinking correlates with lower performance and reasoning models
  overthink more: arXiv 2502.08235.
- Redundancy splits into internal (accuracy-sensitive) and external (cheap to
  cut); post-answer re-checking is the external kind: arXiv 2508.02178.
- False-positive verification flips correct answers 46% of the time, at -17
  points accuracy: arXiv 2311.08596.
- Self-correction without reliable external feedback tends to degrade:
  arXiv 2310.01798.
- State-driven loop control reports -88% tokens and -77% service calls:
  arXiv 2609.33315.
- Tool-level rules beat prompt-level ones because they sit adjacent to the
  call: Claude Code ships "Do NOT re-read a file you just edited to verify"
  in the Read tool's description, and "do not poll" in the Bash prompt.
