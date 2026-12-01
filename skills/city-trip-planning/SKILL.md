---
name: city-trip-planning
description: "Use when planning a short city trip end to end."
version: 1
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [travel, itinerary, planning, research]
    related_skills: [travel-accommodation-search, obsidian]
---

# City trip planning

Plan a short city trip end to end: what to see, where to eat cheap, what it
costs, what the weather will do, and where the plan is written down.

## When to use

- The user names a city and a short stay and asks for a plan, an itinerary,
  "what to do there", sightseeing, food spots, or a budget.
- The trip has an ambient framing (a friend, a date, a vibe) rather than a
  hard constraint list.

Not for lodging ranking alone (use `travel-accommodation-search`), and not for
a flight search. This skill covers the shape of the stay; lodging can be
pulled from the other skill when the user wants ranked rooms.

## Step 0: pin the brief before searching

Write down, in one pass: arrival and departure dates, number of nights, who
is coming, the money ceiling per person, and the ambient framing (solo,
friends, a person they are not together with).

**The ambient framing changes the plan and must not be ignored.** For a trip
with a friend who is not a partner, an escalation-heavy programmed itinerary
reads as obvious. Build flexible days and let one high-value evening carry
the evening. One paid anchor per day, the rest free.

Say the trade-off out loud in the reply: what the plan optimizes for and what
it gives up.

## Step 1: build the calendar before the itinerary

Per day, get the weekday, sunrise/sunset, and daylight length. Everything
else keys off this.

- Weekend days change what is open (markets, some museums, shops).
- Sunset in winter can be 15:56. That means the outdoor hours are the
  morning, and the shape of the day is not the same as in summer. Put the
  walks in the front half of the day.

## Step 2: check the opening days of the anchors

The single biggest itinerary trap. Museums and markets have per-weekday
closing days, and seasonal schedules around December shift them again.

For every anchor in the plan, confirm its opening day before assigning it to
a date. A market that is closed on the day you scheduled it costs a whole
morning. Record the schedule in the note so the user can check it later.

Also check the venue's **dated closure list**, not just its weekly hours.
Skyscraper viewing platforms and rooftop gardens shut for private hires,
maintenance windows, and seasonal events on specific dates, and those dates
sit exactly where a trip's dates fall. A venue that is open Tuesday to
Sunday can still be shut on your Saturday.

## Step 2b: the seasonal layer, when the trip lands in one

A trip that falls in a festive or seasonal period has a whole research axis
that the generic sight-and-food plan misses: the decorations, the seasonal
markets, the seasonal programme, the winter-only activities.

Treat it as its own research pass, not as a paragraph of extras.

**The date arithmetic comes first.** Seasonal decoration has its own
switch-on calendar, and it is staggered over weeks. Collect every switch-on
date and compare it against the arrival date:

- All switch-ons land BEFORE arrival: say so explicitly, and say the city is
  already fully decorated on day one. This removes a whole worry and gives
  the user confidence.
- Some switch-ons land DURING the trip: that is a dated event to schedule,
  the same as any other anchor.
- Some switch-ons land AFTER departure: the decoration will be visibly
  incomplete and the user should know that before they book a photo stop
  around it.

**Then find the headline equivalent.** When the user asks for "something like
X", they mean a specific famous object, and the honest answer is usually a
set of several, ranked, with the best one named first and the practical one
named second. Name the landmarks, the dates, and the geography: which ones
are on one walking route, which need a tube ride.

**Seasonal activities have their own booking calendars.** Free seasonal
performances (choral services, candlelit concerts, carol services) often
give away tickets on a specific Monday on a ticketing platform, exactly like
the free viewpoint releases. Compute that date with the same arithmetic from
Step 5 and put it in the booking checklist.

**Winter-only activities close.** Rinks and seasonal attractions shut for
good or pause for a season. Check that the thing is running THIS year; a
long-running attraction that has closed since last year is worse than never
mentioning it.

**Seasonal decoration is also the cheapest way to serve the ambient
framing.** It is free, it is photogenic, it is open late, and it works for
two people without requiring either of them to commit to a structured date.
See `references/seasonal-layer.md` for the full research recipe.

## Step 3: weather, honestly

Do not present a forecast you do not have.

- The Open-Meteo forecast endpoint only covers a rolling window (roughly
  16 days out). Requesting a date beyond it returns an explicit error naming
  the allowed range. That error is the signal to switch to climatology.
- For dates beyond the window, use the archive endpoint for the SAME
  calendar days in the previous 3-5 years and present the range and the
  pattern (typical highs, rain frequency, frost, wind), not a fake
  prediction. See `references/weather-outlook.md` for the exact calls.
