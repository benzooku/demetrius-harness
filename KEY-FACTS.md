# Key facts — always true, every session

## The host

**ao-server** — Fujitsu ESPRIMO P556/PH556, board D3410-B2, i5-7400, 250 W
PSU, 4x SATA. A server, not a workstation.

## Projects

**blackgem_v2** (`~/repos/blackgem_v2`) — Elixir/Phoenix umbrella. The spine
is split across `.hermes/PROJECT.md`, `CONTEXT.md` and `BINDINGS.md`. The
checkers `spine-lint` and `wiki-stale` live in `~/.hermes/bin`. `mix precommit`
was broken until 2026-11-28 and is green with CI since. E2E is blocked on a
seed-vs-Playwright auth mismatch (`apps/e2e/.auth/` vs `e2e/.auth/`); run with
`PHX_SERVER=1` on port 4100. The future-work corpus is canonical in
`~/vault/blackgem/future-work` (vault repo, `main`) — the app-repo copy at
`design/v2/14-FUTURE-WORK/` is a leftover. `spine-lint` on `development`
needs `--fw-dir ~/vault/blackgem/future-work`.

**trading-service** (`~/repos/trading-service`) — Python. The time stop is 15
trading days (changed 2026-10-27) and comes from the live `LIMITS` table, not
a hardcoded default. `position_book.LOOKBACK_DAYS` is 60. Cron job
`46cb844dfc2e` is the `trading-heartbeat` **overlay**; the mechanical executor
is the engine, so never re-trade a candidate it already considered.

**Vault** (`~/vault`) — 658 markdown notes. `grounded-recall` searches it, so
anything written down there is reachable without being remembered.

**KIT ILIAS sync** — venv `~/.local/share/pferd-venv`, config
`~/.config/PFERD/pferd.cfg`, output `~/stud/ilias`, systemd timer
`pferd-sync.timer`.

## Rules that are not negotiable

- **ILIAS and any graded system are read-only.** No submitting answers, no
  starting/finishing/deleting a test run, no state-changing POST. GET is fine.
  Anything where a write leaves a record a human will see is off limits.
- **Commits go out as the user the user** `<you@example.com>`. Subagent shells
  drift to `Hermes`/`Demetrius`/`bg-dev`/`task-X-Y` defaults — inject the git
  config into the dispatch and check `git log --pretty=format:'%an <%ae>'`.
  Never rewrite drifted history silently; surface it and ask.
- **Nothing folds into blackgem's `development` without an independent
  reviewer subagent.** PASS merges, FAIL parks the branch and writes the
  findings into the future-work entry.

## Environment quirks worth remembering

## Models (changed 2026-12-14)

Three models, three jobs, one route (`https://api.minimax.io/anthropic`,
`anthropic_messages`) for all of them:

| role | model | route | effort |
|---|---|---|---|
| advisor | `MiniMax-M4` | `option: advisor` | high |
| executor (session + default child) | `DeepSeek-Flash` | `option: executor` | high |
| middleware | `MiniMax-M3.1-Flash` | `option: middleware` | medium |

Delegation is in `model_map` mode, so `delegation.model` is INACTIVE and a
reviewer must pass `option: advisor`. `delegation.max_spawn_depth` is 2, so a
stuck child can consult the advisor itself. DeepSeek-Flash is not in the picker
catalog; the `deepseek` alias is the way to it, as `m4` is for M4.

The Anthropic-compatible endpoint is the route for EVERY MiniMax model,
not just the ones that happen to work on it. It makes the effort knob
native (`output_config.effort`: low/medium/high/xhigh/max) and it is the
only route whose thinking shape M3.1 and M4 accept.

Three shapes, three different failures — measured live:

| request shape | binds? | how it fails |
|---|---|---|
| `output_config.effort: low..max` | **yes** | — |
| `thinking: {type: enabled, budget_tokens: N}` | **no** | HTTP 200, budget silently ignored |
| `thinking: {type: disabled}` | **no** | HTTP 400 on M3.1 and M4 |

The legacy `budget_tokens` shape is the dangerous one: it returns HTTP 200
and the model thinks normally, so a config that reads fine produces a dead
knob with no error anywhere. Test a knob by measuring thinking tokens across
effort levels, never by the status code.

The `m4` alias carries NO `base_url` on purpose, so it inherits the session
route instead of naming its own endpoint.

Review quality, planted-bug task, graded by hand:

| model | contract | planted found | false positives | out tok |
|---|---|---|---|---|
| **M3.1-Flash** | adaptive | **3/3** | 0 | ~3.5k |
| M3 | effort only, no thinking | 3/3, then 2/3, then 1/3 | 0 | ~0.4k |
| M3 | adaptive | 0/3 (empty text) | 0 | 0 |

Traps, all measured:

- **M3.1-Flash needs `effort: medium` or better.** At `effort: low` it
  wrote `_tokens + 1e-12 >= n` and handed out a token the bucket did not
  have. Never run it at low.
- **M3/M2.x on the anthropic route return EMPTY text.** They think until
  `max_tokens` and return zero characters (measured 3/3 samples, ~28k
  chars of thinking, `stop_reason: max_tokens`, `textlen=0`). An empty
  reply is a broken model on the wrong route, not a verdict — check
  `delegation.base_url` and `delegation.api_mode` before suspecting the
  prompt. Re-measured 2026-12-07 on the Anthropic route: still reproduces
  (M3, adaptive, `max_tokens=8192` -> `textlen=0`, `stop_reason=max_tokens`,
  8191 thinking tokens, 83s). Short prompts return text fine, so it is a
  saturation failure, not a total outage.

