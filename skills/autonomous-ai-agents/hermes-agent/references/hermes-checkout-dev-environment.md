# Working in the Hermes checkout on this host

Host-specific workflow for editing, testing, and verifying changes to the
Hermes source checkout at `~/.hermes/hermes-agent`. The general contributor
rules live in `references/contributor-guide.md`; this file covers the traps
that only bite on THIS host.

## Why this checkout is unusual

The checkout lives INSIDE the hermes home (`~/.hermes/hermes-agent`), so its
parent directory IS the real hermes home. Two guards notice that:

- `tests/home_io_guard.py` refuses file I/O against the real home. Running the
  test suite without an isolated home produces dozens of failures whose message
  is `TEST BUG: file I/O against the REAL hermes home`.
- `hermes_bootstrap` -> `pm.environments.activate_dependencies` reads
  `<checkout>/../manifest.json`. With the checkout inside the home, that path
  is the real home, and the read is refused or resolves to nothing — so
  `scripts/run_tests.sh` fails every test in the affected file at import.

Neither is a regression. Both look exactly like a broken change.

## Running tests here

Use an isolated env, fully:

```bash
cd ~/.hermes/hermes-agent
env -i PATH="$PWD/venv/bin:/usr/bin:/bin" HOME=/tmp/ht_home HERMES_HOME=/tmp/ht_home \
  TMPDIR=~/.hermes/cache/scratch/pytest_tmp \
  venv/bin/python -m pytest <file> -q \
  --basetemp=~/.hermes/cache/scratch/pytest_tmp/base
```

- `env -i` matters. A partially-set environment still resolves to the real
  home via `get_default_hermes_root()`.
- `HERMES_HOME` alone is not enough — it must be set BEFORE the interpreter
  starts, because `hermes_constants` memoizes the resolved root.
- The canonical `scripts/run_tests.sh` re-execs under `run-in-hermes-env`,
  which hits the manifest.json problem above. When it fails on PRISTINE code,
  it is the environment, not the change. Establish the baseline before
  concluding anything.

## Proving a change did not regress anything

**Baseline with a detached worktree, not a stash dance.**

```bash
git worktree add --detach <scratch>/hw-head HEAD
cd <scratch>/hw-head && <checkout>/venv/bin/python -m pytest <file> -q -k "<selection>"
cd <checkout> && git worktree remove --force <scratch>/hw-head
```

The worktree is the pristine tree with no risk to the working tree or the index,
so a baseline costs one command instead of stash, run, restore. Run the SAME
`-k` selection on both sides and compare the failing test IDs.

**Diff the failing-test SET, not the count.** Counts collide.

1. Record the failing test IDs on pristine HEAD (worktree above).
2. Apply the patch, run the same selection, record the IDs.
3. Compare the sets. Same set = no regression. Extra IDs = your change broke
   something.

**The strongest proof is a test that FAILS on pristine code and PASSES with
the patch.** Write it deliberately: check out the pre-patch file, watch your new
test fail, restore, watch it pass. That demonstrates the test actually
exercises the defect.

## `/tmp` is tmpfs (RAM), and it fills up

`/tmp` here is a 3.8G tmpfs. At 100% pytest dies with
`OSError: [Errno 28] No space left on device` and writes an EMPTY log — the
run looks like it hung when it actually crashed instantly. Check
`df -h /tmp` before any long test run.

Known fillers:

- `/tmp/pytest-of-$USER/` — per-run pytest temp dirs (1.6G in one run). Purge
  between runs.
- Stale `*.raw` audio artifacts (~75MB each) from audio tooling in the HOST
  `/tmp`. The gateway unit runs `PrivateTmp=no`, so they land on the shared
  tmpfs and are only visible through the gateway's mount namespace:
  `ls /proc/<gateway_pid>/root/tmp/`. The dashboard unit runs `PrivateTmp=yes`,
  which is why `du /tmp` understates usage while `df` shows the truth.

Point pytest's temp at real disk (`--basetemp` + `TMPDIR` above) instead of
/tmp.

**Never delete a browser `chrome-profile/` wholesale** — it holds login
cookies. Only `Default/Cache` and `Default/Code Cache` are safe to purge.

## Stale `HERMES_HOME` in a long-lived shell silently reverts every config check

A shell or kernel that exported `HERMES_HOME=/tmp/some_test_home` for isolation
keeps that value for its whole life. Every later probe then reads a DIFFERENT
home: config.yaml is missing, so the agent falls back to DEFAULT_CONFIG and
your change appears not to have applied at all.

- Print `get_default_hermes_root()` FIRST in any probe.
- Set `os.environ["HERMES_HOME"]="~/.hermes"` — `setdefault` will not
  override an already-set value.
