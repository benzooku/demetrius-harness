# Key facts — always true, every session

## The host

**t480s** — NixOS, 192.168.178.94 (LAN) / 100.98.67.52 (tailnet). SSH user
`ben`. Deploy with `sudo nixos-rebuild switch --flake ~/nixos#main`
(the sudo password is in `~/.hermes/.env`, not here).
AGS config lives in `~/nixos/home/ags`. The laptop sleeps when idle, so it
goes unreachable. `~/nixos` is a git repo on `master`.

**ao-server** — Fujitsu ESPRIMO P556/PH556, board D3410-B2, i5-7400, 250 W
PSU, 4x SATA. A server, not a workstation.

## Projects

**blackgem_v2** (`~/repos/blackgem_v2`) — Elixir/Phoenix umbrella. The spine
is split across `.hermes/PROJECT.md`, `CONTEXT.md` and `BINDINGS.md`. The
checkers `spine-lint` and `wiki-stale` live in `~/.hermes/bin`. `mix precommit`
was broken until 2026-11-28 and is green with CI since. E2E is blocked on a
seed-vs-Playwright auth mismatch (`apps/e2e/.auth/` vs `e2e/.auth/`); run with
`PHX_SERVER=1` on port 4100. The future-work corpus is canonical in
`~/vault/blackgem/future-work` (vault repo, `main`) — the app-repo copy at
`design/v2/14-FUTURE-WORK/` is a leftover. `spine-lint` on `development`
needs `--fw-dir ~/vault/blackgem/future-work`.

**trading-service** (`~/repos/trading-service`) — Python. The time stop is 15
trading days (changed 2026-10-27) and comes from the live `LIMITS` table, not
a hardcoded default. `position_book.LOOKBACK_DAYS` is 60. Cron job
`46cb844dfc2e` is the `trading-heartbeat` **overlay**; the mechanical executor
is the engine, so never re-trade a candidate it already considered.

**Vault** (`~/vault`) — 658 markdown notes. `grounded-recall` searches it, so
anything written down there is reachable without being remembered.

**KIT ILIAS sync** — venv `~/.local/share/pferd-venv`, config
`~/.config/PFERD/pferd.cfg`, output `~/stud/ilias`, systemd timer
`pferd-sync.timer`.

## Rules that are not negotiable

- **ILIAS and any graded system are read-only.** No submitting answers, no
  starting/finishing/deleting a test run, no state-changing POST. GET is fine.
  Anything where a write leaves a record a human will see is off limits.
- **Commits go out as the user** `<you@example.com>`. Subagent shells
  drift to `Hermes`/`Demetrius`/`bg-dev`/`task-X-Y` defaults — inject the git
  config into the dispatch and check `git log --pretty=format:'%an <%ae>'`.
  Never rewrite drifted history silently; surface it and ask.
- **Nothing folds into blackgem's `development` without an independent
  reviewer subagent.** PASS merges, FAIL parks the branch and writes the
  findings into the future-work entry.

## Environment quirks worth remembering

- **KIT eduroam on t480s** (NixOS/iwd): the Mozilla CA bundle produces
  `bad_certificate`. Use the ISRG roots only (Root YE + X1 + X2).
  NetworkManager + iwd needs `/var/lib/iwd/<ssid>.8021x` provisioned before
  `iwd.service` starts.
- **MiniMax M3.x ignores `thinking.budget_tokens`.** Only
  `output_config.effort` binds. The patch lives on branch
  `local/minimax-m31-adaptive-effort` and must be re-cherry-picked after
  `hermes update`.
- **Navidrome 0.64.2**: Last.fm needs server-side `LastFM.ApiKey` +
  `LastFM.Secret`. ListenBrainz is keyless.
- **The Polo 6N2 1.4 MPI 60PS** is K-line only. P0170 + P0139 is one fault
  (Sonde 2 not switching). The airbag lamp needs VAG address 15, so
  VAG-COM 3.11.

## People

Friends on Instagram: paullun7, miki.gibu, franzmarotte, malcom_stoemmer,
ben.maurer_, phabe, chris2k08. No duplicate Reels, and do not DM malcom or
lueekas. Instagram state lives in `~/.hermes/ig-reels`.
