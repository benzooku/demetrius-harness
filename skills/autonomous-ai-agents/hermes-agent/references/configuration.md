# Configuration, Toolsets & Voice

Edit with `hermes config edit` or `hermes config set section.key value`.
Full reference: https://hermes-agent.nousresearch.com/docs/user-guide/configuration

### Config Sections (most-used keys)

| Section | Key options |
|---|---|
| `model` | `default`, `provider`, `base_url`, `api_key`, `api_mode`, `context_length`, `aliases` |
| `agent` | `max_turns` (90), `tool_use_enforcement`, `service_tier`, `verify_on_stop` |
| `terminal` | `backend` (local/docker/ssh/modal/daytona/singularity), `cwd`, `timeout` (180) |
| `compression` | `enabled`, `threshold` (0.50), `threshold_tokens` (null = no cap), `target_ratio` (0.20), `model_thresholds` |
| `display` | `skin`, `interface` (cli/tui), `language`, `show_reasoning`, `show_cost`, `pet` |
| `approvals` | `mode` (smart/manual/off), `timeout`, `cron_mode` |
| `stt` | `enabled`, `provider` (local/groq/openai/mistral/elevenlabs/deepinfra) |
| `tts` | `provider` (edge/elevenlabs/openai/minimax/mistral/neutts/gemini/piper/kittentts/deepinfra/xai) |
| `memory` | `memory_enabled`, `user_profile_enabled`, `provider`, `write_approval` |
| `security` | `redact_secrets`, `website_blocklist` |
| `web` | `backend`, `search_backend`, `extract_backend`, `keyless_fallback`, `keyless_rescue`, `provider_tier`, `cache_ttl_minutes` |
| `delegation` | `model`, `provider`, `base_url`, `api_mode`, `reasoning_effort`, `max_concurrent_children`, `max_iterations` (50), `max_spawn_depth` |
| `checkpoints` | `enabled`, `max_snapshots` (50) |
| `curator` | `enabled`, `consolidate` (false, opt-in aux-model consolidation), `interval_hours`, `stale_after_days` |

`hermes config check` reports sections missing from an older config.

### Where a setting actually lives (per profile, and defaults merged in)

Two traps that make a cross-profile audit lie:

- **Config is per profile and nothing is inherited.** `~/.hermes/config.yaml`
  is the DEFAULT profile's file; every `~/.hermes/profiles/<name>/config.yaml`
  is its own. A key set in one profile says nothing about the others, so
  "make X apply everywhere" means editing every profile's file. Audit with one
  loop:
  ```bash
  for h in ~/.hermes ~/.hermes/profiles/*/; do
    printf '%-40s ' "$h"
    HERMES_HOME="$h" hermes config get compression.threshold 2>&1 | tr -d '\n'
    echo
  done
  ```
  `HERMES_HOME` (not `HERMES_PROFILE`) is what selects the file, for both
  `config get` and `config set`.

- **`cd` into a profile's directory selects NOTHING.** `hermes config set`
  resolves its target from `HERMES_HOME` in the environment, and a shell that
  already exports one (a desktop or gateway session does) keeps it. The write
  lands in a profile you did not intend and reports success. `cd` gives false
  confidence that you are in the right place. Select the target explicitly on
  EVERY command, and read the path the tool prints back:
  ```bash
  HERMES_HOME=~/.hermes/profiles/<p> hermes config path   # verify BEFORE writing
  HERMES_HOME=~/.hermes/profiles/<p> hermes config set <section>.<key> <value>
  ```
- **`hermes config get <section>` returns shipped DEFAULTS merged with your
  file.** A section that does not exist in `config.yaml` still prints a full
  block of defaults, so `config get` cannot tell you what you pinned. Read the
  YAML for the pinned values and diff against the shipped defaults:
  ```bash
  cd ~/.hermes/hermes-agent && venv/bin/python -c "
  import json; from hermes_cli.config_defaults import DEFAULT_CONFIG
  print(json.dumps(DEFAULT_CONFIG['compression'], indent=2))"
  ```
  `config set` writes ONLY the key you set into the file; the rest of the
  effective section keeps coming from the defaults at runtime. Treat "equal to
  the shipped default" as "unset" when deciding which profiles need a change.

