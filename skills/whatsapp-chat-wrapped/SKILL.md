---
name: whatsapp-chat-wrapped
description: Use when the user sends a chat export to analyze or wrap.
category: productivity
version: 1.0.0
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [whatsapp, chat-export, stats, html-report, pdf]
    related_skills: [pdf, frontend-design, unslop]
---

# WhatsApp chat wrapped

Build a stats page ("wrapped") from a WhatsApp chat export: parse the transcript, compute
stats with a script, render a self-contained HTML page, and hand back a PDF plus an inline
preview.

## When to Use

Trigger on a chat export zip or transcript arriving with a request for stats, a wrapped
page, or "do the same for this chat". Also use it when a stat is asked for that needs
parsing the export: message counts, emoji stats, reply times, word frequencies, phrase
counts. Do not use it for drafting replies or summarising what a conversation was about.

**Not this skill:** if the ask is a profile of a person, a read on a relationship, or
"what are my chances" — that is `chat-export-analysis`, which starts from the same
export and produces an assessment instead of a page.

Once the workflow is known, the user expects it run without re-deriving it: unzip, script,
page, PDF, deliver. He says so explicitly when asking for a second chat.

## Procedure

1. **Unzip into scratch and look at the files before writing any parser.**
   `unzip -o -q <zip> -d <scratch>/<name>` then `find . -type f` and `head -12 chat.txt`.
   Two things decide the whole run: whether a media folder came with the export, and
   whether the sender names are the two you expect.

2. **Probe the transcript shape, do not assume it.**
   ```
   grep -oP '^\[[^\]]+\] [^:]+:' chat.txt | sed 's/^\[[^]]*\] //' | sort | uniq -c | sort -rn
   grep -oiP '<[a-z ]+ omitted>' chat.txt | sort | uniq -c
   grep -cP '\] - \[Call\]' chat.txt
   ```
   The sender tally is the important one. Some chats carry a third sender (a bot or
   assistant in the thread) and a two-name regex silently drops those messages, so every
   total downstream is wrong without anything looking broken.

3. **Run `scripts/analyze_chat.py <chat.txt> > stats.json`.** It takes the transcript path
   as its only argument, so a new chat is one command. Read the JSON; do not eyeball
   numbers out of the transcript.

4. **Build the page from `templates/wrapped.html`.** Keep its visual system (CSS variables,
   card grid, stacked bar, chip rows, month bars, hour heatmap). Swap the accent colour for
   the other person and fill in the numbers. Resist redesigning it per chat: the second and
   third chat should look like the first. Keep the n-word counter section on every chat
   once the user has asked for it once, even when the count is low, and report it in the reply
   too. He treats it as a standing section rather than a one-off request.

5. **Render it in the browser and read the screenshot**, then fix what is visibly wrong.
   Check the month chart specifically: the tallest bar's value label can escape the card's
   top border when the chart container has no headroom. Read every note you wrote against
   the numbers printed next to it, not just the layout: prose claims are the one class of
   bug the screenshot cannot see, because the page renders fine while the sentence is wrong.
   Reprint the PDF after any fix, since the PDF is the deliverable.

6. **Print to PDF with CDP** and deliver both:
   ```python
   cdp("Page.printToPDF", landscape=False, printBackground=True,
       paperWidth=8.27, paperHeight=11.69,
       marginTop=0.3, marginBottom=0.3, marginLeft=0.3, marginRight=0.3)
   ```
   `printBackground=True` is required, otherwise the dark theme prints as black text on
   white. Write the base64 out, then deliver the PDF with `MEDIA:` and the HTML with
   `::preview{file=...}`.

## Pitfalls

- **Strip inline base64 image blobs.** Exports can carry a raw `/9j/...` JPEG payload as a
  message body. Left in, it dominates character, word and longest-message stats. Rewrite
  those messages to `<image omitted>` at parse time.
- **Exclude media placeholder tokens from word frequencies.** "omitted", "sticker",
  "image", "video", "voice", "message" otherwise top the most-used-words list and bury the
  actual vocabulary.
- **Merge emoji modifiers into the preceding cluster.** Skin-tone modifiers
  (U+1F3FB to U+1F3FF), VS16 and ZWJ must attach to the base emoji, or a modifier counts as
  its own emoji and inflated totals appear (a praying-hands emoji showing up as 116 bare
  skin-tone swatches).
- **Match the sender with a capture group, never an alternation of known names.** A third
  participant must be counted, then excluded from the two-person comparison with a note on
  the page, so the visible rows reconcile with the headline total.
- **Verify the render with a screenshot, not the PDF's extracted text.** Column layouts
  extract as interleaved jumbled lines that look broken and are not.
- **Check every comparative claim against the number it describes.** "Almost double",
  "more than", "a third of" are the claims that survive a layout pass while being false,
  because the screenshot shows a well-formed sentence. Recompute the ratio before
  shipping, and when a claim is wrong, fix the sentence rather than softening it.
- **Reframe a sparse chat instead of shipping zero rows.** A chat with messages on a small
  fraction of its days will leave stock sections reading as broken: a media grid of zeros,
  an emoji row of two chips, a 3-day streak. Say in one line under the headline row what
  the chat actually is, and drop or rename the empty counters rather than printing `0`.
- **Render a median reply time under a minute as seconds.** The script reports minutes, so
  a fast chat yields values like 0.2 and 0.5. Those read as noise in a table; 12 sec and
  24 sec read as a finding.
- **Group vowel-stretched variants of a counted term into one table row.** Exports contain
  spellings like `niggaa`, `niggga`, `niggaaaaaa` and coinages like `niggalicious`. Listing
  each as its own row with a count of 1 buries the real distribution, so give them a
  combined row and name the spellings in the note.
- **Say limitations in the reply, not on the page.** A text-only export carries no media
  folder, so voice-message durations and call lengths are simply not in the data. Report
  that gap in the chat reply and leave the page clean of meta-commentary about what the
  export lacked.

## Sharing

A PDF is the format that works: WhatsApp previews it inline and both people can open it.
Attach it as a document, not a photo.

- The HTML file itself is a dead attachment on iOS, so do not offer it as the share path.
- Screenshots get compressed hard and turn small table text to mush.
- Never host the page to share it. These transcripts are private, and a public URL for a
  stat page is not worth the exposure.
