# Providers & Model Aliases

Set via `hermes model` (picker) or `hermes setup`. 35+ provider profiles ship as
plugins under `plugins/model-providers/`; user plugins of the same name override.
Full docs: https://hermes-agent.nousresearch.com/docs/integrations/providers

### Providers

| Provider | Auth | Key env var(s) |
|----------|------|----------------|
| openrouter | API key | `OPENROUTER_API_KEY` |
| anthropic | API key | `ANTHROPIC_API_KEY` (also `CLAUDE_CODE_OAUTH_TOKEN`) |
| nous | OAuth device code | `hermes auth add nous` (or `NOUS_API_KEY`) |
| openai-codex | OAuth | `hermes auth add openai-codex` |
| qwen-oauth | OAuth | `hermes auth add qwen-oauth` |
| minimax-oauth | OAuth | `hermes auth add minimax-oauth` |
| copilot | Token | `COPILOT_GITHUB_TOKEN` / `GH_TOKEN` (Copilot device flow — `gh auth login` tokens do NOT work) |
| copilot-acp | External CLI | Copilot CLI on PATH or `COPILOT_CLI_PATH` |
| gemini | API key | `GOOGLE_API_KEY` or `GEMINI_API_KEY` |
| xai | API key | `XAI_API_KEY` (SuperGrok OAuth also supported) |
| deepseek | API key | `DEEPSEEK_API_KEY` |
| zai (GLM) | API key | `GLM_API_KEY` / `ZAI_API_KEY` |
| minimax / minimax-cn | API key | `MINIMAX_API_KEY` / `MINIMAX_CN_API_KEY` |
| kimi-coding / -cn | API key | `KIMI_API_KEY` / `KIMI_CN_API_KEY` |
| alibaba (+coding-plan) | API key | `DASHSCOPE_API_KEY` / `ALIBABA_CODING_PLAN_API_KEY` |
| xiaomi | API key | `XIAOMI_API_KEY` |
| huggingface | Token | `HF_TOKEN` |
| fireworks / novita / nvidia / deepinfra / gmi / arcee / stepfun / upstage / kilocode / ai-gateway / opencode-zen / opencode-go / ollama-cloud | API key | `<NAME>_API_KEY` |
| bedrock / vertex / azure-foundry | Cloud SDK / key | AWS SDK creds / Vertex ADC / `AZURE_FOUNDRY_API_KEY` |
| custom | Config | `model.base_url` + `model.api_key` in config.yaml |

Multiple credentials per provider pool and rotate automatically (`hermes auth`).
Fallback chain when the primary fails: `hermes fallback add|remove|list`.

### User-defined model aliases

Work with `/model <name>` in CLI and every gateway platform. Resolved by
`hermes_cli/model_switch.py::resolve_alias()`; user aliases are checked BEFORE
the built-in table, so a user `sonnet`/`grok` shadows the built-in.

```yaml
# Full form
model_aliases:
  fav:
    model: claude-sonnet-4.6
    provider: anthropic
  local-qwen:
    model: qwen3.5:397b
    provider: custom
    base_url: "https://ollama.com/v1"
  theta:
    model: theta-1
    provider: custom
    base_url: "https://theta.example.com/v1"
    key_env: THETA_API_KEY        # or: api_key: "${THETA_API_KEY}"

# Short form ("provider/model"), also via CLI:
#   hermes config set model.aliases.fav openrouter/anthropic/claude-sonnet-4.6
model:
  aliases:
    fav: openrouter/anthropic/claude-sonnet-4.6
```

`/model fav` — session-scoped; add `--global` to persist as default.

An alias with its own `base_url` authenticates with its own credential
(`api_key`, which also accepts a `"${VAR}"` reference, or `key_env`). With
neither set the key is resolved from the alias HOST, never carried over from
the provider that was active before the switch.

