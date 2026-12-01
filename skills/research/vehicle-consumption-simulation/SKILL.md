---
name: vehicle-consumption-simulation
description: "Use when estimating a car's fuel use, trip time or cost."
version: 0.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [vehicle, fuel, consumption, simulation, route, physics, costing]
    related_skills: [quantitative-modeling, principle-prove-it-works, hardware:vehicle-diagnostics]
---

# Vehicle consumption simulation on a real route

Estimating what a specific car burns, costs, or how long a trip takes, and comparing driving strategies. The deliverable is a table of scenarios with litres and euros per trip, a statement of how much of the answer comes from steady-state speed versus transient maneuvers, and the point where the model stops being trustworthy.

This is not `quantitative-modeling` (that turns a prose hypothesis about people into rates and shares) and not `hardware:vehicle-diagnostics` (that reads fault codes off a car). Here the route and the vehicle are both real and measured, and the user wants euros or a duration.

## When to Use

- "How much fuel do I save if I drive slower" or any speed-vs-speed comparison on a named road.
- "What does this trip cost me" for a specific car and origin/destination.
- "How long would this drive take" for a long multi-leg route, including one that needs ferries
  or ship legs to close the loop.
- Comparing tyre sizes, gearing, or a route variant for consumption.
- "How much would overpressuring the tyres save" or any other tyre-setup question about a car and route already in the model.
- the user's own car: VW Polo 1.4 MPI 60 PS (44 kW / 116 Nm, 983 kg kerb, 5-speed), K-line only, currently on 195/45 R16.

## Scope the answer before the method

Decide which of two questions is being asked, because they take different amounts of work
and only one of them needs the heavy pipeline:

- **A number to sanity-check** ("how long would it take to drive around the world in a
  Lamborghini"). Answer with a modelled estimate: route it, get real distances, build the
  time and fuel budget, state the assumptions. The value is in the structure of the answer
  and the honest order of magnitude, not in a defensible-to-the-metre distance.
- **A number to spend money on** ("how much will this trip cost me"). Then run the full
  calibrated pipeline below, because euros that move a decision need to be right.

When the first kind of question arrives, do the modelling in one or two batched passes and
then write the answer. Do not spend the budget on cross-validating every leg of a long
route before saying anything; the user wants the number, not the audit of the number. If
the answer depends on a fact you looked up, cite it in a line and move on.

## Procedure

**1. Pin the route from map data. Never guess a distance.** Get the polyline and total distance from OSRM (`router.project-osrm.org/route/v1/driving/{lon},{lat};{lon},{lat}?overview=full&geometries=geojson&steps=true`). Split the route into motorway and local/urban, because city driving is usually constant across scenarios and cancels out of a comparison. Reverse-geocode points every 10 km with Nominatim to confirm the corridor and catch a router picking a surprising alignment.

For a long multi-leg route, route each leg as a point-to-point call and use OSRM's
`duration` as the free speed-limit model: it comes back in free-flow time at posted
limits, so `distance / duration` gives a blended speed per leg with no extra modelling.
Sum kilometres and durations across legs for a route-wide blended average. Validate any
leg whose routed distance looks off by comparing it against its great-circle distance, and
cross-check with a second engine only on the legs the answer actually turns on. See
`references/route-data-apis.md` for the ratio bands, the confirmation trick, and how to
model sea legs that no routing engine will route.

**2. Get per-edge road attributes from Valhalla, not from a plain elevation API.** `trace_attributes` on the OSRM polyline returns edge length, `weighted_grade`, `speed_limit` and `road_class`. See `references/route-data-apis.md` for the request shape and the field quirks.

**3. Pull vehicle parameters from a spec source and check them against each other.** Kerb weight, peak torque and its rpm, peak power and its rpm, gear ratios and final drive, tyre sizes, CdA and Crr. A torque curve and a power figure that disagree will silently distort every acceleration-limited result. See `references/vehicle-parameter-model.md`.

**4. Convert dash speed to road speed before anything else.** The speedometer is calibrated to the stock rolling diameter. For a tyre of width W mm, aspect ratio A% and rim R inches: `D_mm = R*25.4 + 2*W*A/100`. Then `speedo_error = D_stock/D_fitted - 1`, and true road speed = dash reading / (1 + error). Non-stock tyres change indicated speed AND gearing simultaneously; report both.

**5. Build the powertrain model as road load plus a gearbox plus an efficiency map.** Rolling resistance, aero drag, and grade force sum into a wheel force; the gearbox picks a ratio from vehicle speed; the torque curve at that rpm gives available power; brake thermal efficiency depends on load fraction and rpm; drivetrain losses and accessory load sit on top. See `references/vehicle-parameter-model.md` for the parameter defaults and the efficiency shape.

**6. Calibrate against a number the user already trusts.** If they quote a current spend, convert it to litres with the fuel price they actually pay, and check the model reproduces it. Report the match percentage. This is what separates "a plausible model" from "a model of your car", and it is the single strongest validation available for this class of task.

**7. Sweep the scenarios, holding non-varying segments fixed.** Vary the one thing under discussion and keep the city segment and grade profile constant. Give each scenario: litres on the motorway, litres for the whole trip, euros at the requested price, euros at the price they actually pay, and minutes.

**8. Isolate transient maneuvers instead of bucketing them.** For a question like "how much fuel does accelerating to overtake cost", insert exactly ONE obstacle into the route and diff the total against a run without it, and against a run where the maneuver is refused. Buckets like "fuel while accelerating" inside a full traffic simulation are contaminated by ordinary speed tracking. An obstacle model needs its position to advance with time and its identity tracked across the run.

**9. Run the sensitivity and the value of time.** Report which single parameter moves the answer most, and convert the fuel saving into euros per hour of travel time. That ratio is usually the number the user actually needs for a decision.

**10. Answer the sub-question that was asked, in its own labelled section, with the honest magnitude.** See the pitfalls on premise direction.

**11. If the follow-up question is about a lever the task did not model, model that lever before answering it.** A user who asks about tyre pressure, tyre compound, gear ratio or a different tyre size is asking for the same class of answer, not a smaller one. Do not answer from general knowledge when the simulator already has the route and the calibrated model. Tyre pressure needs Crr as a function of pressure, and the rolling radius changes with pressure, so the speedometer error is not constant across the sweep. See `references/tyre-pressure-and-crr.md`.

## Shape of the answer

Match the user's language (English or German as he wrote it). Lead with the route facts and the finding that changes the framing, then the main scenario table, then the specific sub-question, then the recommendation with the caveats.

One table of scenarios beats paragraphs of prose. Include the units on every column and give both fuel prices when the user's quoted spend implies a different price than the one they asked you to use.

Keep the unslop rules in force: no em dashes, no rule-of-three padding, no bold on every noun, no "great question".

## Pitfalls

- **A module edited on disk is not reloaded in the persistent code kernel.** `import mymod` after editing `mymod.py` returns the OLD module and the edit silently does nothing. Call `importlib.reload(mymod)` after every edit, or the run reproduces stale numbers without any error.
- **Mixing kilometres and metres inside one simulator silently truncates the run.** A route of 120 km simulated with kilometres where metres were expected ran for 120 m and produced plausible-looking nonsense. Pick one unit internally, convert only at the boundaries, and assert the covered distance matches the expected route length.
- **A free elevation source can be void-filled over a region.** SRTM-derived lookups returned 151 m for a town that sits at about 490 m. Verify a DEM against a landmark of known elevation before trusting it, and prefer Valhalla's own per-edge grade over a sampled DEM.
- **Treat a speed limit of "unlimited" as no limit, and as a distinct type.** A router string where an integer was expected froze every fast scenario at the same speed and made two different speeds return identical fuel.
- **Obstacles in a traffic model must move and must keep their identity.** A static obstacle never gets caught; tracking an overtake by distance instead of by obstacle lets the same vehicle retrigger the maneuver and inflates the count severalfold.
- **A drafting benefit only scales the aerodynamic term.** At low speed aerodynamic drag is a small share of total resistance, so the slipstream saving at 80 km/h is a fraction of what it is at 130.
- **The user's premise about which effect dominates can be wrong, and then the answer must say so.** The kinetic energy of a 90 to 130 km/h re-acceleration is about 0.03 L while the steady-state difference between 130 and 100 km/h is about 2.7 L per trip. When the premise is quantitatively wrong, lead with that instead of burying it in a caveat. Report the transient effect as its own number even when it is small, because that number was what was asked for.
- **Do not silently replace the user's fuel price.** Show the requested price and the price implied by their own current spend, since the two often differ and the difference scales every euro figure.
- **A follow-up question can land outside the levers the task scoped.** "How much would overpressuring the tyres save" is the same class of work as the speed question it follows, so run it through the same calibrated model rather than answering it from general knowledge. The scope set at the start of a task is not a limit on what the user may then ask.
- **Check the pressure limits before recommending a pressure.** The tyre's rated maximum depends on the load index, and the SL and XL variants of one size differ. More pressure is not free: past the optimum the contact patch shrinks, so grip falls and the tread wears in the centre.
- **Rank every micro-lever against the dominant lever before recommending one.** Tyre pressure on a motorway trip is worth a few cents while speed is worth several euros per trip. Converting the small saving into its equivalent speed change makes the recommendation obvious without arguing about it.
- **A leg that looks impossibly short is more often a real fact than a router bug.** Split it at a midpoint waypoint and route both halves; if they sum to the direct figure, the corridor is genuinely that short. Chasing the discrepancy as a bug wastes the budget.
- **Do not cross-validate every leg of a long route before answering.** Two engines agreeing on the legs the conclusion rests on is enough. Validating thirty legs first is how a five-minute estimate becomes a twenty-minute wait and a user asking for the number.
- **A vehicle's top speed is usually irrelevant to a long-route estimate.** A blended average over the road mix decides the answer, so lead with that and say plainly that the performance figures do not move it.
- **When a routing engine refuses a leg, that is information about the task, not a tool failure.** A sea crossing or a roadless gap means the vehicle ships as freight and the people travel separately. Model it and say so.

## Verification

Before sending, check:

- Route distance and the motorway/urban split came from a routing engine, not an estimate.
- Every scenario holds the city segment and the grade profile constant, so only the intended variable differs.
- The model was checked against a real-world anchor from the user, and the match percentage is stated. (For a sanity-check estimate rather than a spending decision, an order-of-magnitude anchor such as a published record is enough.)
- The transient question was answered by isolating one event, not by reading a bucket out of a full traffic run.
- Both fuel prices are shown when they differ.
- The sensitivity driver is named, and the euros-per-hour-of-time figure is present.
- Caveats name what was left out: wind, actual traffic density on the day, and any lever the question did not raise. A lever that was modelled is not a caveat.
- For an estimate, the assumptions are stated and a plausible anchor is offered, so the reader can see the number is a reasoned order of magnitude rather than a false precision.

## Support files

- `references/route-data-apis.md` - OSRM, Valhalla and Nominatim request shapes, field quirks, DEM pitfalls, great-circle validation of a routed distance, and hand-modelling sea legs.
- `references/vehicle-parameter-model.md` - tyre and speedometer math, torque/power consistency, drag and efficiency defaults, calibration procedure.
- `references/tyre-pressure-and-crr.md` - Crr against inflation pressure, the calibration anchors that pin it, pressure limits and load index, and the rolling-radius effect on the speedometer.
- `scripts/fuel_model.py` - runnable simulator that fetches the route and prints the scenario table.
- `scripts/route_timing.py` - multi-leg route timing for long routes: routes each leg, flags implausible distances by great-circle ratio, folds sea legs in, and prints the calendar and fuel budget.
