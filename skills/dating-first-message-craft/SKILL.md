---
name: dating-first-message-craft
description: Use when drafting an opening message on a dating app.
version: 1
author: Hermes Agent
license: CC-BY-4.0
tags: [dating, communication, profile-craft]
related_skills: [unslop]
---

# First Message Craft (Dating Apps)

Turn a profile screenshot + the sender's tone preference into 2-3 short opener options grounded in empirical response-rate data, not pickup-line folklore.

## When to use

- User sends a dating-app profile screenshot and asks for help with an opener
- User wants to A/B between "intellectual", "playful", "warm" registers
- User has explicitly approved a direction and asks for variants

## Step 1 — Profile signal extraction

Before writing anything, identify the 2-3 strongest **non-physical** signals in the profile. These are your ammunition. Rank by specificity:

- **Tertiary signal (strongest):** book/quote/author references, niche hobby with jargon, specific song/band, specific place, named food/wine, languages they speak, jobs with intrinsic interest (not just title)
- **Secondary signal:** generic interests with personal twist ("I read a lot" → weak; "Currently reading X" → strong), photo with identifiable context (a hike, a kitchen, an instrument)
- **Primary signal (weakest):** pure adjectives ("fun", "adventurous", "foodie") — almost never worth using alone

Always quote the exact phrasing from the profile when referencing it. Paraphrasing kills specificity.

## Step 2 — Data-grounded constraints

Apply the empirical sweet spot, no exceptions:

- **Length:** 40-90 characters total (OkCupid, Hinge data — short messages in this band outperform)
- **Structure:** 1 setup sentence (≤ 1 sentence) + 1 question. Two-sentence openers are the ceiling.
- **Question type:** open-ended, NOT yes/no. "What" / "How" / "Why" beats "Do you". Multiple plausible answers = good question.
- **Emoji:** 1 max, at the end only. Never mid-message, never as a sentence.
- **No mirror-quoting.** If the profile quotes Wilde, do NOT quote Wilde back. That's a tryhard signal. Reference the quote as a topic, ask about it, but don't try to out-Wilde Wilde.
- **No "you seem..." / "I love your..." compliments on appearance or generic traits.** They're the male equivalent of "hey".

## Step 3 — Register selection

Ask the user which register they want only if ambiguous. Default-first heuristic:

- **Profile signals intellectual (books, quotes, journalism, philosophy):** → intellectual-warm opener
- **Profile signals playful (jokes in prompts, memes, travel-trail references):** → playful opener, can be a bit cheekier
- **Profile signals warm (family, pets, cooking, teaching):** → warm opener, no irony
- **Mixed signals:** → warm-intellectual as the safe default; playful as the alternative if user wants risk

## Step 4 — Build 2-3 variants

For each opener, generate:

1. The safe option — matches register, profile-specific, low downside
2. The risk option — same register, slightly more edge, in case the user wants to play
3. The fallback option — only if the first two feel too similar

Mark the recommended option with "(Recommended)" and a one-line reason why.

## Step 5 — Length + structure check

For each option, output:
- character count
- explicit verification it has no yes/no question
- explicit verification no profile-quoted text is being mirrored back

If any option fails these checks, rewrite before presenting.

## Step 6 — Optional tactical layer

If user asks for it, add a short tactical block AFTER the options:

- **Send window:** 19-21h local time on weekdays (OkCupid +20% reply); 10-12h on weekends for the "considered reply" demographic
- **Reply expectation:** personalised openers target 45-60% reply, generic ~25%; do not promise numbers
- **Second-message rule:** if no reply in 48-72h, one follow-up max, different content; after that, drop
- **First-date conversion:** Hinge likes-with-comment are 2x more likely to lead to a date than like-only — comment quality matters

## Step 7 — Output format

Plain Discord-friendly text. No tables. Recommended option FIRST. Each option on its own line, with the closing emoji included. After the options: 1-2 sentences on why the recommended one wins, plus the second-message plan if she replies.

Tone of the surrounding prose: peer-to-peer. Not a dating coach. The user is an adult; treat them like one.

## Anti-patterns (skip these)

- ❌ Wilde/quote mirrors (already covered above)
- ❌ "Tell me your most controversial opinion" — overused, signals zero effort
- ❌ Two-truths-and-a-lie / would-you-rather — filler question with no profile specificity
- ❌ Food leads ("If you could only eat one cuisine for the rest of your life") — fortune-cookie question, signals no reading
- ❌ Long paragraphs — 90 char ceiling is sacred
- ❌ Multiple emojis
- ❌ Compliments on the photo itself

## Things I learned the hard way

- Specificity beats cleverness. Always. A dull but specific opener wins over a clever but generic one every time.
- Open-ended questions are double-duty: they raise reply rates AND make her write more, which gives you more to work with for the second message.
- The "intellectual" register is fragile. One wrong word and "well-read" becomes "showing off". When in doubt, ask rather than declare.
- 🍒 as a closing emoji reads playful without being cringey. Works on most demographics, male or female, urban. Don't substitute 😉, 😊, or 😏 — they each skew different ways.