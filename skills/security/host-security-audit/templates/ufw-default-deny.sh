#!/usr/bin/env bash
# ufw default-deny starter for a homelab server.
#
# Run as root (or via sudo). It WILL cut you off if you don't have an
# out-of-band access path (Tailscale SSH, IPMI, console). Test from the
# LAN first.
#
#   sudo cp ufw-default-deny.sh /tmp/
#   sudo bash /tmp/ufw-default-deny.sh
#
# Adjust the LAN subnet and the service ports below before running.

set -euo pipefail

# ---- configuration --------------------------------------------------------

# Your LAN subnet. Adjust if your router is on a different range.
LAN_SUBNET="${LAN_SUBNET:-192.168.178.0/24}"

# Tailscale CGNAT range. If you don't use Tailscale, delete this block.
TS_SUBNET="${TS_SUBNET:-100.64.0.0/10}"

# Public services that should be reachable from anywhere on the LAN.
# Add what you actually need; drop what you don't.
LAN_PORTS_TCP=( 22 )             # SSH from LAN
LAN_PORTS_TCP+=( 9119 )          # Hermes dashboard (if exposed)
# LAN_PORTS_TCP+=( 3000 )        # Homepage dashboard
# LAN_PORTS_TCP+=( 8096 )        # Jellyfin
# LAN_PORTS_TCP+=( 9443 )        # Portainer

# What you trust over Tailscale (almost everything if you admin via Tailscale).
TS_PORTS_TCP=( 22 9119 3000 4000 5055 7575 7681 7878 8096 8686 8880 8989 9443 9696 5800 6789 6881 8080 8181 8191 8920 8989 9443 51820 )

# ---- apply ----------------------------------------------------------------

ufw --force reset
ufw default deny incoming
ufw default allow outgoing

# SSH from LAN.
for p in "${LAN_PORTS_TCP[@]}"; do
  ufw allow from "$LAN_SUBNET" to any port "$p" proto tcp
done

# Tailscale admin plane.
for p in "${TS_PORTS_TCP[@]}"; do
  ufw allow from "$TS_SUBNET" to any port "$p" proto tcp
done

# IPv6: same default-deny. ufw handles this automatically when you toggle
# `default deny incoming` on both stacks.

ufw --force enable
ufw status verbose

cat <<'NEXT'

Next steps:
  - Verify you can still SSH in from the LAN before closing this session.
  - Confirm fail2ban / unattended-upgrades are installed (separate).
  - Re-run ufw status verbose after any service change.

NEXT