### Context compression trigger (what actually fires compaction)

`compression.threshold` and `compression.threshold_tokens` are the same knob in two units, and `threshold_tokens` is a **ceiling on top of** the percentage, not an override.

Resolution order (source: `agent/context_compressor.py`):

1. `threshold` (fraction of the window) is resolved per model via `compression.model_thresholds` (keyed by model name, optional `provider:` prefix), falling back to the global value.
2. Windows under 512K get a raise-only floor: the effective percent is pushed up to 0.75.
3. Percent becomes tokens: `int((context_length - max_tokens) * threshold_percent)`, then floored at `MINIMUM_CONTEXT_LENGTH` (64K) so a 1M model does not compress at 50% of 1M. The floor is capped at 85% of the effective window when it is the binding term.
4. `threshold_tokens` (absolute token count, default `null` = no cap) is clamped to the window and applied as `min(computed, cap)`.

Consequences worth stating out loud to a user:

- The cap can only pull the trigger **down**. Set `threshold: 0.2` with `threshold_tokens: 400000` and the percentage wins at 200k.
- The trigger is computed against the **effective input window** (`context_length - max_tokens`), because the provider reserves output space from the same window. So "half the window" is NOT half the window: on a 1M model with a 4096-token reservation, `threshold: 0.5` derives 497,952, not 500,000. The larger the reservation, the further below the round number it lands. Never tell a user the trigger is "exactly N" when a cap is not what binds.
- To make the trigger land on an exact token count, either drop the cap and let the ratio be the only knob, or choose the ratio so the derived value is at or above the cap and let the cap clamp it (cap 500000 + ratio 0.5 on a 1M window derives 497,952 — the *ratio* wins, so the cap never binds and the trigger is 497,952, not 500000).
- A non-default `threshold` that looks oddly precise usually came from an earlier computed experiment; check whether it is still doing anything before assuming it is the active knob.
- A compression change applies to the NEXT agent construction, and WHEN that is depends on the surface. On a gateway-backed session (Discord, desktop) `compression.*` is in the gateway's `_CACHE_BUSTING_CONFIG_KEYS`, so the next inbound message rebuilds the agent and the new trigger is live from that turn — no restart, no new session. In a CLI or TUI process the agent is constructed once and lives for the process, so the running session keeps the old trigger and the change applies when you start the next session. The compressor is built when the agent is constructed either way; what differs is when that happens.
- The cap is redundant-but-harmless when it equals the ratio-derived value. Setting `threshold: 0.6` with `threshold_tokens: 600000` on a 1M window derives 600,000 from the ratio and clamps to the same number. Say which knob binds rather than reporting the round number as if the cap produced it.

Compute the real trigger instead of guessing — `hermes config get compression` only echoes the raw values. Use the bundled probe, which reads the live config and resolves the window from the model table:

```bash
cd ~/.hermes/hermes-agent && HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}" \
  venv/bin/python "$HERMES_HOME/skills/autonomous-ai-agents/hermes-agent/scripts/compression-trigger.py"
```

Two traps in that command:

- **Export `HERMES_HOME` for the active profile.** The probe reads `config.yaml` from `$HERMES_HOME` and falls back to `~/.hermes`. Under a profile (`~/.hermes/profiles/<name>/`) the fallback silently reads the DEFAULT profile's config and prints another model's threshold.
- **Use `venv/bin/python` and the repo's own resolver.** The probe imports `hermes_yaml`, which the system `python3` cannot load; a `ModuleNotFoundError` there says nothing about the code.

It prints the window, the raw percentage-derived trigger, and the effective trigger for several output reservations, including the one from `agent.max_tokens` if you pass `--max-tokens N`. Pick the row that matches the real reservation:

