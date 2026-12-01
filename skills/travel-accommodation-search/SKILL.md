---
name: travel-accommodation-search
description: Use when ranking lodging across booking sites for a trip.
version: 1
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [travel, lodging, scraping, research]
    related_skills: [airbnb-listing-scrape, booking-com-property-scrape]
---

# Travel accommodation search

Find lodging across several booking sites, verify the user's hard constraints on the
exact bookable unit, merge everything into ONE ranked list, and present it so the
user can book without searching again.

## When to use

- The user asks for a hotel, apartment, room or rental for specific travel dates
  and a location, with a budget.
- The request names one or more booking sites to check (Airbnb, Booking.com,
  check24, a hotel chain, hotel.de, ...).
- The request has hard filters on room type, bathroom, or who else is in the
  property, and wants a short ranked list with direct links.

Do not use for a general "what to do in this city" question or for a flight
search. For a full trip plan (itinerary, food, weather, budget) use the
`city-trip-planning` skill; use this one when the request is rooms.

## Step 0: pin the constraint set

Separate the user's constraints into two lists before touching a site. Getting this
split wrong wastes a full scrape on candidates that were never eligible.

**Hard constraints** (a candidate failing any of these is dropped, no exceptions):
own bathroom, no shared dorm, no other guests present, room type the user accepts,
nights/guests/count match.

**Soft constraints** (ranking inputs, not filters): distance to centre, rating,
review count, price, cosiness, proximity to transport.

Write the hard list into the dispatch prompt verbatim. A subagent that guesses the
filter will happily return a shared-bath listing in the results.

**Pin the "city centre" anchor too — and confirm it with the user.** If the
user expresses distance as minutes ("not more than 30 minutes"), that is a hard
constraint and needs a concrete destination: name the anchor point and its
coordinates in the dispatch, and require the child to route door-to-door rather
than report straight-line km. See `references/transit-routing.md`.

Anchors are not interchangeable, so state yours in the output and check the
result against a second anchor before presenting it. But do not leave the user
to discover the choice in the results table: when the constraint is expressed in
minutes, name the anchor you used and the alternative you checked, and flag
which candidates change status between them. A single candidate can pass one
anchor and fail another by a 20-minute margin, and that is a user-facing
decision, not an internal detail.

## Step 1: split the work by site and dispatch in parallel

One subagent per site family. Give each one: the exact dates, guest count, the hard
constraints, the price tiers to fill, and the output columns. Include the site
technique you already know (see References) so the child does not rediscover the
URL patterns and burn its iteration budget.

Use the site that knows the site. Airbnb → airbnb-listing-scrape. Booking.com →
booking-com-property-scrape. check24 → references/check24-scraping.md. Chain hotel
own sites (Premier Inn, Travelodge, ibis) → references/chain-hotel-scraping.md.

Ask each child for a fixed number of candidates per price tier, and tell it to say
so explicitly if it cannot fill a tier rather than padding with ineligible listings.

**Prove coverage, do not assume it.** A scrape that requested only the
properties you happened to think of silently omits the rest, and the omissions
can include the winner. For a chain, enumerate the brand's full property list
and price all of it before filtering; a second, independent scrape of the same
chain surfaced properties the first pass had never requested, including the
best pick. Before you compile, check how many properties you priced against
how many the brand actually lists, and state the coverage in the output. Key
records on the brand's own property id, not on its name, because sibling
properties share near-identical names. See `references/chain-hotel-scraping.md`.

## Step 2: dispatch discipline — a truncated child is a normal outcome

Scraping children hit their iteration ceiling. Assume it will happen and design for it:

- Instruct every child to write its **structured results to a JSON file on disk**
  with a known path, in addition to returning a markdown summary. The JSON is the
  real deliverable; the summary is a convenience.
- When a child returns truncated ("hit max_iterations"), do NOT re-dispatch it. Read
  the JSON it left on disk and compile the table yourself. The raw data is usually
  complete even when the summary is not.
- Two children truncated in a row means the per-child scope was too big, not that
  the third attempt would do better. Compile from disk.
- Verify the JSON has the fields the table needs before compiling. A child that died
  before writing the price column leaves you with rows you cannot rank.