- Confirm the real processes:
  `tr '\0' '\n' < /proc/<pid>/environ | grep HERMES_HOME` — gateway and
  dashboard must both show the real home.

## Toolchain notes

- The venv at `~/.hermes/hermes-agent/venv/bin/python` is the only interpreter
  with Hermes' deps importable. The `hermes` launcher uses a separate
  PM-managed Python 3.14 where some packages are not on the path.
- The pre-commit hook runs `ruff`, which is NOT in the venv by default:
  `venv/bin/python -m pip install ruff ruff-lint`. Without it the commit dies
  with `ruff: not found`.
- `pytest-xdist` is not in the venv either (`venv/bin/python -m pip install
  pytest-xdist`). The canonical runner deliberately avoids xdist for
  per-file isolation, so use it only for a throwaway full-suite sweep.
- Set the committer identity before committing; subagent shells drift to
  defaults:
  `git config user.name "the user the user" && git config user.email "you@example.com"`,
  then verify with `git log --pretty=format:'%an <%ae>'`.

## Recovering a local patch after `hermes update`

`hermes update` fast-forwards the checkout, so a local patch on a branch is
LOST — the branch survives, but its commits no longer apply to the new tree.

**Check what the update stashed before assuming it is your patch.** The
`hermes-update-autostash-*` entry holds the UNCOMMITTED working-tree changes
at update time, which are often unrelated to the patch you lost:

```bash
cd ~/.hermes/hermes-agent
git stash list
git stash show --stat stash@{0}     # what is actually in it
git cherry HEAD <branch>             # which branch commits HEAD is missing
```

If the stash's diff is ALREADY in HEAD (upstream landed it), drop it rather
than popping it — popping duplicates working code and conflicts. Tag it first
(`git tag stash-backup-<date> stash@{0}`) so it stays recoverable.

**Try a cherry-pick first, then fall back to the branch DELTA.** A cherry-pick
carries the original author and message and frequently applies clean even
across a release, because upstream usually leaves the patched lines alone:

```bash
git -c user.name="the user the user" -c user.email="you@example.com" cherry-pick <commit>
# resolve markers, then: git add <file> && git cherry-pick --continue --no-edit
```

The identity goes on the command line: a cherry-pick preserves the AUTHOR but
takes the COMMITTER from local config, and this host's shells drift to defaults.

Fall back to the delta when conflicts spread across most files:

```bash
BASE=$(git merge-base HEAD <branch>)
git diff $BASE <branch> -- <paths> > /tmp/patch.diff
git apply --3way /tmp/patch.diff
```

`--3way` resolves files upstream did not touch and leaves conflict markers
only where it did. Typical resolution is an import block where upstream added
one import and the patch added another: keep BOTH.

When upstream and the patch both touch one dispatch branch, resolve by ORDER:
check the patch's narrower condition first and let upstream's branch keep
everything it handled before. Picking a side drops one case silently.

**Scope the diff to the source of every TEST you include.** A pathspec with
`tests/` but without the matching source directory ships the test without the
fix, and the new test fails while every old test still passes.

**Force the existing branch to the new commit** (`git branch -f <branch> HEAD`)
so exactly one branch is the re-apply source. Minting `v2`, `v3`, `v4` leaves
several stale bases and no way to tell which is current.

**A patch branch carries more than one commit.** Cherry-picking a single commit
from it drops the rest, so after re-applying, re-check every behaviour the branch
claimed, not just the commit you took.

**Verify behaviour, not just the diff.** After re-applying, call the patched
function directly and assert on its output. Test runs in this checkout hit
the home-I/O guard above, so a failure there is usually the environment, not
the patch — establish the baseline on unpatched HEAD before concluding.

Worked example (the MiniMax M3.1 effort patch): `minimax-adaptive-thinking`
skill.

## Verifying a live gateway change

The gateway keeps a cached agent per session, keyed by
`GatewayRunner._agent_config_signature(...)`, which only includes the keys in
`GatewayRunner._CACHE_BUSTING_CONFIG_KEYS`. **A setting baked into the agent at
construction is invisible to that signature unless its key is listed there** —
editing it in a running gateway silently does nothing for every cached session.

- The gateway re-reads config.yaml from disk on every inbound message
  (`_load_gateway_config()` in `gateway/run_inbound.py`), so once the key is in
  the signature list the next turn rebuilds the agent. No restart needed.
- The list's own comment says where new entries go: "Add new baked-in settings
  here."
- Plugins hot-reload without a restart via the control socket
  (`reload-plugins` verb on `~/.hermes/gateway.sock`).
- `hermes update` stashes UNCOMMITTED working-tree changes, so those survive
  and can be reapplied. It does NOT preserve COMMITTED local patches: the
  fast-forward drops them. See "Recovering a local patch after `hermes update`"
  above.
