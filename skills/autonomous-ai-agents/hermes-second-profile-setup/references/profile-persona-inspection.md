# Inspecting a Hermes profile's SOUL.md

Depth for "where does a profile's persona live and how do I show or edit it".
Assumes a git-installed checkout at `~/.hermes/hermes-agent`.

## The file

Each profile is a full home: `~/.hermes/profiles/<name>/` mirrors the default
`~/.hermes/` layout, so the persona is `~/.hermes/profiles/<name>/SOUL.md`.
`SOUL.md` occupies the **first slot of the system prompt** (agent identity) and
loads independently of project context files — it is not an `AGENTS.md`-style
project rule, and it is never loaded twice.

## The HTTP API

```
GET  /api/profiles/{name}/soul  -> {"content": ..., "exists": true|false}
PUT  /api/profiles/{name}/soul  body {"content": ...}  -> writes the file
```

- Router: `hermes_cli/web_routers/profiles.py` (`get_profile_soul`,
  `update_profile_soul`).
- Resolver: `_resolve_profile_dir(name)` → `hermes_cli/web_server_profiles.py`
  → validates the name, 404s an unknown profile, returns the profile dir.
- The PUT writes via `atomic_write_text(..., preserve_mode=True,
  create_mode=0o644)`. A bare `write_text` truncates before the new body lands
  and the paired GET then reports the file as "never set" — so the next save
  would persist an empty document.

The desktop's REST calls sit behind the dashboard's OAuth/token gate: an
unauthenticated `curl` to the local backend returns
`{"error":"unauthenticated","reason":"no_cookie"}`. Use the desktop UI, or
resolve the path in-process (below).

## The desktop UI

| Path | Code | What you get |
|---|---|---|
| Profile rail → right-click square → "Edit SOUL.md…" | `src/app/chat/sidebar/profile-switcher.tsx` (`EditSoulDialog`) | Markdown editor (framed prose mode); Save writes the file |
| `…` pill → "Manage profiles…" → `/profiles` → select profile | `src/app/profiles/index.tsx` (`SoulEditor`) | The same content inline in the detail pane |

Client wrappers: `getProfileSoul(name, scope)` / `updateProfileSoul(name, content, scope)`
in `src/api/profiles.ts`. `scope` carries the owning connection, which is how
fleet/remote profiles are addressed.

Note the **profile dropdown** switcher (`profile-dropdown-switcher.tsx`) has
no "Edit SOUL.md" item — only the rail's right-click menu and the `/profiles`
page do.

## Verification recipe

Confirm the endpoint resolves the file you expect (not just that the route
exists) — use the runtime python, never the system one:

```bash
~/.hermes/tools/python-*/bin/python3 -c "
import sys; sys.path.insert(0,'$HOME/.hermes/hermes-agent')
from hermes_cli.web_server_profiles import _resolve_profile_dir
p = _resolve_profile_dir('lena') / 'SOUL.md'
print('resolved:', p, 'exists:', p.exists(), 'bytes:', p.stat().st_size)
"
```

The system `python3` lacks `pydantic_core`, so the import fails before
resolving anything.

## Non-GUI checks

```bash
hermes profile show <name>    # path, model, "SOUL.md: exists", alias
hermes profile list           # all profiles + gateway state
python3 -c "import json;print(json.load(open('$HOME/.hermes/gateway_state.json'))['served_profiles'])"
cat ~/.hermes/profiles/<name>/SOUL.md
```

`served_profiles` is the real gate for whether a profile appears in the
desktop rail — a directory that exists but is not served is invisible there.

## Editing safely

`write_file` on a cloned SOUL.md is refused until the file has been read in
full during the session — read it first.
