---
id: FW-NNN
status: idea
captured: YYYY-MM-DD
source: "<free-text provenance — testing pass run-id, design-doc line, or 'during task X'>"
severity: blocker
related:
  - FW-XXX
  - FW-YYY
---

# <Title>

> **Field reference** (do NOT delete):
>
> | Field | Required? | Values | Notes |
> |---|---|---|---|
> | `id` | yes | `FW-NNN` | Never reuse. Surviving merge keeps lower number. |
> | `status` | yes | `idea` · `accepted` · `discussed` · `promoted-to-task` · `fixed-in-<branch>` · `rejected` · `cascade-of-<FW-XXX>` | The triage script skips `fixed-in-*` and `rejected` by default. |
> | `captured` | yes | `YYYY-MM-DD` | First-seen date. Triage uses this for the age penalty. |
> | `source` | yes | free-text | Provenance line — testing pass run-id, design-doc line, "during task X". |
> | `severity` | bugs/ only | `blocker` · `major` · `minor` · `cosmetic` · `nit` | Triage aliases: `high`=major, `medium`=minor. `blocker` = 100, `major` = 40, `minor` = 10, `cosmetic` = 3, `nit` = 1. |
> | `related` | optional | list of FW-IDs | Cross-links. Triage gives +30 per related entry that's still open (this is the **dependency-position bonus** — entries that block others rank higher). |
> | `last-seen` | bugs/ optional | `YYYY-MM-DD` or `YYYY-MM-DD_HHMM` | Most recent testing pass that surfaced this bug. |
> | `promoted:` (body, optional) | optional | e.g. `promoted: phase-5 task-5.3` | When `status: promoted-to-task`, record the destination task. |
> | `deferred:` (body, optional) | optional | e.g. `deferred: phase-6 (after billing lands)` | When intentionally parked. |
>
> **Body sections** (recommended; the triage script does NOT parse the body
> except for `**Cost:** ~N days` and `## Why` / `## What` / `## Impact`
> for non-bug impact hints). The convention for **bugs/**:
>
> ```markdown
> ## Bug
> ## Repro
> ## Expected
> ## Actual
> ## Guess at source
> ## Workaround
> ## Suggested fix (sketch)
> ## Resolution status     # OPEN | FIXED-IN <branch> | CASCADE-OF <FW-XXX>
> ## Run history           # one line per testing pass: "<run-id> — NEW | STILL-OPEN | REGRESSED | FIXED-IN <branch> — <one line>"
> ```
>
> The convention for **design entries** (ux/extensions/api/...):
>
> ```markdown
> ## What       # one paragraph
> ## Why        # the gap
> ## Cost       # **Cost:** ~N days/hours
> ## Alternatives considered
> ## Counter-argument    # be honest — every idea has one
> ```

<The actual content goes here. See existing entries for tone and length.>