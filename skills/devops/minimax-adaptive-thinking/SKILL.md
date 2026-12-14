---
name: minimax-adaptive-thinking
version: 1.0.0
author: Hermes Agent
license: MIT
description: "Control MiniMax M3/M3.1 thinking depth natively."
metadata:
  hermes:
    tags: [minimax, reasoning-effort, thinking, cron, tokens, plugin]
    related_skills: [hermes-cron-jobs]
---

# MiniMax adaptive thinking: effort only binds natively

## When to Use

- A MiniMax M3 / M3.1 / M2.5+ model is configured as the main or cron model and
  `reasoning_effort` seems to have no effect on token spend.
- Token-plan quota is being drained by cron jobs and you need to know whether
  thinking depth is actually controllable.
- You are asked to set "thinking level" / reasoning effort for MiniMax and need
  to know which wire shape actually binds.
- Debugging why MiniMax calls burn `max_tokens` of thinking and return no answer.

## The core fact (still true)

MiniMax M3.x / M2.5+ on the Anthropic-compatible endpoint
(`https://api.minimax.io/anthropic`) **ignores the legacy
`thinking={"type":"enabled","budget_tokens":N}` shape**. N does not cap thinking.

Measured on MiniMax-M3.1-Flash (2026-10-22, identical prompt, 2-3 samples,
`usage.output_tokens_details.thinking_tokens`):

| shape | median thinking tokens | answered? |
|---|---|---|
| legacy budget_tokens=4000 | 14,447 | **no** |
| legacy budget_tokens=16000 | 15,422 | **no** |
| adaptive effort=low | 4,324 | yes |
| adaptive effort=medium | 7,152 | yes |
| adaptive effort=high | 8,618 | yes |
| adaptive effort=xhigh | 13,393 | yes |

Legacy budget 4000 vs 16000 = **1.07x** (flat -> ignored). Adaptive low vs high
= **1.99x** (binds). The legacy shape also burned the entire output budget on
thinking and produced **no answer at all**.

So on the legacy path every MiniMax call thinks until it hits `max_tokens`.
`reasoning_effort` is effectively a no-op there.

**The legacy shape's failure mode depends on the task, which is why it goes
unnoticed.** On a prompt short enough to finish inside the budget it returns
HTTP 200 with a normal answer and the thinking looks plausible — only the
budget is dead. On a prompt long enough to saturate the output budget it burns
everything on thinking and answers nothing. The table above shows the
saturating case; a short probe shows the silent case. Never conclude "the
knob works" from a single 200 with an answer — measure thinking tokens across
effort levels, and use a task that CONVERGES but is not trivial.

## The native shape

```json
{"thinking": {"type": "adaptive", "display": "summarized"},
 "output_config": {"effort": "low"}}
```

- `temperature` must be dropped (adaptive thinking forbids sampling params).
- `output_config.effort` accepts `low|medium|high|xhigh|max` on MiniMax.
- `effort: "none"` and `thinking.type="disabled"` both **400**:
  `model requires adaptive thinking; ... is not allowed (2013)`.
  Omitting the thinking block entirely is accepted (thinking is not forced on).

## Route every MiniMax model through the Anthropic endpoint

The Anthropic-compatible endpoint is the recommended route for EVERY MiniMax
model, not just the ones that happen to work on it. It makes the effort knob
native (`output_config.effort`) and it is the only route whose thinking shape
M3.1 and M4 accept. The same setting reaches the wire as a different field
per route (`reasoning_effort` on `/v1`, `output_config.effort` on
`/anthropic`), so a knob that is dead on one route can be live on the other.

Set it in two places: the main model and the delegation route.

```yaml
model:
  default: MiniMax-M3.1-Flash
  provider: minimax
  base_url: https://api.minimax.io/anthropic
  api_mode: anthropic_messages

delegation:
  provider: minimax
  model: MiniMax-M3.1-Flash
  base_url: https://api.minimax.io/anthropic
  api_mode: anthropic_messages
```

A `model_aliases` entry needs NO `base_url`: with no endpoint of its own the
alias inherits the session route and stays on its declared provider. Naming
a `base_url` there re-points it at `provider=custom` and bypasses the
provider profile's per-model wiring (see the traps).

```yaml
model_aliases:
  m4:
    model: MiniMax-M4
    provider: minimax
    key_env: MINIMAX_API_KEY
```

Edit with `hermes config set <key> <value>` — the agent's own `write_file` and
`patch` tools refuse `config.yaml` as a protected file, so a direct write
attempt fails instead of landing.

Verify against the live API before trusting the config. Three probes separate
"the knob binds" from "the request was merely accepted":

| request shape | binds? | how it fails |
|---|---|---|
| `output_config.effort: low\|medium\|high\|xhigh\|max` | **yes** | — |
| `thinking: {type: enabled, budget_tokens: N}` | **no** | HTTP 200, budget silently ignored |
| `thinking: {type: disabled}` | **no** | HTTP 400 on M3.1 and M4 |

