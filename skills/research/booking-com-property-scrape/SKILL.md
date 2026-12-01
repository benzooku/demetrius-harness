---
name: booking-com-property-scrape
description: Use when scraping Booking.com listings and property pages.
---

# Booking.com scraping via browser

## Filter IDs (verified 2026-11)
The URL `nflt` values are **not** the same as the checkbox IDs shown on the page.

| Filter | `nflt` value | Notes |
|---|---|---|
| Private bathroom | `roomfacility=38` | `roomfacility=204` is **Key card access** — wrong filter, silently returns wrong results |
| Hotels | `ht_id=204` | |
| Apartments | `ht_id=201` | |
| Entire homes & apartments | `privacy_type=3` | |
| Review score 8+ | `review_score=80` | 90 = 9+, 70 = 7+ |
| Distance < 5 km | `distance=5000` | 1000 = <1 km, 3000 = <3 km |
| Price band | `price=EUR-<min>-<max>-1` | **Unreliable.** Often re-parsed into a wrong band. Prefer the budget slider in the DOM, or sort by price and filter yourself. |

Combine with `;` inside `nflt`, and always add `selected_currency=EUR`.

## Price extraction
Search-card `innerText` contains the **original** price first, then the current price.
Correct total for 4 nights = the **second** `€` value when two are present, else the first.
The `price` line can be `€ 704€ 639` (strikethrough + current) or `€ 677` (no discount).

## Sorting
`sort=price` in the URL is ignored. Sort must be set via the UI:
1. click `button` whose text contains `Sort by`
2. click the leaf element whose `textContent.trim()` is exactly `Price (lowest first)`

`sort=price_lowest` also does not work.

## Extracting result cards
`[data-testid="property-card"]` — each has `aria-label="<Name>, Property"`.
Direct property URL is in `c.querySelector('h3 a').href`; strip `&srpvid=...` onward.
Distance: `/([\d.]+) km from (downtown|London)/`. Neighborhood: `/\n([A-Z][^\n]*?), London/`.

## Verifying a property
Open `https://www.booking.com/hotel/gb/<slug>.html?checkin=...&checkout=...&group_adults=2&no_rooms=1&group_children=0&selected_currency=EUR`
and read `table tr` innerText. Room rows contain the decisive evidence:
`Sleeps: 2 adults` + `Attached bathroom` / `Private bathroom`.
Also read the "About this property" paragraph — hotels often state bathroom type there
(e.g. "All rooms have ... an private bathroom with shower"; St Athans has *both* shared
and en-suite rooms, so the room table must be checked, not the description).

## Chain filters

Budget chains are selectable by id: `nflt=chaincode%3D<id>` — Premier Inn 1396,
Travelodge 1883, ibis 1053, Holiday Inn Express 2301, Holiday Inn 1072. Combine
with `roomfacility=38` for a private bathroom.

**Use `chaincode=`, not `chain_id=`.** With `chain_id=1053` (ibis) the result
list surfaced a TSA serviced apartment; with `chaincode=2301` (Holiday Inn
Express) it correctly returned only HIX properties. `chain_id` appears to
resolve to a different chain namespace.

**Booking.com's result list does not render under headless Playwright** — zero
`[data-testid="property-card"]` elements even after a full `domcontentloaded`
wait. Use the Hermes browser tool for Booking.com searches. Playwright works
fine for the chains' own booking engines, which is where the real prices are
anyway.

**Price budget chains from the brand's own site, not from Booking.com.** The
chains' own booking engines returned consistently lower rates for the same room
and dates in every comparison. Use Booking.com as the fallback and for the
review score. Extraction recipes for Premier Inn, Travelodge, IHG and Accor
(ibis) pages: see the `travel-accommodation-search` skill (its chain-hotel
reference).

## Transit time, not distance

Booking.com shows a distance in km from "downtown London". That is not a
commute. If the user's limit is expressed in minutes, route the property
door-to-door with a transit planner (TfL Journey Planner, Google Maps) instead
of quoting the km figure. See `references/transit-routing.md` in the
`travel-accommodation-search` skill.

## London pricing reality (Dec 2026, checked in)
Inside 5 km with 8+ score, the floor for a private room for 2 is ~€640/4 nights.
To hit ~€100/night you must go 6-10 km out (Kilburn, Streatham, Wimbledon, Wandsworth).
Always report both tiers and let the user trade budget against centrality.
