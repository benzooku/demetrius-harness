---
name: chinese-home-cooking
description: "Cook Chinese food at home: recipes, shopping, sourcing."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [cooking, chinese, recipes, shopping, obsidian, kitchen]
    category: cooking
---

# Chinese Home Cooking

Class-level skill for cooking Chinese food at home for one person: building and
updating the recipe vault, keeping the shopping list honest, sourcing ingredients
and restaurants in the user's region, and not overclaiming what a dish is.

## When to Use

- The user asks what to cook, wants a recipe, or asks whether some dish is
  worth making.
- The user asks to add/update/remove something in the recipe vault, the
  shopping list, or the weekly rotation.
- The user asks where to buy Asian groceries, or where to eat authentic
  Chinese/Asian food in their region.
- The user asks whether a named dish is a real, common, or traditional dish.

## Where the pack lives

The recipe collection is an Obsidian vault pack. Resolve the vault path the
standard way (`OBSIDIAN_VAULT_PATH` env, fallback `~/Documents/Obsidian Vault`),
then the pack is `Kochen/` inside it:

```
Kochen/
├── README.md              ← index; every recipe is listed here
├── Wochenplan.md          ← 7-day rotation, one dish per day
├── Einkaufsliste.md       ← weekly supermarket + one-off Asia-market haul
└── Rezepte/
    └── <Recipe-Slug>.md   ← one file per recipe
```

The vault is mirrored to Nextcloud by a background watcher — after writing,
diff the remote *content* against the local file before telling the user it is
saved. A filename on the remote proves the file arrived, not that the right
bytes did.

**Shop names, addresses, prices and restaurant lists live in the vault notes, not
in this skill.** They go stale. Update the note; do not copy them here.

## Procedure — adding or changing a recipe

1. **Establish what the dish is.** Read the existing `Rezepte/` files first and
   copy the house structure; a new note that breaks the house structure is a
   defect. The template is in `references/recipe-note-template.md`.
2. **Check the dish's claim before you write it down.** If the note will call it
   a classic, a standard dish, or name it as a regional specialty, verify that
   first — see `references/verifying-dish-claims.md`. A dish you invented is
   fine as long as the note says it is one.
3. **Write the note** with `write_file` to `Rezepte/<Slug>.md`. Frontmatter tags
   follow the existing pattern: `tags: [kochen, rezept, chinesisch, <attributes>]`.
4. **Wire it into the pack** — a note that is not linked from the README is
   invisible. Update `README.md` (index entry), add the note to
   `Wochenplan.md` and/or `Einkaufsliste.md` when it adds a pantry item, and
   add the per-dish `## Einkauf (für dieses Gericht)` section when the user asked
   for a shopping list with the recipe.
5. **Check the wikilinks.** The link text must match the note's filename
   byte-for-byte, separator included. See the obsidian skill's link-audit notes
   and its `note-taking/obsidian/scripts/check_wikilinks.py`.
6. **Verify the sync** — a filename on the remote proves nothing. Diff the
   remote *content* against the local file (exact command in
   `obsidian-vault-nextcloud-sync`), then audit the pack for dead wikilinks.

## Verify a dish exists before you call it standard

"Classic", "everyday", "a fast-food staple", "the regional way" are **verifiable
factual claims about a culture**, not stylistic flourishes. the user checks them.

- **Search in the source language.** A dish name with no Chinese recipe pages
  behind it is your construction, whatever the English gloss suggests.
- **Distinguish the three claims:** *the dish exists* / *it is common* / *it is
  traditional*. They are separate and often have different answers.
- **When challenged, fix the artifact.** A false claim written into a note stays
  false until the note changes. Correct the file, then explain.
- **The honest answer names the real relatives** — the rice version, the regional
  version, the chain item that actually fills that slot. That is more useful
  than "actually it's not a thing."

Full method in `references/verifying-dish-claims.md`.

## Researching a recipe named after a public figure

Recipes credited to a chef, YouTuber, or restaurant ("Uncle Roger's egg fried
rice") arrive through a copycat-blog ecosystem, and every retelling rewrites
the details. The primary source is the creator's own video or written recipe;
blogs are leads, never the authority.

- **Go to the primary source first.** Extract the creator's transcript (see
  `youtube-content` for the fetch path) and take quantities and technique from
  their own words, not from a blog that copied them.
- **Name the dish honestly.** A creator's version is their modern
  interpretation of a real dish, not a traditional one. The note says both:
  the real dish with its Chinese name, and the fact that the credited version
  is personal.
