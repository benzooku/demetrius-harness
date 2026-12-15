---
name: obsidian
description: Use when reading, editing or repairing Obsidian vault notes.
version: 1.0.0
author: Teknium (teknium1), Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Obsidian, Notes, Markdown, Vault]
    related_skills: []
---

# Obsidian Vault

Use this skill for filesystem-first Obsidian vault work: reading notes, listing notes, searching note files, creating notes, appending content, and adding wikilinks.

## Vault path

Use a known or resolved vault path before calling file tools.

The documented vault-path convention is the `OBSIDIAN_VAULT_PATH` environment variable, for example from `${HERMES_HOME:-~/.hermes}/.env`. On this host it resolves to `~/vault`. If it is unset, use `~/Documents/Obsidian Vault`.

File tools do not expand shell variables. Do not pass paths containing `$OBSIDIAN_VAULT_PATH` to `read_file`, `write_file`, `patch`, or `search_files`; resolve the vault path first and pass a concrete absolute path. Vault paths may contain spaces, which is another reason to prefer file tools over shell commands.

**Resolve it once per session and cache the absolute path.** `grep OBSIDIAN_VAULT_PATH ~/.hermes/.env` is the quickest check; `ls` the result to confirm it exists before writing. The vault's top level holds only `blackgem/`, `coding/`, `KIT Informatik BSc WS2026-27/`, `Kochen/`, `Persönliche Notizen/` and `Untitled.base` — a `ls` of the top level is also the fastest way to learn what domains already exist before choosing where a new note belongs.

**The vault syncs to Nextcloud on its own.** A `vault-sync` watcher picks up new files within seconds and pushes them over rclone. Do not run the sync yourself after writing — check `~/.hermes/logs/vault-sync.log` for a `sync: ok` line instead. That line proves a transfer ran, not that the bytes are right: when the write matters, stream the remote file back and diff it against the local one (`rclone cat nextcloud-vault:<path>/<file> > /tmp/remote.md && diff <local> /tmp/remote.md`). Pass the same path on both sides, because a wrong local path reports a mismatch that looks like a sync failure and sends you chasing the sync. See the `obsidian-vault-nextcloud-sync` skill.

If the vault path is unknown, `terminal` is acceptable for resolving `OBSIDIAN_VAULT_PATH` or checking whether the fallback path exists. Once the path is known, switch back to file tools.

## Read a note

Use `read_file` with the resolved absolute path to the note. Prefer this over `cat` because it provides line numbers and pagination.

## List notes

Use `search_files` with `target: "files"` and the resolved vault path. Prefer this over `find` or `ls`.

- To list all markdown notes, use `pattern: "*.md"` under the vault path.
- To list a subfolder, search under that subfolder's absolute path.

## Search

Use `search_files` for both filename and content searches. Prefer this over `grep`, `find`, or `ls`.

- For filenames, use `search_files` with `target: "files"` and a filename `pattern`.
- For note contents, use `search_files` with `target: "content"`, the content regex as `pattern`, and `file_glob: "*.md"` when you want to restrict matches to markdown notes.

## Create a note

Use `write_file` with the resolved absolute path and the full markdown content. Prefer this over shell heredocs or `echo` because it avoids shell quoting issues and returns structured results.

## Append to a note

Prefer a native file-tool workflow when it is not awkward:

- Read the target note with `read_file`.
- Use `patch` for an anchored append when there is stable context, such as adding a section after an existing heading or appending before a known trailing block.
- Use `write_file` when rewriting the whole note is clearer than constructing a fragile patch.

For an anchored append with `patch`, replace the anchor with the anchor plus the new content.

For a simple append with no stable context, `terminal` is acceptable if it is the clearest safe option.

## Targeted edits

Use `patch` for focused note changes when the current content gives you stable context. Prefer this over shell text rewriting.

## LaTeX in vault notes

Formulas are plain `$…$` inline and `$$…$$` for display. **Never wrap a formula
in backticks.** Obsidian renders inline code before math, so `` `$x \in M$` ``
displays as literal code and never renders. This is the most common cause of
"Latex wird nicht gerendert", and it is invisible to a wikilink audit and to a
table audit.

