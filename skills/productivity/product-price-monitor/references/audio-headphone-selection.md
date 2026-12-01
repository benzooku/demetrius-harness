# Audio gear selection (headphones, earbuds)

Domain notes for ranking audio hardware on requirement constraints rather than
cost-per-year. Use with SKILL.md Phase 0.

## The axes users forget to state

Ask about or check these before ranking. Each one has silently changed a
recommendation when it was missed.

| Axis | Why it decides | Where to read it |
|---|---|---|
| Codec vs. the user's own stack | A codec the source platform cannot encode is a dead feature. | Source OS audio stack, not the product page. |
| Codec vs. the user's exact handset | On Android, codec support is fixed per device, not per OS version. Two phones on the same Android can differ; a mid-range handset may lack the codec the OS nominally supports. | The handset's spec page, and the codec list in its own developer options — not the OS version. |
| Hardware volume control on the headset | With the OS-side clamp no longer escapable on current Android, the headset's own buttons, dial or stick are the only way to exceed the phone's nominal 100 %. | Spec table "Steuerung" plus a review note on whether volume is a physical control. |
| Battery WITH the main feature on | Manufacturers quote the headline figure with ANC/ANC-off; the usable figure is the one with the feature enabled. | Spec table's "mit ANC" number. |
| Battery WITH the codec on | On TWS the codec itself is a second battery multiplier, independent of ANC. The same pair can run 10 h with AAC+ANC and 5 h with LDAC+ANC. | OEM per-codec/per-mode battery table. |
| Wired input (3.5 mm / USB-C audio) | Sets both the volume ceiling and the video-sync behaviour. | Spec table "Anschluss". |
| USB-C lossless input | A USB-C port that accepts a digital audio input removes codec negotiation and lip-sync from the equation entirely for laptop and TV. | Spec table "Anschluss", plus whether it is input-only or also charges. |
| IP rating vs. sweat exposure | IPX4 is fine for light indoor training; running needs IPX5+ or over-ear. | Spec table "Geräteeigenschaften". |
| Glasses / eyewear | Over-ear cups clamp the temple arm; on-ear shells break the seal entirely. | Review sections, not spec tables. |
| Heat build-up under the cups | Over-ear cups trap heat; a pair that sweats after 45 min fails an all-day wear case regardless of sound. | Long-session reviews, look for sweat/heat language. |
| Multipoint | Laptop + phone simultaneously is the default expectation, not a bonus. | Spec table "Multipoint". |
| Physical controls vs. touch | Touch panels are a usability regression over a button or a dial, and are not an app preference. | Spec table "Steuerung". |
| Companion-app depth | The app is the only place EQ depth, ANC mode choice, spatial audio and firmware live. A brand with three tone sliders and a brand with parametric EQ are not the same product to the user. | Manufacturer app store listing plus editorial app comparisons. |
| Where settings live | A setting in the OS applies only on that machine; a setting written into the headset travels with it. The user needs to know which of the two a recommendation depends on. | Split the answer by layer, see below. |

## Codec reality by source platform

The headphones' codec list is useless on its own. What matters is the
intersection of what the device supports AND what the source can encode.

- **Android** encodes SBC and AAC on every device. The hi-res codecs are
  **per-handset, not per-OS**: a given handset's list is fixed by its chipset
  and the OEM's firmware, so two phones on the same Android version can
  differ, and a mid-range handset can ship with LDAC and aptX Adaptive
  absent while a flagship ships with both. Verify the user's exact handset
  model; the OS version alone decides nothing.
- **iOS** encodes SBC and AAC only. A device whose headline feature is LDAC or
  LHDC gains nothing on iPhone.
- **Windows** does not expose LDAC in the stock A2DP stack. The built-in
  Microsoft stack offers SBC, AAC, aptX Classic, and (on select Qualcomm-radio
  systems) aptX Adaptive. LDAC on Windows needs a third-party driver stack
  (for example a WARP-style driver on a Qualcomm-based USB dongle), because
  codec exposure is decided by the OS stack rather than by the adapter's
  silicon. So on a desktop, a headset's LDAC badge is usually inert until a
  specific dongle and driver are installed, and aptX Adaptive is the realistic
  ceiling for a plug-and-play PC setup.
