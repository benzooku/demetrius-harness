# Hermes agent core patches (MiniMax adaptive thinking)

These patches carry two local-only commits made by the user against the
Hermes source checkout. They are not upstream and they are not part of any
release. They exist only in this distribution repo so that a second machine
(the work workstation) can put them back after every `hermes update`.

## What the patches do

Without them, `agent.reasoning_effort` is a silent no-op for MiniMax models.
The patches make MiniMax M3.1 and M4 receive the adaptive thinking contract:

- on the anthropic route, `thinking.type=adaptive` plus `output_config.effort`
- on the `/v1` route, a top-level `reasoning_effort`

The gate is `_model_name_is_minimax_adaptive` in
`agent/anthropic_endpoints.py`. One gate function drives both routes, so both
patches below touch it.

Commit 1 (`4a5bca9561`) sends `output_config.effort` to MiniMax-M3.1.
Commit 2 (`21aa185582`) extends the same gate so M4 takes the contract too.

Files touched:

- `agent/anthropic_adapter.py`
- `agent/anthropic_endpoints.py`
- `agent/reasoning_effort.py`
- `plugins/model-providers/minimax/__init__.py`
- `tests/agent/test_minimax_provider.py`
- `tests/plugins/model_providers/test_minimax_profile.py`

## Provenance

| | |
|---|---|
| Base SHA | `a6d60eda2aa6d0bf59189a79647ca8e35600a141` |
| Tip SHA | `21aa1855821cfa9c1839d93c0af636b5312bdb9b` |
| Branch | `local/minimax-m31-adaptive-effort-v3` |
| Upstream remote | `git@github.com:NousResearch/hermes-agent.git` |

## Files in this directory

- `0001-fix-minimax-send-output_config.effort-to-MiniMax-M3..patch` — commit 1
- `0002-fix-minimax-M4-takes-the-adaptive-thinking-contract-.patch` — commit 2
- `combined-delta.patch` — both commits as one delta, for `git apply --3way`

## Applying

Use the combined delta with 3-way merge:

```bash
cd "$HOME/.hermes/hermes-agent"
git apply --3way ../hermes-distribution/patches/hermes-agent/combined-delta.patch
```

Or run the helper, which probes first and only applies when needed:

```bash
bash ~/repos/hermes-distribution/scripts/apply-agent-patches.sh
```

The individual mbox patches exist for reading and for manual `git am` in a
throwaway clone. They are not the recommended path on a real checkout.

## Warning: `hermes update` removes these patches

`hermes update` rewrites the checkout to upstream code, so the local commits
disappear from the working tree and the old SHAs are gone. The documented
recovery is to re-apply the branch DELTA with `git apply --3way`.

Never cherry-pick the individual commits. After an update their parent SHAs no
longer exist in the tree, so a cherry-pick has nothing to apply against and
leaves the checkout in a half-patched state. Re-applying the delta is the only
supported route.

After applying, confirm the gate is live:

```bash
cd "$HOME/.hermes/hermes-agent"
venv/bin/python -c "from agent.anthropic_endpoints import _model_name_is_minimax_adaptive as f; print([(m, f(m)) for m in ('MiniMax-M3.1-Flash','MiniMax-M3','MiniMax-M4')])"
```

Expected: `True` for `MiniMax-M3.1-Flash` and `MiniMax-M4`, `False` for plain
`MiniMax-M3`.