Three traps that render wrong without looking wrong:

- A raw `|` inside `$…$` **in a table row** ends the cell and silently adds
  columns. Write `\lvert A\rvert`, not `|A|`. Outside a table `|A|` is fine.
- A literal brace needs escaping: `\{\emptyset\}`, not `{\emptyset}`. A bare
  `{` is a LaTeX group and renders as nothing, so the formula loses meaning
  without looking broken.
- A command glued to a letter becomes a different command: `\cdoty` is not
  `\cdot`. Put a space or braces after `\cdot`, `\cup`, `\prec`, `\varepsilon`.

Repairing a note whose math does not render, and the validator stack that
proves the repair lost no text: `references/latex-rendering-repair.md`.
Audit any note or pack with `python3 scripts/check_math.py <path>`.

## Wikilinks

Obsidian links notes with `[[Note Name]]` syntax. When creating notes, use these to link related content.

## Marking favorites (no plugin assumed)

This vault has no community plugins installed, so "mark this as a favorite"
cannot mean a plugin's star field. Use a convention that works in plain
Obsidian and is findable three ways:

- **frontmatter field** — `favorit: true`
- **a tag** — add `favorit` to the `tags:` list, so the tag pane filters them
- **a visible marker in the body** — `⭐ **Favorit**`

Then mark them in the pack's index too: a dedicated "Favoriten" table near the
top of the README, and a `⭐` on the row in any ranked table. Redundancy is the
point — the user finds a favorite by tag search, by scanning the index, or by
reading the row, and none of those depend on the other two working.

If a note is a favorite AND has a caveat (it drifted over budget, it has one
review), the caveat belongs next to the star in the index, not only inside the
note. A star with no caveat beside it reads as unqualified approval.

## Knowledge packs (multi-file references)

When a user asks to save conversational content as an Obsidian reference ("save this to obsidian", "make me a notebook", "put it in a folder"), build a navigable multi-file pack rather than dumping one giant note.

**Folder layout:**

```
<Topic>/
├── README.md              ← index + one-line summary of every file
├── <reference>.md         ← shopping lists, plans, calendars, etc.
└── <Sub-Topic>/           ← optional grouping
    ├── item-1.md
    ├── item-2.md
    └── ...
```

**Where the pack goes.** A new pack nests inside the existing thematic folder
that matches it — `coding/ai-token-plans/`, not a new top-level directory.
The vault's top level is a curated set of domains (`Kochen/`, `blackgem/`, `coding/`,
`KIT Informatik BSc WS2026-27/`, `Persönliche Notizen/`); adding a sibling breaks that
structure and splits one domain across two places. Read the target folder's existing notes
before writing — its language, naming style, and section layout are the spec.

**Exception: the user names a folder that does not exist yet.** "Make me a new
folder for personal notes" means "file my notes under personal notes", NOT
"create a new top-level domain". Search for a folder that already serves that
purpose BEFORE creating anything, and search by TOPIC, not only by top-level
directory — `Persönliche Notizen/` may already exist with a `Reisen/<Trip>/`
subfolder for this exact trip, complete with sibling notes (plan, budget,
food, sights) written by earlier sessions.

Creating a parallel tree for content that already has a home splits one domain
across two places and orphans the notes that were already there. A top-level
`ls` is not enough to prove a domain is absent; it shows the domains, not the
places your topic lives.

Only create a genuinely new top-level folder when no existing one fits, and
then name it in the vault's own language (German here: `Persönliche Notizen/`).
Give it a README index and treat it exactly like an existing domain: frontmatter
tags, wikilinks, consistent structure.

**Keep the list above and the detail below.** The requested shape is usually a
ranking or table directly in the topic folder, with the per-item notes in a
subfolder underneath it:

```
<Folder>/
├── <Folder>.md              ← index: summary, criteria, favorites table
├── <Ranking>.md             ← the tiered/ranked table, one row per item
└── <Items>/
    ├── <Item>.md            ← one note per item, identical structure
    └── ...
```