- **Linux / PipeWire** encodes SBC, AAC, aptX (needs the aptX plugin package),
  LDAC (decoder support has been in PipeWire core for a while; verify the
  version in use), and LC3/LE Audio on recent PipeWire. aptX Adaptive,
  aptX Lossless, and LHDC are effectively absent — treat "Hi-Res" badges
  naming those as worthless for a Linux source.

Consequence: rank only the codecs that BOTH ends support, and check the
handset first because it deletes branches rather than tilting them. A
higher-priced model whose extra codec is unusable on the user's own machine
is not the better buy, and a cheaper-looking model whose extra codec the user
will actually use can outrank it despite looking identical on paper.

## Aesthetics as a hard constraint

When the user names a look they liked ("I liked the look of the X"), that is a
constraint with a small candidate set, not a preference to weigh last. Two
moves make it tractable:

- **Resolve the design language to a brand, then research that brand in the
  target category.** The named item identifies a design language; the same
  brand usually sells in the form factor the user is now shopping for, often
  one tier of price above the user's stated budget. That gap is the answer to
  give, not a reason to recommend a worse-looking alternative.
- **Judge the design on the wearer's head, not in the product photo.** Read
  reviews for whether people say the look survives being worn, and whether the
  shape suits eyewear. Aesthetic-only praise in a roundup is worth less than a
  wearer's account of how it reads in public.

### Aesthetic polarity: which end of the axis the user means

"Design matters" is under-specified, and the two poles select **disjoint**
candidate sets. Getting the polarity wrong does not tilt the ranking, it
deletes the entire class the user wanted.

| Pole | Reads as | Typical language | Candidate archetypes |
|---|---|---|---|
| Statement | deliberately visible, object-like | transparent panels, exposed mechanism, visible screws, brass fittings, retro-amplifier styling | industrial-design brands, vinyl-inspired lines |
| Understated | quiet, fits on any head | matte monochrome, minimal seams, no visible controls, muted pastels | audio-first houses, travel and premium-electronics lines |

Resolution moves, in order:

1. **Read the complaint about the gear they are replacing.** A user who says
   their current pair "looks stupid to wear" wants the understated pole, even
   if the brand they name in the same breath is a statement-design brand. Their
   irritation is the better signal of direction than their taste reference.
2. **Check whether the named reference and the complaint point the same way.**
   If they conflict, that conflict is the ambiguity. Resolve it explicitly in
   the reply rather than silently picking one pole, and say which pole you
   assumed.
3. **Do not let the brand name carry the decision by itself.** A brand can own
   both ends (a transparent in-ear line and a plain over-ear line), so a brand
   is a way into the catalog, not the answer itself. Filter the brand's
   catalog by polarity afterwards.

This polarity question is branch-eliminating, so it belongs in the batched
question asked before the research rounds, alongside form factor and codec.
Spending four research rounds on transparent and brass models before learning
the user wanted discreet black and white is the expensive version of getting
it wrong.

### Where hi-res codec badges actually live

The elegant understated tier and the hi-res codec tier are largely different
tiers, which means the design the user wants can cost them the codec their
platform wants.

- Premium-codec branding (LDAC, aptX Adaptive, aptX Lossless, LHDC) clusters
  in the value tier, where the badge is a selling point against the
  established houses.
- The understated design houses frequently ship AAC and SBC only, or aptX HD.
  A budget-tier model may out-spec a design-tier model on codec while looking
  exactly like it.
- Treat "the one I want" and "the one with the codec" as two candidates and
  price the trade explicitly, in the same row. Do not silently resolve it by
  dropping the codec, and do not silently resolve it by recommending something
  the user already called ugly.

### Sibling model names are not the same product

Near-identical names in one brand's line can differ in form factor, wireless
capability, and price class: a wired studio flagship and its wireless sibling
may share a name plus a suffix while differing in every axis that matters,
and the flagship's price lands in a different tier entirely. Before quoting any
price, confirm the exact suffix means the wireless variant in the target form
factor. Search results interleave both and the flagship's page reads as
authoritative.

