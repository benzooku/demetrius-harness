---
name: hermes-voice-pipeline
description: "Use when wiring Hermes voice or debugging silent speech."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [voice, tts, stt, speech, whisper, edge-tts, minimax, qwen3-tts, turn-detection, desktop]
    related_skills: [hermes-agent]
---

# Hermes voice pipeline

## When to use

- Wiring or debugging Hermes voice (STT / TTS / turn detection) on CLI, TUI or desktop.
- Voice replies come out silent, in the wrong language, or in the wrong voice.
- Choosing a TTS engine for German, or deciding whether Qwen3-TTS is viable on the current box.
- Adding a custom TTS/STT engine (command provider or OpenAI-compatible server).

Hermes already ships the full voice stack. **Do not build a pipeline from scratch** — turn
detection, STT, the LLM turn and TTS are implemented and wired for the desktop app.

## The four stages and where they live

| Stage | Code | Notes |
|---|---|---|
| Turn detection | `tools/voice_mode.py` | RMS gate (`SILENCE_RMS_THRESHOLD = 200`), `silence_duration` default **3.0 s**. NOT semantic. |
| STT | `tools/transcription_tools.py`, `transcription_local.py`, `transcription_cloud.py` | local faster-whisper / groq / openai / mistral / xai / elevenlabs / deepinfra + `stt.providers.<name>` command registry |
| LLM turn | normal agent turn | full toolset, memory, approvals; `auxiliary.voice_chat` slot lets voice turns use a cheaper model |
| TTS | `tools/tts_tool.py`, `tts_streaming.py`, `tts_command_provider.py` | edge/elevenlabs/openai/minimax/mistral/gemini/xai/deepinfra/neutts/kittentts/piper + any command provider |

## Desktop topology (remote gateway)

Desktop app connects to a headless gateway over tailnet. Two paths, chosen by `voice.client_direct`
(default true):

- **client-direct** — desktop calls the STT/TTS provider itself, using credentials fetched from
  `GET /api/audio/voice-config`. Audio never touches the gateway.
- **relay** — `POST /api/audio/transcribe` (STT) and WS `/api/audio/speak-stream` (per-sentence PCM).

Server-host-only providers (local whisper, edge, minimax, command providers) always relay. That is
expected, not a bug.

Live transcription: `stt.streaming: true` — openai / xai / elevenlabs only; local/groq/mistral/
deepinfra stay on the file path. Barge-in, wake word, hallucination filter and stop phrases work
without extra config.

## Pitfalls (each one costs real time)

0. **The desktop's barge-in monitor kills the turn it just started.** Symptom: the STT transcript
   lands in the chat, the model starts generating, and ~1 s later the turn dies with
   `status=interrupted` / `reason=interrupted_during_api_call` and the UI shows
   "Your request was not processed". Log fingerprint:

   ```
   tui prompt accepted: kind=user chars=6        <- the transcript was submitted fine
   run_agent: Interrupt requested (hard): explicit stop requested   <- ~1.2 s later
   run_agent: Anthropic client aborted (stream_interrupt_abort ...)
   Turn ended: reason=interrupted_during_api_call
   ```

   Cause: `use-voice-conversation.ts` keeps the **mic live through the generation phase** and arms
   `ensureBargeMonitor()`. `monitorSpeechDuringPlayback` (`src/lib/voice-barge-in.ts`) calibrates a
   quiet floor for `CALIBRATION_MS = 400` then trips on `SUSTAINED_MS = 300` of majority-above-
   trigger. During generation `isPlaying()` is false, so the floor is calibrated from a silent room
   -> trigger collapses to `MIN_TRIGGER_LEVEL = 0.075` -> residual mic energy (chair, keyboard, the
   tail of the utterance) trips it -> `onSpeech` -> `if (busyRef.current) onInterrupt()` ->
   `session.interrupt` -> hard interrupt of the live turn. The 1.2 s latency matches
   400 ms calibration + 300 ms sustain + rAF cadence.

   Fix: `voice.barge_in: false`. The desktop honours it
   (`applyBargeInEnabledFromConfig` -> `$bargeInEnabled`; `ensureBargeMonitor` returns early) and the
   gateway honours it (`_arm_barge_listener_if_enabled`). It is NOT a one-shot pref, so a config
   refresh picks it up. Trade-off: you can no longer talk over the agent to interrupt it.

