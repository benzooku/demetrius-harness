# Deployment quirks per service

API surfaces, config precedence and validation traps, for the services in
this stack. Verify against current upstream docs before deploying: endpoint
shapes and plugin names change between releases.

## Generic *arr API rules

These apply to Navidrome, Lidarr, Prowlarr, Radarr and Sonarr.

- **Creating an indexer or download client via API: copy the whole schema
  object.** Fetch `<kind>/schema`, find the entry by `implementation`, copy
  it, set `fields` to a LIST of the schema's own field objects with `value`
  replaced, then POST to `<kind>`. Do not hand-build `fields` as a dict of
  name to value: the API expects the field objects to carry their types,
  labels and ordering.
- **Keep the schema's own `configContract` and `protocol`.** Overriding them
  with a plausible-looking name produces a cast error naming both types,
  e.g. `Unable to cast object of type 'X' to type 'Y'`.
- **Pass `appProfileId` from the server's app profile list.** A zero or
  missing value fails validation with a generic "must be greater than 0".
- **Field keys are `name` and `value`.** Each field object carries its own
  type, label and ordering, so copy them rather than building a bare
  mapping.

## Navidrome

- **Plugin config cannot be set through the REST API in a convenient
  shape.** `PUT /api/plugin/<id>` expects `config` to be a JSON *string*,
  not an object, and rejects an object with a decoding error. Use the CLI
  inside the container instead:

  ```bash
  docker cp config.json navidrome:/tmp/plug.json
  docker exec navidrome /app/navidrome plugin edit <plugin-id> \
    --config-file /tmp/plug.json --users <user> --libraries <ids> --write-access
  docker exec navidrome /app/navidrome plugin enable <plugin-id>
  docker exec navidrome /app/navidrome plugin list
  ```

  `plugin edit` persists the config into the server database, so the JSON
  file is a build artifact, not the live configuration.
- **`createAdmin` can leave the username empty.** `POST /auth/createAdmin`
  returns 200 with a user whose `userName` is blank even when one was
  supplied. Verify after creating the admin, and if the name is empty patch
  it directly in the server database (`user.user_name`), then log in with
  the intended name.
- **Endpoints:** `GET /api/plugin` lists plugins, `GET /api/plugin/<id>`
  returns one, `GET /api/plugins` (plural) is 404. `GET /api/whoami` is
  404; use `GET /api/user`.
- **Config file wins over environment variables** for options it defines,
  and the loader checks `navidrome.toml` in the config directory
  automatically. Prefer a mounted `navidrome.toml` for anything with a
  nested key (agents, plugins, Last.fm credentials) and environment
  variables for simple scalars.
- **The built-in Last.fm agent needs a server-side key and secret, even
  though each user links their own account in the browser.** Without both,
  `lastFMConstructor` returns nil, the agent is skipped entirely, and the
  UI toggle is `disabled={!apiKey ...}` showing "Last.fm is not configured".
  The browser callback needs `api_key` and the token exchange is signed
  with `api_sig` derived from the secret. The key is one per server, not
  per user. ListenBrainz is the genuinely keyless path: a per-user raw
  token via `PUT /api/listenbrainz/link`, validated against ListenBrainz
  directly, no global credential. Do not promise a keyless Last.fm link.
- **Auth:** `POST /auth/login` with `username` and `password` returns a
  bearer token; send it as `X-ND-Authorization: Bearer <token>`.

### ListenBrainz playlist plugin

- The plugin's user config distinguishes two lists. `sources` holds the
  generated feeds and each entry needs `sourcePatch` (values include
  `daily-jams`, `weekly-jams`, `weekly-exploration`) plus `playlistName`.
  `playlists` holds extra playlists referenced by ID and each entry needs
  `lbzId` and `name`. Putting feed entries in `playlists` fails schema
  validation with a message naming the missing `lbzId`/`name`.
- `lbzUsername` is required per user; `lbzToken` is optional but improves
  rate limits.

## AudioMuse-AI

Separate stack (web app, worker, PostgreSQL). No Redis in the current
compose file, despite what some docs say.

- **Configuration precedence: the `app_config` table in PostgreSQL wins
  over environment variables.** Setting `LYRICS_ASR_ENABLE` or
  `MUSIC_LIBRARIES` in the compose file has no effect once the app has
  written its defaults to the database. Update the table directly:

  ```sql
  UPDATE app_config SET value='False' WHERE key='LYRICS_ASR_ENABLE';
  ```

  Restart the flask and worker containers after changing it.
- **The bundled Whisper-small ASR lyrics fallback will OOM a
  memory-capped worker.** Transcribing audio needs roughly 3 GB RSS, and
  the kernel kills the job with SIGKILL inside the container's memory
  limit. The worker log names it as an out-of-memory kill. Fix it by
  supplying lyrics from a lyrics API and turning the ASR fallback off:

  ```sql
  UPDATE app_config SET value='https://lrclib.net/api/get?artist_name={artist}&track_name={title}'
    WHERE key='LYRICS_API_1_URL_TEMPLATE';
  UPDATE app_config SET value='False' WHERE key='LYRICS_ASR_ENABLE';
  ```

  LRCLIB's `/api/get` returns both `plainLyrics` and `syncedLyrics` and
  needs no API key. With this in place the analysis worker is stable.