The same collision happens **across brands**, and it is worse because the two
products have different manufacturers and different spec sheets. One model
number can be a wireless ANC headset from one house and a wired boutique
planar from another, with nothing but the name in common. The wired one then
looks like the authoritative spec sheet while the wireless one is the product
the user actually owns. The tell is a contradiction in the search results: a
Bluetooth codec list and a USB-C charging port on one page, a planar driver
and a fixed cable on another. When the results disagree on the physical form
factor, resolve it by asking which one the user has, and say which reading
you assumed before quoting any spec or price.

### Design language transfer is a legitimate finding

When a budget-tier model is explicitly reported as borrowing a premium
house's styling cues, that is evidence for its place in the understated tier
and it is worth quoting, because it justifies the price without inventing
qualities the reviewers did not find.

### A brand renumbering across parallel lines breaks generation matching

When a house restructures its range, the same generation number can refer to
different products in different lines, and a price list then shows several
near-identical names at different prices. Resolve the product's identity
before quoting its price, using the spec table as the tiebreak:

- A successor to a long-running model is usually labelled by what it
  *replaces*, while a refreshed flagship in a parallel line carries the same
  generation number as the entry-level line.
- Read the generation off a feature delta (codec set, ANC hardware, port
  layout), not off the name and not off the price position. The lower-priced
  entry in the pair is frequently the *newer* generation of its line.
- When two lines both have a "2nd generation", the one with the newer
  hardware is the one whose street price collapses first once it is
  superseded. Check what the entry-level line's newest model actually
  replaced.

The failure mode is quiet: the wrong price looks precise and authoritative,
and the user notices it because they are reading the same listings.

### Verifying a premium-tier pick against several full reviews

When the user doubts whether a higher-priced candidate is worth the money, or
asks for more reviews, the question is no longer "what does the spec sheet
claim" but "what does the money actually buy". Search snippets carry a
headline and a paraphrase; they cannot carry the trade-offs that decide the
gap. Pull the full reviews and read for the specific axes that separate the
tiers:

- **Does the tonal character shift when the headline feature is enabled?** A
  review that notes the ANC barely alters the tuning, or that it adds only a
  light veil, describes a materially better product than one that reports a
  tonal shift. This is a first-order finding for a premium ANC headphone.
- **Headroom above the normal listening level.** A review that says the user
  rarely needs to push past ~80 % volume describes a different product from
  one that reports the output is capped. Quote the headroom, not the driver
  size.
- **How the sound is tuned by intent versus by omission.** A bass that is
  described as polite, restrained or restrained-for-bassheads is a deliberate
  house signature. Surface that as a preference the buyer may or may not
  want, rather than reporting it as thin bass, because the same review will
  call it controlled and clean.
- **Serviceability as the differentiator.** Replaceable pads, a replaceable
  headband and a serviceable battery are what a durability-driven buyer
  actually gets for the premium. Reviews that describe the product as
  engineered to outlast a warranty cycle are worth quoting in the
  recommendation.
- **The app gap, honestly.** Compare the premium candidate's app against the
  cheaper one's on the specific features the user asked about (EQ depth,
  hearing test, ANC mode control), not on a general quality adjective. The
  premium product can lose here, and the buyer needs to know.

Also check whether the reviewer flags what the premium tier *does not* fix:
small or shallow ear cups, headband pinch, a weak ANC floor, a firmware
onboarding snag. Those are the reasons a price gap does not close.

## Volume: why "not loud enough" happens

Two distinct mechanisms, and the fix differs.

- **Internal amplifier ceiling.** True wireless earbuds have a small amp;
  their maximum output is capped well below what a 40 mm over-ear driver at
  16 Ω delivers from the same phone. Over-ear wins the volume fight outright.
  Compare sensitivity (dB/mW) and impedance; lower impedance with higher
  sensitivity means more output per volt.
