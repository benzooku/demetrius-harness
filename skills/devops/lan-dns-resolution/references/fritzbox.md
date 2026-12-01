# FRITZ!Box specifics

## Rebind protection exception

**Heimnetz -> Netzwerk -> Netzwerkeinstellungen**, area **DNS-Rebind-Schutz**
(also reachable under the advanced network settings). Enter the full FQDN including
subdomain, one per line:

```
leetjelly.dns.army
mauserver.duckdns.org
```

Save, then apply the settings ("Übernehmen"). The exception is per hostname, so each
public name needs its own line.

## Why it fires

The box drops DNS answers whose address falls inside its own delegated IPv6 prefix
(the /56 or /48 it hands out via DHCPv6-PD). It cannot tell a legitimate published
address of a LAN server from a rebinding attack, so it suppresses both. Public resolvers
(1.1.1.1, 8.8.8.8, 9.9.9.9) answer normally because they have no such rule.

Read the prefix off a client on the LAN:

```sh
ip -6 route | grep -E "::/5[0-9] via"
```

## Known quirk

The exception reliably unblocks the IPv6 (AAAA) answer. Some AVM firmware versions
still fail to return the IPv4 (A) answer for the same hostname even with the exception
listed - if that bites, publish an A record or keep the client-side resolver override.

## Verification

```sh
dig +short AAAA <name> @192.168.178.1     # must now return the address
curl -sS -o /dev/null -w "%{http_code}\n" https://<name>/
```

Reload the page afterwards and confirm the rows are still listed - the list is only
persisted by "Übernehmen", not by "Hinzufügen". On FRITZ!OS 8.25 clicking the
"Hinzufügen" button via its ref-id can silently do nothing; driving the button with
`element.click()` in the page context works, but only if the input value was set
through a real input event first.

## Live case 2026-11-29 (FRITZ!OS 8.25, 7590 AX)

- Router path in this firmware is `#/network/settings/critical/dns-rebind-protection`
  (Heimnetz > Netzwerk > Netzwerkeinstellungen > Erweiterte Netzwerkeinstellungen >
  DNS-Rebind-Schutz). The links are real anchors in the SPA but absent from the
  accessibility tree - collect them by walking shadow roots for `a[href]`.
- The FRITZ!Box JSON API returns `permission denied` for `/api/v0/generic/multi` even
  with a valid browser session. The UI's own XHR calls work, so drive the UI, not the API.
- Login: the web form accepts the admin password directly. The classic `login_sid.lua`
  challenge-response path does not work for this account.
- Confirmed root cause: LAN DNS returned `NOERROR` with an empty ANSWER section for both
  FQDNs, while 1.1.1.1 and 8.8.8.8 answered normally. The published AAAA sits in the
  delegated prefix `2a00:6020:77e8:3e00::/64`, so the rebind filter swallowed it.
  Proof: a probe AAAA in that prefix was filtered, one in `2a00:6020:77e8:3eff::/64`
  was not.
- After the exception, both names resolve via 192.168.178.1 and return HTTP 302 over the LAN.
- The A record is intentionally absent (IPv6-only setup). `update.sh` sends `ip=` empty,
  which DuckDNS reads as "leave IPv4 alone", so a stale A record does not reappear.
  To delete an A record use `clear=true` (clears A *and* AAAA - re-set AAAA immediately
  afterwards in the same command sequence).
- The AVM port-release list showed IPv6 80/443 for the server but no IPv4 release, and the
  WAN IPv4 refused connections from outside. IPv4 is not part of this setup.
- External reachability cannot be proven with check-host.net: its nodes are IPv4-only, so
  `check-http`/`check-tcp` against an AAAA-only name returns "Unknown host" or
  "No such device or address". Use `https://r.jina.ai/<url>` instead - it fetches over
  IPv6 and returns the rendered page.
- The FRITZ!Box's own DynDNS page (`Internet > Freigaben > DynDNS`) is a separate
  provider account. With "DynDns aktiv" off, the box is not a second writer on the
  same zone - worth checking when DDNS records flip between values.

## Reachability is a separate question from resolution

A rebind exception makes the name resolve on the LAN; it does not make the service
reachable from the internet. Check both, and say which one you fixed.

- **From the LAN:** `curl https://<name>/` now works - resolution went through the
  router's own resolver.
- **From outside:** verify over IPv6. The IPv6 port release in the box's Freigaben list
  is what makes it work; the router needs the release for the server's own IPv6, not for
  the WAN address.
- **IPv4 needs its own release.** A name can resolve over IPv4 and still connect nowhere
  if only the IPv6 ports are released.

## Reading state without a login

The web UI exposes the model without credentials:

```sh
curl -sS -m 8 http://192.168.178.1/ | grep -oiE "FRITZ!Box [0-9]+ ?[A-Za-z]*" | head -3
```

The JSON API is password protected (`{"errors":[{"code":3001}]}`), so do not plan on
scripting box changes without the admin password.

## DynDNS records on AVM

The box can push its own IPv6 prefix to a provider (dynv6 and duckdns both accept it).
That updates the *prefix*, not a host address - the host part stays fixed in the
provider's zone. A record that only ever carried the prefix and never the host address
is a common reason an AAAA points at the wrong address.
