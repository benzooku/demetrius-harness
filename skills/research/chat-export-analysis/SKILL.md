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

The source is not always an export zip. Two other shapes arrive in this class and
need the same evidentiary care:

- **Screenshots of a chat.** No parser applies. Transcribe each image, then
  reconcile by the timestamps printed in the bubbles.
- **the user's own messages to a third party**, recounting what happened. This is
  self-report, not the other person's words, and it carries his inferences
  alongside his facts. See `references/evidence-and-interpretation.md`.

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

9. **When a pack already exists, update it — do not write a second one.**
   Read every file in the pack before touching any of them: the estimate, the
   "what is missing" list and the open questions all live in different files and
   go stale independently. New evidence then lands as a dated section in the
   evidence note, with the timeline, the status, the estimate and every index
   level brought into step in the same pass.

10. **Re-derive the estimate against the falsifiers the pack already states.**
    A pack that shipped a number also shipped the conditions that would move it.
    Check the new evidence against those pre-stated conditions and move the number
    only as far as they justify, naming which condition flipped and which did not.
    Re-deriving a number from scratch silently discards the reasoning that made the
    old one checkable, and the user loses the ability to see whether he is
    re-reading the same evidence more warmly.

11. **When a fact in the pack turns out to be wrong, correct it everywhere and re-derive what rested on it.**
    A pack's central premise can be wrong from the start and survive for weeks,
    because nothing in the evidence contradicts it. When the user corrects such a
    fact, do not patch only the sentence that surfaced the contradiction: grep the
    whole pack for the premise, fix every mention, and re-derive every conclusion
    that depended on it, including ones the pack presented as settled. Mark the
    correction with its date and state what the error cost, naming which
    conclusions moved and which were computed independently of it. A pack that
    hides its own corrections cannot be audited, and the user loses the ability to
    see which findings were downstream of the error.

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
- **Screenshots of one chat arrive as overlapping scroll positions, and they look
  alike.** Compare them before transcribing rather than assuming the set repeats.
  Two frames differing by a few hundred pixels of scroll share most of their
  bubbles and still each carry messages the other does not.  Transcribe each image
  on its own, then merge by timestamp, so no message is dropped as a duplicate.
  Then check that the merged range is continuous and state its coverage, because
  a gap in the screenshot set is a limit on every claim drawn from it.
- **When the user is the one who acted without asking, the gap between "she allowed
  it" and "she wanted it" is the finding.** Record that he does not know, and say
  that the places where he asked are the only places where he has an answer. Do
  Do not upgrade tolerated contact into consent to keep the note warm, and do not
  soften it to keep the note pleasant: a pack that records only the flattering
  half is propaganda, which is the failure the pack exists to prevent. Count the
  instances: if every place where he asked produced an answer and every place
  where he did not produced a guess, that correlation is itself the finding, and
  it turns the question from a moral one into a procedure. Ask first, then act.
- **Ask the one question that resolves a contradiction before writing around it.**
  When what the user says contradicts a fact in the pack and a single question
  would settle which is right, ask it in one line before writing. A branched
  estimate built around an unresolved fact costs a full round-trip and leaves him
  reading a note that hedges on something he could have answered in a sentence.
- **A claim made in conversation is not pack evidence until it is dated and
  sourced.** Hold the estimate while the fact that would move it is unverified,
  write both branches, and name the question that decides between them. Move the
  number only when the claim is in the source, or confirmed with a concrete what
  and when. A bare assertion that a rival is gone is the exact claim the pack has
  seen fail before.
- **Where a finding came from a method the pack already flags, record the finding
  and the method.** A true observation obtained by a means the pack lists as a
  warning sign belongs in the note with both halves, not only the favourable one.
- **Keep the estimate's history in the note.** When a number moves, leave the
  previous values and the reason each moved. A single current number hides how
  much of the movement came from new evidence and how much from re-reading the
  same evidence more warmly, which is the failure the pack exists to catch.

## When NOT to load

- A wrapped stats page or PDF: use `whatsapp-chat-wrapped`.
- Drafting a reply to the chat: use `dating-first-message-craft`.

## Support files

- `scripts/parse_whatsapp_export.py` — parses either export shape into JSON with
  per-sender effort statistics.
- `references/evidence-and-interpretation.md` — lens design for the parallel
  dispatch, the dispatch template, and the interpretation pitfalls in depth.
