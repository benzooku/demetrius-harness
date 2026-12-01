---
name: look-up-before-writing
description: Look up docs before writing code for unfamiliar libraries, and before claiming Hermes lacks a capability.
version: 3
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [docs, context7, anti-hallucination, lookup, hermes-gateway]
    related_skills: [mcp-server-setup, hermes-agent]
---

## When to use

Trigger this skill on **any** coding task that involves a library, framework, system, API, DSL, or config language you have not used in this session. The trigger is the user, not me — if the user drops a proper noun (AGS, MyNixOS, a specific NixOS module, a Werkzeug plugin, anything), assume I don't know it until I look it up. Skip only for trivially-known surfaces (stdlib, shell, jargon already corrected this session, things in `enabled_models`/system prompt).

The hard rule from the user (2026-08-21, after the AGS incident): "if you work in a system or coding language you never heard of before you should always look up the specific docs for the coding task, so you dont hallucinate random code or lib references." This is a working agreement, not a soft suggestion.

### Trigger phrases from the user that mean "you missed a feature, check before claiming absence"

These are first-class user signals. If the user says any of these (or close variants), **stop, do not argue, do not double down — go look it up right now**:

- "check the hermes docs and look for that feature i promise you youll find it" (2026-08-24, Discord thread-rename incident)
- "you have access to X, you just didn't look"
- "why don't you check the docs first"
- "this used to work, what changed"
- Any phrasing that asserts a feature exists in the system and points me at documentation. Treat the assertion as a strong hypothesis, not a claim to argue.

The pattern behind all of these: I said "Hermes can't do X" from reasoning off a tool surface or partial grep, and the user knew better. The right move is to **trust the user, go verify, then report what I found** — including the case where verification confirms the feature exists and my reasoning was wrong.

# Look up docs before writing code

## The rule

If a coding task involves a library, framework, system, API, DSL, or config language that I have **not used in this session**, I look up its docs first. No memory-only writes for unfamiliar surfaces.

## Why

Writing from memory on unknown surfaces produces hallucinated imports, wrong API names, deprecated calls, and made-up config keys. The user has been bitten by this. Hallucinated code ports cost more time than a 10-second doc lookup.

## How to look up

In priority order:

1. **Context7 MCP** (preferred for OSS libraries):
   - `resolve-library-id` → returns a Context7 lib ID (e.g. `/aylur/ags`)
   - `query-docs` with that ID + the question → returns version-pinned docs + code examples
   - Use `--topic` and `--tokens` flags to keep responses focused
2. **Web fetch** (`web_fetch` / `web_extract` / `curl`):
   - Check for `/llms.txt` at the project root first — it's the machine-readable surface
   - GitHub raw URLs for READMEs and docs (`raw.githubusercontent.com/...`)
   - Official docs site via `web_extract`
3. **Source code** (when docs are missing or stale):
   - GitHub `raw.githubusercontent.com` for the actual source files
   - `search_files` against a local clone if one exists

## When to skip

- Standard library functions I'm fluent in (Elixir `Enum`, Python `itertools`, NixOS `pkgs`, etc.)
- Tasks the user has already corrected me on once in this session — the relevant docs are now in context
- Trivial shell operations — `mkdir`, `read_file`, `search_files` with `target='files'`

## When to flag

If I genuinely cannot find authoritative docs after three different attempts, **say so explicitly** instead of guessing. Phrase it as: "I couldn't find authoritative docs for X. Do you have a link, or should I write a best-effort draft you'll review?"

## AGS example (do this, not what I did)

User mentions AGS. Instead of guessing "Adventure Game Studio":

1. Call `resolve-library-id` with `"AGS"` → returns `/aylur/ags`
2. Call `query-docs` with that ID, question `"how to define a widget and bind to a Hyprland workspace"`, `tokens=4000`
3. Write the actual AGS-GJS code from the returned docs, citing the function names I used

That's the whole workflow. ~5 seconds, no hallucination.

## Pitfalls — things I actually got wrong this session

1. **Snap-guessing on homonymous acronyms.** AGS = "Adventure Game Studio" was wrong; it's "Aylur's GTK Shell" (https://aylur.github.io/ags/). the user's correction: don't guess, look it up. Same risk class: UPNP, BIND, BLAKE, etc. If the acronym could be a thing in two different domains (game dev vs. shell, networking vs. DNS, etc.), the cost of guessing is at minimum a wasted round-trip.

2. **Confidence mismatch.** I said "AGS = Adventure Game Studio" with zero acknowledgement that this was a recall from training data. The truthful answer was "I don't actually know which AGS, let me check" — phrased as uncertainty, not fact. Strip confident-sounding prose from any name I haven't verified in this session.

