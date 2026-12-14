---
name: minimax-host-capabilities
description: "Use for MiniMax APIs, mmx CLI, web search/extract here."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [minimax, mmx, web-search, web-extract, brave, keenable, host-config]
    related_skills: [minimax-adaptive-thinking, hermes-agent]
---

# MiniMax + web tooling on this host

Verified 2026-10-29 by live probe with the host's own `MINIMAX_API_KEY`.

## When to Use

- You need MiniMax text, image, video, speech, search, vision, or quota on this host.
- `mmx` is not found on PATH, or a shell script invoking `mmx` fails.
- `web_extract` returned "Brave Search (Free) is a search-only backend" and you need page content.
- A `web_search` call returned fewer results than you asked for (the cap is 20).
- You need to know whether a MiniMax capability is covered by the Token Plan or needs PAYG.

## The `mmx` CLI is off the agent's PATH

`mmx-cli@1.0.19` is installed at `~/.npm-global/bin/mmx`. Only `~/.bashrc` adds that
directory to PATH, and the agent's non-interactive shell does not source `.bashrc` — so `which mmx`
fails for the agent and for every subagent. Fix per shell:

```bash
export PATH="$HOME/.npm-global/bin:$PATH"
```

It covers text, image, video, speech, music, **search**, **vision**, and **quota** against the
Token Plan key:

```bash
mmx auth status
mmx quota show --output json --quiet     # remaining % per 5h + weekly window
mmx search query --q "<query>" --output json --quiet
```

`mmx quota show` is the only programmatic way to see plan headroom; every plan/subscription
HTTP endpoint 404s, so the plan tier name is not discoverable via API.

## `web_extract` needs an explicit extract backend (fixed 2026-12-03)

`brave-free` is a **search-only** provider. With no explicit selection, autodetect sees
`BRAVE_SEARCH_API_KEY` in `.env` and picks `brave-free` for BOTH capabilities, so `web_extract`
fails with "Brave Search (Free) is a search-only backend and cannot extract URL content."

Fix in place (verified live): profile config pins both capabilities to keyless Keenable.

```bash
hermes config set web.search_backend keenable
hermes config set web.extract_backend keenable
```

`keenable` is free and keyless — `KEYLESS = True`, `supports_extract() = True`, no signup.
Live-verified endpoints: `POST api.keenable.ai/v1/search/public` and `GET api.keenable.ai/v1/fetch/public`,
both require the `X-Keenable-Title: hermes-agent` header (without it: 401).

Two traps that cost time:

- The **profile** `config.yaml` is authoritative; the global `~/.hermes/config.yaml` `web:` section
  does NOT apply to the profile. Set keys with `hermes config set` (the `patch`/`write_file` tools
  refuse to touch a Hermes config file).
- The `BRAVE_SEARCH_API_KEY` in `.env` is **invalid** (Brave returns HTTP 422
  `SUBSCRIPTION_TOKEN_INVALID` for it). Leaving it set means autodetect re-picks brave-free if the
  explicit selection is ever cleared. Harmless while the selection is pinned.

