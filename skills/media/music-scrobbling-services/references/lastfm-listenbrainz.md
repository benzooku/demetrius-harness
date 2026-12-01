# Last.fm and ListenBrainz: detail notes

## Last.fm

- Scrobbling API: `https://api.last.fm/2.0/` (`track.update` for submission,
  `user.getRecentTracks` / `user.getTopTracks` for reading). Needs an API key
  and shared secret, created at last.fm/api/account/create.
- Backdating: the API accepts a `timestamp` parameter, but scrobbles whose
  timestamp is more than roughly two weeks in the past are dropped. The
  response is still `status="ok"` with HTTP 200; the drop appears as
  `<ignoredmessage code="3">` ("Timestamp too far in the past") with an
  `ignored` count. Other codes: 1 = artist filtered, 2 = track filtered,
  4 = timestamp in the future, 5 = daily scrobble limit exceeded.
- Import features Last.fm itself offers: Spotify and Apple Music listening
  history can be submitted. Last.fm's Discord community keeps a "Scribbly
  Scrobbly" guide for the file formats; `.fmbot` (fm.bot) also imports from
  Spotify/Apple Music onto a Last.fm profile. ListenBrainz is *not* an
  accepted source for Last.fm's own importer.
- Spotify account linking scrobbles future listens directly; that path is
  separate from history import.
- Ownership: acquired by CBS in 2007, folded into Paramount, and separated
  again as an independent company in May 2026 with the promise that
  accounts, scrobbles, Pro billing, and API support stay unchanged. Treat
  the promise as policy, not guarantee, and export anything you care about.

## ListenBrainz

- Run by the MetaBrainz Foundation (non-profit, same people as
  MusicBrainz). Free, no Pro tier.
- Built-in importer pulls history *from* Last.fm via
  listenbrainz.org/settings/music-services/details. There is no reverse
  official path to Last.fm; MetaBrainz staff have said so explicitly.
- Export: since the 2026-09-24 server release there are official export
  API endpoints (request, list, download a zip of your user data).
  `purarue/listenbrainz_export` does the same from the public
  `/user/<name>/listens/` pages without authentication, since the data is
  public. Both yield JSONL with `artist_name`, `track_name`, `release_name`,
  `listened_at`, and MBIDs in `metadata`.
- Listens are keyed by MusicBrainz ID (MBID). Last.fm has no MBIDs, so a
  transfer has to resolve MBID → artist/track strings.
- Recommendations are collaborative filtering (daily jams); no tags, no
  wikis, no forums, no social graph.
- MusicBrainz coverage is uneven, and thin in exactly the hard techno /
  hardgroove corners where a scene-focused listener's taste lives. Expect
  unmatched or unmatched-with-low-confidence listens there.

## Transfer tools

`scotty` — https://sr.ht/~phw/scotty (by Philipp Wolfer, MetaBrainz side).
Go binary, single config file.

```
scotty service add listenbrainz
scotty service add lastfm
scotty beam listens listenbrainz lastfm
scotty beam loves listenbrainz lastfm
```

- Remembers the latest timestamp transferred per pair, so subsequent runs
  only move new listens. Designed to run on a schedule (cron / systemd
  timer).
- Directional support matrix: ListenBrainz and Last.fm both implement
  export and import; Maloja, Funkwhale, Deezer, and Spotify are partial;
  Subsonic is export-only. Check the matrix before recommending a pair.
- The recency window means scotty works as a *forward sync*, not a backlog
  importer. One-shot runs over old history lose everything past the window.

Other options:

- `rescrobble` (github.com/wesback/scrobble-backfill) — imports Spotify
  exports into Last.fm and can remap old timestamps into a recent window
  so they are accepted. The dates become fiction and the artist's charts
  and year-in-review are corrupted, so only use it when "Last.fm should
  know this artist" matters more than accurate stats.
- `mwiencek/lastfm-listenbrainz-sync` — Last.fm → ListenBrainz, cleans
  names locally before import so MBID matching improves.
- `chropic/LastFM-Scrobbles-to-ListenBrainz-Import` — converts a Last.fm
  JSON export into a ListenBrainz-importable zip.

## Practical recommendation shape

Keep Last.fm as the primary if tags and scene discovery matter; run scotty
on a schedule so Last.fm stays current. Keep ListenBrainz as the archive of
record because it is exportable and MBID-clean. Do not attempt a one-shot
historical backfill into Last.fm.
