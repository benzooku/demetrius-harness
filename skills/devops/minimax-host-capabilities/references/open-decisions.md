# Open decisions (2026-10-29 upgrade round)

Five decisions left on the table after the Hermes/MiniMax upgrade. Full
evidence: `~/.hermes/cache/scratch/research/HERMES-UPGRADE-IMPLEMENTED.md`.

## D1. The four remaining Tier-2 plugins

| Plugin | Recommendation | Reason |
|---|---|---|
| `hermes-lcm-x` | skip | Replaces the context system wholesale; Honcho already does memory. Two context systems is a debugging nightmare. |
| `context-audit` | skip | Overlaps `skill-cost`, which now exists and is better integrated. |
| `optmem-hermes` | skip | A second memory layer competing with Honcho. |
| `hermes-teammates` | maybe later | `delegate_task` + the Kanban board already cover it; the only gain is the steering UI. |

`aux-ledger` and `advanced-delegation` are already installed and enabled.

## D2. The cron token guard

Two findings change the shape of this:

1. **The data already exists.** `cron/scheduler.py` writes one JSONL line per
   fire to `~/.hermes/cron/usage_audit.jsonl` (`job_id`, `prompt_tokens`,
   `model`, `duration_ms`). 1,104 fires, 1.89 B prompt tokens.
2. **A ceiling cannot be a job-definition field.** The cron schema has no
   budget/limit field, so a hard in-scheduler gate needs a Hermes core
   change. Do not patch core for this.

The achievable version is a **monitor, not a gate**: a cron job reads the
audit, sums the last N hours per job, pauses or alerts above a line. Fails
*after* the burn rather than *before* it — weaker, but skills-layer only.

Burn per job (from the audit):

| Job | Fires | Prompt tokens | avg/fire | max/fire |
|---|---|---|---|---|
| `trading-heartbeat` | 770 | 987,257,683 | 1,282,152 | 48,344,131 |
| `ig-inbox-tick` | 187 | 807,566,451 | 4,318,537 | 60,116,968 |
| `trading-sunday-preview` | 9 | 77,809,131 | 8,645,459 | 58,145,715 |

`ig-inbox-tick` peaked at 60 M prompt tokens in a single fire. Its prompt
is 12,182 chars and the script attaches every candidate with cover paths.
Capping the script output to the top N is a change in the script itself and
costs nothing. Fix that first; the monitor is the safety net.

## D3. The cron cover images

`~/.hermes/cron/output/ig-inbox-tick/covers` — 4,546 PNGs / 2,185 MB.

| Bucket | Files | Size |
|---|---|---|
| Referenced by a live sweep JSON (audit trail) | 1,503 | 772 MB |
| Unreferenced | 3,043 | 1,413 MB |
| Unreferenced AND >7 days | 2,167 | 1,013 MB |
| Unreferenced AND >14 days | 8 | 4.6 MB |

The age distribution is lopsided: nearly everything reclaimable is in the
7–14 day band, so a ">14 days" policy reclaims nothing and ">7 days"
reclaims 1 GB.

Delete the 2,167 unreferenced covers older than 7 days (~1 GB). Keep the
1,503 referenced ones — they are the audit trail.

## D4. `git tag v2.0.0`

No tags exist. A pushed tag triggers a signed image build and a registry
publish. The working tree has uncommitted changes, so tagging now would
ship a tag that does not match the code. Commit first, tag second.

## D5. Item 22 — native MiniMax search backend

Keenable is the configured extract backend and works. The MiniMax search
endpoint (`POST /v1/coding_plan/search`, bearer-auth, body `{"q": ...}`)
returns ~10 results with no count or pagination knob — materially worse
than Brave-free. It would be a downgrade, not an upgrade. Keep deferring.

## Smaller open items

- `<host>-eduroam-backstop` cron job is disabled with no `paused_reason`.
  Resume or retire it deliberately.
- Three orphan audit IDs (`8866a7156299`, `6044434eb761`, `619afe4eedb5`)
  have usage rows but no live job — 9.5 M tokens unattributable.
- Three blackgem security findings (see the wiki's `traps.md`): finding 1
  is tracked since 2026-08-12 but has no FW security entry of its own;
  finding 2 (the OpenAPI spec promises a scope check the code does not
  implement) is the cheapest to fix.