- **OS-level absolute volume.** Phones apply their own volume mapping over
  Bluetooth, which can clamp the headset below what the hardware could
  deliver. Check this before blaming the hardware.
  - **Current Android no longer ships a user-facing way to disable it.** The
    "Disable absolute volume" developer option has been removed from
    recent releases, and Google has stated this is intended behaviour rather
    than a bug. Do not point a user at that toggle without first checking
    their handset; a recommendation they cannot find reads as a broken
    answer.
  - The remaining lever is **the headset's own volume control**. A model with
    physical volume buttons, a dial, or volume on a joystick/stick can be
    driven past the phone's nominal 100 % and is not clamped by the phone at
    all. A headset whose volume is settable only through the companion app or
    a touch gesture inherits the phone's ceiling and cannot escape it.
  - So treat **hardware volume control on the headset as a purchase axis**,
    not a convenience. It is the only portable fix for the clamp. Note the
    trade-off when recommending it: with volume controlled on the headset,
    the phone's volume buttons stop working for that device.

When a user reports "too quiet" for a specific past model, search whether that
model is known for a capped output, and say so — it converts a vague complaint
into a checkable spec.

### The Linux half of the volume problem

PipeWire has used hardware volume since 0.3.26, which couples the headset's
volume to the system volume and makes the system slider coarse and, on some
headsets, uncomfortably loud at its lowest step. This is the Linux counterpart
of the Android absolute-volume clamp and it is the same class of complaint.

- Disable it per user through WirePlumber, in
  `~/.config/wireplumber/bluetooth.conf.d/` (WirePlumber 4.x and below:
  `bluetooth.lua.d/`), with `bluez5.enable-volume = false` in the
  `monitor.bluez.properties` override. Home Manager can drop that file in.
- Do not assert a WirePlumber version suffix without checking the user's
  config; the path changed between major versions and a wrong path silently
  applies nothing.
- The phone-side counterpart is not a toggle the user can flip on current
  Android (see the volume section). The clamp there is handled by choosing a
  headset with hardware volume control. Say that instead of pointing at a
  developer option that no longer exists.

## Where settings live: OS-side vs device-side

A question like "what app changes the EQ" has no single answer, because the
answer splits by layer. Say which layer each recommendation serves, because
the user is usually listening on more than one device and a fix that covers
only one of them will read as a broken product.

| Layer | Where it runs | Travels with the device? | Tool |
|---|---|---|---|
| OS-side EQ | On the machine playing the audio | No — laptop only | EasyEffects (PipeWire) on Linux; built-in equaliser elsewhere |
| Device-side EQ | Written into the headset by the manufacturer app | Yes | Manufacturer companion app |
| Codec / protocol | Negotiated per source | Per session | LDAC, aptX, AAC — see the codec table above |
| Volume ceiling | Headset amplifier, or OS mapping over Bluetooth | No | See the volume section above |

- **EasyEffects** is the Linux answer for EQ: a native PipeWire front end with
  parametric EQ, limiter, compressor, convolver and AutoEq matching. It runs
  as a PipeWire filter in real time and sits between the source and the output
  device. It exists in nixpkgs and Home Manager has a module for it.
- **EasyEffects must be running with a loaded profile or the EQ does not
  apply.** Autostart is the usual failure: the app opens, the profile is not
  the active one, and the user hears no effect. Treat autostart plus profile
  selection as part of the setup, not an optional extra.
- **Device-side EQ is what covers the phone and the TV.** When the user asks
  how to tune the headset itself, the manufacturer app is the only answer, and
  the headset's own app quality becomes a purchase criterion.
- **App quality varies enormously between brands at the same price.** A brand
  shipping parametric EQ plus hearing test and multipoint management is a
  materially better buy than one shipping three tone sliders, even when the
  audio hardware is comparable. Rank the app when the user cares about
  configuration, and quote what the app actually exposes rather than "has an
  app".
- **A wired or USB-C input sidesteps most of this.** Lossless digital audio
  over USB-C removes codec negotiation, and a wired path bypasses both the
  Bluetooth volume clamp and the codec battery penalty. When the user asks
  about EQ apps, check whether a cable would answer the need more directly.

## Codec choice and battery are one axis, not two

Turning on a high-bitrate codec raises radio power draw, and on true wireless
the effect is large enough to halve usable runtime. A model can therefore be
the right codec choice and the wrong battery choice for the same user.

- **Read the per-mode battery table, not the headline.** OEM pages often list
  a ladder of runtimes (codec off/ANC off, codec off/ANC on, codec on/ANC on).
  The user's day is decided by the worst cell they will actually use.