## Step 3: verify hard constraints on the exact bookable unit

The listing card is not evidence. Open the property or booking detail page and read
the room table for the room type you are quoting. A property can offer both an
en-suite and a shared-bathroom room at different prices; the headline price is
often the shared one.

Proof that a candidate passes the hard constraints, per source:
- **Airbnb**: room type string + `1 bath` on an *entire* unit. Then check for host
  presence — "entire" does not mean nobody else is on site.
- **Booking.com**: room row containing `Sleeps: 2 adults` AND `Attached/Private
  bathroom`.
- **check24**: the room row's `Eigenes Badezimmer` / `mit eigenem Bad` attribute on
  the quoted room, for 2 guests.
- **Chain sites**: the room type's own description mentions an en-suite / shower.

### When reviews are too thin, look at the room yourself

The user may ask for exactly this: if a listing has few reviews, judge the room
pictures yourself on whether it looks modern and clean. Do it rather than
skipping it, but only from photos you actually downloaded and inspected.

Download the listing's own gallery images and use the vision tool on them.
Record a one-line verdict per candidate covering bedding, walls, floor, bathroom
and anything dated or shabby, then use that verdict as the quality signal for
thin-review candidates. Two cheap wins:

- A chain publishes one brand-standard room photo set reused across all its
  properties. Judge the brand once from any property's gallery, then apply that
  verdict to every property of that brand.
- Photos catch what the text does not: a single bed sold for two people, a
  "private bathroom" with no shower, a kitchen the description claims but the
  photo contradicts. Treat a photo finding as a rejection, same as a
  host-presence flag.

Say in the output which candidates were judged from photos and which from
reviews, so the user knows how solid each row is.

## Step 4: merge, then rank once

Do not rank per site. The user asked for one list.

### Normalize at capture time, not at score time

Ratings arrive on different scales (Airbnb and chain sites use 5, Booking.com and
check24 use 10). **Store the scale next to the number when you collect it** —
every rating row carries `rating` AND `rating_scale` (or is pre-converted to
0-10) before it reaches the scoring function. A merged table of raw ratings from
several sites has no scale information left in it, and a scoring pass over that
table silently compares 8,4/10 against 4,4/5 and hands the 0-10 site a
structural advantage it did not earn.

The failure is invisible in the output: the table looks plausible, the wrong
rows rank high, and the user spots it. Normalizing only in the final scoring
step means one missed row corrupts the whole ranking. Keep the original value
too, and show the converted value in the output column.

If the user catches a scale mistake, re-run the merge from the collected rows,
not just the affected rows — every rating that crossed sources was scored with
the same wrong assumption.

### Normalize every rating to one scale before comparing

Verified scales, per source. Confirm each against the rendered page rather than
assuming, and keep the original value in the output column:

| Source | Scale | Marker on the page |
|---|---|---|
| check24 | 0-10 | headline "6,3 Befriedigend" / "4,5 Enttäuschend" |
| Booking.com | 0-10 | "Scored 8.8 / Fabulous" |
| Airbnb | 0-5 | "Rated 4.31 out of 5 stars" |
| TripAdvisor (chain own sites) | 0-5 | JSON-LD `aggregateRating.ratingValue` |

Getting this wrong silently reorders the table: a check24 4,5 (Enttäuschend,
i.e. mediocre) and an Airbnb 4,5 (good) are different numbers that look
identical, and the 0-10 site outranks the other by construction until you
convert. Convert 0-5 to 0-10 by multiplying by 2, then compare.

**Ask which scale the number belongs to BEFORE you write the scoring
function, and make the conversion impossible to skip.** The failure mode is
not forgetting the table — it is having the table and still comparing raw
numbers, because the merge step pulled one source's already-0-10 value and
another's raw 0-5 value into the same column. Two habits prevent it:

- Store `rating` AND `rating_scale` AND `rating10` on every row at capture.
  A row missing `rating_scale` is a bug, not a default.
- Put the multiply in the ONE place that builds rows, so no caller can hand a
  raw value to the scorer. If a source already reports 0-10, set its scale to
  1.0 explicitly rather than leaving it implicit.

