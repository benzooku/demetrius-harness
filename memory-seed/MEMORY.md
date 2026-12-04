**t480s** (NixOS, 192.168.178.94 LAN / 100.98.67.52 tailnet, SSH 'ben', sudo password in $SUDO_PW): deploy `printf '%s\n' "$SUDO_PW" | sudo -S nixos-rebuild switch --flake ~/nixos#main`; AGS ~/nixos/home/ags. Sleeps when idle -> unreachable.
§
**blackgem_v2:** spine = .hermes/{PROJECT,CONTEXT,BINDINGS}.md; gate `mix precommit`; FW corpus canonical = ~/vault/blackgem/future-work. Project values live in ~/.hermes/skills/_projects/blackgem.md.
§
**Trading:** time stop 15 trading days; LOOKBACK_DAYS=60; cron 46cb844dfc2e. `trading-heartbeat` is an OVERLAY - the mechanical executor is the engine, never re-trade its candidates.
§
**Hermes:** profiles 'lena' (girlfriend persona, Discord #lena) and 'hermes2' (clean-slate harness, distribution 'demetrius-harness' at ~/repos/hermes-distribution). Plan+log in ~/repos/agent-harness. Distributions EXCLUDE memories/ - distributable memory = root KEY-FACTS.md via grounded-recall.
§
ao-server: ESPRIMO P556/PH556, D3410-B2, i5-7400, 250W PSU, 4x SATA (server).
§
IG (@vanceinthedark): NO duplicate Reels, never DM lueekas. Per-friend policy in the instagram-reels-agent skill.
§
**Scope (2026-12-02):** blackgem + university are the live projects. Trading service + cron jobs still run on the OLD profile until the user enables them here - test first, never migrate blind.
§
**Vault:** ~/vault, ~659 md notes, 5 domains. grounded-recall roots=~/vault (compact, 2000 chars/turn) injects keyword hits each turn; KEY-FACTS.md at profile root adds 4000 chars once per session.
§
**Models (2026-12-03):** Everything runs `MiniMax-M3.1-Flash` (default + delegation/reviewer). Session on the OpenAI route (/v1, chat_completions), delegation on the anthropic route. Effort medium on both (`agent.reasoning_effort` + `delegation.reasoning_effort`). M3.1 needs effort >= medium, never low. Effort only binds via the minimax adaptive patch (branch local/minimax-m31-adaptive-effort-v3, commit 4a5bca9561) - `hermes update` clobbers it, re-apply the delta.
§
**Web tools:** `web_search`/`web_extract` = keyless Keenable in all profiles. Dead BRAVE_SEARCH_API_KEY (422) removed from every .env; Brave-free is search-only and broke extract.