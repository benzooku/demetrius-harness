# Phoenix 1.8 — legacy URL redirect layer (endpoint-plug pattern)

Recipe for 301-redirecting legacy v1 URL shapes to canonical v2 shapes
when the legacy paths have **no matching routes** in the v2 router.

This is the second time the dispatcher has hit a "redirect legacy
URLs" task (the first was `bg_core`/`bg_api` work in the standard
router-pipeline pattern; the second was `bg_web` legacy
`/orgs/:oid/...` + `/projects/:pid/...` → `/o/:slug/...`). The
two are NOT the same shape. The `bg_web` flavor requires the
plug to live in the **endpoint**, NOT the router pipeline — and
the failure mode is silent (the plug runs, returns a response,
but `conn.status` comes back as `nil` from the test layer).

## Why the router pipeline is the wrong place

Phoenix router pipelines (`pipeline :browser do ... end`) only run
**after a route match**. The legacy `/orgs/:oid/...` paths have no
matching routes — only the canonical `/o/:slug/...` paths do. If
the legacy-redirect plug lives in the pipeline, the pipeline never
runs for the legacy paths, and the router returns `404` from the
endpoint's no-match fallback.

**Symptom:** `assert conn.status == 301` returns `left: 404, right:
301` in `BgWeb.LegacyRedirectsTest`. The plug is in the router
pipeline and the router matches NO route for the legacy path, so
the endpoint returns 404 before the pipeline runs.

**Diagnostic sequence:**

```bash
# 1. Confirm the plug is in the pipeline
grep -n "LegacyRedirects\|legacy_redirects" apps/bg_web/lib/bg_web/router.ex

# 2. Confirm the path is NOT a router shape
grep -nE "get \"/orgs|get \"/projects|live \"/orgs|live \"/projects" \
  apps/bg_web/lib/bg_web/router.ex

# 3. Confirm the plug is wired into the endpoint
grep -n "LegacyRedirects" apps/bg_web/lib/bg_web/endpoint.ex
```

If (1) shows the plug in the router but (2) shows no route for the
legacy shape AND (3) shows no plug in the endpoint, the plug will
never run. Move it to the endpoint.

## The correct wiring: plug in the endpoint, not the router

`apps/bg_web/lib/bg_web/endpoint.ex`:

```elixir
plug Plug.MethodOverride
plug Plug.Head
plug Plug.Session, @session_options

# Task 3.7 — legacy `/orgs/:oid/...` and `/projects/:pid/...` paths
# 301-redirect to the canonical `/o/:slug/...` shapes. This plug
# MUST live in the endpoint (not the router pipeline) because the
# legacy paths have no matching route — Phoenix pipelines only run
# after a route match, so wiring the plug in the pipeline would
# mean these unknown-path requests never hit the redirect.
plug BgWeb.Plugs.LegacyRedirects

plug BgWeb.Router
```

The plug runs **once per request**, BEFORE any routing. Self-gates
(non-legacy paths return `conn` unchanged). All other paths go
through the router normally.

## The `send_resp` ≠ halt trap in the endpoint context

When the plug sits in `BgWeb.Endpoint`, `send_resp(conn, 301, "")`
is NOT enough. The endpoint layer does not auto-halt on `send_resp`
in this pipeline shape — the conn keeps flowing. The test layer
sees `conn.status == nil` (state is `:sent` but status is nil).

**Symptom:** `assert conn.status == 301` returns `left: nil, right:
301`. The plug fires, the redirect is set, but the response chain
doesn't terminate at the plug.

**Fix:** chain `halt/1` after `send_resp`:

```elixir
defp redirect_301(conn, location) do
  conn
  |> put_resp_header("location", location)
  |> send_resp(301, "")
  |> halt()
end
```

Without `halt/1`, the conn continues to subsequent plugs (Static,
Telemetry, Parsers, etc.) and the response state is preserved but
the status field is reset. The fix is one line.

## The slug-lookup-with-telemetry pattern (the bg_core helper)

