---
description: "Use when looking up a Bg.* / BgWeb.* / BgAdminWeb.* / BgApiWeb.* / BgExt.* module's API surface, recalling a function's signature, or finding every caller of a function. Triggers: 'what does X do', 'how do I call Y', 'find the doc for Z', 'recall the signature of W', 'is there a fn for', 'is there a module for'."
---

# Blackgem v2 — Doc look-up workflow

The Blackgem v2 project ships **ExDoc-generated per-module markdown**
at `doc/<Module>.md`. Run `mix docs` to regenerate (~5 sec). The tree
is **gitignored** so it stays local — re-generate after every source
change, never commit it.

The per-module `.md` files are the right look-up source. They are
pre-rendered from `@moduledoc` + every `@doc` in the module, 1.8 KB on
average, max ~12 KB, well under the context budget. They are MUCH
faster to read than re-reading the `.ex` source (no Elixir syntax, no
test code, no private functions, no `@spec` boilerplate unless `@doc`
already quoted it).

There is also a **flat `doc/llms.txt`** (35 KB / 472 lines) — that's
a one-line-per-module table of contents. Useful for NAVIGATION (which
file to open), NEVER for module detail.

## Quick start

```bash
# Bootstrap: are the docs current?
python3 .hermes/scripts/doc_lookup.py --stats
#   total .md files:        223
#   per-module .md files:   218
#   total size:             ~500 KB
#   llms.txt size:          ~35 KB

# If stats is missing or "doc/ not found", regenerate:
mix docs

# Look up a module
python3 .hermes/scripts/doc_lookup.py Bg.Authz
#   ~/repos/blackgem_v2/doc/Bg.Authz.md
#     (5604 bytes)
#     The unified permission resolver.

# Read the full module doc
python3 .hermes/scripts/doc_lookup.py Bg.Accounts.Scope --cat

# Find every module that mentions a function or term
python3 .hermes/scripts/doc_lookup.py --grep "bulk_change_member_roles"
python3 .hermes/scripts/doc_lookup.py --grep "platform_admin" --limit 5

# List all modules in one of the 5 umbrella apps
python3 .hermes/scripts/doc_lookup.py --app bg_core
python3 .hermes/scripts/doc_lookup.py --app bg_web
python3 .hermes/scripts/doc_lookup.py --app bg_api
python3 .hermes/scripts/doc_lookup.py --app bg_admin
python3 .hermes/scripts/doc_lookup.py --app bg_extensions

# See the 5 biggest doc files (the most-documented modules)
python3 .hermes/scripts/doc_lookup.py --largest
```

## Decision tree — which command for which question

| Question / need | Command |
|---|---|
| "What does module X do?" (one-line summary) | `doc_lookup.py X` |
| "Show me the full doc for X" (function signatures, resolution algorithm, examples) | `doc_lookup.py X --cat` |
| "What functions does X have?" | `doc_lookup.py X --cat` and skim the `# \`fn_name\`` headers |
| "Find every module that references function/term Y" | `doc_lookup.py --grep Y` |
| "Find every caller of function Y" (in code) | `grep -rn "Y(" apps/ --include="*.ex"` (grep source, not docs) |
| "List all modules in app Z" | `doc_lookup.py --app Z` |
| "Which modules have the most doc?" | `doc_lookup.py --largest` |
| "What's the function signature of Bg.Foo.bar/2?" | `doc_lookup.py Bg.Foo --cat` then `grep "bar/2"` |
| "Is there a fn for X?" (e.g. "is there a fn for soft-delete") | `doc_lookup.py --grep "soft.delete\|SoftDelete"` |
| "What's the namespace module for app bg_X?" | `doc_lookup.py --app bg_X` and look for the `BgX` (no dot) module first |

## Decision tree — when to use docs vs source

| Need | Use docs | Use source |
|---|---|---|
| Function purpose | YES | |
| Function signature | YES | |
| Function resolution algorithm | YES | |
| Implementation details (how it works) | | YES |
| Every caller of a function | | YES (grep `apps/`) |
| Test coverage of a module | | YES (`test/`) |
| Module-level moduledoc (why this module exists) | YES | |
| Recent git history of a function | | YES (`git log -p`) |
| `defp` private helpers (not in docs) | | YES |
| `Mix.Tasks.*` tasks | YES (under `Mix.Tasks.*` in `--app bg_core`) | |
| LiveView hooks / events (no `@doc`) | | YES |
| Permission key tables | YES (in `Bg.Authz.PermissionKeys`) | |
| Cross-cutting concept (e.g. "how does audit logging work") | | YES — read the design doc under `design/v2/` |

## How to know if docs are stale

`doc/` is gitignored. After every source change, run `mix docs` (~5 sec).
Symptoms of stale docs:

- `doc_lookup.py X` returns "Module not found" but the module exists in
  `apps/` (someone renamed it; doc tree is from before the rename)
