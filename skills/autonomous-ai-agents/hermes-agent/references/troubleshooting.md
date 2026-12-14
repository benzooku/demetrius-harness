# Troubleshooting

### Voice not working
1. Check `stt.enabled: true` in config.yaml
2. Verify provider: `python -c "import pm; pm.sync_venv(['stt-whisper'], explicit=True)"` or set API key
3. In gateway: `/restart`. In CLI: exit and relaunch.

### Tool not available
1. `hermes tools` — check if toolset is enabled for your platform
2. Some tools need env vars (check `.env`)
3. `/reset` after enabling tools

### Model/provider issues
1. `hermes doctor` — check config and dependencies
2. `hermes auth` — re-authenticate OAuth providers (or `hermes auth add <provider>`)
3. Check `.env` has the right API key
4. **Copilot 403**: `gh auth login` tokens do NOT work for Copilot API. You must use the Copilot-specific OAuth device code flow via `hermes model` → GitHub Copilot.
5. **A model is missing from the `/model` picker** but the vendor offers it:
   this is a curated-catalog gap, not a config gap. See
   `references/providers-and-models.md` → "A model the API offers but the
   picker does not list" for the three failure shapes and the two traps
   (aliases create no picker rows; the catalog is keyed by provider slug, not
   by base_url).

### Changes not taking effect
- **Tools/skills:** `/reset` starts a new session with updated toolset
- **Config changes:** In gateway: `/restart`. In CLI: exit and relaunch.
- **Code changes:** Restart the CLI or gateway process

### Plugin/hook enabled but only working on SOME surfaces

Plugin discovery is **cached per process**. `discover_and_load()` sweeps once
and short-circuits on later non-forced calls (`if self._discovered and not
force: return`), so **a plugin created or enabled AFTER a long-lived process
booted is invisible to that process** until it is force-rescanned.

Symptom shape: the plugin's own log lines appear for cron or CLI runs but
never for the surface the user is actually on — the desktop app, the
dashboard, a gateway-routed chat.

**Diagnose in this order (cheapest discriminating probe first):**

```bash
# 1. Does the plugin's log line appear under YOUR session id? (Not just any session.)
grep '<plugin-log-marker>' ~/.hermes/logs/agent.log | grep "<your-session-id>"

# 2. Compare the serving process's start time against the plugin's mtime.
#    Process OLDER than plugin => that process never discovered it.
stat -c '%y' ~/.hermes/plugins/<name>/__init__.py
ps -o pid,lstart,args -p <pid-of-the-process-serving-you>
```

**Force the rescan in the process that actually serves you** — a reload aimed
at a different process changes nothing:

| Serving process | How to force a rescan |
|---|---|
| gateway | `reload_gateway_plugins(Path(get_hermes_home()), timeout=40)` over `gateway.sock` |
| dashboard / serve (the web UI + embedded chat) | `POST /api/dashboard/agent-plugins/activate` on the dashboard port with `{"name": "<plugin>", "home": "<hermes_home>"}`; cookie-gated — mint an HMAC-signed `hermes_session_at` cookie from `dashboard.basic_auth.secret` (see `references/dashboard-session-token.md`) |
| cron | none needed — each run is a fresh subprocess |
| CLI | none needed — each run is a fresh process |

`hermes plugins disable <name> && hermes plugins enable <name>` reloads the
**gateway** and reports "takes effect on next session" — it does not force a
rescan in the dashboard/serve process and does not help the desktop app.

**Verify per surface, not once.** A plugin verified on one surface proves
nothing about another. After any rescan, confirm the marker appears for the
surface you care about.

### A plugin LOADS but its hooks never fire

Distinct from the discovery-cache problem above: the plugin registers fine,
its `register()` runs, the hook subscribers exist — and the behaviour still
does not happen in a live agent turn.

Symptom shape: the plugin's unit tests pass, a fresh Python process shows the
plugin enabled with the expected subscriber counts, but the live session's
effect is absent. The `llm_request` middleware path in particular can be
bypassed for some transports, and a long-lived agent process may have built
its request kwargs before the middleware was registered.

**Do not conclude the plugin works from a fresh-process probe.** A probe
proves DISCOVERY, not INVOCATION. The only proof of invocation is the
effect itself in a live turn:

- for a prompt change: assert on the persisted system prompt of a NEW session
  (`system_prompts` table), not on the plugin's own logs;
- for a tool-call block: read the session's transcript back for the block
  marker.

If the effect is absent in the live turn, move the logic into `config.yaml`
and `SOUL.md` — those are read per agent init and survive `hermes update`,
while a plugin is bound to the process that discovered it.

