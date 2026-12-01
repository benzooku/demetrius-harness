---
name: gluetun-stale-server-list
description: Fix gluetun silent-tunnel loop from stale server list.
---

# gluetun stale server list (silent tunnel) fix

When `qmcgaw/gluetun` is stuck in a 6-second restart loop with logs like:
```
INFO [wireguard] setup is complete. Note wireguard is a silent protocol and it may or may not work...
INFO [MTU discovery] reverting VPN interface tun0 MTU to 1320 (due to: PMTUD failed with both ICMP and TCP)
WARN [vpn] restarting VPN ... i/o timeout
```

...the typical cause is **the bundled `mullvad.json` (or other provider JSON) is out of date**:
the IPs and public keys in the JSON no longer match the live server fleet. The kernel happily
applies the WireGuard config ("setup is complete"), but the actual handshake init goes to an IP
that no longer hosts the configured public key, so no response ever comes back. The "handshake"
log message is misleading.

## Diagnosis (quick triage)

Run these from the host to confirm:
```bash
docker exec gluetun sh -c 'cat /sys/class/net/tun0/statistics/{rx,tx}_packets'
# expect: rx stays at 0, tx slowly grows → tunnel is one-way, confirms stale list

# Compare current vs stale IPs:
curl -s 'https://api.mullvad.net/www/relays/wireguard/?country=ch' | \
  python3 -c "import json,sys; d=json.load(sys.stdin); \
    [print(s['hostname'], s['ipv4_addr_in'], s['pubkey'][:20]) \
     for s in d if 'zurich' in s['city_name'].lower()][:6]"

# Cross-check with bundled (NOTE the field names differ per side):
#   live API  -> s['pubkey']          (flat)
#   local file -> s['wg']['pubkey']   (nested under 'wg')
python3 -c "import json; \
  d=json.load(open('~/docker/jelly/gluetun/servers/mullvad.json')); \
  [print(s['hostname'], s['ips'][0], s['wg']['pubkey'][:20]) \
   for s in d['servers'] if s['country']=='Switzerland' and 'zurich' in s['city'].lower()][:6]"
```

If `ch-zrh-wg-001`'s IP/pubkey differs between the two → confirmed stale.

### Verify against the live API BEFORE rewriting anything

A hostname or IP that "looks wrong" is not evidence. Compare the whole set,
not one entry, and confirm the entries you suspect are genuine relays of the
same provider before declaring the list poisoned:

```bash
# every locally-listed wireguard pubkey, checked against Mullvad's live catalog
python3 - <<'PY'
import json, urllib.request
local = json.load(open('~/docker/jelly/gluetun/servers/mullvad.json'))
live = {r['pubkey']: r for r in json.loads(
    urllib.request.urlopen('https://api.mullvad.net/www/relays/all/').read())}
mine = [s for s in local['servers'] if s.get('vpn') == 'wireguard']
matched = [s for s in mine if s['wg']['pubkey'] in live]
print(f"{len(matched)}/{len(mine)} local wireguard keys found in the live catalog")
for s in mine:
    if s['wg']['pubkey'] not in live:
        print("  NOT IN LIVE CATALOG:", s['hostname'], s.get('isp'))
PY
```

`owned: true` entries (the relays Mullvad provisions with a dedicated
forwarded port for your account) are legitimate and must survive the
rewrite. Mullvad also hosts relays through partner networks, so an entry
carrying a partner ISP id is still a Mullvad relay - check the live
catalog's `provider` field before calling it foreign.

## Fix

1. **Snapshot** the stale JSON (backup is the easiest rollback):
   ```bash
   cp gluetun/servers/mullvad.json gluetun/servers/mullvad.json.bak-$(date +%Y%m%d-%H%M)
   ```

