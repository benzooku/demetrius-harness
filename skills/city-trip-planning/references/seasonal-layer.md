# The seasonal layer: decorations, seasonal markets, seasonal programme

Use when the trip falls in a festive period (Christmas, New Year, carnival,
harvest, a city's anniversary year) and the user asks what the city looks
like, what is on, or wants the atmosphere.

## 1. The switch-on calendar, computed against the trip

Seasonal decoration comes up in stages across weeks. Collect every date and
sort them against arrival.

```bash
for d in 11 12 13 14; do date -d "2026-12-$d" "+%Y-%m-%d %A"; done
```

Then classify:

| Switch-on lands | What it means for the plan |
|---|---|
| Before arrival | The city is already fully decorated on day one. Say so in the note and in the reply — it is the answer to "is the city decorated?" |
| During the trip | A dated event. Schedule it, or schedule the day it becomes available. |
| After departure | The decoration is incomplete while the user is there. Warn them and pick the landmarks that are already up. |

The "before arrival" case is worth stating explicitly in the reply. Users
ask "will it be decorated?" because they fear arriving too early. A switch-on
calendar turns a vague worry into a fact.

## 2. Find the headline equivalent, and rank the set

When the user asks for something like a famous object (a tree, a light
display, a ceremony), the answer is rarely one thing. Give a table of the
real candidates with location, date, and one distinguishing detail each:

| Landmark | Where | Distinguishing detail |
|---|---|---|
| The flagship | Central square | Why it is the famous one, and its date |
| The charming one | Station | Why it is better than the flagship for two people |
| The practical one | Two stops away | Why it fits the day without a detour |

Then give the walk: which ones sit on one route, and how long the route takes
on foot. This is what turns a list into a plan.

**Rank by what the user actually asked for, then name the better-behaved
alternative second.** The user names a famous object from another country
or city, which means they want the sensation, not that specific object. The
famous one is the answer to the question they asked. The one that is
closer, cheaper, more photogenic, or less crowded is the one they will
enjoy more with a companion — say both, and make clear which is which.

**Look for the one that is local and specific.** Among a set of equivalents,
the one with the strongest local story is the best find: a tree that is
sponsored by a national tourist office, a carousel built by named craftspeople,
a display built by an animation studio. That detail is what makes the
recommendation feel researched rather than scraped, and it is what the
user repeats to their friends.

**Three to five is the useful number.** One is thin, and a list of nine is
a research dump the user has to sort. Pick the ones that differ from each
other: the flagship, the charming one, the quiet one, the free one.

## 3. Seasonal markets: separate the market from the entry fee

Seasonal markets have TWO gates and they confuse people:

1. **Entry** to the market area, which is often free or £1.
2. **Attractions inside it**, each priced separately (ice rink, rides,
   magical ice kingdom, giant wheel).

State both. "Entry is £1 but the ice rink is £19" is a different plan
decision from "entry is £17 including everything". Also check:

- Which market needs a timed entry ticket and which is walk-in.
- Whether spending over a threshold online refunds or includes the entry.
- Which are quiet and which are enormous (a "big" one and a "small" one suit
  a couple differently).

## 4. Seasonal performances and free ticket releases

Choirs, cathedrals and charities run seasonal concerts, and many give away
tickets on a specific Monday on a ticketing platform. This is the same
release arithmetic as a free viewpoint, and it produces the same kind of
deadline:

| Venue | Release | Booking date for the trip |
|---|---|---|
| Cathedral service | Free tickets from Monday D on Eventbrite | The Monday, immediately |
| Choir concert | Paid, fixed date | Book before it sells out |
| Charity concert | Free or pay-what-you-want | Check |

These are frequently the best value anchor in the whole trip: free, acoustic,
atmospheric, and they need no planning beyond the ticket date. Put them in
the booking checklist next to the paid anchors so the user does not miss
them.

## 5. Winter-only activities: verify they are running

Skating rinks, seasonal rides and snow installations close for good or pause
for a season. An attraction that ran for sixteen years and then closed is
worse to mention than to omit. Check the current season explicitly, and
check whether a "closed" claim on one site is out of date.

Also check session pricing, not just the headline price: off-peak vs peak
sessions, skate-hire fees, and whether the Saturday evening session sells
out first (it does).

## 6. The decoration serves the ambient framing

For a trip with an ambient framing (a friend, a date, a vibe), the seasonal
layer is often the highest-value and cheapest part of the plan:

- Free, no ticket, no commitment.
- Photogenic, which gives people something to do side by side without
  performing.
- Open late, so it fills the dead hours after dinner.
- It needs no structure, so it can absorb a rained-out slot or a plan that
  ran long.

Put a walk through the lights or the market in the late-evening block of a
day, not as a checkbox in the morning.

## 7. Where it goes in the pack

Give the seasonal layer its own note when it is substantial (a tree
catalogue, five markets, three rinks, a concert calendar is a note). Then:

- Cross-link it from the plan's index and from the day-by-day routing.
- Fold the concrete anchors into the affected day blocks, so the reader does
  not have to assemble the day themselves.
- Add its booking deadlines to the "still to book" table.
- Add it to the budget with a price per item, even the free ones, because
  the free ones hide the cost of the paid ones sitting next to them.
- **Add it to the structure tree in the parent README too.** The trip note
  and the domain tree are separate hand-written lists; a note linked from
  the trip index but missing from the tree is unreachable for a user who
  navigates from the top of the folder.

## 8. When the user asks "is the city decorated?" in the middle of a plan

That question is usually asked AFTER the plan is written, as a separate
concern, and it deserves its own research pass and its own note rather than
a paragraph added to the itinerary.

The answer has three parts and all three are wanted:

1. **Yes or no, with the switch-on calendar behind it.** The switch-on dates
   are collected in section 1. If they all land before arrival, that is the
   answer, and it is a relief, not a caveat.
2. **Where to stand.** The specific streets and squares, with the date each
   display came on. A lights route is a walk, and a walk is a plan.
3. **The headline object, ranked.** Section 2.

Then wire it back into the plan: the lights walk becomes the evening block
of the arrival day (decorations are up, the streets are lit, and the user
arrives in the afternoon with an evening free), the markets become the
lunch or drink slot, and the seasonal performance becomes a dated evening
alternative alongside the other evening options.

Also answer the negative half of the question, which is the half that
saves money and time: name the seasonal things that are NOT running this
year or are closed on the trip dates. A rink that paused for the season, a
market that never opens on a Monday, an attraction that closed for good.