- **Split the day across codec modes.** Desktop listening over a wired or
  USB-C path does not spend radio power at all, so the codec matters mainly
  for the mobile part of the day. Advise enabling the high-bitrate codec for
  desktop sessions and dropping to the efficient codec for commuting.
- **Prefer a wired input over a codec upgrade** when the user wants both long
  runtime and hi-res on a laptop. The cable delivers both without a radio.

## Form factor: which axis each choice wins on

- **In-ear (TWS):** wins on portability, workout use, and discrete appearance.
  Loses on battery, volume headroom, and video sync over Bluetooth.
- **Over-ear:** wins on battery (30-60 h), volume, bass extension for film,
  and comfort across a full workday. Loses on workout use (no IP rating,
  sweat degrades pads), heat, and glasses compatibility depending on cup depth.
- **On-ear:** the only shape that works with glasses, but on-ear shells rarely
  seal, so ANC and bass both suffer. Do not recommend as a compromise. Note
  also that a retro-styled on-ear model without ANC can have excellent sound
  and still be the wrong answer for a commuting user: the absence of ANC is
  disqualifying regardless of how good the driver is, so check the ANC column
  before spending effort on the sound signature.

A common trap: the form factor that looks better in product photos is rarely
the one that survives a 6-hour workday. Judge the ergonomics of the use case.

## Choosing between near-equal candidates

Score on the user's stated axes plus the forgotten ones. When two candidates
tie on the axes, the tiebreakers in order:

1. Field-failure reports for that exact model (adhesive seals, unbalanced
   battery drain, charging-contact corrosion).
2. Build material and repairability (replaceable pads, a hard case).
3. Test score from the aggregator's normalised rating, which is comparable
   across brands; single-outlet scores are not.

**A premium tier can win on serviceability rather than on sound.** When the
buyer is replacing a pair that fell apart, the durability of the construction
and the availability of replacement parts outrank the tonal argument, and the
review that documents replaceable pads, headband and battery is the one that
decides the purchase. Say plainly what the extra money buys: if it is
longevity and repairability rather than a better sound, present it that way
instead of claiming a sound advantage the reviews do not support.

## Channel-matching matrix (sonic-vs-technical defects)

TWS earbuds frequently ship with a sonic mismatch between driver channels: one
side is tuned or oriented a fraction of a dB off. The effect is a smeared
centre image and unstable low end that never resolves with EQ.

**Diagnosis ladder**

1. Rub an eraser or a fingertip across the grille of each side in turn.
2. Swap the ear tips between sides. If the centre image shifts, it is the
   tips/seal.
3. If a channel is muffled only in ANC mode, it is the feed mic, not the
   driver.
4. If a channel is persistently quieter, swap the two earbuds in the case.
   If the quiet channel follows the bud, the fault is in the bud.

**Dealing with it**

- Re-seat and clean the acoustic mesh; lint in the mesh is the most common
  cause and looks identical to a failed driver.
- When a single channel is quiet, contact support rather than returning it.
  A single defective unit is far more likely to be replaced than a
  "pair-defect" return, which usually means a refund and a new set with the
  same defect.
- If the defect is in one bud only, a one-sided service replacement is the
  cleanest path. Keep the working side.

Do not dismiss this as "normal for TWS". A pair with a genuinely mismatched
channel is a manufacturing defect and the remedy is a replacement unit, not
EQ.

## Also worth checking on TWS

- **Seal and tip geometry.** A non-round ear canal plus an oval tip shape can
  make a seal impossible regardless of tip size. Include a tip-size sweep in
  the return window.
- **Bluetooth version.** 5.0 devices may lack the newer power-management
  behaviour, showing up as worse real-world battery than the spec.
- **Multipoint implementation.** "Multipoint" in the spec table sometimes
  means a fast device switch rather than true simultaneous dual-device audio.
  Check reviews for the actual behaviour when both laptop and phone are active.

## Headphone DACs and amps: the chip is not the axis

For a "I need a DAC for these headphones" question the marketing number (bit
depth, sample rate, DSD support) is not what decides the purchase. Two
separate devices are being sold as one box and they are judged on different
axes:

