# Turning a ranked result set into a vault pack

Recipe for the recurring shape: a session produces a ranked or tiered list
(hotels, tools, candidates, papers) and the user asks to keep it in the vault,
mark some entries as favorites, and file it under a new domain.

## Shape

```
<Existing Folder>/<Subfolder>/
├── <Existing Folder>.md      ← the folder's own index (already there)
├── <Tierlist or main doc>.md ← the ranked/tiered table, one row per entry
└── <Items>/                  ← one note per entry, same structure for all
    ├── <entry>.md
    └── ...
```

The ranking sits directly in the topic folder; the per-entry notes live in a
subfolder underneath. The user asked for exactly this split ("put all the spots
into a folder, just the ranking/list above it"), and it is the right shape
anyway: the ranking answers "which do I pick" and stays scannable at the
folder level, while the entry notes answer "what is this one" and are where
the user lands from a phone at booking time.

Do not collapse the per-entry notes into the tierlist. 50+ entry notes in one
file is a wall; 50 small notes with a working index is a pack.

**Put the pack where the topic already lives.** Before creating any folder,
search the vault for the topic by name, not just the top level — the topic
folder may already exist with sibling notes (plan, budget, food, sights) from
earlier sessions. Adding to that folder is right; creating a parallel tree
for the same trip splits the domain and orphans the siblings.

## Workflow

1. **Resolve the vault path**, then find where the topic already lives: search
   the vault by topic name (`search_files` on the vault path) before creating
   a folder. A top-level `ls` shows the domains, not the places your topic
   lives.
2. **Write the tierlist doc and the entry notes from ONE data source.** Generate
   both from a single JSON, not by hand and not by re-typing. A hand-typed
   entry table and a hand-typed entry note drift apart within two rows.
3. **Slug every entry name before it becomes a filename.** Replace
   `/\:*?"<>|#^[]` with `-`. A `|` breaks the wikilink alias syntax and a `/`
   breaks the path. Then use the slug as the filename AND as the link text.
4. **Render into a clean directory, then copy into the vault.** Wipe the render
   directory on every run, or a re-render leaves the previous run's files
   behind and the pack ships duplicates.
5. **Rewrite the wikilinks to vault-absolute form** as the last step before
   copying. `[[Entry Name]]` only resolves if the reader happens to be in the
   same folder; `[[Domain/Subfolder/Entry Name]]` resolves from anywhere. Use
   the slug, not the original name.
6. **Audit the whole pack** for dead links after writing:
   `python3 scripts/check_wikilinks.py <pack-dir>` — exit code 0 means clean.
   A vault-wide run also reports pre-existing breakage in folders you never
   touched; scope the audit to your pack and mention the rest rather than
   silently repairing it.
7. **Verify the count**: every row in the tierlist has a note, every note has a
   row, and every favorite has all three markers.
8. **Reconcile the sibling notes.** The folder you wrote into likely already
   had a budget or plan note written before the current constraints were set.
   Grep it for the term your research supersedes and fix every remaining
   mention, numbers included:
   ```bash
   grep -rn "Hostel" <topic-folder>
   ```
   A folder holding two contradicting answers is worse than one holding only
   the new one.

## Entry note structure

Keep it identical across all entries so the user scans them the same way every
time:

```markdown
---
tags: [domain, subtopic, type]
favorit: true          ← only for favorites
---

# <Name>

<Source> · <dates> · <party size>

⭐ **Favorit**          ← only for favorites

| | |
|---|---|
| Preis | ... |
| Rating | ... |
| Fahrzeit | ... |
| Umgebung | ... |
| Tier | ... |

<one paragraph: what makes this entry good or bad>

**Direkt buchen:**

[<Name>](<url>)

→ zurück zu [[Domain/Subfolder/Tierliste]] · [[Domain/Subfolder/Index]]
```

The table is the scan target; the paragraph is the judgment. Keep the
paragraph to what a human reviewer would say — the two or three facts that
separate this entry from its tier neighbours. Facts already in the table do not
belong in the paragraph.

## Cross-linking from the index

The folder's own index carries the favorites table. Each row: name (wikilink),
price, per-night, rating, commute, walk. Keep it short — it is a summary, the
entry note holds the detail.

The tierlist carries one row per entry with the same columns, so the README
does not need to duplicate every field. Cross-link the two, and mark favorites
in both.

## The bilingual case

This vault mixes German (personal/domestic domains) and English (project
domains). Personal-notes domains should be German prose, but keep proper
names, product names and URLs in their original form — `Travelodge Oval Cricket
Ground`, `Studio 48B`. Do not translate an entry's name: the wikilink text must
equal the filename byte-for-byte.

Mention the language choice to the user when you make it, so it is a decision
they can reverse rather than an accident.
