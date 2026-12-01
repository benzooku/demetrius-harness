# Phantom "unhealthy" healthchecks

A container can report `unhealthy` for weeks while the service is doing its job
perfectly. The healthcheck is the broken thing, not the app. Two patterns cover
almost every case.

## Diagnose first, never assume

```bash
docker inspect NAME --format '{{json .State.Health}}'
```

Read two fields:

- `FailingStreak` — how long it has been lying (a huge number means "cosmetic",
  not "just crashed a minute ago").
- `Log[].Output` — the actual stderr of the failing probe. It usually names the
  problem outright (`/bin/sh: 1: ping: not found`).

Also cross-check that the app is actually serving:

```bash
docker logs --tail 40 NAME
curl -s -m 5 http://127.0.0.1:PORT/health
```

If the logs show successful requests and the endpoint answers, the service is
fine and the probe is the bug.

## Pattern A: the probe tool isn't in the image

Compose healthchecks copied around the internet use `ping -c 1 www.google.com`.
That needs the `ping` binary AND outbound DNS/ICMP. Slim images (flaresolverr,
most `distroless`-style bases, many `ghcr.io` builds) ship neither. Every probe
exits 1 with `ping: not found`, so the container is permanently "unhealthy"
while working fine.

Fix: probe the service's own HTTP endpoint with a tool the image actually has.

```bash
docker exec NAME sh -c 'command -v curl; command -v wget; command -v python3'
```

Then, in compose:

```yaml
healthcheck:
  test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8191/health"]
  interval: 60s
  retries: 3
  start_period: 20s
  timeout: 10s
```

## Pattern B: the app binds the container IP, not loopback

Some images (homarr) listen on the container's eth0 address only. The stock
healthcheck hits `http://localhost:PORT` and gets `Connection refused`, even
though the port is published and reachable from the host.

Check what the process actually bound:

```bash
docker exec NAME sh -c 'cat /proc/net/tcp | awk "{print \$2}" | sort -u'
```

Then probe the container IP or the container hostname:

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget --no-verbose --tries=1 --spider http://$(hostname):7575 || exit 1"]
```

Note: `$(hostname)` needs `CMD-SHELL`; plain `CMD` passes the string literally.

Verify before committing to the fix:

```bash
docker exec NAME sh -c 'wget --no-verbose --tries=1 --spider http://$(hostname):PORT'
```

## Applying the fix

Healthcheck changes require container recreation, not restart:

```bash
cd ~/docker/jelly && docker compose up -d --force-recreate NAME
```

`docker compose up -d` in a foreground shell can trip Hermes' "long-lived
server" guard. Run it with `background=true` and `notify=true`, then poll
`docker ps --filter name=NAME` for `(healthy)` separately.

Then verify the health state actually flipped:

```bash
docker inspect NAME --format '{{json .State.Health.Status}}'
```

## The recurring template problem

The same broken `ping -c 1 www.google.com` healthcheck is often copy-pasted
across many services in one compose file. Those other services may be healthy
only because their images happen to ship `ping`. Sweep the file and convert
them all to in-image HTTP probes, otherwise the bug returns on the next base
image swap.

```bash
grep -n 'ping -c 1' compose.yaml
```