- **The converter chip** (bits to analog voltage) is judged on its **noise
  floor**. Its contribution is audible only at low listening levels, because
  OS volume attenuation happens *after* the converter and scales the signal
  without scaling the analog noise. See "The converter's real job is the
  noise floor" below.
- **The headphone amp stage** (analog voltage to current the driver can use)
  is judged on output impedance, maximum output voltage, and power into the
  load. This is what decides whether an external unit is needed at all.

The chip *name* is the least informative spec on the box: PCM5102A, CX31993,
KT02H20 and ES9018K2M differ in noise floor and in whether an amp stage
exists, and nothing else that matters.

The axes below, then the procedure for resolving the incumbent before
recommending anything, then what a converter upgrade actually buys.

## Resolve the incumbent before recommending anything

The most common way a DAC recommendation goes wrong is reasoning about the
headphone's impedance band and the *family* of the incumbent codec, instead
of reading the incumbent codec's own datasheet. The two can differ by two
orders of magnitude, and the difference flips the recommendation.

Do this before quoting a price or an impedance:

1. **Find the exact codec part number on the board's spec page**, not the
   chipset. Sibling boards in one product line ship different codecs (a
   budget board can carry an ALC887 while a sibling carries an ALC1220),
   and the codec is what determines the analog stage.
2. **Read that codec's "Analog Performance" table** (Realtek datasheets
   publish it: full-scale output voltage, dynamic range, THD+N, and output
   impedance for the amplified *and* the non-amplified output).
3. **Check which of the two output paths the jack in question uses.** The
   same chip can offer a headphone-amplified output at a couple of ohm and a
   plain line output at a couple of hundred ohm. A rear-panel headphone jack
   on a well-laid-out board usually reaches the amplified path; a front-panel
   header or a jumpered configuration may not.
4. **Then run the divider arithmetic** with the number you actually read.

Worked example that shows why step 3 matters: the ALC887 lists an amplified
output impedance of 2 ohm and a non-amplified output impedance of 200 ohm.
Quoting the 200 ohm figure for a headphone jack produces a large and entirely
false bass-tilt argument. Quoting the 2 ohm figure for the same jack produces
a -0.2 dB divider loss, which is nothing. Both numbers are in the same
datasheet table.

The corollary: **a codec that integrates a headphone amp is usually adequate
for a 32 to 150 ohm headphone**, and a recommendation built on a class
average of "onboard jacks are 50 to 100 ohm" will recommend an expensive
external unit the user does not need. When the incumbent's datasheet shows a
low amplified output impedance, say plainly that the onboard path is
adequate, and treat the external purchase as optional.

## The converter's real job is the noise floor

The user's mental model is usually "a DAC just gives more power". That is
right about the amp and wrong about the converter. A converter's audible
contribution is **noise**, and it becomes audible exactly where the user
listens: quietly.

**The mechanism.** OS volume sliders attenuate digitally *before* the
converter's output stage. The signal is scaled down; the analog noise floor
is not. So SNR degrades by exactly the attenuation amount:

| Slider | Attenuation | SNR lost |
|---|---|---|
| 100 % | 0 dB | 0 dB |
| 50 % | -6 dB | 6 dB |
| 30 % | -10.5 dB | 10.5 dB |
| 20 % | -14 dB | 14 dB |

Caveat worth stating to the user rather than hiding: some drivers route the
slider through the codec's **analog** mixer instead, in which case SNR is
preserved and this table does not apply. Give them the one-minute test
instead of asserting the mechanism: play a quiet passage at a low slider
position and listen for hiss. Hiss there means digital attenuation and a real
converter advantage; silence means the incumbent's converter is already past
the audible threshold.

**Turn the noise floor into an SPL** so it can be compared against the
headphone's own self-noise, which is the real threshold:

```
vnoise = Vrms_full_scale / 10^(SNR_dB / 20)
P_mW   = vnoise^2 / R_hp * 1000
SPL    = sensitivity_dB_per_mW + 10 * log10(P_mW)
```