Built-in aliases (catalog-resolved against the active provider): `sonnet`,
`opus`, `haiku`, `claude`, `gpt5`, `gpt`, `codex`, `o3`, `o4`, `gemini`,
`deepseek`, `grok`, `llama`, `qwen`, `minimax`, `nemotron`, `kimi`, `glm`,
`step`, `mimo`, `trinity`.

### Traps

**`hermes config set model_aliases.<name>.<key>` warns that the key is not
recognized** and suggests `model_overrides.<name>.<key>`. The warning is the
key-schema guardrail, which does not know `model_aliases` subkeys; the value is
saved and `model_aliases` is read by
`hermes_cli/model_switch.py::_load_direct_aliases()`. Do not "fix" it by
switching to the suggested section — `model_overrides` is a different section
with a different schema. Confirm with `hermes config get model_aliases` and one
real `-m <name>` run, which is the only check that proves resolution works.

**An alias with its own `base_url` resolves as `provider=custom`, not as its
declared `provider`.** The alias switch clears `api_mode` so the wire protocol
is re-detected from the URL, and the alias endpoint wins over the declared
provider. The alias still works, but it bypasses that provider profile's
per-model wiring (reasoning knobs, credential handling). Let an alias inherit
the session route by dropping its `base_url` unless it must point somewhere
else. Confirm the resolved route in the agent log, which prints
`provider=... model=...` per turn.

**A model absent from the models.dev catalog has no context window**, so Hermes
falls back to the unknown-model default (200K) and compacts far too early. Pin it
explicitly before trusting a long session on a newly released model:

```bash
hermes config set model_overrides.<provider>.<model-id>.context_window 1000000
```

Schema keys: `context_window`, `supports_tools`, `supports_vision`,
`supports_reasoning`, `model_family`. An explicit `<provider>.<model-id>` entry
always wins over the catalog; `<provider>._default` only fills gaps for models
the catalog does not know. Verify through the resolver
(`agent/models_dev.py::_override_context_window(provider, model)`) rather than
the config readback, and check the argument order — passing `(model, provider)`
returns `None` and reads exactly like an override that never applied.

### A model the API offers but the picker does not list

The `/model` picker is not a live `/models` query. Each provider row is filled
from a CURATED per-provider list in the checkout,
`hermes_cli/models_catalog_static.py::_PROVIDER_MODELS` (e.g. `_MINIMAX_MODELS`),
with the live endpoint used only as a refresh/fallback layer. A model id the
vendor ships but the curated list does not mention simply has no picker row —
no error, no warning, it is just absent.

Distinguish the failure shapes before touching anything:

1. **Vendor does not offer it.** Ask the provider's own model-listing endpoint
   directly, with the key that the profile already holds, on EVERY route the
   provider exposes — an OpenAI-compatible route and an Anthropic-compatible
   route answer on different paths and different auth headers. Read the key
   from the environment in a script, never inline on a command line, and do
   not paste the response anywhere that persists.
2. **Vendor offers it, the picker does not.** The id is missing from
   `_PROVIDER_MODELS` for that provider slug. Cross-check the row the picker
   actually serves: `<profile>/provider_models_cache.json` — the provider's
   `models` list mirrors the curated list verbatim.
3. **Picker lists it, the config does not.** Config problem, not catalog.

Two traps here:

- **`model_aliases` do NOT create picker rows.** An alias is a typed-input
  shortcut (`/model m4`, `-m m4`); the picker shows only ids from the curated
  list. An alias can therefore work perfectly while the dropdown stays silent
  about the model, and "the alias is in my config" is NOT evidence the model is
  selectable. When a user says "I cannot select model X", check the curated
  list and the cache file before drawing any conclusion about their config.
- **The curated list is keyed by provider SLUG, not by base_url.** Switching a
  profile between an OpenAI `/v1` route and an Anthropic `/anthropic` route
  does not change which ids the picker offers, so a route change is never the
  cause of a missing row.

Fixing a missing row means editing the checkout, which `hermes update`
overwrites — re-apply after every update, or override the catalog from config
instead.