1. **`edge-tts` upstream pin is stale.** Hermes pins `edge-tts==7.2.7` in `pyproject.toml`, which
   **403s** against Bing's current endpoint. Edge is the DEFAULT TTS provider, so this breaks
   voice out of the box. Fix:
   ```bash
   # bump the pin so pm does not revert it
   # pyproject.toml: edge-tts = ["edge-tts==7.3.1"]
   UV=$(ls ~/.hermes/tools/uv-*/uv | head -1)
   for P in ~/.hermes/hermes-agent/venv/bin/python3 ~/.hermes/installs/*/environments/*/venv/bin/python3; do
     VIRTUAL_ENV=$(dirname $(dirname $P)) $UV pip install "edge-tts==7.3.1"
   done
   ```
   A **Hermes update reverts the pin** — re-check after every upgrade. Worth an upstream issue.
   `installs/*/environments/*/venv` have **no pip**; use `uv pip install --python <venv>/bin/python3`.

2. **`stt.language` default is `"en"`** and it *corrupts German* — Whisper outputs English words
   for German audio. Set `stt.language: ""` (auto). Auto-detect handles German reliably
   (p = 0.96–0.99 even on 0.8 s clips). Note the desktop sends `lang=en` to the local provider too
   when `stt.language` is set — clearing it is what fixes the relay path.

3. **`voice.auto_tts: true` does NOT turn on desktop read-aloud.** The desktop's read-aloud toggle
   is a LOCAL pref in `localStorage` under `hermes.desktop.autoSpeakReplies`, default **false**.
   `applyAutoSpeakFromConfig` seeds it from `voice.auto_tts` **once**, and only while
   `autoSpeakChosen` is false — `setAutoSpeakReplies` latches `autoSpeakChosen = true` forever.
   So the seed fires on the FIRST config load with whatever `voice.auto_tts` was then, writes the
   value into localStorage, and the server-side value is ignored from then on. Changing
   `voice.auto_tts` on the gateway can never reach an already-seeded desktop.
   **The user must click the "speak replies" toggle in the desktop's voice fan.** Only the
   dictation path needs it: the voice-conversation path speaks replies on its own
   (`feedSpeechSession` / `settleAfterSpeech`).

8. **`voice.auto_tts: true` makes EVERY gateway reply speak — not just desktop read-aloud.**
   The desktop latch (pitfall 3) is the *desktop* side, but the same flag is ALSO the messaging
   gateway's global default, and it is read by `_should_send_voice_reply` (gateway/run_voice.py)
   as the FALLBACK whenever the chat has no explicit `/voice` mode:

   ```python
   if not (voice_mode == "all" or (voice_mode == "voice_only" and is_voice_input)
           or (voice_mode is None and adapter_auto_tts)):
       return False
   ```

   `adapter_auto_tts` is `adapter._should_auto_tts_for_chat(chat_id)`, which resolves to
   `chat_id in enabled_set or (chat_id not in disabled_set and _auto_tts_default)`.
   So with `auto_tts: true`, a chat with **no** `/voice` entry speaks on EVERY reply — plain
   text included. Symptom: "the bot sends a voice message in every response on Discord".

   **`/voice off` is per-chat and does not generalise.** `gateway_voice_mode.json` is keyed
   `discord:<chat_id>`; one chat set to `off` leaves every OTHER chat on the global default.
   To silence a platform: `voice.auto_tts: false` (global) AND drop the `tts` toolset from
   `platform_toolsets.<platform>` so the agent can't call `text_to_speech` there either.

   `_auto_tts_default` is synced into the adapter only at connect time
   (`_sync_voice_mode_state_to_adapter`), so **the config edit needs a gateway restart** to
   take effect — flipping the flag in `config.yaml` alone changes nothing live.

   Verify without sending a real message — resolve the same decision offline:
   ```bash
   env -u PYTHONPATH HERMES_HOME=~/.hermes venv/bin/python3 -c "
   import json; from hermes_cli.config import load_config
   cfg=load_config(); d=bool((cfg.get('voice') or {}).get('auto_tts',False))
   modes=json.load(open('~/.hermes/gateway_voice_mode.json'))
   for chat in ['<chat_id>']:
       vm=modes.get(f'discord:{chat}')
       fires=(vm=='all') or (vm=='voice_only') or (vm is None and d)
       print(chat, vm, 'FIRES:', bool(fires))"
   ```