The legacy `budget_tokens` shape is the dangerous one: it returns HTTP 200 and
the model thinks normally, so a config that reads fine produces a dead knob
with no error anywhere. Always compare thinking tokens across effort levels,
never request acceptance.

Also verified live on this route: M3, M3.1-Flash and M4 all answer 200 (the
public docs list only M3.1-Flash and M3, but M4 works), and prior thinking
blocks replay cleanly for both M3.1 and M4.

**The endpoint switch does NOT remove the need for the local adaptive patch.**
Upstream `origin/main` has no `_model_name_is_minimax_adaptive`, so unpatched
Hermes sends the legacy `budget_tokens` shape on `/anthropic` too. Keep the
re-application procedure below; `hermes update` clobbers the patch.

## Why Hermes sends the wrong shape

`agent/anthropic_adapter.py::_supports_adaptive_thinking()` returns True only for
Claude and Kimi, so MiniMax falls through to the legacy branch. The upstream
comment claims MiniMax's endpoint is "manual mode only, not adaptive" — true for
M2.x, wrong for M3/M3.1/M4 and the MiniMax-hosted `DeepSeek-Flash`, which
implement the adaptive contract.

**The gate is local-only and upstream never carried it.** A release checkout has
no `_model_name_is_minimax_adaptive`, so every `hermes update` drops it and the
knob goes dead with no error. Do not wait for an upstream fix and do not describe
the patch as merged.

**Test the stock tree before re-authoring a gate an update removed.** An update
that deletes a local gate is not proof that upstream found another way, and the
route that looks like an escape hatch usually is not. Run the stock checkout on
every route the profile uses and measure what HERMES sends, because a hand-built
API request only proves the API works:

- `/anthropic`: stock sends `thinking: {type: enabled, budget_tokens: N}` with N
  taken from the effort level, and the budget is ignored.
- `/v1` chat_completions: stock sends no effort at all. The top-level
  `reasoning_effort` is emitted only for Kimi/TokenHub hosts, and the MiniMax
  provider plugin adds `reasoning_split` plus a `thinking` on/off toggle, which
  carries no depth.
- Config cannot inject the field either: `request_overrides` does not exist on
  the anthropic path, and on `/v1` it would be a static value that `/reasoning`
  cannot move.

Build the kwargs from the checkout under test and compare reasoning tokens across
two effort levels; only then decide the patch is still needed.

Also note the `pre_api_request` hook receives a *sanitized copy* of the payload
(observers only) and cannot inject `output_config`.

## The gate lives in the checkout, not in a plugin

**History:** on 2026-10-28 the user removed `minimax-adaptive-effort` from
`plugins.enabled` in the default profile, deliberately. On **2026-10-29** he
reversed that and had the plugin written (a user-plugin `llm_request`
middleware that rewrote the legacy shape into the adaptive shape). It worked,
but it only covered the main request path — the aux path
(`auxiliary_client.py` calls `build_anthropic_kwargs` directly) kept the
legacy shape.

The plugin was replaced by a core patch: an upstream PR was cherry-picked onto
branch `local/minimax-m31-adaptive-effort` in the `hermes-agent` checkout, and the
user plugin was **deleted** from both profiles (`~/.hermes/plugins/` and
`~/.hermes/profiles/lena/plugins/`, plus both `plugins.enabled` lists). That PR
never landed upstream, so the gate is local-only and every update drops it.

The core patch also covers the aux path, which the plugin never did.

### STATUS 2026-12-03: RE-APPLIED on branch local/minimax-m31-adaptive-effort-v3

The patch lives on branch `local/minimax-m31-adaptive-effort-v3`, authored as
`Your Name <you@example.com>`. Read its current sha with
`git log -1 local/minimax-m31-adaptive-effort-v3` instead of trusting one
recorded here: every `hermes update` produces a new commit, and a stale sha
makes a live patch look lost.

**Re-applying one commit drops the branch's other commits.** A patch branch
accumulates several fixes (the M3.1 effort route, then the M4 gate entry). After
any re-apply, read the whole `_MINIMAX_ADAPTIVE_MODEL_PREFIXES` list and run the
gate probe for EVERY model the branch claims to cover, not just the one you
cherry-picked. A branch pointer force-moved past a commit silently un-covers a
model, whose effort then stops reaching the wire with no error.

A partial clobber is the normal outcome, not the exception: an update can land
the tree on a commit that carries one fix and not the other, so the branch name
and the gate function both look healthy while one model is uncovered. Answer
"did this commit survive?" per commit before reading any source:

```bash
cd ~/.hermes/hermes-agent
git merge-base --is-ancestor <commit> HEAD && echo in-HEAD || echo lost
```

