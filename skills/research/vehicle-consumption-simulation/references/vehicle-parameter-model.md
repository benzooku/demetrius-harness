# Vehicle parameter model for consumption simulation

## Tyres, speedometer and gearing

Rolling diameter in mm for a tyre marked `W/A/R` (width mm, aspect ratio percent, rim inches):

```
D_mm = R * 25.4 + 2 * W * A / 100
```

Speedometer error and true road speed:

```
error      = D_stock / D_fitted - 1          # positive = reads high
true_speed = dash_speed / (1 + error)
```

Example: 195/45 R16 gives 581.9 mm, stock 185/60 R15 gives 603.0 mm, so the speedometer reads
3.6 percent high. Dash 130 is really 125.5 km/h. The same tyre change also makes the gearing
numerically shorter, because less distance is covered per wheel revolution.

Work the conversion in the same direction every time: the dash reading is the input the user
gives you, the road speed is what the physics uses.

## Torque and power must agree

`P_kW = T_Nm * rpm / 9549`. A published peak torque and a published peak power are often
inconsistent, because they occur at different rpm and the engine makes more power at the torque
peak than the quoted figure allows.

- Build the torque curve from the lower envelope of both: `T(rpm) = min(T_peak * shape(rpm), P_kW * 9549 / rpm)`.
  This guarantees the model never exceeds the stated power ceiling, which is what governs
  acceleration-limited results.
- Sanity check the resulting peak power against the quoted value. A curve implying 52 kW from a
  44 kW engine means the torque figure was pasted in without the power figure being checked.

Typical small petrol car (1.0 to 1.4 L NA, 44 to 75 kW, 2000 to 2010):

| Parameter | Value |
|---|---|
| Torque peak | 103 to 116 Nm at 3500 to 4000 rpm |
| Power peak | 44 to 55 kW at 5000 rpm |
| Gears (5-speed) | 3.42, 1.97, 1.40, 1.03, 0.82 |
| Final drive | 3.92 |
| CdA | 0.60 to 0.68 m2 |
| Crr on asphalt | 0.0105 to 0.0125, higher for budget tyres |
| Drivetrain efficiency | 0.88 |
| Accessory load | 1.0 kW |
| Fuel LHV | 42.5 MJ/l for E10 Super |

## Engine efficiency shape

Brake thermal efficiency is not constant. A workable shape:

- Peak about 0.29 at roughly 60 percent of available power.
- Falls off steeply at light load: `eta = eta_peak * (1 - 1.15 * (load - 0.62)**2)`.
- Penalise low rpm below about 1600 and high rpm above about 5000 for friction and pumping losses.
- Keep a floor around 0.05 so a bad input cannot produce an infinite fuel flow.

Power-limited acceleration is the mechanism behind most "why is my car so slow" surprises on a
44 kW engine: at 125 km/h the drag alone can absorb over half the available power, leaving
little for acceleration.

## Calibration against the user's own spend

This is the strongest validation available for this task.

1. Take the number the user quotes as their current cost for the same trip.
2. Convert it to litres using the fuel price they actually pay. A quoted spend and a requested
   price often differ; show both in the output.
3. Compare against the model at the speed they say they drive.
4. Report the match as a percentage. A model within a few percent of the user's real fuel bill is
   worth more than any amount of parameter fiddling.

If the model misses by more than about 15 percent, the usual culprits are CdA, Crr, the torque
curve, and whether the route elevation actually matches the sampled profile.

## Sensitivity: what usually drives the answer

For a motorway speed comparison, the result is dominated by the aerodynamic term, so:

- CdA is the largest single lever on absolute consumption but a small lever on the *difference*
  between two speeds.
- Mass and drivetrain efficiency move the difference most.
- Tyre rolling resistance matters at low speed, where rolling resistance is a large share of the
  total load.

Report the driver of the difference between scenarios, not only the driver of the absolute
number.
