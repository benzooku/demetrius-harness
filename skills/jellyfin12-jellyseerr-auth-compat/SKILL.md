---
name: jellyfin12-jellyseerr-auth-compat
description: Fix Jellyfin 12 breaking Jellyseerr/Overseerr login.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [jellyfin, jellyseerr, overseerr, docker, auth, migration, homepage]
    category: devops
    requires_toolsets: [terminal]
---

# Jellyfin 12 breaks Jellyseerr login — diagnosis and fix

## When to Use

- Jellyseerr / Overseerr shows "Something went wrong while trying to sign in."
- Jellyfin logs `ArgumentNullException (Parameter 'request.App')` or `Error processing request. URL POST /Users/AuthenticateByName`
- Jellyseerr logs `Failed to authenticate with headers {"error":"Bad Request"}` on every login attempt
- Jellyseerr's `Jellyfin Sync` job fails with 400/401
- Homepage's Jellyfin widget logs `HTTP Error 404 calling .../emby/Sessions`
- Any Jellyfin 12 upgrade where third-party clients stop authenticating

## Symptom

Jellyseerr login page shows **"Something went wrong while trying to sign in."**
(the frontend maps an unhandled API error to `components.Login.loginerror`).
Behind it, the Jellyfin container log shows:

```
System.ArgumentNullException: Value cannot be null. (Parameter 'request.App')
   at Emby.Server.Implementations.Session.SessionManager.AuthenticateNewSessionInternal(AuthenticationRequest request, Boolean enforcePassword)
   at Jellyfin.Api.Controllers.UserController.AuthenticateUserByName(AuthenticateUserByName request)
```

Jellyseerr logs `Failed to authenticate with headers {"error":"Bad Request"}` for every attempt,
and `Jellyfin Sync` fails with `Request failed with status code 401` / `400`.

## Root cause (two independent Jellyfin 12 changes)

**1. `EnableLegacyAuthorization` defaults to `false` since Jellyfin 12.0.**
Jellyfin 12 reads client identity (`Client`/`Device`/`DeviceId`/`Version`/`App`) and API tokens
**only from the standard `Authorization: MediaBrowser ...` header**. The legacy
`X-Emby-Authorization` header and the `?api_key=` query param are ignored.
Jellyseerr 2.7.3 (and Overseerr 3.5.0) send `X-Emby-Authorization` → `request.App` stays null → 400.

**2. `App` is required in the auth header.**
With the legacy header, even `X-Emby-Authorization: MediaBrowser Client="X", Device="X", DeviceId="Y", Version="Z", App="X"` still 400s.
Jellyfin 12 wants all of `Client`, `Device`, `DeviceId`, `Version` **and** the header must be `Authorization:` (not `X-Emby-Authorization:`).

### Header matrix (measured against Jellyfin 12.1.0)

| Header | Result |
|---|---|
| `Authorization: MediaBrowser Client=, Device=, DeviceId=, Version=` | **401** (works — wrong password) |
| `Authorization:` + `App=` added | 401 (works) |
| `Authorization:` missing Client **or** Device **or** DeviceId **or** Version | 400 |
| `X-Emby-Authorization:` with all 4 fields (no `App`) | 400 |
| `X-Emby-Authorization:` with all 4 fields + `App=` | 400 |
| no auth header at all | 400 |

`Authorization: MediaBrowser Token="<apikey>"` (no client fields) is enough for API-key calls → 200.

## Fix applied (server-side, no Jellyseerr downgrade)

`~/docker/jelly/jellyfin/system.xml`:

```xml
<EnableLegacyAuthorization>true</EnableLegacyAuthorization>
```

Then restart Jellyfin. This re-enables the legacy header parsing, so the unmodified
Jellyseerr 2.7.3 works again — `AuthenticateByName` goes 400 → 401 (wrong password) and the
API-key path goes 401 → 200.

**Verify it survives a restart** — Jellyfin rewrites `system.xml` on shutdown, so confirm the flag
is still `true` after `docker restart jellyfin` and re-test the header (expect 401, not 400).

Backup before editing: `cp -a system.xml system.xml.bak-$(date +%Y%m%d-%H%M%S)`.

## Homepage widget (same Jellyfin 12 breakage)

Homepage's Jellyfin widget hardcodes the removed `/emby/` route prefix → `HTTP Error 404 calling .../emby/Sessions`.
Homepage >= 1.13 supports a v2 widget mode. In `~/docker/tools/homepage/config/services.yaml`:

```yaml
    - Jellyfin:
        widget:
          type: jellyfin
          url: http://192.168.178.78:8096
          key: <jellyfin api key>
          version: 2        # targets modern /Sessions + /Items/Counts
          enableBlocks: true
          enableNowPlaying: true
```

`version: 2` must be under `widget:` (not at service level) and parses to the number `2`.
Homepage's proxy handler already sends the modern `Authorization: MediaBrowser Token=...` header.
Check it took effect via `GET /api/services` → the Jellyfin `widgets[]` entry shows `"version": 2`.

## Gotchas learned

- `docker exec <c> sh -c 'grep ...'` may time out on large trees — pull the file out with
  `docker cp` and grep locally instead.
- Jellyseerr's Jellyfin-SSO endpoint is `POST /api/v1/auth/jellyfin` with body
  `{username, password, email}` — **not** `{email, password}`. The local-login endpoint is
  `POST /api/v1/auth/local` with `{email, password}`. A wrong field name returns 400 with a
  Joi validation error, which looks like an auth failure but isn't.
- A wrong password on the SSO endpoint must return **401 `INVALID_CREDENTIALS`**. Any 400/500 means
  the Jellyfin↔Jellyseerr handshake is still broken.
- There is no `POST /api/v1/job/<id>/run` endpoint in Jellyseerr 2.7.3. To force a sync, wait for
  the cron tick (`GET /api/v1/settings/jobs` lists job ids) or restart the container.
- After restarting Jellyfin, the first Jellyseerr sync may fail with
  `getaddrinfo ENOTFOUND jellyfin` (Docker DNS not ready yet) — transient, resolves on the next tick.

## Hard rule

**Never run `DELETE /Users/{id}` against a shared Jellyfin to clean up a test account.**
`POST /Users/New` creates a user; there is no safe "delete only my test user" guarantee if you
iterate. Prefer creating the test user, then delete it by the **exact id you just captured**,
and verify the user count before and after. If a mass deletion does happen, the pre-delete
SQLite state can be recovered from the main DB file (the WAL holds the newer rows):
stop Jellyfin, `PRAGMA wal_checkpoint(TRUNCATE)`, then re-insert the `Users` rows (and the
`Permissions` / `UserData` / `Preferences` / `Devices` rows keyed by `UserId`) from the snapshot —
this restores the original UUIDs **and** the PBKDF2 password hashes, so existing passwords keep working.