Then run the gate probe for each model the lost commit covered.

**M4 gate added on the same branch** (commit `21aa185582`, "fix(minimax): M4
takes the adaptive-thinking contract like M3.1"). M4 thinks mandatorily and
accepts `output_config.effort` in low/medium/high/xhigh/max (server default
max when omitted), the same contract M3.1 implements. The gate only matched
the M3.1 prefixes, so M4 fell through to the legacy `budget_tokens` path,
which MiniMax ignores: `/reasoning` had no effect on M4 and every turn ran
at the server default. The fix added the `minimax-m4` prefix to
`_MINIMAX_ADAPTIVE_MODEL_PREFIXES` in `agent/anthropic_endpoints.py` plus a
test in `tests/agent/test_minimax_provider.py`. Because one gate drives both
routes, that single entry fixes `/v1` and `/anthropic` together — M4 on
`/anthropic` now sends `thinking: {type: adaptive}` + `output_config.effort`,
and on `/v1` a top-level `reasoning_effort`.

Verify M4 coverage with the gate probe, not with a grep:

```bash
cd ~/.hermes/hermes-agent
HERMES_HOME=<profile> venv/bin/python -c "
from agent.anthropic_endpoints import _model_name_is_minimax_adaptive as f
print([(m, f(m)) for m in ('MiniMax-M3.1-Flash','MiniMax-M3','MiniMax-M4')])"
# -> every model the profile actually runs must print True; M3 must stay False
```

An `ImportError` on that probe means the gate function is gone from the tree
entirely, which is a different repair from a lost prefix entry (see below).

Verified after re-application (fresh kernel; the patch edits files on disk so
an already-imported module is stale):

```
_model_name_is_minimax_adaptive: M3.1-Flash True, M3 False, M3.10 False
build_anthropic_kwargs(MiniMax-M3.1-Flash, effort=medium) ->
  thinking={'type':'adaptive','display':'summarized'}  output_config={'effort':'medium'}
build_kwargs(/v1, MiniMax-M3.1-Flash, effort=medium) -> {'reasoning_effort': 'medium'}
build_kwargs(/v1, MiniMax-M3.1-Flash, effort=xhigh) -> {'reasoning_effort': 'xhigh'}
build_kwargs(/v1, MiniMax-M3,      effort=medium) -> extra_body={'reasoning_split': True,
  'thinking': {'type': 'adaptive'}}   (unchanged legacy M3 path)
```

Tests: `./venv/bin/pytest tests/plugins/model_providers/test_minimax_profile.py
tests/agent/test_minimax_provider.py` -> 26 passed, 2 failed. The 2 failures
(`test_minimax_provider_preserves_dots`,
`test_switch_to_minimax_does_not_resolve_anthropic_token`) are PRE-EXISTING
and reproduce identically on the unpatched tree — they trip the repo's
home-io guard against the real `~/.hermes`, not the patch.

**Commit hook:** a pre-commit failure that says "git hook needs the Hermes dev
environment" is not a lint failure and not a version pin to chase. Run
`source ./activate` at the checkout root, then retry the commit; the hook then
installs and runs its own pinned toolchain. A commit refused this way leaves the
working tree staged and unmodified, so nothing is lost.

**NEW, independent gap (still open, NOT fixed by the patch): on the OpenAI
`/v1` chat_completions route, the pre-patch provider profile only wired
reasoning controls for the EXACT model id `minimax-m3` / `minimax/minimax-m3`:**

```python
is_m3 = str(model or "").strip().lower() in {"minimax-m3", "minimax/minimax-m3"}
if not _is_minimax_global_openai_base_url(base_url) or not is_m3:
    return {}, {}
```

`MiniMax-M3.1-Flash` is NOT in that set, so before the patch the profile
returned no `thinking`, no `reasoning_split`, no top-level `reasoning_effort`
— `agent.reasoning_effort` was a complete no-op on `/v1` for M3.1-Flash.
The patch fixes this by branching on `_model_name_is_minimax_adaptive(model)`
and sending a top-level `reasoning_effort` clamped to
`MINIMAX_M31_EFFORTS = ("low","medium","high","xhigh","max")` (M3.1 cannot
disable thinking, so an explicit off is clamped to its minimum).

### STATUS 2026-12-03 (earlier): CLOBBERED AGAIN (third time)

`grep -c 'output_config' agent/anthropic_endpoints.py` -> 0 and
`_model_name_is_minimax_adaptive` absent from `agent/` and `plugins/`. The
checkout is at a DETACHED HEAD (`git status -sb` -> `## HEAD (no branch)`),
so `hermes update` fast-forwarded past the patched branch again. The patch
branch `local/minimax-m31-adaptive-effort-v2` still exists; re-apply it per the
procedure below.

`origin/main` never had the fix (no `_model_name_is_minimax_adaptive`), so
check upstream before re-patching.



### STATUS: the patch was clobbered by `hermes update` and re-applied

An `hermes update` on **2026-11-29** fast-forwarded the checkout and **lost
the patch** — `output_config` was gone from `agent/anthropic_endpoints.py`,
`_model_name_is_minimax_adaptive` did not exist, and the minimax provider had
lost its effort handling. The knob was dead.

Re-applied from the branch delta onto the post-update tree and landed on a
**new branch `local/minimax-m31-adaptive-effort-v2`** (the old branch
`local/minimax-m31-adaptive-effort` still holds the pre-update commits).
Procedure in "Re-applying the patch after `hermes update`" above.

Verified working after re-application:

```
_model_name_is_minimax_adaptive: M3.1 True, M3.1-Flash True, M3 False,
                                 M3.10 False (version lookalike rejected)
_thinking_kwargs(MiniMax-M3.1-Flash):
  effort=medium  -> {'thinking': {'type':'adaptive','display':'summarized'},
                      'output_config': {'effort':'medium'}}
  enabled=False  -> effort mapped to 'low' (M3.1 cannot disable thinking)
config agent.reasoning_effort: medium -> reaches output_config.effort
```

**Expect this to happen again after the next `hermes update`.** Re-apply the
delta; do not assume the checkout still carries it. Probe the gate rather than
grepping for `output_config` in `anthropic_endpoints.py` — the effort emission
lives in `anthropic_adapter.py`, so that grep returns 0 on a perfectly healthy
tree and reads as "patch lost" when nothing is wrong:

```bash
cd ~/.hermes/hermes-agent
HERMES_HOME=<profile> venv/bin/python -c "
from agent.anthropic_endpoints import _model_name_is_minimax_adaptive as f
print([(m, f(m)) for m in ('MiniMax-M3.1-Flash','MiniMax-M3','MiniMax-M4')])"
```

An ImportError means the patch is gone. A working import returning True for
M3.1-Flash means it is live. `scripts/probe_effort_binding.py` does this plus
the wire-shape check in one run.

Other candidates considered: #142255 (berriosb, Anthropic route only, its own
body says "consolidation with #127088 is agreed — this PR carries both API
routes") and #154660 (Anthropic route only, does not apply to this checkout).
#127088 is the one with both routes (Anthropic-Messages and the global `/v1`
Chat Completions route) and the review record.

