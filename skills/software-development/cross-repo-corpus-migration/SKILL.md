---
name: cross-repo-corpus-migration
description: "Move a tracked doc corpus into another git repo."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [migration, git, subtree, corpus, planning, vault]
    related_skills: [figure-it-out, code-wiki, obsidian]
---

# Cross-repo corpus migration

Moving a tracked document corpus (planning entries, notes, specs) out of
the repo that happens to hold it today, into the repo that should own it
— without losing the review trail, without leaving a tool pointing at a
path that no longer exists, and without creating two repos that both
claim the same file.

## When to use

- The corpus should live somewhere other than where it is tracked now
  (an Obsidian vault, a docs repo, a team-shared repo).
- Two repos now hold related content and both must be able to write to
  the corpus.
- A tool reads the corpus from a hardcoded path (linter, triage script,
  verifier, CI job, skill, adapter).

Not for: moving code between repos with no content split, or a
one-file move. Both are plain `git` jobs.

## Step 1 — Write the ownership table before touching anything

Every file lands in exactly one repo. The table IS the spec that the
rest of the steps implement.

| Content | Repo | Branch | Who writes it |
|---|---|---|---|
| corpus entries | vault | main | workers, via write-back |
| spine / design book | app | development | dispatcher |

If a row could be argued, it is not decided yet. Two repos claiming
the same file is the exact failure this step exists to prevent, and it
is invisible until two sessions edit the same file from different
working directories.

**Then write down the write-back shape.** If the corpus moves to its own
repo, a write-back becomes TWO commits in TWO repos: the entry in the
corpus repo, the state/spine in the app repo. One commit cannot span
both. Decide this before the first write-back, not after.

## Step 2 — Fix the path vocabulary BEFORE the move

Three kinds of path, three spellings. Mixing them is how a later grep
misses half the references.

- **Corpus self-reference** — how the corpus refers to itself
  (`~/vault/blackgem/future-work/`).
- **Code / design reference** — how other docs point at the source repo
  (`~/repos/blackgem_v2/...`).
- **Absolute** — for tools and scripts that need a real path.

Relative links inside the corpus stay relative; they survive relocation
untouched. Only prose path references get rewritten.

## Step 3 — Preserve history with a subtree graft

Never `mv` a tracked tree and call it done — that throws the review
trail away. `git subtree split` produces a branch whose commits are
exactly the corpus's history; `git subtree add` grafts it under a new
prefix in the target repo.

Exact commands, the multi-source union case, and how to read history
afterwards: `references/git-graft-and-retargeting.md`.

## Step 4 — Build the consumer inventory, then retarget

Consumers are everything that names the old path: skills, scripts,
linters, verifiers, adapters, CI config, docstrings in the source code.

```bash
# the fragment, not the full path - the full path misses the short forms
grep -rn 'OLD_PATH_FRAGMENT' <roots>
```

Inventory before editing, so you know the full blast radius:

```bash
python3 scripts/find_path_references.py OLD_PATH_FRAGMENT <roots> \
  --historical-glob '*/plans/*' --historical-glob '*CHANGELOG*'
```

### Live pointers vs historical records — the rule that decides every hit

A path in a document can mean two opposite things:

- **A live pointer** names where the thing IS now. Rewrite it.
- **A historical record** names where the thing WAS. Leave it.

Rewriting a historical record falsifies it. A changelog line that stores
a literal commit subject is quoting the past; a dated plan file describes
what was true when it was written; an append-only deviations section is
a ledger whose whole value is that entries are never edited.

**Test every hit against this question: would rewriting this make the
document lie about something that already happened?**

If yes, leave the path alone and record the migration as a NEW entry in
the append-only section instead. Rewriting the old entry in place is
never the fix — it is a second violation of the same rule.

Mechanical tells that a hit is historical: the line sits under a
`Deviations` / `Changelog` / `History` heading, the file is named
`*_generated.md`, the file lives under a dated `plans/` folder, or the
path appears inside a quoted commit subject.

## Step 5 — Retarget the tools, not just the prose

Every tool that resolves the corpus path needs its default moved, and
its root semantics re-derived:

- A script whose `--path` was repo-relative now needs an absolute or
  `~`-prefixed default, with the repo-relative form still working when
  `--root` is given.
- A script whose `--root` defaulted to `.` searched "the repo I am in".
  After the split that is the wrong tree — the corpus is in one repo and
  the code is in another. Give it two distinct roots: corpus path and
  code root.
- A linter that resolves a file's git history must resolve it against
  **that file's own git root**, not against the repo that happens to
  hold the spine.

Test each retargeted tool against the new layout, not against the old
one. A tool that silently searches the wrong tree reports plausible
answers that are all wrong.

## Step 6 — Verify before declaring it done

```bash
# corpus present in the target, gone from the source
git -C <target> ls-files <corpus-prefix> | wc -l
git -C <source> ls-tree -r --name-only HEAD | grep -c '<old-prefix>'

# no live references to the old path outside historical records
# (the retargeting script prints both sections separately)

# each retargeted tool still answers correctly against the new layout
```

## Pitfalls

- **Do not rewrite historical records.** A path that describes the past
  is not a stale pointer. Rewriting it falsifies a record that is
  supposed to be immutable, and append-only sections exist precisely to
  forbid it. Append a new entry describing the move instead.
- **A file's git history must be resolved against that file's own repo.**
  After the split, the corpus lives in one repo and the code in another.
  A linter that looks up commit subjects in the spine's repo resolves
  every entry to nothing.
- **Two repos means two commits for one write-back.** The corpus entry
  is committed in the corpus repo; the spine update is a separate commit
  in the app repo. A write-back that "just commits both" is committing
  half of it.
- **The corpus repo needs its own branch discipline.** It is not the app
  repo's branch; it is its own repo with its own main. Anything that
  assumes "the branch" means the app repo's branch is now wrong.
- **A directory symlink is not a directory to git.** A `.gitignore`
  entry with a trailing slash (`/deps/`) matches a directory but NOT a
  symlink named `deps`, because git treats a symlink as a file. The
  symlink then gets committed by `git add -A`, and in a worktree it
  shows up as an untracked file. Use the pattern without the trailing
  slash, or a repo-local exclude file.
- **Never delete the old history's home.** The source repo keeps the
  corpus in its past commits. That is where a future session reads
  "when was this entry changed" if the graft's per-file log is awkward
  (see the reference).
- **Verify the graft preserved the commits, not just the files.** Count
  the commits on the graft's second parent and compare against the
  source branch. A graft that silently squashed the history looks
  identical at the file level.

## References

- `references/git-graft-and-retargeting.md` — the subtree graft
  commands, the multi-source union case, reading history after the
  graft, and the retargeting sweep.
- `scripts/find_path_references.py` — sweep for old-path references and
  split the hits into live pointers and historical candidates.
