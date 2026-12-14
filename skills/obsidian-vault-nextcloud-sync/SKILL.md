---
name: obsidian-vault-nextcloud-sync
description: Sync the Obsidian vault to Nextcloud on this host.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [Obsidian, Nextcloud, rclone, systemd, inotify]
---

# Obsidian vault → Nextcloud sync

## What this is for

A setup that keeps `~/vault` (the Obsidian vault, source of truth) in sync with a Nextcloud WebDAV endpoint at `$USER/general/`, with no user interaction. Used for: editing the same notes from Obsidian on NixOS and from a Windows NC desktop client, with the server as the broker.

## Components (all live on this host)

- **rclone** — does the actual transfer. Config: `~/.config/rclone/rclone.conf`. Remote: `nextcloud-vault` (type=webdav, url=`http://localhost:8880/remote.php/dav/files/$USER/general/`, vendor=nextcloud). **Auth is an app password, not the login password** — NC intentionally rejects login passwords for WebDAV.
- **`~/.hermes/scripts/sync_vault_to_nextcloud.sh`** — thin wrapper: `rclone bisync` between `OBSIDIAN_VAULT_PATH` (default `~/vault`) and `nextcloud-vault:`, honors `--quiet` and `--dry-run`. Excludes `**/.git/**` — see the pitfall below. The bisync state lives in `~/.local/state/vault-bisync`.
- **`~/.hermes/scripts/vault_watch.py`** — inotify watcher. Recursive, 5s debounce, calls the sync script. Maintains its own wd→path map (inotify_simple 2.0 has no `add_watch(recursive=True)`). Requires `inotify_simple` (pip install --user --break-system-packages).
- **`~/.config/systemd/user/vault-sync.service`** — runs the watcher as a user service, `Restart=on-failure`, `After=docker.service` (so the NC container is up before we try to sync on boot). Linger must be enabled (`loginctl enable-linger $USER`).
- **`~/.config/systemd/user/vault-sync-reset.timer`** — 6-hour safety net that `systemctl reset-failed`s the watcher, in case `Restart=on-failure` gives up (5 in 10s default).
- **Log:** `~/.hermes/logs/vault-sync.log` (rotated by the app, not logrotate).

## How to verify

```bash
systemctl --user status vault-sync.service --no-pager
tail -5 ~/.hermes/logs/vault-sync.log
rclone lsf --config ~/.config/rclone/rclone.conf nextcloud-vault:/blackgem/ | head
```

**A filename on the remote proves the file arrived; it does not prove the
right bytes arrived.** To verify content, stream the remote file and diff it
against the local one:

```bash
rclone cat --config ~/.config/rclone/rclone.conf nextcloud-vault:/Kochen/README.md > /tmp/remote.md
diff "$OBSIDIAN_VAULT_PATH/Kochen/README.md" /tmp/remote.md && echo IDENTICAL
```

Do not use `rclone copy` into a local path for this check — with a remote
file as source and a non-existent local path as destination, rclone creates a
*directory* named after the destination and puts the file inside it, so the
diff then compares a file against a directory and silently reports a mismatch
(or, worse, a false pass on an empty comparison). `rclone cat` writes the
bytes to stdout and is unambiguous.

The watcher debounces ~5s, so a file written and immediately checked may not
have synced yet. Wait briefly, or re-check, before concluding a sync failed.

**The remote path includes the pack directory.** The remote is rooted at
`$USER/general/`, so a vault note at `<vault>/Kochen/Rezepte/Foo.md` lives at
`nextcloud-vault:Kochen/Rezepte/Foo.md` — dropping the pack prefix gives
`ERROR : directory not found`. When unsure of the remote layout, list the
root first: `rclone lsf --config ~/.config/rclone/rclone.conf nextcloud-vault:/`
returns the top-level folders (`Kochen/`, `blackgem/`, …).

## Triage: the user says a note is missing

Work the chain from the bottom up and stop at the first break. Each step has
one command, and each distinguishes two states the user cannot tell apart.

```bash
# 1. Does it exist on disk at all?
ls -la "$OBSIDIAN_VAULT_PATH/<path>/<note>.md"

# 2. Did it reach the remote?
rclone lsf --config ~/.config/rclone/rclone.conf nextcloud-vault:<path>/ | grep <note>

# 3. Are the remote bytes the right bytes?
rclone cat --config ~/.config/rclone/rclone.conf nextcloud-vault:<path>/<note>.md > /tmp/remote.md
diff "$OBSIDIAN_VAULT_PATH/<path>/<note>.md" /tmp/remote.md && echo IDENTICAL

# 4. Did the Obsidian client actually fetch it?
docker logs --since 3h nextcloud-docker-app-1 2>&1 | grep -i "<note>"
```

Step 4 reads the Nextcloud container's access log, which is where the real
answer lives. The Obsidian client identifies itself with a User-Agent
containing `obsidian/`, and its requests are `GET` (pull) and `PROPPATCH`
(metadata write). A `GET` with `200` means the client HAS the file. A
repeated `GET` with no `PUT` means the client has it but cannot write it —
that is the Win32-illegal-filename case below. A `PROPFIND` on the parent
folder means the client listed the folder but did not fetch the file.

**If every step passes and the client fetched the file, the file is not
missing — it is unlinked.** The note exists and is synced, and the user
still cannot find it because no index points to it. Go to the `obsidian`
skill and check the index chain (domain README tree → pack README table →
trip index). Do not re-sync or re-write the file; that does nothing.

This is the failure mode worth naming explicitly, because every mechanical
check passes and the user is still looking at an empty slot. "The sync is
broken" is the natural guess and it is wrong here.

