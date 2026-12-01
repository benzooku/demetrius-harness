---
name: lan-dns-resolution
description: Use when a name resolves outside the LAN but not inside it.
version: 1.0.0
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [network, dns, lan, router, ipv6, ddns, fritzbox]
    related_skills: [diagnose, self-hosted-media-stack]
---

# LAN DNS resolution failures

## When to use

- A hostname works from the outside world but does not resolve for any device on the home LAN.
- It resolves on a phone on mobile data, or on a laptop on a foreign wifi, but not on the home wifi.
- A phone hotspot fixes it, unless the hotspot phone itself is on the home wifi.
- `curl` says "Could not resolve host" but the service is obviously up.

Do NOT reach for this when the name fails everywhere including foreign networks - that is a
public DNS or the DDNS record itself, not the LAN resolver.

## Core move: split the chain into three independent questions

1. Does the name resolve at all, and through which resolver?
2. If it resolves, is the target reachable?
3. Whose resolver is the client really using?

Never answer these in one hop. A "could not resolve" error collapses three distinct faults
into one message, and the fix for each is in a different place.

## Step 1 - Query every resolver in the chain, side by side

```sh
for r in 192.168.178.1 1.1.1.1 8.8.8.8 9.9.9.9; do
  for h in <name> <name2>; do
    printf "%-30s A: %-16s AAAA: %s\n" "$h" \
      "$(dig +short A    "$h" @"$r" | tr '\n' ' ')" \
      "$(dig +short AAAA "$h" @"$r" | tr '\n' ' ')"
  done
done
```

Always ask for A and AAAA separately and for both record types. A router that returns
`NOERROR` with zero answers in the ANSWER section is *filtering*, not failing to find the
record - `dig +noall +comments +answer +authority` shows the difference between
NODATA (filtered) and NXDOMAIN (name genuinely absent).

## Step 2 - Prove the client is innocent before touching its config

Users almost always blame the machine that failed ("sounds like a config issue on my
laptop"). Reproduce the same lookup from a *second* host on the same LAN - a server, a
phone, a container. If the server itself fails the identical lookup, the fault is the
network path, and no amount of client-side DNS config will fix it.

Do this before proposing any client change. It costs one command and prevents fixing the
wrong box.

## Step 3 - Separate resolution from reachability

Once you have an address, prove the service answers it with correct SNI, bypassing DNS
entirely:

```sh
curl -sS -o /dev/null -w "%{http_code} %{remote_ip}\n" --max-time 10 \
  --resolve <name>:443:[<ipv6>] https://<name>/
```

A 2xx/3xx here means DNS is the only broken link. If this also fails, the service or the
port forward is a second, separate fault - do not merge them into one story.

## Step 4 - Is the filter name-based or address-range based?

This distinction decides the fix, and it is cheap to test. Encode an arbitrary IP into a
hostname with a wildcard DNS service (nip.io / sslip.io) and compare inside vs outside the
router's own range:

```sh
# IPv6 in the router-delegated prefix vs an address outside it
dig +short AAAA 2a00-6020-77e8-3e00-921b-eff-fed9-48c.nip.io @<router>
dig +short AAAA 2a00-6020-77e8-3e00-921b-eff-fed9-48c.nip.io @1.1.1.1
dig +short AAAA 2606-4700--1111.nip.io @<router>          # control, outside the prefix
```

- Inside-prefix name fails, outside-prefix control succeeds -> the router filters by
  **address range** (rebind protection). The fix is a router-side exception for the
  affected FQDNs, not a resolver change.
- Both fail -> the wildcard service is not resolving for you; fix the probe format first
  (nip.io wants `2606-4700--1111` with an empty group for `::`, brackets break it).

Read the router's own delegated prefix off the host, do not guess it:

```sh
ip -6 route | grep -E "::/5[0-9] via"     # the /56 or /48 the router hands out
```

## Step 5 - Check the client's *effective* resolver, not the configured one

On systemd-resolved hosts the Global scope is only a fallback. A link with
`DefaultRoute=yes` wins, and its per-link DNS is what actually gets used:

```sh
resolvectl status | grep -A6 '^Link'     # which link has DefaultRoute
resolvectl query <name>                  # the real answer, through the real path
```

A "Global DNS: 1.1.1.1" that looks like it should fix things does nothing while the LAN
link advertises the router and carries the default route.

## Symptom map

| Where it works | Where it fails | Fault |
|---|---|---|
| foreign wifi, mobile data | home wifi | LAN resolver filters the name |
| phone on mobile hotspot | laptop on that hotspot | carrier resolver is fine |
| phone hotspot, phone on home wifi | same laptop | hotspot forwards the home resolver, filter returns |
| nowhere, any network | everywhere | DDNS record wrong / public DNS issue |

## Fix ordering

1. **Router-side exception for the affected FQDNs.** Fixes every device in the house at
   once and keeps the local zone (`fritz.box`) working.
2. **Client-side resolver override** as a fallback. Works, but you lose the router's local
   zone and any other router-provided split-DNS names.
3. **/etc/hosts entries.** Last resort, and they rot when the DDNS address changes.

Always state the trade-off of option 2 before doing it rather than after.

## Two extra checks that bite later

- **Does an A record exist at all?** A DDNS setup that publishes only AAAA is unreachable
  from any IPv4-only client. Check `dig +short A <name> @1.1.1.1` explicitly - an empty A
  alongside a working AAAA is invisible until someone tries from IPv4.
- **Which host does the record point to?** Resolve it and compare against the addresses
  actually held by your servers (`ip -6 addr show`). A record aimed at the wrong interface
  or a stale host produces exactly the same "resolves on some networks" symptom.

## When the record is right but the LAN still can't see it

Two different faults produce the same user-visible symptom, and they live on opposite ends
of the chain:

- **The resolver filters the answer** (this skill) - public DNS has the record, the
  router suppresses it.
- **The record itself was never published correctly** - the updater job that maintains
  it is failing, so the public record is stale or points at the wrong host.

Distinguish them with one command before touching the router: read the record at a public
resolver and compare it against the address the server actually holds.

```sh
dig +short AAAA <name> @1.1.1.1
ip -6 addr show <iface> | grep -o '<expected-ipv6>'
```

If the two agree, the record is fine and the fault is in the LAN resolver - stay here. If
they disagree, the updater job is the problem; see `host-scheduled-job-triage`.

## Reference

- `references/fritzbox.md` - FRITZ!Box-specific menu paths, exception syntax, verification.
- `host-scheduled-job-triage` - when the DDNS updater job itself is the broken link.
