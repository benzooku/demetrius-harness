# Airbnb: entire places only, nobody else on site

## The filter

Search with the room-type filter set to entire homes:

```
https://www.airbnb.com/s/<Location>/homes?checkin=YYYY-MM-DD&checkout=YYYY-MM-DD&adults=2&rooms=1&room_types%5B%5D=Entire%20home%20apt
```

Price bounds are nightly: `price_min` / `price_max` plus
`price_filter_input_type=0` and `price_filter_num_nights=<N>`.

Per-site extraction detail (price API, JSON fields, pagination) lives in the
`airbnb-listing-scrape` skill. Read that before scraping.

## Detect the room type from the page heading, not a regex over the body

The authoritative room type is the `h2` under the listing title on the detail
page:

- `Entire rental unit in Greater London, United Kingdom`
- `Entire condo in Greater London, United Kingdom`
- `Entire home in ...`

A regex built only from `Entire (home|home/apt|rental unit|apartment|unit)`
misses **`Entire condo`** and **`Entire place`**, which then get wrongly
flagged as not-whole and dropped. Match on `^Entire` against the heading.

Conversely, a body-wide search for `private room` produces false positives: the
phrase appears in amenity and policy boilerplate even on listings whose heading
says `Entire rental unit`. Only trust the heading for the whole-vs-private
decision, and search the description only for the host-presence signals below.

Read the heading and the rating together in one pass, since the rating is in the
same block:

```
"Entire condo in Greater London, United Kingdom\n2 guests · 1 bedroom · 3 beds · 1 bath\n4.31\n·
Rated 4.31 out of 5 stars.\n62 reviews"
```

Also read the bed count off that line (`3 beds` for 2 guests means a sofa bed or
bunk, which is fine but should be stated).

## "Entire" is necessary, not sufficient

An "Entire home/apt" listing can still put another person on site. The user
asking for a rental where nobody else is present means you have to check the
host-presence signals, not just the room-type string.

**Reject signals** — grep the description and the Safety & property panel for:
- host lives next door / beside the unit / in the remaining room
- "some spaces are shared", "you may meet me in the garden"
- kitchen, garden or washing machine shared with other guests
- "communal areas occasionally shared with other guests"
- a long-term guest living in the house
- pets live on the property
- student-only or serviced buildings with shared facilities on site

**Accept signals** — self-contained unit, private entrance, lockbox or keypad,
separate access, "host does not live here", "not a shared flat".

Business hosts with boilerplate descriptions are a middle case: no shared-space
flag found, but you could not confirm absence of on-site staff. Keep them, mark
them as lower confidence.

## Bathroom proof on an entire unit

Airbnb labels the bathroom explicitly only for shared-room types. On an entire
unit, the `availabilityCalendarDescriptionItems` array carries `1 bath`, which
means the unit has its own bathroom. Shared-bathroom listings are the ones that
carry a `Shared bathroom` string.

## Price

The N-night total is not in the server-rendered HTML. Use the booking API
described in `airbnb-listing-scrape` (persisted-query hash + `StayListing:<btoa>`).

Verify the price on the detail page or via the API, not from the search card.
Card prices can be strike-through "originally" values, and a card can show a
price belonging to different dates than the ones you are booking.

**The displayed total excludes the service fee.** Budget roughly 10-15% more than
the displayed figure, or pick candidates with headroom.

## Review reality

At the bottom of the price range, most entire-home listings are new with zero or
one or two reviews. A "5.0" on 2 reviews is not a signal. Compute the adjusted
rating from the `airbnb-listing-scrape` formula, treat 0-review listings as
unknown, and say plainly in the caveats how many candidates in the tier are
unrated.

### When reviews are too thin, judge the photos

The user often asks for this explicitly: if there are not many ratings, look at
the room pictures and judge whether it looks modern and clean. Do it — the
gallery is on the listing page and the image URLs are extractable. Download a
few and inspect them with the vision tool.

Record a short verdict per listing (bedding, walls, floor, bathroom, anything
dated or shabby) and use it as the quality signal for thin-review candidates.
Report in the output which candidates rest on photos rather than reviews, since
a photo judgement is weaker evidence than a hundred guest reviews.

Photos also catch constraint failures the text hides: a **single bed** in a
listing marketed to two people, a bathroom with no shower, a kitchen the
description promises but the photo contradicts. Treat those as rejections.

## Coordinates

Jittered by roughly 100-200 m, and some listings have none. Straight-line km
from the centre is an approximation; label it as such.
