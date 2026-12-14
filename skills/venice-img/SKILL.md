---
name: venice-img
description: Generate images via the local venice-img CLI (Venice.ai).
version: 1.0.0
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [image-generation, venice, api]
---

> **This skill is the whole Venice surface on this host.** The endpoint
> reference that used to live in seven separate skills now lives here, under
> `references/` -- read the one you need with
> `skill_view("venice-img", file_path="references/<name>.md")`:
>
> | file | covers |
> |---|---|
> | `references/image-generate.md` | `POST /image/generate`, `POST /images/generations`, `GET /image/styles`, request fields |
> | `references/image-edit.md` | `POST /image/edit`, `POST /image/multi-edit`, inpainting, upscaling |
> | `references/models.md` | `GET /models` (+ `?type` filter), model capabilities, constraints, pricing |
> | `references/errors.md` | error body shapes: `StandardError`, `DetailedError`, `context_length_exceeded`, upstream errors |
> | `references/api-keys.md` | `GET/POST/PATCH/DELETE /api_keys`, rate limits, two-step key creation |
> | `references/billing.md` | DIEM / EARNED_CREDITS / BUNDLED_CREDITS / USD consumption priority, dashboards |
> | `references/x402.md` | `POST /x402/top-up`, `GET /x402/balance/{wallet}`, per-request USDC settlement |

## When to Use

- The user asks for an image, picture, illustration, portrait, or "make me a
  picture of X" on this host.
- The user asks for a video, clip, animation, or "animate this" on this host.
- The user asks for explicit / NSFW / erotic imagery. Use Venice, not MiniMax
  (MiniMax filters both input and output).
- The user asks to upscale, edit, or re-generate an existing image from Venice.

# Venice image generation on this host

Local CLI: `~/.hermes/bin/venice-img` for images, `~/.hermes/bin/venice-video` for
video. `venice-img` calls the Venice-native `POST /api/v1/image/generate` endpoint,
writes webp files to `~/images/venice/`, and prints the saved path on stdout
(diagnostics on stderr).

`venice-video` calls the async `/video/quote` -> `/video/queue` ->
`/video/retrieve` loop, writes mp4 to `~/videos/venice/`.

Use it for any image or video generation request on this host, especially
explicit/NSFW: it is the only path here that keeps Venice's blur filter off.

## Setup state (this host)

- Key lives in `~/.hermes/.env` as `VENICE_API_KEY` (set via
  `hermes config set VENICE_API_KEY <key>`; the CLI reads the file directly, so
  no restart needed).
- The CLI resolves its env file from `$HERMES_HOME/.env` first, then falls back
  to `~/.hermes/.env`. So every Hermes profile on this host can use it even
  without its own key, but each profile should still have its own copy
  (see "Other profiles" below).
- Key format: `VENICE_INFERENCE_KEY_<42 chars>`. Inference-only, never admin.
- No subscription needed. Pay per use: buy USD credits on
  venice.ai/settings/api, or stake DIEM, or pay per request via x402/USDC.
- the user's key is set and working: tier `paid`, $5 USD credit loaded, accessPermitted.
  Balance after the first test images: $4.98. ~500 images left on that balance.
- Check balance with `venice-img --balance` (or `venice-video --quote` for a price).
- Verified live 2026-11-29: chroma photoreal portrait OK, lustify-v8 explicit nude
  OK (unblurred, unblacked-out, no watermark), longcat-distilled video OK
  (mp4/h264, 1280x704, 8.08s for a 5s request).

## Usage

```bash
venice-img "prompt"                      # defaults: chroma, safe_mode OFF
venice-img "prompt" -m lustify-v8 -n "clothes, text" -s 1024x1024
venice-img "prompt" --seed 42 -v 2        # fixed seed, 2 variants
venice-img "prompt" --dry-run             # print the request body
```

