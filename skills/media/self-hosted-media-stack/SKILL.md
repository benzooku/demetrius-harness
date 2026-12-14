---
name: self-hosted-media-stack
description: "Build a self-hosted music stack: server, client, mixes."
version: 0.1.0
platforms: [linux, macos, windows]
author: the user the user, Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [media, music, navidrome, subsonic, self-hosted, docker, lastfm, listenbrainz, discovery, acquisition]
    category: media
    related_skills: [music-scrobbling-services, docker-management, tool-recommendation-verification]
---

# Self-hosted media stack

Building or advising a self-hosted music stack: a server that owns the
library, a phone client, automatic playlists derived from listening history,
and the pipeline that gets audio files onto disk.

**Why this skill exists:** the four pieces are independent and each has a
well-documented trap. Recommending only the server leaves the user without
auto-mixes; recommending only a streaming app leaves them without
ownership; and a stack that is not wired to an acquisition pipeline is an
empty library. The pieces also multiply: a server with no client is useless,
a client with no discovery is a file browser.

**Scope:** a music server plus its clients plus discovery plus acquisition.
Not the scrobble-history question itself (`music-scrobbling-services`), not
general container mechanics (`docker-management`), not shortlisting a
consumer app against a checklist (`tool-recommendation-verification`).

## When to Use

- "Is there anything self-hosted that does X?"
- "How do I get a Spotify/Last.fm-style setup on my own server?"
- "Set up a music server I can stream from my phone"
- "Where do the audio files come from for my library?"

Do NOT use for:

- comparing Last.fm vs ListenBrainz as history stores (`music-scrobbling-services`)
- picking a subscription streaming app (`tool-recommendation-verification`)
- video libraries and Plex/Jellyfin feature work

## Procedure

① **Inventory the host before proposing anything.** The single biggest
time-saver: check what already runs. Read the compose files, list the media
directories, count files and formats.

```bash
ls -la ~/docker/*/compose.yaml          # existing stacks
grep -E "^\s{2}[a-z0-9-]+:" compose.yaml # service names in a stack
find /data/music -type f \( -name '*.mp3' -o -name '*.flac' -o -name '*.m4a' -o -name '*.opus' \) | wc -l
du -sh /data/music
```

If the host already runs Lidarr/Radarr/Sonarr/Prowlarr/qBittorrent/NZBGet,
the acquisition half is done and the answer is "add one server plus one
client", not "here is a stack to build". Say which existing pieces already
cover which of the four requirements before proposing anything new.

② **Split the request into four independent gates.** The server, the
client, the discovery layer, and the acquisition pipeline each fail
separately. Name all four explicitly in the answer so the user can see
which one is thin:

| Gate | Decides |
|---|---|
| Server | format support, transcoding, play counts, ReplayGain, multi-disc handling |
| Client | offline downloads, gapless, Android Auto, bit-perfect output, crossfade |
| Discovery | how auto-mixes and similar-track radio get generated |
| Acquisition | where audio files come from and at what quality |

③ **Pick the server for the workload, not the brand.** Navidrome is the
default for a personal music library: purpose-built for music (multi-disc
albums, box sets, compilations), Subsonic/OpenSubsonic API so the client
ecosystem is mature, per-user play counts, and Last.fm + ListenBrainz
scrobbling built in. Jellyfin is fine if video is in the mix but its music
side is bolted on. Funkwhale is the pick when federation, podcasts, or
publishing to a library matter. Ampache works and has Last.fm support.
State the reason for the pick.

④ **Verify the discovery layer actually resolves against a local library.**
This is where recommendations usually go wrong. The requirement is
"auto-playlists from what I listen to", and there are three independent
implementations, all of which must be checked separately:

- **Collaborative filtering.** ListenBrainz generates Weekly Jams, Daily
  Jams and Weekly Exploration from a listening history. These are the
  closest equivalents to a Discover Weekly. The failure mode: the
  recommended tracks are not in the user's library, so the imported playlist
  comes out short or empty. A resolver that matches against the local
  library and skips what it does not have is required.
- **Rule-based playlists inside the server.** Navidrome smart playlists are
  `.nsp` files holding a JSON rule set, imported during a library scan and
  kept up to date by the server. Rule sources include play count, last
  played, loved, and rating. The shipped documentation includes a
  "recently played, sorted by most recently played" example that is a
  daily-mix by another name. These answer "what did I play" but not "what
  should I play".
