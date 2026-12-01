---
name: vehicle-diagnostics
description: "Diagnose car faults: OBD2 codes, lamps, ELM327/Torque setup."
version: 1
author: Hermes Agent
license: MIT
tags: [automotive, obd2, diagnostics, dtc, elm327, vag]
related_skills: [device-fault-triage, diagnose, principle-fix-root-causes]
metadata:
  hermes:
    tags: [automotive, obd2, diagnostics, dtc, elm327, vag]
    related_skills: [device-fault-triage, diagnose, principle-fix-root-causes]
---

# Vehicle diagnostics

## When to Use

For a fault on a car the user owns, where you cannot touch the vehicle. The deliverable is a diagnosis the user can execute in a parking lot with the tools they have, plus a confident statement of which part or system is at fault.

Trigger on: error codes (P-codes or VAG numbers), "check engine light is on", "it stumbles when cold", "the adapter connects but finds no ECU", "my airbag lamp is on", any OBD2 adapter/app question.

Consumer electronics without fault codes live in `device-fault-triage`. Software bugs live in `diagnose`. Questions about how much fuel a trip costs or how speed changes consumption on a route live in `vehicle-consumption-simulation`.

## 1. Decode the code, do not trust the remembered description

The user's paraphrase of a fault is often a different system entirely. "Fehler mit dem Kraftstoffdruck" led a whole session down a fuel-pressure path while the actual code was **Kraftstoffbemessungssystem** (fuel metering), a lambda-trim fault. Different subsystem, no fuel pressure sensor involved.

- Read the code's own text before forming a hypothesis. Translate the code from its full description, not from the user's memory of it.
- A P-code is the **generic SAE** translation; the manufacturer's own code carries more detail and often a different framing. For VAG, a P-code maps to a 5-digit number with a German fault text. Look up the number, quote the number.
- When the same fault appears under two numbers (VAG logs the generic and a manufacturer-specific variant), that is one fault, not two. Say so explicitly.

References: `references/vag-codes-and-addresses.md`.

## 2. Establish the bus and the ECU map before naming a part

Which protocol the car uses decides every downstream recommendation, including what the adapter and app can possibly reach.

- **K-line only** (most VW/Audi up to roughly 2004, plus many other European cars): ISO 9141-2 / KWP2000 at 10400 baud, 5-baud init. **No CAN.** Any adapter advertised as CAN-first may be useless for it.
- **CAN** (later models, most cars from roughly 2005 on): ISO 15765-4.
- Know the model year and engine code before recommending hardware. The engine code is on the data label in the service book and on the timing-belt cover.

**Generic OBD2 reaches the powertrain only.** Torque, OBD Auto Doctor's basic tier, and most ELM327 apps speak the standard OBD2 modes and stop there. The airbag module, ABS, climate, instrument cluster, immobiliser and other body modules live at manufacturer-specific diagnostic addresses and need manufacturer-specific software.

VAG address map (the ones that matter most):

| Address | Module |
|---|---|
| 01 | Engine |
| 03 | ABS / brakes |
| 08 | Climate (HVAC) |
| 15 | Airbag / SRS |
| 16 | Steering angle |
| 17 | Instruments |
| 25 | Immobiliser |

The single most common misdiagnosis in this domain: the user reads no codes, concludes "no fault", and the lamp stays on. The tool searched the engine, not the module that owns the lamp. **When a lamp is on and the generic reader found nothing, the generic reader is the wrong tool, not the car.**

## 3. Match the tool to the question, cheapest tier that answers it

| Need | Tool | Cost |
|---|---|---|
| Engine codes, live data, freeze frame | Any ELM327 + OBD Auto Doctor / Torque | 10-40 EUR |
| VAG fault text, status byte, freeze frames, **all modules incl. airbag/ABS** | VAG-COM 3.11 or VCDS Lite + blue v.409.1 K-line cable | 8-15 EUR total |
| Dealer-level bidirectional work, coding, programming | ODIS / VCDS full | 200 EUR+ |

