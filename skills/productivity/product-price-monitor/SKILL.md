---
name: product-price-monitor
description: "Use when choosing what to buy or watching its price."
version: 0.3.0
author: the user Barclay (benbarclay), Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Prices, Availability, Shopping, Travel, Alerts]
    related_skills: [maps]
---

# Product Price Monitor

Two phases, one lifecycle. **Phase 0** decides what to buy and picks the winner:
by cost per year of useful life for software-dependent goods, by requirement
constraints for durable physical goods. **Phases 1-6** pin that item and watch
its price until it hits the target. Handle variants, taxes, fees, currencies,
stock, cancellation terms, and duplicate alerts explicitly. Setup runs once in
the foreground; the recurring check runs as a `cronjob` tick (the `price-watch`
automation blueprint scaffolds this).

## When to Use

- "What should I buy, I only care about <criterion>?" -> Phase 0, then offer a watch.
- "Alert me when this laptop drops below $1,000."
- "Watch these flights for a fare under $500."
- "Tell me when this hotel has a refundable room."
- "Track ticket/listing availability."
- A cron tick fires for an existing price watch (steps 4-6).

Don't use for: one-off "what does this cost right now" lookups (use `web_search`/`web_extract` directly), or ranking *services* by measured capability (`comparative-service-testing`).

## Phase 0 — Recommend the item (when there is no pinned item yet)

Run this before Phase 1 whenever the request is "what should I buy" rather than
"watch this item".

Two ranking models. Software-dependent goods (phone, laptop, tablet) rank by
cost per year of useful life. Durable physical goods (headphones, speakers,
monitors, tools) have no support window and no resale, so they rank by
requirement constraints instead — see the section below.

### The cost model: EUR per year of useful life, net of resale

Ranking by spec-sheet-per-euro misleads. A phone with a flagship SoC and 4 OS
updates is worse value than a mid-tier chip with 7 years of updates, because the
second one is still supported when the first needs replacing.

```
cost_per_year = (purchase_price - estimated_resale_at_end) / years_of_useful_life
```

- **`years_of_useful_life` is bounded by the software-support commitment** (OS
  updates, then security patches) — not by the user's enthusiasm. Read the
  commitment off the spec of the exact model; manufacturers ship 7 years on one
  line and 3 on another inside the same price band.
- **`estimated_resale_at_end` is where brands diverge hard.** Google hardware
  holds resale value; most other Android OEMs lose most of it immediately. A
  poor-resale phone must be cheaper by the resale delta to break even.
- **Report the model as EUR/yr.** That single number is the argument; spec sheets
  are supporting evidence, not the headline.

### When there is no software support window

The EUR/yr model assumes a product that goes stale: a phone whose OS support
ends, a laptop that stops getting security patches. Durable physical goods
(headphones, speakers, monitors, tools) have no support commitment and
near-zero resale, so dividing by years-of-useful-life produces a number that
looks precise and means nothing. **Do not report EUR/yr for these.**

Rank them by requirement constraints instead:

1. **Name the replacement cause.** The user is replacing a thing for a reason:
   it broke, it was too quiet, it stopped fitting. That cause is a hard
   constraint and outranks the axes the user listed. When the cause is physical
   wear, durability outranks every other criterion, and the winner is the model
   with the fewest documented field failures rather than the best spec sheet.
2. **Enumerate the axes the user did not mention.** Every product class has
   marketing numbers that mislead — a headline figure measured in a mode the
   user will not use, a badge for a codec the user's platform cannot decode, a
   rating for a scenario outside the stated use. Say these out loud as "what
   you didn't list but what decides this", then keep them in the comparison.
   The per-class list belongs in a class reference file, not here.
3. **Separate unknowns from preferences.** Unknowns about the user's life
   (platform, physical constraints, number of units, what they already own)
   cannot be researched and have no defensible default: ask, in one batch.
   Preferences (colour, form factor, one pair vs two) get a recommendation, not
   a menu. Only ask a question whose answer can eliminate a whole class of
   candidates; if it cannot, decide it yourself.