- `--cat` shows a function signature that no longer matches source
  (someone changed arity or types but didn't re-run `mix docs`)
- `--stats` reports 0 .md files (doc/ was wiped by `mix clean`)

If you see any of these: `mix docs && re-run doc_lookup.py --stats`.

## How to use docs in a planning workflow

When planning a new feature (e.g. a new task in the spine):

1. **Identify the modules you'll touch** via `--app bg_X` or grep
2. **Read each module's doc** via `doc_lookup.py X --cat` to understand
   the existing surface, not have to re-read source
3. **Find adjacent modules** via `--grep <term>` to spot what you'd
   duplicate or extend
4. **Write the plan** referencing module names + function signatures
   exactly as the docs show them (so the plan reads as code, not prose)
5. **Hand to the subagent** with: "the modules to edit are listed in
   the plan; the relevant docs are at `doc/X.md`" — the subagent
   reads those files instead of re-discovering the API

This cuts the subagent's discovery time by ~50% on features that touch
>2 modules.

## How to use docs in a debugging workflow

When chasing a bug:

1. `doc_lookup.py --grep <error_term>` — find every module that
   touches the failure surface
2. `doc_lookup.py X --cat` for each — read the resolution algorithm
   and edge-case lists (these are often the bug's neighborhood)
3. If a single function looks suspicious, `doc_lookup.py X --cat` and
   then `grep -n "function_name" apps/path/to/X.ex` to see source
4. Compare the doc's claimed behavior with the source's actual
   behavior — drift between the two is often the bug

## How to use docs in a code-review workflow

When reviewing a PR / branch:

1. `git diff main..branch --stat` — see the file list
2. For each modified `.ex` file, `doc_lookup.py <Module> --cat` on the
   post-modification source (re-run `mix docs` if needed) to see what
   the docs say about the changed code
3. If the diff adds new functions without `@doc` strings, flag it
   (the new fns will be missing from the generated doc — gap)
4. If the diff CHANGES a function's behavior but doesn't update the
   `@doc`, the docs will drift from source — flag it

## Anti-patterns

- **DO NOT read `doc/llms.txt` for module detail.** It's 35 KB / 472
  lines, one-line-per-module, only good for navigation ("does a
  `Bg.Foo.Bar` exist?"). The per-module .md files are the actual
  look-up source. The skill's name is `blackgem-doc-lookup` and the
  first anti-pattern is "don't read llms.txt for module detail" —
  internalize this.
- **DO NOT grep `apps/**/*.ex` source for `@doc` strings.** The
  per-module .md files are pre-rendered markdown, much faster to read
  (no Elixir syntax, no test code, no private functions). `grep` the
  `doc/` tree for cross-module references, not the `apps/` source for
  doc strings.
- **DO NOT use `mix docs` in a tight loop.** Generate once per
  post-merge verification step; reuse the artifacts. `mix docs` takes
  ~5 sec but it recompiles the whole doc graph each time.
- **The grep result is a per-line hit list, not a structural
  answer.** For "what is the function signature of X", prefer
  `doc_lookup.py X --cat` and skim the `# \`fn_name\`` headers.
- **DO NOT skip the bootstrap step.** If `--stats` shows the doc
  tree is missing or empty, `mix docs` BEFORE looking up anything.
  A wrong doc is worse than no doc.
- **DO NOT trust the doc over the source.** Docs are pre-rendered
  from `@moduledoc` + `@doc`; if a maintainer forgot to update the
  `@doc` after a refactor, the docs are stale. When in doubt,
  compare `--cat` output with the actual source.

## Self-bootstrap recipe (for a fresh agent session)

When a new session starts on this project, run this BEFORE planning
any feature work:

```bash
cd ~/repos/blackgem_v2
mix docs                                       # ~5 sec
python3 .hermes/scripts/doc_lookup.py --stats  # confirm the tree
python3 .hermes/scripts/doc_lookup.py Bg.Authz # sample lookup works
```

If `--stats` reports the tree is current (≥ 200 .md files, ~500 KB),
proceed. If not, re-run `mix docs` and try again. If `mix docs`
itself fails (compile error, ExDoc missing), surface to the user before
proceeding — the spine's `mix precommit --seed 0` doesn't catch
doc-build failures because the doc/ tree is gitignored.

## Live HTTP server (for human browsing)

The doc site is also browsable as static HTML at
`http://127.0.0.1:8765/` while a `python3 -m http.server` is running:

```bash
# Start the server (background)
python3 -m http.server 8765 --bind 127.0.0.1 --directory doc/ &
# Open http://127.0.0.1:8765/ in a browser
```

The server is only bound to 127.0.0.1 (local-only) for security. To
browse from the LAN, re-bind to 0.0.0.0 (trades security for
convenience — only do this if the user asks).

## See also

- `design/v2/10-AI-CODING-GUIDE.md` — agent behaviour at large
- `.hermes/PROJECT.md` — the spine (current task, last commit, etc.)
- `AGENTS.md` (top-level) — the project's agent guide (if present)
- `Mix.Tasks.*` modules — many have dedicated docs; check
  `doc_lookup.py --app bg_core` and look for `Mix.Tasks.Changelog`
  (Task 5.4), `Mix.Tasks.Org.Import` (Task 4.3), etc.
