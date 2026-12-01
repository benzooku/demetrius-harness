# Verification-spiral fix - handoff (2026-11-29 23:10)

## WHAT WORKS NOW (verified live in a real `hermes -z` session)

### 1. The unbounded mandate is gone from the prompt
`agent.execution_guidance` in ~/.hermes/config.yaml is now a LIST that omits
"minimax". The list is a case-insensitive model-substring match, so every other
model still gets OPENAI_MODEL_EXECUTION_GUIDANCE and minimax does not.

Removed for minimax:
- "Keep calling tools until: (1) the task is complete, AND (2) you have verified the result."
- "Do not stop early when another tool call would materially improve the result."
- the whole <verification> checklist and <tool_persistence> block
- also lost: <mandatory_tool_use>, <act_dont_ask>, <prerequisite_checks>,
  <external_state_verification>, <literal_preservation>, <missing_context>
  (those are in the SAME block - they are now covered by SOUL.md + the
  tool_use_enforcement block instead. Re-add any that matter.)

Verified in the persisted prompt of a live session:
  "you have verified the result" -> ABSENT
  "# Execution discipline"       -> ABSENT
  "## Pace"                      -> PRESENT

### 2. Hermes' native loop guardrail now HALTS instead of warning
`tool_loop_guardrails.hard_stop_enabled` was `false` on this box, so every
identical-call streak only produced a warning and the loop ran to the budget.
Now:
  hard_stop_enabled: true
  warn_after:       exact_failure 2, same_tool_failure 3, idempotent_no_progress 2
  hard_stop_after:  exact_failure 4, same_tool_failure 6, idempotent_no_progress 4
  loop_caps:        max_web_searches 12, max_subagents 12

Mechanism (agent/tool_guardrails.py):
- observe_call() tracks consecutive identical (tool,args,result).
- at count >= no_progress_block_after (4) with hard_stop_enabled it sets
  _halt_decision.
- agent/turn_tool_round.py:179 consumes it: _turn_exit_reason="guardrail_halt",
  the turn breaks, and the agent emits a controlled halt response.

Live proof - session local-... persisted:
  "Tool loop hard stop: identical_call_streak_halt; count=4; Stopped terminal:
   the same call with identical arguments returned the same result 4 times in a row."
The model then said it stopped retrying and asked how to proceed.

Note: `terminal` is in FAILURE_TOLERANT_TOOL_NAMES, so a run of DIFFERENT
failing commands warns but never halts. Only an identical-args streak halts.

### 3. SOUL.md carries the replacement rules
~/.hermes/SOUL.md "## Pace" section now has:
- the original two-checks-max rules
- "### Tool-level rules": don't re-read a file you just wrote, don't re-run a
  command whose output you already have, don't re-run the same build/test more
  than a couple of times, don't poll background tasks
- "### Stopping": Anthropic's own stop wording - "When the work asked for is
  done and its checks pass, stop and report. Do not start extra rounds of
  review or hardening on your own... If no real check can run, say which one
  you did not run and why."

## WHAT DID NOT WORK (do not redo this)

### The verification-budget plugin: built, unit-tested, but NEVER LOADED
~/.hermes/plugins/verification-budget/ (plugin.yaml + __init__.py, ~440 lines)
implements three layers: prompt rewrite via llm_request middleware, redundant
read/command blocks via pre_tool_call, and a per-turn tool budget (40 calls /
8 builds). All 15 unit tests pass and the real dispatch path calls back into it
correctly.

But in live sessions it does NOTHING. Proof: persisted system prompts of every
session after it was written still contain the unmodified mandate
(rewritten=False for all). The plugin manager loads it in a fresh python
process (probe shows 'vb enabled: True, pre_tool_call subs: 3, mid subs: 1')
but the live agent process never registers the hooks.

Suspected cause: the plugin's llm_request middleware path never fires for the
Anthropic-compatible transport used by minimax; and/or the long-lived agent
process discovered plugins before the plugin existed.
It is now REMOVED from plugins.enabled so it cannot half-apply. The code is
kept on disk in case the loading path is ever fixed.
Debug logging was removed from it.

