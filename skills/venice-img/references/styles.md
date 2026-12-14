# Style recipes (image)

`chroma`, the CLI default, leans photoreal or 3D-render even when the prompt says
"illustration". For a drawn look, switch model and put the style words at the FRONT
of the prompt: these models weight leading tokens more, and a style phrase buried
after the subject is routinely ignored.

| Look | Model | Prompt opener | Notes |
|---|---|---|---|
| 3D animated film | `chroma` | "stylized 3D animated film look, detailed fur" | default. Drop the opener and it goes photoreal |
| Ink + watercolor, picture book | `venice-sd35` | "hand-drawn ink and watercolor illustration, visible pen lines, loose washes, textured paper" | pass `-n "3d render, photorealistic, cgi, photo"`; skipping the negative prompt is what lets the render look creep back in |
| Flat 2D comic, thick outlines | `venice-sd35` | "flat 2d cartoon drawing, thick black outlines, cel shading, comic book style" | the most readable graphic result, and the best at holding a facial expression |
| Engraving, old print | `venice-sd35` | "classic engraving, fine hatch lines, print" | reads grim rather than dynamic |
| Pencil sketch | `z-image-turbo` | "pencil sketch drawing with ink outlines and light watercolor" | cheapest iteration, but softens expressions toward neutral or sad |
| Anime-style lineart | `wai-Illustrious` | describe the drawing ("bold ink outlines, flat colors, character sheet") instead of naming the genre | the genre vocabulary is the most filter-sensitive phrasing, see the block rule in SKILL.md; `venice-sd35` is the fallback when it blocks |

## Expression control

Models drift toward neutral or sad faces. To hold an attitude, name the concrete
features rather than the adjective: "furrowed brow, half-lidded eyes, toothy grin,
arms crossed" survives a render far better than "tough". Adjective-only prompts
("a tough looking bear") return a bear standing next to a pile of attitude cues
and none of the attitude.

## Delivering a style batch

1. One variant per candidate model, in one command or one parallel batch.
2. Vision-check each file, then rank them and say which one to take.
3. Send them as `MEDIA:` lines in that order.
4. Report the batch cost in cents at the end; it is $0.01 per image on these models.