For old VAG cars the old free **VAG-COM 3.11** is often the right answer where current VCDS versions struggle with the legacy ECUs. Say that when the car is old.

For a K-line car, the cheap blue v.409.1 cable plus VAG-COM reads and clears airbag and ABS faults on a 6N2, where generic BT adapters fail at exactly that.

### 3a. "Is there one connector that speaks every manufacturer standard?"

No, and the reason is structural. **Protocol coverage and module access are different problems.** An adapter can speak every bus and still not read the airbag module, because airbag codes live at a manufacturer-specific diagnostic address on a manufacturer-specific variant of the bus, and the reverse-engineered software for that address is separate work.

Rough coverage tiers, useful for setting expectations:

- **ELM327 clone (the 10-30 EUR tier):** the five legislated OBD2 protocols only (J1850 PWM/VPW, ISO 9141-2, ISO 14230-4 KWP2000, ISO 15765-4 CAN). Powertrain only for every app.
- **vLinker MC+ / iCar Pro (30-50 EUR):** the five plus GM SW-CAN and Ford MS-CAN. Still standardised OBD2 semantics, so still powertrain for third-party apps.
- **OBDLink MX+ (about 250 EUR):** the widest protocol coverage in the consumer tier, and ScanTool publishes a per-make list of OEM-enhanced modules including SRS. Its VAG coverage is CAN-era, so a 2003 K-line Polo is out of range.
- **Autel MaxiSys / Launch X431 (500-2000 EUR):** dealer-grade multi-brand, reads SRS and ABS across most makes and models. K-line VAG support on the cheaper tiers is patchy, the expensive tiers cover it.
- **VAG-specific:** ODIS Service + VAS 5054A, or VAG-COM / VCDS. Narrower brand coverage, deeper within VAG, and the only tier that reaches address 15 on an old K-line car.

**The VAG-specific tier is the right answer for an old VAG car, not the wide one.** Buying an OBDLink to read a 2003 Polo airbag module is solving the wrong problem at 25x the price.

### 3b. VCDS full vs VCDS-Lite, and the "dumb interface" rule

Ross-Tech is explicit: **full VCDS does not work with third-party interfaces at all**, and CAN-bus cars need a genuine Ross-Tech interface. **VCDS-Lite** is the free tier and it *does* work with a plain "dumb" ISO-9141 K-line interface, which is exactly what the blue v.409.1 clone is. Polotreff confirms v.409.1 plus VCDS-Lite reads and clears airbag and ABS on the 6N2.

Ross-Tech also states flatly that **ELM-chip interfaces will definitely not work** with VCDS-Lite, because those tools depend on a RAW mode the ELM327 does not implement. This kills the Bluetooth ELM327 for VAG address work, not just for the phone.

Practical consequence for the user: a BT ELM327 over a Windows virtual COM port will enumerate and then fail at the ECU, and that failure looks like a software problem. It is not.

VAG-COM 3.11 is XP-era software. Run it in a **Windows XP virtual machine**, never on the host, because a bad session on modern Windows can throw error 65535 and in the worst case damage an ECU.

## 4. Adapter/app setup ladder for "adapter found, no ECU"

This is the single most common OBD2 support question and it has a fixed order. Work it top down:

1. **Force the protocol in the app.** Auto-detection drifts toward CAN and dies on a K-line car. Set the protocol explicitly to ISO 9141-2, and if the app offers a KWP2000 5-baud option, try it too. Disable CAN.
2. **Reset the adapter.** Unplug the OBD plug from the car, wait 10-15 seconds, replug. Cheap clones latch into a broken state after a failed handshake.
3. **Close other apps holding the link.** The adapter serialises over Bluetooth: a diagnostic app still open on the PC keeps the phone from connecting. This is the top cause of "works on my computer, not on my phone".
4. **Read the app's raw AT log.** It shows the actual commands. `ATSP0` followed by `SEARCHING...` and nothing after means protocol selection failed. `ATRV` returning a voltage then `NO DATA` means the adapter is fine and the ECU is not answering on that protocol.
5. **Terminal test to split adapter from app.** In any ELM327 terminal app: `ATZ` (expect the chip version), then `ATSP3`, `ATSP5`, `ATSP6` and `0100` for each. `0100` asks which PIDs the ECU supports. Any non-empty answer proves adapter and car are both fine and the fault is app configuration. All `NO DATA` means the clone cannot do K-line at all, and no amount of app configuration will fix it.

