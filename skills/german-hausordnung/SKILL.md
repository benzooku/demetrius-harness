---
name: german-hausordnung
description: Draft and legally check German private house rules.
version: 1.0.0
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [legal, german, markdown, private-house-rules]
    related_skills: [grilling]
---

# German Hausordnung (private, juristic joke)

## When to Use

Use when the user sends a private house-rules document (Hausregeln, Hausordnung) and asks whether it holds up legally, then iterates on the wording. Not for public premises or rental contracts.

A private house-rules document the user's friend finds amusing but wants legally sound. The humour lives in the original clauses; the job is to keep that, fix the legal holes, and not add comedy.

## Procedure

1. Read the current file completely before editing. The document is edited in pieces ("add X", "remove 7", "change 8"), so apply targeted patches to the existing file, never a rewrite.
2. Audit each clause against legal reality (see `references/legal-check.md`). Name what holds, what is broken, and the fix in one table. Do not over-lawyer: a private house rule cannot create enforceable debts, and saying so once is enough.
3. Write the cleaned version to a NEW file named `<original> v2.md` next to the original (the user's attachments dir: `~/.hermes/profiles/hermes2/attachments/`). Never touch the original.
4. After every edit, re-check every `§x Abs. y` cross-reference: deletions renumber, and a dangling reference is the most common defect in this document.

## Format (what the user expects)

- Headings: `## §N Titel`, then each Absatz as its own paragraph `(1) ...` with a blank line between paragraphs.
- Sub-items as a markdown list `- (a) ...`, `- (b) ...`.
- German text, plain words, no em dashes, no bold-lead-in labels.
- Header: `Gültig ab: <date> | Hausherr: <name>` plus one line naming the publication channel and that this version replaces earlier ones. The date is today's (`date +%d.%m.%Y`), never the original file's date carried over.
- **Blank line between Absätze is load-bearing.** Markdown collapses consecutive `(1)`/`(2)` lines into one paragraph, so a new §N added by patch must keep the `(1) …\n\n(2) …` rhythm of §1–§6, or the user asks for a formatting pass.
- Placeholder channels stay explicit and flagged: `[Kanal: Anruf / WhatsApp / Gruppe]`. Never silently invent a channel, a door sign, or a room.
- German text, plain words, no em dashes, no bold-lead-in labels. Render the user's shorthand into idiom and name the swap in one line: "Flur" for a hallway sleeping spot, "am Rand ihrer Belastung" for "near breaking point", "Geräusche" for "sounds".

## Pitfalls

- **Do not invent venue specifics.** When asked to add humour, a rule built on furniture or equipment the user never mentioned (grill, beamer, couch) reads as fake and gets deleted. Either build from a real thing the user stated, from the document's own mechanics (the Doppelkorn clause is funny because it is specific and tries to be legal), or ask for two or three real details first.
- **No sitcom lists.** A numbered list of quirky rules ("Wer den letzten Kaffee nimmt...") is the obvious failure mode and the user calls it unfunny. Skip it unless he asks again with real material.
- **`write_file` refuses to overwrite a file this session only wrote via another tool.** Use `patch` for incremental edits, or `read_file` once before a full `write_file`.
- **Keep the joke's terms.** "Strafe" → "Konsequenz" in a footnote (a private person cannot punish, only deny access), but the user's own wording stays recognizable.
- **Sections the user says are unchangeable** ("Malcom can not change these") must not carry a "can be changed at any time" clause. Remove it and say which conflict remains in §1(5).
- **Add protections, not extra conditions.** Add the clauses that keep a rule survivable (under-18 exempt, no money, exemption for someone at breaking point), but never invent a condition on who may invoke the user's rule: "nur wenn Malcom sie mitmacht" was cut on the spot. His semantics stand verbatim; fix the legal form around them and say what you changed.
- **Alcohol rules:** always make them voluntary at the point of refusal, exempt drunk, incapacitated and under-18 guests, and note that an obligation to drink is unenforceable as a debt (Nötigung § 240 StGB, § 223/§ 229 StGB if someone gets sick). The user still wants "no adherence, no play" rather than "voluntary": encode it as a condition of participation, not an obligation to drink. A trigger-word round ("3 große") covers the speaker too unless he says otherwise, and stays alcohol unless he says the drink is free.