- Always state the forecast-status date and the date the real forecast lands,
  and give the user the command to re-pull it. A plan built on climatology
  must say so on its face.
- Derive the packing list from the numbers, and put the weather in the plan
  as day-by-day swaps (what replaces the outdoor block if it rains).

## Step 4: cluster the itinerary geographically

Group anchors by neighborhood and put them in the same day. Moving across a
city twice in one day wastes the daylight you have.

Pick one base area and check it against the anchor spread. Name the base and
the reason in the plan.

**The base area is the output of the lodging research, not a separate
choice.** If the lodging search lands on a Northern-Line hotel, then South
Bank is not "walking distance" and every anchor in South Bank is a tube
ride. Do not write a plan that says "everything is on foot" when the bed is
30 minutes out. State the daily transit cost of the base area in the plan:
it is usually 40 extra minutes a day, and the user is entitled to know that
before they compare hotels.

When lodging research and itinerary research run at the same time, they will
contradict each other: one says "stay in South Bank", the other says "nothing
in South Bank is available at this price". Reconcile into one answer before
writing, and say in your reply which side won.

## Step 4b: make the plan survive a parallel session

Another session may be working the same brief at the same time, and its
notes land in the same folder while you work. Assume this when the trip has
more than one dimension (lodging plus itinerary, food plus sights).

- List the pack directory and check modification times before a long
  revision. Files you did not write are the other session's.
- Re-read any file before patching it. The copy you read earlier may be
  stale, and patching a stale copy silently reverts the other session's
  edits.
- When the two sets of research disagree, the pack must end up with ONE
  answer per question. Adopt the better-researched side, and say in your
  reply which findings you adopted and which you replaced.
- Do not silently drop the other session's work. It may be better researched
  than yours, and the user asked for a plan, not a scoreboard.

## Step 5: separate free from paid, and budget the paid tier

Most cities give away the best material. Build the plan on the free
anchors and put a price on the rest.

- Free with advance booking is still a booking. Say so, with the booking
  deadline, because these run out.
- Paid anchors: one per day maximum. Two paid museums in a day means the
  user is choosing between them, which is a decision you made for them.
- Always give a free alternative for each paid anchor.

**Compute the booking DATE, not just "book early".** Most free-with-booking
viewpoints release on a fixed cadence (every Monday at 10:00 for the next 14
days, every other Monday, three weeks ahead). Back-compute the Monday the
user has to be online and put that date in the plan, with the release time.
"For the 12th, be at the site on Monday 30th at 10:00" is actionable; "book
weeks ahead" gets skipped.

**Every advance-booked anchor needs a named substitute.** A lift outage, a
capacity cut, or a slot release that passed while you were writing will
take the anchor out, and the user will tell you so after the plan is done.
Name two substitutes in the same tier and say which one requires a booking
and which one does not. A plan with only one route to the view is a plan
with a single point of failure.

**Verify a substitute is OPEN before you offer it.** The replacement you
name has to survive the same scrutiny as the original: check its own
booking page, its own closure notice, and its own site rather than trusting
a third-party list. Third-party summaries go stale in both directions, and
the two failure modes are expensive. A page still claiming a venue closed
months ago will talk you out of a working substitute; a page that has not
noticed a closure will send the user to a shut door. Resolve the conflict
by reading the venue's OWN site, and where the venue's own site is
ambiguous, say the status is unconfirmed and name the fallback that needs
no booking.

## Step 6: food by price bracket, with the market traps

- Anchor the food plan on a market or a street of cheap kitchens, and
  research per-stall prices so the user can budget in the stall currency.
- Check the opening days of the market itself and of the individual stalls
  (they differ, and the famous stall is often closed on the day the market
  is open).
- Cash-only and card-only places are a real failure mode in the trip. Flag
  them.
- Include one per-person number for a normal day of food, plus what a
  "good" dinner costs, so the budget is checkable.

## Step 7: budget, then logistics

Give the money in three layers: per person for the stay without flight and
bed, the bed, and the flight. Never mix them into one total. State what is
excluded from each.

Then transport: the daily cap, the contactless rule, and the airport transfer
with the actual line and minutes. The cap is often the reason transport costs
almost nothing, so say it explicitly.

Close with a "still to book" table with deadlines. Book-early items
(cheap flights, advance-booking free viewpoints) come first.

## Step 7b: look for the dated evening programme

Before settling the evenings, check whether the venue you picked runs a
**dated** evening programme, and whether one of those dates lands on a
trip night. A DJ night, a late-opening session, a seasonal evening event on
exactly the date you are there is a stronger anchor than any generic
recommendation, because it is specific and it already exists.