The redirect needs a DB read to translate `:oid` → `:slug`. The
existing scoped `Bg.Organizations.get_organization!/2` takes a
`%Scope{}` — but the redirect runs BEFORE any session is populated,
so the caller's scope is empty. The standard patterns are:

- **A**: read in the plug via `Repo.one` directly (forbidden — `bg_web`
  has no Repo on its compile path per `02-ARCHITECTURE.md` §
  "Forbidden imports").
- **B**: add a scoped lookup that requires authz, then create a
  route + controller to call it (heavier than needed).
- **C**: add an **unscoped** lookup helper in `bg_core` that
  bypasses the session scope, with a `[:bg, <context>, :<thing>_lookup]`
  telemetry event so analytics can graph call volume and know when
  a sunset is safe.

Pattern C is the canonical answer. The convention:

```elixir
@spec get_slug_for_id(integer()) :: String.t() | nil
def get_slug_for_id(id) when is_integer(id) do
  slug = Repo.one(from o in Organization, where: o.id == ^id, select: o.slug)

  :telemetry.execute(
    [:bg, :organizations, :legacy_slug_lookup],
    %{count: 1},
    %{organization_id: id, hit: not is_nil(slug)}
  )

  slug
end

def get_slug_for_id(_), do: nil
```

Key shape:

- Returns `nil` for non-integer input (defensive — the redirect
  plug matches the legacy-path segment with a regex, but other
  callers might supply non-integers).
- Emits `[:bg, <context>, :legacy_<thing>_lookup]` with metadata
  `%{organization_id: id, hit: hit?}`. The `hit` flag lets analytics
  distinguish "legacy path took us to a real org" from "legacy path
  walked off the end" — both are signals worth measuring, but they
  trend differently as the sunset approaches.
- Annotates the `@moduledoc` with `## Why this exists` + `## Sunset`
  sections so the next reader (or close-out subagent) doesn't
  "simplify" the scope-bypass away.

The sunset trigger is the telemetry stream going flat. The
`09-BUILD-SEQUENCE.md` § "What goes away when" row gives the
exact clock (90 days after v2 ships, when analytics show no
traffic). When `[]` is the new normal, the helper + the plug +
the router fixture all come out together.

## The "deliberate scope-bypass" deviation logging

A function that does an unscoped `Repo.one` on a `bg_core` table
in production code is a deliberate choice. The dispatcher's
guard dog requires it to be catalogued in
`design/v2/03-DATA-MODEL.md` § "Deviations from the original draft"
the same way any other spec change is. The bullet shape:

```
- **2026-08-14 (Task 3.7 close-out).** `Bg.Organizations.get_slug_for_id/1`
  is the ONE place outside test code that does an unscoped `Repo.one`
  on the `organizations` table. The spec principle (P2 in `01-PRINCIPLES.md`
  + A1 in `06-SECURITY.md`) is "every list/get query joins on
  `organization_id = ^scope.organization.id`" — i.e. the Repository is
  always scoped. The redirect layer operates WITHOUT a session, so the
  existing scoped `get_organization!/2` cannot be reused. The unscoped
  read is necessary here because the redirect layer operates without a
  session — the returned slug is then used to build the redirect URL;
  the LiveView mount at the destination URL does the real scope check
  (and will return 404 for cross-tenant callers, preserving A1's
  no-existence-leak guarantee).
```

Both the function AND the deviation bullet need to point at each
other — the function's `## Why this exists` moduledoc says "see
deviation log", and the deviation log says "the function is loaded
with this moduledoc". A future reader who finds the function
without reading the deviation log will think the scope-bypass is
a bug; the cross-link prevents that.

## The plug self-gating pattern

The plug inspects `conn.path_info` and decides whether to act.
For non-legacy paths, it returns `conn` unchanged:

```elixir
def call(conn, _opts) do
  case match_legacy(conn.path_info) do
    {:org, rest, oid} -> handle_org(conn, oid, rest)
    {:project, rest, pid} -> handle_project(conn, pid, rest)
    :no_match -> conn
  end
end
```