### `hermes -z` and plugin discovery
`hermes -z` suppresses plugin discovery entirely (no "Plugin discovery
complete" line in agent.log). hermes_cli/main.py:1759-1760 sets
ignore_user_config when safe_mode; agent/managed_worker.py:143 binds a safe
worker policy with ignore_user_config=True.
The desktop app is a different path and DOES call discover_plugins()
(gateway/run_startup.py:1081).

### Restarting the dashboard
hermes-dashboard.service (pid 1611776, running since Nov 21) needs a restart to
pick up any new plugin. `sudo systemctl restart` is needed and sudo is blocked
(no new privileges) in this container. No HTTP restart endpoint exists.
The unit also has a pending update restart.
The config fixes above do NOT need a restart: agent.execution_guidance and
tool_loop_guardrails are read per agent init, and the live `-z` test above
proves they took effect.

## THE FORENSICS (from state.db, 21 days)
- ~232K messages. Worst desktop session: 448 tool calls.
- terminal = 70-80% of all tool calls. batch_sizes={1: 968} -> no parallelism.
- One session: 300 build-class commands, longest consecutive run 22.
- "let me check" phrasing is RARE in stored text. The loop is TOOL VOLUME, not
  narration. That is why prompt-only fixes underdeliver.
- Hermes' own no-progress guardrail was blind: terminal is in
  PROGRESS_RESET_TOOL_NAMES and excluded from idempotent detection, so every
  build reset the counter. hard_stop_enabled=False on interactive made it
  advisory only.
- Correction: this session's own prompt hash had act-dont-verify=False, so the
  earlier "prompt-only already failed" claim was WRONG - the skill was added
  after that session's prompt was built.

## RESEARCH
- ~/.hermes/cache/scratch/research_playbook.md
- ~/.hermes/cache/delegation/live/deleg_b1b44585/task-0.log
- ~/.hermes/cache/delegation/live/deleg_a5844d50/task-0.log

Key sources:
- Anthropic Opus 5 guide: "remove [explicit verification instructions], they
  cause over-verification" https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5
- Anthropic Sonnet 5.5 guide: stop-condition wording, "say which one you did
  not run", "don't launch reviewer subagents" (-1/3 cost)
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-5
- Claude Code tool description: "Do NOT re-read a file you just edited to
  verify" - tool-level, not prompt-level
- Hermes guardrails: agent/tool_guardrails.py, tool_loop_guardrails config
- OpenRouter doomLoop: 314 -> 64 tool calls with a fingerprint ladder
- arXiv 2502.08235 "Danger of Overthinking" (Cuadron et al., Berkeley/Stanford):
  Analysis Paralysis / Rogue Actions / Premature Disengagement
- arXiv 2508.02178 "Reconsidering Overthinking": internal vs external redundancy;
  external redundancy is cheap to cut
- arXiv 2311.08596 "Are You Sure?": false-positive verification flips 46% of
  correct answers, -17 points accuracy
- arXiv 2310.01798 "LLMs Cannot Self-Correct Reasoning Yet" (ICLR 2024)
- arXiv 2609.33315 AgentLoop: -88% tokens, -77% service calls via state-driven
  loop control
- NOTE: arXiv 2608.21377 was WITHDRAWN - do not cite.

## FINAL STATE (23:20) - the four lost sub-blocks were restored

Removing OPENAI_MODEL_EXECUTION_GUIDANCE for minimax also removed four good
sub-blocks. They are now restored in ~/.hermes/SOUL.md as "### Ground rules":
- mandatory_tool_use (arithmetic, hashes, date, system state, file contents,
  git, current facts -> always a tool) + "memory describes the USER not the machine"
- missing_context (do not guess, look it up or ask)
- literal_preservation (preserve identifiers exactly, a failed lookup does not
  mean the token is wrong)
- hard-counts rule (a stated total is a claim; re-fetch if the enumeration
  disagrees)

NOT restored (deliberately):
- <tool_persistence> - this was the spiral driver
- <verification> checklist - unbounded "every criterion is verified"
- <prerequisite_checks> - "check prerequisites first" reads as "more checks"
- <act_dont_ask> - largely redundant with the act_dont-verify skill and SOUL.md

The external-write read-back rule was NOT missing: the act-dont-verify skill
already carries "One read-back for a write with side effects (file, commit,
post, order). If the tool returned success, trust it."