Remaining alternatives if keenable rate-limits: `web.search_backend: minimax` (the
`hermes-minimax-search` catalog plugin; no CAPTCHA, unlike Brave's 2k/mo), browser tools
(`browser_navigate` + `browser_console` with `document.body.innerText`), or `pip install ddgs`
(not installed here).

## Brave-free caps worth remembering

- Search returns **max 20 results**. The `web_search` tool schema advertises `limit` up to 100, but
  the provider clamps to 20 server-side (`count: max(1, min(int(limit), 20))`). Asking for 30
  returns 20 silently.
- Free tier is 2,000 queries/month, search only.

## MiniMax search REST endpoint (live-verified)

```bash
curl -s -X POST https://api.minimax.io/v1/coding_plan/search \
  -H "Authorization: Bearer $MINIMAX_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"q":"<query>"}'
```

Returns `{"organic":[{title,link,snippet,date}]}`, max ~10 results, **no pagination or count knob**.

Two traps:
- The body key is **`q`**, not `query`. `{"query": ...}` returns `400 invalid params` (2013).
- Errors arrive **in the body** (`base_resp.status_code`), not as HTTP error codes. A 200 response
  can still carry a failure.

`mmx search query --q "<query>" --output json --quiet` wraps the same backend.

## M3.1-Flash request gotchas (live-verified 2026-10-29)

Fails with **400**:
- `thinking.type: "disabled"` — *"model requires adaptive thinking ... not allowed (2013)"*
- `output_config.effort: "none"` — *"reasoning effort none is not allowed (2013)"*
- a `tool_result` block with **no `tool_use_id`** — *"tool result's tool id() not found (2013)"*

Does **NOT** fail (all verified 200): orphan `tool_use`, orphan `tool_result`, mismatched
tool_use/tool_result *counts*, a `tool_result` with a wrong id, a `tool_result` in an assistant-role
message, two consecutive user-role messages. `temperature` is silently ignored — never echoed back,
and `temperature: 0.0` alongside adaptive thinking is accepted without error.

Accepted effort levels: `low | medium | high | xhigh | max`.

## Third-party models on the MiniMax key

The plan key reaches third-party models alongside the MiniMax line. Probe the id
before assuming a route does not serve it: `GET https://api.minimax.io/v1/models`
lists what the key can actually reach, which is wider than the docs' model table.

`DeepSeek-Flash` answers on both routes (Anthropic `/anthropic` and OpenAI
`/v1`), and its thinking contract differs from M3.1 and M4 in the one place that
matters for a toggle:

| shape | result |
|---|---|
| `thinking: {"type":"adaptive"}` + `output_config.effort` (low / max / xhigh) | 200, thinking blocks returned |
| `thinking: {"type":"disabled"}` | 200, no thinking |
| `output_config.effort: "none"` | 200, no thinking |
| legacy `thinking: {"type":"enabled","budget_tokens": N}` | 200, budget ignored: N = 200 / 2000 / 16000 gave 725 / 702 / 758 thinking tokens on one prompt |
| tool use | works, `stop_reason: tool_use` |

M3.1 and M4 both **400** on `disabled` and on `effort: none`; DeepSeek-Flash
accepts them. A request shape that is a hard error on the MiniMax line is a
working off-switch here, so a config copied between the two silently changes
meaning.

Whether the effort levels separate thinking volume on this model is NOT
measured. Do not plan spend around its effort levels until a converging task has
been sampled across them.

## Calling a model directly (bypassing Hermes)

To compare models, benchmark them, or script a prompt, call the
Anthropic-compat endpoint yourself instead of routing through Hermes: the
model under test then differs from the model running the test.

- Base URL `https://api.minimax.io/anthropic`, path `/v1/messages`.
- Auth is the plan key, as a bearer token, with `anthropic-version:
  2023-06-01` alongside it.
- Body: `model`, `max_tokens`, `messages`, and optionally
  `output_config.effort` (`low | medium | high | xhigh | max`).
- Omit `thinking` entirely; passing `thinking.type` fails on M3.1-Flash.
- The response carries `usage.input_tokens` / `usage.output_tokens` for
  the token cost per call and `content[].text` for the reply.
- `GET https://api.minimax.io/v1/models` lists what the key can reach
  (`data[].id`: M3.1-Flash, M3, M2.7, M2.5, M2.1, M2, plus `-highspeed`
  variants).

Run the comparison with `output_config.effort: low` unless the question
is about reasoning quality. The effort knob dominates both latency and
output tokens, so comparing across effort levels measures the knob, not
the models.

Method for a model bake-off: `references/model-bakeoff.md`.

## Image understanding

`MiniMax-M3.1-Flash` accepts image content blocks on the Anthropic-compat endpoint:

```json
{"type":"image","source":{"type":"base64","media_type":"image/png","data":"<base64>"}}
```

**Hermes already routes this natively** — `agent/image_routing.py:391`
`decide_image_input_mode()` returns `"native"` for `provider=minimax, model=MiniMax-M3.1-Flash`, so an
image pasted into chat goes straight to MiniMax as a content block. The `vision_analyze` *tool* is a
separate auxiliary path (`auxiliary.vision.provider`) for describing images the model cannot see.

## Which endpoints the Token Plan covers

Live-probed working with the plain `sk-cp-` key (no PAYG key needed): chat (both Anthropic- and
OpenAI-compat), model list, server-side `web_search` tool, image generation (`/v1/image_generation`,
model `image-01`), speech (`/v1/t2a_v2`, model `speech-02-hd`), video generation, and quota.
The `hermes-plugin-minimax-video` catalog entry asks for a separate `MINIMAX_PAYG_KEY` — that is
the plugin author's choice, not a platform constraint; video works with the plan key.
