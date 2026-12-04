**t480s** (NixOS, 192.168.178.94 LAN / 100.98.67.52 tailnet, SSH 'ben', sudo password in $SUDO_PW): deploy `printf '%s\n' "$SUDO_PW" | sudo -S nixos-rebuild switch --flake ~/nixos#main`; AGS ~/nixos/home/ags. Sleeps when idle -> unreachable. `~/nixos` IS a git repo (master).
§
**blackgem_v2:** spine in .hermes/PROJECT.md + CONTEXT.md + BINDINGS.md; checkers spine-lint/wiki-stale in ~/.hermes/bin. FW corpus canonical = ~/vault/blackgem/future-work (vault repo main); app-repo design/v2/14-FUTURE-WORK/ is a leftover to delete; spine-lint on development needs `--fw-dir ~/vault/blackgem/future-work`. E2E blocked: seed apps/e2e/.auth/ vs Playwright e2e/.auth/; PHX_SERVER=1 + :4100. `mix precommit` fixed 2026-11-28 + CI.
§
**Trading:** time stop = 15 trading days (changed 2026-10-27); position_book.LOOKBACK_DAYS=60; cron job 46cb844dfc2e. `trading-heartbeat` is an OVERLAY — the mechanical executor is the engine, do not re-trade its candidates.
§
**Hermes profiles:** 'lena' (girlfriend persona, Honcho workspace 'lena', Discord #lena via gateway.profile_routes) and 'socio'. 'hermes2' = the clean-slate curated harness (dist 'demetrius-harness' at ~/repos/hermes-distribution). Skill: hermes-second-profile-setup.
§
PFERD/KIT ILIAS sync: venv ~/.local/share/pferd-venv, cfg ~/.config/PFERD/pferd.cfg, out ~/stud/ilias, systemd timer pferd-sync.timer.
§
KIT eduroam (t480s/NixOS/iwd): Mozilla CA bundle -> 'bad_certificate', use ISRG roots only. NM+iwd needs /var/lib/iwd/<ssid>.8021x provisioned before iwd.service.
§
MiniMax M3.x IGNORES thinking.budget_tokens; only output_config.effort binds. Patch on branch local/minimax-m31-adaptive-effort; re-cherry-pick after `hermes update`.
§
Navidrome 0.64.2: Last.fm needs server-side LastFM.ApiKey+Secret. ListenBrainz keyless.
§
Friends: paullun7, miki.gibu, franzmarotte, malcom_stoemmer, ben.maurer_, phabe, chris2k08. NO dup Reels, DO NOT DM malcom/lueekas. IG state in ~/.hermes/ig-reels.
§
Polo 6N2 1.4 MPI 60PS (AUA), K-line only. P0170+P0139 = one fault: Sonde 2 not switching. Airbag lamp needs VAG addr 15 -> VAG-COM 3.11.
§
ao-server: Fujitsu ESPRIMO P556/PH556, board D3410-B2, i5-7400, 250W PSU, 4x SATA (not a workstation).