### A fix that works on one surface is not a fix

When a config/plugin/hook change is reported as "still broken", check whether
the verification you did earlier covered the surface the user is actually
using. A plugin proven working in a cron run can be entirely absent from the
desktop app, because they are different processes with independent discovery
caches. Re-verify on the user's surface before concluding anything, and
before defending a change you already reported as fixed.

### web_extract shows a stale page (result caching)
`web_search`/`web_extract` cache results for 20 minutes (PR #94618) — a
repeat fetch of the same URL within the TTL is served from cache, which
can look like "my website changes aren't showing up."

Automatic carveouts (always fetched live, never cached):
- localhost / 127.0.0.1 / `*.local` / `*.localhost` / single-label LAN
  hostnames / private + link-local IP ranges (dev servers, hot-reload
  builds, chat-GUI artifact previews)
- URLs matched by `security.website_blocklist`
- failed responses and keyless-rescue-served responses

Developing a site tested over the PUBLIC internet (Vercel/Netlify
preview, ngrok/cloudflared tunnel, staging domain)? Public DNS isn't
auto-carved-out — list the host in config.yaml:

```yaml
web:
  cache_exempt_hosts:      # always fetched live; effective immediately
    - mysite.vercel.app
    - "*.ngrok-free.app"
    - mysite.dev           # suffix match: also covers preview.mysite.dev
```

Blunt instruments: `web.cache_ttl_minutes: 1` (min) or
`web.cache_enabled: false` disables both caches entirely.

### Skills not showing
1. `hermes skills list` — verify installed
2. `hermes skills config` — check platform enablement
3. Load explicitly: `hermes -s name` (or the skill's own `/<name>` slash command)

### Gateway issues
Check logs first:
```bash
grep -i "failed to send\|error" ~/.hermes/logs/gateway.log | tail -20
```

Common gateway problems:
- **Gateway dies on SSH logout**: Enable linger: `sudo loginctl enable-linger $USER`
- **Gateway dies on WSL2 close**: WSL2 requires `systemd=true` in `/etc/wsl.conf` for systemd services to work. Without it, gateway falls back to `nohup` (dies when session closes).
- **Gateway crash loop**: Reset the failed state: `systemctl --user reset-failed hermes-gateway`

### Platform-specific issues
- **Discord bot silent**: Must enable **Message Content Intent** in Bot → Privileged Gateway Intents.
- **Slack bot only works in DMs**: Must subscribe to `message.channels` event. Without it, the bot ignores public channels.
- **Windows-specific issues** (`Alt+Enter` newline, WinError 10106, UTF-8 BOM config, line endings): see `references/windows-quirks.md`.

### Auxiliary models not working
If `auxiliary` tasks (vision, compression, session_search) fail silently, the `auto` provider can't find a backend. Either set `OPENROUTER_API_KEY` or `GOOGLE_API_KEY`, or explicitly configure each auxiliary task's provider:
```bash
hermes config set auxiliary.vision.provider <your_provider>
hermes config set auxiliary.vision.model <model_name>
```

### A session spins in a research loop and never writes anything

Symptom: the transcript fills with near-identical assistant messages
("I have the mechanism mapped, let me confirm the last facts"), tool calls
climb, and no write ever appears. It looks alive but it is burning its
tool budget re-deriving facts it already has.

**Do not wait it out — the loop is self-sustaining.** Each context
compaction drops the session's accumulated findings, so it restarts the
same investigation and compacts again. It will not converge on its own.

1. Read the transcript and count tool calls vs writes:
   `sqlite3 ~/.hermes/state.db "select role, tool_name, count(*) from messages where session_id='<id>' group by role, tool_name;"`.
   Heavy `terminal` counts with zero `write_file`/`patch` = the loop.
2. Settle the thing it is stuck re-deriving yourself, with a tool call.
3. Steer it: `session.steer` with the settled facts stated flatly, the
   deliverable named concretely, the boundaries spelled out, and an
   explicit "do not re-derive this" clause. Auth and full recipe in
   `references/session-control.md`.

Two independent session budgets bite here. `agent.max_turns` bounds one
turn; when it is exhausted the turn ends mid-deliverable and the session
reports what is done and what is not. That is a turn-budget exhaustion,
not a failed steer — resume it with `prompt.submit` naming the remaining
work and where the finished artifacts live.

### "Reset permissions" / auto-approving everything
See `references/security-privacy.md` — wipe the "Always allow" stores, don't touch yolo mode.