A converter at 97 dB SNR and 1.1 Vrms full scale, into a 93 ohm /
96 dB/mW headphone, lands near **10 dB SPL**, which sits above a closed-back
dynamic driver's own noise floor and is therefore faintly audible in a quiet
room. A 124 dB converter into the same load lands near **-16 dB SPL**, i.e.
below the headphone's own noise, so it is inaudible regardless of level.

That gap, between roughly 10 dB SPL and -16 dB SPL, is the entire audible
content of a converter upgrade. Not detail, not transparency, not
"soundstage". Hiss, and its absence.

**What does not move the needle**, and should be named so the user stops
weighing it:

- **Resolution.** Bit depth and sample rate beyond the source material are
  inaudible, and the headphone's own bandwidth rolloff usually limits the
  benefit anyway.
- **The converter chip's THD**, when it is already well below the amp
  stage's.
- **Jitter.** Cheap dongles are often *worse* than onboard audio here, the
  opposite of what the marketing implies. Measurable, not audible.
- **DSD support**, unless the user specifically wants it.

## A missing jack on the phone makes the dongle mandatory

Before framing a dongle as a quality upgrade, check whether the phone has a
headphone jack at all. A handset with no 3.5 mm jack needs a USB-C dongle
regardless of quality, and that reframes the purchase from "is this better"
to "what is the cheapest thing that works". Say so plainly, because it
changes the bar the candidate has to clear.

The matching check on the PC side is whether the board has the port the
dongle needs. A board with USB-A ports only and no USB-C anywhere needs a
USB-C-to-A adapter alongside a USB-C-plug dongle, which is a real cost to
budget and a real step to set up. Read the board's rear-panel connector
list, not the chipset's.

| Axis | Why it decides | Where to read it |
|---|---|---|
| Output impedance of the amp stage | Above roughly a quarter of the headphone's own impedance the amp colours the bass response and dullens transients. This figure varies by an order of magnitude between codecs, so read the exact codec's datasheet rather than a class average. | The incumbent codec's own "Analog Performance" table, not a forum figure. See "Resolve the incumbent first" above. |
| Max output voltage (Vrms) | Decides whether high-impedance headphones get loud at all. About 1 Vrms drives 32 ohm fine and 300 ohm poorly. | "Maximale Ausgangsspannung" / output voltage. |
| Power into the load | The honest unit for 32 to 64 ohm dynamic headphones. A desktop onboard jack often manages roughly 30 mW into 32 ohm. | "Ausgangsleistung" into 32 ohm. |
| The user's headphone impedance | Sets the tier, and it is a branch eliminator rather than a preference. | The headphone spec sheet, before any research rounds. |
| USB Audio Class version | On iOS a UAC1-only device is locked to 44.1/48 kHz and often cannot carry a mic at all. Android accepts UAC1 without complaint. | Listing's UAC2 claim, checked against the platform table above. |
| PD passthrough | Decides whether the phone can charge while the DAC occupies its only port. | "PD-Passthrough" / charging-while-playing claim. |
| Mic path (TRRS) | Bare boards and many dongles are output-only, so a headset mic silently stops working once they are in the chain. | Whether the 3.5 mm jack is TRRS and mic-capable. |

State the tier rule up front, because it decides whether to spend at all:

These bands say what the headphone *demands*. They do not by themselves say
whether an external unit is needed or what it should cost. That comes from the
incumbent's datasheet, so resolve it before pricing anything.

- **32 to 50 ohm**: the incumbent onboard jack is usually adequate and a cheap
  dongle buys close to nothing audible. Say so and recommend the cheap option.
- **80 to 150 ohm**: the band where the purchase *may* be justified, but only
  if the incumbent's amplified output impedance is high enough to form a
  divider against the load. On a codec whose amplified output is a low
  double-digit ohm figure, the same headphone needs no external unit at all.
  Compute the numbers below and show them rather than asserting an
  improvement, and never quote an output impedance you did not read off a
  datasheet.
- **250 to 600 ohm**: the incumbent usually runs out of voltage, volume is low
  and bass sags. The purchase is an amplifier, not a converter, so the budget
  ceiling has to rise above the entry tier.

Two more rules that apply to this product class:

- **A device meant to serve two hosts changes the connector requirement, not
  the chip.** One unit for phone and PC needs a female USB-C receptacle (or
  an OTG adapter), while the phone-native form is a male USB-C plug that
  sticks out. The cheap Chinese market is thick with dongles and thin with
  finished units that have a female data input, so establish which form
  factor actually exists inside the budget before spending rounds on chips.
- **Bare boards are a different purchase, not a cheaper one.** A board needs a
  case, has an exposed USB connector, and often has an awkward connector
  orientation. Quote it as the DIY option with its extra steps, not as the
  value pick.

### Two ways the DAC recommendation dies outright

Check both before recommending any converter, because either one makes the
purchase pointless or actively harmful.

**1. The headphone already owns the last converter.** A wireless headphone
whose wired input is analog re-digitizes the signal internally, because the
manufacturer routes the wired path through the on-headset DSP so the EQ and
ANC settings stay active in both modes. The chain then becomes
`external DAC -> analog cable -> headset ADC -> DSP -> headset DAC -> amp`.
The external converter feeds the headset's ADC, which is the noise-limiting
stage, so it buys nothing the headset's own converter was not already doing.
The wireless codec path delivers digital straight into that same internal
DAC and is the better path. **Before recommending a DAC for a wireless
headset, check whether its wired input is analog or digital and whether the
DSP stays in the circuit.** A USB-C port on such a headset is frequently
charging-only, which rules out a digital wired path entirely.

**2. The candidate has no headphone amp at all.** A bare PCM5102A-class board
is a line-output part: no headphone driver, output impedance in the tens of
ohms. Into an 80 to 300 ohm headphone it can roll off the bass and distort
where the motherboard's dedicated headphone driver did not. Such a board can
be *worse* than the incumbent onboard jack. A candidate is only a value pick
if it names a headphone amp stage (MAX97220, TPA6132 and similar) in its
spec, not merely a converter chip.

### Codec versus wired DAC: only comparable inside one headphone

A codec and a wired converter are not two ways of doing the same thing, so
"is LDAC better than an 8 EUR DAC" has no single answer. They land in
different inputs of different hardware:

- The codec path terminates in the headset's own converter.
- The wired DAC path terminates in whatever the cable feeds, and for a
  wireless headset that path may re-enter the headset's ADC.

Score each path against the headphone it actually drives. Where a headset
offers both, the comparison belongs on the wireless headset's internal
conversion chain, and on a wired headphone the codec is simply not an option.

### The arithmetic to run before recommending an amp

Read the source's output impedance off the incumbent codec's datasheet as
described above. Do not assume a class value.

For a headphone of impedance R and sensitivity S (dB/mW), the voltage needed
at the earcup for a target SPL is
`milliwatts = 10^((target_dB - S)/10)` and `Vrms = sqrt(milliwatts * 1e-3 * R)`.
For a 96 dB/mW, 93 ohm headphone: 100 dB SPL needs 0.48 Vrms, 110 dB needs
1.53 Vrms, 115 dB needs 2.72 Vrms.

Then account for the source's own output impedance, which forms a divider
with the headphone's impedance. The table below is illustrative of the
*magnitude* of the effect; the row that applies to the user's board is the
one its datasheet gives.

| Source output impedance | Bass loss at 93 ohm | Ceiling with a 2 Vrms codec |
|---|---|---|
| 0 ohm | 0.0 dB | 110.3 dB SPL |
| 2 ohm (ALC887 amplified out) | -0.2 dB | 110.0 dB SPL |
| 20 ohm | -1.7 dB | 109.2 dB SPL |
| 60 ohm | -4.3 dB | 107.3 dB SPL |
| 78 ohm | -5.3 dB | 106.6 dB SPL |
| 200 ohm (ALC887 non-amplified out) | -12.4 dB | 100.5 dB SPL |

This is the real argument for an external unit on a high-impedance
headphone: the incumbent codec's output impedance tilts the response and caps
the headroom. Quote these numbers instead of the converter chip's SNR, and
state plainly that the purchase is an amplifier.

When the incumbent's amplified output impedance is already low (single-digit
ohm), this table says the external unit buys **headroom and a lower noise
floor, not a corrected response**. Say which one it is, because "it will fix
the bass" is a false claim in that case and the user can hear that it did
nothing.