4. **Ask the branch-eliminating unknowns BEFORE spending research rounds.** A
   physical or platform constraint does not tilt the ranking, it deletes
   candidates: a form factor that cannot be worn in the situation the user
   actually needs it in, or a codec the user's own stack cannot encode, removes
   whole branches from the search. Resolve those first, in one batched
   question, then research only the surviving branches. Researching first and
   asking later burns the budget on candidates the answer would have deleted,
   and forces a retraction the user then has to re-evaluate. Ask about the
   situations the product must survive, not the features it should have.
   - **For audio, the branch eliminator is the headphone's own input path and
     impedance, not the converter.** Two questions delete most of the
     candidate set before any chip research: is the target headphone wired or
     wireless, and what is its nominal impedance. A wireless headset whose
     analog wired input routes through its internal DSP already owns the last
     converter in the chain, so an external DAC in front of it buys nothing.
     Impedance sets which *tier* of unit is relevant, but it does not by
     itself decide that an external unit is needed: read the incumbent
     codec's datasheet first, because a codec with an integrated headphone
     amp (single-digit ohm output impedance) is usually adequate well past
     80 ohm. See `references/audio-headphone-selection.md`.
5. **Re-research a branch the user pivots into.** When the user names a
   category, form factor, or price band that you set aside earlier, research
   that branch fresh. Do not reuse the earlier shortlist and do not re-rank it:
   it was filtered by criteria that were true of a different branch, so branch
   A's winner is not evidence about branch B. The pivot is new information
   about the decision, not a request for a summary.
6. **A widened budget is a signal about the dominant axis.** When the user
   extends the price range, read it as them telling you which axis actually
   decides the purchase, and price that axis against the tier it buys. Keep a
   cheaper sibling inside the widened band so the stretch pick has a budget
   option, and say what the extra money buys and what it does not.
7. **A budget is a ceiling, not a target.** "Up to N" means the user will spend
   N if the value is there and will happily spend less. Do not let every
   candidate drift toward the ceiling, which looks like inflation and hides the
   fact that the cheaper option wins on the stated axes. Spread the table
   across the band with the best-value option identified as such, and say
   plainly what the top of the band buys over it.
8. **Give the count of options the user asked for.** When the request names a
   number ("give me five options", "more options"), deliver that many as a
   comparison table with the recommendation visible inside the table, not
   only in the surrounding prose. A table is what makes the options
   comparable; prose paragraphs make them read as a list of essays. Naming a
   count is also a signal about how much breadth the user wants before they
   want a final verdict.

9. **"Is this better than what I already have?" is a comparison against a
   measured incumbent, not against nothing.** When the user's question names a
   standing alternative (the onboard jack, the phone adapter they already own,
   the current device), treat that incumbent as a candidate with its own spec
   and pull its numbers instead of assuming it is good enough. An upgrade is
   only worth its price if it beats the incumbent on the axis the user's
   complaint actually implicates. Put the incumbent's number next to the
   candidate's so the delta is visible, and say plainly when the honest answer
   is that the incumbent already wins on that axis and the purchase is close
   to a placebo. A recommendation that never names the incumbent reads as a
   survey of the new product rather than a decision.

### Field-failure reports as a purchase input

For a product the user expects to keep for years, documented field failures
change the pick. Manufacturer specs describe the design; user forums describe
what survives two years of daily use. Read failure reports for the specific
model when durability is a criterion: charging-contact corrosion, adhesive
seals, battery-cell imbalance, hinge cracks, per-unit drain asymmetry, cases
that scratch on first use.

Weigh a report against a single anecdote. A pattern across independent reports
is a design issue; one unhappy user is noise. Quote the mechanism, not the
emotion, and name the failure the user would actually have to live with.

### Fetching live prices

Aggregator pages are the only place that carries variant-level live prices, offer
counts, and the price-history curve. Fetch them per product, not via search
snippets — snippets carry a headline number with no variant, no offer count, and
often a stale price.