3. **Tool-after-knowledge check.** The proper order is: user drops term → I look up → I confirm with user → I write code. My order this session was: user drops term → I guess → user objects → I look up. The first ordering prevents the round-trip entirely. After any tool failure or user correction, do the lookup next, not "later".

4. **Context7 is downstream of this skill, not a substitute.** Having Context7 wired up doesn't mean I will use it — it means I CAN use it. The skill is the discipline that forces the call. After MCP server install, the trap is "I have the tool, so I'll remember to use it." I won't. The skill is what makes the call automatic.

5. **The `mcp__context7__` namespace is only loaded in NEW sessions.** Configuring context7 in `~/.hermes/config.yaml` does NOT make it available mid-session — Hermes loads MCP tools at process start. If you set it up and immediately need it, say so and roll over the session. Don't pretend the tools are live when they're not.

6. **Don't claim "I can't do X" from the MCP tool surface alone.** The `discord` / `slack` / `telegram` tools exposed to me are a *filtered subset* of the connector contract. Many features (thread auto-rename, slash-command handlers, hook observers, relay lane routing) live in `gateway/run.py`, `gateway/platforms/<platform>.py`, and `gateway/relay/adapter.py` and run *server-side* — not exposed as tools I'd call, but triggered automatically by source markers or by the user's own slash commands. Before telling the user "I don't have access to that," grep the gateway code + check `hermes-agent/docs/relay-connector-contract.md` and the per-platform messaging doc. the user's 2026-08-24 correction: when I said Discord thread auto-renaming was impossible because the exposed `discord` tool only had `create_thread` / `fetch_messages` / `search_members`, I was wrong — `_rename_discord_auto_thread_for_session_title` in `gateway/run.py` runs every turn on sources stamped with `auto_thread_created=true`, fires `adapter.rename_thread()` on the connector, and is gated by a `only_if_current_name` no-clobber guard. The capability existed; my self-reasoning from a curated tool list missed it.

7. **Pattern: code claim → grep gateway symbols → read contract doc → verify config flag.** Specific recipe when the question is "can Hermes do X for me on platform Y":
   ```bash
   # 1. find the symbol
   grep -rn -iE "(<feature>|<feature>_<verb>)" ~/.hermes/hermes-agent/gateway/
   # 2. read the connector contract
   grep -n -A2 -B1 "<feature>" ~/.hermes/hermes-agent/docs/relay-connector-contract.md
   # 3. read the per-platform messaging doc
   cat ~/.hermes/hermes-agent/website/docs/user-guide/messaging/<platform>.md
   # 4. confirm the user-facing config flag exists and what default it ships with
   ```
   Only after all four come back negative do you write "Hermes doesn't do X" in chat. Even then, phrase as "I can't find this in the gateway code or docs" rather than "Hermes can't do this."

8. **The MCP tool surface is the wrong place to reason from about platform features.** A tool being absent from `tool_describe` output means "I can't call it from this session" — not "the platform can't do it." Hermes the platform ≠ Hermes the tool surface exposed to me. Conflating the two is the most common way I get caught claiming absence-of-feature when the feature is server-side and just not exposed as a model tool.

## Reference

The lookup-surface landscape is inlined below (there is no separate reference file —
this section is the reference).

### Which surface to use

| Surface | Use it for | Limits on this host |
|---|---|---|
| Context7 MCP (`resolve-library-id` → `query-docs`) | Version-pinned OSS library docs, code examples | Needs `CONTEXT7_API_KEY` (set). Only loads in NEW sessions — MCP tools register at process start |
| `llms.txt` at the project root | A project that ships one — the machine-readable summary | Not universal; most projects don't have it |
| `web_extract` | Official docs sites, blog posts | **Now works** (Keenable backend). Prefer over `curl` — it strips nav/ads |
| `curl` / `web_search` | Raw GitHub, API endpoints, anything behind a block | Fallback when extract fails |
| `raw.githubusercontent.com` | Actual source when docs are stale | Often more truthful than the docs site |
| `search_files` on a local clone | "How does this repo actually do X" | Only when a clone exists |

### Provider quirks that will bite you

- **Context7 pins versions.** Ask for the version you are actually on
  (`query-docs` takes a version) or you get docs for a newer major.
- **Context7 is downstream of this skill, not a substitute** (see pitfall 4).
- **Context7 needs a session rollover** after install (see pitfall 5).
- **`web_extract` used to be broken on this host** (Brave-free is search-only). It was
  fixed on 2026-10-29 by setting `web.extract_backend: keenable`. If extracts start
  failing again, check that line before assuming the provider is down.
- **Don't reach for `curl` first.** `web_extract` handles the HTML-to-markdown mess;
  `curl` gives you the raw page and you end up regex-stripping tags by hand.
- **`web_search` returns snippets, not pages.** Snippets are enough to decide *which*
  page to extract, never enough to answer from.