9. **Restarting the gateway on this box: SIGUSR1, not `systemctl`.** `hermes gateway restart`
   and `systemctl restart hermes-gateway` both need root, and this box has **no passwordless
   sudo** (`sudo -n` fails with "no new privileges"). But the gateway is owned by `$USER` and
   systemd's unit has `Restart=always` + `RestartForceExitStatus=75`, and the gateway handles
   SIGUSR1 as an in-band graceful restart (`_start_gateway_make_restart_signal_handler` →
   `request_restart(via_service=True)` → exit 75 → systemd respawns it):

   ```bash
   PID=$(python3 -c "import json;print(json.load(open('~/.hermes/gateway_state.json'))['pid'])")
   kill -USR1 "$PID"   # drains turns (~30s with a cron job in flight), then respawns
   ```

   A full restart took ~60s (drain + exit + respawn + Discord reconnect); poll
   `gateway_state.json` for a changed `pid` and `platforms.discord.state == "connected"`.
   The gateway unit is SEPARATE from `hermes-dashboard.service`, so restarting it does not
   drop the desktop session — check `/proc/<pid>/cgroup` before assuming otherwise.

## Command provider contract (both TTS and STT)

```yaml
tts:
  provider: mytts                 # any name not in the builtin list
  providers:
    mytts:
      type: command
      command: "my-cli --in {input_path} --out {output_path}"
      output_format: mp3           # mp3|wav|ogg|flac|m4a|aac|amr|opus
      voice_compatible: true      # opt in to Telegram/Discord voice bubbles
      timeout: 120
      env_passthrough: [MY_KEY]
```

Placeholders (quote-aware rendering; `{{`/`}}` stay literal):
`{input_path}` `{text_path}` `{output_path}` `{format}` `{voice}` `{model}` `{speed}`.
Exit 0 + a non-empty audio file = success; non-zero exit = Hermes reports a TTS error.
STT equivalent: `stt.providers.<name>` with `{input_path}` / `{output_path}`, output_format
`txt|json|srt|vtt`.

4. **Hermes does NOT chain TTS providers.** `tools/tts_tool.py::_select_builtin_engine` picks one
   provider; a failure yields **silence**, not a fallback. To get a fallback you must write a
   command provider that tries providers itself.

5. **`hermes config set tts.providers.<name>.<key>` needs `--force`** — the CLI doesn't know
   user-defined provider paths. The "not a recognized config key" warning afterwards is expected;
   `tts.providers.*` is a user-extension namespace.

6. **`pm.sync_venv` exports a `PYTHONPATH` pointing at the python-3.14 `installs` env**, which
   shadows the 3.11 `hermes-agent/venv` and breaks numpy (cp314 `.so` in a cp311 venv). Run ad-hoc
   venv commands with `env -u PYTHONPATH`.

7. **Command providers scrub secrets** from the child env. Pass needed vars via
   `env_passthrough: [VAR]` in the provider config.

## Proving the desktop path works without the desktop

The desktop's relay endpoints can be exercised directly against the gateway's own FastAPI app
(bypass the WS auth, keep the real provider chain):

