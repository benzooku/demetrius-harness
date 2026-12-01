# OBD2 adapters, protocols, and the "adapter found, no ECU" failure

## The symptom

The app pairs with the adapter, reports the adapter present, but never finds an ECU. The adapter is detected, the car is not.

## Order of operations

Work top down. Each step either fixes it or rules something out.

1. **Force the protocol in the app.** Auto-detection tries CAN first and gives up there on a K-line car. Set the protocol explicitly: ISO 9141-2, and if offered, KWP2000 with 5-baud init. Disable CAN. In Torque this lives under Settings, OBD2 Adapter Settings; the label varies by version (some builds say "ECU Protocol").
2. **Reset the adapter.** Unplug the OBD plug from the car, wait 10-15 seconds, replug. Cheap clones latch into a broken state after a failed handshake and will not recover on their own.
3. **Close every other app using the link.** Bluetooth serialises: a diagnostic app still open on the PC holds the connection and the phone never gets it. This is the most common "works on the desktop, not on the phone" cause.
4. **Read the app's AT command log.** The app logs the raw commands it sends.
   - `ATSP0` then `SEARCHING...` and nothing after: protocol selection is the problem.
   - `ATRV` returns a voltage, then `NO DATA`: the adapter is healthy and the ECU is not answering on that protocol.
5. **Terminal test.** This splits adapter from app from car in two minutes. Any ELM327 terminal app will do:
   ```
   ATZ        -> chip version string
   ATSP3      -> ISO 9141-2
   ATSP5      -> ISO 14230-4 KWP2000, 5-baud init
   ATSP6      -> ISO 14230-4 KWP2000, no init
   0100       -> supported PIDs
   ```
   Run `0100` after each protocol. A non-empty PID list proves the adapter and the car are both fine and the fault is app configuration. `NO DATA` on all three means the clone cannot do K-line at all, and no app setting will change that.

## ATSP protocol numbers (ELM327)

| ATSP | Protocol |
|---|---|
| 1 | SAE J1850 PWM (41.6 kbaud) |
| 2 | SAE J1850 VPW (10.4 kbaud) |
| 3 | ISO 9141-2 (5 baud init, 10400 baud) |
| 4 | ISO 9141-2 (no init) |
| 5 | ISO 14230-4 KWP2000 (5 baud init, 10400 baud) |
| 6 | ISO 14230-4 KWP2000 (no init, 10400 baud) |
| 7 | ISO 15765-4 CAN (11 bit, 500 kbaud) |
| 8 | ISO 15765-4 CAN (29 bit, 500 kbaud) |
| 9 | ISO 15765-4 CAN (11 bit, 250 kbaud) |
| A | ISO 15765-4 CAN (29 bit, 250 kbaud) |

`ATSP0` means auto-detect.

## Adapter selection for a K-line car

- The **HS/MS switch** variants exist for Ford's two CAN speeds. HS-only or CAN-first clones are useless on a pre-2005 European K-line car. Avoid the HS/MS marketing.
- The **blue v.409.1 cable** (around 7-15 EUR) is the classic cheap K-line unit and works with VAG-COM and VCDS Lite, including for address-level work on airbag and ABS.
- The **cheap BT clone** is the usual "adapter found, no ECU" source. It may also have a poor Bluetooth serial bridge, which stays invisible on the PC if the working test ran over USB. Always ask which link the working test used.
- A **USB OTG cable** with a USB ELM327 sidesteps the Bluetooth module entirely and often rescues a BT clone whose radio is the problem.

## Software tiers for VAG

| Software | Reach | Notes |
|---|---|---|
| Torque | Powertrain only | Live data, custom gauges, custom PIDs. No VAG addresses, no VAG fault text, no freeze-frame in VAG format |
| OBD Auto Doctor | Powertrain basic tier | Good engine codes and live data on a cheap dongle. Confirm the paid tier's brand coverage before promising airbag access |
| VAG-COM 3.11 | All addresses incl. 15 | Free and old. Handles legacy ECUs better than current VCDS |
| VCDS Lite | All addresses incl. 15 | Paid, better labels, may struggle with old ECUs |
| ODIS Service | All addresses plus bidirectional | Dealer-level, expensive |

Torque's real value on an old VAG is the live lambda view for leak-versus-sensor discrimination, and custom gauges. It is not a diagnostic tool for that platform.

## Torque settings worth knowing

- Settings, OBD2 Adapter Settings: connection type (Bluetooth / WiFi / USB / serial), the paired device, and the protocol / baud selection. The protocol dropdown is the one that matters on K-line cars.
- Reset the adapter from the same screen when a connection attempt wedges.
- The app keeps a raw AT command log; open it before guessing.