**The `hermes update` clobber problem is now real again.** The old plugin
lived OUTSIDE the git checkout, so `hermes update` could not touch it. The
core patch is IN the checkout, so the next `hermes update` that fast-forwards
the tree loses it. Mitigations, in order of preference:

1. The PR is upstream and may merge on its own — check `origin/main` for
   `_model_name_is_minimax_adaptive` before re-patching.
2. If not merged, re-apply the branch delta onto the post-update tree. See
   "Re-applying the patch after `hermes update`" below for the procedure that
   actually works — do NOT cherry-pick the commits individually.

### Re-applying the patch after `hermes update`

`hermes update` rewrites the tree, so the old SHAs are gone. The branch survives;
whether its commits still apply depends on how far upstream moved.

**First: check whether the stash is even the thing you lost.** `hermes update`
creates `hermes-update-autostash-<timestamp>`, but its contents are the
UNCOMMITTED working-tree changes at update time, which may be unrelated to
your patch. Read it before acting:

```bash
cd ~/.hermes/hermes-agent
git stash list
git stash show --stat stash@{0}     # what is actually IN it
git cherry HEAD <branch>             # which branch commits are missing from HEAD
```

A stash whose diff is already in HEAD (upstream landed it) must be DROPPED,
not popped — popping duplicates working code and conflicts. Tag it first
(`git tag stash-backup-<date> stash@{0}`) so it stays recoverable.

**Try a cherry-pick first, fall back to the branch DELTA.** A cherry-pick
carries the original author and message and often applies clean even across a
release, because upstream usually leaves the patched lines alone:

```bash
git -c user.name="the user the user" -c user.email="you@example.com" cherry-pick <commit>
# resolve any markers, then: git add <file> && git cherry-pick --continue --no-edit
```

Pass the identity with `-c`: a cherry-pick preserves the author but takes the
COMMITTER from local config, and this host's shells drift to defaults.

When the base moved far enough that conflicts spread across most files, apply
the DELTA instead:

```bash
BASE=$(git merge-base HEAD <branch>)
git diff $BASE <branch> -- agent/ plugins/model-providers/minimax/ tests/ \
  website/docs/user-guide/configuration.md > /tmp/minimax.patch
git apply --3way /tmp/minimax.patch
```

`--3way` resolves the files that did not change upstream and leaves conflict
markers only in the ones that did. Typical: one conflict in
`agent/anthropic_adapter.py`, where upstream added an import and the patch
added a different one — keep BOTH.