Reference: `references/obd2-adapter-and-protocol.md`.

**Ask which link the successful test used.** "Works with the app on the PC" versus "works over USB" splits the problem in half: if the working test was USB, the Bluetooth module of the clone is suspect and app settings are irrelevant.

## 5. A DTC pair is usually one fault

Do not chase two codes as two problems. Read them together and find the shared cause.

- **P0170 (fuel trim out of range) together with P0139 (downstream O2 slow response)** is one fault: the post-catalyst lambda sensor is slow, so the ECU's long-term trim correction runs to its limit. The upstream sensor keeps the actual mixture correct, which is why the user sees "the mixture is fine" while the lamp is on. That is the signature, not a contradiction.
- P0139-type codes are often logged during deceleration, when the ECU cuts fuel and expects a fast sensor response. A code that "keeps coming back after a few days" fits a fault that only trips in that window.

**Discriminate leak versus aged sensor with live data.** Watch Sensor 1 and Sensor 2 together, engine warm, around 2000 rpm:

- Sensor 2 sits low and nearly still, no switching: exhaust leak upstream of the sensor, diluting the gas it sees.
- Sensor 2 switches but sluggishly: the sensor itself.

That single observation splits the remaining hypotheses better than any code text.

**Refine by the actual voltage, not just "does it move".** On a narrowband VAG sensor:
- **Flat at ~0.435 V** (stoichiometric midpoint, zero amplitude): dead or unheated sensor. The midpoint is the "no signal" resting value.
- **Flat low at ~0.2-0.3 V**: diluted exhaust, so look for a leak upstream of Sonde 2.
- **Small-amplitude, slow oscillation around 0.435 V**: aged sensor, the classic P0139 "slow response" signature.

Note the tension: P0139 literally means the sensor *does* switch, only too slowly. A completely dead sensor tends to throw P0137 (no activity) or P0138 (high voltage) instead. So when a user reports "constant X volts", graph the channel over 60 s idle and 30 s of revving before concluding "dead".

**Trims close the intake-leak question.** Long-term and short-term fuel trim near 0 % rule out an unmetered intake leak (a leak drives trim strongly positive, i.e. the ECU adding fuel) and rule out a leak upstream of the pre-cat sensor. Trims stay clean with a leak *between* the pre-cat sensor and Sonde 2, because the closed loop never sees that segment. Use the trim numbers to narrow the search space before naming a part.

**6N2 Sonde 2 part numbers.** The downstream sensor (Diagnosesonde, 4-pin) is OE 030 906 262 with variants A/C/F/N; 06A 906 262 also appears in catalogues. Roughly 30-40 EUR street price. The pre-cat Regelsonde has a 5/6-pin connector, so pin count tells the two apart. Always match the number stamped on the removed sensor rather than trusting a catalogue listing.

## 6. Physical checks before buying parts

For lamps that come back after every code clear, the electrical path is more often at fault than the module:

- **Corroded or poorly mated connectors.** Yellow-coded airbag connectors under the seats on VAG. Unplug at ignition off, spray contact cleaner into the pins, refit. Clean-looking contacts are not proof.
- **Clock spring / slip ring** in the steering wheel. Prime suspect on any car where the wheel or trim was ever removed, and it also fails with age. Symptom often "driver side airbag resistance too high", and it returns immediately after clearing.
- **Switches in the wrong position.** A deactivation switch unplugged or keyed wrong logs a fault on ignition-on. It is a wiring state, not a defect.
- **Battery voltage and grounds.** At rest above roughly 12.5 V, and not dipping below roughly 9.5 V while cranking. Low or unstable voltage sets SRS faults *and* disturbs lambda and trim behaviour. Cheap to measure with a multimeter and it explains faults that "keep coming back after every clear" across two unrelated systems.
- **Stored crash data.** A recorded deployment keeps the airbag lamp on regardless of anything else. Ask whether the car ever had accident repairs.

### 6a. Where the airbag wiring actually is on a 6N/6N2

The generic "yellow plug under the driver seat" advice is borrowed from Golfs and is usually wrong for a Polo. Verified layout:

- **Driver airbag:** yellow connector at the steering wheel, part of the clock-spring assembly, behind the trim / horn button. Bridge resistance with the counterpart unplugged is about 10.2 ohm.
- **Passenger airbag:** yellow connector **under the passenger airbag**, reached by removing the glove box or the small tray (Ablagefach) and looking upward.
- **Under the seats:** usually **no yellow plug**. The 6N/6N2 has no side airbags in most trims, so a yellow seat connector only exists on cars with side airbags (GTI and similar). What you normally find there is a **white** connector for the seat-occupancy sensor mat (Sitzbelegungsmatte, a known failure that lights the airbag lamp) and a **green/black** connector for seat heating.

**Glove box versus passenger airbag.** The passenger side has a big glove box only if the car has **no** passenger airbag. With a passenger airbag there is instead a small tray under the airbag. Do not promise the user a glove box, check which they have.

**Passenger airbag deactivation switch.** Not a given on the 6N2. The switch existed from the 6N2 generation onward and even then not on every car; early 6N2s and all reimports have none. Where fitted it lives in the glove compartment in a black field, reported as the **left** side by multiple 6N/9N owners, while on later Polos it sits on the **door-side end wall** of the glove box labelled "Passenger Airbag On/Off". Tell the user to check both the left field and the door-side wall. If no switch exists the airbag cannot be deactivated, which is also a legal problem for a rear-facing child seat in the front.

**Tools for VAG address 15 on a K-line car.**
- VAG-COM 3.11 plus a blue v.409.1 KKL USB clone (5-15 EUR total) is the community-proven path on the 6N2. Version 3.11 is the right one for these old ECUs, 4.x is not.
- **MPPS v18 does not work with VAG-COM 3.11.** It is an ECU programmer speaking its own flash protocol, not a general VAG diagnostic interface.
- **A Bluetooth ELM327 will not work with VAG-COM 3.11 or VCDS-Lite.** Those need a plain ISO-KKL interface; the ELM327 is a processor and lacks the RAW mode they depend on. It will enumerate as a COM port and then fail at the ECU.
- The BT ELM327 stays useful for Torque gauges and generic OBD2, which is enough for lambda work.

**Engine codes:** 1.4 16V on the 6N2 is AUA/AUB/AHW. 1.2 is AWY/BAY/BMD, 1.4 TDI is AMF.

**Consumption figures for the 1.4 60 PS** (44 kW, 116 Nm, 983 kg kerb) belong to `vehicle-consumption-simulation`, which also holds the tyre rolling-diameter and speedometer-error maths for non-stock wheels.

## 6a. Reading and writing the ECU flash (ME7 family, and the Polo 1.4)

**The 6N2 1.4 16V 60 PS.** Motor code **AKK** or **AUD** (both 44 kW / 60 PS, 1999-2001). The ECU is Bosch **ME7.5.10**, VAG part 030 906 032 BD or AP, Bosch part 026 120 767 / 026 120 751, 512 KB flash (AMD 29F400). The 1.4 16V is **naturally aspirated**, so there is no boost map, only fueling, ignition and torque limiters.

