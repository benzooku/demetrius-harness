---
name: nixos-nm-iwd-8021x
description: Use when NixOS NM+iwd cannot join 802.1x WiFi.
version: 1.0.0
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [nixos, networkmanager, iwd, wifi, 8021x, eduroam, campus]
    related_skills: [hermes-agent]
---

# NetworkManager + iwd on NixOS for WPA2-Enterprise (802.1x)

## When to Use

Any of these on a NixOS box using `networking.networkmanager.wifi.backend = "iwd"`:
- eduroam or a campus WiFi will not connect at all
- NM says `802.1x connections must have IWD provisioning files`
- NM says `Secrets were required, but not provided`
- the connection works, but is gone after a reboot or a disconnect
- iwd logs `bad_certificate` or `eapFail` for a network that worked elsewhere

Do NOT reach for this if the network is plain WPA2-PSK (home WLAN) - that path
has none of the iwd provisioning requirements and the cause is elsewhere.

Three separate failure modes that all present as "eduroam won't connect". Fix them
in this order - each masks the next.

## 1. "802.1x connections must have IWD provisioning files"

This is NetworkManager's error (src/core/devices/wifi/nm-device-iwd.c), NOT a
missing-iwd message. iwd IS installed and running. It means: **iwd does not know
this SSID yet**.

With `networking.networkmanager.wifi.backend = "iwd"`, NM refuses to activate any
802.1x connection unless iwd has a Known Network - a provisioning file at:

    /var/lib/iwd/<ssid>.8021x

NM mirrors the keyfile profile into that file, but ONLY when it processes a
connection-added/changed event AND already knows iwd's state dir (learned from
iwd over D-Bus). If NM starts before iwd, the mirror is silently skipped and
never retried.

**Fix - write the provisioning file declaratively**, before iwd starts:

```nix
systemd.services.iwd-eduroam-provisioning = {
  wantedBy = [ "multi-user.target" ];
  before = [ "iwd.service" "NetworkManager.service" ];
  after = [ "local-fs.target" ];
  serviceConfig = { Type = "oneshot"; RemainAfterExit = true; UMask = "0077"; };
  script = ''
    install -d -m 0755 /var/lib/iwd
    . /etc/secrets/network-manager.env   # EDUROAM_PASSWORD=...
    umask 077
    cat > /var/lib/iwd/eduroam.8021x <<EOF
    [Settings]
    AutoConnect=true

    [Security]
    EAP-Method=TTLS
    EAP-Identity=anonymous@kit.edu
    EAP-TTLS-CACert=/etc/iwd/kit-eduroam-ca.pem
    EAP-TTLS-ServerDomainMask=radius-wlan.scc.kit.edu
    EAP-TTLS-Phase2-Method=Tunneled-PAP
    EAP-TTLS-Phase2-Identity=<user>@kit.edu
    EAP-TTLS-Phase2-Password=${EDUROAM_PASSWORD}
    EOF
    chmod 0600 /var/lib/iwd/eduroam.8021x
  '';
};

# nixpkgs sets NO ordering between these two - add it
systemd.services.NetworkManager = {
  after = [ "iwd.service" ];
  requires = [ "iwd.service" ];
};
```

Key names are confirmed against NM's generator
(src/core/devices/wifi/nm-wifi-utils.c): `EAP-Method`, `EAP-Identity`,
`EAP-TTLS-CACert`, `EAP-TTLS-ServerDomainMask`, `EAP-TTLS-Phase2-Method`,
`EAP-TTLS-Phase2-Identity`, `EAP-TTLS-Phase2-Password`.
- Phase-1 identity = `anonymous-identity` (falls back to `identity` if unset).
- Phase-2 identity/password = the real `identity` / `password`.

## 2. iwd cannot use a large CA bundle

iwd 3.12 fails EAP-TTLS with the full 121-cert Mozilla bundle: the TLS tunnel
aborts with `bad_certificate`, and NM then misreports it as
`Secrets were required, but not provided`.

Point iwd at a SMALL file with only the roots that actually sign the RADIUS
server. Verified: 3-root ISRG file -> `eapSuccess`; the same 116-cert bundle
with the needed root moved to the FRONT -> still `bad_certificate`. Order in the
file does not help - it is the file, not the order.

For KIT: ISRG Root YE + X1 + X2. Root YE is NOT in the NixOS bundle - fetch
`https://letsencrypt.org/certs/gen-y/root-ye.pem` (the `isrgrootye.pem` path
404s). Verify with:
`openssl crl2pkcs7 -nocrl -certfile <file> | openssl pkcs7 -print_certs -noout`

## 3. Declarative NM profile - correct option path

It is `networking.networkmanager.ensureProfiles.profiles.<name>`, NOT
`networking.networkmanager.profiles`. Secrets go in via
`networking.networkmanager.ensureProfiles.environmentFiles` + envsubst, so the
password never enters the Nix store.