The user asked for exactly this ("put all the spots into a folder, just the
ranking/list above it"). The ranking stays visible at the folder level; the
items are one click away.

**Adding research into a folder that already has notes means updating those
notes.** A trip folder can already carry a budget note, a plan and a packing
list written before the current constraints were set. If the new research
contradicts them — an old recommendation of a hostel when the user has since
ruled out shared bathrooms — the folder then holds two contradicting answers
and the user cannot tell which one is current. Grep the target folder for the
superseded term and fix every remaining mention, in the numbers as well as the
prose:

```bash
grep -rn "Hostel" <topic-folder>
```

**Within a domain**, a subfolder per trip or topic, with the domain-level
README pointing into it. The domain README is the entry point; each trip
folder gets its own index named after the trip.

**Language.** Match the target folder's language, not your own default. This
vault is mixed: personal/domestic notes (Kochen, KIT) are German, project notes
(blackgem) are English. Write in the language of the folder you are extending,
and keep technical terms in their original English form inside German prose.

**Conventions to apply to each file:**

- **YAML frontmatter at the top** with topic-relevant tags. Obsidian's tag pane uses these for filtering:
  ```
  ---
  tags: [topic, subtopic, type]
  ---
  ```
- **Wikilinks for cross-references** between files in the pack: `[[README]]`, `[[Shopping List]]`. Add a back-link line at the bottom of each item so the user can navigate back from anywhere: `→ zurück zu [[README]] · [[Plan]]`.
  In this vault `[[README]]` is already ambiguous, because `Kochen/` and the KIT folder each have their own `README.md`. When the pack sits inside a vault that already contains several `README.md` files, name the index after its topic (`Reisen.md`, `London-Dezember-2026.md`) and point every back-link at that exact basename. `→ zurück zu [[Reisen]]`, not `→ zurück zu [[README]]`.
- **Consistent per-file structure** for items of the same type — if all recipes use the same section layout, the user scans them quickly without adapting. Build the structure on the FIRST item, then copy it forward.
- **README is the index** — list every file with a one-line summary and wikilinks. Future sessions (and the user on their phone) reading the README can rebuild context from one file.
- **Keep every index level in step when you add a file.** A pack has more than one index: the domain README's structure tree, the pack README's file table, and the trip's own index. All three are hand-written and all three go stale independently. When you add a note, edit all of them in the same pass — a file listed in one index but not the others reads as a packaging bug to the user.

When you write many files in a pack, batch the `write_file` calls in parallel within one assistant turn — independent file writes have no ordering dependency and run concurrently. A bulk rename or link-repair pass is the exception: run it as a scripted loop over the file list (see `scripts/check_wikilinks.py` for the audit side) and verify the result by re-running the audit, not by trusting the count of successful edits.

## Scripts

These live next to this SKILL.md. The pack audits take a pack directory.

- `scripts/check_wikilinks.py <pack-dir>` — exits 1 if any wikilink target
  basename resolves to no note in the scanned root. The floor check. Run it
  on every pack before handing it over.
- **Scope the audit to the common ancestor of the pack and its link targets.**
  The script collects candidate stems only from the directories you pass, so a
  link that points *upward* — a pack note linking to its domain index one level
  above — reports as dead when you audit the pack folder alone, while the same
  link passes when you audit the domain folder. Audit the domain that contains
  the pack, not the pack alone, or you will "fix" a link that was never broken.
- `scripts/check_pack_consistency.py <pack-dir> --forbid-term "Old Name"
  --forbid-script cjk,cyrillic` — the revision check. Finds plain-text
  mentions of an element you replaced in an earlier revision, and flags
  characters from writing systems the pack should not contain. Supports
  `--allow-term` for references that are meant to survive and `--quiet`
  for exit-code-only use. Scope it to the pack you wrote: the vault
  legitimately contains other scripts, so a vault-wide run reports
  findings that are not breakage.
- `scripts/check_math.py <file-or-dir>` — LaTeX delimiter audit. Flags a
  formula wrapped in backticks (the usual cause of "Latex wird nicht
  gerendert"), a code span crossing a line boundary, an odd number of `$`
  outside code spans, a raw `|` inside `$…$` in a table row (ends the cell),
  and a formula that starts with a bare `{` (a LaTeX group that renders as
  nothing). `python3 scripts/check_math.py --prose-diff OLD.md NEW.md`
  proves a repair lost no prose: it strips math and code spans from both
  files and compares the remaining word counts, so any word that disappeared
  shows up as a hard failure.

**Pitfalls:**

- DO NOT dump the whole conversation into one giant note. The user's request for "a folder" or "save it" implies navigable structure, not a wall of markdown.
- DO NOT skip the README. Without an index, the user has to remember folder structure. The README is the entry point.
- Wikilinks are exact-match on the file basename — no `.md` extension. `[[Recipe Name]]`, not `[[Recipe Name.md]]`.
- **Duplicate basenames make `[[README]]` ambiguous.** Once two packs each
  have a `README.md`, every `[[README]]` link resolves to whichever one
  Obsidian picks, and `check_wikilinks.py` will NOT catch it — the script
  only asks whether *some* note has that stem, so it passes while the link
  is effectively broken in the app. In a vault with more than one pack,
  name each index after its own topic (`Reisen.md`, `London-Dezember-2026.md`)
  and link the exact basename. Keep `README.md` only for the pack that
  genuinely is the vault's top index.
- **When an existing `README.md` index has to stay named `README.md`, disambiguate
  the link with its path instead of renaming the note.** A domain index that other
  folders already link to cannot be renamed without breaking those links. Write
  the path-qualified target: `→ zurück zu [[Persönliche Notizen/README]]`.
  Obsidian resolves by basename, so the folder prefix makes the app open the right
  file, and `check_wikilinks.py` strips the path before matching, so the audit still
  passes. A bare `[[README]]` in the same spot is the ambiguous form above.
- **The separator is part of the name.** A note saved as `Kung-Pao-Chicken.md` is NOT reachable via `[[Kung Pao Chicken]]` — that renders as a live-looking link to nothing. Packs drift this way when notes are authored with spaces and filenames end up hyphenated (or vice versa). Pick ONE convention for a pack and make link text equal the filename byte-for-byte.
- **Never let a pipe or a slash into a filename.** Property names scraped from
  booking sites arrive full of `|`, `/`, `:` and `*`. A `|` in a filename is
  also the wikilink alias separator, so `[[King size bed| near Stratford]]`
  renders as a link to "King size bed" with the rest as an alias — the target
  silently breaks. A `/` in a filename is a directory separator and the write
  fails outright or lands in the wrong place. Slug every scraped name first
  (replace `/\:*?"<>|#^[]` with `-`), use the slug as the filename, and make the
  wikilink text equal that slug byte-for-byte. When you slugs, also strip
  stray trailing punctuation left by the replacement.
- **Render into a clean directory every time.** When a note generator writes
  many files, re-running it after a fix leaves the previous run's files behind
  — including ones whose names the fix was supposed to change. Wipe the
  generated directory before re-rendering, or you ship both the old and new
  filenames and the pack has duplicates.
- **Dead links are silent.** Obsidian renders an unresolved wikilink as a normal link, so a pack can be full of them with no visual warning. When you touch a pack, audit it: `python3 scripts/check_wikilinks.py <vault-paths>`. Repair by renaming the link text to match the real filename, not by renaming the file — filenames are referenced from indexes and other notes.
- **A note that exists but is not in the index is invisible.** The README file table and the structure tree are hand-maintained prose, not generated from the directory, so they go stale the moment you add a file. Adding a note to a pack means editing EVERY index that lists files: the domain README's structure tree, the pack README's file table, and the trip index. A note can be on disk, synced, and byte-identical on the remote and still be unreachable for a user who navigates by index — and the folder tree in the app is not how they read. When a user says "I can't see it", suspect the index before suspecting the sync: check that the new file is listed in the tree, then check the sync.
- **Stale cross-references are also silent, and the wikilink audit cannot see them.** When you revise a pack and replace an element (a venue, a price, a route, an opening day), the OLD element survives as plain prose in files you did not think to re-read: day-by-day routing lines, weather swap tables, budget lines, "still to book" checklists. A wikilink audit passes, the pack reads fine, and the user is pointed at something that is no longer the plan. After every revision, grep the pack for the replaced term and fix each remaining mention, including the ones that are legitimately meant to survive (say so explicitly in the note instead of leaving an unexplained reference).
  ```bash
  grep -rn "Old Venue Name" <pack-dir>
  ```
  For a reusable audit that also flags stray-language leakage, use `python3 scripts/check_pack_consistency.py <pack-dir> --forbid-term "Old Venue Name" --forbid-script cjk,cyrillic`.
- **Long prose authored in a non-native language leaks foreign words into the note.** Writing a whole pack in German while the model has other languages loaded produces stray words from another language inside German sentences, in CJK or Cyrillic, and occasionally an untranslated English fragment in a German table cell. Nothing in the note looks wrong at a glance and a wikilink audit passes. Sweep the finished pack for out-of-script characters before handing it over.
  ```bash
  grep -rnP '[\x{0400}-\x{04FF}\x{4e00}-\x{9fff}]' <pack-dir>
  ```
  Also read the German tables cell by cell: an English adjective in a German table row is the same defect in Latin script and the script grep will not catch it.

  **A stray Latin-script fragment usually arrives with a stray punctuation mark attached.** Look for the `=` or `|` or a doubled word right after the leak: `gratis,=uplifting`, `gratis, Some Ticketinhaber`. The mark is the tell — a German sentence does not put `=` mid-clause, and an English phrase in a German cell is preceded by whatever punctuation the model emitted with it. Grep for the suspicious compounds directly:

  ```bash
  grep -rnE '=[a-zA-Z]|\| *[A-Z][a-z]+ [A-Z][a-z]+' <pack-dir>
  ```

  Then read every line the grep returns. A script-range check cannot catch this class, because the leak is in the same alphabet as the prose.
- **Scope the audit to the pack you wrote.** A vault-wide run reports dead links in folders you never touched. These are pre-existing, not your breakage — audit your pack directory to prove it is clean, and mention the unrelated ones to the user rather than silently repairing or silently ignoring them.
- **Another session may be writing to the same folder right now.** A concurrent agent working the same brief can add files and edit yours mid-task, and its edits land without a diff you asked for. Before a long revision, list the pack directory and check modification times; re-read any file you are about to patch instead of trusting the copy you read earlier. When the other session's research contradicts yours, reconcile rather than overwrite: the pack must end with ONE answer per question. Say in your reply which findings you adopted and which you replaced, so the user knows the note they open is the merged one.  Never silently drop the other side's work — it may be better researched than yours.
- **Scope the task to the file when the user says to ignore a concurrent session.**
  If he says another session is working the sync and to ignore it, do exactly
  that: edit the named file, skip the sync, and do not chase the remote copy
  or a mirror of the note in another tree. A duplicate copy can be deleted
  mid-task by the other session, so re-check that a path still exists before
  writing to it, and write only to the canonical path. Report what you
  changed and let the sync land on its own.
- **A "dead link" reported for a name containing `. ` is a script artifact.** `Path(target).stem` truncates at the first dot, so `K2. Kingston Stay` is looked up as `K2`. Check the file actually exists before renaming anything; renaming a correct note to satisfy the audit breaks the real link.
- **The audit proves the target exists, not that it is unique.** `check_wikilinks.py`
  matches on stem across the whole scanned root, so a link to a name that
  exists twice passes. When two notes share a basename, the link is ambiguous
  in Obsidian and the script is silent about it. Name indexes after their
  topic instead of naming them all `README.md`.
- **Naming convention, one per pack.** Hyphens or spaces both work in
  wikilinks, but mixing them inside one pack is where dead links come from.
  Pick one and make the link text equal the filename byte-for-byte.
- Resolve the vault path BEFORE any write — see "Vault path" above. Construct paths with the resolved absolute path, never with `$OBSIDIAN_VAULT_PATH` in the string.
- When writing many files in a pack, batch the `write_file` calls in parallel within one assistant turn — independent file writes have no ordering dependency and run concurrently.
- Topic-appropriate file names matter: hyphens or spaces both work in wikilinks, but be consistent within a pack. Pick one style and stick to it.
