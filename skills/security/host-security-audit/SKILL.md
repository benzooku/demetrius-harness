---
name: host-security-audit
description: Audit a running Linux host or server for security posture.
---

# Host security audit

When the user asks "check out my server", "audit this box", "how's the security on this VPS", or "what's wrong with my homelab", run a live verification of the host's security state and report P0–P3 prioritized findings. Use when reviewing a real running host's security — not for design-time threat modeling, not for web app pen tests, not for code review.

## Why this skill exists

OPSEC checkboxes are nice, but verifying actual state on a running host is different work. You can't tell whether `/etc/ufw/user.rules` is empty by reading docs — you have to look. This skill is the verification loop: read state, not assumptions.

## The audit loop (11 stages)

Run in order. Skip stages that don't apply (e.g. skip Docker stage on a non-container host).

### 1. Recon

```bash
uname -a
cat /etc/os-release | head -20
uptime
id
whoami
awk -F: '$7 ~ /(bash|zsh|fish|sh)$/ {print $1}' /etc/passwd   # users with login shells
hostname -I; ip -br addr | grep -v 'lo '                        # network
ip route | head                                                 # default gw
cat /etc/resolv.conf | grep -v '^#'                             # DNS
```

### 2. Listening ports → process mapping

```bash
ss -tulnp
```

For each TCP listener that doesn't resolve to a host PID, suspect a container. Cross-reference with `docker ps` to enumerate container-owned ports.

### 3. Service auth-wall probing

Hit each HTTP-exposed port with curl. Categorize response:

- `200` → service reachable without auth (investigate further)
- `302/307` → login redirect (good)
- `400` → bad request, often needs auth but no login form (e.g. Portainer) (good)
- `401/403` → explicit auth wall (good)
- `000` → connection refused (not listening here)

```bash
for url in http://127.0.0.1:3000 http://127.0.0.1:5055; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "$url")
  echo "$code  $url"
done
```

### 4. SSH hardening

```bash
grep -E '^[[:space:]]*(PasswordAuthentication|PermitRootLogin|PermitEmptyPasswords|PubkeyAuthentication|AllowUsers|MaxAuthTries|ClientAliveInterval)' /etc/ssh/sshd_config | grep -v '^#'
ls /etc/ssh/sshd_config.d/    # overrides here
stat -c '%a %U %G %n' ~/.ssh/id_*
```

Pitfall: `sshd -T` silently exits with `no hostkeys available` when `/etc/ssh/ssh_host_*` are missing — don't mistake that for a config parse failure. Use file inspection directly.

### 5. Firewall state

```bash
which nft iptables ufw firewall-cmd
cat /etc/ufw/ufw.conf 2>/dev/null                              # ENABLED=yes doesn't mean rules exist
cat /etc/ufw/user.rules /etc/ufw/user6.rules 2>/dev/null      # empty = wide open
systemctl status nftables.service ufw.service --no-pager
```

If `iptables -S` returns "Permission denied" (no passwordless sudo), check the rule FILES rather than the live kernel state — empty files = no rules, regardless of what the service unit reports.

### 6. Disk encryption

```bash
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINT
cat /etc/crypttab
```

LUKS = layer between disk and filesystem (FSTYPE `crypto_LUKS`). LVM-on-LUKS = encrypted LVM. Plain LVM = not encrypted.

### 7. Patch automation

```bash
# Debian/Ubuntu
dpkg -l | grep -E 'unattended-upgrades|needrestart'
ls /etc/apt/apt.conf.d/ | sort                                # look for 20auto-upgrades

# RHEL/Fedora
rpm -qa | grep -i dnf-automatic
cat /etc/dnf/automatic.conf 2>/dev/null
```

No `20auto-upgrades` and no `dnf-automatic` = no unattended security patches.

### 8. Container audit (if Docker present)

```bash
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}\t{{.Status}}'
docker network ls
for c in $(docker ps -q); do
  name=$(docker inspect -f '{{.Name}}' $c)
  host=$(docker inspect -f '{{.HostConfig.NetworkMode}}' $c)
  priv=$(docker inspect -f '{{.HostConfig.Privileged}}' $c)
  caps=$(docker inspect -f '{{.HostConfig.CapAdd}}' $c 2>/dev/null)
  echo "$name net=$host priv=$priv caps=$caps"
done
docker ps --format '{{.Names}} {{json .Mounts}}' | grep '/var/run/docker.sock'   # SOCKET MOUNTS
```

