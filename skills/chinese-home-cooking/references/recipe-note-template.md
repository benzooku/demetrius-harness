# Recipe note template

House structure for `Kochen/Rezepte/<Slug>.md`. Copy the section order exactly —
the pack is scanned on a phone in a kitchen, and consistency is what makes it
scannable. The German headings are not decorative; they are how the pack
navigates.

```markdown
---
tags: [kochen, rezept, chinesisch, <vegetarisch|fleisch|fisch|schnell|showstopper>]
---

# <English Name> (<Chinese characters>)

**<One-paragraph hook: what the dish is, what makes it work, time + cost.>**

→ zurück zu [[README]] · [[Wochenplan]]

<!-- Optional, for a recipe credited to a named creator: -->
> **Zur Einordnung, ehrlich:** <one or two sentences — is this a standard dish
> or this creator's interpretation? Name the real ancestor.>

## Eckdaten

- **Zeit:** <min>
- **Portionen:** 1
- **Kosten:** ~€<n>
- **Schwierigkeit:** <sehr einfach | einfach | mittel> (<short note>)

## Zutaten (1 Portion)

- <amount> <ingredient> — <one-line note on why this one, or what to ask for>

## Zubereitung

1. <action first, reason in parentheses>
2. ...

## Tipps

- <the trap that makes or breaks the dish>
- <the substitution that actually works>

## Schärfe-Skala

- <amount> = <sensory result>

## Warum es auf der Liste steht

<Why this dish earns a permanent slot: speed, cost, batchability, the "I
    actually want to eat this again" factor.>

## Einkauf (für dieses Gericht)

**Supermarkt:**
- [ ] <amount> <item> — <price, or the trap, e.g. "mit Fett, mager wird zäh">

**Asia-Markt (Xiong Di):**
- [ ] <item> <Chinese characters>, <price> — <must-buy flag and why>

**Hast du schon:** <the pantry items this dish needs that the user already has>

<!-- Optional, for a recipe credited to a named creator: -->
## Quellen

- <primary source + what it contributed>
- <secondary source + what it added>
- <copycat sources, and what they got wrong>
```

## Section rules

- **Eckdaten** — always the same four fields, same order. `Portionen: 1`
  always, because the pack is built for cooking for one.
- **Zutaten** — every line carries a note where a beginner would get it wrong:
  which brand, which substitute, which form ("geröstet + gemörsert", "in Öl,
  nicht in Wasser"). An ingredient list without those is a shopping list, not a
  recipe.
- **Zubereitung** — numbered steps, imperative, one action per step. The reason
  goes in parentheses after the action, not as a paragraph before it. The
  non-obvious technique gets its own step.
- **Tipps** — the actual traps. Heat level for aromatics, when to add
  chili-crisp, what to do when the sauce is too thin. These are the lines a
  reader comes back to.
- **Schärfe-Skala** — quantities mapped to sensory results, not adjectives
  ("2 EL = richtig scharf, 3 EL = Crunchy-Bits in jedem Bissen").
- **Warum es auf der Liste steht** — required for every note. If a dish has no
  reason to be in a one-person, budget, weeknight rotation, it does not belong
  in the pack.
- **Einkauf (für dieses Gericht)** — the small shopping list the user asks for
  alongside the recipe. It sits after *Warum es auf der Liste steht* and before
  *Quellen*, and it is split by where the item is bought: Supermarkt /
  Asia-Markt / "Hast du schon". The Asia-Markt block carries the Chinese
  characters to ask for and a must-buy flag. This is the *per-dish* list;
  `Einkaufsliste.md` stays the source of truth for the standing pantry tier.
- **Zur Einordnung** — optional, for a recipe credited to a named creator or
  restaurant. Say plainly whether this is a standard dish or that creator's
  modern interpretation, and name the real ancestor. See
  `references/recipes-from-named-creators.md`.
- **Quellen** — optional, for a recipe whose authority is borrowed. List the
  primary source, any secondary source, and what the copycat sources got
  wrong.

## Variations

For a note that has real alternatives (swapped protein, different sauce
technique, a shortcut version), add a `## Variationen` section before
`## Schärfe-Skala`. Each variation is one line: what changes, and what it costs
you in time or authenticity.

## Cross-linking

- Back-link line under the intro: `→ zurück zu [[README]] · [[Wochenplan]]`
- Link to closely related recipes by their exact filename.
- The README index entry and the note's own filename must use the same
  separator — a link that reads `[[Kung Pao Chicken]]` does not resolve to
  `Kung-Pao-Chicken.md`.

## Punctuation

The existing pack uses the em dash (`—`) as its workhorse separator in
sentences, alongside the middle dot `·` in the back-link line and `·` as a
list separator. **Keep that house style in vault notes**, even though general
prose guidance elsewhere discourages em dashes: consistency inside the pack
is what makes it scannable next to the other fourteen notes. Straight quotes,
sentence-case headings, no decorative emoji.

Prose in the *chat reply* is a different surface and does not have to match
the note's punctuation.
