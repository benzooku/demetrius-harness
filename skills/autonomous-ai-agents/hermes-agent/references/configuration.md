# Configuration, Toolsets & Voice

Edit with `hermes config edit` or `hermes config set section.key value`.
Full reference: https://hermes-agent.nousresearch.com/docs/user-guide/configuration

### Config Sections (most-used keys)

| Section | Key options |
|---------|-------------|
| `model` | `default`, `provider`, `base_url`, `api_key`, `context_length`, `aliases` |
| `agent` | `max_turns` (90), `tool_use_enforcement`, `service_tier`, `verify_on_stop` |
| `terminal` | `backend` (local/docker/ssh/modal/daytona/singularity), `cwd`, `timeout` (180) |
| `compression` | `enabled`, `threshold` (0.50), `threshold_tokens` (null = no cap), `target_ratio` (0.20), `model_thresholds` |
| `display` | `skin`, `interface` (cli/tui), `language`, `show_reasoning`, `show_cost`, `pet` |
| `approvals` | `mode` (smart/manual/off), `timeout`, `cron_mode` |
| `stt` | `enabled`, `provider` (local/groq/openai/mistral/elevenlabs/deepinfra) |
| `tts` | `provider` (edge/elevenlabs/openai/minimax/mistral/neutts/gemini/piper/kittentts/deepinfra/xai) |
| `memory` | `memory_enabled`, `user_profile_enabled`, `provider`, `write_approval` |
| `security` | `redact_secrets`, `website_blocklist` |
| `delegation` | `model`, `provider`, `max_concurrent_children`, `max_iterations` (50), `max_spawn_depth` |
| `checkpoints` | `enabled`, `max_snapshots` (50) |
| `curator` | `enabled`, `consolidate` (false, opt-in aux-model consolidation), `interval_hours`, `stale_after_days` |

`hermes config check` reports sections missing from an older config.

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
- A compression change applies to the NEXT session. The compressor is built when the agent is constructed, so a running session keeps the old trigger even though `config.yaml` already shows the new value.

Compute the real trigger instead of guessing — `hermes config get compression` only echoes the raw values. Use the bundled probe, which reads the live config and resolves the window from the model table:

```bash
cd ~/.hermes/hermes-agent && venv/bin/python ~/.hermes/skills/autonomous-ai-agents/hermes-agent/scripts/compression-trigger.py
```

It prints the window, the raw percentage-derived trigger, and the effective trigger for several output reservations, including the one from `agent.max_tokens` if you pass `--max-tokens N`. Inline equivalent for a one-off:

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