```nix
networking.networkmanager.ensureProfiles.profiles.eduroam = {
  connection = { id = "eduroam"; type = "wifi"; autoconnect = true; };
  wifi = { mode = "infrastructure"; ssid = "eduroam"; };
  wifi-security."key-mgmt" = "wpa-eap";
  "802-1x" = {
    eap = [ "ttls" ];
    "anonymous-identity" = "anonymous@kit.edu";
    identity = "<user>@kit.edu";
    "phase2-auth" = "pap";
    "domain-match" = "radius-wlan.scc.kit.edu";
    "ca-cert" = "/etc/iwd/kit-eduroam-ca.pem";
    password = "$EDUROAM_PASSWORD";
  };
  ipv4.method = "auto";
};
networking.networkmanager.ensureProfiles.environmentFiles = [ "/etc/secrets/network-manager.env" ];
```

## Gotchas that cause a black hole

- **`connection.autoconnect-retries 0` means "retry forever".** With a higher
  priority than the fallback SSID, NM hammers the failing network and never
  falls back - the machine ends up with NO network at all and looks dead on
  Tailscale. Use the default (4), and give the fallback network the higher
  priority.
- **`nmcli device disconnect` marks the device unavailable for autoconnect**
  (it is an alias for `nmcli device down`). Nothing reconnects afterwards
  without manual intervention. Use `nmcli connection down <name>` instead.
- **`nmcli connection up` wants the connection ID, not the SSID.** They are
  often different. Look the ID up via
  `nmcli -t -f NAME,802-11-wireless.ssid connection show`.
- **802.1x cannot be joined with a bare PSK password.** A UI that offers a
  password prompt for an enterprise network is a dead end - it needs a
  configured profile.
- **NM only mirrors the profile on a *changed* event.** Setting a property to
  the value it already has is a NO-OP, so no mirror happens. To force a
  re-mirror, move the value away and back:
  `nmcli con modify <c> 802-1x.ca-cert /tmp/x.invalid` then back to the real path.
- **Read the password with `nmcli -g 802-1x.password con show <c>`,** not from
  the raw keyfile text - the keyfile stores secrets encoded.
- **Nested quoting through ssh + sudo silently eats newlines.** Build the file
  in one shell level (`cat > /tmp/f <<EOF ... EOF`), then `sudo install -m 0600
  /tmp/f /dest`. Do NOT do `sudo sh -c "printf ... > file"` - the `\n` gets
  consumed and the file ends up with no trailing newline, so `source` reads
  the value wrong. Same for `printf %s\n` - use `printf 'X=%s\n' "$V"`.
- **`/var/lib/iwd` survives service restarts.** systemd's `StateDirectory=`
  is persistent (only `RuntimeDirectory=` is removed on stop), so a written
  provisioning file is not lost when iwd restarts. The problem is that NM
  never *writes* it, not that something deletes it.

## Verifying

```sh
nmcli con down eduroam && nmcli con up eduroam   # must survive down/up
nmcli -t -f NAME,STATE con show --active
journalctl -u iwd | grep -iE 'eapSuccess|eapFail|bad_certificate'  # want eapSuccess
```

Test the disconnect/reconnect cycle explicitly - that is the case that breaks.

## Reference
- NM iwd plugin: `src/core/devices/wifi/nm-device-iwd.c` (error at ~line 825)
- NM iwd manager: `src/core/devices/wifi/nm-iwd-manager.c` (mirroring, ~line 732+)
- iwd config generator: `src/core/devices/wifi/nm-wifi-utils.c`

## Deploying a fix to a remote host that is OFFLINE

When the target is asleep/unreachable, the fix has to be staged so it lands
on its own. Two rules learned the hard way:

1. **Never stage long-lived artifacts in `~/.hermes/cache/scratch/`.** It is
   pruned after ~24h idle. A cron job pointing at a pruned script fails
   *silently* (empty output, exit 0) and looks like it is working. Put
   artifacts in a durable dir (e.g. `~/.hermes/eduroam-fix/`) and have the
   cron entry point be a thin wrapper in `~/.hermes/scripts/` - the scheduler
   only accepts scripts from there and rejects absolute paths.
2. **Give the cron job a large `repeat` count.** `repeat: 120` at every 5m is
   only 10 hours; the job then stops silently. 720 runs = 60h.

Useful shape:
- `~/.hermes/eduroam-fix/` - deploy.sh, tt.sh, watcher.sh, backstop.sh,
  kit-eduroam-ca.pem, networking-eduroam.nix, wire-flake.py, logs
- `~/.hermes/scripts/<name>.sh` - one-line `exec` wrapper for the scheduler
- a sentinel file written on success so the cron stops doing work

Verify the cron actually fires by querying the executions table rather than
assuming:
```
sqlite3 ~/.hermes/cron/executions.db \
  "SELECT started_at,status,error,delivery_outcome FROM executions WHERE job_id='<id>' ORDER BY rowid DESC LIMIT 5"
```
`delivery_outcome='suppressed'` with empty output is the correct healthy
state while the target is still down.

Also: background shell processes get SIGTERMed when the agent session ends.
The cron job is the durable mechanism; the background watcher is only a
faster path.
