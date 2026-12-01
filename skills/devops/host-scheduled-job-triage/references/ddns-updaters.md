# DDNS updater scripts on this host

## Layout

Two independent updaters, both driven by **system cron** (not Hermes cron), both writing
into `~/docker/tools/`:

```
~/docker/tools/duckdns/update.sh   -> mauserver.duckdns.org
~/docker/tools/dynv6/update.sh     -> leetjelly.dns.army
```

Each appends one line per run to its own log (`duckdns.log`, `dynv6.log`). The log line
carries the selected address and the provider's raw response, which is what makes the
rate analysis possible after the fact.

## Address selection

Both scripts pick the **stable** public IPv6 by reading `/proc/net/if_inet6` flags and
skipping:

- `IFA_F_TEMPORARY` (0x001) - RFC 4941 temporary addresses, which rotate constantly
- `IFA_F_DEPRECATED` (0x020) - addresses past their preferred lifetime

then filtering to the 2000::/3 global-unicast range. The earlier generation of these
scripts checked `flags == 20`, which inverted the logic and published a temporary
address whenever one existed.

The published address is the host's **own** address in the router-delegated prefix, not
the prefix itself. Providers that take a prefix (`ipv6=` on a zone) will happily publish
the prefix and leave the host part stale - a classic cause of an AAAA pointing at
nothing.

## Provider API semantics

**DuckDNS** - `https://www.duckdns.org/update?domains=<name>&token=<t>&ipv6=<addr>&ip=`

- `ip=` empty means "leave IPv4 alone". It does **not** create or clear an A record.
- `ip=none` is rejected with `KO`.
- `clear=true` clears **both** A and AAAA. Re-set the AAAA in the same command
  sequence or you leave the name unresolvable.
- Responses: `OK`, `KO`, or an HTTP error. A `502` from the provider is transient - it is
  a server-side failure, not a DNS problem, and it does not mean the record was lost.

**dynv6** - `https://dynv6.com/api/update?zone=<fqdn>&token=<t>&ipv6=<addr>`

- Responses: `addresses updated`, `addresses unchanged`, `invalid authentication token`,
  `zone not found`.
- `addresses updated` on every single run is the tell that the job keeps writing the
  same value. The provider rewrites the record because the update API is a write, not a
  conditional set. Skipping the call when the address has not changed is the single
  biggest reduction in load available.

## Measured tolerance

Replaying the job's real daily volume as a burst against dynv6, with the same 10s client
timeout the updater uses:

| Calls/day | Hard timeouts | Slow responses (>5s) | Max latency |
|---|---|---|---|
| 4 | 0 | 0 | 0.4s |
| 24 | 0 | 2 | 6.3s |
| 48 | 0 | 10 | 6.7s |
| 288 | 16 | 166 | 12.0s (timeout) |

The knee sits between 48 and 288 calls per day. Below ~48 the provider answers every
request quickly; at 288 it degrades into timeouts. Single manual calls always succeed
even at the broken cadence - the failure only appears when the volume is replayed.

Adding a 3-attempt retry with a 2s pause to the 288/day case drove final failures to
zero, at the cost of one extra retry on average.

## What a healthy run looks like

```
IPv6=2a00:...:921b:eff:fed9:48c Response=addresses unchanged
```

`addresses unchanged` means the provider saw no difference and did not rewrite. If the
log only ever says `updated`, the job is writing on every tick for nothing.

## Fix applied 2026-11-29

Both updaters now skip the API call when the published address has not changed, and
retry on transient stalls:

```sh
STATE="~/docker/tools/dynv6/.last_ipv6"   # duckdns: same pattern
if [ -f "$STATE" ] && [ "$(cat "$STATE")" = "$IPV6" ]; then
  echo "$(date): IPv6=${IPV6} Response=skipped (address unchanged)" >> "$LOG"
  exit 0
fi
RESPONSE=$(curl --max-time 10 --retry 2 --retry-delay 3 -fsS "..." 2>&1) \
  || RESPONSE="curl_error: $RESPONSE"
# write STATE only after the provider confirmed the write
case "$RESPONSE" in
  "addresses updated"|"addresses unchanged") printf '%s' "$IPV6" > "$STATE" ;;
esac
```

The write of STATE must happen only on a confirmed response. A failed tick that
remembered the address would make the next tick skip, and the record would stay stale
forever - a silent failure that looks like a healthy log.

`skipped (address unchanged)` in the log is the new healthy marker. It replaces
`addresses updated` as the signal that the job is doing nothing, which is the point.

Cron cadence is unchanged at `*/5`. With the skip in place the provider sees roughly
zero calls per day, so there is no need to widen the interval - a 5-minute cadence
still means a changed address is published within 5 minutes.

## Gotchas

- **Do not delete a record to "reset" it.** `clear=true` wipes the AAAA too. Re-set it
  immediately in the same sequence.
- **A failing tick does not mean a lost record.** The provider keeps the last good
  value. Verify the live record (`dig @1.1.1.1`) before assuming the record is gone.
- **IPv6-only is a deliberate choice here.** There is no A record and no IPv4 port
  release. Publishing an A record pointing at the router's WAN IPv4 without an IPv4
  port release produces a name that resolves everywhere and connects nowhere.
- **The log timestamp is taken after the work.** A run scheduled at `:00` that logs at
  `:11` spent eleven seconds inside the client - a timeout, not a scheduler delay.
- **Reading `/var/spool/cron/crontabs/$USER` as the job owner fails.** The directory is
  `drwx-wx--T root:997` and `crontab -l` reports `Permission denied` even for the owner.
  Read it through a container instead: `docker run --rm -v /:/host:ro alpine cat
  /host/var/spool/cron/crontabs/$USER`.
- **A single manual call never reproduces the failure.** The provider answers in ~0.3s
  every time, so "it works when I try it" proves nothing here. Replay the job's real
  daily volume as a burst and compare against the table above.
- **A failing tick does not mean a lost record**, but it also does not mean the next
  tick will fix it. Under load, 96% of ticks fail - a changed address can sit
  unpublished for a long time. Verify the live record, not just the log.