```bash
cd ~/.hermes/hermes-agent && venv/bin/python -c "
from providers import get_provider_profile
p = get_provider_profile('<provider>')
print(p.implicit_max_output_tokens(model='<model>', base_url='<base_url>'))"
```

`None` means no reservation, so the trigger is exactly `window * threshold`. A number means the effective window is `context_length - that`, and the trigger is `int((context_length - that) * threshold)`.

Reading a trigger that already fired is cheaper than probing: grep the agent log for the preflight line, which carries the real numbers (`~N tokens >= M threshold (model X, ctx Y)`). `M` is the trigger that fired, `Y` the resolved window. Comparing `M` against `0.5*Y` vs `0.75*Y` tells you whether the small-window raise floor applied. Inline equivalent for a one-off:

```bash
cd ~/.hermes/hermes-agent && venv/bin/python -c "
import sys; sys.path.insert(0,'.')
from agent.context_compressor import ContextCompressor
from agent.model_metadata import DEFAULT_CONTEXT_LENGTHS
ctx = DEFAULT_CONTEXT_LENGTHS['minimax-m3']
print('window', ctx)
for mt in (None, 32768, 65536):
    print(mt, ContextCompressor._compute_threshold_tokens(ctx, 0.46, mt))"
```

To confirm a config edit landed, read it back with `hermes config get compression.threshold` and `hermes config get compression.threshold_tokens` — `hermes config set` prints the path it wrote, but a second read is the proof.

Use `venv/bin/python` for every probe that imports Hermes modules: the system `python3` cannot import `ruamel.yaml`, and the `hermes` launcher points at a third interpreter, so an import failure there says nothing about the code.

Shipped defaults are the reference for "is this value default or user-set":

```bash
cd ~/.hermes/hermes-agent && venv/bin/python -c "
import json; from hermes_cli.config_defaults import DEFAULT_CONFIG
print(json.dumps(DEFAULT_CONFIG['compression'], indent=2))"
```

### Always-on skills (`skills.auto_load`)

A skill listed in `skills.auto_load` has its FULL body injected into the system prompt of every new session, so the agent follows it without being asked to load it. Use it for standing house rules (style, editing discipline, a method that applies to every task); leave ordinary task skills alone.

```bash
hermes config set skills.auto_load '["unslop", "ponytail"]'
```

Verify with Hermes' own loader rather than by reading config.yaml — it reports unresolved names and the rendered size:

```bash
cd ~/.hermes/hermes-agent && venv/bin/python -c "
import yaml; from agent.skill_commands import build_auto_load_prompt
cfg=yaml.safe_load(open('$HERMES_HOME/config.yaml'))
p,loaded,missing=build_auto_load_prompt(None,cfg); print(loaded, missing, len(p))"
```

- Use `venv/bin/python` for this probe: the system `python3` cannot import `ruamel.yaml`, and the `hermes` launcher points at a third interpreter, so a failed import there says nothing about the config.
- The change applies to the NEXT session only. A running session's system prompt is cached for prompt stability, so never try to force it in mid-conversation.
- Auto-loaded skills are skipped in agent forks that set `skip_context_files` (delegate children, curator/review forks, gateway hygiene agents). When such a child must obey the rule, restate it in the child's prompt.
- Auto-load injects on every surface, including cron and one-shot CLI sessions. A skill whose guidance only makes sense for interactive work costs prompt budget for nothing there.

### Toolsets

Enable/disable via `hermes tools` (interactive) or `hermes tools enable/disable NAME`.
Full enumeration: `TOOLSETS` dict in `toolsets.py` (`_HERMES_CORE_TOOLS` is the default bundle most platforms inherit).

