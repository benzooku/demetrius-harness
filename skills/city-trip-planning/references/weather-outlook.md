# Weather outlook for a trip date

Two Open-Meteo endpoints. The forecast endpoint has a rolling horizon; the
archive endpoint has history but no future. Know which one you are talking to
before you promise the user a forecast.

## 1. Try the forecast first

```bash
curl -s "https://api.open-meteo.com/v1/forecast?latitude=51.5074&longitude=-0.1278&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,wind_speed_10m_max,sunrise,sunset&timezone=Europe/London&start_date=2026-12-11&end_date=2026-12-14"
```

If the date is outside the window the API answers with an explicit error
naming the allowed range:

```json
{"error":true,"reason":"Parameter 'start_date' is out of allowed range from 2026-08-21 to 2026-12-07"}
```

That message is the signal to switch to step 2. Do not retry the same call
with a different date format, and do not silently substitute a nearby week.

## 2. Climatology from the archive

Query the SAME calendar days in previous years. Five years gives a usable
range and a real pattern.

```bash
for y in 2021 2022 2023 2024 2025; do
  curl -s "https://archive-api.open-meteo.com/v1/archive?latitude=51.5074&longitude=-0.1278&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max&timezone=Europe/London&start_date=$y-12-11&end_date=$y-12-14" \
  | python3 -c "
import json,sys
d=json.load(sys.stdin)['daily']
print('$y', list(zip(d['time'],d['temperature_2m_max'],d['temperature_2m_min'],d['weather_code'],d['precipitation_sum'])))
"
done
```

Use `timezone=` matching the city, otherwise sunrise/sunset come back in UTC
and shift the day. Coordinates: take the city's, not a landmark's, unless
the landmark is the point.

### What to extract

Not "the weather will be X". These five lines are what a plan actually needs:

1. Daytime high range across the years (typical band, not the extremes).
2. Overnight low range, and how often it dips below zero (frost risk).
3. How many of the four days had measurable precipitation in a typical year.
4. Wind, and whether it is coastal/riverside or exposed at height.
5. The worst-case year in the sample, and what it looked like.

Present it as a table of years so the user can see the spread, then one
sentence of "expect X, with Y likely".

## 3. Sunrise and sunset

```bash
curl -s "https://api.open-meteo.com/v1/forecast?latitude=51.5074&longitude=-0.1278&daily=sunrise,sunset&timezone=Europe/London&start_date=2026-12-11&end_date=2026-12-14"
```

If that is outside the forecast window, compute it instead: sunset is roughly
16:00 local time minus (latitude degrees - 40) * 4 minutes at the solstice
approximation, or just look the city and date up in a search. The number
matters because it sets the shape of the whole day.

## 4. WMO weather codes

| Code | Meaning |
|---|---|
| 0 | Clear sky |
| 1, 2, 3 | Mainly clear, partly cloudy, overcast |
| 45, 48 | Fog |
| 51, 53, 55 | Drizzle light, moderate, dense |
| 56, 57 | Freezing drizzle |
| 61, 63, 65 | Rain slight, moderate, heavy |
| 66, 67 | Freezing rain |
| 71, 73, 75, 77 | Snow fall, snow grains |
| 80, 81, 82 | Rain showers |
| 95, 96, 99 | Thunderstorm |

Drizzle is the one that ruins a plan and gets underestimated: it is light
enough to ignore and wet enough to soak a jacket over three hours.

## 5. Packing derivation

Derive the list from the numbers, do not copy a generic winter list:

- Low minus wind chill -> how warm the outer layer must be.
- Rain days count -> jacket over an umbrella, because a camera and a phone
  need a hand free.
- Frost nights -> if min is below 3 C, spare socks and a change for the
  evening are worth carrying.
- Daylight hours -> if under 9, one headlamp for the walk back is not
  overkill.

## 6. Put the re-check in the note

The plan is written days or weeks before the forecast lands. Give the user
the exact command to re-run, the date it becomes valid, and mark the status
in the note so a stale plan is visible as stale.

Suggested shape:

> Stand 22.11. Die belastbare Vorhersage reicht nur bis 07.12.2026. Für den
> 11.-14.12. gibt es noch keine echte Vorhersage. Konkrete Vorhersage am
> 07. oder 08.12. nachholen.

and the curl command in a code block so it can be pasted.
