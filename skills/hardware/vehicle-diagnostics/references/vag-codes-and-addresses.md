# VAG diagnostic addresses and code translation

## Why the address matters

VAG modules are not reachable through standard OBD2 modes. Each has its own diagnostic address on the K-line, and manufacturer-specific software must address it explicitly. A generic OBD2 reader (Torque, OBD Auto Doctor basic, most ELM327 apps) only speaks standard OBD2 and reaches the powertrain, which on VAG is address 01.

| Address | Module |
|---|---|
| 01 | Engine |
| 02 | Automatic transmission |
| 03 | ABS / brakes |
| 08 | Climate / HVAC |
| 15 | Airbag / SRS |
| 16 | Steering angle sensor |
| 17 | Instruments / cluster |
| 25 | Immobiliser |
| 44 | Power steering |
| 46 | Comfort system |
| 56 | Radio |

Address 15 is the one that trips people up: an airbag lamp on a K-line VAG needs address-level access, and a scanner that reports "no codes" has only looked at address 01.

## Code translation

VAG logs a generic SAE P-code plus a manufacturer-specific 5-digit number with a German fault text. The number carries more meaning than the P-code, so quote the number.

| P-code | VAG number | German fault text | Notes |
|---|---|---|---|
| P0170 | 16554 | Bank1: Kraftstoffbemessungssystem Fehlfunktion | Fuel trim out of range. Frequently paired with 17584 (Lambdakorrektur hinter Katalysator Regelgrenze erreicht) |
| P0171 | 16555 | Bank1: Gemisch zu mager | Mixture too lean |
| P0134 | 16518 | Bank1 Sonde1: keine Aktivitaet | Upstream O2 no activity |
| P0135 | 16510 | Bank1 Sonde1: elektrischer Fehler im Stromkreis | Upstream O2 circuit |
| P0136 | 16520 | Bank1 Sonde2: elektrischer Fehler im Stromkreis | Downstream O2 circuit |
| P0139 | 16523 | Bank1 Sonde2: Signal zu langsam | Downstream O2 response too slow |
| P0401 | 12385 | AGR Durchsatz zu gering | EGR insufficient flow |

### Reading a pair

- **16554 / 17584 together with 16523** = one fault. The post-catalyst lambda sensor is slow, so the ECU's long-term trim correction (computed from that sensor) runs to its limit and logs the fuel-metering fault. The upstream sensor keeps the actual mixture correct, so the user observes a healthy mixture and a lamp on the dash at the same time.
- 16523 alone can also coexist with an AGR fault (12385) and rough idle. Treat the AGR valve as a candidate only if that code is present too.
- 16554 is fuel METERING, not fuel pressure. German wording matters here: Kraftstoffbemessung is the lambda/trim system, Kraftstoffdruck is a different subsystem entirely.

### Sources of truth

- a6-wiki.de hosts a VAG fault-code table with the German texts.
- polotreff.de and polo9n.info are the model-specific forums; they carry the "same car, same code, what fixed it" patterns the generic code tables lack. Cite forum findings as patterns from the same platform, not as diagnosis.
- Code number plus fault text plus freeze-frame status (sporadic vs permanent) is what identifies the fault. The status byte comes from VAG-COM/VCDS, not from a generic reader.

## Bus by era

| Era | Bus | Protocol |
|---|---|---|
| Up to roughly 2004 VW/Audi, many European cars | K-line only, no CAN | ISO 9141-2 / KWP2000, 10400 baud, 5-baud init |
| From roughly 2005 on | CAN, often K-line plus CAN together | ISO 15765-4 |
| 6N2 (Polo facelift) | K-line on early build years, CAN added later | Check the specific car |

The Polo 6N (pre-facelift) has no CAN bus at all; the 6N2 gained CAN on later build years. When recommending an adapter for a pre-2005 VAG, a K-line-capable cable is mandatory.

## Engine codes for this platform

Polo 6N/6N2 petrol engine codes include AUA / AUB / AQQ (1.4 16V), AWY / BAY (1.2 MPI), AUC / AQT (1.0 MPI). The engine code is on the data label in the service book and on the timing-belt cover. Ask for it before quoting part numbers or firmware specifics.

## Reading the codes

Freeze-frame data (rpm, load, coolant temperature at the moment the fault set) is the highest-value output and is available in the cheap generic tier. Read it early: clearing the code destroys it.

Do not clear codes by pulling the battery on VAG. That also resets adaptation values and the radio code, and if the cause is still present the lamp returns within one start cycle anyway.
