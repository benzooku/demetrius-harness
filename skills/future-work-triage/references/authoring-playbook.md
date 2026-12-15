# Future-Work Entry Authoring — quick reference

When the user says "file this as a future-work entry", "log this as a
bug", "create a new FW entry", or "drop this in the backlog folder" —
this is the playbook. The spec lives in the skill
(`future-work-triage/SKILL.md`); the schema lives in
`templates/FW-entry.template.md`; this file is the **how to decide**
guide.

## Pick the right category folder

| Folder | What lives here | When to file here |
|---|---|---|
| `bugs/` | **Reproducible defects** with severity + status lifecycle. One FW-NNN per unique root cause. | The user reports a bug from the UI; the testing pass finds a reproducible defect; a `docker logs` reveals a recurring error; a load-bearing functionality is missing. |
| `ux/` | UI affordances, copy, navigation, accessibility, error states, empty states. | The user says "the empty state is ugly", "there's no keyboard shortcut", "the layout collapses on mobile". |
| `extensions/` | Plugin system gaps — new behaviours, sandbox hardening, runtime registration. | A behaviour the plugin system doesn't support yet. |
| `api/` | `bg_api` surface — auth, versioning, OpenAPI, rate-limiting, pagination. | Missing endpoint, missing pagination, missing rate limit, missing OpenAPI doc. |
| `behaviour/` | Runtime correctness — race conditions, retry storms, billing edge cases, lifecycle hooks. | A latent race / timing issue; a worker that crashes under load. |
| `security/` | Threat model gaps, secret handling, tenancy boundaries, audit log shape. | A pentest finding; a missing permission key; a secret in source. |
| `performance/` | N+1, query plans, ETS caches, LiveView socket churn, Oban queue depth. | A query that times out at scale; an N+1 visible in the logs. |
| `devops/` | Install story, Docker, CI, release artifacts, migration story. | INSTALL.md gap, missing healthcheck, release artifact. |
| `observability/` | Telemetry events, dashboards, alert thresholds, error budgets. | A metric that's missing; an alert threshold. |
| `docs/` | Missing or stale design docs, ADRs, onboarding gaps. | A doc that contradicts the code; a section that's missing. |

When unsure: file under `bugs/` if the user found it from the UI;
otherwise pick the closest fit. Triage rank will re-sort later.

## Short entries for non-blocking findings (quick capture)

A `minor`/`nit` review finding, or a real issue spotted in code while doing
unrelated work, gets its OWN short entry — never only a paragraph inside
another entry's Resolution. Triage ranks files, so a finding that lives only
inside a closed entry is never seen again. File it the moment it is found.

Shape — frontmatter, one sentence, one fix line. Nothing more:

- `id`: next free FW-NNN, scanned globally across every category folder's
  frontmatter (the `<NN>` in the filename restarts per folder; the FW id
  does not).
- `status: idea`, `captured`, `source` (the review or commit that surfaced
  it), `severity` (`minor` or `nit`), `related` (the FW of the task that
  surfaced it, even if that entry is already closed — the provenance link).
- one sentence naming the file:line and what the code does wrong.
- one `**Fix:**` line.

No `## Repro`, no cost paragraph, no alternatives, no counter-argument. Put
it in `bugs/` if it is a defect in shipped code, otherwise the finding's own
category (`performance/`, `docs/`, `security/`, ...). Add an index row to
`~/vault/blackgem/future-work/README.md`. If the finding has no file:line
it is not a finding yet.

## Merge duplicates from multiple sources

A NEW FW entry is rare. **Most new entries are duplicates** of
something already on file. Before creating, check:

```bash
# 1. Search by keyword in titles
grep -lE "^# .*<keyword>" ~/vault/blackgem/future-work/*/*.md

# 2. Search by exact root cause phrase
grep -rlE "<verbatim phrase>" ~/vault/blackgem/future-work/

# 3. Search related/ links (likely-cross-linked entries)
grep -rl "FW-NNN" ~/vault/blackgem/future-work/  # where NNN = candidate match
```

If a match exists:

1. **Do NOT create a new entry.** Update the existing one:
   - Bump `last-seen: <run-id>` in frontmatter.
   - Append a `## Run history` line: `<run-id> — REGRESSION | STILL-OPEN | NEW-ANGLE — <one line>`.
2. If the new finding is the SAME root cause but a DIFFERENT surface
   (e.g. ISSUE-007 (register broken) and ISSUE-008 (login broken) are
   both = "missing csrf-token meta tag"), the existing entry's
   `## Repro` already covers both — just add a note in `## Run history`.
3. If the new finding is a DIFFERENT root cause that happens to be in
   the same area (e.g. "register form has wrong field label" alongside
   "register form 404s"), create a separate FW entry.

## Capture the cost in the body (not just the frontmatter)

The triage script reads `**Cost:** ~N days` from the body. If you
don't write it, triage assumes cost = 0 and may rank a 2-week job
above a 2-hour fix. Even a rough estimate helps:

```markdown
**Cost:** ~2 days for design + ~3 days to implement across all views.
```

## Cross-link aggressively

`related: [FW-XXX, FW-YYY]` is the cheapest way to get the right
ranking. The triage script gives +30 per related entry that is still
open. If FW-A "fixes" or "is a prerequisite for" FW-B, link them
bidirectionally. Open entries that block 3+ others always rank in the
top 5 — that's how to make sure the truly-load-bearing work surfaces
first.

## Status transitions

```text
idea → accepted → promoted-to-task → fixed-in-<branch-or-sha>
                ↘ rejected
                ↘ cascade-of-<FW-XXX>
```

When transitioning:

1. **idea → accepted** — usually happens at a Phase review. Add a
   short note in the body explaining the decision.
2. **accepted → promoted-to-task** — when you append a row to
   `design/v2/09-BUILD-SEQUENCE.md` for the upcoming phase. Add
   `promoted: phase-N task-N.M` to the body.
3. **→ fixed-in-<branch-or-sha>** — when the dispatch lands the
   branch. Add a `## Resolution` section with the verify-by-revert
   evidence.
4. **→ rejected** — when an idea won't happen. Add a one-line
   `## Why rejected` with the rationale (the ID stays; never delete).
5. **→ cascade-of-<FW-XXX>** — when the bug is downstream of another
   fix. The cascade entry will auto-resolve when the upstream lands.

## Never delete an entry

The FW folder is the **historical record**. Even rejected ideas
document why-we-didn't-do-this. Even fixed bugs document the
regression-test evidence + the SHA that closed them. The IDs stay
forever.

## Use the template

Copy `templates/FW-entry.template.md` and fill in the frontmatter. The
template has a comment block documenting every field — keep the
comment block in your draft (delete it after copy, or after first
push, your call).