Flags: `-m` model, `-n` negative prompt, `-s WxH` (max 1280, multiple of 8),
`--aspect-ratio` (e.g. 16:9, aspect-ratio models only), `--resolution` (1K/2K),
`-t` steps, `-c` cfg, `--seed`, `-v` variants (1-4), `--style`,
`--safe` (re-enable the filter), `--watermark` (keep Venice watermark, default
hidden), `-o` out dir, `--balance`, `--dry-run`.

The CLI reads live model constraints from `GET /models?type=image` (cached a day at
`~/.hermes/cache/venice-models.json`) and picks the right fields per model:
width/height for pixel-sized models, `aspect_ratio` (+ `resolution`) for
aspect-ratio models. It warns when you pass a negative prompt to a model that
silently drops it.

Output size: Venice returns ~1.5x the requested size (asked 896x1152, got
1344x1728). Real cost is $0.01 per image regardless of size.

## Uncensored models

Venice marks models with `model_spec.uncensored: true`. Six image models carry it.
All six are `privacy: private`, meaning Venice does not log prompt or response.
Prices are per image, USD.

| Model | Use it for | Price | Prompt cap | Steps | Neg. prompt | Sizing |
|---|---|---|---|---|---|---|
| `chroma` | photoreal, FLUX.1-schnell base. Default | $0.01 | 7500 | 10 | no | width/height |
| `lustify-v8` | most uncensored SDXL. Best for explicit photoreal | $0.01 | 1500 | 30 (max 50) | yes | width/height |
| `lustify-v7` | previous lustify version, tagged `most_uncensored` | $0.01 | 1500 | 20 (max 50) | yes | width/height |
| `lustify-sdxl` | original lustify checkpoint | $0.01 | 1500 | 20 (max 50) | yes | width/height |
| `wai-Illustrious` | anime illustration, incl. uncensored adult | $0.01 | 1500 | 25 (max 30) | yes | width/height |
| `krea-2-turbo` | photoreal, Krea 2 Turbo, 8 steps | $0.04 (1K) / $0.06 (2K) | 5000 | 8 | no | aspect_ratio + resolution |

Private but NOT flagged uncensored, still worth knowing:

| Model | Use it for | Price | Prompt cap | Neg. prompt | Sizing |
|---|---|---|---|---|---|
| `z-image-turbo` | fastest, best default for iteration. Tagged `fastest` | $0.01 | 7500 | no | width/height |
| `venice-sd35` | artistic / painterly SD3.5 Large | $0.01 | 1500 | yes | width/height |
| `grok-imagine-image` | photoreal, xAI, 1K/2K | $0.03 / $0.04 | 7500 | no | aspect_ratio + resolution |
| `grok-imagine-image-2-0` | newer Grok Imagine | $0.07 / $0.10 | 7500 | no | aspect_ratio + resolution |
| `hunyuan-image-v3` | instruction-heavy prompts, reasons first | $0.09 | 3000 | no | aspect_ratio |

Everything else (`flux-2-pro`, `qwen-image-*`, `seedream-*`, `nano-banana-*`,
`gpt-image-*`, `ideogram-*`, `krea-v2-*`, `krea-3`, `recraft-*`, `muse-image`,
`luma-uni-1*`, `minimax-h3-image`, `mai-image-*`, `flux-3-image`,
`wan-2-7-*`, `gpt-image-1-5`) is `anonymized` and runs third-party filters that
`safe_mode: false` cannot bypass. Do not reach for those when explicitness matters.

`qwen-image` carries the `highest_quality` trait but is anonymized and
rejects `width`/`height` with a 400 (use `aspect_ratio`).

### Picking a model

- Explicit photoreal: `lustify-v8`. It is the `most_uncensored` trait holder and
  the only one that takes a negative prompt AND has 50 steps.
- Explicit photoreal on a budget with long prompts: `chroma`. 7500 chars, but no
  negative prompt and only 10 steps.
