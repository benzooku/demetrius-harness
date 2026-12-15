# Profile distributions: packaging a profile for another Hermes

Use this when the user wants their Hermes setup versioned in git, moved to a second
machine, or shared with another instance. The vehicle is a *profile distribution*: a
git repo with `distribution.yaml` at its root, installed with
`hermes profile install <source> --name <name>`. The source is a local directory or a
git URL (`github.com/user/repo`, `https://`, `git@`, `ssh://`, `git://`).

the user calls this repo the **migration repo**; on this host it is
`~/repos/hermes-distribution` (remote `git@github.com:your-handle/demetrius-harness.git`).
"update the change in the migration repo" means: commit the same change to that repo,
authored the user the user, pushed to master. The plan/log repo `~/repos/agent-harness` has
NO remote, and `git push` there prints its usage string and **exits 0** — check
`git remote -v` first, and never read that exit code as a completed push.

The manifest and installer behaviour live in `hermes_cli/profile_distribution.py`.
Read it before asserting what a distribution can and cannot carry.

## Repo layout that installs cleanly

```
distribution.yaml      manifest, required at the root
SOUL.md                identity, loaded every session
config.yaml            settings (never secrets)
KEY-FACTS.md           durable facts a plugin injects
skills/  plugins/      the capability set
memory-seed/           a generalized USER.md, copied in by hand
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
- **Cron.** Leave `cron/` out of the repo and out of `distribution_owned`. A job
  carries channel ids, delivery targets, toolset allowlists and pause history, all
  per-machine state that means nothing on a second host. A distribution *can* carry
  `cron/jobs.json` and jobs arrive PAUSED on purpose, but shipping them only moves
  stale schedule state onto a machine that never asked for it. Define jobs on the
  machine that runs them, and if you do ship them, remember only `jobs.json` is a
  definition while `executions.db`, `output/` and ticker files are runtime data.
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
mirrors the capability directories with the profile's bookkeeping excluded, copies
the single files, and then scrubs host secrets. Mirror the trees in the stdlib
rather than shelling out to `rsync`: the repo lands on machines whose package set
you do not control, and a sync that needs a binary the host lacks fails halfway,
after it has already copied some files.

Exclude by matching path PARTS, not directory-only patterns. A trailing slash means
"directory only", and profile bookkeeping is not consistently shaped: `.curator_state`
is a file in some profiles and a directory in others, so `--exclude '.curator_state/'`
lets the file straight through into the repo. Match any part of the relative path
against a name set, plus a suffix set for bytecode:

```
.curator_ledger.jsonl  .curator_state  .hub  .locks
.usage.json  .usage.json.lock  __pycache__      + suffix .pyc
```

- **Scrub secrets and fail loudly if one survives.** A host password that lives in a
  skill or a memory file is not harness content. Replace it with an env var reference
  and exit non-zero when a plaintext copy is still in the tree, so the commit cannot
  happen with it.
- **Pass the secret in, never hardcode it in the script.** A script containing the
  literal both ships it and makes its own final guard match itself, so every later
  run reports "scrub failed" against a clean tree. Take it as an env var and grep
  for that value.
- **Keep the running script out of its own rewrite pass.** A scrub that walks the
  repo rewrites the sync script's own source while bash is still reading it, the
  byte offset shifts, and bash dies on garbage with a syntax error before the guard
  runs. Skip the script, or write the script from outside the pass.
- **Put grep's options before `--`.** `grep -rInF -- "$SECRET" "$REPO" --exclude-dir=.git`
  treats the exclude flag as a filename and searches it. The guard then passes on a
  tree that still holds the secret.
- **Diff before you sync, per file, and decide the direction.** The repo copy can be
  NEWER than the live profile: a fix committed to the repo and never applied back
  would be reverted by a blind sync. Leave such a file out of the automated sync and
  say why in the script.
- **The sync writes every drifted file at once, so split the commit.** Running
  `scripts/sync-from-profile.sh` for one config key also rewrites any skill that
  drifted since the last sync and pulls in new top-level config blocks from later
  profile changes (a `tts:` section can land beside your one key). Read
  `git diff --stat` and `git diff -- config.yaml` first, then commit the intended
  change on its own and the incidental drift as a second commit — otherwise the log
  shows no separation between what you meant to migrate and what came along.
- **Classify the drift in one programmatic pass before touching anything.** A blind
  mirror of a drifted profile pulls in hundreds of unrelated files and buries the
  real change. Sort every file into identical / scrub-equal / real-drift /
  only-in-profile / only-in-repo, then review only the real-drift bucket:
  ```bash
  python3 scripts/distribution-drift.py ~/.hermes/profiles/<name> /path/to/repo
  ```
  A scrub-equal file differs only by identity tokens and needs no review; a
  real-drift file has content the repo is missing. Do this in a single scripted
  pass, not one terminal call per directory: walking a large tree directory by
  directory burns a turn's tool budget before the inventory is half done, and
  the budget cuts the session off mid-inventory.
- **Diff the plugin and toolset wiring in `config.yaml` explicitly.** The plugin
  directories travelling with the repo do not enable the plugins: `plugins.enabled`
  in the shipped `config.yaml` is what switches them on, so a stale list there is a
  silent capability regression on the target machine rather than an error that
  surfaces at install time. The same holds for `agent.disabled_toolsets` and the
  `known_*` toolset blocks. Compare those keys one by one against the live profile
  instead of trusting the file copy.
- **`known_builtin_toolsets` records what the user DECLINED, so shipping it freezes
  the target.** It is the set of built-in toolsets that were switched off. Ship it
  and a toolset added by a later Hermes release never switches itself on for the
  target machine. Ship `platform_toolsets` and the target's toolset list is pinned
  exactly as the source has it. Decide deliberately which of the two the
  distribution carries, and write the decision down.
- **`known_plugin_toolsets` and `platform_toolsets` are a pair: dropping one
  without the other silently switches a plugin toolset OFF.** A per-platform
  entry in `known_plugin_toolsets` records that the plugin toolset was seen on
  that platform, and a plugin toolset that is known but absent from the saved
  `platform_toolsets.<platform>` list resolves to OFF. So removing
  `platform_toolsets` from the shipped config while keeping
  `known_plugin_toolsets.cli: [camofox]` turns camofox off on the CLI, the
  opposite of the intent. When you drop `platform_toolsets`, drop the matching
  `known_plugin_toolsets.<platform>` entries too.
- **Resolve the shipped toolset list with the core's resolver, not by reading
  the source.** `tools.toolsets._get_platform_tools(config, platform)` returns
  the enabled set for a config you build in Python. Load the profile's
  `config.yaml`, apply your removals, and compare the resolved sets before and
  after. Reading that function and reasoning about the branches gets the answer
  wrong more often than running it. Use the core checkout's own venv python
  (`~/.hermes/hermes-agent/venv/bin/python`), because the system python does
  not have the core's yaml dependency and the import fails before the probe
  runs.
- **A skill renamed on the profile needs a rename map, not a mirror.** The profile
  copy and the repo copy can disagree on a skill's directory name AND its `name:`
  frontmatter at once, and Hermes matches a skill by that frontmatter. Map the
  profile's name to the repo's generic name in the sync so directory and
  frontmatter stay consistent. Copying the profile's name verbatim drags the
  handle into the repo; leaving the repo's directory name in place ships a skill
  whose frontmatter points at a directory that is not there.
- Plugin `.install-metadata.json` carries the catalog pins and belongs in the sync;
  bytecode does not.

## Keep the machine-specific rules out of the repo

The scrub rules are per-machine: which identity tokens appear, which addresses
belong to the user's network, which skills stay on one box, which skill was
renamed, which config keys the distribution refuses to carry. None of that may
live in the repo, because the repo is the thing that travels.

Put them in a policy file next to the sync script, gitignored, and ship a
placeholder example beside it:

```
.sync-policy.json          gitignored, holds the real values
.sync-policy.example.json  committed, same shape with placeholder values
scripts/sync-from-profile.sh
```

The example file is the documentation: it shows the shape of every rule without
carrying one real name or address. The policy drives the whole sync, so the
identity rules, the exclusion lists, the rename map and the config-key removals
all live in one place instead of being scattered through the script.

Rules that belong in a policy file:

- **replacements** — the identity tokens, home paths and addresses, each with
  the mode that matches its shape: a path becomes `~`, an email becomes an
  example address, a name becomes a generic noun, and a name is matched on word
  boundaries so `Bengali` survives.
- **exclude_paths / exclude_globs** — skills and files that stay on the source
  machine, and plugin state files that are regenerated on every run.
- **rename_paths** — the profile's skill directory to the repo's generic name,
  applied to the directory AND the `name:` frontmatter.
- **config_remove_keys** — the config keys the distribution does not carry, by
  key path, so a nested block goes without touching its siblings.
- **key_facts** — the sections and paragraphs to drop from a document that
  mixes durable facts with one machine's inventory.

Two ordering rules make the scrub predictable:

- **Apply the longest pattern first.** `the user the user` must be consumed before the
  bare `the user` rule, or the two-token form never matches.
- **Match a name on word boundaries and a path as a path.** A bare name rule
  applied as a raw substring rewrites `Bengali` into `the usergali`, and the
  result reads like an edited file rather than an obvious bug.

Drop a rule and the shipped text changes shape silently, so after a sync,
grep the shipped tree for the old name and for the addresses, and diff the
result against the previous commit before committing it.

## Some files are hand-maintained, not synced

Not every file in the repo is a scrubbed copy of the profile's. A document that
the repo holds in a GENERALIZED form must not be overwritten by a copy of the
personal original, because the copy reintroduces exactly what the
generalization removed.

The clearest case is `SOUL.md`. The repo's version is a hand-neutralized
rewrite: it uses they/them and "the user", and it carries a fill-in section for
the target machine. The profile's version names the person and uses his
pronouns. Copying the profile's over the repo's puts the name back, so the sync
skips `SOUL.md` entirely and the repo maintains it by hand. Say so in the
script's header comment, so the next session does not "fix" the omission.

`KEY-FACTS.md` sits in between: mostly a scrubbed copy, but it also mixes
durable facts with one machine's inventory. Drop the inventory sections and
paragraphs by rule rather than by hand-editing the output, so a refresh does not
resurrect them.

## Decide what the distribution is for before you scrub

A distribution ships to a machine that is not the source machine, so the source
machine's inventory is not "personal data to scrub", it is "content that does
not belong". The two need different handling:

- **Content that does not belong** — a skill whose subject is one machine, a
  host's address, a gateway route bound to a chat id, a person's social
  handles. Remove it.
- **Content that would only mislead** — a fact that is true of the source
  machine and wrong elsewhere. Remove it too, but know that the target
  inherits a claim it cannot check.

When the user asks for a scope like "remove everything about the host", apply
it to the whole tree, not just the obvious file: the same address appears in a
deploy skill, in a firewall template and in a router-lookup recipe, and the
skill that merely MENTIONS the host is usually the one still shipping it.

Three decisions belong to the user and must not be made silently in either
direction: whether a host inventory ships at all, whether a gateway route with
a chat id ships, and whether a people list survives. Each is one rule in the
policy file, so any of them is reversible in a line.

## Migrating one change into the repo without a full sync

A narrow change — one config key, one skill section, one doc line — is the
common case, and the full sync is the wrong tool for it. The sync mirrors
EVERY capability directory, so a repo that has drifted pulls in hundreds of
unrelated files and buries the actual change in review noise. The sync also
gates on a host secret it scrubs for, which a narrow edit does not need and
should not make you fetch.

Migrate the change by hand instead:

1. **Change the profile first** — it is the source of truth. The repo copy
   follows from it, never the other way round.
2. **Edit the repo file with the same scrub shape the sync applies**: identity
   tokens to placeholders, home directory to `~`. The repo's `config.yaml` is a
   normal repo file, so edit it directly; the LIVE profile's `config.yaml` is
   protected from the write tools and goes through `hermes config set`.
3. **Diff the scrubbed profile file against the repo file and confirm the diff
   holds only your addition.** A straight profile-to-repo copy re-adds content
   the repo deliberately dropped: the repo copy of a doc is the GENERALIZED
   version, the profile copy is the PERSONAL one, and copying verbatim
   reintroduces what a generalization commit removed. This is why the repo
   direction is the reverse of the sync's.
4. **Verify the two copies of the changed section are identical after
   scrubbing**, and grep the repo tree for identity tokens. A section that reads
   the same in both places is the check that the scrub did not drift.

## De-identifying before the first push

A harness repo is built from a live profile, so it inherits that profile's personal
data by default. Treat the first push as the deadline for removing it, not a later
cleanup: a remote's history keeps every earlier commit.

- **Check the remote's visibility before the first push, and if it is public,
  de-identify BEFORE that push, not after.** An empty repo says nothing about
  whether it is public. Read `private` / `visibility` from
  `curl -s https://api.github.com/repos/<owner>/<repo>`, or
  `gh repo view <owner>/<repo> --json visibility` when `gh` is authenticated.
  This gate belongs before the push, because the window between the first push
  and the delete is the one thing a user cannot get back: once the data is
  public, "how long was it reachable" is a question with an answer the user
  needed BEFORE the push, not after. If the repo is public and the profile
  still carries personal data, scrub first and push second.
