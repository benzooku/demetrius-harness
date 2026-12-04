# Setting the harness up on a new machine

This repo carries everything that makes the profile behave like it does on the
ThinkPad: identity, skills, plugins, cron definitions, durable facts, and the two
Hermes core patches that make MiniMax reasoning effort actually bind. Nothing here
is a secret.

## 1. Install Hermes

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
hermes doctor
```

The distribution needs Hermes 0.23.0 or newer.

## 2. Install the profile

From a local clone:

```bash
git clone <this repo> ~/repos/hermes-distribution
hermes profile install ~/repos/hermes-distribution --name hermes2
```

From a git remote, once the repo is pushed:

```bash
hermes profile install git@github.com:<you>/hermes-distribution.git --name hermes2
```

The installer writes `SOUL.md`, `config.yaml`, `skills/`, `plugins/`, `cron/jobs.json`,
`KEY-FACTS.md` and `memory-seed/` into `~/.hermes/profiles/hermes2/`, and drops a
`.env.EXAMPLE` listing the variables the manifest declares.

## 3. Credentials

Put the keys in the profile's `.env`, never in `config.yaml`:

```bash
$EDITOR ~/.hermes/profiles/hermes2/.env
```

| Variable | Needed for |
|---|---|
| `MINIMAX_API_KEY` | Everything. Main session on `https://api.minimax.io/v1`, subagents on `https://api.minimax.io/anthropic`. |
| `SUDO_PW` | Optional. The NixOS deploy skills pipe it into `sudo -S`. |

Web search and extract need no key: both run on keyless Keenable
(`web.search_backend` and `web.extract_backend` in `config.yaml`).

## 4. Memory

`memories/` is per-user state and a distribution never overwrites it, so the seed
lands as files. Copy them in:

```bash
cp ~/.hermes/profiles/hermes2/memory-seed/MEMORY.md \
   ~/.hermes/profiles/hermes2/memory-seed/USER.md \
   ~/.hermes/profiles/hermes2/memories/
```

`KEY-FACTS.md` needs no step. The `grounded-recall` plugin reads it from
`$HERMES_HOME/KEY-FACTS.md` and injects it once per session.

Honcho is the memory provider (`memory.provider: honcho` in `config.yaml`) and it
reads its settings from `$HERMES_HOME/honcho.json`, falling back to the default
profile's `~/.hermes/honcho.json`. It is not in `distribution_owned`, so copy the
template:

```bash
cp ~/repos/hermes-distribution/extras/honcho.json ~/.hermes/honcho.json
```

The template points at `http://localhost:8000` with no credentials, which is what a
self-hosted Honcho expects (see the `honcho-self-host-install` skill). Point
`baseUrl` at your own instance, or switch `memory.provider` off Honcho if you do not
run one. The `hermes2` host block in the template is the one the profile uses; the
`hermes_lena` and `hermes_socio` blocks from the source machine were left out.

## 5. The core patches

Two local commits to the Hermes source make `agent.reasoning_effort` and
`delegation.reasoning_effort` reach MiniMax. Without them the setting is a silent
no-op: M3.1 and M4 fall back to the legacy `thinking.budget_tokens` shape, which
MiniMax ignores, and every turn runs at the server default.

```bash
bash ~/repos/hermes-distribution/scripts/apply-agent-patches.sh
```

The script probes the gate in the checkout, applies
`patches/hermes-agent/combined-delta.patch` with `git apply --3way` if the patch is
missing, and probes again. Read `patches/hermes-agent/README.md` for the base and
tip SHAs.

`hermes update` rewrites the tree and drops these commits every time. Re-run the
script after each update. It never updates, commits or switches branches itself.

## 6. Cron

The 26 jobs arrive paused, deliberately. Review before resuming:

```bash
hermes -p hermes2 cron list
```

The two that matter on a second machine are the daily news briefing and the trading
heartbeat. Both write to Discord channels and the heartbeat touches a live paper
account, so resume nothing you have not read.

## 7. Check it

```bash
hermes -p hermes2 doctor
hermes -p hermes2 chat -q "which model are you and what effort are you running?"
```

The second one should answer `MiniMax-M3.1-Flash`. If effort has no effect, the core
patch is not live: run the apply script again and read its probe output.

## Updating the repo from the live profile

The profile is the source of truth; this repo is the copy you ship. Refresh it on
the machine that runs the profile:

```bash
bash scripts/sync-from-profile.sh ~/.hermes/profiles/hermes2
git status --short
git add -A && git commit
```

The script copies `SOUL.md`, `config.yaml`, `KEY-FACTS.md`, `memories/` into
`memory-seed/`, and rsyncs `skills/` and `plugins/` with profile bookkeeping
(curator state, hub cache, usage counters, locks, bytecode) excluded. It also
replaces the host sudo password with `$SUDO_PW` and fails if a plaintext one is
left anywhere in the tree.

`cron/jobs.json` is not synced. The repo copy is newer than the live one: the live
news-briefing job still asks for a browser toolset this profile disables. Copy it by
hand if the live profile is what you want to ship.

## What is not here

- **Credentials.** `.env`, `auth.json`, API keys. The manifest declares the
  variable names; the values stay on the host.
- **Session history.** `state.db` and `sessions/` are runtime state.
- **The host sudo password.** It lives in `.env` as `SUDO_PW`.
- **The full Hermes checkout.** Only the two commits' worth of delta, as patches.
