# Where to verify a tool's feature gates

Machine-readable sources first, prose pages second. Enumerate, then grep.

## Plugin / extension registries

Registry JSON is the ground truth for "does a plugin exist and what does it
do". Fetch the raw file and parse it locally — do not eyeball a rendered
list page.

```python
from hermes_tools import web_extract
import re

r = web_extract(["https://raw.githubusercontent.com/<Org>/<repo>/master/plugins.json"],
                char_limit=40000)
text = r["results"][0]["content"]
for m in re.finditer(r'"id": "([^"]+)",\s*"name": "([^"]+)",\s*"description": "([^"]*)"', text):
    print(m.group(1), "|", m.group(2), "|", m.group(3)[:120])
```

Read the whole payload (raise `char_limit` until `len(text)` stops growing)
before concluding a plugin is missing — a truncated payload produces false
negatives. Parse JSON when the file is valid JSON; fall back to regex only
for non-JSON manifests.

Direction check for a plugin whose job is to *do* something to a third-party
service: names containing dashboard, browse, lyrics, read, view are usually
read-only; names containing scrobble, submit, sync, post, upload, send are
the ones that write. Confirm by reading the plugin's own repo/README.

## Package-manager catalogs

The package id in a catalog is what the user will actually type, and it is
the cheapest thing to verify.

- winget: `https://winget.run/pkg/<Publisher>/<Id>` or the manifests in
  `github.com/microsoft/winget-pkgs`
- scoop: `https://scoop.sh/#/apps/<bucket>/<app>` / bucket manifests
- Homebrew: `brew info <formula>`

Also read the manifest for the installed artifact type (installer vs portable)
and whether the build is signed.

## Official feature/plugin list pages

When no registry exists, the project's own plugin list page is next best.
Extract it and enumerate the entries; a page listing "40+ plugins" without
names is not a verification of any specific feature.

## Ceiling / limit tables

Format, bitrate, resolution and DRM limits are documented in format-id
tables (YouTube itag tables), client-capability docs, or the service's own
quality-setting help pages. Cite the tier conditions: account tier (free vs
paid), client device (desktop web vs mobile vs TV), and media type.

## Worked example

Request: a Windows desktop client for a music streaming service with ad
blocking, ListenBrainz scrobbling, and higher-quality audio.

- Gate "ad blocking": the candidate ships an ad-block plugin, default-on.
  A competitor fetches raw streams via yt-dlp, so ads never arrive —
  structurally absent rather than filtered.
- Gate "ListenBrainz scrobbling": the plugin registry contains a
  `listenbrainz-dashboard` entry (read-only) and a `lastfm` scrobble entry,
  but no ListenBrainz write entry. The gate fails for that candidate even
  though "ListenBrainz" appears in its registry.
- Ceiling: quality tiers are per account tier and per client family
  (desktop web caps lower than mobile/TV clients for the same account).
  Desktop wrappers cannot exceed the desktop tier; the premium-only high
  tier needs a mobile/TV client identity, which is reachable only via a
  browser extension that spoofs that client — a separate tool from the
  desktop wrapper, not a plugin of it.
- Upstream: several repos share one README tagline; only one is the
  maintained upstream, and the others ship rebuilds of the installer.
