# Adult tube sites — measured search map

Snapshot of how the major free tube sites' search actually behaves, measured
by probe. Re-verify before citing: these sites re-platform often, and
grammars change without notice. Method:
`references/search-grammar-probing.md`.

## Measured results (query "german milf")

| Site | Real grammar | Behaviour | Verdict |
|---|---|---|---|
| NudeVista | `?q=` | `"phrase"`, `+AND`, `-NOT` all genuine (NOT balances arithmetically) | best boolean search |
| XVideos | `?k=` (not `?q=`) | `sort=`, `datef=`, `durf=` compose; duration buckets provably disjoint | richest filter grammar |
| xHamster | `/search/<query>/<filters>` | path-segment filters stack and narrow (`/hd/sort-views` = 128 vs 22,789 base) | cleanest composable filters |
| Eporner | search rewrites to `/tag/<slug>/` | `?include=`/`?exclude=` work; quality/duration/category UI; 6 sort modes | best filter UI, weakest query fidelity |
| SpankBang | `/s/<query>/` | most precise AND-matching; Quality/Duration/Date filters | precise; Cloudflare blocks curl |
| PornHub | `?search=` (not `?query=`) | `sort=`, `hd=1`, `period=`, `categories=`, `couples=` work; 404s on quoted/minus syntax | capable, sloppy relevance |
| xPomelo | `?query=` | cross-source aggregator over xvideos/pornhub/xhamster/xnxx; quality scores + filters + AI mode | best breadth; imperfect dedupe |
| XXXplora | `?s=` | sentence-to-concept semantic search, EN/FR/ES only | best concept matching, no DE |
| PornMD / Tiava / DinoTube / LobsterTube | POST `/searching/by-form` (field `search_query[query]`) | one shared backend; static count string; `?q=` ignored | listicle favourites that do not filter |

## Traps worth naming

- **The Aylo cluster.** PornMD, Tiava, DinoTube and LobsterTube serve one
  backend: same result-count string on every domain and every query, same
  asset paths, same suggest API path. `?q=` is ignored and results only
  change via POST. Ranking them as four independent "best search engines"
  is a listicle artifact — they are one product with one behaviour.
- **Static result counters.** A count that never changes between a real
  query and a nonsense control query is marketing copy, not a live total.
  Check it before quoting any "N million videos" figure.
- **Sort params that do nothing.** Some sites accept a sort parameter and
  return the identical ordering. Verify with set overlap, not with the
  first page.
- **Tag-page redirects.** Eporner rewrites a free-text query into a tag
  page, so it loses query semantics — good for its filter UI, lossy as a
  search engine.

## Jurisdiction

Blocking and age-verification rules are country-specific and actively
litigated; they move. Current state for Germany: Pornhub and YouPorn are
not required to be blocked (higher administrative court decisions from
2026; earlier blocking orders overturned), while the age-verification
debate continues and a different site has come under blocking proceedings.

Rules for reporting this:

- Verify the current status before recommending; do not reuse an old
  verdict.
- Never present a VPN as a legal workaround. In Germany the compliance
  pressure is age verification, so "bypass the block" advice is both
  unstable and legally muddy.
- Say plainly that a VPN helps privacy, not legality.

## Privacy observations

Third-party host counts per search page (rough tracker-load proxy) were
lowest for the tag-tree sites and highest for the large tubes. One
semantic-search engine states in its own consent dialog that queries are
processed by a US AI provider and cached for weeks — a real cost for a
German-language user whose queries go offshore, and it does not handle
German well anyway.

Practical setup that follows from the above: ad and tracker blocking on,
a dedicated browser container for adult browsing, and a VPN for privacy
only.