Watch for:
- `/var/run/docker.sock` mounted into a container = full host compromise if container is breached
- `--privileged` = almost always wrong
- `network_mode: host` = shares host's network namespace
- World-readable bind mounts

### 9. Public IP reachability

```bash
pubip=$(curl -s --max-time 5 https://api.ipify.org)
for p in 22 80 443 3000 4000 5055 7681 7878 8880 9443 8096 8989; do
  timeout 4 bash -c "echo > /dev/tcp/$pubip/$p" 2>/dev/null \
    && echo "  port $p OPEN from internet" \
    || echo "  port $p closed/filtered"
done
```

If a port is open from the internet that you thought was LAN-only → urgent.

### 10. Secret file permissions

```bash
find ~ -maxdepth 4 -type f \( -name '.env' -o -name '*.env' -o -name '.envrc' \) -exec stat -c '%a %U %G %n' {} \;
find ~ -maxdepth 4 \( -name '.env' -o -name '*.env' \) -perm -o+r
find ~ -maxdepth 4 -type f -perm -o+w
```

Real `.env` files should be `600` (or `640` for shared service accounts). `644` = anyone with shell read access can grab API tokens. `*.example` and `*.template` are fine at any mode.

### 11. Image freshness

```bash
docker images --format 'table {{.Repository}}\t{{.Tag}}\t{{.CreatedAt}}\t{{.Size}}'
```

User-facing services (nextcloud, portainer, jellyfin, wireguard, anything on a published port) need attention first. LinuxServer images update frequently with patches.

## Reporting findings

Use a **P0/P1/P2/P3 priority scheme** so the user can act:

- **P0** = exploitable today with no special access. Fix NOW.
- **P1** = exploitable from LAN or requires minor precondition. Fix this week.
- **P2** = weakens the floor; matters if P0 fails. Fix this month.
- **P3** = housekeeping / best-practice gap. Fix when convenient.

For each finding, give:
1. **What it is** (one sentence)
2. **Why it matters** (one sentence)
3. **How to fix** (specific commands)

End with a "three-line fix list" — the most leveraged changes, ordered.

## Pitfalls

- **No passwordless sudo** = you literally cannot read iptables state. Fall back to file inspection (`/etc/ufw/*.rules`, `sysctl` files).
- **`journalctl -u ssh` shows "Hint: not seeing messages from other users"** = your user isn't in `adm` or `systemd-journal`. You're blind to auth logs without escalation. Surface this in the report so the user knows to escalate and check.
- **Process→socket mapping fails for containerized services**. `ss` won't show the PID; trust `docker ps` and probe with curl instead.
- **`ttyd -W`** = writable AND no auth. `-W` is often misremembered as just "writable". Add `--credential` or put behind an auth proxy. A ttyd container with `/home` bind-mounted RW is essentially an unauthenticated root-of-your-data shell on the LAN.
- **`ufw.service` "active (exited)"** doesn't mean rules are loaded. The service runs the rules script and exits. Verify by reading `/etc/ufw/user.rules`, not the service status.
- **`/etc/ssh/sshd_config` showing only 3–5 lines** = stock Debian defaults. Missing values inherit Debian's compiled defaults (e.g. `PasswordAuthentication yes`). Don't assume "missing line" means "off".
- **Don't trust service names from `ps`** for security purposes — containers can claim any process name. Always check the cmdline + bind mounts.
- **LUKS detection from `lsblk`**: `FSTYPE=crypto_LUKS` at the partition level (between disk and LVM/FS) = encrypted. LVM directly on a partition without that LUKS layer = not encrypted.
- **Group-readable `.env` files (`664`)** matter even in single-user homelabs: anything running under a different UID (cron jobs, daemons in containers, service accounts) can read them. Default to `600` unless you've thought about the group.

## What this skill is NOT

- Not a threat-modeling exercise. For design-time work, see `security-threat-model`.
- Not a web-app pentest. For that, see `security/web-pentest`.
- Not a code-review pass. For that, see `code-review-verdict`.
- Not a single-tool sweep (e.g. just Lynis). This is a structured walkthrough covering the failure modes that actually matter.

## Templates

- `templates/sshd-hardening.conf` — drop-in SSH server hardening overlay
- `templates/ufw-default-deny.sh` — copy-paste starter for default-deny firewall rules