Live prompt after the restore: 45920 chars (was 44692, +1228). All restored
probes PRESENT, "you have verified the result" still ABSENT.

## NEXT STEPS IF MORE TIME
1. The per-turn tool budget (40 calls / 8 builds) is NOT enforced anywhere.
   The plugin that had it never loads. A native option would be
   agent.max_turns (currently 600) or a smaller loop_caps for terminal.
   agent.max_turns is the closest native equivalent of a hard budget.
2. Consider agent.tool_use_enforcement: true for minimax - that block says
   "Keep working until the task is actually complete" which is also unbounded.
   Currently minimax is NOT in TOOL_USE_ENFORCEMENT_MODELS so it does not get
   it. Leave it off.
3. skill principle-prove-it-works has disable-model-invocation: true, so it
   only fires when the user asks. No conflict with the Pace rules.

## 2026-11-29 ~23:5x: minimax M3.1 effort patch restored after `hermes update`

the user restarted the gateway after the update and asked to unstash the minimax
reasoning-knob changes. What was actually there:

- `git stash list` had ONE entry: `hermes-update-autostash-20261129-222337`
  on branch `local/minimax-m31-adaptive-effort`.
- That stash's content was NOT the minimax work. It was cron/gateway routing
  (`has_credential_platform` in cron/scheduler_preflight.py,
  cron/scheduler_provider.py, gateway/run.py).
- Upstream had ALREADY landed that routing fix, with an extra `owned`
  parameter the stash did not have. Popping the stash would have conflicted
  and duplicated it. Dropped it, tagged the stash commit as
  `stash-backup-20261129` so it stays recoverable.
- The REAL minimax work was in the 7 branch commits, which `git cherry` showed
  were NOT in the post-update HEAD. The update had overwritten it:
  `output_config` was gone from agent/anthropic_endpoints.py and the minimax
  provider had lost its effort handling.

### What I did
Rebuilt the patch as `git diff <merge-base> local/minimax-m31-adaptive-effort`
over agent/, plugins/model-providers/minimax/, tests/ and
website/docs/user-guide/configuration.md, applied it with `git apply --3way`
onto the post-update tree (a428f5344f). ONE conflict: anthropic_adapter.py
needed BOTH imports (upstream added tool_history_as_text, the patch adds
requested_effort). Also had to apply gateway/run.py's
("skills", "auto_load") cache-busting key, which the patch's pathspec had
excluded while its TEST was included - that was the one new test failure.

Landed on new branch `local/minimax-m31-adaptive-effort-v2`, commit
3175e409fa, author Your Name <you@example.com>.

### Verified working
  _model_name_is_minimax_adaptive: M3.1 True, M3.1-Flash True,
    M3 False, M3.10 False (version lookalike correctly rejected)
  _thinking_kwargs(MiniMax-M3.1-Flash):
    effort=medium -> {'thinking': {'type':'adaptive','display':'summarized'},
                      'output_config': {'effort':'medium'}}
    enabled=False -> effort mapped to 'low' (M3.1 cannot disable thinking)
  config agent.reasoning_effort: medium -> reaches output_config.effort
  cache-busting signature: skills.auto_load change busts the cached agent

### Test caveat
tests/agent/test_minimax_provider.py + test_minimax_profile.py: 26 passed.
2 failures are the home-I/O guard reading the REAL ~/.hermes
(guard artifact, reproduces identically on unpatched HEAD).
tests/gateway/test_agent_cache.py: 32-33 failures BOTH before and after the
patch - the whole file trips that same guard on this host. The
auto_load cache-busting behaviour was verified by calling
GatewayRunner._extract_cache_busting_config directly instead.

### IMPORTANT for the next session
The branch `local/minimax-m31-adaptive-effort-v2` is now the live checkout
state. `hermes update` will overwrite this again the same way - re-apply
this delta after every update. The old branch
`local/minimax-m31-adaptive-effort` still holds the pre-update commits.