## Pitfalls

- **A sub-directory git repo leaks its `.git` to the remote unless the exclusion matches that depth.** The `blackgem/` pack is its own git repo, so its `.git` sits at `<vault>/blackgem/.git` — one level under the sync root. `--exclude "/.git/**"` is anchored at the root and does **not** match it; `--exclude "**/.git/**"` does. A dry run is the only honest check, and it must count `.git` mentions in stdout *and* stderr (rclone's NOTICE lines go to stderr): `rclone sync --dry-run 2>&1 | grep -c '\.git'`. If the count is non-zero the exclusion is wrong. Note `rclone lsjson` is not recursive unless you pass `-R`, so it under-reports the leak.
- **The login password ≠ the WebDAV password.** Compose `NEXTCLOUD_ADMIN_PASSWORD=...` only seeds the initial admin login. The `pass = ...` line in `rclone.conf` is an *app password* (`Settings → Security → App passwords` in the NC UI, or via `occ user:setting <u> app passwords <token>`). If auth fails with HTTP 401 / "Login failed", don't guess — the rclone.conf is the source of truth.
- **`inotify_simple` 2.0 has no recursive `add_watch`.** Older examples in the wild show `rec=True`; that signature was removed. Walk the tree yourself and add a watch per directory; on `CREATE|ISDIR` events, watch the new dir too. Maintain a `wd → path` dict because `Event` only has `wd, mask, cookie, name` — no `path` attribute.
- **`StandardOutput=append:` in user services** writes to the file directly, not via journald. That's what you want here (the watcher is long-lived; journald would balloon). Don't use `journal` for this service.
- **Linger is required** for the user service to start at boot. `loginctl enable-linger $USER` is idempotent and persists.
- **The Windows NC desktop client does bidirectional sync — and so must this side, or deletions never come back down.** `rclone sync VAULT nextcloud-vault:` is ONE WAY: it pushes local to remote and never reads what the remote has. Two consequences, both observed on this host:
  1. A file deleted on the Nextcloud side (the user's Obsidian on Windows) comes BACK. The local copy survives, the next push re-uploads it, and Windows sees it again. This is why deleted notes kept reappearing.
  2. A file edited on the Nextcloud side is CLOBBERED. The remote copy is newer, but the push does not compare — it overwrites with the stale local copy.

  The fix is `rclone bisync`, which keeps the listing of both sides from the last run, so it knows what changed where. Deletions travel both ways, edits travel both ways, and a file changed on both sides becomes a conflict copy instead of one side winning silently.

  ```bash
  rclone bisync "$VAULT" "nextcloud-vault:" --workdir "$STATE_DIR" --exclude "**/.git/**" --resilient
  ```

  `--workdir` holds the prior listings (it is the state, not a flag rclone names `--state-file`). The FIRST run needs `--resync` to record the baseline: it copies nothing, it just writes both listings. **A `--resync` against the wrong path silently copies the wrong tree** — point it at the whole vault, never at a subdirectory.

  There is no write loop: bisync only transfers what CHANGED, so once both sides agree, consecutive runs transfer nothing. The Windows client syncs with the server, this side syncs with the server, and the server is the broker.
- **`-recursive` flag in inotify_simple <2.0** was `rec=True`. The 2.0 API has no flag at all — recursive watching is the caller's responsibility. Both surfaces exist in the wild; check the version.
- **Hidden dirs** (`.obsidian`, `.trash`, etc.) are watched by default. `add_watch` on a hidden dir works fine. If you want to skip them, filter in `watch_dir` by checking for leading dots. Currently we don't — the Obsidian config is meant to be in sync.
- **Editor and tool temp files can land in the vault.** File-editing tools write hidden temp siblings (e.g. `.hermes-tmp.*`) next to the target, and the watcher picks them up as create events — so a partially-written temp file can reach the remote mid-edit. After editing inside the vault, check for leftovers with `find "$OBSIDIAN_VAULT_PATH" -name '.hermes-tmp*'` and remove any that survived; the watcher will otherwise propagate them.
- **Filenames illegal on Windows break the Windows client silently.** The vault is synced to a Windows Nextcloud/Obsidian client, and Win32 forbids `: * ? " < > |` in filenames, plus trailing space/dot and the reserved device names (CON, PRN, AUX, NUL, COM1-9, LPT1-9). rclone syncs such a name to WebDAV without complaint, so the file lands on the server and is downloadable — but the Windows client can never create it locally. Symptom: the file is missing in Obsidian on Windows and the sync error mentions a temp file, while `rclone lsf` shows it present on the remote. This bit `Woche 04 - Gruppen: Verknuepfung und Definition.md` (the only colon in the whole vault).
  - Diagnose via the Nextcloud access log: the Windows client (User-Agent contains `obsidian/`) issues repeated `GET` for the file and never a `PUT`, while other files sync fine. Read it with `docker logs --since 3h nextcloud-docker-app-1 2>&1 | grep -i "<name>"`.
  - Fix: rename locally without the illegal character (commas instead of colons read best: `Woche 04 - Gruppen, Verknuepfung und Definition.md`), update every `[[wikilink]]` that pointed at the old name, and let the watcher push the rename. The old remote file disappears because the rename propagates in both directions.
  - **Keep the colon out of filenames but allow it in the H1 title and prose.** Only the filename matters for Win32.
  - `~/.hermes/scripts/check_vault_windows_compat.sh` scans for illegal characters, reserved names and case-insensitive collisions. It runs as a gate inside `sync_vault_to_nextcloud.sh` (warns, does not block the sync). Run it directly to audit the vault.
