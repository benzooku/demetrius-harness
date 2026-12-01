# Git graft + retargeting reference

## The graft

Move a tracked directory into another repo with its history intact.

```bash
# 1. split the subtree into its own branch (commits = the corpus's history)
git subtree split --prefix=<old-prefix> -b split/<name>

# 2. in the TARGET repo, add the app repo as a remote and graft
git remote add app /path/to/source-repo
git fetch app
git subtree add --prefix=<new-prefix> app split/<name>
```

`git subtree add` creates a merge commit whose second parent is the
split branch. That second parent is the whole preserved history.

### When the corpus has no single source branch

Content can live on several branches (a parked work branch, a docs
branch, an unreleased feature branch). Grafting one branch loses the
others. Union them first:

```bash
git checkout -b split/<name>-union split/<name>
git merge --no-ff split/<other>     # resolve README conflicts by hand
```

Hand-resolving the conflict is the point — a union that silently
resolves in favour of one side drops the other side's entries. When the
conflicting files are index tables, the resolution is to keep BOTH
sides' rows.

## Reading history after the graft

```bash
# the graft commit's second parent = the original corpus history
git cat-file -p <graft-sha> | grep ^parent
git log --oneline <graft-sha>^2 | wc -l      # commits preserved

# per-file history DOES NOT cross the prefix rewrite
git log --follow -- <new-prefix>/entry.md   # shows only the graft commit
```

The second is a `git subtree` trait, not data loss: the commits are
ancestors and `git show <sha>:<path>` reaches them. For "when was this
entry changed", read the SOURCE repo instead:

```bash
git -C /path/to/source-repo log --oneline -- <old-prefix>/entry.md
```

## Verifying the graft

```bash
# commits preserved on the second parent
git -C <target> rev-list --count <graft-sha>^2

# files present in the target, gone from the source HEAD
git -C <target> ls-files <new-prefix> | wc -l
git -C <source> ls-tree -r --name-only HEAD | grep -c '<old-prefix>'
```

## The retargeting sweep

```bash
python3 scripts/find_path_references.py <fragment> <root> [<root> ...]
```

Prints two sections: LIVE POINTERS (rewrite these) and HISTORICAL
CANDIDATES (leave these). The split is by glob, so tell the script
which paths are historical:

```bash
--historical-glob '*/plans/*' \
--historical-glob '*_generated.md' \
--historical-glob '*CHANGELOG*'
```

Also sweep the tools, not just the prose:

```bash
grep -rn '<fragment>' ~/.hermes/skills/ ~/.hermes/bin/ ~/.hermes/scripts/
```

Retarget each hit by kind:

| Hit | Action |
|---|---|
| prose path reference in a live doc | rewrite to the new home |
| a script's default `--path` | rewrite to an absolute/`~` path; keep the relative form working when `--root` is given |
| a script's default `--root` | point it at the repo that holds the CODE, not the repo you happen to be in |
| a linter resolving a file's git history | resolve against that file's own git root |
| a docstring in source code | rewrite — it is a live pointer |
| an append-only section | leave it; append a NEW entry describing the move |
| a generated changelog | leave it — it stores literal commit subjects |

## The two-commit write-back

After the split, one write-back is TWO commits:

```bash
# the entry, in the corpus repo
git -C <corpus-repo> add <prefix>/...
git -C <corpus-repo> commit -m "docs(<prefix>): ..."

# the spine, in the app repo
git -C <app-repo> add .hermes/PROJECT.md
git -C <app-repo> commit -m "docs(spine): ..."
```

The counts in the two commits must agree. A spine that says "4
findings" while the entry lists 5 is how findings get dropped.
