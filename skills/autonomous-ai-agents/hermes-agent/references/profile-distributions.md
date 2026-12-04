# Profile distributions: packaging a profile for another Hermes

Use this when the user wants their Hermes setup versioned in git, moved to a second
machine, or shared with another instance. The vehicle is a *profile distribution*: a
git repo with `distribution.yaml` at its root, installed with
`hermes profile install <source> --name <name>`. The source is a local directory or a
git URL (`github.com/user/repo`, `https://`, `git@`, `ssh://`, `git://`).

The manifest and installer behaviour live in `hermes_cli/profile_distribution.py`.
Read it before asserting what a distribution can and cannot carry.

## Repo layout that installs cleanly

```
distribution.yaml      manifest, required at the root
SOUL.md                identity, loaded every session
config.yaml            settings (never secrets)
KEY-FACTS.md           durable facts a plugin injects
skills/  plugins/      the capability set
cron/jobs.json         job definitions only
memory-seed/           MEMORY.md + USER.md, copied in by hand
patches/  scripts/     repo-side tooling, never installed
extras/                templates for files the installer skips
```

## Manifest fields

```yaml
name: my-harness
version: 1.1.0
description: "..."
hermes_requires: '>=0.23.0'
author: ...
license: MIT
env_requires:
- name: SOME_API_KEY
  description: what it serves
- name: OPTIONAL_PW
  description: what reads it
  required: false
distribution_owned:
- SOUL.md
- config.yaml
- skills
- plugins
- cron
- KEY-FACTS.md
- memory-seed
```

- `env_requires` entries are mappings with `name`, `description`, `required`
  (default true) and `default`. The installer writes `.env.EXAMPLE` from them when the
  target has none, so declare credential NAMES there and keep the values on the host.
- `distribution_owned` is an allowlist: with it set, ONLY those paths are copied, and
  everything else in the repo is ignored by the installer while staying versioned.
  That is what makes `patches/`, `scripts/`, `extras/` and docs safe to ship. Without
  an allowlist the whole payload minus the user-owned exclusions is owned, which is
  how a stray `extras/` file ends up inside someone's profile.
- `hermes_requires` fails the install fast when the target Hermes is too old.

## What the installer will not carry

Each of these needs a documented manual step, or the second machine silently runs a
different agent:

- **`memories/`** is user-owned state and is never overwritten. Ship it as
  `memory-seed/` and copy the files in after installing. Facts that must travel
  automatically belong in a root file a plugin reads (for example
  `$HERMES_HOME/KEY-FACTS.md` via `grounded-recall`), not in `memories/`.
- **Credential stores** (`.env`, `auth.json` and Hermes' copies of them) are
  installer-owned at any depth and are never written.
- **A memory provider's own settings file** is not a distribution-owned path. Honcho
  reads `$HERMES_HOME/honcho.json` and falls back to the default profile's
  `~/.hermes/honcho.json`; ship a template under `extras/` and copy it.
- **Cron scheduler state.** Only `cron/jobs.json` is a definition; siblings
  (`executions.db`, `output/`, ticker files) are runtime data. Jobs arrive PAUSED on
  purpose, so a fresh install cannot start messaging anyone or touching a live
  account. Say so in the guide and have the user review with
  `hermes -p <name> cron list` before resuming.
- **Symlinks** in the payload are refused.

## Local core patches

A patch to the Hermes checkout itself cannot be a plugin when the behaviour is built
inside core (the aux path calls the builder directly and bypasses plugin middleware).
Ship it as files, because `hermes update` rewrites the tree and drops it every time:

```bash
# provenance: the individual commits
git format-patch --no-signature -o <repo>/patches/hermes-agent <base>..<tip>
# what actually gets applied: one delta for 3-way application
git diff <base>..<tip> -- <paths the patch touches> > <repo>/patches/hermes-agent/combined-delta.patch
```

Then a `scripts/apply-agent-patches.sh` that probes for the patch, applies
`git apply --3way` only when missing, and probes again. Two rules make it work:

- **Probe behaviour, not a string.** Import the function the patch adds and call it.
  Grepping for a keyword that lives in a different file returns zero on a healthy
  tree and reads as "patch lost" when nothing is wrong.
- **Never cherry-pick after an update.** The old SHAs are gone and each pick
  conflicts; the delta with `--3way` resolves what upstream did not touch and leaves
  markers only where it did.

Scope the diff pathspec to the paths the patch touches, then check it covers the
source of every test you include. A pathspec with `tests/` but not the module under
test ships a test that fails on the target.

## Refreshing the repo from a live profile

The profile is the source of truth; the repo is the copy you ship. A sync script
should `rsync -a --delete` the capability directories with the profile's bookkeeping
excluded, copy the single files, and then scrub host secrets:

```
--exclude '.curator_state/'  --exclude '.curator_ledger.jsonl'
--exclude '.hub/'  --exclude '.locks/'
--exclude '.usage.json'  --exclude '.usage.json.lock'
--exclude '__pycache__/'  --exclude '*.pyc'
```

- **Scrub secrets and fail loudly if one survives.** A host password that lives in a
  skill or a memory file is not harness content. Replace it with an env var reference
  and exit non-zero when a plaintext copy is still in the tree, so the commit cannot
  happen with it.
- **Diff before you sync, per file, and decide the direction.** The repo copy can be
  NEWER than the live profile: a fix committed to the repo and never applied back
  would be reverted by a blind sync. Leave such a file out of the automated sync and
  say why in the script.
- Plugin `.install-metadata.json` carries the catalog pins and belongs in the sync;
  bytecode does not.

## Verifying an install

```bash
hermes -p <name> doctor
hermes profile info <name>          # manifest version, requirements, source
hermes -p <name> cron list         # jobs present and paused
hermes -p <name> chat -q "which model are you?"   # identity and model actually loaded
```

`hermes profile update <name>` re-pulls a distribution and preserves user data;
`config.yaml` is distribution-owned but preserved on update unless forced.