- **Content-based similarity from the audio itself.** AudioMuse-AI analyses
  tempo, timbre and energy of the actual files and generates mixes from
  that, with no metadata or external service required. It ships a Navidrome
  integration, and once installed it answers the Subsonic
  `getSimilarSongs`/`getSimilarSongs2` and `getArtistInfo`/`getArtistInfo2`
  endpoints itself, in place of the metadata-service answers. That is the
  right tool for a library with obscure, unreleased, or poorly tagged
  material, because it does not depend on anyone having tagged the track
  elsewhere. It is a separate stack (web app, worker, PostgreSQL) and
  needs a first analysis pass over the library before it produces
  anything useful.

Do not present these as alternatives to each other. They compose, and the
user usually wants at least two: a collaborative one for serendipity and a
content-based one for the corners of their taste nobody else has tagged.

⑤ **Check how the server's similar-track endpoints reach the client.**
Navidrome's built-in Last.fm agent answers the standard Subsonic
similar-songs and artist-info endpoints, so any Subsonic client can do
artist radio and "play song radio" without extra configuration. Verify this
per client, since some expose the endpoints and some do not.

⑥ **Choose the phone client by what the user will actually do with it.**

- Paid one-time is often worth it. The premium Android client in this
  category delivers gapless playback, skip-silence, ReplayGain,
  per-album and per-playlist offline caching with pinning, Android Auto,
  casting, and bit-perfect USB output on recent Android. It is a purchase,
  not a subscription.
- Free and open-source options exist for the Subsonic ecosystem and are
  genuinely good: per-album offline caching, Android Auto, no ads, no
  telemetry. One of them integrates Last.fm directly for scrobbling,
  loved-track sync and artist recommendations, and reads the server's
  smart playlists.
- Some third-party clients offer a feature set nobody else does (year in
  review, taste-driven mixes, time-machine playlists) but are locked to one
  mobile platform. Check the platform before recommending one.

⑦ **Wire the acquisition pipeline, and prefer legal sources first.** For
scene music, direct artist and label sales (bandcamp-style stores) give
lossless files, correct metadata, and pay the artist. File-sharing
networks and YouTube scraping fill the gaps the store does not cover; a
Lidarr plugin can use such a network as both indexer and downloader, and a
separate helper can pull only the albums the library is missing, tag them,
fingerprint them and hand them to Lidarr for import. Watch for the quality
trap: a scene release on a tracker is frequently a lossy transcode of a
lossless master, so a lossless-capable pipeline fed 320 kbps MP3 is a
downgrade, not an upgrade. Say that plainly when the user is about to
build a FLAC pipeline and fill it with transcodes.

⑧ **Put the bitrate decision on the phone, not the server.** A good server
transcodes on the fly when the client asks for a lower bitrate, so the
correct setup is "original on WiFi, transcoded on mobile data", configured
per device in the client. That control is the actual answer to "best audio
quality" for someone on a phone, and no subscription app gives it to them.

⑨ **When the user asks you to BUILD the stack, build it into their existing
compose file rather than handing over a snippet.** Read the file first and
match its conventions: service naming, volume layout, config directories,
user and timezone variables, network shape. Add the new services, bring
them up, and verify each one actually works before reporting it as done.

Verify by asking the running service, not by assuming the config was
honoured:

```bash
curl -s http://localhost:4533/ping          # Navidrome
curl -s http://localhost:8001/api/health     # AudioMuse-AI
curl -s -H "X-API-Key: $KEY" http://localhost:5030/api/v0/server  # slskd
```

⑩ **Measure the resource cost of the heavy component instead of quoting
its documentation.** A similarity/analysis engine is the one part of the
stack that can be expensive enough to matter, and its published figures
are for a dedicated machine. Stand it up against the real library, run
one analysis pass, and watch the containers:

```bash
docker stats --no-stream --format "{{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}" \\
  $(docker ps -q --filter name=<component>)
```

Report peak memory, per-album wall time, and total idle footprint, and
set `mem_limit` and `cpus` on every new container so a runaway pass
cannot starve the services already on the host. If the host is tight,
say so plainly and name the cheap mitigation (stop the worker when not
analysing) rather than leaving the user to discover it.

⑪ **Deliver as: what already exists, the gap per gate, one recommended
server, one recommended client, the discovery layers, the acquisition
additions, and the concrete compose snippet.** Name the option you skipped
and the reason. Ask the one question that changes the topology (local LAN
versus remote access), because it decides whether a reverse proxy and TLS
are needed.

