# Free viewpoints: release dates, substitutes, dated evenings

The highest-value free anchor in most city trips (a viewing gallery, a
rooftop garden, an observation platform) is also the most fragile one. It
needs a booking, the booking is a scarce release, and the release may have
already happened or the venue may be running at reduced capacity when you
arrive. Treat it as a plan with fallbacks, not a line item.

## 1. Turn the release cadence into a booking date

Venues state a cadence. Convert it to a calendar date for the trip.

Typical cadences:

| Cadence | Booking date for a target date |
|---|---|
| Every Monday 10:00, next 14 days | The Monday that is 14 days before (or up to 13 days before) the target |
| Every Monday 10:00, next 7 days | The Monday in the same ISO week as the target, minus 7 |
| Every other Monday, 2 weeks ahead | The Monday in the target's week, or the one before it |
| Every Monday, 3 weeks ahead | The Monday 3 weeks before the target |

Work it out and check the arithmetic:

```bash
date -d "2026-12-12" +%A                      # which weekday the trip date is
date -d "2026-12-12 -14 days"                  # the release Monday for Horizon 22
date -d "2026-11-23" +%A                      # confirm it is a Monday
```

Then put three things in the note: the release weekday and time, the
specific date for the trip, and the practical consequence ("if you miss
Monday 30.11 at 10:00, the free slot is gone and you use the substitute").

Never write "book weeks ahead" for a venue that publishes a precise
cadence. The date is the instruction.

## 2. The substitute ladder

Give the user two named options per advance-booked anchor, and label which
one needs a booking:

**Tier A, same view, still free, still needs a ticket.** Usually a second
platform in the same cluster or district. Smaller venues sell out less.
Label the release cadence for it too.

**Tier B, same view, free, no booking required.** Rooftop gardens, public
terraces, park viewpoints, walkable bridges. These are the real fallback:
no release window, no queue, no email. Check whether it is covered
(a rooftop garden beats an exposed platform in December) and whether it
needs a bag check or ID (both cost 10 minutes you did not budget).

**Tier C, same experience, paid, bookable ahead.** A roof climb, a
guided tour, an evening event. Costs more but does not vanish on a Monday
morning, and in a dated seasonal version (a winter climb, a festive
session) it can be better than the free thing it replaces.

**Tier D, ground level.** A park viewpoint or a walk. Always in the plan,
never as the whole plan.

## 3. Check the dated evening programme

Viewing platforms and rooftop venues run an evening programme with dated
events: DJs, live bands, seasonal sessions, a Santa appearance, a late
opening. The events are listed with calendar dates on the ticketing page.

Two reasons this matters:

1. **An event on the exact trip night is a stronger anchor than a generic
   recommendation.** A DJ night on the same Saturday you are there is
   specific, it already exists, and it costs about what a dinner costs.
2. **It prices the night cheaply.** A paid evening at a free platform
   (typically GBP 20-30 including a drink) buys an occasion in the ambience
   tier of the trip, which a free viewpoint during the day does not.

Read the event list for dates, prices, age restrictions (many are 18+),
and what is included in the ticket (drink, guide, headphones).

## 4. Booking mechanics that break entry

Put these in the note when they apply, because each one refuses entry:

- **One ticket per person, one slot per booking.** Name and email per
  person, not one booking for two.
- **No duplicate bookings for the same slot.** A second booking for the
  same slot can get the group refused.
- **Maximum tickets per booking** (often 10-14). Split accordingly.
- **Walk-ins are not guaranteed.** Possible at some venues, never promised.
- **ID may be checked**, especially on 18+ evening events.
- **Non-refundable and non-transferable** on most paid sessions.
- **Reduced capacity from broken lifts or maintenance.** The venue may warn
  that some ticket holders will not be admitted at their booked time. Say
  this to the user and give the no-booking fallback, because this is the
  exact reason the anchor can fail on the day.

## 5. Dated closure lists

Weekly opening hours are not enough. These venues also shut on specific
dates for private hires, maintenance windows, and seasonal events, and those
dates land exactly where trip dates fall. Collect the closure list and
check the trip dates against it before assigning a day.

## 6. Choosing between two free platforms

When a cluster offers two free platforms, rank them:

- **Height and view coverage** are the obvious draws, but the deciding
  factor is often **queue and release risk**: the smaller platform with a
  less popular release cadence is the safer bet for a fixed travel date.
- **Give the flagship as the headline** (the view is the selling point) and
  the smaller one as the practical plan. Users plan around the headline and
  fall back to the practical one.
