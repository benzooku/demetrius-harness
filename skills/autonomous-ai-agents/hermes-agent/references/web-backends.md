# Web backends: how a provider is selected, and how selection fails

`web_search` and `web_extract` are two independent capabilities served by one
backend registry. They fail apart, and the failure mode is almost always
SELECTION, never a broken provider.

## The two capabilities

| Capability | Tool | Needs a vendor that supports |
|---|---|---|
| search | `web_search` | `supports_search()` |
| extract | `web_extract` | `supports_extract()` |

A vendor that supports only search will answer `web_search` and reject
`web_extract` with "`<vendor>` is a search-only backend and cannot extract URL
content". That is a correct, precise error — it names the actual cause.

Per the Hermes docs provider table: brave-free and ddgs are search-only;
firecrawl, tavily, perplexity, keenable, exa and parallel do both; searxng is
search-only; xAI and openai-native are search-only. Keyless ring members are
exa, parallel, firecrawl, keenable.

## Selection order (per capability)

Resolved independently for search and extract:

1. `web.search_backend` / `web.extract_backend` — explicit per-capability pick.
2. `web.backend` — shared pick for both.
3. Autodetect from environment credentials, if NO explicit selection was ever
   written.

Two consequences that drive every bug in this area:

- **A stored selection is sticky.** The selection reader reads the RAW
  config, so "the key is present in the section" means "the user wrote this",
  not "the schema default". Once `web.backend` is written, adding a
  credential for a different vendor does NOT reroute traffic — the stored
  value wins until it is changed or unset.
- **An explicit pick wins even when it is unavailable.** The resolver returns
  the configured provider regardless of whether its credential is present, so
  the dispatcher can emit "BRAVE_SEARCH_API_KEY is not set" instead of
  silently switching vendors. A stored-but-wrong selection produces a loud
  error, not a quiet fallback.

## The trap: one credential steers BOTH capabilities

Autodetect walks its credential list and picks the first vendor it finds a
key for, then that vendor serves BOTH capabilities. If the key you happened
to have belongs to a search-only vendor, autodetect hands it the extract
capability too, and every `web_extract` call fails.

Corollary: **a credential you never validated steers the whole surface.** A
key the vendor rejects (expired, typo'd, wrong tier) still counts as present
for autodetect, so it selects a vendor that then fails every call.

## The keyless ring and the rescue path

With no credential, requests rotate round-robin across the keyless free
tiers (exa, parallel, firecrawl, keenable) and a rate-limited request
fails over to the next vendor. Separately, a failed call on a NON-ring
backend gets a one-shot rescue from the ring.

The rescue is a diagnostic trap: **a "working" search may not be your
backend at all.** The response payload carries the truth in `data`:

- `data.served_by` — the vendor that actually answered.
- `data.rescued_from` — the configured vendor that failed.
- `data.backend_error` — why it failed.

A response with `rescued_from` set means the configured backend is broken and
the ring is covering for it. Treat it as a failure report, not a success.

## Profiles scope the config

Each profile has its own `config.yaml` and `.env` under
`~/.hermes/profiles/<name>/`. **The profile's config is authoritative for
that profile; the global `~/.hermes/config.yaml` `web:` section does not
apply to it.** A global fix that "did nothing" is usually a global section
that never applied to the profile you were testing.

Address other profiles explicitly:

```bash
hermes --profile <name> config get web
hermes --profile <name> config set web.search_backend <vendor>
hermes --profile <name> config set web.extract_backend <vendor>
```

Never hand-edit a Hermes config file — `hermes config set` is the supported
write path, and file-editing tools refuse a Hermes config by design (a stray
indent corrupts the live gateway).

## Diagnosis recipe

1. `hermes doctor` — the `web search (<vendor>)` / `web extract (<vendor>)`
   lines name the vendors actually in use, per profile.
2. Read the raw selection: `hermes config get web`. If `backend` /
   `search_backend` / `extract_backend` is set, that wins over autodetect and
   is your first suspect.
3. Validate the credential for the selected vendor by calling the vendor's
   API with it directly. A key the vendor rejects is worse than no key: it
   steers autodetect AND fails every call.
4. Grep every `.env` (global + each profile) for that credential. The same
   stale key usually lives in several copies.
5. Run a live search+extract round-trip and inspect `data.served_by` /
   `data.rescued_from` — see `scripts/web-backend-doctor.py`.

## Fix recipe

1. Pick a vendor that supports the capability you need. For both, keyless
   vendors exist and need no signup.
2. Pin BOTH capabilities explicitly, per profile:
   `hermes --profile <p> config set web.search_backend <v>` and
   `hermes --profile <p> config set web.extract_backend <v>`.
3. Remove credentials for the broken vendor from every `.env`. A dead key
   re-steers autodetect the moment an explicit selection is cleared.
4. Re-verify per profile: `hermes doctor` AND a live round-trip.

## Verification rule

`hermes doctor` reporting green is necessary, not sufficient — it confirms
the tools are wired, not that your chosen vendor answers. Prove the fix with
a live search AND a live extract per profile, and check the payload for
`rescued_from`. A rescued call is a failed call wearing a success shape.

`scripts/web-backend-doctor.py` does exactly this for a given profile.