- **When `gh` is unauthenticated, ask for the token rather than hunting for
  one.** SSH authenticates git only; repo settings, visibility and deletion all
  need the API. If there is no token in the environment and `gh auth status`
  fails, hand over the exact setup path (device flow) or the UI path, and do
  not go looking through `.env` files for a credential the user did not offer.
- **Scan for identity, not just secrets.** Name, nicknames, email handles, the GitHub
  handle and the home directory path appear in prose, in skill bodies and in
  directory names. Grep the tracked tree for each token and count hits per file
  before starting, so the real scope is visible.
- **Scan for personal-data shapes too.** CV and cover-letter templates carry a home
  address, phone number and birthdate, which no name-shaped grep finds. Look for
  phone, postal-code, birthdate and street patterns in every document template, and
  check tracked `.bak` files, which hold stale copies of the same content.
- **`MEMORY.md` is one person's environment facts and does not ship.** Keep
  `KEY-FACTS.md` as the traveling subset and generalize `USER.md` into a
  hand-maintained file in the repo. Stop copying either memory file from the live
  profile in the sync script, or the next refresh puts the personal copy back.
- **Rename anything named after the person.** A skill directory or frontmatter name
  carrying a nickname has to move, with its tags and every cross-reference in other
  skills, or the handle stays in the tree.