It also solves the ambience problem in the cheap tier: a paid evening event
at a free platform (viewing gallery, rooftop, museum late opening) gives
the night a shape for the price of a cocktail, and the paid part is what
makes it an occasion rather than another hour of looking at things.

## Step 8: write the plan to the vault

Use the `obsidian` skill. Build a navigable pack, not one giant note. Match
the language of the target folder, and put the plan's own files in the
language the folder uses.

Include a weather-status line and a re-check command in the note so the plan
stays true.

**Link every note into every index.** A pack has three index levels: the
domain README's structure tree, the pack README's file table, and the trip's
own index. A note that only one of them lists is invisible to a user
reading the index, and the user will report it as missing even though the
file is on disk and synced. When you add a file, edit all three in the
same pass — and when a note gets added mid-session (a seasonal layer, a
substitute list), go back and update the tree you wrote earlier in the
session.

**When the user comes back with a correction ("that place is closed", "can
we do something else"), treat the revision as a pack-wide edit, not a
single-file edit.** The replaced element survives as plain prose in the
routing lines, the weather swaps, the budget and the booking checklist of
every other file. Grep the pack for the old term after the revision and fix
each mention, keeping the ones that should stay but marking them as
deliberate. Run the `obsidian` skill's `scripts/check_pack_consistency.py`
with `--forbid-term` for this.

## Pitfalls

- **Do not schedule a market on its closed day.** Market calendars differ per
  stall, per weekday, and in December. Check each one before assigning it.
- **Free is not the same as open.** Free museums need booking, free viewpoints
  need booking weeks ahead, and free does not mean available on your date.
- **A single route to a viewpoint is a single point of failure.** Lifts go
  out, capacity is cut, and the release slot passes while the plan is being
  written. Name two substitutes per advance-booked anchor, one bookable and
  one bookable-not-required, and say which is which.
- **Give the booking date, not the booking advice.** "Every Monday at 10:00
  for the next 14 days" is a fact you can turn into a date. A date gets
  acted on; "book early" does not.
- **Check dated closure lists.** Weekly opening hours hide the private-hire
  and maintenance dates that land exactly on a trip date.
- **Check the venue's dated evening programme before writing the evening
  plan.** An event on the exact night of the trip beats a generic
  recommendation and prices itself.
- **Do not quote a forecast for a date beyond the forecast window.** Use the
  archive for the same calendar days in prior years and label it as
  climatology with its year range.
- **Do not let a single day carry two paid anchors.** It turns a plan into a
  forced choice.
- **Put outdoor blocks early in the day in winter.** The light is short and
  the rain comes in the afternoon.
- **Do not present raw search-result prices as quotes.** Label estimates as
  estimates and name the range.
- **Do not plan around a day that ends in the airport.** Half a day is the
  most you can use for the last day; the transfer eats the rest.
- **Do not dump the whole plan into one note.** A folder with an index and
  split files is what the user asked for when they said "write it to the
  vault".
- **A plan that names one venue for a role is a plan with a single point of
  failure.** Every role in a plan (the viewpoint, the market, the night out,
  the quiet hour) needs a named second choice that fits the same slot. The
  user will find the first choice closed, and the second choice is what
  makes the plan still work.
- **Do not let the plan and the lodging research disagree about where the
  bed is.** One answer per question, and name the transit cost of the base
  area in the plan.
- **Do not assume another session is not writing to the same folder.** List
  the pack directory, re-read before you patch, and reconcile rather than
  overwrite.
- **Do not add a note without adding it to every index.** A note listed in
  the trip index but missing from the parent README's structure tree reads
  as a missing file to the user. Both lists are hand-written; update both.
- **Do not offer a substitute venue you have not checked is open.** Read
  the venue's own site, not a third-party summary, and name the no-booking
  fallback alongside it.
- **Verify every link and price you print** before handing it over. A wrong
  opening hour is a wasted morning for the user.

## References

- `references/weather-outlook.md` — Open-Meteo forecast vs archive calls,
  WMO code table, climatology table recipe, packing derivation
- `references/food-and-budget.md` — market-first food research, price
  bracket format, budget layer format, common failure modes
- `references/free-viewpoint-booking.md` — release cadence to booking date
  arithmetic, substitute tiers, dated evening programmes, booking mechanics
- `references/seasonal-layer.md` — switch-on calendar vs arrival date,
  headline-equivalent sets, seasonal market entry gates, free seasonal
  performance releases, winter-only closures
