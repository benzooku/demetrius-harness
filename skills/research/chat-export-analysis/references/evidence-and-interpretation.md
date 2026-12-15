# Evidence and interpretation

Depth for the `chat-export-analysis` skill: how to split the work across children,
and where the interpretation goes wrong.

## Dispatch design

One child per lens, all over the same chunks. The lenses that earn their cost:

| Lens | Question it answers | Output |
|---|---|---|
| Psychological profile | How does this person operate, and how does it change? | Style, attachment read, values, what annoys them, red flags |
| Effort balance | Who puts in more, and is that changing? | Per-month counts and lengths, who opens after a silence, reply latency |
| Signal extraction | What does she actually want, and what are the odds? | Dated signals both directions, blockers, calibrated estimate |
| Current-state trace | Where do we stand right now? | Day-by-day of the recent weeks, open loops, what changed |

Lenses overlap on purpose. Overlap is where contradictions surface, and a
contradiction you find yourself is worth more than a clean single-source answer.

**Chunk the log by period** into files each child can hold in one context. Give
every child the full set of chunk paths plus the complete file path, so a child
that samples can still go back.

## Dispatch template

Every child prompt carries these, verbatim:

- The export path, the chunk paths, and the total message count.
- The required quote format: exact message text plus date and time, for every
  behavioural claim.
- **Read every chunk.** Not the first pages. A conclusion drawn from a third of
  the log is a conclusion about the wrong thing.
- **Distinguish hard evidence from inference** and label each inference's
  confidence. Where the log does not support something, say so plainly.
- **Do not soften the finding.** The point is an accurate read, not a pleasant one.
- **Name the gaps**: what you could not determine from the log.

## Your own pass first

Run your own parse before the children report. It does two jobs:

1. It is a cross-check. A child's count or timeline that disagrees with your parse
   is either a child error or yours. Resolve it against the file.
2. It gives you an independent read to lead with. If two children agree and you
   disagree, you need to explain why, and the explanation is often the most
   interesting part of the report.

When your number was wrong, say so in the report and give the corrected one.
Correcting yourself in the open costs nothing and buys the rest of the report
its credibility.

## Interpretation pitfalls

**Intermittent attention is a pattern, not a promise.** When warmth arrives on a
schedule, the schedule is the finding. The variable-reward structure is exactly
what produces compulsive attachment, which is why "there is still a chance" feels
rational to the user while it is a conditioned response. Say so.

**Passive acceptance is not desire.** Report these as three separate facts:
initiating closeness, tolerating closeness, pulling away from closeness. They
carry different meanings and the user will otherwise read all three as one.

**The competition is usually not the obvious one.** A colleague flirting this week
is an annoyance. The person the user's partner returns to, repeatedly, over
months, is the relevant variable. Search the log for the name that keeps coming
back.

**A said no that lacks a reason is still information.** "Kann keine romantische
Gefühle aufbauen" plus "du bist optisch nicht mein Typ" is a stated reason and it
travels with the rest of the message, including any warmth in the same paragraph.
Quote the whole message or you will quote the half that flatters.

**Effort asymmetry is a finding about the user, not just about them.** Name the
cost of being the one who pays, drives, books, initiates and gets one word back.
The user needs that named, because the position is what they are building a
self-image out of.

**Absence needs a denominator.** "Zero instances of X in 2,061 messages" is a
finding. "She never mentions X" without the corpus size is a shrug.

**When the user brings context the log lacks, keep it separate.** In-person
behaviour, prior relationships and history the user reports verbally are not in
the export. Mark them as user-reported. When they contradict the log, that
contradiction is itself the finding — and often the most important one.

## When the source is the user's own messages to a third party

Sometimes the evidence is not the chat between the user and the person, but the user
recounting events to a friend. It is a real source with real detail, and it is
the weakest kind in three specific ways. Handle all three explicitly.

**It is self-report, not the other person's words.** Everything in it is the user's
account of what happened and what she said. Mark it as such in the note, in a
section of its own, and never file it among quotes from her. A reader who finds
her words and his account mixed cannot tell which is which, and will trust the
warmest one.

**His inferences are inside his facts.** A retelling carries sentences like "I
think she wanted it", "probably on purpose", "she must have". Those are not
observations. Quote them with the hedge intact and label them as his reading, so
a later reader sees a guess and not a fact. When the same event has both a hedge
and an action attached to it, put the hedge and the action in the same
paragraph: the finding is the pairing, not either half alone.

**It contains what he did, not only what she did.** A chat between the two of
them shows her behaviour. A retelling shows his, in his own words, including the
parts that put him in a bad light. Those belong in the note verbatim. The whole
value of an evidence pack is that it can be re-read in a bad moment and still
be trusted, and a pack that drops the unflattering half fails exactly when it is
needed most. Write the sentence as it stands in the source, then state plainly
what it means for the position he is in.

Where he asked and got an answer, the answer is evidence. Where he did not ask,
the absence of a no is not a yes, and the note should say that he does not know
rather than leaving the reader to fill it in.

## Calibrated estimate

A range, a confidence, three reasons each way, and the falsifiers in both
directions. Name what would raise it and what would collapse it, concretely
enough to be checked later. An estimate with no falsifier is a mood.

## Updating an existing pack

A pack that already shipped a number and a set of falsifiers is a live
instrument, not a finished document. Two update shapes arrive, and they need
different passes.

**New evidence.** Land it as a dated section in the evidence note, marked by
source type. Then bring every dependent file into step in the same pass: the
timeline, the status, the estimate, the "what is missing" list, the open
questions, and every index level. Those live in different files and go stale
independently, so a pack where only the evidence note moved reads as half-done.

**A corrected premise.** Harder, and it is the one that bites. A pack's central
claim can be wrong from the first pass and survive for weeks, because the
evidence never contradicts it: the analysis was built on top of it. When the user
corrects such a fact:

1. Grep the whole pack for the premise, not just the file where it surfaced.
   `grep -rn '<term>' <pack-dir>` and read every hit. A premise that shaped the
   reading of the evidence appears in the mechanism section, the warning signs,
   the estimate rationale and the open questions, usually reworded each time.
2. Fix each mention, and leave a dated correction marker rather than a clean
   rewrite. The reader needs to see that the claim was there and is now wrong.
3. Separate what moved from what did not. Anything computed from the log
   (counts, latency, who opens, absence with a denominator) is unaffected by a
   wrong premise about a third party, and saying so keeps the correction from
   discrediting the parts that were measured.
4. Re-derive the estimate against the pre-stated conditions, and name which
   condition flipped. A correction that moves a number without naming the
   condition is indistinguishable from a mood.
5. Add the correction to the timeline as its own dated row.

The failure this prevents is the partial fix: one sentence corrected, the rest of
the pack still reasoning from the old premise, and a reader who cannot tell which
conclusions were downstream of the error.


For a durable note, a pack beats a wall of markdown: an index plus topical detail
notes, wired into every index level, in the domain's language. The user's stated
purpose decides the shape: if they will read it in a bad moment, it needs
an anchor that tells them how to tell whether they are in a cycle right now, and
it needs the evidence separated from the conclusion so the conclusion can be
re-checked against the evidence.
