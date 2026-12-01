# Measuring real transit time to the city centre

Straight-line km from the centre is not a commute. A Zone 3 hotel can be 12 km
away and either 15 minutes or 55 minutes door to door depending on the line and
the walk at the far end. If the user's constraint is expressed in minutes
("not more than 30 minutes"), measure minutes with a router.

## Step 1: pin the centre anchor, and say so

"Centre" is ambiguous and the choice changes which properties qualify. Decide
one anchor, state it explicitly with its coordinates, and check whether the
answer changes materially for a second anchor.

London example: Charing Cross `51.50811,-0.12476` (Trafalgar Square /
Hesperus), Oxford Circus `51.51521,-0.14151`, Westminster
`51.50054,-0.12479`.

The trap: Charing Cross is the Northern line's own hub, so **Northern and
Southeastern stations look artificially good to it and bad to Oxford Circus**,
while District / Bakerloo / Victoria / Jubilee stations look the opposite.
One example measured: Studio Luxe on Chudleigh D was 27 min to Charing Cross
and 49 min to Oxford Circus. The same property either passes or fails
depending on the anchor, so the anchor is a user-facing decision, not an
internal detail.

If the user asks "what did you use as city centre", they are auditing your
assumption. Answer with the anchor, its coordinates, and the router you used.

## Step 2: TfL Journey Planner (no API key needed)

The workhorse for London. GET, JSON, tolerant of postcode origins:

```
https://api.tfl.gov.uk/Journey/JourneyResults/{FROM}/to/{TO}?timeIs=Departing&journeyPreference=LeastTime&mode=tube,dlr,overground,national-rail,bus
```

- `{FROM}`: postcode with `%20` for the space (`W3%206UU`), or `lat,lon`.
- `{TO}`: **street-level coordinates, NOT a station stop ID.**
- `mode=` accepts a comma list. `bus` alone works; omitting modes drops routes.
- `journeys[0].duration` is the total including all walking.
- `journeys[0].legs[]` each have `instruction.summary` ("Walk to X Station",
  "Central line to Tottenham Court Road") and `duration`. This gives you the
  route for the table plus the walk/ride split.

### The station-ID trap

Routing to the stop ID (e.g. `940GZZLUCHX` for Charing Cross) ends the journey
**at the platform**. Routing to the street coordinates adds the exit walk, which
at a deep interchange is 7-9 minutes. Measured: Regent's Park to Charing Cross
was 23 min to the stop ID and 32 min to the coordinates. Always route to
coordinates.

### Other TfL gotchas

- **`walkingSpeed=Normal` returns HTTP 400** (`ApiArgumentException`). Omit the
  parameter entirely.
- Some postcodes return `journeys: []` or a disambiguation stub. Retry with a
  `lat,lon` origin from Nominatim instead of the postcode.
- Occasional HTTP 429 or 502. Back off and retry; the same query that failed
  usually succeeds a few seconds later.
- `timeIs=Departing` without a date gives "now". Use a weekday morning time if
  you want a representative commute, and say what you used.

## Step 3: Google Maps transit via headless Playwright

Use as an independent second opinion. Playwright + chromium is installed on this
host (`~/.local/bin/playwright`, chromium-1234 etc.), with
`python3 -c "import playwright"` available.