**Free tooling that works, in the order you need it:**
- **NefMoto ME7 ECU Flasher** (free, nefariousmotorsports.com wiki). Reads and writes the flash over OBD in boot mode. Requires a **dumb FTDI KKL cable** (raw serial passthrough). Read takes about 5 minutes, write about 3.5. Galletto and MPPS are explicitly listed as **unsupported** because they are not dumb-mode cables. It does **not** edit maps and does **not** fix checksums, it only flashes.
- **ME7Sum** (open source, github.com/nyetlabs/ME7Sum, also nyet.org/projects/ME7Sum). Checksum checker and corrector. `me7sum image.bin out.bin` rewrites stored checksums, `ME7Check out.bin` verifies before you flash. Must be run after editing or the ECU refuses the flash.
- **Map definition files** (what the user means by "mapping files"): **files.s4wiki.com/defs** publishes per-ECU-part-number definitions as `.xdf` (TunerPro), `.kp` (WinOLS map pack), `.json` and `.csv`. Each ME7 zip includes a `-tuner.xdf` subset with just the tuning maps. Generated by the open-source me7-logger and xdfkit. Extensive coverage of the 1.8T and 2.7T VAG ECUs.
- **ecuedit.com** forums are where people request and share DAMOS/A2L definitions per part number. The "Search Damos, A2L, Mappack" threads are the place to look for the 1.4.
- **Free editors:** romHEX14 (open source, cross-platform, full A2L/DAMOS, 150+ ECU definitions, covers ME7), Ecuno (browser-based ME7/ME7.5 editor with checksum correction), MTX Tuning Editor, TracQi MxT (open source, TunerPro XDF based), Onebyte.
- **Paid, ready-made stage 1 per exact part number:** ziptuning, auto-remap, cartELematics, 30-100 EUR.

**Honest answer about the 1.4:** nobody tunes a 60 PS naturally aspirated 1.4 because there is almost nothing to gain, and that is exactly why map packs for it are scarce. If he wants maps for his own 1.4 he will likely have to build the definitions himself from a dump. If the ME7.5.10 interest is about a **different car** (an Audi), the 1.8T and 2.7T definitions are abundant.

**Warning to give:** boot-mode flashing with an unknown state can brick the ECU. Battery on a charger is mandatory, never flash with the engine running. Always dump and keep the original before writing anything.

## 7. Read the codes before you clear them

The code and its freeze-frame data are the data. Clearing first destroys the evidence.

**Do not advise pulling the battery to clear codes.** On VAG that also resets adaptation values and the radio code, and if the cause is present the lamp returns within one start cycle anyway. Read, diagnose, fix, then clear with the tool.

Freeze-frame data (rpm, load, coolant temperature at the moment the fault set) is the highest-value output and is available in the cheap tier. Get it early.

## 8. Deliverable format

- One paragraph naming the fault and the reasoning, with the code translated and the VAG number quoted.
- Ordered steps, cheapest and most reversible first, each with what to do and how to know it worked.
- The fallback part with a rough street price, and whether a specific part number fits.
- One caveat naming what the recommended step cannot rule out.
- Safety and legality flagged where they apply: an airbag lamp means the airbags may not deploy, and it fails the TUV/HU.

Keep it a plan, not a journal. Forum posts are pattern evidence, not diagnosis. Label them as such.

## Pitfalls

- Do not trust the user's remembered description of a fault code. Decode the code text; the paraphrase can point at a different subsystem entirely.
- Do not treat a generic OBD2 "no codes found" as "no fault". It only searched the powertrain. Airbag and ABS lamps need address-level access.
- Do not recommend CAN-only adapters for a K-line car. Check the model's bus before recommending hardware.
- Do not let two DTCs become two repair paths when they are one fault.
- Do not let the user clear codes before the codes are read.
- Do not tell them to pull the battery to clear codes; it resets adaptation values and the radio code.
- Do not present forum lore as diagnosis. Cite it as a known-good pattern from other cars of the same platform.
- Never claim the fault is fixed. You cannot touch the car; you are handing over a plan.