| Toolset | What it provides |
|---------|-----------------|
| `web` / `search` | Web search + extraction / search-only subset |
| `browser` | Browser automation (Browserbase, Camofox, or local Chromium) |
| `terminal` | Shell commands and process management |
| `file` | File read/write/search/patch |
| `code_execution` | Sandboxed Python execution |
| `coding` | Code-editing helpers (LSP-backed) |
| `computer_use` | Desktop GUI control (cua-driver) |
| `vision` | Image analysis |
| `image_gen` | Image generation and image-to-image editing |
| `video` / `video_gen` | Video analysis / video generation |
| `x_search` | X (Twitter) search (X OAuth or API key) |
| `tts` | Text-to-speech |
| `skills` | Skill browsing and management |
| `memory` | Persistent cross-session memory |
| `session_search` | Search past conversations |
| `context_engine` | Pluggable context-engine hooks |
| `project` | Named multi-folder workspace tools |
| `delegation` | Subagent task delegation |
| `cronjob` | Scheduled task management |
| `clarify` | Ask user clarifying questions |
| `todo` | In-session task planning |
| `kanban` | Multi-agent work-queue tools (gated to workers) |
| `debugging` | Extra introspection tools (off by default) |
| `safe` | Minimal low-risk toolset for locked-down sessions |
| `discord`, `discord_admin`, `feishu_doc`, `feishu_drive`, `yuanbao` | Service integrations (gated on their credentials). `homeassistant` (`ha_*` tools) and `spotify` (`spotify_*` tools) are not built in: they come from the `homeassistant` / `spotify` catalog plugins (`hermes plugins install <name>`) |

Tool changes take effect on `/reset` (new session) — never mid-conversation, to preserve prompt caching.

### A plugin can be enabled while its tools are switched off

`plugins.enabled` and `agent.disabled_toolsets` are independent gates, and the
toolset subtraction wins. A plugin listed in `plugins.enabled` whose toolset name
also appears in `agent.disabled_toolsets` loads and registers nothing the model can
call. A browser plugin is the common case: the plugin ships the `browser_*` tools
under its own toolset name (for example `camofox`), and a profile that disables the
core `browser` toolset for headless reasons often disables the plugin's name in the
same list.

Check both before concluding a capability is missing or a plugin is broken:

```bash
HERMES_HOME=~/.hermes/profiles/<p> hermes config get plugins.enabled
HERMES_HOME=~/.hermes/profiles/<p> hermes config get agent.disabled_toolsets
```

Removing the toolset name from `disabled_toolsets` is what actually exposes the
tools; enabling the plugin alone is not enough. A plugin's own settings file or env
var can still gate it after that (a self-hosted browser backend typically needs its
URL set before the tools appear), so read the plugin's `plugin.yaml` `requires_env`
rather than assuming the toolset is the last gate.

`hermes tools` needs a real terminal and refuses to run through a pipe, so it cannot
enumerate toolsets from a tool call. Read `TOOLSETS` in `tools/toolsets.py` for the
built-in names, and the plugin's `plugin.yaml` for the toolset a plugin registers.

### A plugin toolset is not in the core TOOLSETS registry

A plugin-registered toolset name is absent from `TOOLSETS` in `tools/toolsets.py`,
because the core registry only lists core-bundled toolsets. "Not in the registry"
is therefore not evidence that a plugin is broken or inactive — the plugin
registers its tools at load time, outside that dict. Check the plugin's own
`plugin.yaml` for the toolset name it claims, and check whether the CORE still
bundles the same feature: a core that still ships its own Camofox backend
makes the plugin register nothing on purpose, because two owners of the same
tool names would collide. A core that no longer bundles it (no
`tools/browser_camofox.py`) is what makes the plugin the active owner.

### Proving a plugin's tool works without a session

Removing the toolset from `disabled_toolsets` is necessary but does not prove
the tool works, and the toolset only becomes callable in the NEXT session. To
verify now, drive the plugin's own handler from the Hermes checkout, not the
server directly:

- The plugin's client reads its configuration through Hermes' secret scope, so a
  bare shell gets an empty base URL and every call fails with a scheme-less URL
  error. Export the plugin's env var and `HERMES_HOME` for the active profile.
- The plugin's modules use RELATIVE imports, so importing them as loose files
  fails with "attempted relative import with no known parent package". Load the
  plugin as a package (a spec with `submodule_search_locations`) instead.
