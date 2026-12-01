---
name: host-scheduled-job-triage
description: Use when a recurring host job fails only when scheduled.
version: 1.0.0
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [devops, cron, scheduling, ddns, reliability, rate-limit, linux]
    related_skills: [lan-dns-resolution, diagnose, hermes-cron-jobs]
---

# Scheduled job triage on this host

## When to use

- A periodic job's log is full of errors or timeouts, but the thing it maintains still
  looks right.
- The same command succeeds when you run it by hand and fails when the scheduler runs it.
- A DDNS record, a sync, a watchdog or a health check "keeps breaking" and you cannot
  say what broke.
- A user asks "is there even a problem here?" about something that looks alarming in a log.

## Core move: the artifact is the deliverable, the log is not

Before diagnosing anything, prove whether the job's **output** is actually wrong. A log
full of failures and a correct end state can coexist for weeks, and fixing the noise
instead of the artifact burns the user's time on a non-problem.

```sh
# what the job is supposed to produce, and what it produces right now
dig +short AAAA <name> @1.1.1.1
ip -6 addr show <iface> | grep -o '<expected-ipv6>'
```

State the verdict in one sentence: *broken*, *working but noisy*, or *working and clean*.
"Working but noisy" is a legitimate finding and often the right answer - say it plainly
instead of escalating a fix for something that is not hurting anyone.

## Step 1 - Find the real scheduler and the real command

This host runs three independent scheduling systems. Do not assume which one owns a job.

| System | Where to look | Notes |
|---|---|---|
| System cron | `/var/spool/cron/crontabs/<user>` | plain shell scripts, no Hermes involved |
| Hermes cron | `~/.hermes/cron/jobs.json` | prompt/agent jobs, `hermes cron` CLI |
| Container cron | `docker exec <c> crontab -l` | busybox crond inside linuxserver images |

System cron for this user is **not readable** by `$USER` (`drwx-wx--T root:997` on the
directory). Read it through a read-only bind mount instead - no root needed, and it does
not touch the live crontab:

```sh
docker run --rm -v /:/host:ro alpine \
  cat /host/var/spool/cron/crontabs/$USER
```

If a job's log shows a cadence that matches no crontab entry, look at Hermes cron and at
container crontabs before assuming a rogue daemon.

## Step 2 - Read the log timestamp as a stopwatch

The timestamp a job writes is taken *after* the work it describes. When the log entry
lands at `:11` for a job the scheduler fires at `:00`, the eleven seconds went somewhere
inside the job - usually a client-side timeout, not a slow scheduler.

That single observation often names the failing step before any code is read.

## Step 3 - Manual success vs scheduled failure means the RATE, not the call

This is the highest-value move in this skill, and it is skipped constantly. If the same
command passes by hand and fails under the scheduler, the difference is not the command.
It is the **volume** the scheduler generates.

Replaying the job's real daily volume as a burst finds the knee that manual testing can
never reach:

```python
import subprocess, time
from concurrent.futures import ThreadPoolExecutor

def one(_):
    t = time.time()
    p = subprocess.run(["curl", "--max-time", "12", "-fsS", "-o", "/dev/null", URL],
                       capture_output=True, text=True)
    return (p.returncode, round(time.time() - t, 2))

for volume in (4, 24, 48, 288):          # volume = calls per day in the real setup
    with ThreadPoolExecutor(max_workers=8) as ex:
        res = list(ex.map(one, range(volume)))
    fails = sum(1 for r in res if r[0] != 0)
    slow = sum(1 for r in res if r[1] > 5)
    print(volume, "fails", fails, "slow", slow, "max", max(r[1] for r in res))
```

Sweep the volumes. The provider's tolerance is a *knee*, not a cliff, and the fix is
"publish less often", not "the provider is broken".

Two corollaries that save time:

- **Single calls always pass.** A green manual run proves nothing about the scheduled
  path. Never conclude "works fine" from a handful of manual calls.
- **Watch latency, not just error count.** A volume that produces 0 timeouts but many
  5-10s responses is already past the knee - the next provider hiccup turns those into
  hard timeouts.

## Step 4 - Name the variable you changed

The failure lives in one dimension. Write it down as a table (volume vs failures vs
slow responses) rather than prose, and let the table carry the argument. A reviewer
should be able to read the knee off the numbers.

## Step 5 - Fix shape, in this order

1. **Skip the work when there is nothing to do.** If the job's input did not change, do
   not call the API. This removes almost all of the volume and is the actual fix.
2. **Lower the frequency** to the rate the target tolerates. Measure the knee first.
3. **Add a retry** to the client so a transient stall does not become a failed run.
4. **Leave the schedule alone** until the variable that actually breaks is known.

Order matters: retrying a job whose volume is the problem multiplies the load at exactly
the moment the provider is already struggling.

## Pitfalls

- **Do not escalate a fix for a non-problem.** If the artifact is correct, say so and
  report the residual risk instead of the alarming log line.
- **Do not blame the network when the timing is the tell.** "Connected, TLS finished, the
  response body never arrived" is a server-side stall, not a connectivity fault. Check
  `time_connect` / `time_appconnect` versus `time_total` to separate the two.
- **Do not chase the scheduler.** Reproduce the *schedule's* volume, not your own test
  pattern.
- **Leave the crontab alone unless you are asked.** Changing cadence is a state change
  the user owns. Propose the number, let them pick it.
- **Clean up your probes.** Background pollers, temp scripts and watchdogs started for
  the diagnosis are yours to kill before you report.

## Reference

- `references/ddns-updaters.md` - DDNS updater scripts on this host: layout, address
  selection, provider API semantics, and the measured tolerance knee.
- `lan-dns-resolution` - the resolution side of the same chain (a record can be correct
  in public DNS and still be invisible on the LAN).
- `hermes-cron-jobs` - Hermes' own scheduler, when the job in question is a Hermes job.
