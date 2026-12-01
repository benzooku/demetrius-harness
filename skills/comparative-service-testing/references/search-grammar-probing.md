# Search grammar probing — recipes

How to find out how a site's search actually works, then measure it. Every
recipe here was run against live sites; they are domain-agnostic.

## 1. Find the site's real search endpoint

Guessed query params fail in three different ways, and the failure mode
tells you what to do:

| Symptom | Meaning | Next move |
|---|---|---|
| HTTP 404 | wrong param name or wrong path shape | read the site's own form/links |
| HTTP 200, same page as a different query | param ignored | read the site's own form/links |
| HTTP 200 but empty/JS shell | results render client-side | use the browser |

Inspect the page's own wiring. In the browser:

```js
(() => {
  const form = document.querySelector('form');
  const box = document.querySelector('input[type=search]');
  return {
    formAction: form?.action, formMethod: form?.method,
    fields: form ? [...form.elements].map(e => e.name || e.id) : [],
    boxName: box?.name, boxValue: box?.value,
    url: location.href
  };
})()
```

`browser_console` with an `expression` runs this in the page. The reported
`boxValue` is the tell: if it is empty while your query is in the URL, the
site ignored the parameter and served a default listing.

Over curl, mine the HTML instead:

```bash
curl -sL -A "$UA" "$URL" | grep -oE '<form[^>]*action="[^"]+"' | head
curl -sL -A "$UA" "$URL" | grep -oE '<input[^>]*name="[^"]+"' | head -20
curl -sL -A "$UA" "$URL" | grep -oE 'href="[^"]*(sort|duration|durf|quality|hd|period|datef|include|exclude)[^"]*"' | sort -u | head -30
```

Filter-bearing links are gold: they carry the site's own vocabulary for its
filters, so copying one tells you both the param name and the legal values.

## 2. Control query (the cheapest discriminator)

Fetch the same endpoint with a real query and a nonsense token, then compare
the *extracted result set*, not the page title:

```bash
curl -sL -A "$UA" "$BASE_URL" -o base.html
curl -sL -A "$UA" "$BASE_URL" -o control.html   # query -> nonsense token
```

Extract a stable result identifier per result (a video key, `data-id`, a
permalink slug) and compare the sets. Same set => the site ignores the
query and its "search" is decoration.

Count strings are the second signal: a live count moves when the query
moves. A count that never changes across two very different queries is a
hardcoded marketing number.

## 3. Set-overlap test for filters

Extract result IDs for the base request and the filtered request, then
compute the intersection:

```
overlap = |ids_filtered ∩ ids_base|
changes = ids_filtered != ids_base
```

- `overlap == len(ids_base)` and `changes == False` -> filter ignored
- `overlap == 0` -> filter genuinely enforced
- count changed but set did not -> the filter is a re-label

Always extract IDs from a stable attribute. A permalink slug is the most
portable choice; `data-*` keys are fine when the site uses them
consistently. Verify the regex against a real result before trusting the
counts — a slug-length assumption that is off by one silently yields zero
matches and makes every filter look "enforced" by accident.

## 4. Boolean-operator proof

For a claimed NOT operator, count three queries:

```
plain          = "term1 term2"
and_term       = "term1 term2 term3"
not_term       = "term1 term2 -term3"
```

If `count(plain) - count(and_term) == count(not_term)` exactly, the minus
sign is a real boolean exclusion. If it does not balance, the operator is
matching the literal string "-term3" and the "filter" is cosmetic.

Phrase quoting is the same test with one query: a quoted query that returns
materially fewer results than the unquoted one is doing phrase matching.

## 5. Shared-backend detection

Sites that look like independent options may be one product. Signals:

- identical result-count string on different domains
- identical asset paths / JS bundle URLs
- identical API endpoints (e.g. a common `/search-term/suggest-grouped/`
  or open-search XML path)
- identical page byte sizes and structure

When several domains share a backend, report one entry, not N. Their
"independent" rankings in listicles are an illusion, and a shared
weakness counts once.

## 6. Relevance rate

Count how many of the top N result titles contain every query term:

```python
terms = [t for t in query.lower().split() if len(t) > 2]
hits = sum(1 for title in titles[:40] if all(t in title.lower() for t in terms))
rate = hits / len(titles[:40])
```

Strip nav/boilerplate lines out of the title list first — nav labels and
"no results found" strings match term counting and distort the rate. A
targeted `title_regex` on the result element does this for you; a
whole-page text scrape does not, which is why the script refuses to fall
back to one.

## 7. Config format for `scripts/probe_sites.py`

```json
{
  "query": "german milf",
  "control_query": "zzqxwvunlikelyterm991",
  "sites": [
    {
      "name": "Example",
      "url": "https://example.com/search?q={query}",
      "control_url": "https://example.com/search?q={control}",
      "id_regex": "data-video-vkey=\"([^\"]+)\"",
      "title_regex": "<a[^>]+title=\"([^\"]{10,120})\"",
      "count_regex": "([\\d,]+)\\s*Results",
      "variants": [
        {"label": "hd", "url": "https://example.com/search?q={query}&hd=1"}
      ]
    }
  ]
}
```

Placeholders: `{query}` / `{control}` (query-string safe, `+` for space) and
`{query_path}` / `{control_path}` (path-segment safe, `%20`).

Omit `control_url` when the query param name is identical in both requests;
the script substitutes `{control}` for `{query}` (and `{control_path}` for
`{query_path}`) in `url` automatically.

Per-site keys:

- `id_regex` — capture group yielding a stable per-result identifier.
  Without it the script cannot test set overlap and reports `changes_set`
  as false, plus a note that filter enforcement is unmeasured. Verify the
  pattern against one real result before trusting the numbers.
- `title_regex` — capture group for result titles; used for relevance and
  for the control-query comparison. Without it the script extracts no
  titles at all (no whole-page fallback, which would differ on incidental
  markup and make every site look like it filters) and says so in a note.
- `count_regex` — capture group for the displayed result count.
- `variants` — filter URLs to test, each with a `label`.

## 8. Transport rules

- Write every body to disk (`curl -o file`) and parse the files with a
  script. Reading responses back through a capped tool channel truncates
  every page at the same length and makes all candidates look identical.
- If two responses come back the same size to the byte, suspect truncation
  or a shared backend before drawing a conclusion.
- A WAF interstitial (Cloudflare "Just a moment", 403) under curl is not a
  verdict on the site. Retry in the browser; many sites work there because
  they need JS or a cookie the scripted fetch never sets.
- Use one realistic browser User-Agent and send `Accept-Language`, or
  geo-specific sites will answer with a different regional index.