- **`MUSIC_LIBRARIES` is a comma-separated string of music folder NAMES,
  not JSON and not IDs.** It is parsed by splitting on commas and
  lowercasing each name, so `["Music Library"]` fails to match because the
  brackets are part of the name. The name must also be updated in the
  `music_servers.music_libraries` column, not just in `app_config`.
- **The analysis endpoints need an authenticated admin.** Until an admin
  user exists the API answers `Setup required`. Seeding `AUDIOMUSE_USER`
  and `AUDIOMUSE_PASSWORD` in the environment creates one on boot. Then
  `POST /auth` with `user` and `password` returns a session cookie, which
  the analysis endpoints require.
- **Analysis is triggered by `POST /api/analysis/start`** with
  `num_recent_albums` and `top_n_moods`. One running analysis blocks
  another; cancel the first with `POST /api/cancel_all/main_analysis`.
- **Measured footprint** on a 4-core / 7.5 GB host: idle roughly 600 MB
  across the three containers; the worker peaks around 1.3 GB while
  analysing, at roughly two minutes per album on two cores. The container
  image is close to 7 GB on disk. Give the worker a 2 GB limit and the
  flask app 1 GB, and set `cpus` limits so an analysis pass cannot starve
  the other services on the host.
- The only outbound call in the pipeline is the lyrics API. Point it at a
  public lyrics service and nothing about the user's listening leaves the
  host.

## Lidarr

- **Plugins require the nightly build.** Stable releases have no plugin
  API at all. Switching an existing install to nightly performs a
  **one-way database migration**: take a copy of the app database first,
  and know that going back to a stable release means restoring that copy,
  not just changing the image tag. Verify the library survived by
  comparing artist and album counts before and after.
- **Plugin install is a command, not a REST endpoint.** The path
  `system/plugins/install` returns 404. POST the command instead:

  ```bash
  curl -X POST http://localhost:8686/api/v1/command \
    -H "X-Api-Key: $KEY" -H "Content-Type: application/json" \
    -d '{"name":"InstallPlugin","githubUrl":"https://github.com/OWNER/REPO"}'
  ```

  The plugin appears in `GET /api/v1/system/plugins` only after a restart.
- **A plugin can add whole protocols.** A music-source plugin adds its own
  indexer and download-client implementations plus new entries in the
  delay profile, so the delay profile's allowed protocol list is a good
  check that the plugin loaded correctly.

## Prowlarr

- **The indexer definition list is `GET /api/v1/indexer/schema`**, not
  `/api/v1/indexerdefinition` (404 on current releases). The response is
  large (hundreds of definitions) and each entry carries the full default
  configuration, so use it as the payload source when adding an indexer.
- Definitions differ by protocol. Public torrent definitions need no
  credentials; most usenet definitions need an API key from a paid
  provider account.
- Adding an indexer to Prowlarr propagates to the linked apps on the next
  full sync, so there is no need to create it a second time in each app.

## Homepage dashboard (gethomepage)

- **Group order comes from the `layout` key order in `settings.yaml`, not from
  `services.yaml`.** A group that is missing from `layout` is appended at the
  end. `api-response.js` sorts by `Object.keys(initialSettings.layout)` and
  pushes everything else into an unsorted list.
- **Homepage has native `navidrome` and `slskd` widgets.** The navidrome widget
  uses Subsonic token auth (`u`, `t=md5(password+salt)`, `s`), not basic auth.
  The slskd widget needs an API key with the `readonly` role, scoped by CIDR.
- **Requests to a host-published container port are masqueraded to the docker
  bridge gateway before they reach the container.** So a key scoped to the
  dashboard's own bridge subnet gets 401, and the CIDR must contain the
  *target* network's gateway address. Read the warning in the target's log to
  see the address it actually sees.
- **The `customapi` widget merges `widget.headers`**, so `Authorization: Bearer
  <token>` works for M2M tokens. It also does basic auth when the widget has
  both `username` and `password`, which is how to reach something behind a
  reverse proxy that does HTTP Basic Auth.
- **Icons come from `homarr-labs/dashboard-icons`** on jsDelivr. There is no
  icon for every service; check
  `https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/svg/<name>.svg`
  before assuming a name resolves.

## slskd (Soulseek)

- **The REST API base is `/api/v0/<controller>`, not
  `/api/v0/slskd/<controller>`.** Working paths include `/api/v0/server`,
  `/api/v0/options` and `/api/v0/shares`. Authenticate with the
  `X-API-Key` header.
- **The JWT signing key must be 32 to 255 characters.** The config
  validator says so directly and refuses to start otherwise.