- Explicit anime: `wai-Illustrious`.
- Explicit at 2K with resolution control: `krea-2-turbo` (costs 4-6x more).
- Quick iteration: `z-image-turbo` (8 steps, $0.01, 7500 chars).

### Drawn and illustrative styles

`chroma` (the CLI default) leans photoreal or 3D-render even when the prompt says "illustration". When the user wants a drawn look, pick the model by the look and put the style words first in the prompt. Style recipes and the model that delivers each: `references/styles.md`.

Two rules that apply to every style request:

- A request for a different look ("more drawn", "less realistic") is answered by running one variant per candidate model in a single batch, not by re-rolling one model, because these models differ far more than seeds do.
- Look at every output with vision before presenting it. Faces and paws break often enough that one of two variants is usually unusable; name the one to discard and why.

## Gotchas

- `safe_mode: false` is what disables the blur. It is the CLI default. It does NOT
  disable Venice's own content classifier: a policy-blocked prompt returns HTTP 200
  with `x-venice-is-content-violation: true` and a blacked-out image, no charge.
  The CLI exits 2 in that case.
- Prompt caps are per model (1500 chars for the SDXL/anime family). Long prompts
  get a 400, not a truncation.
- `negative_prompt` is silently dropped by models that do not support it. It only
  works on `lustify-*`, `wai-Illustrious`, `venice-sd35`, `qwen-image-*`, `wan-2-7-*`.
  The CLI warns when you use `-n` with a model that ignores it.
- `variants > 1` needs `return_binary: false` (the CLI uses JSON, so it works).
- Do NOT route Venice through Hermes' native `image_gen` tool: the OpenAI-compatible
  `/images/generations` endpoint caps prompts at 1500 chars, ignores `negative_prompt`,
  and defaults `moderation` to `auto` (= safe mode ON), which blurs explicit output.
  The script exists to avoid exactly that.
- A blocked image is not charged. A successful one costs $0.01 (image models).
- A filter block is not a verdict on the subject. Innocuous prompts get blocked on wording alone, most often attitude words ("cocky smirk"), clothing words ("leather jacket") or genre words ("anime", "cel shaded", "lineart"). The block prints `BLOCKED by Venice content filter (not charged)` with no output path. Reword the prompt and rerun instead of switching model or dropping the subject.
- Named characters from books, films and TV are not reproduced by these models. Generate the generic lookalike the prompt describes and say plainly that it is not the actual character, rather than letting the file pass as the real thing. Same line as real-person likeness: fictional characters are fine, identifiable people are not.

## Legal line (DE/EU)

Fictional adults: fine. Real-person likeness: not fine. EU AI Act Art 5(1)(ba)
applies from 2026-12-02 and bans realistic intimate images of identifiable natural
persons without consent (up to €35M / 7% turnover). The DE draft
"Gesetz gegen digitale Gewalt" (§184k StGB) is at Bundesrat, not yet in force.

## Videos

Yes. Separate CLI: `~/.hermes/bin/venice-video`. Async (quote -> queue -> poll), same key, same balance.

```bash
venice-video "prompt" -m longcat-distilled-text-to-video --aspect 16:9 -d 5s
venice-video "prompt" -m minimax-h3-chili-text-to-video --aspect 9:16 -d 10s
venice-video "prompt" -i start.png -m wan-3-0-image-to-video -d 5s   # image-to-video
venice-video "prompt" --quote                                       # price only, free
```

Flags: `-m` model, `-d` duration, `-i` start frame (path or URL), `--end-image`,
`--aspect` (required when the model lists aspect ratios), `--resolution`,
`--audio`, `-n` negative, `--ref` reference image (repeatable), `--quote`,
`--dry-run`, `-o` out dir (default `~/videos/venice`).

Video output is mp4/h264. Output landed at 1280x704 / 25fps / 8.08s for a
requested 5s 16:9 clip. A 5s clip took about 2.5 minutes wall clock including the
queue wait (the model's reported `average_execution_time` was 713s, which is a P80
estimate and ran long). Run it in the background, not in a foreground terminal
call, so a slow model does not blow your tool timeout after the credits are
already spent.

