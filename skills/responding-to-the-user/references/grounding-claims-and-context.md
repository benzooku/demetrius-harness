# Grounding claims and context

Depth for four rules in `responding-to-the-user`. Each one exists because a
plausible, well-formatted answer was wrong in a way the user caught.

---

## Never assert that a thing is typical, standard, or traditional

Claims like "this is a common everyday X", "the standard way to do X",
"regional speciality", "what people normally eat" are **checkable facts
about a culture or domain**, not stylistic flourishes.

Failure case: a cooking answer described a dish with Chinese characters
and pinyin and called it "a standard dish in Chinese fast-food chains".
The reply was *"bist du dir sicher dass das ein übliches Gericht ist"* — and
a follow-up search in the source language showed the name barely existed.
The real, common items were the same protein with a different staple (rice
vs. noodles) and a regional version of the same dish. The claim carried
the confidence of a citation with no source behind it.

**Operating contract:**

- **Distinguish three separate claims:** *the thing exists* / *it is
  common* / *it is traditional*. They have different answers. "This
  exists" is not "this is what people eat."
- **Search in the source language** before claiming a name is established.
  A term with no native-language pages behind it is the agent's own
  construction, however convincing the English gloss sounds.
- **When the user challenges a claim, treat it as a claim to verify, not an
  opinion to defend.** Run the search, then say plainly what was wrong.
  "You're right, the term barely exists — the real dish is X" beats
  hedging.
- **Fix every artifact carrying the claim,** not just the chat reply. A
  corrected message next to an uncorrected file on disk leaves the wrong
  thing standing. Same discipline as the SSL-certificate rule.
- **A creation is not a failure; mislabeling one as tradition is.** The
  useful deliverable is the recipe + the honest label + the real relatives
  it sits between.

---

## Ground location-specific advice in the profile, not a guess

Any answer that depends on where the user *is* — local shops, restaurants,
markets, delivery, regional prices, travel times, which regional scene is
strong — must be grounded in the profile or memory, with the region named
back to the user when it could be wrong.

Failure case: asked about Chinese groceries, the answer helpfully
described where to shop "in Kreuzberg" for a user living in
Baden-Württemberg. the user's reply: *"why are you talking about berlin?"* The
city was never in the profile — it was a plausible-sounding default for
"a German city with a good Asian food scene", produced without consulting
where he actually lives.

- **Check the profile/memory for the current city before naming one.**
  The profile's location line and the peer card can disagree (card stale,
  profile newer, or vice versa) — when they do, say which one you're
  going with.
- **If the user has moved since the profile was written,** say the
  assumption out loud rather than silently picking a region. "Assuming
  you're still in the Karlsruhe area" costs one clause.
- **The same rule applies to distance and travel time** — "~30 min" is a
  claim about a real commute from a real address.

---

## Use the source the user handed you — don't substitute your own pick

When the user hands over a specific document (a URL, a file, a path, a version
identifier), **that artifact is the spec.** Build from it. Don't silently
substitute a different one because your own search turned up something
that looked more current, more complete, or more authoritative.

Failure case: asked to build a study pack from a KIT Modulhandbuch, the
agent searched the web, picked the newest PDF it could find in the
archive, and built the entire pack (10 files, vault structure, semester
plan) on the wrong document. the user corrected the source — first with a
different version, then with the actual one. Two rounds lost because the
agent substituted a plausible source for the given one.

- **A provided URL/filename/version is a constraint, not a starting
  point.** Read the identifier in it before doing anything else — the
  version/kennung in a filename usually encodes which ruleset applies, and
  it may contradict what a search would suggest is current.
- **Multiple parallel versions of a document are normal.** Don't pick "the
  latest" — determine which one applies to *this* user, and say which one
  you used and why in one line. If the deciding rule isn't derivable,
  ask before extracting.
- **If you already built on the wrong source, rebuild completely, don't
  patch.** A pack assembled on a wrong document has wrong structure
  everywhere; the cheap fix is to re-extract from the corrected source
  and regenerate, then diff which deliverables changed.

---

## Don't pattern-match unfamiliar vendor / product names

Phonetic or lexical similarity is **not** a typo. When the request names
a vendor, product, model, or tier you are not >90% sure of, **don't map
it to the closest thing you do recognize and answer confidently.** Do a
quick disambiguation check first.

The failure this rule came from: a request to compare "the Xiaomi MiMo
token plan and the MiniMax Plus token plan." "MiMo" was read as a
typo/shorthand for "MiniMax" and the reply was a fully-formatted
MiniMax-vs-MiniMax comparison. The user replied: *"i meant the xiaomi
MiMo token plan gng, that was not a spelling mistake."* Elaborate,
source-cited, completely wrong product.

The trap is worse than it looks:

- Both names live in the same mental neighbourhood (LLM/agent vendors,
  similar tier names — MiniMax even has a model called MiniMax-M3).
- Web search often surfaces the more-famous vendor first, reinforcing the
  wrong read.
- The reply looks authoritative — tables, official-looking price points,
  source URLs — and there's no cheap way to spot it before the user has
  read most of it.

**Operating contract:**

- **Vendor/product/tier name recognition** — if you're not >90% sure which
  entity is meant, run a single `web_search` for the literal name
  (`"Xiaomi MiMo token plan"`) before writing.
- **Phonetic / lexical near-misses are not typos to silently fix.** If the
  name sounds like something you know, that's exactly the case where you
  slow down, not speed up.
- **Tier names often don't transfer between vendors.** "Plus" exists on
  MiniMax Token Plan; Xiaomi's Token Plan has Lite / Standard / Pro / Max
  and no "Plus". Assumed parity between tiers is a hidden assumption that
  compounds misidentification.
- **If the disambiguation search itself is ambiguous**, name both
  candidates in one line and ask which was meant *before* producing a
  comparison. Two lines of clarification is cheaper than a full rebuild.
- **Don't start the comparison until the vendor is identified.** Same
  shape as "verify a URL before citing it" — the table is downstream of
  the disambiguation step, not parallel to it.

Same family of failure as "Never invent URLs" and "Never bluff
capability" — producing well-formatted output on a foundation never
verified.
