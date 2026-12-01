# Cron timezone gotcha — worked example

The 2026-08-09 trading-heartbeat bug, end to end. Use this as a
checklist any time you edit a cron schedule.

## The bug

Session goal: tighten the trading heartbeat from 24×7 to weekday-only
cash session. The west-1 (Berlin) host is CEST (UTC+2 in summer). The
target session was 09:00-16:00 ET (US cash session).

The agent wrote `0 9-22 * * 1-5` thinking in UTC. `hermes cron`
interprets cron expressions in the host's local timezone. The job
fired 09:00-22:00 **Berlin** = 07:00-20:00 UTC = **03:00-16:00 ET**.

Concrete damage: the agent was firing from 3am ET through 4pm ET —
catching the closing candle but missing pre-market and the first 6
hours of every cash session. The MRNA entry on 2026-08-03 happened
at 15:54 UTC (11:54 ET) instead of 13:30 UTC (09:30 ET) because the
cron wasn't even *running* during the 09:30-11:30 ET window. The
catalyst was identified too late to size up pre-event.

## Why I made the mistake

Two compounding assumptions:

1. **Mental model said "cron is UTC"** — true for container/system
   crontab on AWS-style servers, but Hermes' `hermes cron` is a
   managed scheduler with its own timezone behavior tied to the host.
2. **Did not verify with `next_run_at`** — the `cronjob action=update`
   response confirms the new schedule is saved, but doesn't show
   "this will fire at HOST-time X = UTC-time Y = ET-time Z." The
   `next_run_at` field returns an ISO timestamp in the host's local
   timezone with offset, which is the only ground truth.

The `hermes-cron-jobs` skill already had a one-line pitfall
("Cron expressions are in the HOST's local TZ, not UTC. The German
box is CEST (UTC+2 in summer, UTC+1 in winter). Verify in `hermes
cron list` under `Schedule`.") — too short. The pitfall didn't say
"verify with the next_run_at timestamp" and didn't show what a
wrong expression looks like.

## The fix

Two parts:

### 1. The new schedule

```bash
# Agent mode, weekday cash session 09:00-16:00 ET
cronjob action=update job_id=46cb844dfc2e schedule="0 15-22 * * 1-5"
# Next run: 2026-08-10T15:00:00+02:00  (CEST) = 09:00 ET pre-market ✓
```

### 2. The verification recipe

After every cron expression change, compute and inspect **three
clocks**:

```bash
# 1. Read what the scheduler thinks
cronjob action=list | jq '.jobs[] | select(.id=="<job_id>") | {schedule, next_run_at}'

# 2. Convert the schedule to host-local time
# (mental arithmetic, but do it)
#   0 15-22 * * 1-5 CEST = 15:00-22:00 Berlin = 13:00-20:00 UTC = 09:00-16:00 ET

# 3. Confirm next_run_at matches the expected clock
# next_run_at: 2026-08-10T15:00:00+02:00  →  09:00 ET  ✓
```

The third step is the only one that catches a wrong-timezone edit.
The first two are easy to misread because the cron string and the
ISO timestamp both look plausible on their own.

## Symptom → diagnosis map

When a cron edit "doesn't seem to work" or the agent isn't running
when expected, walk this:

| Symptom | Likely cause | Check |
|---|---|---|
| Cron fires at wrong wall-clock time | Wrote `cron` in UTC, host is CEST | `cronjob list` next_run_at + manual conversion |
| Cron fires but on wrong days | Day-of-week 1-5 vs 0-7 confusion | `0` is Sunday in cron; `7` is also Sunday (some implementations) |
| Cron fires at unexpected offset during DST | Cron ignores DST transitions on some schedulers | Read scheduler docs; Hermes `hermes cron` uses host TZ which auto-DSTs |
| Cron doesn't fire at all | Job is paused, or `enabled_toolsets` is malformed | `cronjob list` shows `last_status`; check the footgun in SKILL.md |
| Cron fires but agent says wrong thing | `AGENTS.md` in `workdir` is stale | Read the file the agent reads |

## Concrete edits that have survived

These are the canonical cron expressions on the west-1 box, all in
CEST. Future agents should be able to copy-paste them:

```cron
# Daily morning brief, 09:30 ET weekdays
30 15 * * 1-5

# Daily post-mortem, 16:30 ET weekdays
30 22 * * 1-5

# Weekly review, Sun 17:59 ET
59 23 * * 0

# Focus scan, 09:00 ET weekdays (runs 15 min before morning brief)
0 15 * * 1-5

# Hourly trading heartbeat, 09:00-16:00 ET weekdays
0 15-22 * * 1-5

# Sunday pre-open preview, 09:00 ET (planning tick, no orders)
0 15 * * 0
```

The pattern: `0 15-22 * * 1-5` = 09:00-16:00 ET in CEST. The CEST
column is the host's local time. **When reviewing or modifying these
expressions, think in CEST first, then convert to ET/UTC for the
table comment.**

## The lesson

Cron schedules are deceptively timezone-sensitive. The cost of
getting it wrong is silent — the cron fires, looks fine, but at the
wrong time. The MRNA entry happened too late to be a clean pre-event
play because the cron was clocked wrong. The post-mortem analysis
showed the agent was catching the closing candle but missing pre-market
— that was the 2026-08-09 bug surfacing as a PnL pattern, not as a
scheduler error.

**Verify in three clocks (host / UTC / ET) before any cron expression
edit.** The cost is one minute; the alternative is a silent systemic
underperformance that's hard to attribute to the cron when you find
it three months later.