The URL encodes the departure time as an epoch in the trailing `!8j{EP}` param.
Pick EP so it renders as the weekday-morning time you want (the value is
interpreted in the browser's local timezone):

```
https://www.google.com/maps/dir/{LAT},{LON}/{DLAT},{DLON}/@51.545,-0.209,13z/data=!3m1!4b1!4m18!4m17!1m5!1m1!1s0x0:0x0!2m2!1d{DLON}!2d{DLAT}!1m5!1m1!1s0x0:0x0!2m2!1d{LON}!2d{LAT}!3m6e0!7e2!8j{EP}!3e3
```

Read the result from the page with JS: collect `div[role="button"], button`
whose innerText matches `/\d+\s*min/` and `/(AM|PM)/`. The first match is the
recommended route; the rest are alternatives. The innerText also contains the
line names, e.g. `42 min\n10:01 AM (Thursday)—10:43 AM\n Bakerloo`.

A cookie consent banner appears on first load. Click `Reject all` /
`Accept all` before extracting, otherwise the body text is the banner.

## Step 4: cross-check and take the conservative value

Route every property with at least two independent routers and report the
**maximum**. Disagreement of 5-15 minutes between routers is normal, not a bug:
one may pick a bus+rail combo the other ignores, and they treat interchange
walks differently. The max is the honest worst case for a user who wants to be
in the centre within a time budget.

Where a third source gives you the leg-by-leg breakdown (walk to station, ride
minutes, final walk at the centre), it is worth having: the final walk at the
centre is what the stop-ID routing hides, and it is 4-17 minutes depending on
the station.

### Re-measure everything you only routed to a stop ID

If an early pass routed to a station stop ID, those numbers are optimistic by
7-9 minutes and the affected candidates are the ones nearest the centre, so
they are exactly the ones that flip the pass/fail line. Re-route every one of
them to street-level coordinates before compiling the final table. In one
session this moved the best-value pick from 27 to 32 minutes against Oxford
Circus and dropped four candidates out of the 30-minute set entirely.

### Route from the property's own coordinates, not from its name

A chain's name is not its location. "Travelodge London Ealing" sits in
Northfields; measured door-to-door was 49 minutes, not the ~25 its nearest
station note implied. Use the property's own postcode or lat/lon from the
chain's page, and if the postcode geocodes to a street that does not obviously
match the property, resolve the address instead of trusting either.

### A postcode that returns no journey is not a dead property

`journeys: []` or a disambiguation stub means the router could not place that
origin, not that the property is unreachable. Retry with a `lat,lon` origin
from Nominatim or Overpass - several postcodes that failed on the first pass
resolved fine on the second.

## Measuring the walk to the nearest station

Separate from the commute to the centre, the user often caps the walk to the
station ("I don't want to walk 10-15 minutes to the next subway station"). That
is its own measurement and needs its own router.

**Straight-line OSM distance understates the walk badly.** A 0,57 km straight
line is not a 1,2-minute walk: OSM ways are centrelines, so a foot route along
real pavements is longer than the crow-flies distance by 20-40%.

**Foot-route it, and check the profile.** The OSRM public instance
(`router.project-osrm.org`) ignores a `/foot/` path segment and serves the
**driving** profile, which produced "1 min to West Brompton" for what is
actually a 21 km/h sprint and a 3,5-minute walk in reality. Validate the pace:
a walking route should land at roughly 4-5 km/h. If your minutes imply more
than ~6 km/h, you routed by car.

To build the walk time:

- Fetch the candidate's lat/lon, then query OSRM with the foot profile
  (`/route/v1/foot/<lon>,<lat>;<lon2>,<lat2>?overview=false`), or
- Use the first walking leg of the TfL journey (see below), which is already
  routed along pavements by TfL's own pedestrian network.

Prefer the TfL first-leg figure where a journey exists, since it is the same
router that produces the commute number, so the walk and the ride stay
consistent with each other.

### Filter junk station nodes

Nearest-station lookups over OSM return platforms, station entrances, lifts and
staircases as separate nodes, and these get picked as "the nearest station"
with nonsense names. Filter nodes whose name matches
`lift|stairs|escalator|entrance|exit|platform` and keep only the real station
nodes. Also sanity-check the result against the property's neighbourhood: a
station in a different town is a geocoding miss, not a match.

## Geocoding helpers

- **Nominatim** for postcode/address to lat/lon:
  `https://nominatim.openstreetmap.org/search?q=<query>&format=json&limit=1`
  Send a real `User-Agent`. Roughly one request per second.
- **Overpass API** for precise hotel coordinates by name, and for the nearest
  station list to a point:
  `POST https://overpass-api.de/api/interpreter` with
  `data=[out:json];(node["tourism"="hotel"](bbox);...);out center;`
  Send the body as form data, not a query param.

## Presenting the result

Give the transit minutes as a range or as the conservative figure, and state:
the anchor point and its coordinates, the routers used, whether the number is
door-to-door, and that it was measured rather than estimated. If the user set a
hard minute limit, show which candidates pass and which fail, and by how much.

**Split the final table on the user's minute limit rather than presenting one
sorted list.** Give the passing set first and on its own, then the near misses
with their actual minutes. A table that silently mixes 20-minute and
50-minute commutes pushes the filtering work back onto the user.

Never present a straight-line distance next to a transit-minute column as if
they were the same kind of number.