- **`curl` + regex for the price fields** when the page is served statically. Keep
  the variant heading next to the price when extracting, so a price never gets
  attributed to the wrong capacity. Check the per-source quirks first: some
  aggregators serve a bot-protected body to scripted GETs, and one curl attempt
  is enough to learn that, not three.
- **`browser_navigate` when the page challenges scripted fetches** (WAF interstitials,
  JS-rendered offer lists, or a spec table that only renders client-side). A
  challenge page still returns HTTP 200 with plausible markup, so check the page
  title and heading before reading any number out of it — a challenge page is
  not a product page with a missing price.
- **Read the variant's own page, not just the family page.** The family page's
  headline price and its price-history graph can both belong to a different
  variant than the one whose specs you just read.
- **AliExpress storefront search pages are the cheapest live EUR price source
  for a whole candidate class.** `de.aliexpress.com/w/wholesale-<query>.html?SearchText=<query>`
  renders a list of `heading` + price in the accessibility snapshot, one price
  line per product, and the prices are already in EUR for the German market.
  Read each heading together with the price line that follows it so the price
  never attaches to the wrong product.
- **AliExpress item pages fetched with `web_extract` carry no data.** The
  response is the language-switcher chrome only, with no price and no specs.
  Use the storefront search page for prices and a separate spec source for
  the spec table.
- **On AliExpress, a three-letter product acronym collides with an unrelated
  power-tool brand.** Searching the bare category word "dac" returns
  DCA-brand power-tool accessories, drill accessories, and piston-ring kits,
  and the page's own explainer block will confidently describe DAC as a
  power-tool component. Check that the results are audio gear before reading
  a single price out of the list, and always add a disambiguating term
  (the chip name, the connector, the form factor) to the query.

### Sources and freshness

Price is the ground truth for a purchase question, but a price is only valid with
a timestamp and a market. For each candidate capture: current best street price,
live offer count, the exact variant it belongs to, and the observed price trend.
`references/german-market-price-sources.md` has the source landscape, URL
patterns, and per-site quirks for the German market.

`references/audio-headphone-selection.md` holds the audio-gear axes (codec
compatibility per source platform including Windows, battery-with-feature-on,
volume headroom, form-factor trade-offs, channel-matching defects) and the
DAC/headphone-amp tiers, where the amp stage rather than the converter chip
is the axis that decides the purchase. It also carries the two ways a
recommendation for an external DAC dies outright (the headset already owns
the last converter, or the candidate has no amp stage at all), the
source-impedance divider arithmetic to run before recommending any amp,
the rule that a codec and a wired DAC are only comparable when they land
in the same headphone's input, the procedure for resolving the incumbent
codec from the board's spec page and reading its analog-performance table,
and the noise-floor arithmetic that shows what a converter upgrade actually
buys (less hiss at low listening levels, not detail or transparency).

`scripts/audio-chain-math.py` runs that arithmetic: given a headphone's
impedance and sensitivity plus a source's output impedance, full-scale
voltage and SNR, it prints the divider loss, the maximum SPL, the noise floor
as an SPL against the headphone's own self-noise, the SNR loss across OS
volume-slider positions, and the voltage needed per target SPL. Use it
instead of hand-computing, and run it before making any claim about what an
external unit will change.

- **Roundup articles are affiliate-driven.** Use them to enumerate candidate models
  and to surface a spec worth checking; never to pick the winner. The winner comes
  from the price aggregators.
- **Read the OEM's own store price as a signal, not as the price.** When a
  manufacturer raises the store price of a SKU it is retiring, third-party
  retailers must discount harder to keep moving stock — the street price falls
  even as the headline rises.
- **Refurbished stock is a separate candidate class, not a discount on the new
  one.** It carries its own warranty terms and condition grade, and it usually
  wins on cost-per-year while losing on support window.

### Deliver the pick, not the survey

Lead with one recommendation and the number or rationale that justifies it (EUR/yr
for software-dependent goods, the requirement-constraint match for durable
goods). Then: the runner-up with the one condition under which it wins, the
candidates worth skipping with the reason, the buy-now-vs-wait call with the
date that drives it, and the single missing input that would change the answer
(trade-in value, current device, budget ceiling). Offer a price watch on the
winner rather than making the user ask twice.