**When the gate function is GONE upstream, neither a cherry-pick nor the delta
applies: re-author it in the current shape.** An update can delete
`_model_name_is_minimax_adaptive` outright (an `ImportError` on the probe is the
signal), which leaves a cherry-pick with nothing to apply against and a delta
whose context no longer exists. Read where the adapter decides the shape NOW and
wire three things:

- the prefix tuple plus `_model_name_is_minimax_adaptive` in
  `agent/anthropic_endpoints.py`
- `_supports_adaptive_thinking()` in `agent/anthropic_adapter.py`, which is what
  turns the adaptive branch on
- an explicit-off clamp inside `_thinking_kwargs()`, because upstream's
  `_accepts_thinking_disable()` is Claude-scoped: without it an off request sends
  no thinking block at all, and a mandatory-thinking model runs at its server
  default (max) while the user asked for the floor

Add a test class beside the existing MiniMax tests covering requested effort,
explicit off, unset, and lookalike ids, then re-probe every model the profile
runs. A partial re-author that wires the gate but forgets the off clamp passes
every "effort reaches the wire" test and still bills max on an off request.

**Resolve a shared dispatch branch by ORDER, not by picking a side.** When
upstream adds a model to the same branch the patch routes elsewhere, keep both
contracts: test the patch's narrower gate first, then fall through to upstream's
set. A `/v1` profile that checks the adaptive model line and only then handles
upstream's `{m3, m4}` ids satisfies both; taking either side alone silently
drops one model's reasoning controls.

**Pitfall: scope the diff to the paths the patch touches, then check the
pathspec covers the source of every TEST you include.** A pathspec that
includes `tests/` but excludes `gateway/` ships the test without the fix and
the new test fails. When a cherry-pick adds a test whose source file is
outside your pathspec, add that file explicitly.

**Force the existing patch branch to the new commit; do not mint another
version.** `git branch -f <branch> HEAD` after committing keeps exactly one
branch to re-apply from. Stacking `v2`, `v3`, `v4` leaves several stale bases
and no way to tell which one is current.

**Verify the fix is live** — the shape is built in core now, no plugin trace:

```bash
cd ~/.hermes/hermes-agent && git log --oneline -5
python - <<'EOF'
import sys; sys.path.insert(0, "~/.hermes/hermes-agent")
from agent.anthropic_adapter import build_anthropic_kwargs
k = build_anthropic_kwargs(model="MiniMax-M3.1-Flash",
    messages=[{"role": "user", "content": "hi"}], tools=None, max_tokens=4096,
    reasoning_config={"enabled": True, "effort": "high"},
    base_url="https://api.minimax.io/anthropic")
print(k.get("thinking"), k.get("output_config"), k.get("temperature"))
EOF
# -> {'type': 'adaptive', 'display': 'summarized'} {'effort': 'high'} (no temperature)
```

The rest of this skill — the shape table and the measured token numbers — is
unchanged and still correct.

## Pitfalls

- **A model can sit in the DeepSeek thinking-replay list and still have no effort
  contract.** `agent/anthropic_endpoints.py` carries two unrelated prefix tuples:
  `_DEEPSEEK_THINKING_MODEL_PREFIXES` (which includes `deepseek-flash`) governs
  replay of prior thinking blocks on a DeepSeek `/anthropic` route, and
  `_MINIMAX_ADAPTIVE_MODEL_PREFIXES` governs whether `output_config.effort` is
  sent at all. `_model_name_is_deepseek_thinking` returning True says nothing
  about effort. Probe `_model_name_is_minimax_adaptive("<model-id>")` for the
  effort question, and read the tuple you actually care about.
- `cronjob_manage`'s schema does not expose `reasoning_effort`, so the tool
  silently drops it ("No updates provided"). Use the cron module directly:
  `cron.jobs.update_job(job_id, {"reasoning_effort": "low"})`.
- Same for `enabled_toolsets` (array args get mangled by the wrapper).
- Aux/compression calls go through `auxiliary_client.py`, which calls
  `build_anthropic_kwargs` directly and **bypasses the middleware chain** —
  they keep the legacy shape.
- The Anthropic SDK's `OutputConfigParam` TypedDict only lists
  low/medium/high/max, but TypedDicts are not enforced at runtime; `xhigh`
  works against MiniMax.