- **Per-client API keys need a CIDR.** In a bridge network, allow the
  Docker private range rather than a single host address.
- **The Soulseek account is separate from the API key.** The daemon needs
  its own username and password; until they are set it logs in, gets
  kicked, and reports disconnected. Its shares still work.
- **The web UI login is separate again** (`web.authentication.username` /
  `.password`). Resetting it does not touch the API key, and vice versa.

## Credential reset per service

Each service keeps its admin credential in a different place and format.
Resetting the shared admin username/password across a stack is per-service
work; there is no common endpoint.

### Navidrome

- The admin row lives in the server database (`user` table). `PUT
  /api/user/<id>` renames the account and sets the password, but **the
  update drops `is_admin` and the email** unless you send them - the
  response then reports `isAdmin: false` and the row shows `is_admin=0`.
  Restore the flag with the application CLI inside the container:
  `docker exec navidrome /app/navidrome user edit --user <name> --set-admin`.
- Password change requires the **current** password in the request body
  (`currentPassword`), not just the new one.
- **Rename the existing admin rather than creating a second one.** Plugin
  user scopes, library ownership and issued sessions all reference the user
  id, so a new account leaves the old credentials alive on the old row.
- A plugin's stored user scope is a username string, so a rename orphans it.
  Re-point it after the rename or the plugin silently stops applying to the
  renamed user.

### AudioMuse-AI

- The admin row lives in PostgreSQL (`audiomuse_users`), not in the config
  table and not in the environment.
- The password is an **Argon2id** hash with the app's own `PasswordHasher`
  defaults `m=65536, t=3, p=4`. Generate it with those exact parameters or
  the app rejects the login.
- **The login field is `user`, not `username`.** Sending `username` returns
  the HTML page with HTTP 200, which looks like a successful login. Check
  the response body for `{"status":"ok"}`, and send
  `X-Requested-With: XMLHttpRequest` to get JSON instead of HTML.
- `AUDIOMUSE_USER` / `AUDIOMUSE_PASSWORD` in the environment only seed an
  admin on first boot; they do not reset an existing one.

### slskd

- The web UI credentials are `web.authentication.username` and
  `web.authentication.password` in the config file. Restart to apply.
- **The API key is a separate concept** (`api_keys.<name>`). Do not replace
  it while resetting the UI login - an integration such as Lidarr's slskd
  download client authenticates with it.

### A proxy in front of an authless helper

- See `references/protecting-authless-services.md` for the Basic Auth
  reverse-proxy pattern and the browser-vs-service traffic split.

## Soulseek in Lidarr (via Tubifarry)

- **The `SlskdClient` and `SlskdIndexer` implementations live in the Tubifarry
  plugin, not in Lidarr core.** Lidarr core has no `slskd` source files, so
  searching the Lidarr repo for them finds nothing. If `GET
  /api/v1/downloadclient/schema` offers `SlskdClient`, Tubifarry is installed.
- Create both from the server's own schema objects (`/api/v1/downloadclient/schema`
  and `/api/v1/indexer/schema`) so the field list and `implementation` /
  `configContract` names match the build.
- **`downloadPath` is not a field you set.** The client reads it from slskd's
  own config during the connection test and stores it, so it shows up in the
  saved settings only after a successful test.
- **Import paths need a RemotePathMapping.** The client resolves
  `host` + `downloadPath` through `RemotePathMappingService.RemapRemoteToLocal`.
  With slskd in a container, `host=slskd` and `remotePath=/downloads` map to the
  local path as Lidarr sees it (`/data/downloads/soulseek`). Without the
  mapping the client resolves to a path that does not exist inside Lidarr.
- The mapping endpoint is `POST /api/v1/remotePathMapping` with
  `{host, remotePath, localPath}`. There is no `/schema` route for it.
- **Leave `enableAutomaticSearch` and `enableRss` off** to install the path
  without it grabbing anything. Interactive search still returns real results.

## Lidarr YouTube gap-filler

- **Config is written with `POST /api/config`**; `PUT` returns 405.
- To install the pipeline without letting it fetch anything, set
  `queue_paused` to true and both `scheduler_enabled` and
  `scheduler_auto_download` to false before leaving it running. Downloads
  then only happen when triggered manually from its own web UI. Read the
  config back afterwards to confirm the values stuck, because a helper
  that reports "synced" is not the same as one that is paused.
- Useful companion settings: `audio_format`/`audio_quality` for the
  transcode target, and `apply_replaygain` plus `audio_normalize` so the
  files it produces match what the server expects.

## Host-level

- **A read-only host mount can still be writable from a container.**
  If a host path refuses `mkdir` but the daemon writes to it fine, create
  the directory with a throwaway container that mounts the same path
  instead of trying to change the mount.
- **Directory ownership for a container running as a non-root uid has to
  be set from inside a container** when the host cannot chown the path.
- Match the shape of the neighbouring services in the same compose file:
  same volume layout, same user and timezone variables, same naming for
  config directories. Read the file before adding to it.