Three additions for durable goods:

- **Say feedback on the stated budget, even when the budget is fine.** Name
  which class the budget buys and where the next tier opens. A budget that
  cannot buy the recommended class is a finding to surface, not a constraint to
  absorb silently.
- **Name the axes that changed the ranking.** If a missed spec (a codec the
  platform cannot use, an ANC-off battery figure, a missing wired input) moved
  the winner, say so in one line. Otherwise the recommendation looks like it
  came from the spec sheet alone, and the user cannot tell which of their
  stated preferences lost.
- **Treat stated aesthetics as a hard constraint, not a tiebreaker.** When the
  user names a look they liked, that is a constraint with a small candidate
  set, not a preference to weigh last. Look the described item up to find the
  brand whose design language the user is pointing at, then research that
  brand's offerings in the target category, and report the price gap to the
  tier where the same design language is affordable.
- **Split a "how do I configure this" question by layer.** The answer usually
  spans the OS, the manufacturer app and the hardware input, and the three
  cover different devices. Give the split, name which layer each tool serves,
  and check whether a wired input would answer the need more directly before
  recommending software.
- **Resolve which pole of "design" the user means before researching it.**
  "Design matters" splits into statement (visible, object-like, exposed
  mechanism, brass and transparent panels) and understated (matte monochrome,
  minimal seams, quiet on any head). These select disjoint candidate sets, so
  guessing wrong deletes the whole class they wanted. Their complaint about
  the gear they are replacing is the better directional signal than the brand
  they name as a reference, since a brand can own both poles. Ask which pole
  in the same batched question as form factor and codec, because the answer
  eliminates branches rather than tilting them. See
  `references/audio-headphone-selection.md` for the polarity table.
- **A named reference product does not license a design pole on its own.**
  Liking the look of a transparent statement-design earbud says which design
  language the user responds to, not that they want the statement pole in
  the next category. When the user names a reference and separately says the
  design matters, resolve the polarity of the *new* category in the same
  batched question. Treating the reference as the answer is how a whole
  research round gets spent on the wrong pole.
- **A design constraint you inferred from the reference can be overturned by
  the user without contradicting themselves.** When the user says the look
  they want is "elegant" and "does not look stupid", that is a correction of
  the inferred pole, not a new requirement. Re-enter the branch, not the
  argument: rebuild the shortlist for the understated pole instead of
  defending the statement candidates you already researched.
- **When the user says to redo the research, restart from zero.** A request to
  "forget the old ones" or "redo with new conditions" means the prior
  shortlist is void, not that it should be filtered or re-ranked. Rebuild the
  candidate set from the new conditions; carrying a stale winner forward
  because it was well-researched is exactly what the reset is asking you to
  stop doing.
- **A reset usually means a budget change, and a budget change is a scope
  change, not a slider.** When the reset comes with a new ceiling, treat the
  whole class as newly available. The model that won at the old ceiling was
  filtered by a price band that no longer binds, so it is not evidence about
  the new band. Research the tier the new ceiling opens.
- **Extending the list is not extending the criteria.** "Throw out these
  candidates and give me more" asks for breadth within the constraints
  already agreed, not for a redefinition of them. Keep the form factor,
  budget and aesthetic pole fixed, drop the named candidates, and source
  replacements that satisfy every constraint the user has stated so far.
- **Name the option you would drop and why, once the shortlist is settled.**
  A narrowed set of three or four candidates with the reasoning stated is a
  decision, not a deferral. If one candidate dominates on the axes the user
  named, say so and say what the runner-up would have to beat.

## Procedure — Setup (foreground, once)

### 1. Define the exact item

Record source URL/provider, product/listing ID where available, variant, quantity, location, dates, travelers/guests, membership/login assumptions, condition, seller, and acceptable substitutes. Done when two variants cannot be confused.

### 2. Define the alert condition

Specify currency, all-in vs pre-tax price, maximum price, availability/stock rule, shipping, refundability, cabin/room/ticket class, cooldown, and notification destination. Done when synthetic examples have deterministic alert decisions.

