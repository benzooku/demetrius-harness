# Rewriting an existing pack that failed the quality bar

When the complaint is about the notes themselves ("die sind alle eher schlecht,
zu kompliziert und ohne direkte einfache Beispiele") rather than about one task,
a full rewrite is the job, not a patch of individual notes. The source material
exists; the defect is the register. This is the procedure for that mode. The
always-on rules and the authoring procedure live in the parent SKILL.md.

## Diagnose the defect in one sentence first

Name the mechanism, because the style contract is written against it. In the LA
pack the failure was: every note quotes the script verbatim and then explains in
the same register, so the note is as dense as the lecture. A rewrite that copies
the old note's structure reproduces the defect.

## 1. Back up before the first write

The KIT vault is not under version control, so an overwrite has no undo.

```bash
cp -a ~/vault/"KIT Informatik BSc WS2026-27/<Course>" ~/backups/<course>-<date>
find ~/backups/<course>-<date> -name "*.md" | wc -l
```

Confirm the count against the source before any subagent starts.

## 2. Settle scope and model with the user, in numbers

Two questions, one `clarify` call, each with a recommendation first:

- **Scope.** Ambiguous wording ("Formelsammlung und Glossar sind auch
  übersichtlich") can mean "also rewrite them" or "they are fine". Guessing costs
  a whole wave of subagent time. Offer: both / neither / only one.
- **Model.** A pedagogy rewrite of a 135k-word pack is not a cheap-model job. He
  weighs quality against cost himself; present the word count and the options
  (configured cheap model with a pilot first, strong model for everything, or
  cheap model plus parent review).

## 3. Write the style contract to a file, once

Put it in the scratch dir and give every subagent the path. Repeating the rules
inline in each prompt drifts between waves. The contract fixes:

- the section list and their order
- which parts of the old file stay word-for-word (frontmatter `tags`/`aliases`,
  H1, the `Quelle im Skript` line, `Siehe auch`, the backlink)
- which parts are rewritten in own words
- banned phrases and punctuation (em dashes)
- sentence-length and line-count window
- what must not be touched at all (other folders, README, the source PDF)

State the source-of-truth rule explicitly: the script PDF is the truth, the old
note is material. Otherwise a writer subagent paraphrases the old note.

**Inventory the old pack's metadata fields before fixing the preserve-list.** The
preserve-list is normally written from two or three sample notes, so a field that
exists in only a few notes is missing from it, and every writer then deletes it
silently. The style checker passes, because it only knows the fields the contract
names. Count the bolded field labels across the whole pack first:

```bash
cd <backup>/01 Themen
for f in *.md; do sed -n '1,20p' "$f" | grep -o '^\*\*[^*]*:\*\*'; done \
  | sort | uniq -c | sort -rn
```

Add every field that appears anywhere to the contract as "copy it when the old
file has it, never invent it when it does not". A field present in 4 of 63 notes
is still content, and it is usually the one marking what is exam-relevant.

**State the precedence when two rules collide.** The preserve-verbatim list and
the banned-pattern list disagree whenever the old note used a banned character as
a separator inside a preserved section, which is common (`Siehe auch` and the
Kurzfassung both do it). Write down which rule wins, or different children will
resolve it differently and you get a mixed pack.

**Spell out the checker's counting behaviour, not just its thresholds.** A
sentence-length limit is not self-evident to a writer: the checker splits on
sentence punctuation and counts whitespace tokens, so LaTeX tokens
(`$x \in M$`) inflate the count and a sentence that reads short can fail. When a
pilot wave passes and the next one fails on the same rule, this is usually why.
Say in the brief that LaTeX counts as words and that the remedy is splitting the
sentence at a natural point, not deleting words.

## 4. Enforce the contract mechanically

A subagent that writes the note is the one most likely to break the style, and it
cannot see its own register. Run `scripts/note_contract_check.py` (see its header
for the full call) on every rewritten file. Require each writer subagent to run it
on its own files and fix every finding before it reports, then run it yourself
over the finished pack.

Sanity-check the checker before trusting it: run it against one of the old notes.
An old note should fail with a plausible list of findings. A checker that passes
everything measures nothing.

## 5. Pilot on a spread sample, then read the output

Dispatch one wave over notes from *different* chapters, not a contiguous block, so
the contract is tested against different content. Read what the subagents wrote.
Fix the contract, then fan out. A contract flaw found after the whole pack is
rewritten costs the whole pack.

## 6. Fan out in waves with explicit file lists

`oneshot_max_children` bounds the parallelism. Three or four files per subagent
keeps each inside a sane context. Give every subagent exact absolute paths, never
a number range to infer, and say which files it must not open.

**Size the wave to the model, not only to the context.** On a premium model, two
children with three files each beat four children with four. A wave that runs out
of provider budget fails uniformly, so the whole wave is lost at once, and a bad
brief in one large wave costs everything in it. Small packages also make the
inventory in step 7 cheap, because the failure set is one package.

Each subagent prompt carries: the contract path, the check-script path, the
per-file workflow (read old note, read the cited PDF pages with pymupdf, write,
recompute every numeric example with Python, run the checker), and a fixed
five-line report format. A fixed report format makes the waves comparable.

## 7. When a wave reports failure, inventory before re-dispatching

A subagent that dies on a rate limit or quota error mid-run is reported as
`failed` with no artifact summary, but the files it already wrote are on disk.
Re-dispatching the whole wave pays for work that exists.

```bash
cd <pack>/01 Themen
for f in <files of the failed wave>; do
  printf '%s  %sZ  %s\n' "$(grep -c '<first required heading>' "$f")" \
    "$(wc -l < "$f")" "$f"
done
```

A nonzero heading count means the file was rewritten. Then run the checker over
exactly that set: some will be clean, the rest carry a handful of mechanical
findings. **Fix those in the parent session with `patch`** — a sentence split or
a formula moved out of the plain-language section is a one-line edit and costs no
subagent budget. Re-dispatch only the files that were never touched.

This also tells you whether the wave died at the start (nothing written, the
brief is suspect) or at the end (the work landed, the budget ran out), which
changes what you do next: fix the contract, or pick up the remainder.

**Anchor a restore-patch on text you just read, never on a line reconstructed from
memory.** Restoring a dropped metadata field means editing a preserved region. A
context-aware fuzzy patch that cannot match its anchor exactly shifts the boundary
and overwrites the neighbouring preserved line instead, which is the one line the
contract promised to keep. Read the exact current line out of the file or the
backup, use it as `old_string`, then diff every preserved line against the backup:

```bash
for f in <patched files>; do
  a=$(grep 'Quelle im Skript' "$f"); b=$(grep 'Quelle im Skript' <backup>/"$f")
  [ "$a" = "$b" ] && echo "OK $f" || echo "ABWEICHUNG $f"
done
```

A field-count check is not enough: the restored field and the clobbered neighbour
can both be present, so compare the lines themselves.

## 8. Rewrite `00 Übersichten/` as a second document class

The overview files are not topic notes and must not be pushed through the topic
contract. Write a second contract and a second checker for them, and dispatch
them after the topic notes are done. Depth: `references/overview-documents.md`.

The two things that go wrong here: a checker built for the topic section list
reports every overview file as broken, and a writer "fixes" a link that points
outside the pack folder by deleting it instead of path-qualifying it.

## 9. Put the delegation model back

Flipping `delegation.model` for a quality rewrite leaves the cheap model off for
the next session unless it is restored. Do it after the last wave.

## 10. Audit the finished pack for content loss, not only for contract violations

Both checkers pass on a note that silently dropped a paragraph, because they only
know the rules the contract names. Close the pack by comparing what the old notes
cited against what the new ones cite, mechanically:

```bash
python3 - <<'EOF'
import re, pathlib
old = pathlib.Path('<backup>/01 Themen'); new = pathlib.Path('<pack>/01 Themen')
pat = re.compile(r'(?:Definition|Satz|Hilfssatz|Bemerkung|Beispiel|Fazit|Folgerung)\s+(\d+\.\d+\.\d+)')
for p in sorted(new.glob('*.md')):
    o = old / p.name
    if not o.exists(): continue
    miss = set(pat.findall(o.read_text())) - set(pat.findall(p.read_text()))
    if miss: print(p.name, sorted(miss))
EOF
```

A drop in cited numbers is expected and not a defect: the rewrite removes verbatim
script quotes, and a quote carries its own label. The question is whether the
**statement** survived or only the citation. Spot-check the missing numbers by
reading the old paragraph around each one and searching the new note for the
concept, not for the number. A side remark (an axiom-existence caveat, a framing
that states a property as an element count) can vanish entirely, and it will not
show up in any checker.

Then report the real losses to the user **by name** instead of declaring the rewrite
lossless. He cannot know a paragraph is gone unless you say which one and where it
was.

Close with one sweep over every file, not only the last wave: file count, both
checkers, em dashes, dead wikilinks, leftover old headings, and a line-by-line diff
of every preserved field against the backup.

**An em-dash ban forces H1 edits; check what the links target before accepting one.**
The H1 and the filename are separate strings. Wikilinks resolve by basename, so a
rewritten H1 is harmless, but a link that targets the old H1 text or an alias needs
that alias updated. Grep the pack for the old title string instead of assuming.

**A child that reports "planned but not written" needs a one-file brief, not a
rerun.** Tool-budget exhaustion differs from a rate limit: the content is planned and
only the write call is missing, so re-dispatching the original multi-file brief makes
the child spend budget again on the reading it already did. Name the single file, say
it is the only file the child writes, and tell it to budget no other steps.

## Report format for writer subagents

```
Dateien: <Liste der geschriebenen Dateien>
Zeilen: <alt gesamt> -> <neu gesamt>
Prüfskript: <sauber | n Fehler offen, welche>
Zahlen nachgerechnet: ja/nein, wie viele
Offene Punkte: <was nicht ging, oder "keine">
```
