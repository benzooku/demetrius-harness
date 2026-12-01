---
name: host-cleanup
description: Safely reclaim disk and remove stale files from a host.
version: 0.1.0
author: the user (your-handle), Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [cleanup, disk, hygiene, storage, artifacts, linux]
    related_skills: [host-security-audit, docker-management]
---

# Host cleanup

Reclaim disk and remove stale artifacts from a running host without breaking
anything that still depends on them. Covers the home path, caches, build
outputs, old archives, and the leftovers of decommissioned tools.

This skill is about **disk hygiene on a live machine**. It is not a security
review (see `host-security-audit`) and not container pruning (see
`docker-management`).

## When to Use

- "Clean up the server", "my home dir is a mess", "free up disk space"
- "There's random python scripts and other stuff flying around"
- Pruning caches, old archives, build artifacts, or a decommissioned tool's data
- Reorganizing a directory of scratch scripts into something navigable

Don't use for: security posture assessment, container/volume pruning, or
routine application-level refactoring.

## Standing rules

1. **Never delete before you know every consumer.** Enumerate consumers
   first (see `references/liveness-audit.md`). A path with zero grep hits is
   not proof of being unused — the consumer may hold the path in a systemd
   unit, a running process's working directory, or an MCP server's resolved
   binary path.
2. **Age is not evidence of redundancy.** A five-year-old tarball can hold
   the only copy of something. Prove it with a set difference against the
   live tree and every other archive before deleting it.
3. **Preserve unique data by compressing it, not by deleting it.** Extract
   the unique members, archive them, verify the archive lists and
   round-trips, then drop the original.
4. **A unit pointing at a missing directory is broken, not load-bearing.**
   Its data directory is safe to clean. Disabling the unit itself is a
   separate decision needing root and the user's call.
5. **Verify rewrites semantically, not syntactically.** `py_compile` and
   `ast.parse` both pass on code whose names are unbound. See
   `references/bulk-source-rewrite.md`.
6. **Make the ambiguous calls yourself and report them.** Don't stall on
   questions the user didn't ask. Reserve a question for a choice that
   changes the outcome materially (data they may still want).

## Procedure

### 1. Inventory before touching anything

```bash
df -h /                                   # free space before
du -sh ~/* ~/.[!.]* 2>/dev/null | sort -h  # where the bytes are
du -sh ~/.[!.]* 2>/dev/null | sort -h | tail -20
```

Record the `df` line. You will be asked how much was freed, and "it feels
smaller" is not an answer.

### 2. Build the consumer map

For each candidate path, find every live consumer before you classify it.
`references/liveness-audit.md` has the enumeration commands: systemd (system
and user scope), cron, running processes, configs, MCP servers, package
caches with version-pinned consumers.

Completion criterion: every candidate has a named consumer or an explicit
"no consumer found" with the checks that established it.

### 3. Classify each candidate

| Class | Meaning | Action |
|---|---|---|
| **Live** | A running service, timer, cron job, or MCP server depends on it | Leave it |
| **Regenerable** | Rebuildable or re-downloadable (pip/npm/uv caches, browser binaries, build outputs, re-fetchable scrape dumps) | Delete |
| **Unique** | The only copy of something | Compress-archive, then delete the original |
| **Migrated** | The successor system already holds the data (verified, not assumed) | Delete the predecessor's copy |
| **Dead** | Its service is broken and points at a missing path | Delete the data; flag the unit separately |

For "migrated", verify by set difference, not by assumption. Compare the
source against the live tree AND every other archive:

```bash
tar tvf archive.tar | awk '{print $NF}' | sort > /tmp/archive.txt
(cd live_dir && find . -type f | sed 's|^\./||' | sort) > /tmp/live.txt
comm -23 /tmp/archive.txt /tmp/live.txt   # in archive, not live = unique
```

Completion criterion: every candidate is classified with a reason, and every
"unique" claim has a set-difference number behind it.