### Uncensored video models (47 of 160 carry `uncensored: true`)

Prices from `POST /video/quote` (free, no charge). Quote before committing, prices move.

| Model | 5s | 10s | 15s | Res | Use it for |
|---|---|---|---|---|---|
| `longcat-distilled-text-to-video` | $0.09 | $0.18 | $0.26 | 720p | cheapest. text-to-video + image-to-video, `private` |
| `minimax-h3-chili-text-to-video` | $0.15 | $0.35 | $0.60 | 768P | best value. text-to-video + image-to-video, 7000 char prompt |
| `minimax-h3-max-text-to-video` | $0.36 | $0.72 | $1.08 | up to 1080P | `private` tier, 10000 char prompt, has `multi-angle` and `recast` variants |
| `wan-2-7-enhanced-text-to-video` | $0.64 | $1.29 | $1.93 | 1080p | 15s max, `wan-2-7-video-to-video` also uncensored |
| `wan-3-0-text-to-video` | $1.30 | $2.60 | $3.90 | 1080p | 30s max, `wan-3-0-pro-*` goes 2K/4K, `wan-3-0-prime-*` is faster |

Other uncensored families: `longcat-*` (full quality, ~2.7x the distilled price),
`minimax-h3-enhanced-*` ($0.81/5s, up to 2K), `minimax-h3-hyper-*` (768P),
`wan-2.6-*`, `wan-2.5-preview-*`, `wan-2-2-enhanced-image-to-video`,
`ovi-image-to-video` ($0.22, `private`).

Non-uncensored video (filtered, do not use for explicit): `seedance-2-*`,
`kling-v3/v4/o3-*`, `veo3.1-*`, `gemini-omni-*`, `flux-3-*`, `happyhorse-*`,
`pixverse-*`, `vidu-q3-*`, `runway-gen4-*`, `topaz-video-*` (upscale only).

### Video gotchas

- `aspect_ratio` is REQUIRED on models that list aspect ratios, and FORBIDDEN on
  models that do not (image-to-video models take the ratio from the input image).
  The CLI enforces both directions.
- The quote endpoint silently drops fields a model does not support. A successful
  quote does NOT prove the queue body is valid. The CLI validates against
  `GET /models?type=video` before quoting.
- Queue success != generation success. Content screening and provider errors
  surface on `/video/retrieve`, not on `/video/queue`. Most failures are refunded.
- `GET /models` lists `"Auto"` as the duration for upscale and video-to-video
  models, but the queue rejects the literal string. Omit `duration` instead.
- Do not send `resolution` to upscale models, they use `upscale_factor` (1/2/4).
- Local image paths are inlined as `data:` URLs. Big base64 payloads can trip
  `413`, keep inputs small.

## Other profiles on this host

The `lena` profile (`~/.hermes/profiles/lena/`) has her own copy of this skill at
`~/.hermes/profiles/lena/skills/venice-img/` and her own `VENICE_API_KEY` in
`~/.hermes/profiles/lena/.env`. Same key, same $5 balance.

To give another profile access:
1. `cp -r ~/.hermes/skills/venice-img ~/.hermes/profiles/<name>/skills/venice-img`
2. `HERMES_HOME=~/.hermes/profiles/<name> hermes config set VENICE_API_KEY <key>`
3. The skill list is rebuilt per session from the skills dir; no restart needed
   for a fresh session to see it.

Note: the CLI lives at `~/.hermes/bin/venice-img` (the default profile's bin),
which profiles do not get on PATH. Use the absolute path.

## Other skills installed

`venice-image-generate`, `venice-image-edit`, `venice-api-keys`, `venice-billing`,
`venice-errors`, `venice-models`, `venice-x402` (upstream, from veniceai/skills).
They document the raw API. The CLI covers the common path.