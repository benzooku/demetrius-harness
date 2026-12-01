# Navidrome stack detail

Server, clients, discovery plugins and acquisition add-ons. Verify against
current upstream docs before deploying: plugin names and available agents
change between releases.

## Server

**Navidrome** (docker image `deluan/navidrome`). Scans an existing music
directory in place, does not copy or modify files. Serves the Subsonic and
OpenSubsonic APIs, so the client ecosystem is the selection criterion, not
the server.

Relevant environment variables:

- `ND_MUSICFOLDER` - path to the library inside the container
- `ND_PLUGINS_ENABLED=true` and `ND_PLUGINS_AUTORELOAD=true` - required for
  the plugin system that the ListenBrainz importers and the AudioMuse
  integration hook into
- `ND_AGENTS` - comma-separated list of metadata/agent backends. The
  built-in `lastfm` agent answers the similar-songs and artist-info
  endpoints used by artist radio in Subsonic clients; the AudioMuse agent
  shadows those answers with content-based similarity. Check the current
  agent list in the docs before composing the value.
- `ND_SCROBBLING_ENABLED=true` - outbound scrobbling

### Scrobbling: Last.fm needs a server key, ListenBrainz does not

The two in-UI scrobbling toggles look alike but are not. Do not promise a
keyless Last.fm link.

**Last.fm (Navidrome 0.64.2) requires a server-side API key and secret**
(`LastFM.ApiKey` / `LastFM.Secret` in `navidrome.toml`), even though each user
still links their own account through the browser:

- `lastFMConstructor` returns `nil` unless **both** are set, so the agent is
  skipped entirely - no scrobbling, no artist radio, no similar songs.
- The UI toggle is `disabled={!apiKey ...}` and shows "Last.fm is not configured".
- The browser callback hits `www.last.fm/api/auth/?api_key=...` and the token
  exchange is signed with `api_sig` derived from the server secret.

The key is one per server, not per user. Users link their own accounts in the
UI once the server key exists.

**ListenBrainz is genuinely keyless.** `PUT /api/listenbrainz/link` takes a
per-user raw token, validates it against ListenBrainz directly, and stores it
as the user's session key. A bad token comes back `400 {"error":"Invalid token"}`.
There is no global key or secret. The UI toggle opens a token dialog and is
enabled out of the box.

So: if someone asks for Last.fm "without an API key", the honest answer is
that ListenBrainz is the keyless path, and Last.fm needs one shared server
credential.

Mount the library read-only. Two volume shapes are common: a single
`/music` mount, or one mount per library root for multi-library setups.

Sample service, matching the conventions of an existing LinuxServer.io
stack (PUID/PGID/TZ, per-service config dir, shared `/data` root):

```yaml
  navidrome:
    container_name: navidrome
    image: deluan/navidrome:latest
    restart: unless-stopped
    volumes:
      - ./navidrome:/config
      - /data/music:/music:ro
    environment:
      - ND_MUSICFOLDER=/music
      - ND_PLUGINS_ENABLED=true
      - ND_PLUGINS_AUTORELOAD=true
      - ND_SCROBBLING_ENABLED=true
      - PUID=${PUID}
      - PGID=${PGID}
      - TZ=${TZ}
    ports:
      - 4533:4533
```

Follow the host's existing patterns rather than this snippet verbatim:
LinuxServer.io images take `PUID`/`PGID`, other images take `user:`. Copy
the shape that matches the neighbours in the same compose file.

## Smart playlists

Navidrome smart playlists are `.nsp` files containing a JSON rule set. They
are imported like ordinary playlists during a library scan, or dropped into
a configured playlists path. Rules can select on play count, last played,
loved flag, rating, added date and tags, with a `refreshDelay` so the
contents recompute on a schedule.

Rule-based playlists answer "what did I play lately". They do not
recommend anything new. Pair them with a collaborative or content-based
source for that.

## ListenBrainz playlist importers

ListenBrainz exposes generated playlists by type, including weekly jams,
daily jams and weekly exploration. Navidrome plugins exist that pull those
into Navidrome playlists on a schedule:

- `navidrome-listenbrainz-daily-playlist` - plugin that fetches daily and
  weekly playlists into the server, configurable through a `navidrome.toml`
  in the plugin data directory
- `lbsync` - standalone syncer that pushes ListenBrainz-generated playlists
  into any Subsonic/Navidrome server over the API, taking server URL,
  credentials and the list of playlist types to sync

**The failure mode to check.** These feeds recommend by taste, not by
ownership, and most of the recommended tracks are not in the user's
library. An importer that does not match against the local library yields a
short or empty playlist. Variants that fingerprint the files (Chromaprint
plus AcoustID) and write the MusicBrainz recording id into the tags let
the server match exactly - that is the version worth deploying.

## Content-based similarity: AudioMuse-AI

Separate stack (web app, worker, PostgreSQL, Redis) shipped as a docker
compose file. It analyses tempo, timbre and energy of the audio files
themselves and generates mixes with no metadata service involved. Ships
integrations for Navidrome, Jellyfin, LMS, Lyrion, Emby and Plex.

