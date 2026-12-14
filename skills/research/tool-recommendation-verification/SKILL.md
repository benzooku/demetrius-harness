---
name: tool-recommendation-verification
description: "Use when recommending a tool against a feature checklist."
version: 0.1.0
platforms: [linux, macos, windows]
author: the user the user, Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [research, recommendation, tooling, feature-verification, shortlist]
    category: research
    related_skills: [comparative-service-testing, grounded-citations, product-price-monitor]
---

# Tool Recommendation Verification

When the user asks for a tool that must do A, B and C on platform X, treat it
as a **feature-checklist verification** task, not a summary of what the search
results say.

**Why:** feature claims live in plugin registries, package manifests and
official plugin lists, and a plausible search result is often a stale fork or
a blog that paraphrased a version from a year ago. Two failure modes to
avoid: recommending a fork's rebuild because its README tagline matches, and
attaching a plausible tool to a requirement the platform cannot deliver at
all (the ceiling is a property of the platform, not of the app).

**Scope:** this skill covers shortlisting existing software against a user's
requirement list. It is not measuring service quality against a predicate set
(`comparative-service-testing`), not price monitoring (`product-price-monitor`),
and not citation mechanics (`grounded-citations`).

## When to Use

- "I want a client for X with A, B and C"
- "Is there a Windows/Linux equivalent of <mobile app>?"
- "Which tool should I use to do Y, it needs to support P and Q"

Do NOT use for:

- picking a library or dependency (check the ecosystem's own docs)
- buying decisions driven by price and reviews (read the listing)
- building something new rather than adopting something (see
  `side-project-selection`)

## Procedure

① **Turn the request into a gate list.** Write every requirement as a binary
predicate: platform, must-have features, nice-to-haves, and the *implicit*
requirement (usually "keep using my existing account/library"). A tool that
fails one must-have is out regardless of how polished it is.

② **Separate gates from preferences.** Order the answer by gates met, then by
preferences. Never let a candidate that fails a gate stay in the ranking
because it wins on polish.

③ **Gather candidates from several routes**: the project's official site, the
upstream repo, package-manager catalogs (winget, scoop, brew, flatpak), and
plugin/extension stores. Search results are leads, never verdicts.

④ **Identify the canonical upstream.** Many repos share an identical README
tagline because they are forks of one project. Establish which one is
upstream (ownership, release cadence, official site link) and recommend only
that one. Flag that sibling repos sharing the tagline are stale forks whose
release artifacts are untrusted rebuilds.

⑤ **Verify each gate against a machine-readable source.** Plugin registry
JSON, package manifest, or the official plugin/feature list page. Enumerate
the ids and grep for the feature; do not trust a prose sentence on a blog.
Where to find these sources and how to enumerate them:
`references/feature-verification-sources.md`.

⑥ **Distinguish implementation classes.** A feature can be "blocked" (a plugin
filters it out) or "structurally absent" (the tool fetches the raw stream, so
the thing never arrives). These differ in reliability and in what breaks
when the upstream changes — say which one a candidate offers.

⑦ **Check the platform's hard ceiling for the one requirement that sounds
like a bonus.** Audio bitrate, resolution, DRM, codec and container limits
are set by the source service and the client device, not by the wrapper. If
the ceiling makes the ask impossible in the recommended tool, say so plainly
and give the real paths (different client, different tool, or accept the
limit). Do not repeat the user's assumed ceiling as fact.

⑦b **Classify each missing feature as client-side or server-side before
promising it.** A free tier can withhold a feature in two places: the app
refuses to show or enable it, or the service API refuses to serve it.
Client-side withholding is patchable; server-side withholding is not. The
distinction decides whether "unlock it for free" is even a real option:
offline downloads, track download entitlements, and lossless tiers are
typically server-side, so a patched or repackaged client will render the
button and then fail. Verify which side gates the specific feature the user
asked for, and say so rather than repeating a download-site's claim.

⑧ **Verify the install path and the trust caveats** for the target platform:
exact package-manager command and id, whether builds are signed, what
SmartScreen/Gatekeeper will say, whether checksums are published.

⑨ **Deliver as: winner first with config steps for the must-haves, why the
others lost, the ceiling reality-check, and the trust caveat.** Name the
tool to skip and the reason. If you could not verify a gate, say which one
and why instead of implying full coverage.

## Pitfalls

- **"Has a plugin for X" ≠ "the X plugin does what the user wants."** A
  dashboard/read/sync plugin is not a write/scrobble/submit plugin. Grep
  plugin names for direction words (dashboard, sync, scrobble, submit,
  browse, play) and read the plugin's own description.
- **Repo-tagline collisions mean forks.** Do not recommend a fork's release
  binary because its README description matches the upstream verbatim.
- **Never present a bitrate/quality tier without its conditions.** Free vs
  paid, desktop vs mobile client, and audio vs video tier change the number.
- **A browser extension does not automatically work inside an app that
  embeds a browser.** Electron-based wrappers generally do not load
  arbitrary Chrome extensions, so an extension-based workflow is a separate
  tool, not a plugin of the recommended one.
- **You usually cannot test the app locally.** When the target OS differs
  from the host, say the recommendation is source-verified but untested, and
  give exact steps instead of implying hands-on validation.
- **Do not pad the shortlist.** One recommendation with a reason beats five
  semi-relevant options; list a runner-up only when it wins on a different
  axis the user cares about.
- **A patched or repackaged app is not a free tier, it is a liability.** When
  the user accepts "an app with ads removed", price in the account-ban risk
  (services ban on anti-manipulation grounds), the update breakage (the patch
  stops matching the app's internals on the next release), and the supply
  chain (sideloaded binaries outside the store). Say this once, plainly, then
  answer the request anyway if the user still wants it. Do not refuse, and do
  not present the cracked build as if it were equivalent to a subscription.
- **Check whether the feature already exists as a first-class feature of a
  maintained project** before proposing a patch. An official or
  community-maintained patch bundle (with a public repo, an issue tracker,
  and active release cadence) is a different proposition from a random APK
  mirror: it is auditable, and the maintainer fixes breakage.

## Verification

- Every must-have gate maps to a registry id, manifest entry, or URL.
- The upstream project is named, and forks are excluded from the install
  instructions.
- Install commands were taken from the package catalog, not from a blog
  snippet.
- The ceiling claim for the "nice-to-have" requirement is sourced and states
  its conditions.
- Unverified gates are explicitly flagged rather than silently assumed.