```python
import hermes_cli.web_routers.audio as audio_mod
audio_mod._ws_auth_ok = lambda ws: True
audio_mod._ws_request_is_allowed = lambda ws: True
app = FastAPI(); app.include_router(audio_mod.router)
# TestClient(app).post("/api/audio/transcribe", json={"data_url": "data:audio/mpeg;base64,..."})
# TestClient(app).websocket_connect("/api/audio/speak-stream") -> {"text": ...}, {"done": true}
```

A working relay returns a **non-empty PCM stream** (`{"type":"start","sample_rate":24000}` then
binary frames). If that passes but the desktop is silent, the fault is on the desktop side
(read-aloud toggle, playback permission) — not in the server's speech chain.

## OpenAI-compatible local servers (the clean path for Qwen3-TTS)

Any server exposing `POST /v1/audio/speech` + `POST /v1/audio/transcriptions` plugs in via
`tts.openai.base_url` / `stt.openai.base_url`. Verified working end-to-end through Hermes'
`_generate_openai_tts` and `transcribe_audio`, including client-direct resolution.

Note: Hermes sends `response_format="text"` for model `whisper-1` and `"json"` otherwise — a
local STT server must honour that field.

## Choosing TTS for German — measured, don't guess

On a weak 4-core CPU (i5-7400, no GPU, AVX2):

| Engine | RTF | German WER | Notes |
|---|---|---|---|
| MiniMax `speech-02-hd` | 1.6–2.4 s | ~0 | 3 German voices: `German_FriendlyMan`, `German_SweetLady`, `German_PlayfulMan` |
| Edge TTS | 0.65–1.32 s | ~0 | free; `de-DE-KatjaNeural`, `de-DE-FlorianMultilingualNeural` |
| Kokoro-ONNX Q8 | 0.82 | 0.14 | best **local** German; needs `espeak-ng` |
| Piper `de_DE-thorsten-medium` | 0.11 | 0.86 short / 0.13 long | GPL, robotic, bad on short utterances |
| KittenTTS mini 0.8 | 0.33 | **1.14** | **English-only in practice — mangles German** |
| Qwen3-TTS 0.6B | **20.5** | — | wants a GPU; 3.4 GB RAM, 68 s load |

**Always bench intelligibility (WER via Whisper transcribing the TTS output), not just speed.**
KittenTTS looks ideal on RTF + license alone and is unusable in German.

Qwen3-TTS (Apache-2.0, voice cloning) is only viable on a GPU box exposed as an
OpenAI-compatible server on the tailnet.

## Verify your own setup

```bash
# effective config + live TTS/STT through Hermes' own code
cd ~/.hermes/hermes-agent && env -u PYTHONPATH venv/bin/python3 -c "
import os,sys,json; sys.path.insert(0,'.'); os.environ['HERMES_HOME']=os.path.expanduser('~/.hermes')
from hermes_cli.config import load_env; load_env()
import tools.tts_tool as tt, tools.transcription_tools as ttools
print(json.loads(tt.text_to_speech_tool('Guten Tag the user.'))['success'])
print(ttools.transcribe_audio('/path/to/german.wav'))"

# what the desktop would call directly
cd ~/.hermes/hermes-agent && env -u PYTHONPATH venv/bin/python3 -c "
import os,sys,json; sys.path.insert(0,'.'); os.environ['HERMES_HOME']=os.path.expanduser('~/.hermes')
from hermes_cli.config import load_env; load_env()
from tools.voice_client_config import resolve_client_voice_config
print(json.dumps(resolve_client_voice_config(), indent=1))"
```

Round-trip every TTS voice through STT to confirm it is actually speaking the language you expect.

## Turn detection

The one genuinely weak link: a fixed RMS-silence timer, not semantic end-of-turn detection.
Cheap fix: `voice.silence_duration: 1.5` (default 3.0). Real fix: LiveKit's ONNX turn-detector
(`livekit/turn-detector`, <500 MB RAM, CPU, 14 languages) — that is a **code change** to
`tools/voice_mode.py`, not a config flag. LiveKit's plugin is deprecated; the model is still the
thing to integrate.
