---
name: comparative-service-testing
description: "Compare competing services or models by testing them."
version: 0.1.0
platforms: [linux, macos, windows]
author: the user the user, Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [research, comparison, evaluation, web, benchmarking, verification]
    category: research
    related_skills: [grounded-citations, blocked-page-recovery, dogfood]
---

# Comparative Service Testing

When the user asks which of N competing services is best at some capability
(search quality, filters, precision, coverage, privacy), rank them by
**measuring each one**, not by reading listicles about them.

**Why:** "Best X" lists are affiliate farms. Their ordering tracks payout,
not capability — a site with the weakest search routinely tops the list
because it converts. Trusting them produces confident, wrong answers and
wastes the user's time on the winner. A measured ranking also survives
scrutiny: every claim maps to a number the user can re-run.

**Scope:** this skill covers *how to test and compare*. It is not a citation
mechanics skill (`grounded-citations`), not a QA pass on an app you own
(`dogfood`), and not a blocked-page recovery ladder
(`blocked-page-recovery`).

## When to Use

- "Which of these is best at X?" where X is a feature (search, filters,
  precision, coverage, speed, privacy) and the candidates are competing
  services, sites, tools, or apps
- "Is <service> actually good at X?" / "do these claims hold up?"
- Any "best-of" request where the obvious sources are affiliate listicles

Do NOT use for:

- ranking by price, popularity, or reviews where a public listing *is* the
  ground truth — read the listing
- comparing code libraries — check the ecosystem's own docs and benchmarks
- one service's own capabilities — read its documentation
- listening-history / scrobbling services (Last.fm, ListenBrainz, Maloja) —
  the deciding constraint is API state like timestamp windows, not a
  measurable query surface; use `music-scrobbling-services`

## Prerequisites

- `terminal` for scripted fetches, `browser_*` for JS-driven or WAF-walled
  sites
- A scratch dir for cached bodies: `--workdir` (default
  `$TMPDIR/hermes-probe`)

## How to Run

```bash
# 1. Discover how a site's search/filter UI is wired (forms, selectors, params)
python3 SKILL_DIR/scripts/probe_sites.py discover "https://example.com/search?q=x"

# 2. Measure every candidate against the same config
python3 SKILL_DIR/scripts/probe_sites.py run --config sites.json --md
```

`SKILL_DIR` is the directory holding this SKILL.md. Config format and the
full recipe: `references/search-grammar-probing.md`. Starter config:
`templates/probe-config.example.json`.

Worked example with measured results (adult tube sites):
`references/adult-tube-search-map.md`.

## Quick Reference

| Question | Measurement |
|---|---|
| Does search actually filter? | Control query returns a different result set than the real one |
| Is a filter enforced? | Filtered result-ID set differs from base; overlap ratio computed |
| Is a NOT operator real? | `count(plain) − count(AND term) == count(NOT term)` exactly |
| Is a result count live? | Count differs between real and control query |
| Are sites independent? | Same count string, same asset/API paths across domains |
| How relevant are results? | Fraction of top-40 titles containing every query term |

## Procedure

① **Turn the request into a measurement.** Write down the capability as a
predicate you can compute: "search filters", "a NOT operator exists",
"filters compose", "results are relevant to the query". Do not accept
"feels better". *Complete when:* every candidate can be scored on the same
predicate set.

② **Gather candidates, then distrust the ranking.** Treat listicles as a
source of *leads*, not verdicts. Note where each candidate came from so you
can later show a listicle's pick failed the test.

③ **Find each site's real search grammar.** Guessed query params
(`?q=`) 404 or silently ignore the query. Inspect the page's own form and
filter links: `browser_console` on
`document.querySelector('form')` and `input.name`, or grep the HTML for
`<form action>` and hrefs carrying sort/duration/quality params. Site
grammars are non-standard and one site in a group may use `?k=`, `?s=`,
`POST /searching/by-form`, or ignore params entirely.

④ **Run the control query.** Fetch the same endpoint with a nonsense token
(e.g. `zzqxwvunlikelyterm991`) next to the real query. If results do not
change, the site ignores your query and its "search" is decoration. This is
the cheapest discriminator and it catches the most traps.

⑤ **Prove filters enforce, with set overlap.** Extract a stable result
identifier (video key, `data-id`, permalink slug) for base and filtered
requests. Overlap identical to the base set means the filter is ignored;
zero overlap means it is genuinely enforced. Never infer enforcement from
the first page merely *looking* different.

⑥ **Prove boolean operators arithmetically.** For a claimed NOT operator,
check `count(plain) − count(AND term) == count(NOT term)` exactly. If it
does not balance, the operator is matching the literal string.

⑦ **Check for shared backends and static counters.** Identical result
counts across different domains, identical asset paths, or identical API
endpoints mean one company — so they are not independent options, and a
count that never changes is a marketing number, not a live count.

⑧ **Check jurisdiction.** Blocking and age-verification rules are
jurisdiction-specific and actively litigated; a site reachable from one
country may be blocked in another. Verify current status before
recommending, and never present a VPN as a legal workaround.

⑨ **Report as ranked tiers + an explicit traps section + a concrete
recommended setup.** Lead with the winner and the reason; name the
candidates that failed which test. State the method in one line, not an
essay. Say which candidates you could not measure and why.

## Pitfalls

- **A 200 response is not a search result page.** Always compare the page
  title/heading between the real and control query; a server that ignores
  the param returns its landing page with 200.
- **Never pipe large HTML through a truncating tool channel.** Reading
  responses back through a capped tool output silently cuts every page at
  the same byte length and makes all candidates look identical. Write
  bodies to disk with `curl -o`, then parse them locally with a script.
- **Same byte size across candidates is a truncation artifact, not a
  finding.** If two responses are the same size to the byte, suspect your
  transport before drawing a conclusion about the site.
- **Do not conclude a site is broken from a scripted fetch alone.** WAF
  interstitials and JS-only pages 403 or render empty under curl while
  working fine in the browser. Retry those in the browser before judging.
- **Do not hand-write long nested-quote Python inside a code-execution
  cell** — quoting errors eat the run. Write the script to a file, then
  execute the file.
- **A shared backend means a shared weakness.** If four "different" sites
  return byte-identical search pages, they are one product; report one
  entry, not four.
- **Filter params that change counts but not result sets** are re-labels,
  not filters. Check the ID set, not the count.

## Verification

- Every candidate was measured on every predicate in ①, or is explicitly
  flagged as unmeasured with the reason.
- The control-query result exists for every candidate — a candidate with no
  control query is untested, not passing.
- Each filter claim is backed by an overlap number, not a screenshot.
- The winner's advantage is stated as a measured difference, not a vibe.

Before trusting `scripts/probe_sites.py` on a full sweep, smoke-test it on
one site with a result you already know: run `discover` on that site, write
the config from what it reports, then check the script's `control_ignored`
and `changes_set` agree with the hand-measured answer. The measurement
method is sound; the script is an implementation of it and the per-site
regexes are always site-specific and worth confirming against one real
result before a run.
