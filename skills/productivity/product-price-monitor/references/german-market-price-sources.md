# German market price sources

Landscape and per-site quirks for answering "what should I buy" with live German
retail prices. Prices are gross (incl. 19% VAT) and in EUR.

## Roles

| Source | Use it for | Watch for |
|---|---|---|
| geizhals.de | The reference sheet. Spec table incl. OS/security-update commitments, per-variant offer lists, price history vs. median, and a normalized test score aggregated across reviews. | The family page tracks ONE chosen variant's price history and its headline price can belong to a different variant than the specs you are reading. Variant IDs are not guessable. Fetch with the browser, not curl (see below). |
| idealo.de | Offer counts and a second best price; often a slightly lower headline than Geizhals. | The "ab" price may be a single thin listing. |
| billiger.de | Often the lowest headline of the three. | Fewer merchants — check the merchant name, not just the number. |
| wannkaufen.de | Price-history curve plus an explicit buy/wait rating per product. | Ratings lag; treat as a second opinion. |
| Geizhals price alarm | Native watch on one specific variant, pushed by Geizhals. | Needs a Geizhals account. |
| refurbed.de / backmarket.de / asgoodasnew.de | Refurbished stock with stated warranty (12-30 months) and condition grade. | Condition grade drives price steps ("Gut" vs "Sehr gut"); battery health is the usual refurb compromise. |
| OEM store | Signal, not price. | Store prices run above the street and move for reasons unrelated to demand. |

## Geizhals URL patterns

- Family page: `https://geizhals.de/<brand>-<model>-v<id>.html`
- Variant page: `https://geizhals.de/<brand>-<model>-<storage>-<ram>-<color>-a<id>.html`

Read variant links off the family page rather than constructing them. A wrong
variant ID redirects to a different variant instead of 404ing, so the price you
read belongs to another capacity or colour and looks entirely authoritative.

**Never construct a `v<id>` from a model name or a guessed number.** A
constructed ID does not 404; it silently resolves to whatever product happens
to hold that ID, so the page renders complete with a full spec table, a live
price list and a rating. The tell is that the rendered product is not in the
category you asked about. The cost is a full wasted turn, because the page is
indistinguishable from a correct one until you read the heading. Get the ID from
a search result or from the family page's own links.

The multi-product search `https://geizhals.de/?fs=<id>,<id>,...` does not validate
its IDs: one bad ID yields HTTP 200 with results from an unrelated product family
(e.g. a search for phone IDs returning bags and shelving). Confirm the result set
is the intended family before using any price from it.

## How to fetch a Geizhals page

Geizhals serves a bot-protected response to plain scripted GETs, and the
readable spec table is not part of the text that a plain fetch returns.

- **`browser_navigate` is the reliable route.** The page renders as a
  definition list of `term` / `definition` pairs (Bauart, Bauform, Wireless,
  Steuerung, Betriebsdauer, Akku, Frequenzbereich, Impedanz, Treiber,
  Geräteeigenschaften, Gewicht) next to the live price, the merchant name, the
  "X/100 (aus N Testberichten)" score, and the user rating. Reading those pairs
  gives the whole spec table in one pass.
- **`web_extract` returns the review prose, not the spec table.** It yields the
  "im Test bei ..." paragraphs and price history, but the Bauart/Betriebsdauer
  block is usually missing or truncated. Use it for the editorial verdict, and
  the browser for the numbers.
- **`curl` + regex returns an empty or challenge page.** Do not spend a second
  attempt on the same URL with a different regex; switch to the browser.

Read the variant heading next to the price on the browser snapshot. The
family page's "ab EUR X" belongs to one specific colour or capacity, and the
live per-variant price sits further down under the colour headings.

## Reading the page

- **Live best price** lives on the variant page, alongside the merchant name and
  availability ("lagernd beim Handler" vs "kurzfristig lieferbar"). Check the
  variant heading next to the price — it is easy to read another capacity's price.
- **Price vs. median**: the price-history block annotates a variant as e.g.
  "10% uber dem Median". Above-median is a bad number even when it is the
  cheapest listing on the page.
- **Test score**: Geizhals shows a normalized "X/100 (aus N Testberichten)"
  aggregated across sources — comparable across brands, unlike one outlet's score.
- **User rating: compare the rating with its sample size.** A "4.9/5 aus 16
  Bewertungen" is not better evidence than a "4.5/5 aus 144 Bewertungen"; it is
  a smaller sample that happens to be more enthusiastic, and small samples on
  newly launched products skew high and early. Quote the pair together
  ("4.9/5 aus 16 Bewertungen") and never present the rating without the count,
  because the count is what tells the reader how much to lean on it. A large
  count with a middling average is often the better-evidenced product.
- **Support commitments**: the spec table lists OS-update and security-update
  counts. This is the denominator of the cost-per-year model — read it per model,
  never per brand.

## Signals that move street prices

- **OEM store price rises -> street price falls.** A manufacturer raising the store
  price of a SKU it is retiring forces third-party retailers to discount harder.
  Read the store price as direction; never quote it as what the user pays.
