---
name: airbnb-listing-scrape
description: Use when scraping Airbnb listings with dates and filters.
---

# Airbnb listing scrape (browser-first)

Airbnb blocks plain HTTP clients on search pages. Detail pages DO render server-side
JSON into HTML, so `curl` works for those.

## Workflow

1. **Search page** — navigate the browser to
   `https://www.airbnb.com/s/<Location>/homes?checkin=YYYY-MM-DD&checkout=YYYY-MM-DD&adults=N&rooms=1`
   plus `&price_max=<nightly>` + `&price_filter_input_type=0` + `&price_filter_num_nights=<N>`.
   `price_max` is a **nightly** cap in the listing currency.

2. **Harvest cards** via `browser_console`:
   ```js
   [...document.querySelectorAll('a[href*="/rooms/"]')].map(a => {
     const m = a.getAttribute('href').match(/\/rooms\/(\d+)/); if(!m) return;
     const c = a.closest('div[class*="card"]');
     return {id:m[1], t:(c.innerText||'')};
   })
   ```
   Dedupe by id. `c` may be null for some DOM shapes — fall back to
   `a.parentElement?.parentElement?.parentElement?.parentElement`.

3. **Paginate** by clicking the anchor whose `innerText` is the page number and whose
   href contains `cursor=`. Do NOT read cursor URLs from tool output — they get
   truncated. Click instead.

4. **Detail pages** — `curl` each listing to `/tmp/ab_<id>.html` with the dates in
   the query string, in parallel threads. Then parse:
   - Room type + bathroom type: `"availabilityCalendarDescriptionItems":[...]` →
     `["Private room in home","1 bed","Dedicated bathroom"]`.
     **This is the authoritative private-bathroom field.** Titles are unreliable.
   - Coordinates: `"latitude":<float>` / `"longitude":<float>` (JSON-LD).
   - Rating/reviews: `"ratingValue"` / `"ratingCount"`.
   - Neighborhood: `"In <Area>, near the <X>"` (listing-highlights headline).
   - Transit: host description text with `localizedString` containing "min walk"/"Tube".

5. **Price** — the N-night total is NOT in the curl HTML. Two options:
   - **Browser (slow, one page per listing):** load the detail page and read
     `€NNN total` from the Booking Information block.
   - **Pricing API (fast, batch):** the persisted-query API works from inside the
     page context. Key + hash are both in the PDP HTML:
     - API key: `api_config.key` in the `layout-init` BootstrapData JSON
       (e.g. `"api_config":{"key":"d306zoyjsyarp7ifhu67rjxn52tv0t20","baseUrl":"/api"}`)
     - Persisted-query hash: `StaysPdpBookItQuery/<sha256>` — grab it from
       `performance.getEntriesByType('resource')` on any PDP.
     - Listing id must be base64 in `StayListing:<btoa(id)>` form.
     ```
     POST/GET /api/v3/StaysPdpBookItQuery/<hash>?operationName=StaysPdpBookItQuery
       &locale=en&currency=EUR&variables=<json>&extensions={"persistedQuery":{"version":1,"sha256Hash":"<hash>"}}
     headers: { 'x-airbnb-api-key': '<key>' }, credentials:'include'
     ```
     `variables` needs `dateRange{startDate,endDate}`, `guestCounts{numberOfAdults}`
     and the `includePdpMigrationBookIt*Fragment` flags.
     Response path: `data.node.pdpPresentation.bookIt.structuredDisplayPrice.primaryLine.accessibilityLabel`
     (= "€380 total") and `.explanationData.priceDetails[0].items` (= "3 nights x €126.65").
     The per-night figure here is the authoritative nightly rate — derive
     per-night by dividing total by nights.

## Bathroom classification
- Private/own: `Private attached bathroom`, `Dedicated bathroom`, `Private bathroom`.
- Reject: `Shared bathroom`, `Shared half bathroom`.
- `Entire ...` types always have their own `1 bath`.

## Entire-home filtering and host presence

When the user wants a dedicated rental with nobody else there, the room-type filter
is `room_types%5B%5D=Entire%20home%20apt` in the search URL. "Entire" is necessary
but not sufficient: a listing can still put the host or other guests on site.
Scan the description and the Safety & property panel for host-next-door, shared
kitchen/garden, communal areas, long-term guests in the house, and pets on
property. Full reject/accept signal list plus the whole multi-site workflow:
see the `travel-accommodation-search` skill (its Airbnb entire-place reference).

## Pitfalls
- `price_max` filters nightly price, not the 4-night total.
- Card prices can be "originally €X" strike-through values.
- Coordinates are jittered by Airbnb (~100-200 m) and some listings lack them.
- Google Maps/DLR/EH/Elizabeth-line travel time must be read from the listing
  text — do not guess commute minutes.