- **A mechanical pass leaves ungrammatical prose.** Substituting a generic noun for a
  name mid-sentence produces artifacts: a doubled noun, a doubled possessive, a
  heading that no longer reads. After the bulk pass, rewrite the affected passages in
  the persona files by hand and grep for the artifacts.
- **Make the sync script refuse to reintroduce it.** Take the identity tokens as an
  env var alongside the secret, substitute placeholders by shape (a path becomes
  `~`, an email becomes an example address, a name becomes a generic noun) and exit
  non-zero when any token survives. A refresh must not be able to undo the scrub.
  Match the token shapes in the substitution, not just the token: a bare
  `$USER` would also hit an unrelated word, while `~` should become `~`
  and `someone@example.com` should become `you@example.com`. Run the final guard
  over the secret AND every identity token, or a token that survived only in one
  file passes unnoticed.
  Substitute name tokens on word boundaries, not as raw substrings: a plain
  `str.replace("the user", "the user")` rewrites `Bengali` into `the usergali`, and the
  result looks like an edited file rather than an obvious bug, so nobody catches
  it. Apply the longest token first, so `the user the user` is consumed before the bare
  `the user` rule, and give the two-token form its own placeholder: a git-identity
  example reads `Your Name <you@example.com>`, because `the user <you@example.com>`
  is not a usable `git config user.name`.
