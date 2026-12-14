# Hermes agent core patch (MiniMax adaptive thinking)

One local-only commit against the Hermes source checkout. It is not upstream and it
is not part of any release. It lives here so a second machine can put it back after
every `hermes update`.

## What it does

Without it, `agent.reasoning_effort` is a silent no-op for MiniMax models: Hermes
sends the legacy `thinking: {type: enabled, budget_tokens: N}` shape, MiniMax
accepts it with HTTP 200 and ignores the budget, and every turn runs at the server
default.

The patch makes three models take the adaptive contract (`thinking.type=adaptive`
plus `output_config.effort`):

- `MiniMax-M3.1-Flash`
- `MiniMax-M4`
- `DeepSeek-Flash` (the third-party model MiniMax hosts on the same platform)

`MiniMax-M3` and `M2.x` keep manual thinking.

The gate is `_model_name_is_minimax_adaptive` in `agent/anthropic_endpoints.py`.
`_supports_adaptive_thinking` in `agent/anthropic_adapter.py` consults it, and an
explicit off is clamped to `effort: low`, because M3.1 and M4 run at `max` when
effort is omitted and return HTTP 400 on `thinking: disabled`.

Files touched:

- `agent/anthropic_endpoints.py`
- `agent/anthropic_adapter.py`
- `tests/agent/test_minimax_provider.py`

## Measured (2026-12-14, api.minimax.io/anthropic)

| shape | result |
|---|---|
| `thinking: adaptive` + `output_config.effort` low/max/xhigh | 200, thinking blocks |
| legacy `budget_tokens` 200 / 2000 / 16000 | 725 / 702 / 758 thinking tokens, flat |
| effort low vs max, same task | 390/456 vs 788/845 thinking tokens |
| `thinking: disabled` | 200 on DeepSeek-Flash, 400 on M3.1 and M4 |

## Provenance

| | |
|---|---|
| Base SHA | `3158e0779add50282a6fa69e16e4eb2a26a9a623` (v1.0.4) |
| Tip SHA | `5ddbc08e1d27a1e02a74e2b223670d14c5878623` |
| Branch | `local/minimax-m31-adaptive-effort-v3` |
| Upstream remote | `git@github.com:NousResearch/hermes-agent.git` |

## Files in this directory

- `0001-fix-minimax-M3.1-M4-and-DeepSeek-Flash-take-the-adaptive.patch` — the commit
  as an mbox, for reading or `git am` in a throwaway clone
- `combined-delta.patch` — the same change as a plain diff, for `git apply --3way`

## Applying

```bash
cd "$HOME/.hermes/hermes-agent"
git apply --3way ../hermes-distribution/patches/hermes-agent/combined-delta.patch
```

Or run the helper, which probes first and only applies when the gate is missing:

```bash
bash ~/repos/hermes-distribution/scripts/apply-agent-patches.sh
```

## Warning: `hermes update` removes this patch

`hermes update` rewrites the checkout to upstream code, so the local commit
disappears from the working tree. Re-apply the delta, then commit and force the
branch:

```bash
cd "$HOME/.hermes/hermes-agent"
git apply --3way ../hermes-distribution/patches/hermes-agent/combined-delta.patch
git add agent/anthropic_endpoints.py agent/anthropic_adapter.py tests/agent/test_minimax_provider.py
git -c user.name="Your Name" -c user.email="you@example.com" \
  commit -m "fix(minimax): adaptive thinking contract"
git branch -f local/minimax-m31-adaptive-effort-v3 HEAD
```

The pre-commit hook needs the dev environment: run `source ./activate` at the
checkout root first, or the commit is rejected with "git hook needs the Hermes dev
environment".

Never cherry-pick an old commit by SHA after an update: its parent no longer exists
and the checkout ends up half-patched. The delta is the supported route.

After applying, confirm the gate is live:

```bash
cd "$HOME/.hermes/hermes-agent"
venv/bin/python -c "from agent.anthropic_endpoints import _model_name_is_minimax_adaptive as f; print([(m, f(m)) for m in ('MiniMax-M3.1-Flash','MiniMax-M3','MiniMax-M4','DeepSeek-Flash')])"
```

Expected: `True` for `MiniMax-M3.1-Flash`, `MiniMax-M4` and `DeepSeek-Flash`,
`False` for plain `MiniMax-M3`.