When the work was a build rather than a recommendation, the deliverable is
also a written record the user can audit before enabling anything: the
services added, the credential placeholders they must fill in, which
source each acquisition path pulls from, the measured resource cost, and
the rollback procedure. Put it next to the compose file so it lives with
the stack.

⑫ **Separate "installed" from "acquiring".** A user who wants to review
the wiring before any content moves is asking for the machinery without
the downloads. Install and validate every acquisition path, then leave
each one unable to fetch: pause the download queue, disable the
scheduler and any auto-download flag, and point any helper at its
library rather than its search results. Read the settings back to confirm
they stuck. Say explicitly that nothing was downloaded, and say what would
be fetched and from where once it is unlocked.

⑬ **Give every service one admin credential, and reset it in place.**
When the user asks for a shared admin login across the stack, each service
stores its credential somewhere different and in a different format, so
this is per-service work, not one config edit. Reset the existing account
rather than creating a second admin (plugin scopes, library ownership and
saved sessions all reference the user id, so a duplicate leaves the old
account alive with the old password). Do not let a web-login reset disturb
a service's API key - other containers authenticate with that key.
Verify both directions: the new credential works *and* the old one is
rejected.

```bash
# Navidrome: update the user, then restore flags the update dropped
curl -X PUT -H "X-ND-Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"password":"NEW","currentPassword":"OLD"}' http://localhost:4533/api/user/$ID
docker exec navidrome /app/navidrome user edit --user <name> --set-admin

# AudioMuse: hash with the app's own hasher, then update the Postgres row
# (Argon2id, m=65536 t=3 p=4), then confirm the login body, not the status
curl -X POST -H "Content-Type: application/json" -H "X-Requested-With: XMLHttpRequest" \
  -d '{"user":"<name>","password":"NEW"}' http://localhost:8001/auth
```

Per-service storage locations, hash formats and the traps each one has are
in `references/deployment-quirks.md`; protecting a helper that ships no
login at all is in `references/protecting-authless-services.md`.

## Pitfalls

- **Do not propose building from scratch when the host already runs half
  the stack.** Inventory first. Recommending a new acquisition pipeline to
  someone who already has Lidarr plus trackers is wasted effort and reads
  as not having looked.
- **Never present a recommended collaborative-filtering playlist as working
  without checking it against the local library.** It recommends by taste,
  not by ownership, so an importer that does not resolve against the
  library yields a short or empty playlist. Check the resolution step, not
  the feed.
- **Similar-track radio depends on the server answering the endpoint, not
  on the client.** A client that supports artist radio is useless if the
  server has no agent for it. Verify both ends.
- **A content-based similarity engine needs a first analysis pass and real
  CPU.** It indexes the audio itself, so it does nothing useful until that
  pass completes. Do not present it as instant.
- **Measure the analysis engine's peak memory on the target host, because
  its bundled fallback can blow a memory limit.** The local speech-to-text
  fallback used for lyrics needs roughly 3 GB RSS, so a worker capped
  below that gets SIGKILLed mid-job and the log reports an out-of-memory
  kill inside the container. Point the lyrics lookup at a public lyrics
  API and disable the fallback; the analysis then holds a flat peak.
- **Read the app's own configuration store before trusting environment
  variables.** Some of these services persist their settings to a database
  table on first boot and that table then overrides the environment, so a
  variable set in the compose file looks like it was ignored. Confirm
  which layer wins, and change the layer that actually applies.
- **Plugins usually need a non-release build of the host app, and moving
  an existing install onto that build is a one-way database migration.**
  Take a copy of the app's database first, record the library counts
  before and after, and tell the user how to roll back. Verify the
  library survived by comparing counts, not by trusting a green container.
- **Installing a plugin is often a command, not an endpoint.** The obvious
  REST path returns 404 while the command queue does the work. Search the
  app's UI bundle or its client library for the route or command name
  rather than guessing at paths.
- **Creating an indexer or download client over the API needs the server's
  own schema object, not a hand-built field map.** Fetch the schema,
  copy it, set values on its field entries, and keep the contract and
  protocol names it supplies. A wrong contract surfaces as a type-cast
  error naming two internal types.
- **A downstream integration validates against a live dependency, so it
  will refuse to save while that dependency is disconnected.** Expect the
  save to fail until the daemon it points at is actually connected, and
  sequence the work accordingly instead of concluding the integration is
  broken.
- **A read-only host path may still be writable from a container.** When
  directory creation fails on the host but the daemon can write, create
  and chown the directory with a throwaway container mounting the same
  path.
