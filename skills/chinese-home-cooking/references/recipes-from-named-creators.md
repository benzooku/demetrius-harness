# Recipes from named creators (YouTubers, chefs, restaurants)

Recipes credited to a public figure are a special case: the name belongs to a
person, not to a cuisine. The dish has a real Chinese ancestor, but the
version everyone copies is one person's modern interpretation, often filtered
through dozens of copycat blogs that each introduced their own errors.

This file covers how to research such a recipe honestly and write it into the
pack.

## The failure mode

Two opposite mistakes, both common:

1. **Filing a personal version as tradition.** Writing "Uncle Roger Egg Fried
   Rice" into the pack and calling it a classic Chinese dish. It is not one —
   it is a creator's take, modern, and the creator says so himself.
2. **Discarding the recipe because the name is not a dish name.** The base
   dish (蛋炒饭) is real, common, and everyday. The creator's version is
   cookable and good. Both facts survive at once.

The correct note does three things: it gives the real ancestor and its
Chinese name, it labels the credited version as the creator's modern
interpretation, and it names the actual relatives (the regional variant, the
banquet version, the restaurant's own other menu items).

## Research order — primary source first

Copycat blogs are the *least* reliable source, not the most. They copy each
other, so one error propagates and gains false confirmation. Work in this
order:

1. **The creator's own video.** The primary source for quantities, technique,
   and reasoning. Get the transcript (see the `youtube-content` skill); the
   technique usually lives in the transcript and in nothing else.
2. **The creator's own written recipe or restaurant menu.** Useful for the
   dish's official name and its place in a menu.
3. **Secondary recipes from serious cooks** (a chef with a Michelin star, a
   cookbook author). Take their *technique* additions, and note where they
   diverge from the primary source — the divergence is usually where they
   improved on it deliberately.
4. **Copycat blogs last.** Use them to find disagreements and to see what the
   common misreading is, never to source quantities.

## Reading a creator's transcript for recipe data

Transcripts are messy but precise. What to pull out:

- **Quantities the creator states as per-serving.** A creator who says "for one
  portion, at least five cloves of garlic" has given you a per-portion anchor.
  Scale other quantities against that anchor, not against their batch recipe.
- **Rejections and their reasons.** These are the highest-value lines in the
  whole transcript. "Throw away your chili jam", "don't use olive oil",
  "only poor people use onion", "vegetables taste like sad" — each names a
  failure mode a home cook will actually walk into.
- **The non-obvious step** that the copycat blogs all omit. Usually one
  technique: burning oil in a wok and pouring it off, flattening rice instead
  of stirring it, pouring sauce down the side of the pan. If a blog recipe
  and the creator disagree, the creator is right and the blog dropped a step.
- **Timing as technique, not duration.** "Until it almost solid, then add the
  rice" is a doneness cue; "10 minutes" is not.
- **What the creator learned from someone else.** When they credit a teacher,
  that line is the recipe's provenance inside the recipe.

Where a creator says they do not measure ("we just use feeling", "agak-agak"),
that is a gap in the source, not an invitation to guess. Anchor it against a
secondary recipe that does give numbers, and say in the note which value is
yours.

## Scaling a batch recipe down to one portion

The pack is built for one person and published recipes are not.

- **Anchor on the creator's per-serving statements** where they exist.
- **Re-derive, don't divide.** A batch recipe's "3-4 spring onions" is not
  1 spring onion for one portion. Aromatics and salt do not scale linearly
  down — a dish scaled to a quarter batch often needs proportionally more of
  the flavourful ingredients, because there is less rice to carry them.
- **Check every quantity against its original context.** "3 cups rice + 3
  eggs" is a ratio, not an absolute. Recompute the ratio, then set the rice to
  what one person eats.
- **Note the scaling in the ingredient line** so the next cook can see the
  reasoning: "(the copycat recipes take 3-4 for four portions; per portion
  two are enough)".

## Labeling the note

Give the credited name in the title, and put the honesty note right under the
intro where a reader meets it first:

> **Zur Einordnung, ehrlich:** this is **not an established standard dish** —
> it is [creator]'s modern personal creation. The base dish **蛋炒饭 (dàn chǎo
> fàn)** is real and everyday. The credited version is served at [their
> restaurant].

Then name the real relatives — the regional variant, the banquet version, the
creator's other menu items — so the reader can place the dish in a landscape
instead of treating it as the only way to make fried rice.

## Sources section

A recipe credited to someone else should carry a `## Quellen` section at the
end, because the note's authority is borrowed. List:

- the primary video (title + URL + what it contributed)
- any secondary recipe that added technique
- the copycat sources, **and what they got wrong** — this is the most useful
  line, because it tells the next reader why the note differs from the blog
  version they found in search

## Pitfalls

- **Do not scale the batch recipe by dividing it.** Re-derive against the
  creator's own per-portion numbers where they exist.
- **Do not attribute a blog's wording to the creator.** When a blog
  paraphrases ("chicken flavored rice" for "rice cooked with chicken stock"),
  the paraphrase is the blog's, and the correction belongs in the note.
- **Do not let a blog's error become the note's fact.** The point of going to
  the primary source was to avoid exactly this.
- **A creator's claim about his own dish is not a claim about Chinese
  cuisine.** "This is the best fried rice in the world" is marketing. Do not
  carry it into the note as fact; carry the technique that earns the claim.