- **Scrubbing the tree does not clean history.** Say so and let the user choose
  between making the repo private, rewriting history, or recreating it. Each is
  destructive or outward-facing; do not pick one for them.
- **A rewritten history is only half the fix.** The branch and the local clone end
  up clean, but a force-push leaves the pre-rewrite commits addressable by SHA on
  the host, still serving their contents. Verify against the host, not the local
  repo, and report the residue as open. The procedure is in the `github` skill's
  `references/history-rewrite.md`.
- **Offer the purge options with their real cost.** Making the repo private stops
  the exposure but keeps the data in history; rewriting cleans the branch but not
  the host's objects; deleting and recreating removes the objects for good and
  costs the issue/PR history. Recommend one, then let the user pick — each is
  destructive or outward-facing.
- **Say plainly when personal data was reachable, and for how long.** A phone
  number or address that sat on a public remote is a fact the user needs in order
  to decide whether to change the number, not a footnote to a commit message.
- **When an identifier has to stay, fix the claim instead of the content.** A skill
  that deploys to a named host needs that host's address, so the address stays in
  the tree. That does not license the README to keep claiming the repo carries no
  personal data. Decide per identifier: scrub what can be scrubbed, keep what the
  content needs, and make the remaining claim true. A README that overstates its
  own hygiene is worse than one that says what it actually contains, because it
  stops the next session from checking. On a private remote a load-bearing host
  address is a defensible keep; on a public one it is not.
