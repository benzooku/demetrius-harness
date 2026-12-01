---
name: polo-6n2-known-faults
description: Diagnose the user's VW Polo 6N2 faults.
---

# Polo 6N2 known faults

Car: VW Polo 6N2, 1.4 MPI 60PS, AUA engine. K-line only (no CAN).

## Known fault: P0170 + P0139
Both codes together are ONE fault, not two: the lambda sensor 2 (Sonde 2) is not switching.

## Known fault: airbag warning lamp
The airbag lamp needs VAG address 15 (terminal 15) present on the bus. Reading it requires:
- VAG-COM 3.11
- the 409.1 KKL cable

Without VAG-COM and the 409.1 KKL cable, the airbag lamp cannot be diagnosed even with a generic OBD2 reader.

## Tooling note
The car is K-line only. Generic ELM327/Bluetooth dongles without VAG-COM support cannot address terminal 15 or the lambda sensor bank reliably.
