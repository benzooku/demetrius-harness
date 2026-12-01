# Inflation pressure, rolling resistance and what it is worth

Tyre pressure is a second-order lever compared with steady-state speed, and the
size of the gap depends on the road speed. This note gives the model, the
anchors that calibrate it, and the sources for the pressure limits.

## Why the effect is small on the motorway and larger in town

Rolling resistance force is `Crr * m * g`. At motorway speed aerodynamic drag
dominates the road load, so Crr is a small share of the work the engine does
and cutting it barely moves the fuel bill. At 30 to 50 km/h in town, rolling
resistance is a much larger share, so the same pressure change is worth
several times more per kilometre.

Always state the speed at which a pressure saving was measured. A pressure
figure without its speed is not a result.

## The physics

Rolling resistance force is near-linear in `1/p` with a pressure-independent
floor: there is a component that follows `1/p` (tyre carcass hysteresis) and a
component that does not (rim bearing friction, and the aero drag of the
rotating tyre). Extrapolating the `1/p` branch backwards does not pass through
zero rolling resistance, which is what the floor means.

Above an optimum pressure the curve flattens and then turns up, because the
contact patch shrinks and the tyre conforms less well to road roughness.

Modelled as:

```
Crr(p) = Crr_ref * (1 - F_hyst * (1 - p_ref/p) + rise)
rise   = max(0, p - p_opt) * rise_per_bar
```

with `F_hyst` the fraction of Crr that follows `1/p`, `p_opt` the optimum and
`rise_per_bar` the conformity penalty above it.

## Calibration anchors

Use these to pin `F_hyst` and to sanity-check the resulting curve. They are
independent of each other, which is what makes them useful.

| Source | Finding |
| --- | --- |
| US DOE, fueleconomy.gov | Under-inflation costs about 0.2% of fuel economy per psi of average pressure drop. Proper inflation is worth 0.6% on average, up to 3%. |
| NHTSA survey, cited in Chalmers thesis | 0.55 bar below the recommended pressure cost 3.3% of fuel efficiency. |
| Polito thesis | 0.5 bar below recommended grew rolling resistance about 10%, worth 1 to 2% more fuel. |
| Chalmers thesis (Applied Mechanics) | On the NEDC city cycle, raising pressure from 2 bar to 3 bar cut fuel use by up to 5%. |

A useful self-check: after fitting the curve, predict the fuel penalty at a
given pressure shortfall and compare with the DOE rule of thumb. Agreement
within a few tenths of a percentage point means the curve is calibrated rather
than merely plausible.

Working values for a modern passenger tyre on asphalt:

- `F_hyst` around 0.3 reproduces the 10% rolling-resistance growth at minus
  0.5 bar.
- `p_opt` near 2.4 bar, with a soft rise above it.

## Pressure limits and load index

Never recommend a pressure without checking two separate ceilings.

**The tyre's rated maximum.** The max pressure is set by the load index, and
the SL and XL variants of the same size differ. For 195/45 R16: SL is load
index 80, 450 kg at 36 psi (2.48 bar); XL is load index 84, 500 kg at 42 psi
(2.9 bar). Sources: tirepressure.com size pages, and the load/inflation chart
at tirepressure.org.

**The vehicle's actual load.** A car that is lightly loaded relative to the
tyre rating is limited by contact patch area and grip, not by structure. It
therefore gains nothing from more pressure and loses grip and tread centre
wear. Check the per-tyre load against the rating before recommending an
increase at all.

VW placard figures quoted for the Polo 6N are 2.1 bar front and rear when
empty and 2.4 front and 2.9 rear fully loaded (owner reports on
polotreff.de). For a non-stock tyre size the placard's own note applies: the
figures on the fuel flap describe the standard fitment only, so the tyre's own
rating is the hard limit.

## Pressure also moves the rolling radius, and so the speedometer

More pressure deflects the tyre less, so the loaded rolling radius grows
slightly and the speedometer reads progressively lower against true speed.
Model the deflection as `load / (k0 * (p/p_ref)**0.85)`, with `k0` the
vertical stiffness in N/mm at the reference pressure, and subtract it from the
nominal diameter for both the fitted and the stock tyre before computing the
speedometer error.

The effect is small: a 0.5 bar change moves the speedometer error by well
under one percent, and for a tyre swap the size change dominates it. Include
it anyway, because it costs three lines and removes a question.

## The asymmetry worth stating

Over-inflation usually saves less than under-inflation costs, because the
realistic failure mode is a slow loss rather than a deliberate gain. Cheap
tyres lose pressure faster and drift downward with age, so the useful advice
is "check it and keep it at the placard", not "pump it up".

## Answer shape

Give the pressure table with litres and euros at both fuel prices, then rank
the change against the dominant lever of the trip. For a motorway route at
125 km/h, moving from the placard pressure to 2.5 bar is worth a few cents a
trip while moving from 130 to 100 km/h is worth several euros. State the
recommendation as a consequence of that ranking, and name the grip and wear
cost of going past the optimum.