**The scale table belongs in the delivered output.** The user checks your
arithmetic. Publishing the per-source scale table above the results lets them
catch a conversion error in seconds instead of trusting a table they cannot
verify — and when they do catch one, treat it as a ranking-wide defect, not a
single bad row: every row that crossed sources was scored with the same wrong
assumption. Re-run the merge from the collected rows, not the affected rows.

**Do not let a site's own aggregate number override its guest score.** A
chain's own site may show a brand-level or TripAdvisor-derived figure that
looks like a property rating but is not one. Anchor on the property's own
JSON-LD `aggregateRating` and its `ratingCount`.

### The headline rating is not the quality signal

check24 publishes per-aspect guest sub-scores on the same 0-10 scale
(`Zimmer`, `Sauberkeit`, `Service`, `Lage`, `Essen & Trinken`, `Ausstattung`).
Chain sites expose the equivalent TripAdvisor aspect scores (Rooms, Cleanliness,
Service, Location, Value, Sleep Quality). These separate properties whose
headline looks similar: one 8,4/10 overall had Zimmer 6,9 and Service 9,6,
while another 6,3/10 had Zimmer 5,0 and Sauberkeit 3,8. Build the quality term
from the room-quality and cleanliness aspects, use the headline as a tiebreak,
and record which evidence backs each row so the output can show it.

### Use the rating floor to demote, not to hide

A floor of 6,0/10 is a sane default, and a listing at 2,4/5 must not ride a
short commute and a good price into the top of the table. But **drop the
candidate from the table entirely and the user loses the information**: a
4,9/10 property with a 37-minute commute is a legitimate answer to "what if I
accept a longer journey", and a listing that fell out of the price band by 12
euros is worth knowing about.

Split on the floor instead of filtering on it:

- **Above the floor** → normal ranking.
- **Below the floor** → a separate section at the bottom, still named, still
  linked, with the rating and the reason ("2,4/10 — three beds in one room").

A candidate that misses the floor because it drifted out of the PRICE band is
not a bad property — say so explicitly rather than letting "filtered out"
imply "rejected on quality".

Rank inputs, in order of weight:
1. **Rating, discounted by evidence.** A 5.0 from 3 reviews is weaker than a 4.6
   from 800. Compute a Bayesian-style adjusted rating:
   `adjusted = (rating * reviews + 4.5 * 20) / (reviews + 20)` on the 5-point scale.
   Treat 0-review listings as unknown, not as 4.5.
2. **Price against the tier**, not against the user's ceiling. Within a tier,
   cheaper with equal quality wins.
3. **Measured transit time to the centre**, then transport quality. Route it
   with a real transit planner and quote door-to-door minutes. Straight-line km
   is not a commute and a chain's own "nearest station" note is not a journey
   time. Cross-check with a second router and take the slower figure. State the
   centre anchor and the routers used. See `references/transit-routing.md`.
4. **Hard-constraint safety margin** — a verified own bathroom beats a
   probably-own one.

Then state the market floor: the cheapest qualifying candidate found. The user
needs to know whether their budget is realistic before they fall in love with a
listing.

## Step 5: present it

One combined table per tier. Columns: Property (with the direct URL on the name),
Source, €/night, Total for the stay, Rating (reviews), Distance + transport,
Bathroom evidence.

### Show the scale table in the output

Publish the per-source rating scales as a short table above the results, so the
user can check your arithmetic without re-deriving it. It also makes the
normalization visible rather than an invisible transformation you expect them to
trust:

| Source | Scale | Where to read it |
|---|---|---|
| check24 | 0-10 | headline, e.g. "6,3 Befriedigend" |
| Booking.com | 0-10 | "Scored 8.8 / Fabulous" |
| Airbnb / TripAdvisor | 0-5 | "Rated 4.31 out of 5" / JSON-LD `aggregateRating` |

Label the rating column with the converted value AND the review count, and mark
which rows were judged from photos instead of reviews. A user who spots a scale
error in one row will check every row, so make the conversion auditable.

### When the user asks for a tierlist instead of a ranking

"Tierlist" means S/A/B/C tiers, not a numbered 1..10. Two rules apply:

- **Tier by the user's stated constraints, not by score order.** A tier should
  answer "does this satisfy what I asked for?" — S = every hard constraint met,
  A = one small compromise, B = a real compromise, C = only if nothing else
  works. Ranking by a weighted score produces tiers that cut across the user's
  own criteria and reads as arbitrary.