- The adaptive gate is a **model-id allowlist**, not a family match, so a new
  MiniMax model is uncovered when it ships: it gets no effort field on `/v1` and
  the legacy `budget_tokens` shape on `/anthropic`, and `--reasoning low` and
  `--reasoning max` then produce the same request. Probe the gate for the exact
  model id before assuming `reasoning_effort` does anything for it:
  `_model_name_is_minimax_adaptive("<model-id>")`. Covering a new model means
  adding its prefix to `_MINIMAX_ADAPTIVE_MODEL_PREFIXES` in
  `agent/anthropic_endpoints.py` plus a test that fails without the change — one
  gate drives both routes, so a single entry fixes `/v1` and `/anthropic` together.
  **M4 is covered only while the `minimax-m4` prefix entry is present in the
  tree** (same branch as the M3.1 patch, same procedure: prefix in
  `agent/anthropic_endpoints.py` plus a test that fails without it). The prefix
  list changes with every re-apply, so probe it rather than assuming: with the
  entry, M4 on the Anthropic route sends `thinking: {type: adaptive}` +
  `output_config.effort` and on `/v1` a top-level `reasoning_effort`; without
  it, M4 on `/v1` falls back to upstream's `reasoning_split` + thinking toggle
  and effort stops binding. Verify with the probe above, not by grepping
  for `output_config`.
- **The adaptive gate and the picker catalog are TWO SEPARATE allowlists, and
  a new MiniMax model misses both.** The gate decides whether effort reaches
  the wire; the picker catalog
  (`hermes_cli/models_catalog_static.py::_MINIMAX_MODELS`) decides whether the
  model appears in the `/model` dropdown at all. Covering only the gate leaves
  the model selectable-but-unlisted-looking: it works when named explicitly,
  yet a user reports it cannot be chosen. When a new MiniMax model ships, check
  both, and expect the picker fix to need a re-apply after `hermes update`.
  See the `minimax-model-pairing` skill for the picker side.
- **A profile running M4 needs its own `model_overrides` entry.** M4 is
  absent from the catalog, so without a per-profile
  `model_overrides.minimax.MiniMax-M4.context_window` the window resolves to
  the 204,800 family catch-all. The model still answers, so the mis-sized
  window is invisible until the compression trigger fires far earlier than
  intended. See the `minimax-model-pairing` skill for the copy and the
  three-step check.
- Wiring the gate is necessary but not sufficient. M4 sends `reasoning_effort`
  correctly once the gate covers it, yet reasoning tokens still did not separate
  by effort against the live API. Check the wire shape AND measure the response
  before telling anyone a level saves tokens; a correct request is not a working knob.
- Probing thinking depth needs a task that CONVERGES but is not trivial. A task
  hard enough to hit `max_tokens` saturates every arm and makes the comparison
  meaningless; a one-line arithmetic question finishes before effort matters and
  the arms differ only by noise. Compare reasoning tokens, not output tokens.
- The reasoning-token field name differs by route:
  `usage.completion_tokens_details.reasoning_tokens` on `/v1` chat_completions,
  `usage.output_tokens_details.thinking_tokens` on `/anthropic`. Reading the
  wrong one yields `None` for every arm, which looks like "the model did not
  think" rather than "you read the wrong key".
- **A `200` on MiniMax does not mean the parameter was honoured.** The
  legacy `thinking={type: enabled, budget_tokens: N}` shape returns 200 and
  the model thinks normally, but the budget is ignored — the knob is dead
  with no error anywhere. Only the adaptive shape (`output_config.effort`)
  moves thinking volume. Test a knob by measuring its effect across levels,
  never by the status code.
- **Probe the wire shape with the SAME endpoint the request will use.** The
  legacy shape and the adaptive shape differ per route, and a shape that
  400s on one route can be silently ignored on the other. Send the exact
  kwargs `build_anthropic_kwargs` produces, against the exact base_url in
  the config.
- **An empty reply from an aux task is a saturation failure, not an outage.**
  MiniMax-M3 and M2.x on the Anthropic route think until `max_tokens` and
  return zero characters (`stop_reason: max_tokens`, `textlen=0`, thinking
  tokens equal to the cap). Short prompts return text fine, so it looks like
  a broken model on the wrong route when it is really a long prompt plus a
  thinking-hungry model. MiniMax-M3 is the minimax provider's
  `default_aux_model`, so titles and summaries land on it. Before suspecting
  the prompt, check `stop_reason` and the thinking-token count against
  `max_tokens`: thinking tokens equal to the cap IS the diagnosis.
- **`model_aliases.<name>.base_url` re-points the alias off its declared
  provider.** The alias switch clears `api_mode` so it re-detects from the
  URL, so an alias with its own `base_url` resolves as `provider=custom` and
  bypasses the provider profile's per-model wiring. It still works, but the
  alias no longer inherits the provider's reasoning and credential handling.
  Prefer letting an alias inherit the session route (drop its `base_url`)
  unless it must point somewhere else.
- **Reach for the live endpoint, not the docs, to decide which models a
  route supports.** The public Anthropic-compat docs list a narrower model
  set than the endpoint actually answers for. Probe each model id with a
  minimal request before deciding a route does not serve it.
- **`hermes config set` is the only way to write `config.yaml`.** The agent's
  `write_file` and `patch` tools refuse it as a protected file. Note that
  `config set` warns "not a recognized config key" for keys the schema
  validator does not know but the runtime still reads (an alias's
  `base_url`); the value IS saved and honoured, so verify by reading the
  file back rather than by trusting the warning.
