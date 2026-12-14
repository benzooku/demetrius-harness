---
name: chat-export-analysis
description: Use when the user sends a chat export to profile it.
category: research
version: 1.0.0
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [chat-export, analysis, relationship, evidence]
    related_skills: [whatsapp-chat-wrapped, obsidian, responding-to-big-b]
---

# Chat export analysis

Produce an evidence-based behavioural read of a person or relationship from a chat
export: profile, quantify the interaction, estimate odds, give advice. Different
deliverable from `whatsapp-chat-wrapped` (that one renders a stats page and a PDF);
this one writes an assessment. Both start from the same export.

## When to Use

Trigger when the user hands over a chat export and asks what it shows about a person or
a relationship: a psychological profile, how the dynamic works, what the odds are,
what to do next. Also trigger on "analyze these messages for …" and on a follow-up
that supplies context the export does not contain.

Do NOT trigger for a wrapped stats page or a shareable PDF: that is
`whatsapp-chat-wrapped`. Do NOT trigger for drafting a reply: that is
`dating-first-message-craft`.

## Procedure

1. **Unzip into scratch and look before parsing.**
   `unzip -o -q <zip> -d <scratch>/<name>` then list the files and read the head of
   each. Two things decide the run: the export shape, and the sender names.

2. **Identify the export shape — it decides the parser.**
   Two shapes exist and they do not parse the same way:
   - iOS text: `[17/05/26, 17:05:16] You: body`
   - markdown: `## 17 May 2026` date headers, `[17:05] **You:** body`, and quoted
     replies as a `> _You: original_` line above the body
   Grep for `^\[` and for `^## ` before writing anything. A parser built for the
   other shape silently returns near-zero records and looks like an empty chat.

3. **Parse with `scripts/parse_whatsapp_export.py <file> > parsed.json`.**
   One command per export. It handles both shapes, quoted-reply blocks, multi-line
   bodies, and emits both message counts (see the reconciliation rule below).
   Read the JSON; never eyeball numbers out of the transcript.

4. **Reconcile the two counts before quoting either.**
   A markdown export repeats the original text inside every quoted reply, so the
   number of `**Name:**` markers exceeds the number of real messages. The script
   reports both as `marker_count` and `message_count`. Say which one you are quoting
   when you give a count, or a later reader will find two different totals for the
   same chat and trust neither.

5. **Split the log by period and dispatch parallel lenses.**
   Chunk the parsed log by month into files a child can hold, then dispatch
   children with *distinct* lenses over the same chunks: psychological/attachment
   profile, quantified effort balance, signal extraction with a calibrated
   estimate, and a current-state trace of the most recent weeks. Each child gets
   the file paths, the required quote format, an instruction to read every chunk
   rather than sampling, and a mandate to flag ambiguity instead of resolving it.
   Lens design and the dispatch template: `references/evidence-and-interpretation.md`.

6. **Run your own independent parse before reading the children.**
   Then use it as a cross-check on their claims. When a child's parse and yours
   disagree, yours is often the incomplete one: reconcile against the file and
   correct yourself in the final report rather than shipping the first number you
   wrote. A conclusion that survives only one child's parse is not a conclusion.

7. **Write the assessment in this order:** the one document that decides the case,
   the profile, the numbers, the calibrated estimate, the concrete moves, what stays
   open. Lead with the verdict and the number, then the reasoning.

8. **For a durable note, build a vault pack, not one long note.** Index + topical
   detail notes, wired into every index level. See the `obsidian` skill for the
   layout and the audit.

## Evidence rules

- **Every behavioural claim carries a dated quote.** A claim without one is an
  impression, and impressions are what the user is already carrying.
- **Separate log evidence from out-of-band context.** What the user reports
  verbally (in-person behaviour, history) is not in the log and must be marked as
  such, in its own section. When the two disagree, say so rather than merging them.
- **Distinguish hard evidence, inference, and absence.** "Zero instances of X in
  2,061 messages" is a finding. "She never mentions X" is also a finding. "She does
  not care about X" is neither.
- **Absence is a finding, and it needs a denominator.** Quote the corpus size.
- **Name the interpretation, not just the data.** A number plus a label the user
  can argue with is more useful than a number alone.

## Calibrated estimates

- Give a range, not a point. False precision reads as certainty you do not have.
- State confidence separately from the estimate.
- Give the strongest reasons in both directions, three each.
- **State what would change the estimate** and in which direction. An estimate
  with no falsifier is a mood.
- Do not soften the number to please the user. If the evidence supports a low
  probability, a low probability is the deliverable.

## Pitfalls

- **Do not read the user's hoped-for conclusion out of the data.** The recurring
  failure in this class of task is confirming the framing the user brought. Ask
  what the log shows, not what it is consistent with.
- **Intermittent attention is a pattern, not a promise.** A relationship that warms
  on a schedule is evidence of that schedule. It is not evidence of a hidden yes,
  and treating it as one is how a user talks himself into a worse position.
- **Passive acceptance is not desire.** Tolerating closeness, not initiating it,
  not pulling away from it: report each of these separately.
- **Identify the real competition.** The obvious third party is often not the
  relevant one. Look for who the person returns to, not who is flirting this week.
- **Name the cost of the user's position.** Effort asymmetry is not a neutral
  detail. If one side pays, drives, books, initiates and gets one word back, that
  changes the assessment, and the user needs it said plainly.
- **Do not present the user's own framing as the finding.** Check the framing
  against the log and report the difference.

## When NOT to load

- A wrapped stats page or PDF: use `whatsapp-chat-wrapped`.
- Drafting a reply to the chat: use `dating-first-message-craft`.

## Support files

- `scripts/parse_whatsapp_export.py` — parses either export shape into JSON with
  per-sender effort statistics.
- `references/evidence-and-interpretation.md` — lens design for the parallel
  dispatch, the dispatch template, and the interpretation pitfalls in depth.
