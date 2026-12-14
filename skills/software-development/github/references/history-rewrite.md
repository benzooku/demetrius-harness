# Rewriting a repo's history to remove leaked data

## When to Use

- A repo that is already pushed contains data that must not stay public: a secret,
  a name, an address, anything a scrub of the working tree did not reach.
- Someone asks whether a public repo still serves a commit that is no longer on
  any branch.

The rewrite is irreversible on the branch, so the order below matters.

## 1. Back up before touching anything

```bash
git bundle create <repo>-pre-rewrite.bundle --all
```

A bundle of all refs is the only undo. Keep it until the host side is settled.

## 2. Scan history, not the working tree

A clean tree says nothing about the commits behind it. Enumerate every blob that
was ever committed and grep the contents:

```bash
git rev-list --all --objects | awk 'NF==2 {print $1}' | while read sha; do
  git cat-file -p "$sha" | grep -qE '<pattern>' && echo "$sha"
done
```

Old blobs hold pre-scrub content, including secrets the current tree no longer
has. Grep every commit message too (`git log --all --pretty=format:%B`): a message
is part of the history and a pass over file contents does not touch it.

## 3. Install the tool into a venv

`git-filter-repo` is not a git builtin, and the system Python is usually
externally managed, so a bare `pip install` is refused:

```bash
python3 -m venv <scratch>/fr-venv
<scratch>/fr-venv/bin/pip install git-filter-repo
```

Call it by its full path (`<scratch>/fr-venv/bin/git-filter-repo`), not as a bare
`git filter-repo`: the venv's bin directory is usually not on PATH.

The rewrite removes the repo's `origin` remote on purpose, so re-add it before
pushing (step 5).

## 4. Rehearse on a clone, then run it for real

```bash
git clone <repo> <scratch>/rewrite-test
cd <scratch>/rewrite-test
<scratch>/fr-venv/bin/git-filter-repo \
  --replace-text <rules-file> \
  --replace-message <rules-file> \
  --force
```

Rules are one per line, `literal:<old>==><new>` or `regex:<pat>==><new>`. Order
them longest-first so a longer form wins over the bare token inside it.
`--replace-text` covers file content only; without `--replace-message` the commit
messages keep the data.

Re-run the step-2 scan on the clone and confirm the tracked-file count is
unchanged before touching the real repo.

## 5. Verify locally, then push

```bash
git cat-file -t <old-sha>    # expect failure: the object is gone
git reflog                   # expect empty
git fsck --unreachable       # expect nothing
```

`filter-repo` removes the `origin` remote on purpose, so re-add it before pushing:

```bash
git remote add origin <url>
git push --force origin <branch>
```

## 6. A force-push does not delete anything on the host

This is the step that is easy to get wrong, because the local repo looks clean.
Moving a branch pointer leaves the old objects in place, and a host keeps
unreachable objects addressable by SHA:

```bash
curl -s -o /dev/null -w '%{http_code}\n' \
  https://api.github.com/repos/<owner>/<repo>/commits/<old-sha>
curl -s https://raw.githubusercontent.com/<owner>/<repo>/<old-sha>/<path>
```

If those still answer 200, the data is still served. `git ls-remote` is not the
check: it lists refs, so an old SHA being absent from it says nothing about the
objects. Only deleting and recreating the repo, or a host-side garbage collection,
removes them.

## 7. Purging the host

Deleting the repo needs the API, and an SSH key authenticates git only. When `gh`
is unauthenticated and no token is in the environment, you cannot delete it
yourself: say so, and hand over the exact UI path
(`Settings` -> `Danger Zone` -> `Delete this repository`, confirm by typing the
`owner/repo` slug) or ask for a token with `repo` scope. Do not go looking through
`.env` files for a credential the user did not offer.

After the user deletes and recreates the repo, push the rewritten history into the
empty one and verify against the host again: every old SHA must answer 404/409/422
from the commits API, and `raw.githubusercontent.com/<owner>/<repo>/<old-sha>/<path>`
must 404 for the files that leaked. A repo recreated with a README or `.gitignore`
already in it is not empty, so the push needs `--force`.

One false alarm to expect: after a deletion, `raw.../<branch>/<file>` can 404 while
`raw.../HEAD/<file>` and the commit SHA both serve the real file, and the contents
API lists it. That is a stale raw-CDN entry from the deletion, not a missing file —
check the SHA and the contents API before concluding a push dropped something.

## 8. Retire the backup

The pre-rewrite bundle holds the leaked data in full. Once the new remote is
verified clean, delete it rather than leaving a second copy on disk.

## Reporting

State which data was reachable, and for how long, in plain terms. A rewrite that
cleaned the branch and left the objects addressable is a partial fix; calling it
done would be wrong.