### 3. Establish a live baseline, then schedule

Fetch a bounded live result with `web_extract` or `browser_navigate` and record retrieval time, source price, fees/taxes, availability, and terms. Do not schedule until one foreground fetch works. Write the watch contract (item, condition, baseline observation) to a state file under `~/.hermes/price-watches/<watch-slug>.json`, then create the job:

```
cronjob(action="create",
        schedule="every 6h",
        prompt="Load the product-price-monitor skill and run the tick for the watch contract at ~/.hermes/price-watches/<watch-slug>.json.",
        deliver=<user's destination>)
```

Pick a cadence that respects rate limits and site terms. Done when the baseline matches the exact item contract and the job exists.

## Procedure — Tick (each scheduled run)

### 4. Fetch and normalize

Re-fetch the source. Convert currency only with a timestamped rate and retain the source currency. Separate base price, mandatory fees, shipping/taxes, total, and availability. Exclude volatile page metadata. A failed fetch means unknown state: report or skip, but never overwrite the last good observation with an error page. Done when the observation is comparable to the baseline or explicitly marked failed.

### 5. Compare and suppress duplicates

Alert on threshold entry, qualifying availability, material lower price, or recovery as requested. Store the last good observation and last alert fingerprint in the state file. Replaying the same offer must send no second alert; respect the cooldown. Done when the alert decision is deterministic against stored state.

### 6. Deliver or stay silent

When a condition is met, the alert includes: exact item/variant, observed all-in price and source currency, availability/terms, threshold, retrieval timestamp, source link, and important uncertainty. Never claim inventory is reserved. When nothing qualifies, stay silent — no "still watching" noise unless a periodic all-clear was requested. Done when the state file reflects this run.

## Pitfalls

- **A guessed product URL silently lands on a different variant.** Variant pages
  redirect rather than 404 when the ID is wrong, so the price you read belongs to
  another capacity or colour and looks entirely authoritative. Read variant links
  off the family page instead of constructing them.
- **A scraped list of product IDs with one bad ID returns unrelated products with
  a 200 status.** No error, no warning — just a plausible page about the wrong
  category. Confirm the result set is the intended product family before using any
  price from it.
- **The family page tracks one chosen variant's price history.** The cheapest
  variant in the family may be a different capacity on a different price curve.
  Open the variant page for the live best price.
- **Treat the price-vs-median annotation as part of the price.** A variant shown
  well above its own median is not a good buy at that number even when it is the
  cheapest listing on the page.
- **A first-round pick presented as final.** When the user then asks for the
  option set aside, that is not a request to justify the earlier pick, it is
  new information about which branch they want. Research it and report its
  winner on its own merits; do not carry the earlier winner forward as the
  default answer.
- **A price attributed to the wrong product generation.** When several
  generations of one product are sold side by side, a price read off a list
  entry carries no generation with it. Attaching the wrong one makes the whole
  comparison wrong while looking precise. Resolve identity from a feature
  delta in the spec table before quoting a number, and never assume the newest
  generation is the one worth buying. A brand that renumbers several parallel
  lines at once makes this worse: the same ordinal appears in more than one
  line, and the entry-level line's newest model is often the one that
  replaced a long-running product, which makes it the better buy than the
  "2nd generation" flagship people assume they want.
- **A recommendation that points at a UI element the user cannot find.** OS
  settings move between releases and are removed without notice. When advice
  depends on a specific toggle, path or menu entry, verify it still exists in
  the version the user runs before recommending it, and offer the
  hardware-level alternative in the same breath. An advice item the user
  cannot act on is worse than no advice, because it makes the whole
  recommendation read as unverified.
- **A codec class average applied to the user's exact board.** "Onboard jacks
  sit at 50 to 100 ohm" is a family-level guess, and the same codec can offer
  a 2 ohm amplified output and a 200 ohm line output. Guessing produces a
  confident, wrong argument for an expensive purchase, and the user has to
  discover the error. Resolve the exact codec part number from the board's
  spec page and read its datasheet.
