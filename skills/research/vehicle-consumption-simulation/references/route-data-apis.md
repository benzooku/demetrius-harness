# Route data APIs for consumption simulation

Free, no-key sources that give real road geometry, grade and speed limits.

## OSRM: route geometry and distance

```
https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson&steps=true
```

Returns `routes[0].distance` (metres), `duration`, `geometry.coordinates` (GeoJSON lon/lat pairs) and
`legs[0].steps[]` with per-step distance and name.

- `steps` gives one giant step for a whole motorway, so it cannot be used to find the motorway/urban split.
  Classify by geometry instead, or by Valhalla `road_class`.
- The public demo server is fine for light use. Set a `User-Agent`.

## Valhalla: per-edge grade, speed limit, road class

`trace_attributes` on a trace of the OSRM polyline returns what a plain elevation API cannot:

```
POST https://valhalla1.openstreetmap.de/trace_attributes
{
  "shape": [{"lat": ..., "lon": ...}, ...],
  "costing": "auto",
  "filters": {"attributes": ["edge.length", "grade", "edge.speed"]}
}
```

Valhalla also has a point-to-point `route` endpoint, useful as a **second opinion** on an
OSRM distance:

```
https://valhalla1.openstreetmap.de/route?json={"locations":[{"lat":..,"lon":..},{"lat":..,"lon":..}],"costing":"auto","units":"kilometers"}
```

Returns `trip.summary.length` (km) and `trip.summary.time` (seconds). It answers 400 on
some requests when called in a tight loop: sleep 2 to 3 s between calls and retry with
backoff. Note its `shape` field is an **encoded polyline**, not a list of "lat,lon" strings;
decode before using it as coordinates.

Field quirks, each of which has cost time:

- **Do not send `shape_match`.** The endpoint rejects it with `error_code 445`
  ("Shape match algorithm specification in api request is incorrect") for every value tried.
  Omitting the key entirely works.
- `length` is in **kilometres** while OSRM distance is in **metres**. Normalize immediately.
- `speed_limit` is an **int** for posted limits and the **string** `"unlimited"` for unrestricted
  motorway. Compare types, not truthiness. A string where an int is expected throws; treating
  `unlimited` as a numeric cap silently freezes the fast scenarios.
- `weighted_grade` is noisy on short edges (values above 100 percent appear on ramp fragments).
  Aggregate edge grades into a length-weighted mean over a rolling window of about 500 m to
  either side before using them.
- `road_class` contains `motorway` and `trunk` for the fast road; use it to split the route.
- `mean_elevation` exists but inherits the same void-fill problems as external DEMs.

Trace points every 100 to 200 m are plenty. Send the response to a file and parse it, because
the payload can contain raw control characters that break naive stdout handling.

## Validating a routed distance before you build on it

A router distance is a measurement, but it is still a measurement that can be wrong in
three ways: it silently took a ferry you did not want, it picked a corridor that does not
exist on the ground, or the map data is simply missing and it straight-lined the gap.
Cheap tests that catch all three:

**Great-circle ratio.** Compute the straight-line distance between the leg's two endpoints
and divide the routed distance by it. On real roads the ratio lands roughly in the 1.15 to
2.0 band. Below ~1.15 the router found a shorter-than-possible path and the leg is wrong.
Above ~3.5 it wandered, and you should check the alignment rather than accept the number.

```
gc_km = 2 * 6371 * asin(sqrt(
    sin(dlat/2)**2 + cos(lat1)*cos(lat2)*sin(dlon/2)**2))
ratio = routed_km / gc_km
```

A ratio that looks wrong is often a **real and interesting fact, not a router bug**. A leg
that appears impossibly short may be short because the real route is a mountain pass
corridor that a straight line cuts across, and a second router agreeing on it confirms
the map rather than the geometry. To confirm independently, split the leg at a midpoint
waypoint and route both halves: if the two halves sum to the direct figure, the route is
genuinely that short.

**Two engines on the load-bearing leg.** OSRM and Valhalla use the same OpenStreetMap
data, so agreement between them catches engine quirks but not shared data errors. It is
still the cheapest way to catch a routing-engine artifact, and it is worth running on the
one or two legs the answer actually turns on rather than on every leg of a long route.

**OSRM duration is a free speed-limit model.** `duration` comes back in free-flow time at
posted limits, so `distance / duration` on a leg is a blended speed that already accounts
for the road mix. Summing routed kilometres and durations across legs gives a blended
average for the whole route with no extra modelling, and it is the right input for a
"how long will this take" question.

## Sea legs and other gaps no car can cross

Routing engines have no data over water, so a coastal or transoceanic leg has to be
modelled by hand: a carrier or ferry line, its distance (great-circle times roughly 1.25
for a real sailing route), a service speed of about 19 knots (35 km/h), and port time on
both ends. Port queues and freight scheduling routinely add more days than the sailing
itself, so budget several days of slack per sea leg.

Check whether the crossing is legally possible for the vehicle, not just physically
possible. Vehicle ferries exist on some straits that have no scheduled service for private
cars, and a land gap may have no road at all, in which case the vehicle ships as freight
on a commercial vessel and the people travel separately.

## Nominatim: confirming the corridor

```
https://nominatim.openstreetmap.org/reverse?format=json&zoom=14&lon={lon}&lat={lat}
```

Reverse-geocode a point every 10 km. This catches a router choosing an unexpected alignment
and confirms the motorway/urban split. Always set a `User-Agent`; the public instance rate-limits
hard.

## Elevation: verify before trusting

opentopodata (`https://api.opentopodata.org/v1/{dataset}?locations={lat},{lon}`) with datasets
`srtm30m`, `srtm90m`, `mapzen`, `aster30m`:

- Free tier is per-second rate limited. Chunk to 100 locations and sleep between chunks.
- **Values can be void-filled.** `srtm30m` returned 151 m for a location whose true elevation is
  about 490 m. Check a landmark of known elevation before trusting the dataset, and if it is
  wrong, prefer Valhalla's own per-edge grade.
- `open-elevation.com` has the same void problem in the same regions.

AWS terrain tiles (`https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png`) are
higher quality, but the PNG is 8-bit RGB with terrarium encoding
`(R*256 + G + B + I) * 0.01 - 32768`, and hand-rolled decoders are easy to get subtly wrong.
Use PIL if it is installed.