- **Put the quality gate first, and make it a gate rather than a weight.** A
  property with a 2,6/10 room score does not belong in a good tier no matter
  how close it is to the station. If quality enters only as a score component,
  a cheap room near a station outranks a clean one and lands in tier S. Check
  quality FIRST and assign it its own tier, then let transit and price decide
  within that tier.
- **A listing with one or two reviews is not a high-rated listing.** Its
  headline is a rounding of a single opinion. Keep it out of the top tier
  regardless of how good the number looks, and say in the output that the
  photo review is what actually qualified it.
- **The user's explicit favorite outranks your tier.** If the user marks an
  entry as a favorite, keep the star and keep the caveat beside it — but do
  not silently promote it into a tier its numbers do not support. A favorite
  that drifted over budget belongs in the tier its price justifies, with the
  drift named next to the star.

State the tier boundaries explicitly in the output (e.g. "S = ≤30 min commute
and ≤7 min walk"), so the user can see why a row sits where it does.

### The result constrains the itinerary, so state the daily cost of it

A commute time is not just a column in the ranking. The winning property
DETERMINES the base area of the trip plan, and every sight in the plan is
measured from the bed, not from the city centre. So the output must say:

- Which anchor the minutes are measured to, and that "walking distance to
  the sights" is false for the winner.
- The daily transit burden of the winner in minutes, so the trip plan can
  price it instead of quietly assuming the user is in the centre.
- Whether the winner's neighbourhood has the anchor's own sights on foot or
  needs a tube ride.

If the ideal base area turns out to have no qualifying rooms at the user's
budget, say that plainly rather than quietly picking a further-out property
and presenting it as central. "Nothing at this budget is in the ideal
neighbourhood, so the best option is 20 minutes out" is a decision the user
should be making with open eyes.

- **When the user set a hard minute limit, split the table on that limit.** Give
  the passing set first and on its own, then the near misses with their actual
  minutes. One sorted list that silently mixes 20-minute and 50-minute commutes
  makes the user audit your filtering instead of trusting it. Say how many
  candidates cleared the bar; if only three do, that is the honest answer and
  far more useful than ten rows of which seven fail.

- **Dates prefilled in every URL** so the link lands on the right search.
- **Tier 2 goes in its own table**, labelled as the "does more money actually buy
  something" list. Never merge the tiers into one sorted list; the user wants to
  compare them side by side.
- **Rank the tiers against each other in words**, not just by number.
- **One clear pick plus one stretch pick.** "What I'd book" with the reason. A table
  without a recommendation is work the user now has to redo.
- **Caveats section** at the end: what was unverified, which candidates were
  rejected and why, what you did not check (availability calendars, member
  prices, service fees). Name the rejected properties with the reason — the user
  needs to know a cheap-looking option was a shared bath.
- Flag unrated or near-zero-review listings explicitly. In cheap tiers they are
  the majority and the count of proven ones is small.

## Pitfalls

- **Do not price from an OTA when the brand has its own booking engine.** Chain
  sites (Premier Inn, Travelodge) are consistently cheaper than Booking.com and
  check24 for the same room and dates. Price from the brand, present the OTA as
  an alternative.
- **A price field is not necessarily a stay total.** IHG's
  `lowestCashOnlyCost.baseAmount` is a nightly rate that barely changes with
  night count, and Accor renders prices in EUR regardless of the requested
  locale. Both produced figures wrong by a factor of three or ~19%. Before
  using any scraped price, confirm (a) total vs nightly, (b) currency, and
  (c) the actual night count, and cross-check one candidate against a second
  source.
- **A nightly rate is not a total you can multiply.** Nightly rates differ per
  night (weekends cost more), so `nightly x nights` overstates the cheap end
  and understates the peak. For IHG, request `?fieldset=rateDetails` and sum the
  actual nights.
- **An implausibly cheap total is a parse bug, not a bargain.** A three-night
  London stay at a few tens of euros means you grabbed a per-night field or a
  differently-named sibling property. Sanity-check every total against the
  nightly breakdown and against the brand's typical rate before ranking it.
- **Reconcile two independent scrapes of the same source.** Diff them property
  by property; every disagreement is a bug in one of them until proven
  otherwise. A single bad record can carry a wrong price all the way into the
  final table.
- **Verify the transit minutes, do not infer them.** Routing to a station stop
  ID hides the exit walk and understates the trip by 7-9 minutes. Route to
  street-level coordinates. Re-measure every candidate that was only ever
  routed to a stop ID: the corrected times are routinely 5-10 minutes worse and
  that shifts which candidates pass.
- **A chain property's nearest-station note is not a commute, and the property
  is not always where its name suggests.** A "Travelodge Ealing" can sit in
  Northfields with a 49-minute door-to-door, not by Ealing Broadway. Route
  from the property's own coordinates/postcode.
- **Re-measure when the user changes the distance rule.** Switching from "within
  10 km" to "within 30 minutes" is not a re-filter of the old list, it is a
  different set of candidates.
- **On check24, list prices are the total for the whole stay, not the nightly
  rate.** Dividing by the wrong number makes every candidate look 3x cheaper than
  it is.
- **check24's list view does not flag shared bathrooms.** It surfaced cheap rooms
  that were Gemeinschaftsbad only. Always open the property page.
- **A chain site's headline rating can be TripAdvisor-derived and wrong** — values
  of 1.0 / 2.0 / 3.0 on a property with thousands of reviews are a parsing
  artifact. Do not present such a number as the property's quality, but do NOT
  discard the property either: re-read the JSON-LD `aggregateRating` block
  first, which carries the true guest rating AND the review count in one place.
  A Premier Inn scraped as 1.0/5 was actually 4,3/5 from 3,109 reviews — the
  bad number was a wrong selector, not a brand-wide signal. Falling back to
  "the brand is a brand bet" throws away real evidence and hides genuinely
  different properties.
- **Airbnb "Entire ..." still needs a host-presence check.** Listings where the host
  lives next door, shares a garden or kitchen, or keeps long-term guests are
  ineligible even though the room type is "entire". Scan the shared-spaces panel
  and the description for on-site people.
- **Airbnb's displayed total excludes the service fee.** Leave headroom of roughly
  10-15% and say so.
- **Do not pad a tier to hit a count.** If the tier has 4 qualifying candidates,
  present 4 and say the tier is thin.
- **When the user changes parameters mid-task, re-dispatch with the new filters.**
  Do not hand-edit the previous list: the previous list was scraped under the old
  room-type and date assumptions, and the price tiers shift with night count.
- **Verify the URLs you print.** A hand-assembled slug 404s. Take the URL from
  the page you actually scraped.
- **Do not let the lodging result contradict the trip plan.** A plan written
  around a neighbourhood the lodging search just ruled out holds two answers
  to the same question. When both run in the same session or the same vault
  folder, reconcile them before finishing: the plan's base area follows the
  winning room, and the plan states the extra daily transit that costs.
- **Re-read every price live before you present.** Prices move while you work:
  one chain property went from GBP 288.97 to 310.97 mid-session. A table built
  from prices scraped hours earlier is stale and the user finds it the moment
  they click. Re-fetch the finalists against the live site and quote that.
- **The cheapest room on a property page is often the shared-bath one.** Re-read
  the room table at the final price, not just at scrape time; the price that
  qualifies a candidate is not always the price of the room that passes your
  bathroom filter.

## References

- `references/check24-scraping.md` — check24 working URLs, filter params, room-table
  extraction, per-aspect guest sub-scores, degraded-page recovery
- `references/chain-hotel-scraping.md` — Premier Inn / Travelodge JSON extraction,
  URL patterns, chain codes for Booking.com, rating and rate extraction
- `references/airbnb-entire-place-filter.md` — entire-home filter, host-presence
  detection, price verification, room-type detection
- `references/nearby-amenities.md` — grocery / fast-food / cafe / bakery presence
  around a property via Overpass, with caching and rate-limit handling
- `references/transit-routing.md` — TfL and Google door-to-door routing, centre
  anchor choice, and foot-routing the walk to the nearest station
- Skills `airbnb-listing-scrape` and `booking-com-property-scrape` hold the
  per-site extraction details for those two.
