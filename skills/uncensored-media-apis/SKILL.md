---
name: uncensored-media-apis
description: Use when picking an NSFW-capable image/video API.
---

# Uncensored image + video APIs

Research snapshot 2026-11-28. Prices and policies move fast, re-verify before recommending.

## Legal first (EU/DE)

- **EU AI Act Art 5(1)(ba), applies from 2026-12-02** (inserted by Reg (EU) 2026/1744, Digital Omnibus): prohibits using AI systems that generate realistic intimate images of an **identifiable natural person** without their explicit consent. Purely fictional/non-identifiable adults are out of scope. Fines up to €35M or 7% turnover.
- **DE "Gesetz gegen digitale Gewalt" draft, §184k StGB** (Cabinet approved 2026-10-07, Bundesrat discussed 2026-11-22, not yet in force): up to 2 years for producing or making accessible image material showing a **specific person** (or something that seriously appears to be a specific person) naked or in sexual acts, including AI-generated. Real-person likeness is the line, not the nudity.
- **AI Act Art 50** transparency (from 2026-08-02) covers *deployers in professional activity*. Purely personal non-professional use is excluded (Art 2(10)).
- So: fictional adult characters are fine. Real-person likeness, deepfakes, and anything involving minors are off limits everywhere and at every provider.

## Providers that allow adult output

| Provider | Status | Image | Video | Notes |
|---|---|---|---|---|
| **Venice.ai** | Allowed in writing | Lustify v8 / Lustify SDXL / Chroma / Anime / Z-Image Turbo, $0.01/img | Wan 2.7 Enhanced (uncensored), $0.1287/s @1080p | OpenAI-compatible, base `https://api.venice.ai/api/v1`. Image needs `safe_mode:false` (default true = blur). **Video has no `safe_mode` — pick an uncensored model variant.** x402/USDC = no account, no card. Lustify v8 is Private (zero data retention). |
| **Mage.space** | Allowed | SDXL / SD1.5 / Z-Image 10 gems, Chroma 35, Mango 42 ($0.001/gem → $0.01/img) | Wan 2.2 40 gems, LTX 20 gems | `https://api.mage.space/v1/{arch}/generate`, async poll. Allowed for adults; **lab-run models (GPT Image, Grok, Nano Banana, Wan 3.0, Seedance, Seedream) keep their own maker filters — Mage cannot override those.** Blocks minors, NCII, real-person likeness. |
| **18models** | Allowed in writing (published Content Policy) | Qwen-Image 3.0, Z-Image Turbo | Wan 2.7/3.0, Seedance 2.0/2.5, HappyHorse — all `-uncensored` SKUs | One endpoint `POST https://api.18models.ai/ent/v2/generate`, poll `GET /ent/v2/tasks/{id}`. Prices per second: wan3.0 1080p $0.23059/s, wan2.7 1080p $0.16937/s, happyhorse-1.1 1080p $0.12452/s, seedance-2.0-mini 720p $0.09936/s. Media inputs must be **public http(s) URLs**, base64/data: rejected. Crypto wallet billing, no card network. Operator: HYPERVERSE MEDIA LIMITED, Cyprus. |
| **PiAPI** | Allowed in writing (NSFW policy page) | Seedream 5.0 Lite | Seedance 2.0 | `-less-restriction` variants, +10% over strict. seedance-2 720p $0.22/s, seedream-5-lite 2K $0.035/img. Rejection on less-restriction is final (credits refunded, no retry). $0.50 free credits on signup, then pay-as-you-go. |
| **WaveSpeed.ai** | De facto ("Spicy" SKUs) | — | Wan 2.6/2.7 + Seedance 1.5/2.0 + Vidu Q3 "image-to-video-spicy", from $0.15/run, Seedance 2.0 $0.60/run | No written allowance; terms ban NCII and illegal porn only. |
| **Eachlabs** | De facto | — | `enable_safety_checker:false` on Wan 2.6, Seedream 4.5 | |
| **Civitai Orchestration** | Not guaranteed | `allowMatureContent:true` | — | Only yellow Buzz pays NSFW work. civitai.com is SFW, civitai.red is NSFW (crypto). |
| **Runware** | Terms ban minors + likeness training only | `safety.checkContent:false`, `safety.blockContent:false`; result carries `NSFWContent:true` | same | Cheapest at scale: Flux schnell ~$0.0013/img, Z-Image $0.0045. |
| **Replicate** | Not guaranteed | `disable_safety_checker:true` | per-model | Community NSFW models exist but can be pulled. Terms ban NCII + illegal porn. |

## Providers that prohibit explicit content

fal.ai (AUP explicit), Novita (since 2026-08-05, AUP §5(7)), Stability AI (since 2026-09-30), Together AI, Segmind, RunDiffusion, SiliconFlow, getimg.ai, Runware *terms* (but not its API switches), official Alibaba Model Studio Wan, xAI, Black Forest Labs' own API.

Civitai split April 2026: civitai.com = SFW cards, civitai.red = NSFW crypto only.

## Recommendation

- **Images**: Venice.ai Lustify v8 (`safe_mode:false`) at $0.01/img, or Mage SDXL at $0.01. Venice = best documented explicit path + private. Mage = best breadth (image+video+audio+Characters on one key).
- **Video**: 18models Wan 3.0 / Wan 2.7 `-uncensored` (written policy, crypto billing), or Venice `wan-2-7-enhanced-*` ($0.1287/s, native audio, 15s, 1080p).
- **Self-host**: ComfyUI is the only zero-platform-filter route. GPU rental is the filter — Runpod bans porn; check Vast.ai host-level terms. Wan2.2 Remix / Wan2.2_LightX2V_4Step_Uncensored on HF; Civitai's nsfw-api org has community fine-tunes.
- **Never** use MiniMax for explicit. Verified: image-01 and MiniMax-H3-Image both run an input keyword filter (`1026 input new_sensitive`) AND an output filter (`1027`). Ceiling is artistic nudity. H3-Image lives at `POST /v1/images/generations`, legacy image-01 at `POST /v1/image_generation`.

## Verification recipe

Vendor policy pages lie; test before committing. For any candidate:
1. Generate one nude prompt, check for a prompt-level rejection code.
2. Generate the same prompt 6+ times to measure the *output* filter pass rate (image-01 was ~1/6).
3. Inspect the output visually for actual nudity vs. a blurred/suggestive substitute.
4. Re-read the AUP for the specific provider the request routes to, not the reseller.