- **Model-cycle position.** A model whose successor is on sale but whose
  successor-of-successor is not yet tends to trade at a discount; a model launched
  this month sits near list price.
- **Sale calendar.** Black Friday is the last full week of November. Vendor cycles
  (Prime Day) land earlier and often set the floor that Black Friday then beats.

## Sweeping candidates efficiently

A purchase question needs many models checked, each on several axes, across
several price tiers. Doing that one search per tool call wastes the turn
budget on round-trips.

- **Batch candidate discovery in one code cell.** Loop a list of query strings
  through `web_search` inside a single `execute_code` call and print a compact
  list of title + URL per result. One call can cover an entire candidate tier.
  Keep the printed output narrow (title, URL, one-line snippet) so the result
  stays readable.
- **Use the search result to find the aggregator URL, never to read the
  price.** Search snippets carry a headline number with no variant and no
  offer count. Take the URL from the result, then open that URL for the real
  number.
- **Split discovery from verification.** One pass to enumerate the tier, one
  pass to pull the spec table and live price for the models that survived.
  Verifying every candidate up front wastes the effort on models that lose on
  an axis you already know.
- **Query per axis, not per model.** "Model X max volume" beats "Model X review"
  when you are checking one spec, because the axis is what decides the pick.

## Per-variant traps

- **eSIM** is approved per model *and* per variant *and* per region. Some lines
  ship eSIM only on the larger variant, and EU pages may differ from other regions
  on whether two eSIMs can be active at once. Verify on the exact variant.
- **Box contents** vary by market and by listing; the "no charger included"
  variant is priced differently from the one that ships a brick.
- **Refresh vs. renewed**: "generaluberholt" (refurbished) is not
  "generaluberholt wie neu" (like new). The condition grade is part of the
  product, so it belongs in the comparison row, not in a footnote.

## Multiple generations live under one name

A product family can have three generations of the same product on sale at
once, each with a near-identical name and each at its own price. The
aggregator lists them as separate entries, and the family page's headline
"ab" price belongs to the oldest one, because that is the one that has been
discounted longest.

- **Resolve each generation's identity and price independently.** Do not read a
  price off a list entry and attribute it to a generation from memory. The
  cheapest entry in the family is almost always the oldest generation; the
  newest generation trades near its own street discount, which is set by its
  own launch timing and is unrelated to the family floor.
- **The tell is the feature delta, not the name.** Generation markers in the
  name ("2nd Gen", a suffix letter) are ambiguous when the manufacturer renames
  the line between generations. Anchor on a feature that distinguishes them —
  a redesigned cup shape, a new codec tier, an added ANC-only mode — and check
  that feature in the spec table before attaching a price to a generation.
- **A new generation is not automatically the better buy.** Where the newest
  generation is an incremental refresh, the previous generation at a discount
  frequently wins on value, because the user-facing difference is small while
  the price gap is large. Evaluate each generation as its own candidate and
  say which one the user should buy at which price.
- **Report the price gap against the generational predecessor.** When the user
  points at a price they believe is wrong, the useful answer is the correct
  price for the generation they meant plus the reason the two differ.

## AliExpress: the cheap-direct channel

For Chinese direct-sell hardware (dongles, boards, modules, adapters) the
AliExpress storefront is the ground truth and the search engine is not.

- **`web_search` returns generated shopping-guide prose, not listings.** The
  `aliexpress.com/w/wholesale-*.html` category pages surface as "wholesale"
  pages whose descriptions are auto-written guides ("In this case, it allows
  analog audio from a 3.5mm male jack..."), with no price on them at all, and
  the same boilerplate recurs across unrelated categories. Treat any price
  taken from a search snippet for this channel as absent.
- **`web_extract` on an item page returns only the language-switcher shell**
  ("Russian Polski español Deutsch..."), because the price block is
  client-rendered. An item page that "has no price" usually just needs the
  browser.
- **`browser_navigate` is the route that works.** Open
  `https://de.aliexpress.com/w/wholesale-<slug>.html?SearchText=<query>`. The
  rendered snapshot lists each item as a heading plus price, sold count,
  rating, and "30-day lowest price", in EUR. Use the sidebar Min./Max. price
  boxes to hold the budget, and the "Shipping from" filter to separate EU or
  Germany stock from China stock.
- **Read sold count and rating next to the price.** A 7,29 EUR item with 8K
  sold and a 4.7 is a market price; the same number on an item with 2 sold
  and no rating is a stale listing.
- **"30-day lowest price" is the volatility floor.** The gap between it and
  the current price is the discount depth, and an item sitting at its 30-day
  low needs no price-history curve to justify buying now.
- **Shipping origin decides the landed cost.** The DE page flags each listing
  with whether import charges apply. A Germany-stock item with no import
  charges is cheaper than a China-shipped one at the same sticker price once
  VAT and parcel handling on a low-value shipment are added, and it also
  arrives inside a return window. Prefer EU stock for anything under the
  low-value threshold or the user wants quickly.
- **Stay on the `de.aliexpress.com` host** so prices render in EUR. The
  `.us` host converts from USD, which adds a rounding step you then have to
  reason about in the comparison table.