This shape is mandatory because the plug runs on EVERY request,
including `/`, `/users/log-in`, `/api/v1/...`, etc. If the plug
didn't self-gate, every non-legacy request would go through the
redirect check (a `path_info` match + an `is_integer?` regex on
every segment), adding measurable overhead to the hot path.

The `match_legacy/1` pattern uses integer-only legacy segments so
that `/projects/abc` (a valid canonical project-key URL) is NOT
seen as a legacy project path:

```elixir
defp match_legacy(["orgs", oid | rest]) when is_binary(oid) do
  if integer_segment?(oid) do
    {:org, rest, String.to_integer(oid)}
  else
    :no_match
  end
end
```

Without the integer guard, `/projects/abc` would fall into the
legacy project branch and trip a `String.to_integer("abc")` crash
(or, if the redirect accepts non-integer input, a confusing
`/o/<slug>/projects/abc` redirect). The digit-only regex is the
load-bearing piece.

## The "guard can't call local function" trap

You can't use a local function in a guard clause:

```elixir
# WRONG — compile error: "cannot find or invoke local
# is_integer_oid/1 inside a guard"
defp match_legacy(["orgs", oid | rest]) when is_integer_oid(oid) do
```

The fix is to do the check in the body:

```elixir
defp match_legacy(["orgs", oid | rest]) when is_binary(oid) do
  if integer_segment?(oid) do
    {:org, rest, String.to_integer(oid)}
  else
    :no_match
  end
end
```

Same shape for the `known_legacy_tail?/1` matcher — one pattern
per accepted tail shape, with a `_ -> false` catch-all:

```elixir
defp known_legacy_tail?([]), do: true
defp known_legacy_tail?(["tasks"]), do: true
defp known_legacy_tail?(["tasks", _tid]), do: true
defp known_legacy_tail?(["tasks", _tid, "edit"]), do: true
# ... one per known legacy v1 subpath
defp known_legacy_tail?(_), do: false
```

