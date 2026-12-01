---
name: device-fault-triage
description: Triage physical device faults from their symptom set.
version: 1
author: Hermes Agent
license: MIT
tags: [hardware, troubleshooting, consumer-electronics]
related_skills: [diagnose, principle-fix-root-causes]
---

# Device fault triage

## When to Use

For faults in a physical device the user owns, where you cannot touch the hardware yourself. Code and performance debugging live in `diagnose`; this is the hardware analogue.

Trigger on: "X stopped working", "buttons don't work", "display works but nothing responds", "it half works", any consumer device the user physically owns (appliance, tool, router, keyboard). Car faults with OBD2 codes or warning lamps go to `vehicle-diagnostics` instead.

The deliverable is a plan the user can execute in a parking lot with the tools they have, plus a confident statement of which part is dead.

## 1. Partition by subsystem before hypothesizing

A symptom set localizes the fault to a physical module. Build the device's partition map from the manual's component-names page and its detach/exploded diagrams, then state which module owns the dead function and which owns the live ones.

"Display and Bluetooth work, no button and no knob responds" means the control surface module, or its connector to the chassis, is dead. Not the main board, not the radio chip. Say this in the first paragraph: it is what makes the rest of the advice credible and it stops the user buying a replacement unit.

Every physical control on a detachable-panel device usually lives on that panel. Every display behind it usually lives in the chassis. Check this in the diagrams rather than assuming, then exploit the asymmetry: a live function proves the shared subsystems (power, main board, audio path) are fine, which removes them from the suspect list.

## 2. Ground every claim in the manual, do not recall it

Fetch the manufacturer's manual programmatically, see `references/manual-grounding.md` for the extraction recipe and URL patterns. Pull four things:

1. **The troubleshooting table**, usually the last numbered section. Quote its symptom to cause rows. The vendor frequently documents the user's exact symptom, and citing it makes the advice trustworthy.
2. **The component-names page**, to map functions to physical parts.
3. **The detach and exploded diagrams**, read with vision. They show which module comes off, where the connectors sit, where the reset hole is, and whether the LCD sits on the panel or in the chassis.
4. **Front-matter sections** "Cleaning the connector" and "How to reset your unit". These live in the "Before use / Important information" chapter, not the troubleshooting chapter. Grep for them instead of hunting by chapter.

## 3. Ordered ladder, cheapest reversible step first

Order steps by cost and reversibility, and give every step a decisive test that splits the remaining hypotheses:

1. **Free, no disassembly**: power cycle, factory reset, and settings. Some units have a key lock, a lockout mode, or a stuck "button held" state that kills every key at once.
2. **Non-destructive**: clean and reseat connectors, reseat the removable panel, inspect contacts.
3. **Opening the housing.**
4. **Replacing the module.** Find the part number and street price so the user knows the fallback cost before they start.

State the failure threshold for each step, so the user does not spiral: "if this does not fix it, move to the next".

## 3b. A percussive reseat is a legitimate diagnostic step

For detachable-faceplate head units (Kenwood KDC-BT73DAB / KDC-BT53U / KDC-5057SD share the IM362 manual), a dead keypad with a live display, RGB and USB is very often a mechanical contact problem, not a dead controller. Firmly reseating the faceplate, or a sharp tap on the panel edge while powered, restores the keypad by re-mating the connector and the panel's own contact pads.

Give this as step 2 before any teardown, and frame it as informative: if a smack fixes it, the fault was contact, and the user does not need to buy anything. It also confirms the main board, display and RGB driver are alive, because the panel's LEDs and the LCD are driven through the same connector area.

Also note the corroborating signal in the symptom set: display alive plus RGB alive plus USB alive plus Bluetooth audio alive means the fault is confined to the input path (keypad matrix + rotary encoder), never the main board.

## 4. A visual check of a connector is not proof

Contacts that look clean can be oxidized or flattened spring contacts that no longer reach their mate. Do not let the user's own visual inspection close the case. Say so explicitly, and back it with the vendor's own instruction to clean the connector with a swab. This is the most common way a user mis-scopes their own fault, and correcting it is often the entire fix.

## 5. Name the decisive test

Every fault has one observation that halves the search space: a beep, an LED, a mode change, a value that moves. Prefer tests that use a feature the device already has over tests that need a multimeter or a probe. Give it as a step the user can run: "press a button and listen for the key beep. Beep means the key matrix works and the fault is downstream. Silence means the matrix never reaches the board."

## 6. Deliverable format

- One paragraph naming the dead module and the reasoning from the partition map.
- The ordered steps, each with what to do, how to know it worked, and where to go if it did not.
- The fallback part with rough cost.
- One caveat naming what the recommended step cannot rule out.

Keep it a plan, not a journal. No forum lore presented as diagnosis, no wall of part numbers.

## 7. Remote control as a workaround

Before declaring a control surface dead, check whether the unit accepts an IR remote. The Kenwood IM362 manual never mentions remote control, so the manual will not tell you, but the vendor's accessory page does: KDC-BT53U lists the KCA-RC406 IR remote (discontinued, ~EUR 12-20 on the second-hand market, CR2025 coin cell) as a related accessory, and third-party listings for the RC-406 name KDC-BT73DAB and KDC-BT53U as compatible.

Give the part number and the battery type. Do not promise the general KENWOOD Remote smartphone app for these units: it targets DDX/DMX models, and the shared IM362 manual only mentions KENWOOD Music Control (iPhone) and Music Editor Light for file tagging on a computer, neither of which operates the head unit's buttons.

## Pitfalls

- Do not present forum anecdotes as diagnosis. Cite the manual, or label it explicitly as a known-good pattern from other units.- Do not recommend replacing the whole unit before the cheap ladder is exhausted.
- Never skip the reset step. It costs nothing and it does fix hung controllers.
- Do not assume sibling-model panels are interchangeable. Legends and trim differ even when the shell looks identical, and the DAB and non-DAB versions of the same chassis are usually not drop-in.
- If no manual can be found, still deliver the partition reasoning and the cheap ladder, and ask for the exact model number. The reasoning does not depend on the manual, only the citations do.
- Never claim the fault is fixed. You cannot touch the hardware; you are handing over a plan.