- **Offline caching can silently desync from the server.** When the server
  re-encodes its internal ids, clients that cached against the old ids
  report their library out of sync and the cache looks broken. Check the
  client's issue tracker for the server version before assuming the user's
  cache is corrupted.
- **A headless client for a file-sharing network needs its own account,
  and it should share back.** Running a daemon under a personal account
  alongside a desktop client on the same account causes connection
  failures. Sharing the collection keeps the network healthy.
- **Lossless is not automatically better than lossy here.** Compare the
  source: if the best available copy is a 320 kbps transcode, downloading
  lossless of a lossy master just wastes disk. Judge quality by the
  source, not the file extension.
- **Do not recommend the file-sharing or scraping path to someone who did
  not ask for it, and do not recommend it over the store when the store
  carries the release.** Name both, say which is legal and which is not,
  and let the user choose.
- **When the user does ask for the acquisition path, keep the legal
  judgement separate from the build.** Set up the mechanism they asked
  for, then state plainly which parts carry legal exposure and which are
  store purchases that cost money and pay the artist. Do not refuse the
  build, and do not quietly let the risky parts pass unremarked.
- **Do not wire up a credential-gated indexer by inventing a key.** A
  usenet indexer needs an account with a paid provider; that credential
  is the user's to obtain. Leave the placeholder, say what it unlocks,
  and note that the neighbouring free sources cover the same content.
- **Check the app's source before agreeing or disagreeing that an
  integration needs a key.** The question "does this need an API key" has
  two independent halves - a server-side key the app needs to talk to the
  provider at all, and a per-user credential each person supplies in the
  UI. A browser-based account-link flow proves only that the second half
  is keyless; the app can still refuse to construct itself without the
  first. Read the constructor and the UI's disabled condition, then say
  which half is which. If the user's premise turns out to be wrong, say
  so with the evidence rather than quietly adding a credential or quietly
  leaving the feature dead.
- **An authless helper is a compose problem, not an application
  problem.** When a service ships no login at all, do not hunt for a
  setting that does not exist. Put a reverse proxy with HTTP Basic Auth
  in front of it, remove its published port, and let service-to-service
  calls keep using the docker network directly so their own API-key
  checks still apply. See `references/protecting-authless-services.md`.
- **Before rewriting a provider or endpoint list, check every entry
  against the live source, not one suspicious one.** A config file that
  looks like it contains the wrong provider's servers may be entirely
  legitimate - partners host relays for the same provider, and account
  entries are flagged separately. Compare the whole set, then act. A
  "repair" based on one eyeballed entry can silently drop the entries
  that were carrying a working feature (like a forwarded port).
- **Changing one service's credential means checking who else uses it.**
  Another container may authenticate with that service's API key, and a
  reset that quietly replaces it breaks a working integration elsewhere.
  Grep the stack for the credential before you change it, and keep
  service-to-service credentials separate from human login credentials.

## Verification

- Every one of the four gates has a named answer, and gaps are labelled as
  gaps rather than papered over.
- Existing host services were inventoried, and the answer says which
  requirement each already covers.
- The discovery layer's playlist feed was checked for resolution against
  the local library, not just for existence.
- The client was checked for offline download behaviour (real pinned
  download versus a bounded cache) and for whether it exposes the
  server's similar-track endpoints.
- The compose snippet matches the host's existing conventions: same
  service names, same volume layout, same user and timezone variables.
- Acquisition recommendations state the source's legality and its
  realistic bitrate ceiling.
- When the work was a build: every new service answered a live request
  (health endpoint, API call or index query) rather than merely being
  "up", the library counts were compared before and after any migration,
  and the measured resource cost of the heavy component is stated.
- Any acquisition path left for later is verifiably unable to fetch, and
  the deliverable says what would come from where once it is unlocked.

## References

- `references/navidrome-stack.md` - server, client and plugin detail, the
  ListenBrainz playlist importers, and the audio acquisition add-ons.
- `references/deployment-quirks.md` - per-service API surfaces, config
  precedence and validation traps for building this stack: the *arr
  schema-object rules, Navidrome plugin CLI, AudioMuse-AI config store and
  memory caps, Lidarr plugin commands, Prowlarr definitions, slskd API
  paths, credential reset per service, and host filesystem quirks.
- `references/protecting-authless-services.md` - putting HTTP Basic Auth in
  front of a helper that ships no login, and splitting browser traffic
  from service-to-service traffic.