- **The agent's own file-writing tools refuse `config.yaml`, but `hermes
  config set` does not care which profile is active.** `config set`
  resolves its target from `$HERMES_HOME`, not the working directory, so a
  shell with `HERMES_HOME` already exported writes to that profile and
  reports success. Confirm the target with `hermes config path` before
  writing.

## Extending the gate to a new model

Adding a model to `_MINIMAX_ADAPTIVE_MODEL_PREFIXES` is one line, but prove it
the way that cannot pass by accident: **stash only the source file, keep the new
tests, and confirm they fail.** A green suite proves nothing on its own, because
the tests can pass for the wrong reason or never exercise the gate.

```bash
cd ~/.hermes/hermes-agent
git stash push -- agent/anthropic_endpoints.py          # source out, tests stay
env -i PATH="$PWD/venv/bin:/usr/bin:/bin" HOME=/tmp/ht_home HERMES_HOME=/tmp/ht_home \
  venv/bin/python -m pytest tests/agent/test_minimax_provider.py -q   # expect failures
git stash pop                                            # restore, re-run, expect green
```

Cover four behaviours per model: requested effort reaches `output_config`, an
explicit off/`none`/`minimal` clamps to the minimum instead of the server
default, unset stays unset, and lookalike ids (`<id>0`, `<id>.1`, `<id>x`) stay
False. Match the existing class's `_kwargs` helper so the new cases inherit the
real `build_anthropic_kwargs` path rather than a hand-rolled mock.

## Verifying

`scripts/probe_effort_binding.py <model-id>` reports what Hermes would send for
that model on both routes, and with `--measure` samples reasoning tokens across
effort levels against the live endpoint. Run the free layer before spending
credits on the measurement. Run it from a file via `terminal` when sampling
several arms: a multi-arm live probe outruns the `execute_code` time limit and
takes the kernel down with it.

`--route` selects the endpoint to measure (`anthropic` default, `v1` for the
other). **Measure the route the session actually uses** — the two routes carry
different wire shapes and different reasoning-token field names, so a `/v1`
measurement says nothing about a session pointed at `/anthropic`.

```python
import sys; sys.path.insert(0, "~/.hermes/hermes-agent")
from agent.anthropic_adapter import build_anthropic_kwargs
payload = build_anthropic_kwargs(model="MiniMax-M3.1-Flash", messages=[...],
    tools=None, max_tokens=16384,
    reasoning_config={"enabled": True, "effort": "low"},
    base_url="https://api.minimax.io/anthropic")