- **Scale to the pack.** Published recipes serve 4-12; the pack serves one.
  Re-derive every quantity per portion — and prefer the creator's own
  per-serving statements over dividing a batch figure.
- **Keep the source list.** A recipe credited to someone else records who said
  what: the video, the transcript, which copycat blog was wrong.

Full method in `references/recipes-from-named-creators.md`.

## Sourcing ingredients and finding restaurants

Search method that works, in order:

1. **Chain store locators** for supermarkets (the chain's own branch page) give
   verified addresses and hours — better than a blog listing.
2. **The city's local subreddit** (`r/<city>`) gives the judgement that matters:
   which shop caters to the community that actually eats that food versus the
   one that caters to people who have never had it. "Caters to the diaspora" is a
   quality signal, not a pejorative.
3. **Local-language food blogs** (not Yelp/Tripadvisor rankings) carry editorial
   opinion and city restaurant lists with a stated point of view.
4. **Yelp / Tripadvisor / Wanderlog** are for addresses, hours, and discovery.
   Their "top 10" lists are SEO-driven — treat as leads, not endorsements.
5. **Cross-check before recommending.** A place with a strong local reputation
   and a clean review trail is worth naming first; flag places whose only
   evidence is one review thread.
6. **Shops and restaurants close.** A shop address from a blog post or a map
   listing may be years old. Before writing a name into a note, confirm the
   branch still exists at that address (chain locator page, current listing,
   recent review) and mark the check date next to it. A stale address in a
   shopping list is worse than no address — the user drives there.

## Choosing a dish from what the user already has

When the user lists his pantry and asks "what should I cook", the ingredients he
names are *candidates*, not a shopping list to fulfil. Two rules:

- **Not every item he has belongs in the dish.** If he owns doubanjiang and a
  5-spice blend and the candidate dish is dan dan noodles, neither is in the
  canonical version. Put them in a clearly labelled `## Varianten` entry as an
  Eigenkreation with the honest note of how it shifts the dish (málà instead
  of the classic chili-oil profile), and say so in the chat reply. Silently
  stirring them into the main recipe makes the note a different dish than the
  one it claims to be.
- **Correct the premise about the format, not just the ingredients.** If he
  asks for "a noodle soup" and the canonical dish is nearly dry, say so and
  give both: the canonical form plus the soup form labelled with where that
  form actually comes from. He asked an open question; a straight "here is the
  soup version" without the correction hides a fact he would want to know.

Rank candidates by what his pantry already assembles, not by novelty. The
answer to "what should I cook" is the dish he can make with one small shop
run, and the reply leads with that dish and why it fits his shelf, not with a
menu of options.

## Shopping list structure

Keep the two tiers separate and priced:

- **Supermarket tier** — weekly, per category (meat, vegetables, eggs/tofu,
  household basics), with per-item prices and a weekly total.
- **Asia-market tier** — one-off, 2-3 month shelf life. Name the specific
  product to ask for, including the Chinese characters where the item is not
  obvious in a European shop (e.g. Pixian Doubanjiang 郫县豆瓣酱). Pantry
  items get a checkbox and a "must buy" flag.
- **Emergency-substitute table** — original ingredient → supermarket fallback,
  with a one-line caveat when the substitute is a compromise.
- **Cost summary** — one-off vs. weekly, first-week total, and per-serving cost.

When a recipe adds a pantry item, add it to the Asia-market tier; when it adds
a fresh item, add it to the supermarket tier. The rotation and the list must
agree or both are useless.

## Pitfalls

- **Do not copy shop addresses or prices into this skill.** They belong in the
  vault note and they expire.
- **Do not source a recipe from copycat blogs alone.** Blogs reproducing one
  creator's recipe rewrite the details; check at least one against the
  creator's own video before writing it down. That ecosystem is where a
  paraphrased technique turns into a wrong ingredient.
- **Do not invent a dish and file it as tradition.** Label it a creation, or
  find the real dish.
- **Wikilink text must equal the filename**, separator included — a pack can be
  full of silently dead links if the two conventions drifted apart.
- **One portion per recipe.** The pack is built for cooking for one.
- **Recipes are steps and traps, not essays.** A reader is standing in a kitchen
  with a hot pan. Lead with the action, put the reason in parentheses.
- **Do not edit the Wochenplan rotation unless the user asks.** A new recipe is a
  candidate for the rotation, not an automatic swap of an existing day. Offer
  the slot instead of taking it.
- **Check the section order against the template before finishing.** The
  `Einkauf` section belongs after *Warum es auf der Liste steht*, not between
  *Varianten* and *Schärfe-Skala* — the pack is scanned on a phone and section
  order is what makes it scannable.