- **A corrected recommendation left standing next to the original.** When a
  later check invalidates an earlier claim, edit the earlier claim out of
  existence and state the correction plainly. Appending "actually, the
  onboard jack is fine" under a recommendation the user already acted on
  leaves them holding two incompatible answers.
- **An amp recommendation sold on bass tilt that the datasheet says does not
  exist.** Compute the divider loss from the source's actual output impedance
  before attributing a frequency-response change to the purchase. If the loss
  is under about 0.5 dB, the honest claim is headroom and noise floor, and
  saying otherwise is a claim the user can disprove by listening.
- **A codec axis argued from the OS version instead of the device.** Codec
  support on Android is fixed per handset by chipset and firmware, so two
  phones on the same OS version can differ and a mid-range handset can lack
  the codec the OS nominally supports. Verify the exact handset before
  ranking a codec, and check the handset's own developer-options codec list
  when it is reachable — that list is the ground truth, not the spec sheet.
- **Comparing a base fare with an all-in threshold.**
- Alerting on the wrong size, seller, cabin, dates, or room terms.
- Overwriting a last-known-good value with an error page.
- Polling aggressively enough to trigger blocking or violate site terms.
- Scheduling before a single foreground fetch has succeeded.

## Verification

Phase 0 (recommendation):

- [ ] The winner is stated first, with its EUR/yr cost figure attached, or with
      its requirement-constraint rationale when the product has no support window.
- [ ] Support-commitment years came from the exact model's spec, not brand habit.
- [ ] Resale was included in the model, not ignored.
- [ ] Axes the user did not list were surfaced, and any that changed the ranking
      were named in the answer.
- [ ] The stated budget was answered with feedback, not merely respected.
- [ ] Any widened budget was read as a signal about the dominant axis, and the
      stretch pick is paired with a cheaper sibling in the same band.
- [ ] The options span the budget band rather than clustering at the ceiling.
- [ ] The requested number of options was delivered, as a comparable table.
- [ ] Every branch the user named got its own shortlist, researched against
      that branch's criteria rather than re-ranked from another branch's list.
- [ ] Stated aesthetics were treated as a constraint with its own candidate
      set, not settled last.
- [ ] The pole of the aesthetic axis was resolved (statement vs understated)
      rather than inferred from the brand name alone, and a named reference
      product was not treated as a pole answer on its own.
- [ ] A "redo the research" reset rebuilt the candidate set instead of
      re-ranking the previous one, and a budget change in that reset was
      treated as a scope change rather than a slider.
- [ ] A request to extend the list kept the already-agreed constraints
      fixed and dropped only the named candidates.
- [ ] Any OS-level setting the advice depends on was verified to exist in
      the version the user runs, with a hardware-level alternative given
      where the setting may be absent.
- [ ] Codec claims were checked against the user's exact device, not
      against the OS version's nominal support.
- [ ] For an audio recommendation, the incumbent's exact codec part number
      was resolved from the board's spec page and its output impedance read
      from the datasheet, not assumed from a class average.
- [ ] Any external-audio recommendation states which axis it actually buys:
      headroom, noise floor, or a corrected frequency response. It does not
      claim a tonal or bass improvement the computed divider loss does not
      support.
- [ ] Every quoted price carries a variant, a market, and a retrieval date.
- [ ] Where the family had several live generations, each price was attributed
      to its generation from a feature delta, not from the name alone.
- [ ] Configuration advice was split by layer (OS-side, device-side, wired
      input) and the app's actual feature depth was quoted, not "has an app".
- [ ] The runner-up, the skip list, the buy-now-vs-wait call, and the one missing
      input are all present.

Phase 1-6 (watch):

- [ ] The watch contract pins the item so two variants cannot be confused.
- [ ] One foreground fetch succeeded before any job was created.
- [ ] Alert decisions replay deterministically from the state file; duplicates suppressed.
- [ ] Failed fetches never replaced last-known-good state.
- [ ] Alerts carry all-in price, source currency, timestamp, and source link.
