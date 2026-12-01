# Chain hotel sites: Premier Inn, Travelodge, ibis

Price budget chains from their **own booking engines**, not from OTAs. For the same
room and dates the brand's own site was consistently cheaper than Booking.com and
check24.

## Premier Inn

URL pattern (all params matter, the rate is only returned with the date block):

```
https://www.premierinn.com/gb/en/hotels/england/greater-london/<slug>.html?ARRdd=11&ARRmm=12&ARRyyyy=2026&NIGHTS=3&ROOMS=1&ADULT1=2&CHILD1=0&COT1=0&INTTYP1=DB&BRAND=PI
```

`ARRdd`/`ARRmm`/`ARRyyyy` = check-in, `NIGHTS` = nights, `ADULT1` = adults in
room 1, `INTTYP1=DB` = double.

Data lives in JSON-LD on the page:

- room offers: `"@type":["HotelRoom","Product"],"name":"<room type>"` then
  `"price":<number>` nearby. Min price per room type.
- `"numberOfReviews"`, `"ratingValue"`, `"hotelCode"`, `"address"`,
  `"addressLocality"`, `"postalCode"`
- `"transportInformation"` — array with the nearest stations and distances
- `"latitude"` / `"longitude"` for centre distance

Room descriptions mention the en-suite ("powerful shower", "en-suite shower
room"). Premier Inn's own rooms all have a bathroom; the brand also sells
"room with shared bathroom" in some older properties, so confirm the quoted room
type is a Premier Inn / Premier Plus room, not the shared-bath product.

### Get the real 3-night total from the Apollo state

The visible price block is rendered client-side, so a plain HTTP fetch of the
page shows no rates. The rates are in the Next.js dehydrated Apollo state, under
the query key `hotelAvailability`, in `__NEXT_DATA__.props.pageProps.dehydratedState.queries[]`.
Each entry in `roomRates[]` carries a `ratePlanCode` and a
`roomPriceBreakdown` with `totalNetAmount` (the stay total) and `dailyPrices[]`
(per night):

```
"ratePlanCode":"FLEXRATE", ... "roomPriceBreakdown":{"totalNetAmount":320,
"totalRoomNetAmount":320,"currencyCode":"GBP","effectiveRateAmount":320,
"dailyPrices":[{"date":"2026-12-11","netPrice":103,...},{"date":"2026-12-12",
"netPrice":154,...},{"date":"2026-12-13","netPrice":63,...}]}
```

Three rate plans come back: `FLEXRATE` (free cancellation, dearest),
`SEMIFLEX`, and `STANDARD` (cheapest, non-refundable). Quote FLEXRATE as the
bookable price and mention the STANDARD price as the cheaper non-refundable
option — the gap is typically 15-20%.

The `totalNetAmount` must equal the sum of `dailyPrices[].netPrice`. If it does
not, you grabbed the wrong rate plan or the wrong property.

The state is embedded as escaped JSON, so regex the raw source rather than
trying to `json.loads` the whole document.

**Keep the `london-` prefix in the slug.** The URL is
`.../greater-london/london/london-wembley-park.html` — the property slug
repeats the `london-` prefix. Stripping it yields a 404-shaped page that still
returns HTML, which silently yields no rates and no rating. The same applies
to the slug prefix itself: the path segment is `london-<area>-<name>`, so
`Premier Inn London Wembley Park` becomes `london-wembley-park`, not
`wembley-park`. Verify by asserting the page's own `hotelCode` matches the
property you asked for — a mismatched slug can return a DIFFERENT property's
rates without erroring.

**Playwright against premierinn.com fails with `net::ERR_HTTP2_PROTOCOL_ERROR`
on rapid page loads.** Two things make it work anyway: fetch with
`curl --http1.1` (rates are in the HTML source), and when you must use
Playwright, disable HTTP/2 in the browser launch args and load pages
sequentially with a delay — parallel page loads trigger the error.

## Travelodge

URL pattern:

```
https://www.travelodge.co.uk/hotels/<id>/<City>-<name>-hotel?checkIn=DD/MM/YYYY&checkOut=DD/MM/YYYY&rooms[0][adults]=2&rooms[0][children]=0
```

Per-room rates are in a `rateBreakdown` JSON blob on the page:
nightly prices, exact room type (`Standard Double Room`, `Double SuperRoom`,
`Standard Twin Room`), a `suitableFor` occupancy string, and the room description.
The description states "Ensuite bathroom with shower" — that string is the
en-suite evidence.

Match a room to the guest count via `suitableFor` (`2 Adults`), then take the
cheapest room whose description says en-suite.

**Travelodge's exact rating is in JSON-LD, and it is not what the visible badge
shows.** The badge rounds; the JSON-LD `aggregateRating.ratingValue` does not
(one property read 4,5 as a badge and 4,6 in JSON-LD). Read the JSON-LD value
and the `ratingCount` from the same block, and convert 0-5 to 0-10 by x2.

**Travelodge room photos are brand-standard.** The same `media.travelodge.co.uk`
images are reused across every property of the chain, so judging one property's
gallery tells you the room quality for all of them. Filter the page's image
URLs for `Room|Bedroom|Double|Twin|Refit|Zebrano` — the other image hits are
TripAdvisor badges and amenity icons, not rooms.

## Currency

Chain sites quote GBP. Convert with a rate API (Frankfurter:
`https://api.frankfurt.app/latest?from=GBP&to=EUR`) and state the rate used.

## Booking.com chain codes, when you need the OTA view

`nflt=chain_id%3D<id>`:

| Chain | id |
|---|---|
| Premier Inn | 1396 |
| Travelodge | 1883 |
| ibis | 1053 |
| Holiday Inn Express | 2301 |
| Holiday Inn | 1072 |

Combine with `roomfacility=38` for private bathroom.

## Rating pitfalls

**Every rating on a chain site is 0-5, and it lives in JSON-LD.**
`"aggregateRating":{"@type":"AggregateRating","ratingValue":"4.2","bestRating":"5","ratingCount":3892}`
gives the guest rating and the review count in one block. Multiply by 2 to put
it on the same 0-10 scale as check24 and Booking.com before comparing.

The bad numbers (1.0, 2.0, 3.0 next to thousands of reviews) come from grabbing
the wrong element, not from the site being broken. The rating is **not** the
`ratingValue` inside a single review's `reviewRating` object, which appears many
times and carries the individual reviewer's score. Anchor on the
`aggregateRating` block specifically, and read `ratingCount` alongside
`ratingValue` so a mismatched pair is visible.

If a chain page's rating still looks wrong, re-read the JSON-LD rather than
discarding the property: a wrong parse is a bug in your selector, not evidence
that the brand cannot be rated. Falling back to "the brand is a brand bet"
throws away real evidence and hides genuinely different properties.

**Per-aspect scores beat the headline.** The same pages carry TripAdvisor
aspect scores as `ss4.5.svg` images sitting next to the aspect labels
(Location, Sleep Quality, Rooms, Service, Value, Cleanliness). These are the
chain-site equivalent of check24's Zimmer/Sauberkeit and separate properties
with identical headlines: one Premier Inn at 4,4/5 had Rooms 4,5 / Clean 4,5
while another at 4,2/5 had Rooms 4,0 / Clean 4,5, and a 3,7/5 property had
Rooms 4,0 / Clean 4,0. Use them for the quality term and keep the headline as
a tiebreak.

Travelodge ratings sit in the 3,9-4,6 band and are the same 0-5 TripAdvisor
scale. A Travelodge is a functional room, not a memorable one, and the listing
should say so.

## Scrape the FULL property inventory, not a filtered subset

A chain has 60-90 London properties. If you build the URL list by filtering a
directory by distance or by "properties that look interesting", you silently
drop candidates, and the winners can live in the part you skipped. A separate
scrape of the same chain found 27 London Travelodges a radius-filtered scrape
had never requested, and four of them qualified on commute time while being
cheaper than anything the first pass surfaced - including the best overall
pick.

Enumerate every property the brand lists, price all of them, then filter. If the
brand's own list page paginates or hides entries behind a filter, walk it
property by property rather than trusting a filtered list.

Two properties of the same chain can have near-identical names and differ only
by hotel id (Travelodge `London-Docklands` id 45 vs `London-Docklands-Central`
id 697). **Key on the numeric hotel id, never on the name** - name-keyed
lookups collide and you will merge two properties into one candidate.

## Reconcile two independent scrapes of the same source

If two passes over the same chain exist (your scrape and a child's, or two
runs), diff them property by property and treat every disagreement as a bug in
one of them until proven otherwise. In one session 49 of 50 overlapping Travelodge
prices matched to the penny and the single disagreement was a bug in the local
scrape, not the child's: a `Standard Double Room` whose £34.99 figure was a
per-night rate from a differently-named sibling property had been recorded as a
three-night total, producing a nonsense €42 stay.

Cheap validation for any per-night rate: the site's own rate breakdown carries a
nightly array, so **the total must equal the sum of the nights**. When it does
not, you grabbed the wrong element or the wrong property.

## Premier Inn: some slugs are not hotel pages

A slug list harvested from the site contains area/landing pages
(`london/notting-hill`, `london/soho`, `london/camden`, ...) that return
something other than a property. Worse, a mangled fetch can return **another
hotel's page** entirely, which would silently attribute property A's price and
rating to property B. After scraping, verify each record's own name, address
and postcode against the property you asked for, and re-fetch any record whose
fields do not belong to it.

## Distance and transport

Neither site gives a journey time to the centre. They give nearest-station names
and distances. Do **not** stop at straight-line km: see
`references/transit-routing.md` for real door-to-door routing with TfL and
Google Maps, and for how to pick and state the centre anchor.

## Holiday Inn Express / Holiday Inn (IHG)

IHG's own availability endpoint is reachable and cheap, but its price field is
misleading.

```
POST https://apis.ihg.com/availability/v3/hotels/offers
headers: X-IHG-API-KEY: hsL8GAAz7drdIbEjBCejdA1Ud2MVhxoo, ihg-language: en,
         Origin: https://www.ihg.com, Referer: https://www.ihg.com/
body: {"products":[{"productCode":"SR","guestCounts":[{"otaCode":"AQC10","count":2}],
        "startDate":"2026-12-11","endDate":"2026-12-14","quantity":1}],
       "startDate":"2026-12-11","endDate":"2026-12-14","hotelMnemonics":["LONVE"],
       "options":{"returnAdditionalRatePlanDescriptions":true}}
```

### Get the real stay total: add `?fieldset=rateDetails`

The summary response `hotels[0].lowestCashOnlyCost.baseAmount` is a **NIGHTLY
rate, not the stay total** - it barely moves between a 1-night, 3-night and
7-night request. **Do not multiply it by the night count**: nightly rates differ
per night (weekends cost more), so that gives a wrong total. Measured for
Holiday Inn Express Victoria, 11-14 Dec: the summary reported £194.37, x3 =
£583, but the true total was £837.11 (£299.73 Fri + £387.03 Sat + £150.35 Sun).

Ask for the per-night breakdown instead:

```
POST https://apis.ihg.com/availability/v3/hotels/offers?fieldset=rateDetails
```

Same headers and body as above. This returns the rate plan with the per-night
base amounts and the real total. Sum the nights, then add VAT if the breakdown
splits it out.

Only `productCode` `SR` returns data; other codes return `CLOSED`. Other codes
return HTTP 422 sometimes, which is transient - retry with backoff.

`availabilityStatus: "CLOSED"` is a genuine property closure, not a scraping
artifact - it comes back for every date range with a `CRS_50013 "Closed
restriction on property"` warning. Do not re-run those, drop them.

Hotel detail pages (`https://www.ihg.com/holidayinnexpress/hotels/gb/en/london/<code>/hoteldetail`)
carry JSON-LD with `ratingValue`, `ratingCount`, `latitude`, `longitude`,
`streetAddress`, `postalCode`. Use the `hotelMnemonics` code as the path
segment, lowercase.

## ibis / ibis budget / ibis Styles (Accor)

There is no usable public rate endpoint: `https://api.accor.com/bff/v1/graphql`
returns 401 without the app's auth headers, and replaying a captured request
body still 401s. Use a headless browser instead.

### Get the hotel list

`https://all.accor.com/hotel/<CODE>/index.en.shtml` pages, and the London
destination page, carry JSON-LD `ListItem` entries with `url`, `name`,
`aggregateRating` (`ratingValue`, `reviewCount`), `geo` lat/lon and
`postalCode`. Codes seen: 7943 ibis London Blackfriars, A070 ibis London
Canning Town, 8033 ibis budget London Whitechapel, 5011 ibis London City
Shoreditch, 7465 ibis Styles London Southwark, B1C5 ibis Styles Gloucester Road.

### Get the price

```
https://all.accor.com/booking/en/accor/hotel/<CODE>?compositions=1&dateIn=2026-12-11&dateOut=2026-12-14&nights=3&hideWDR=false
```

Rendered with Playwright; the body text contains `Public rate from EUR 781.98`
and `Member rate GBP ...`. Extract with a loose regex like
`Public rate[^EUR]{0,20}[EUR]\s?([\d,.]+)` - the currency symbol sits between
the words and the number, and it varies with locale.

**The rendered currency is EUR regardless of locale.** Treating that number as
GBP inflated every figure by ~19%. Cross-check against Booking.com's 3-night
EUR total: Accor showed EUR 781.98 for ibis Blackfriars, Booking.com showed
EUR 783 for the same stay. Always confirm the currency before converting.

The Accor booking page also shows the **member rate** next to the public rate.
For the same room the member rate is typically 10% below public. Quote the
public rate to the user (they are not enrolled) but note the member rate
exists, and note that the Accor GraphQL endpoint rejects a request without a
session `clientId` cookie, so the browser path is the reliable one.

**Not every ibis room type is a plain double.** The public rate for `ibis
budget` Whitechapel for the dates in question was a *Triple Nest* room with a
pull-down single bed, because no 2-adult double was left. Read the
`accommodation.name` in the offer and name the room type you actually get;
"ibis budget" in a headline implies a small double, and it may be a triple.

### ibis budget rooms

`ibis budget` and `ibis Styles` rooms are compact; the bed is often against the
wall and the "Room with 1 double bed" is frequently the only bookable type.
That is still a valid private room with its own bathroom, but say plainly that
it is a boxed room rather than a normal double.

## Booking.com chain filter parameter

Use `nflt=chaincode%3D<id>%3Broomfacility%3D38`. In practice `chain_id=`
returned properties from the wrong chain (ibis `1053` surfaced a TSA apartment),
while `chaincode=` returned the right brand. Private bathroom is
`roomfacility=38`; `204` is key-card access, not a bathroom.

**The URL filter does not give you the brand's full property list, and the
brand is wider than the brand name.** Two separate traps:

- **A chaincode filter returns only what fits the current page.** Adding
  `&page=2` to a filtered URL silently returns page 1 again. To page through a
  filtered brand, you must click the real "Next page" control or re-drive the
  search, not edit the URL.
- **The brand code covers the whole corporate group, not one brand label.**
  Filtering to Premier Inn also returns `hub London` properties and other
  group brands. That is useful coverage, but you must separate them before
  presenting: a `hub` room is a smaller room product and its rating is not
  comparable to a full-size property's without saying so.

**The URL filter also fails silently.** It can return the brand's properties
with the filter ignored, or with a different chain. Verify the filter took
effect by checking that every returned card's name actually contains the
brand token you filtered for, and by checking the result count against what
the brand's own site lists. If the counts disagree, the filter is not applied
— not that the brand has fewer properties.

**Prefer the brand's own site for the rating.** Booking's guest score and the
brand's JSON-LD `aggregateRating` can disagree, and the brand's value is the
one the chain itself publishes with its own review count.

Booking.com's result list does not render under plain Playwright (zero
`[data-testid="property-card"]` elements). Use the Hermes browser tool for
Booking.com searches, and Playwright for the chain's own site.
