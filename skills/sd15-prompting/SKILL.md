---
name: sd15-prompting
description: Use when writing, debugging, or analyzing Stable Diffusion 1.5 prompts (txt2img, img2img, inpainting) for SD 1.5 checkpoints including realistic and NSFW use cases. Covers positive prompt structure, negative prompts, weights/BREAK syntax, samplers, CFG, hires fix, ADetailer, and anatomy fix LoRAs.
---

# SD 1.5 Prompting — Reference Card

## Mental model
SD 1.5 is a **77-token CLIP text encoder** trained on ~2B image-text pairs. It is **NOT** an instruction-follower — it's a soft retrieval engine. Prompts work as **weighted tag soup**, not sentences. SDXL/Flux changed this (natural language), but **SD 1.5 still rewards compressed, keyword-driven prompts**. Mixing the two styles produces muddy output.

**Implication:** write prompts as a comma-separated tag list ordered by salience, not prose.

**Process rule:** before delivering any SD 1.5 prompt longer than ~5 lines, mentally walk through the canonical 6-block structure below and verify you've used BREAK as the divider. A prompt that runs past one screen without `BREAK` separators is almost certainly leaking light into the subject, lens tokens onto skin, or wardrobe onto composition. The first version you produce should use the structure — don't ship a "wall of commas" prompt and plan to add BREAKs later if asked. User has flagged this twice as a real bug.

---

## 1. Positive prompt — canonical order

Most reliable order across 1.5 checkpoints (realistic + NSFW):

```
<subject identity/tags> BREAK
<pose / action / expression / camera angle> BREAK
<wardrobe / state / nudity level> BREAK
<environment / background / props> BREAK
<lighting> BREAK
<camera + lens + film stock + style> BREAK
<quality / aesthetic tags>
```

Rules of thumb:
- **Subject first.** SD weights heavily toward tokens near the start. Put what must appear in the image in the first 5–10 tokens.
- **BREAK is a hard separator.** Forces the model to treat following tags as a "new concept". Use it to keep subject / setting / style from bleeding into each other.
- **Style at the end.** "Photorealistic", "cinematic", "oil painting", "fashion editorial" come late so they color the rendering, not the subject.

---

## 2. Weight syntax

```
(tag)        → 1.1× emphasis (one paren)
((tag))      → 1.21× (two parens)
(tag:1.5)    → explicit 1.5×
[tag]        → 0.9× de-emphasis
[tag:0.5]    → explicit de-emphasis
(tag::0.5)   → alternate de-emphasis syntax (A1111)
(tag:0.0)    → effectively erase, keeps the token slot
<lora:name:weight>   → LoRA activation (weight typically 0.5–1.0)
BREAK                 → hard concept separator (A1111/Comfy)
[from:to:when]        → scheduled swap, e.g. [man:Henry Cavill:0.3]
```

Practical limits:
- Weights > 1.5 start to burn the image (color fringing, artifacts).
- Weights < 0.3 effectively disable.
- **Do not stack too many weighted tags.** Each `(x:y)` costs a token budget and a forward pass — 5–8 weighted tags is plenty.

---

## 3. The realistic / photographic toolbox

For photorealistic output, layer camera + lens + film stock:

```
shot on Canon EOS R5, 85mm f/1.4, shallow depth of field,
Kodak Portra 400 film, soft natural lighting,
skin pores, freckles, photograph
```

Useful tokens:
- **Lens:** 35mm, 50mm, 85mm portrait, 135mm telephoto
- **Film:** Kodak Portra 400/800, Cinestill 800T, Fuji Pro 400H, Agfa Vista
- **Lighting:** Rembrandt lighting, golden hour, rim lighting, butterfly lighting, softbox
- **Camera:** "shot on Nikon D850", "Hasselblad medium format", "iPhone 15 Pro photo"
- **Look:** "film grain", "light leaks", "cinematic color grading", "RAW photo"

---

## 4. Negative prompt — anatomy fix stack

This is the single biggest lever for usable SD 1.5 output. Use **embeddings + a tag list**:

**Step 1 — load these embeddings (drop .pt files into `embeddings/`):**
- `EasyNegative` (gdgsfsfs) — generic catch-all, near-universal.
- `badhandv5` / `BadHandV4` — fixes the most common anatomical failure.
- `FastNegativeV2` — alternative generic.
- `dangerhawk` — nudity/anatomy failures.
- `negative_hand` — backup hand fix.