Once installed against Navidrome it answers `getSimilarSongs`,
`getSimilarSongs2`, `getArtistInfo` and `getArtistInfo2` from its own
analysis rather than from the metadata backend, so similar-track radio and
instant mix work in any Subsonic client.

Operational notes:

- It indexes the audio itself, so the first analysis pass over the library
  takes time and CPU before anything useful appears. Do not promise instant
  results.
- It is compute-bound (roughly two CPU cores minimum for the analysis
  backend) and wants its own database and cache.
- Best fit is a library with obscure, unreleased or badly tagged material,
  where tag-based similarity has nothing to work with.

## Clients

### Paid one-time

The premium Android client for the Subsonic ecosystem: gapless playback,
skip silence, volume boost, ReplayGain, Android Auto, casting, per-album
and per-playlist offline caching with explicit pinning, and bit-perfect USB
output on recent Android versions. Supports Navidrome, Plex, Jellyfin,
Ampache, Airsonic, Gonic, LMS. One-time purchase, no subscription, and a
trial via the Play Store.

### Free and open source

Several Subsonic clients are free, ad-free and telemetry-free, with
per-album offline caching and Android Auto support. One of them integrates
Last.fm directly for scrobbling, stats, loved-track sync and artist
recommendations, supports the server's smart playlists, and handles
metadata extraction from local files.

**Cache desync caveat.** When the server re-encodes the internal ids it
stores for library entries, a client that cached against the old ids will
report its library out of sync with the server and the cache will look
broken. Check the client's issue tracker for the server version before
assuming the cache is corrupt.

### Platform-locked features

One client in this category offers year-in-review, taste-driven mixes and
time-machine playlists built from listening history. It is bound to one
mobile platform, so check the platform before recommending it.

## Acquisition

**Prefer the store.** Direct artist and label sales give lossless files,
correct metadata, and pay the artist. For a scene listener this is both the
legal and the technically better source.

### Lidarr as the hub

Lidarr handles artist/album monitoring, metadata, and import into the
music library. It is the right spine; the question is which indexer and
downloader sit behind it.

- **Lidarr plugin for a file-sharing network.** The Soulseek network is
  where much scene music actually circulates. A Lidarr plugin can use a
  Soulseek daemon as both indexer and downloader, and can also import
  Spotify playlists so an existing playlist becomes a watch list. Install
  by pasting the plugin's GitHub URL into Lidarr's plugin installer.
- **YouTube gap-filler.** A standalone helper watches for albums missing
  from Lidarr and pulls them from YouTube, tagging them and matching via
  MusicBrainz and AcoustID fingerprinting, then importing into Lidarr
  automatically. Supports MP3 (up to 320 kbps), M4A and Opus, with a
  blacklist for live, karaoke and cover uploads.
- **Headless Soulseek daemon.** A modern client-server app for the
  Soulseek network, runs as a daemon or container with a web UI and a REST
  API. Give it its own account, separate from any desktop client on the
  same credentials, or connections fail. Share the collection back out
  from it to keep the network healthy.

### Spotify playlist import

Tools exist that turn a Spotify playlist into a watch list for Lidarr, and
tools that mirror Spotify playlists into Navidrome. Note that rippers which
extract audio from a streaming service were targeted by legal takedowns and
their upstream repositories were removed; treat any such tool as fragile and
check whether the project is still alive before recommending it.

### Usenet and torrent indexers: the credential boundary

A usenet indexer is not a free thing. Every usenet definition in the
bundled catalogue expects an API key issued by a provider account you
pay for, and the music those providers carry is scene releases rather than
freely licensed material. That makes the credential the user's decision
and the interesting part of the legal question, not a config detail to
paper over.

Where you stand when the user asks for this path:

- Build the mechanism. Install the server, the indexer slot and the
  download client, and make sure everything is wired and validated.
- Leave the credential blank, and say exactly what it unlocks and where
  to get it.
- Point at the neighbouring free sources that cover the same ground.
  Public torrent trackers and a file-sharing daemon need no paid account
  and no key.
- Do not invent, guess or reuse a key. Do not add indexers whose only
  purpose is to fetch material the user has no licence for, on the
  theory that the tracker is public.
- Where the law differs, the honest framing is: the provider and the
  indexer are legal services; the download of material you have no right
  to is the part with exposure, and private-copying exemptions generally
  do not cover an obviously unlawful source.

For the scene music in question, the store route is usually both cheaper
and better: lossless files, correct metadata, and the money reaches the
label. Say that once, clearly, and then build what was asked for without
re-litigating it.

### Quality reality

A scene release on a file-sharing network is frequently a lossy transcode of
a lossless master. A lossless-capable server fed 320 kbps MP3 files is a
downgrade dressed as an upgrade. Judge the copy by its source, not by the
file extension, and prefer the store copy when the store carries the
release.