2. **Build a fresh JSON** in gluetun's expected schema. **Match the field
   shape of the file you are replacing** - the local list nests the
   wireguard key under `wg.pubkey` while the live API returns it flat as
   `pubkey`. Write the shape gluetun reads, not the shape the API returns:

   ```python
   import json, urllib.request, datetime
   data = json.loads(urllib.request.urlopen(
       'https://api.mullvad.net/www/relays/all/').read())
   servers = [{
       'vpn': 'wireguard', 'country': s['country_name'], 'city': s['city_name'],
       'isp': s.get('provider',''), 'hostname': s['hostname'],
       'wg': {'pubkey': s['pubkey']},
       'ips': [s['ipv4_addr_in'], s['ipv6_addr_in']],
       **({'owned': True} if s.get('owned') else {}),
   } for s in data
        if s.get('active') and s.get('type')=='wireguard'
        and s.get('pubkey') in CURRENT_LOCAL_KEYS]
   out = {'version': 4,
          'timestamp': int(datetime.datetime.now(datetime.UTC).timestamp()),
          'servers': servers, 'preferred': True}
   json.dump(out, open('/tmp/mullvad_new.json','w'), indent=2)
   ```

   Filter against the keys already in your working list unless you intend
   to change which relays are reachable. Dropping an `owned: true` relay
   silently removes the forwarded-port target and breaks port forwarding
   for everything behind the tunnel.

   The `preferred: true` flag tells gluetun to use this local file even
   though the bundled binary has newer data. Per gluetun-wiki:
   `/gluetun/servers/yourprovider.json` with `preferred: true` at the top
   level wins over the built-in list.

3. **Drop into the mounted dir.** The compose bind-mounts `./gluetun:/gluetun`, so:
   ```bash
   # The dir is typically owned by root (gluetun's entrypoint re-chowns).
   # Use a temp alpine container to chown back, then write as the user:
   docker run --rm -v "$PWD/gluetun":/gluetun alpine chown -R "$(id -u):$(id -g)" /gluetun
   cp /tmp/mullvad_new.json gluetun/servers/mullvad.json
   ```

4. **Also add `WIREGUARD_MTU=1320`** to the project's `.env` (or whatever `env_file` the
   compose references). This bypasses PMTUD — necessary because some residential routers
   (notably Fritz!Box) drop ICMP Fragmentation Needed, so MTU discovery silently fails.

5. **Restart and verify:**
   ```bash
   docker compose up -d gluetun
   sleep 25
   docker compose ps gluetun                  # expect "healthy"
   docker logs --tail 30 gluetun | grep -E 'Public IP|You are'
   # Should show: Public IP address is <swiss IP>, You are running on the bleeding edge
   # Plus: am.i.mullvad.net/connected inside container says "connected"
   docker exec gluetun wget -q -O - --timeout=8 https://am.i.mullvad.net/connected
   ```

6. **Bring dependents back up** (containers with `depends_on: gluetun: condition: service_healthy`
   often give up after several cycles):
   ```bash
   docker compose up -d qbittorrent nzbget
   ```

## Pitfalls

- **`docker compose pull gluetun` won't help** if the upstream image hasn't released a new
  digest. The bundled JSON is baked into the binary at build time; updates only ship with
  new image releases (often weeks apart). The local server list is your lever.
- **Don't try `sudo chown`** if the host has no passwordless sudo (this box doesn't, per
  memory). Use the alpine-container chown pattern instead.
- **Gluetun re-chowns the directory to root** on every startup. After a restart the files
  become unwritable to your user. If you need to update again, repeat the alpine-chown step
  first.
- **Don't mistake `wg setconf` success for handshake success.** "wireguard setup is
  complete" only means the kernel accepted the config — not that the peer responded. Always
  check `tun0` rx/tx counters (`/sys/class/net/tun0/statistics/rx_packets`); rx staying at 0
  while tx grows = the dead-tunnel signature.
- **Fritz!Box blocks inbound ICMP Frag Needed**, which is why PMTUD never converges.
  `WIREGUARD_MTU=1320` skips discovery entirely; you don't need to wait for the auto-detect
  to time out.
- **Mullvad rotates keys + IPs.** Even if the same hostname exists today, its IP or pubkey
  may have changed. Re-fetch from `api.mullvad.net` for every fix, don't cache.
- **Do not "repair" a provider list you have not verified against the live
  catalog.** Comparing one suspicious entry is not a diagnosis - compare
  every pubkey in the local file against the live one. A relay list that
  looks like it contains another provider's servers can be entirely
  legitimate (Mullvad hosts relays through partner networks and marks
  account-provisioned ones `owned: true`). Rewriting a healthy list on a
  hunch risks dropping the `owned` relays that carry your forwarded port.
- **The local file and the live API use different field names for the same
  value.** Local: `s['wg']['pubkey']`, `s['ips'][0]`. Live:
  `s['pubkey']`, `s['ipv4_addr_in']`. Comparing the wrong key yields a
  spurious mismatch and can send you rewriting a working list.
- **A provider list for a provider you are not using is dead config, not a
  fault.** Deleting `servers/airvpn.json` while `VPN_SERVICE_PROVIDER` is
  `mullvad` removes noise and changes nothing at runtime. Do not confuse it
  with the active list, and do not switch the provider to "fix" it.