Activate by **typing the embedding name into the negative prompt field**. It's a shorthand for ~100 negative concepts.

**Step 2 — tag stack to put alongside:**

```
(worst quality:1.4), (low quality:1.4), lowres, blurry,
bad anatomy, bad hands, extra fingers, fewer fingers,
extra limbs, missing arms, missing legs, fused fingers,
too many fingers, long neck, mutated hands, poorly drawn hands,
poorly drawn face, mutation, deformed, disfigured,
watermark, signature, text, username, logo,
jpeg artifacts, cropped, out of frame
```

For NSFW checkpoints, also include the safety gate:
```
nsfw, nude, naked, nipple, genitals, penis, vagina
```
…as a NEGATIVE for SFW checkpoints; **omit** these for NSFW-uncensored checkpoints (RealisticVision, epiCRealism, CyberRealistic, ChilloutMix).

---

## 5. Recommended base checkpoints (SD 1.5, 2026)

**Realistic:**
- **epiCRealism** — natural/candid look, ignores quality keywords (don't add "masterpiece, 8K").
- **RealisticVision v5/v6** — clean skin, conservative.
- **CyberRealistic** — cleanest skin texture.
- **MajicMix Realistic** — soft lighting bias.
- **ChilloutMix** — Asian-leaning realistic, popular for portraits.

**NSFW / uncensored (1.5):**
- **RealisticVision** (uncensored fork)
- **epiCRealism** (natural, doesn't need quality tags)
- **CyberRealistic** (clean skin)
- **Pony Diffusion V6 XL** — note: technically SDXL, but the tag/embedding workflow applies; tag-based, not natural language.

**Hentai / anime:**
- AnythingV5, Counterfeit, MeinaMix, Cetus-Mix.
- Add `EasyNegative` + `badhandv5`.

---

## 6. Sampler / steps / CFG cheatsheet

```
Sampler:     DPM++ 2M Karras  (best general default)
             DPM++ SDE Karras  (NSFW / organic, slightly slower)
             Euler a           (fast iteration)
             DDIM               (deterministic, img2img)
AVOID:       LMS, PLMS for NSFW (per hackaigc guide — worse anatomy).

Steps:       20–30 base
             + 10–15 with Hires Fix
             More steps ≠ better past ~35.

CFG scale:   6–7   photoreal
             7–8   general art
             9–12  anime / strong stylization
             3–4   epiCRealism (it overcooks at 7)
             > 12  burns (color fringing, halos)
```

---

## 7. Hires fix & upscaling

```
Hires fix:    ON
Upscaler:     4x-UltraSharp  (sharp, default)
              4x_RealisticRescaler  (skin-friendly)
              SwinIR_4x  (smooth)
Hires steps:  10–15
Denoising:    0.4–0.55 (lower = closer to base, higher = more detail/redraw)
Upscale by:   1.5x – 2.0x
```

Generate at 512×512 or 512×768 first (native 1.5 resolution), then hires-fix to 1024+. Going straight to 1024 produces duplicate-subject artifacts.

---

## 8. ADetailer — the anatomy post-processor

ADetailer runs a second-pass face/hand detector and re-generates those regions with a small inpaint. **The single biggest quality win in modern SD 1.5 workflows.**

Recommended ADetailer models (1.5):
- `face_yolov8n.pt` and `face_yolov8s.pt` (faces)
- `hand_yolov8n.pt` (hands)
- `person_yolov8n-seg.pt` (full body, NSFW use)

Inpaint denoising 0.35–0.45, inpaint padding 32, mask blur 4.

---

## 9. LoRAs that pay off

Realism / anatomy:
- **Detail Tweaker** (`add_detail:0.5–1.0`) — adds micro-detail without retraining.
- **epiCRealism Helper** — pairs with epiCRealism.
- **Skin detail / pore LoRAs** — for close-ups.

NSFW / fix:
- **Better bodies / anatomy LoRAs** — Civitai's top rated for 1.5 NSFW.
- **Hands fix LoRAs** — alternative to ADetailer; weaker but no second pass.

Style:
- **FilmGrain**, **AnalogFilm**, **Cinestill** LoRAs.
- **Fashion editorial / Vogue** LoRAs for portrait work.

Trigger the LoRA with `<lora:filename:weight>` and optionally add the trigger word from the model card.

---

## 10. Prompting for specific NSFW scenarios

The standard tag order works, with these additions:

**PIV / angle:** `POV from below`, `POV hands`, `from behind`, `over the shoulder`, `looking back at camera`

**Nudity levels (Danbooru-style tags for booru-trained checkpoints):**
```
nsfw, nude, naked
topless
bottomless
completely nude
fully nude
```

**Body descriptors (booru tag convention):**
```
large breasts, small breasts, medium breasts
curvy, slim, athletic, toned
wide hips, thick thighs
```

**Acts / poses:**
```
spread legs, lying on back, on all fours, doggystyle
missionary, cowgirl, reverse cowgirl
sitting on lap, bent over, against wall
```

For **realistic** checkpoints use natural-language equivalents:
```
"lying on her back, legs apart, looking at camera,
soft window light, intimate, boudoir photography"
```

---

## 11. Common failure modes → fixes

| Symptom | Cause | Fix |
|---|---|---|
| Extra / fused fingers | CLIP under-trained on hands | ADetailer hand + badhandv5 + lower CFG |
| Burnt / saturated colors | CFG too high or too many weighted tags | CFG 6–7, fewer `(x:1.5)`, simpler prompt |
| Duplicate people | Native resolution too high | Generate 512×768, use hires-fix |
| Plastic skin | Wrong checkpoint + too many "smooth skin" tags | Switch to CyberRealistic; drop smooth-skin tokens |
| Censored NSFW | Safety filter / wrong checkpoint | Use uncensored fork, disable safety checker |
| Subject ignores pose | Pose buried late in prompt | Move pose tags to position 2–5, before wardrobe |
| Manga bleeds into realistic photo | Anime checkpoint merge | Add `anime, manga, illustration` to negative |
| Blurry output | Steps too low or denoise too high in hires | Steps 25+ base, 0.4–0.5 hires denoise |

---

## 12. Sandner-specific structure (the second link)

The sandner.art guide pushes a **BREAK-separated, camera-heavy** structure for SD 1.5 photorealism:

```
base prompt BREAK
character BREAK
building
(background inside dark, moody:1.3),
POV, nikon d850,
film stock photograph, kodak portra 400,
camera f1.6 lens,
rich colors, hyper realistic, lifelike texture,
dramatic lighting,
cinestill 800 rimlight
(editorial photograph) BREAK
sfw
(1woman:1.1),
(winter clothes:1.2),
scarf, winter coat,
view from back,
(highly detailed face:1.4),
(smile:0.7) BREAK
snowy house, cracked wall, decrepit
```

Sandner's negative: `(semi-realistic, cgi, 3d, render, sketch, cartoon, drawing, anime:1.4)`.

**Why this structure works for SD 1.5:** BREAK prevents the camera/lens tokens from leaking into the subject's appearance, and prevents the wardrobe from pulling lighting. Treat each BREAK block as a sealed mini-prompt.

---

## 13. The "minimal viable prompt" for SD 1.5 realistic

If you only write 15 tags, write these:

```
1girl, solo, looking at viewer,
portrait, depth of field,
natural skin texture, skin pores,
soft lighting, golden hour,
shot on Sony A7III, 85mm f/1.8,
RAW photo, film grain,
photorealistic, 8k uhd,
highly detailed
```

Negative: `EasyNegative, badhandv5, (worst quality:1.4), (low quality:1.4), blurry, watermark, text, signature, bad anatomy, extra fingers, deformed`

That's enough to get usable output from any realistic checkpoint, before you start adding specifics.

---

## Sources used
- supagruen.github.io Stable Diffusion 1.5 Cheat Sheet (parsed directly)
- sandner.art Ultimate Guide to SD 1.5 Photorealism (via search snippets — page is JS-rendered)
- hackaigc NSFW Prompt Tips, aiAllure NSFW Prompting Masterclass, flirton.ai NSFW prompts
- Stable Diffusion Art prompt guide, neurocanvas prompting guide
- aiarty, mikhail-bot, artpromptsgenerator negative prompt lists
- Reddit r/StableDiffusion, offlinecreator 2026 ranking, jenxi.com checkpoint guide