Trying to write this as a single `tail == ["tasks"] or tail ==
["tasks", _] or ...` guard fails because the `_` in the expression
is rejected by the compiler ("invalid use of _. _ can only be
used inside patterns to ignore values and cannot be used in
expressions"). The one-clause-per-pattern shape is the workaround.

## The `Enum.join([], "/")` trailing-slash trap

For project paths, the legacy `/projects/<pid>` (no tail) maps
to `/o/<slug>/projects/<pid>` (no trailing slash). The obvious
shape:

```elixir
"/o/#{slug}/projects/#{pid}/#{Enum.join(tail, "/")}"
```

produces `/o/<slug>/projects/<pid>/` (with trailing slash) for
the empty-tail case, because `Enum.join([], "/")` returns `""`.
The fix is conditional:

```elixir
tail_segment = if tail == [], do: "", else: "/#{Enum.join(tail, "/")}"
redirect_301(conn, "/o/#{slug}/projects/#{pid}#{tail_segment}")
```

Yes, this builds the trailing slash into the non-empty branch.
One-line fix, but the failure mode is a real test failure
(`left: "/o/<slug>/projects/<pid>/", right: "/o/<slug>/projects/<pid>"`).

## The "redirect fires for unknown oid" → 404, not 500

The plug must NOT crash on a lookup miss. Returning `nil` from
the lookup helper falls through to the original `conn`; the
router then matches no route, and the endpoint returns 404 via
the standard no-match fallback. **`Ecto.NoResultsError` MUST NOT
propagate** — that's a 500 (server error), and the difference
between 404 and 500 leaks existence ("the id you tried exists
in the DB but you can't see it" vs "the id doesn't exist").

The test recipe:

```elixir
test "GET /orgs/999999 returns 404, not 500" do
  conn = get(conn, "/orgs/999999")
  assert conn.status == 404
end
```

This is the **no-existence-leak** test (design/v2/06-SECURITY.md
A1). The test passes for BOTH "slug doesn't exist" AND "caller
doesn't have access" — same destination, same UX. The difference
from a 301 (which would unambiguously signal "the org exists and
the redirect URL is the public form") is the part that closes the
A1 attack.

## The test recipe: `assert conn.status == 301, refute conn.status == 301`

For happy-path redirects:

```elixir
test "GET /orgs/<oid> redirects 301 to /o/<slug>" do
  {org, _, _} = organization_fixture(%{slug: "redir-org-root"})
  conn = get(conn, "/orgs/#{org.id}")
  assert conn.status == 301
  assert get_resp_header(conn, "location") == ["/o/#{org.slug}"]
end
```

For no-double-redirect guards:

```elixir
test "GET /o/<slug>/projects does NOT 301" do
  {org, _, _} = organization_fixture(%{slug: "no-double-redir"})
  conn = get(conn, "/o/#{org.slug}/projects")
  # The exact status is determined by auth (302 to /users/log-in
  # for an anonymous request, 200 for a live view mount), but
  # under no circumstance should it be 301.
  refute conn.status == 301
end
```

The `refute` is the load-bearing assertion — a 301 on the canonical
URL would mean the redirect is firing on its own destination,
causing a redirect loop. The literal value of the non-301 status
(200, 302) is up to the auth flow; the test only cares that it
isn't 301.

## The verify-by-revert anchors

Two anchors are required by the plan shape:

**Anchor 1 — the redirect actually fires.** Replace the
`redirect_301/2` call with `conn` (pass-through). The first happy-path
test goes RED with `assert conn.status == 301 / left: 404, right: 301`.

**Anchor 2 — the slug lookup is correct.** Replace
`slug = Repo.one(...)` with `slug = "WRONG-SLUG"`. The first test
goes RED with `assert get_resp_header(conn, "location") == ["/o/<actual>"] /
left: ["/o/WRONG-SLUG"]`.

Both anchors must be exercised BEFORE the close-out commit.
The recipe is the standard 4-check audit shape from
`references/verify-by-revert-anchor-placement.md` — but the
common trap here is that the anchor target for **#2** is in the
`bg_core` helper, not the plug. The test should run the
integration (the real plug + the real helper) and confirm the
redirect produces the right `Location` header. Running the anchor
on the plug alone (without the helper) would pass for the wrong
reason — the redirect rewrites the URL even if the slug is wrong.

## The complete file layout

For a legacy-redirect task:

```
apps/bg_web/lib/bg_web/
├── endpoint.ex                          # plug wiring (NEW)
├── plugs/
│   └── legacy_redirects.ex              # the plug (NEW)
└── router.ex                            # no changes to the pipeline

apps/bg_web/test/bg_web/
└── legacy_redirects_test.exs            # the boundary lock (NEW)

apps/bg_core/lib/bg_core/
├── organizations.ex                     # get_slug_for_id/1 (NEW)
└── projects.ex                          # get_org_slug_for_project_id/1 (NEW)

apps/bg_core/test/bg_core/
├── organizations_test.exs               # 4 lookup tests (NEW)
└── projects_test.exs                    # 4 lookup tests (NEW)

design/v2/
├── 04-API-SURFACE.md                    # URL contract refresh (UPDATED)
├── 03-DATA-MODEL.md                     # 2 deviation bullets (NEW)
└── 09-BUILD-SEQUENCE.md                 # row tick (UPDATED)
```

The `bg_core` work is the helper pair + their tests. The `bg_web`
work is the plug + the endpoint wiring + the boundary-lock tests.
The docs are the API contract, the deviation log, and the build
sequence row. None of these are optional — the verify-by-revert
anchors require the test suite; the deviation log documents the
deliberate scope-bypass; the build-sequence row is the close-out
proof.

## See also

- `references/verify-by-revert-anchor-placement.md` — the 4-check
  audit recipe and the `add_member_fixture` returns `{:ok, scope}`
  trap. The legacy-redirect anchors reuse this pattern.
- `references/elixir-plugin-system-gotchas.md` — different
  problem class (plugin dispatch), but the "module-level pattern
  discipline" message is the same: when the spec describes a
  pattern that the code doesn't yet have, the test goes GREEN
  for the wrong reason.
- `references/cross-tenant-security.md` — the cross-tenant
  404-vs-201 contract that the no-existence-leak test enforces.
  The legacy-redirect is the URL-layer analog of the same
  contract.