# payload["thinking"] -> {"type": "adaptive", "display": "summarized"}
# payload["output_config"] -> {"effort": "low"}
```

The old plugin's log line (`minimax-adaptive-effort: rewrote
thinking=budget_tokens -> adaptive`) no longer appears — the shape is built in
core now, so no trace is logged.

## Measured effect on real cron jobs (2026-10-22/23)

News job (b7dbe254eea1), legacy+high -> adaptive+low:
  before: 13 calls, out=10,492, cache_read=446,683
  after:   8 calls, out= 2,503, cache_read=171,459

Trading heartbeat (46cb844dfc2e), legacy+high -> adaptive+medium:
  before: 54 calls, out=151,730, cache_read= 9,636,224
  after:  74 calls, out=138,545, cache_read=12,052,864   (see note below)

Note the heartbeat did MORE calls after the plugin. That is not the plugin
failing — the adaptive shape lets the model finish its reasoning and act, so it
chases the lead instead of rambling. The fix for THAT is the tick budget below,
not the effort level.

## The real token sink: runaway cron ticks

Adaptive thinking lowers tokens *per call*. It does nothing about a tick that
makes 171 calls. In the 5h window the heartbeat made 369 API calls, each
replaying ~230K cached context, and one session alone burned 47M cache-read
tokens (171 calls, 15 `patch` + 12 `write_file` — it was editing the repo and
its own skill mid-tick).

So cap the WORK, not just the thinking. The heartbeat prompt now carries a
TICK BUDGET block: max 20 tool calls, one verification per fact, read-only
except the audit log / orders / /tmp scratch, and "most ticks end with no
action". After adding it the same tick went 74 calls -> 28 calls, with audit
events still landing and no repo edits (writes went to the scratch dir only).

`cron.jobs.update_job(job_id, {"prompt": ...})` rewrites the prompt; anchor on
an existing sentence and insert before it rather than regenerating the prompt
(the heartbeat prompt is hand-written and worth preserving).

### Toolset-level enforcement

Per-job `enabled_toolsets` is an allowlist, and enabled MCP servers are
layered back on automatically (`_merge_mcp_into_per_job_toolsets`) — so a
native-toolset allowlist does NOT strip the Alpaca MCP tools. But toolset
granularity cannot separate `skill_view` from `skill_manage`, nor `read_file`
from `write_file`/`patch` (all one `file` toolset). Prompt rules are the only
lever for those.

## The aux path IS covered now

The old plugin never covered the aux path: `agent/auxiliary_client.py`
(compression, background_review, title_generation) calls
`build_anthropic_kwargs` DIRECTLY, without `apply_llm_request_middleware`, so
those calls kept the legacy `budget_tokens` shape and burned max_tokens on
thinking.

The core patch fixes that too, because the shape is now chosen inside
`build_anthropic_kwargs` itself. Aux calls to M3.1 go adaptive like everything
else.

## Verifying what the Token Plan actually counts

The 429 body is `Token Plan usage limit reached ... (2056)`. Hermes logs it as
`provider=minimax model=... msgs=N tokens=~N` — the token figure is the
REQUEST's tokens, not the window's. No public MiniMax endpoint reports plan
usage (all of `/v1/query/*`, `/v1/account/plan`, `/v1/subscription`,
`/v1/user/usage` return 404). Work it out locally instead:

At the two 429s (2026-10-21 21:00 and 21:30), the trailing 5h window held
~10.2M and ~9.2M input+output, and ~311M / ~296M including cache-read. So the
plan threshold is somewhere around 10M tokens per 5h window counting
input+output (cache-read is likely discounted or excluded — 311M would be a
very different plan tier).

That makes OUTPUT tokens the thing to cut, and cache-read a strong proxy for
it: a tick that makes 28 calls instead of 59 cuts both by ~6.9x.

## The paper-trading-heartbeat SKILL.md was 136 KB — now 41 KB, and that is a WIN

**Corrected 2026-10-29.** This section previously claimed the skill's size was
load-bearing and that shrinking it was a token regression. That reasoning was
backwards, and the measurement below is what proved it.

The spill threshold is `DEFAULT_RESULT_SIZE_CHARS = 100_000`
(`tools/budget_config.py:13`), applied to the **serialized** tool result. The
skill's `skill_view` result serializes to `raw + ~2 KB` of JSON envelope, so a
136 KB skill crossed it and started spilling to disk on 2026-10-22.

**Spilling does not save tokens. It multiplies them.** Once the result spills,
the agent gets a 2 KB pointer and then pages the content back in with
`read_file`, and every page is re-sent as fresh context on every subsequent
API call. Measured on the trading cron (`cron_46cb844d*`, 1010 sessions):

| Era | Skill size | avg fresh input/fire | avg cache read/fire | avg API calls |
|-----|-----------|---------------------:|-------------------:|--------------:|
| Aug–Oct 19 (inlined) | 40–57 KB | 60,317 | 683,705 | 15.7 |
| Oct 20–27 (spilled) | 136 KB | 191,544 | 4,619,691 | 32.2 |

The spill era cost **3.2× the fresh input** and **6.8× the cache reads**, and
doubled the API calls. The agent was re-reading the same 136 KB, in pieces,
over and over.

The fix (2026-10-29): the 107 KB `## Pitfalls` block moved to
`paper-trading-heartbeat/references/pitfalls.md`, leaving a 66-entry title
index inline. SKILL.md is now 41,301 chars, which serializes to 43,217 —
comfortably under the threshold, so it **injects inline as one block** and the
read_file round-trip disappears.

**The rule:** a skill should be *under* the spill threshold so it injects in
one piece, not over it. Over the threshold means the agent pays for the content
repeatedly. Do not treat "it spills to disk" as a savings mechanism.

Two things the size was genuinely load-bearing for, and how they were handled:
- The pitfall **labels** (`8`, `8a`…`8ay`, `0`…`0q`) are cross-referenced
  across 8 reference files, a verify script, and the audit log. They were NOT
  renumbered — every entry moved verbatim, with its label intact.
- `paper-trading-heartbeat/references/pitfall-labels-and-size.md` and
  `paper-trading-heartbeat/references/tick-pitfalls.md` own the
  label-collision table and the measured spillover behaviour. Read them there
  if you need the detail.

## Other MiniMax endpoints on this host


- **TTS** DOES call MiniMax: `~/.hermes/bin/tts-resilient.py` hits
  `https://api.minimax.io/v1/t2a_v2` with `speech-02-hd`, falling back to Edge
  TTS. But `voice.auto_tts: false` and there are ZERO `resilient-tts` lines in
  any log, so it never actually fires. Not a token source.
- **STT** is local Whisper (`stt.local.model: base`) or OpenAI `whisper-1` —
  never MiniMax.
- The token ledger only ever contains `MiniMax-M3.1-Flash`, `MiniMax-M3`, and
  (from Oct 20) `minimax.io/minimax-m3.1-flash` — text models only.

