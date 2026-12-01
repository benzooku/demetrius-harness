# check24.de scraping

## Which domain works

`https://www.check24.de/hotel-london/` and `https://hotel.check24.de/hotel-london/`
return 404. The working host is **`hotels.check24.de`**.

Search URL (city slug is opaque, find it once and reuse):

```
https://hotels.check24.de/accommodations/<city-slug>?locationName=<City>%2C+<Country>&checkinDate=YYYY-MM-DD&checkoutDate=YYYY-MM-DD&occupancy=%5BA%7CA%5D
```

`occupancy=%5BA%7CA%5D` is `[A|A]` — one room, one adult each side.

Property URL (prices are for the whole stay):

```
https://hotels.check24.de/accommodation/<property-slug>?occupancy=%5BA%7CA%5D&checkinDate=YYYY-MM-DD&checkoutDate=YYYY-MM-DD[&searchId=...]
```

## Filter params that work in the URL

| Filter | Param |
|---|---|
| Guest rating 8+ | `filters=rating_8plus` |
| Distance < 5 km | `filters=distance_from_center_lt5km` |
| Distance < 10 km | `filters=distance_from_center_lt10km` |
| Property type | `filters=accommodation_type_guesthouse`, `accommodation_type_bed_and_breakfast`, `accommodation_type_aparthotel`, `accommodation_type_apartment`, `accommodation_type_holiday_home` |
| Sort by price ascending | `sorting=priceLowestFirst` |

Combine multiple filters with `|`: `filters=rating_8plus|distance_from_center_lt10km`.

**The price slider has no URL param.** Sort ascending by price and filter yourself
if you need a cap.

Holiday apartments live on a separate host, `ferienwohnung.check24.de`:

```
https://ferienwohnung.check24.de/geo/<City>/<lat>/<lon>/r10/<checkin>/<checkout>/%5BA%7CA%5D?zoom=11&sortBy=price_asc
&dynamicFilters=filters%255Bhomesfacilities%255D%3Dprivate_bathroom%26filters%255Bratings%255D%3D8
```

## Prices are totals, not nightly rates

A card showing `270,01 €` for three nights means €90/night. Divide by the night
count before putting it in a nightly column.

## The headline rating hides the real quality signal

check24 publishes a guest rating on a **0-10** scale, and next to it a set of
per-aspect guest sub-scores on the same 0-10 scale: `Zimmer` (room),
`Sauberkeit` (cleanliness), `Service`, `Lage` (location), `Essen & Trinken`
(food and drink), `Ausstattung` (facilities), `Nachhaltigkeit`.

The German headline words map onto the scale: `Enttäuschend` sits at the bottom
(around 4,5), `Befriedigend` around 6,2-6,3, `Gut` around 7,2, `Sehr gut`
around 8,0-8,4.

These sub-scores are worth more than the headline and they are what separates
otherwise similar properties:

| Property | Headline | Zimmer | Sauberkeit | Service |
|---|---|---|---|---|
| The Commongate Hotels | 7,2 | 6,7 | 7,5 | **9,6** |
| Pelican London Hotel | 8,0 | 6,9 | 6,7 | 8,3 |
| Studio 48B | 6,3 | 5,0 | 3,8 | 5,0 |
| Citystay Hotel | 6,2 | 2,4 | 2,8 | 4,9 |

A headline-only ranking rated Pelican above Commongate and put Citystay near
the top on transit. On the sub-scores, Commongate is the best-run property in
the set and Citystay is the worst (three beds crammed into one room, worn
carpet, pedestal basin). **Always read the aspect scores and use them for the
quality term.**

The scores live in the page's rating panel, rendered as `Label` then the number.
They appear only once the panel is in the DOM, so read them from the rendered
property page rather than from a search card.

## The `.data` loader endpoint carries the same data, unrendered

```
https://hotels.check24.de/accommodation/<slug>.data?checkinDate=YYYY-MM-DD&checkoutDate=YYYY-MM-DD&occupancy=%5BA%7CA%5D
```

**All three params are required.** With `occupancy` missing the endpoint
returns a ~264-byte stub; the full payload is ~180 KB. If you get a stub,
check the query string before suspecting the endpoint.

**The response is a devalue-flattened payload, not plain JSON.** `json.loads`
SUCCEEDS but the result is a flat index table, not the nested structure you
expect — the real values live behind integer keys. Do not go looking for
`data["accommodation"]["priceComposition"]`; it is not there.

Two ways to read it, pick per need:

- **Regex the raw text** for the markers you need. Fastest for a yes/no check:
  - `"code","private_bathroom","Eigenes Badezimmer"` — the private-bathroom
    attribute on a room category
  - `"totalPrice"` inside `priceComposition` — the stay total
  - `"roomCategoriesFitting"` — the rooms that actually fit the party
- **Walk the flattened index** when you need a field's real value: the payload
  is a list where string entries are literals and integer entries are indices
  into that list. Resolve them with a small recursive walker.

The endpoint is a fast way to confirm the bathroom attribute and the price
without rendering the page, but the flattened format makes it brittle to parse
field-by-field, and the room-level price you quote still needs the rendered
room table. Use the rendered page when a specific room row is what you need
to quote — and use the rendered page as the cross-check on the `.data` total,
because a raw `totalPrice` hit can belong to a non-fitting room category.

## The list view lies about bathrooms

This is the main trap. check24's list shows a property's cheapest room, which can
be Gemeinschaftsbad (shared). The card does not flag it. Cheap-looking properties
like Alross Guest House, The Cozy Stays Lea Bridge House, City Gate Guest House,
Helen's Hotel and Palmers Lodge all had shared-bath rooms at the advertised price.

**Always open the property page and read the room table.** The decisive attribute
on the room row:
- own bathroom: `Eigenes Badezimmer`, `Doppelzimmer mit eigenem Bad`, `mit Bad`,
  `En-suite`
- shared: `Gemeinschaftsbad`, `Zugang zu einem Gemeinschaftsbad`

Also check the guest count on the room row. A room priced for 2 guests is not a
Family room priced for 4 with the same bathroom.

## Degraded property pages

Some property pages return "Diese Optionen bieten keinen Platz für Ihre ganze
Gruppe" instead of the room table. It is transient.

Recovery: refetch with a cache-buster and merge the room tables from several
fetches — the degraded response still contains some room rows.

```
https://hotels.check24.de/accommodation/<slug>?occupancy=%5BA%7CA%5D&checkinDate=...&checkoutDate=...&searchId=...&_=<random>
```

`searchId` matters: without it only one room type renders on the page. Pull it
from the search results page.

## Rejections to expect

Hostels (Prime Backpackers, Astor, St Christopher's, New Cross Inn), dorm-bed
prices masquerading as private rooms (Palmers Lodge: the "room" price is a
bed in a dorm), and properties where only the shared-bath room is available at
that price.

## Output shape

check24 list cards give: name, address, guest rating, review count, distance
mentions in the description text (these are distances to landmarks, not to the
centre, in km). The guest rating is out of 10 while Airbnb's is out of 5 —
normalize before ranking across sources.

## Deduplicate by accommodation ID

The same property appears twice in a harvest: once under its bare ID
(`019ab529cb6770ab8e1fdc2614a6b9c1`) and once under its slug
(`citystay-hotel-019ab529cb6770ab8e1fdc2614a6b9c1`). Dedupe on the ID embedded
in the slug, not on the bare ID or the name, or you will double-count and
inflate the apparent size of the candidate pool.

Also expect the ID form and the slug form to need separate fetches: the
`.data` endpoint and the rendered page both resolve from the slug form.
