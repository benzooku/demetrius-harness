---
name: music-scrobbling-services
description: "Compare, export, and migrate scrobbling history."
version: 0.1.0
platforms: [linux, macos, windows]
author: the user the user, Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [music, scrobbling, lastfm, listenbrainz, migration, data-ownership]
    category: media
---

# Music scrobbling services

Choosing between listening-history services, and moving history between them.
Covers Last.fm, ListenBrainz, Maloja, and importing from Spotify/Apple Music
history.

**Why this skill exists:** these services look interchangeable (both log plays,
both have charts) and differ in exactly the ways that bite: one enforces an
age limit on imported scrobbles and fails *silently*, the other has no tags
at all. A wrong answer here means years of history quietly lost.

## When to Use

- "Which is better, Last.fm or ListenBrainz?"
- "Can I import my scrobbles from X to Y?"
- "How do I get my listening history out of / into <service>?"
- Setting up or repairing a scrobbling pipeline (scrobbler, dual-submit, sync)

Not for: lyrics, DAW choice, or audio analysis (`songwriting-and-ai-music`,
`songsee`).

## Procedure

① **Ask what the user wants the history *for*.** Three different answers,
three different services:
   - *Discovery and community* → Last.fm (crowd tags, wikis, forums, per-track
     "similar artists" from what real people play).
   - *A clean archive you own* → ListenBrainz (MBID-keyed, free, exportable,
     non-profit MetaBrainz).
   - *Neither, just a log you can query* → either, but pick the one whose
     data model you want to live with.
   For the user specifically: hardgroove/schranz discovery leans Last.fm because
   the tag graph for those scenes has no equivalent elsewhere.

② **Compare on ownership, not features.** For each candidate check:
   - Can the user export everything, in a documented format?
   - Is there an official API, and who controls its roadmap?
   - Is there a social/tag layer, or only stats?
   - Who owns the company right now? (Last.fm changed hands repeatedly and
     became independent again in mid-2026 — treat any "this will always
     work" claim about a commercial service as unverified.)

③ **For any import request, find the age limit before writing a line of
   script.** Check the receiving service's API for timestamp rules.

④ **Prefer continuous sync over historical backfill.** If the receiving
   service enforces a recency window, backfill cannot work by design; the
   answer is a periodic sync, not a better importer.

⑤ **Resolve metadata names before submitting.** Scrobblers that key on
   canonical catalogue names (ListenBrainz → MusicBrainz) will be filtered
   by a service that uses its own artist/track namespace (Last.fm), and the
   submission will be rejected with a filter code rather than an error.

⑥ **Verify with the response body, not the HTTP status.** Several of these
   APIs answer `200 OK` / `status="ok"` while dropping individual scrobbles.
   Parse the accepted/ignored counts and the per-scrobble ignore codes.

## Pitfalls

- **A silent drop looks like success.** Last.fm's scrobble endpoint returns
  HTTP 200 and `status="ok"` while individually ignoring scrobbles whose
  timestamp is too far in the past (ignore code 3). Always report
  `accepted` vs `ignored` counts; never report "imported N" from a 200.
- **Never recommend backfilling years of history into Last.fm.** It enforces
  a recency window of roughly two weeks on new scrobbles, so a bulk import
  of old history is discarded. Recommending it produces a profile that looks
  populated and is wrong.
- **Don't hand-roll a transfer when a maintained tool exists.** `scotty`
  (by Philipp Wolfer, on SourceHut) transfers listens and loves between
  Last.fm, ListenBrainz, Maloja, and others, remembers the last-synced
  timestamp, and is designed to run on a schedule. Prefer it over a custom
  script.
- **A tool built for one direction is not a bidirectional guarantee.**
  Check the tool's own support matrix before recommending it for the
  direction the user needs.
- **Name collisions are a filter, not a crash.** Scrobbles whose artist or
  track does not exist in the target catalogue are ignored (codes 1 and 2),
  which looks like data loss in the source export rather than in the target.
- **Don't call a service's catalogue coverage uniform.** Coverage in
  MusicBrainz is uneven, and the sparse corners are exactly where a
  user's taste lives. Say where coverage is thin instead of implying a
  complete transfer.
- **Ownership churn invalidates cached knowledge.** Re-verify current
  ownership, API status, and import features each time; do not answer from
  a remembered snapshot of two years ago.
- **A self-hosted server changes the answer.** If the user runs a music
  server (Navidrome, Ampache, Jellyfin), scrobbling is not a service choice
  but a config flag plus a plugin, and the history becomes queryable
  against a library the user owns. Check for a running server before
  framing this as Last.fm versus ListenBrainz. The stack around it
  (server, client, discovery, acquisition) lives in `self-hosted-media-stack`.

## Verification

- The recommendation states which axis (discovery vs ownership) drove it,
  and the user knows what to give up on the other axis.
- Any import claim names the tool, the command, and the constraint that
  will bite (age window, naming mismatch, rate limit).
- Any claim about counts of imported scrobbles comes from a parsed
  accepted/ignored report, not from a success status code.

## References

- `references/lastfm-listenbrainz.md` — service-by-service detail: export
  endpoints, transfer tools, the timestamp limit and its ignore codes, and
  the metadata-namespace mismatch between the two.