### 4. Execute in risk order

1. Delete regenerable caches first. Cheapest win, zero risk.
2. Compress-archive unique data. Verify the archive before dropping the
   source: list it, then extract one member and read it.
3. Relocate and rewrite trees that stay. See
   `references/bulk-source-rewrite.md`.
4. Only then remove what is now empty.

Never batch steps 1 and 4 into one `rm -rf` over a mixed directory.

### 5. Verify

- Every service that was running before is running now:
  `systemctl is-active <svc>` for system scope, and for user scope
  `systemctl --user is-active <svc>` **after exporting the bus variables**
  (see the reference) or the check silently reports "inactive".
- Every running process still has its binary and working directory.
- Any pipeline whose inputs or outputs you moved still runs and still writes
  to the new location.
- `df -h /` shows the expected delta.

Completion criterion: no consumer that was live before the cleanup is broken
now, and the moved pipeline produces its output.

### 6. Report

State plainly:

- what was deleted, what was archived, and where the archive lives
- what was deliberately kept and the one-line reason
- any breakage you caused and fixed during the work — do not bury it
- anything pre-existing that you found broken and did not touch, with the
  exact command that would fix it

## Pitfalls

- **`systemctl --user` needs the user bus exported.** Without
  `XDG_RUNTIME_DIR` and `DBUS_SESSION_BUS_ADDRESS` it fails to connect and
  reports no user units — a false negative that reads as "nothing is
  running here" while your active services are invisible. Export them
  first. Same for `systemctl --user list-timers`.
- **A cache directory can have several live consumers pinning different
  versions.** Three Playwright chromium revisions coexisted, each wanted by
  a different package (the Python `playwright` install, a project's
  `playwright-core`, and a bundled browser tool). "Oldest revision" was not
  "unused revision". Resolve the version each consumer pins before removing
  any.
- **A configured MCP server is not the same as a running one.** Two `npx`
  cache directories held running MCP servers; most of the others were
  configured nowhere. Check `ps` for the resolved binary path, not only
  the config file.
- **Uncompressed `.tar` is not `.tar.gz`.** `tar tzf` on a plain tarball
  fails with "not in gzip format", and the size column of `tar tvf` does not
  land in field 3 for it — an `awk '{s+=$3}'` over the listing yields 0 and
  looks like "nothing in there". Use `tar tvf` and read the size column
  from the listing format you actually get.
- **Deleting a browser profile that a live instance is using corrupts
  it.** Check `ps` for the profile path before removing a profile
  directory.
- **A dot-directory that looks empty may not be.** `~/.dreams`,
  `~/.cache/pip/http-v2`, and friends hold dotfiles and nested data.
  Count with `find <dir> -type f | wc -l`, not `ls`.
- **Referenced-file cleanup needs the reference set, not a glob.** A cron
  output directory held 1,398 paths referenced from state files. Build the
  reference set from the referencing files, delete only the unreferenced,
  then verify that zero referenced paths are missing.

## Verification

Re-read the target directory rather than trusting the deletion. For each
thing you claim is gone, confirm it is gone; for each thing you claim still
works, run it.

- `find <path> -type f | wc -l` → 0 where you claimed empty
- `systemctl is-active` / `systemctl --user is-active` for every service
  that was live before
- Re-run the moved pipeline and read its actual output file
- `df -h /` before vs. after

## Supporting files

- `references/liveness-audit.md` — enumerate every consumer of a path on a
  Linux host: systemd (both scopes), cron, processes, MCP servers, version-
  pinned caches. Read before your first deletion.
- `references/bulk-source-rewrite.md` — relocate a tree of scripts and fix
  hardcoded paths without breaking them. Includes the AST semantic checker.
- `scripts/check_unbound_names.py` — deterministic static checker for
  unbound names, dangling tuple expressions (the signature of a lost
  `import` prefix), and leftover absolute paths. Run it after any bulk
  source edit.