- **Report the personal data that IS in the tree as a standing item, not a
  footnote.** The scrub covers names, handles and paths. It does not cover the
  host inventory in `KEY-FACTS.md`, the gateway's chat ids, or the per-host
  addresses the deploy skills hardcode. List those explicitly when you report a
  sync, so the user decides whether they ship, rather than finding them later.

## The repo's own commit convention travels with it

A harness repo carries the user's commit convention in its SOUL.md and USER.md,
so an agent installing it commits the same way the owner does. Two parts:

- **Identity.** Commits go out under the git identity configured for the repo.
  Read it from the repo's config, never assume a default, and fix a drifted
  identity before committing.
- **Credit line.** Every commit message ends with a line noting that an AI
  assistant helped, naming neither the assistant nor the model. The repo's
  SOUL.md carries the wording, so it holds on a machine that never loaded the
  owner's own profile.

Put the convention in the repo's SOUL.md, not only in the owner's live profile:
the repo is what travels, and a clone on a second machine has no other copy of
the rule. The one-time cost is a rewrite of the repo's history to backfill the
line onto commits made before the rule existed — worth flagging to the user
rather than silently leaving old commits without it.

## Verifying an install

The strongest check is a throwaway install, because it exercises the manifest, the
allowlist and the exclusions at once:

```bash
hermes profile install <repo> --name <name>-smoke -y
find ~/.hermes/profiles/<name>-smoke/skills -name SKILL.md | wc -l
ls ~/.hermes/profiles/<name>-smoke/plugins
grep -rIl '<known host secret>' ~/.hermes/profiles/<name>-smoke   # expect nothing
hermes profile delete <name>-smoke -y
```

Then on the profile you keep:

```bash
hermes -p <name> doctor
hermes profile info <name>          # manifest version, requirements, source
hermes -p <name> cron list         # jobs present and paused
hermes -p <name> chat -q "which model are you?"   # identity and model actually loaded
```

The installer writes its own `source:` path into the installed profile's
`distribution.yaml`, so a post-install grep for identity tokens or home paths hits
that file. Check the repo's manifest instead of the installed copy when auditing for
leaks.

A fresh profile has no `.env` yet, so the chat probe stops at "no usable
credentials" and exits 0. That is the expected state after install, not a broken
distribution: check the installed tree and `.env.EXAMPLE` instead, and only read the
chat probe as a failure once the keys are in.

`hermes profile update <name>` re-pulls a distribution and preserves user data;
`config.yaml` is distribution-owned but preserved on update unless forced.
