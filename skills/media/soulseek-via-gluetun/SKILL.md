---
name: soulseek-via-gluetun
description: Run slskd behind a gluetun VPN. Wiring, API, gotchas.
---

# Soulseek (slskd) behind gluetun

Verified empirically on 2026-11-15 against `slskd/slskd:latest` (0.26.2.0) sharing
`~/docker/jelly/gluetun`'s netns. Full P2P file download completed through the VPN.

## Verdict

**Optional.** The VPN path works, but on this host slskd deliberately runs on the
normal docker network instead (the user chose to keep Soulseek traffic on the
home IP). Use this skill only when you are asked to move slskd behind the tunnel.

Technically, inbound port forwarding is NOT required for downloading. Verified end to end:
login to `vps.slsknet.org:2271` -> search returned real peers -> enqueued a 337337-byte
file -> download completed, byte-exact and a valid JPEG, with slskd's Soulseek listen
port **not** reachable from outside.

Reason (Soulseek protocol): for a *download* the initiator (you) connects out to the
peer. Only *uploads* and inbound peer-initiated connections need an open listen port.
See https://www.cenotaph.prose.sh/slskd - "at least one of the two peers connecting
needs to have a port open. If you don't have a port forwarded, then you will only be
able to connect to users that do."

## Two ways to wire it

### A. slskd native gluetun integration (preferred)
slskd talks to gluetun's control server to fetch the forwarded port. Needs:
- gluetun: `GLUETUN_HTTP_CONTROL_SERVER_ENABLE=on`, and
  `HTTP_CONTROL_SERVER_AUTH_DEFAULT_ROLE='{"auth":"apikey","apikey":"KEY"}'`
- gluetun: `VPN_PORT_FORWARDING=on` (provider must support it)
- slskd: `SLSKD_VPN=true`, `SLSKD_VPN_PORT_FORWARDING=true`,
  `SLSKD_VPN_GLUETUN_URL=http://localhost:8000`, `SLSKD_VPN_GLUETUN_API_KEY=KEY`
- slskd: `network_mode: service:gluetun` (shares the netns, so localhost:8000 works)

Docs: https://raw.githubusercontent.com/slskd/slskd/master/docs/vpn.md

### B. Plain shared netns (what was tested)
`network_mode: service:gluetun` + `SLSKD_VPN_PORT_FORWARDING=false`. Works for
downloads. Port `5030` must be published on **gluetun** (not slskd) since slskd
shares its netns and cannot publish its own.

## API facts (slskd 0.26.x)

Base `http://<host>:5030/api/v0`, header `X-API-Key: <key>`.

| Call | Notes |
|---|---|
| `GET /server` | `{"state":"Connected, LoggedIn",...}` |
| `POST /searches` | body `{"id":"<GUID>","searchText":"..."}`. **id MUST be a UUID** - a non-GUID id returns a `System.Nullable[Guid]` conversion error. |
| `GET /searches/{id}/responses` | array of peer responses, each with `token`, `username`, `files[]` |
| `POST /transfers/downloads/{username}` | body `[{"filename":"...","size":N}]` -> 201 `{"enqueued":[...],"failed":[...]}` |
| `GET /transfers/downloads/{username}` | list with `state`, `bytesTransferred` |
| `DELETE /transfers/downloads/{username}/{id}` | cancel |

There is no `POST /transfers/downloads` (405) and no swagger endpoint. Source of truth:
`src/slskd/Transfers/API/Controllers/TransfersController.cs` in the slskd repo.

## Gotchas that cost real time

- **API key CIDR**: `web.authentication.api_keys.<name>.cidr` defaults to `172.16.0.0/12`.
  A request from `127.0.0.1` (i.e. `docker exec` + `wget localhost:5030`) gets **401**
  even with the right key. Widen the cidr to `0.0.0.0/0,::/0` for local probing, or
  call the API from a container on the bridge network.
- **`/app` is shadowed**: the slskd image mounts a **tmpfs over `/app`**. A bind mount of
  a config dir at `/app` is invisible - the container silently uses the image default
  config. `mount | grep ' /app '` shows `tmpfs on /app`. This looks exactly like
  "my config isn't being read" and cost several iterations.
  Also: `/app` must be owned by the container uid (1000:1000) or the entrypoint exits
  with "not readable and/or writable by the current user".
- **Bind-mount source must be on the host filesystem, not `/tmp`.** `/tmp` is a tmpfs on
  this host and the daemon resolves the source path differently - the container sees an
  empty dir. Put probe configs under `~/docker/...`.
- **Port collisions in a shared netns**: everything sharing gluetun's netns competes
  for the same ports. The live slskd already owns 5030/50300 and 5031 (HTTPS). Override
  `SLSKD_HTTP_PORT`/`SLSKD_HTTPS_PORT`/`SLSKD_SLSK_LISTEN_PORT` for the probe.
  `SLSKD_HTTPS_PORT` has no config-file key - env var only.
- **Config validation is strict and fails loudly**: non-existent `directories.downloads`
  or `shares.directories` paths abort startup. Point them at paths that exist.
- `wget` exists in the slskd image; `curl` and `file` do not.

## gluetun port forwarding on this host (Mullvad, not AirVPN)

Earlier note claiming the server list was doctored with AirVPN servers was **wrong**.
The `ch-zrh-wg-001..004` entries in `gluetun/servers/mullvad.json` are genuine
Mullvad relays (provider `31173`, `owned=true`), verified against
`https://api.mullvad.net/www/relays/all/` - all 528 comparable `wg.pubkey` values
matched the live catalog. Do not "repair" that file by overwriting it with a backup.

- `VPN_SERVICE_PROVIDER=mullvad`, `FIREWALL_VPN_INPUT_PORTS=51820`.
- 51820 is the Mullvad forwarded port on the owned `ch-zrh-wg-*` relays, and the
  firewall already opens it. Whether peers can reach it is a Mullvad-side question.
- The unused `gluetun/servers/airvpn.json` provider list was the only genuine
  AirVPN leftover and has been deleted. gluetun manages that directory, so it may
  reappear on a provider change; that is harmless while the provider is mullvad.