- The server may require per-identity parameters (a user id and a session key)
  that the plugin's handler layer derives for you. Calling the raw client
  without them fails with a param error that looks like a server bug; calling
  the plugin's handler with a task id derives them.
- The plugin's own venv may be needed for its dependencies.

Then drive one real page through the handler and read the returned title and
text back. A server that answers a health endpoint proves it is up, not that
the tool works.

### A plugin aux task that inherits a core block does not inherit the route

A plugin registers an auxiliary slot with `inherit_from: "vision"` (or another core
block) so it follows the operator's settings. The route keys — `provider`, `model`,
`base_url`, `api_key`, `api_mode`, `key_env`, `reasoning_effort` — are stripped from
that inherited base unless the plugin holds
`plugins.entries.<id>.llm.allow_task_override`. Non-route policy (timeout,
concurrency) always inherits.

So pinning `auxiliary.vision` does NOT steer a plugin task that inherits from it:
that task keeps the main model's route, which is how a background plugin call ends
up on the session's provider when you believed you had moved it. To steer such a
task, pin the route on the task's own `auxiliary.<task>` block, and confirm by
probing what the resolver returns rather than by reading the config.

### Writing list-valued settings

`hermes config set` parses a list or mapping literal as YAML, so
`agent.disabled_toolsets '["browser"]'` stores a real list rather than a string that
every reader ignores. Some list slots also accept a bare name as a single entry
(`agent.disabled_toolsets`, `skills.disabled`). A literal that looks structured but
does not parse is refused rather than stored as text.

### The agent's own file tools cannot write config.yaml

`write_file` and `patch` REFUSE `config.yaml` (and the profile variants) as a
protected security-sensitive file — the write fails, it does not silently
corrupt. `hermes config set <key> <value>` is the only write path, and it
writes just that key.

`config set` targets the profile named by `$HERMES_HOME`, NOT the working
directory, and it reports the path it wrote. Read that path back before
assuming the write landed in the profile you meant — `cd` into a profile
directory selects nothing.

### Pointing a provider at a different wire protocol

`model.base_url` plus `model.api_mode` select the protocol. Two values matter:

- `chat_completions` — the OpenAI-compatible `/v1` shape.
- `anthropic_messages` — the Anthropic Messages shape, used by every
  `*/anthropic` compatible endpoint.

A `base_url` ending in `/anthropic` also re-detects the mode by itself, so an
explicit `api_mode` is belt-and-braces. The same pair goes on `delegation:`
when subagents must use the same route as the session.

Changing a route does NOT carry the old protocol's parameters across: the
per-route wire shape differs (reasoning fields, thinking blocks, token
counters), so re-verify the request against the NEW endpoint rather than
assuming the old verification still holds.

## Voice

### STT (Voice → Text)

Voice messages from messaging platforms are auto-transcribed.

```yaml
stt:
  enabled: true
  provider: local   # local (faster-whisper, free) | groq | openai | mistral | elevenlabs | deepinfra
  local:
    model: base     # tiny, base, small, medium, large-v3, turbo
```

Auto-detect priority: local faster-whisper (`python -c "import pm; pm.sync_venv(['stt-whisper'], explicit=True)"`) → Groq (`GROQ_API_KEY`, free tier) → OpenAI (`VOICE_TOOLS_OPENAI_KEY`) → Mistral Voxtral (`MISTRAL_API_KEY`).

### TTS (Text → Voice)

| Provider | Env var | Free? |
|----------|---------|-------|
| Edge TTS (default) | None | Yes |
| ElevenLabs | `ELEVENLABS_API_KEY` | Free tier |
| OpenAI | `VOICE_TOOLS_OPENAI_KEY` | Paid |
| MiniMax | `MINIMAX_API_KEY` | Paid |
| Mistral | `MISTRAL_API_KEY` | Paid |
| Gemini | `GOOGLE_API_KEY` | Free tier |
| NeuTTS / Piper / KittenTTS (local) | None | Free |

Voice commands: `/voice on` (voice-to-voice), `/voice tts` (always voice), `/voice off`.
