# Bearer-token auth + OpenAPI contract — the v2 API skeleton recipe

The end-to-end pattern for shipping a Phoenix 1.8 JSON API surface with
bearer-token auth and a generated OpenAPI spec. Distilled from the
blackgem_v2 Task 3.2 (2026-08-13) close-out — the seven small bugs that
caught me on the first test run, the two-hash design that fixed the
"bcrypt is non-deterministic" trap, and the spec-envelope lock file
that pins the whole contract.

This is the *recipe* — the bullet points capture non-obvious mechanics
that are easy to get wrong. The full module structure is in the
blackgem_v2 tree at `apps/bg_api/`.

## The seven non-obvious mechanics

### 1. bcrypt is NOT a lookup key — you need a deterministic hash alongside it

The "store bcrypt, look up by hash" pattern is wrong even though it looks
right. bcrypt randomizes its salt; `Bcrypt.hash_pwd_salt(plaintext)`
returns a DIFFERENT hash every call. So `WHERE hashed_token = ^bcrypt(plaintext)`
only matches by *coincidence* — practically never. The test that
demonstrates this:

```elixir
{p1, h1} = Auth.generate_token_pair()
{p2, h2} = Auth.generate_token_pair()  # same plaintext, different first call
# the SAME plaintext NEVER produces the SAME hash under bcrypt
```

The fix is a two-column scheme:

```elixir
# h1 is bcrypt (non-deterministic, load-bearing for verification)
# h2 is HMAC-SHA256 (deterministic, the O(log n) lookup key)
{plaintext, hashed} = generate_token_pair()        # bcrypt of plaintext
lookup_hash = lookup_hash(plaintext)                 # HMAC-SHA256(plaintext, secret)
Repo.insert!(%ApiToken{hashed_token: hashed, lookup_hash: lookup_hash, ...})
```

The bearer plug path then:

1. `HMAC-SHA256(plaintext, secret)` → `candidate_lookup_hash` (microseconds)
2. `SELECT * FROM api_tokens WHERE lookup_hash = ^candidate_lookup_hash` (O(log n))
3. `Bcrypt.verify_pass(plaintext, hashed_token)` (the load-bearing check; ~10ms)
4. `check revoked_at, check expires_at`

This is the same shape `phx.gen.auth` uses for `users_tokens` (its
`:hash_algorithm` is SHA256, slightly weaker than HMAC-SHA256 but
equivalent for this purpose). The HMAC secret is loaded from
`Application.get_env(:bg_api, :api_token_lookup_secret)` — set in
`config/test.exs` and `config/runtime.exs`. Default in `config/config.exs`
is a fresh `:crypto.strong_rand_bytes(32)` so the secret is never
hardcoded in source.

The schema's `changeset/1` (the v2 convention takes only attrs, returns
`%Ecto.Changeset{}`, with the `%__MODULE__{}` init hardcoded inside) needs
the new column in the cast list and a `unique_constraint(:lookup_hash)`.
A migration adds the column + a unique index. Existing rows keep their
`hashed_token`; the bearer plug sees `lookup_hash IS NULL` and fails
verification with `:invalid_token` — the user must re-create the token.

### 2. `Plug.RequestId` does NOT put the request_id on `conn.assigns` by default

The error envelope from `04-API-SURFACE.md` requires
`meta.request_id` on every response. `Plug.RequestId` stores the id in
`private.plug_request_id` and the response header (`x-request-id`), but
NOT on `conn.assigns`. The spec envelope's `meta.request_id` will be
`nil` for every response.

Fix: pass `assign_as: :request_id` to enable the assigns behavior:

```elixir
plug Plug.RequestId, assign_as: :request_id
```

Then reading the id from anywhere in the controller is a plain
`conn.assigns.request_id`. The `Bg.ApiWeb.RenderError` helper has a
fallback that reads both `private.plug_request_id` AND `assigns.request_id`
so it works regardless of which knob is set.

### 3. `OpenApiSpex.Plug.PutApiSpec` + `Paths.from_router/1` returns EMPTY paths unless every route declares `operation :foo, spec: ...`

The naive approach — call `Paths.from_router(Bg.ApiWeb.Router)` and
expect the spec to list every route — fails silently with `paths: %{}`.
The router's `__routes__()` carries the path + verb, but
`Paths.from_router/1` only emits a `PathItem` for routes that have an
`operation :foo, spec: Bg.ApiWeb.Spec.<...>Operation.Index` annotation
on them. Without that annotation, the route is in the router but NOT
in the spec.

If you have ~5 routes, the cleaner pattern is to **hand-build the
Paths map** in your `Bg.ApiWeb.Spec` module. The operation structs
(`OpenApiSpex.Operation`, `OpenApiSpex.Response`, `OpenApiSpex.Parameter`,
`OpenApiSpex.RequestBody`, `OpenApiSpex.MediaType`) are explicit but
unremarkable — `description`, `tags`, `operationId`, `responses: %{200
=> %Response{description: "..."}}`. No `OpenApiSpex.resolve_schema_modules()`
needed because the operations don't reference schema modules.

The router trick: the `OpenApiSpex.Plug.RenderSpec` and `SwaggerUI` modules
live in `OpenApiSpex.Plug.*` and CANNOT be declared inside a controller
scope (the scope alias would prepend `Bg.ApiWeb.Controllers.Api.V1.` and
break the lookup). Mount them in a separate `scope "/api/v1" do` WITHOUT
an alias. The same constraint applies to any out-of-scope module you
declare as a route handler.

### 4. The spec envelope is a pure function on `Bg.ApiWeb.RenderError`

The envelope from `04-API-SURFACE.md`:

```json
{
  "errors": [{"code": "...", "status": "...", "title": "...", "detail": "...", "source": {"pointer": "..."}}],
  "meta": {"request_id": "..."}
}
```

The clean shape is a pure function — `render_error/1` takes a map with
`:code`, `:detail`, optional `:title`, `:pointer`, `:status_override`,
`:conn` (for `request_id`), returns the envelope. The controller / plug
is responsible for `send_resp/2` + `Jason.encode!(body)`. No side effects
in the renderer means unit testing is one line per shape.

The closed-set of codes lives in `Bg.Api.Errors` (a single map keyed
by atom). The `lookup/1` function returns `%{status: int, title: str}` —
the renderer pulls both. `status_for/1` returns the HTTP status (with
500 as the fail-safe for unknown codes). `to_string/1` converts atom
codes to wire strings — `nil` for unknown codes so a misuse surfaces
as an internal error, not a silently-wrong code.

Phoenix's `render_errors` config (`config :bg_api, Bg.ApiWeb.Endpoint,
render_errors: [formats: [json: Bg.ApiWeb.ErrorJSON], layout: false]`)
calls `Bg.ApiWeb.ErrorJSON.render/2` for every 4xx/5xx raised by a
controller. The shape there is the same `Bg.ApiWeb.RenderError` function
underneath, just with the `NNN.json` template → closed-set code mapping
baked in.

### 5. The `Bg.ApiWeb.ApiV1ContractTest` lock file — 5 assertions + 2 anchored verify-by-revert targets

The pattern (one file, structured in five `describe` blocks + two more
for the verify-by-revert anchors):

1. **Bearer-auth gate** — 4 tests: missing header, malformed,
   garbage, revoked. Each asserts `status: 401` + envelope code
   `invalid_token` + `meta.request_id` is a binary.
2. **Scope enforcement** — 1 test: caller with `read:tasks` (not
   `delete:api_token`) DELETEing a token → `status: 403` + code
   `insufficient_scope`.
3. **Cross-tenant 404** — 2 tests: org-A owner with `delete:api_token`
   DELETEing org-B's token → `status: 404` + code `not_found` + the
   body does NOT leak the token id or org id.
4. **Error envelope shape** — 5 tests: every 4xx (401/403/404/422) +
   a closed-set sanity check that iterates `Bg.Api.Errors.all_codes()`
   and asserts every wire-form string is a known code.
5. **OpenAPI spec generation** — 5 tests: spec served at
   `/api/v1/openapi.json`, every `/api/v1/*` route listed in `paths`,
   `bearerAuth` security scheme present, global security defaults to
   `bearerAuth`, direct `Bg.ApiWeb.Spec.spec/0` access returns the
   same content.

Plus two **verify-by-revert anchors** in their own `describe` blocks:
each comment documents the exact `git checkout / sed` recipe that flips
the test RED, AND the test asserts the SPEC behavior (re-running the
same GREEN assertion). The anchor is the regression test that the
verify-by-revert protocol runs against.

### 6. Two-hash migration: nullable + no backfill

Adding `lookup_hash` to an existing `api_tokens` table:

```elixir
# migration
def change do
  alter table(:api_tokens) do
    add :lookup_hash, :string
  end
  create unique_index(:api_tokens, [:lookup_hash])
end
```

The column is nullable on existing rows. The bearer plug checks
`lookup_hash IS NULL` and returns `:invalid_token` — existing tokens
must be re-created. This is acceptable for a v1 launch because the UI
for tokens (Task 3.3) isn't shipped yet, so no users have existing
tokens to migrate. Document the no-backfill rule in the migration's
`@moduledoc` so the next session doesn't ask "why didn't we backfill?".

### 7. The cross-tenant 404 vs 403 distinction

Per `06-SECURITY.md` A1, cross-tenant lookups surface as `404`, not
`403`. The distinction is enforced in `Bg.Api.Auth.revoke_token/2`,
not in the controller:

```elixir
def revoke_token(%Scope{user: %User{id: user_id}}, token_id) do
  case Repo.get(ApiToken, token_id) do
    nil -> :not_found
    %ApiToken{created_by_user_id: ^user_id, revoked_at: nil} -> :ok + DB update
    %ApiToken{created_by_user_id: ^user_id} -> :ok  # idempotent on already-revoked
    %ApiToken{} -> :not_found  # cross-tenant: someone else's token
  end
end
```

The controller maps `:not_found` → `404`. The detail text is "Token not
found" — no token id, no org id, no leak. The contract test asserts
the body explicitly does NOT contain the target token id.

The `Bg.Authz.system_scope_for_org/1` helper (the system-scope for Oban
workers) does NOT apply here — bearer tokens are user-scoped, not
system-scoped. A borrows the `System_scope_for_org/1` would make the 404
correctly fail for legitimate same-org callers.

## The full module layout for the next session

```
apps/bg_api/
  lib/bg_api/
    errors.ex                          # closed-set of codes
    auth.ex                            # verify_token/1, create_token/4, revoke_token/2
  lib/bg_api_web/
    plugs/bearer_auth.ex               # the bearer plug
    render_error.ex                    # the spec envelope (pure function)
    spec.ex                            # OpenApiSpex.OpenApi behaviour
    controllers/error_json.ex          # Phoenix render_errors hook
    controllers/api/v1/
      health_controller.ex             # GET /api/v1/health (no auth)
      me_controller.ex                 # GET /api/v1/me
      auth/token_controller.ex         # POST/GET/DELETE /api/v1/auth/tokens
    router.ex                          # /api/v1 scope + PutApiSpec + RenderSpec + SwaggerUI
apps/bg_core/lib/bg_core/api/auth/api_token.ex      # +lookup_hash field
apps/bg_core/priv/repo/migrations/<date>_add_lookup_hash_to_api_tokens.exs
apps/bg_api/test/bg_api_web/api_v1_contract_test.exs  # the lock file
config/test.exs                                    # :api_token_lookup_secret fixed value
config/runtime.exs                                 # :api_token_lookup_secret env override
```

The contract test is the spec; the spec is the documentation; the
test asserts the contract on every run. Make breaking changes to the
test FIRST (RED), then the code (GREEN), then the docs (the rule from
the TDD skill).

## Open items deliberately deferred (the deviation bullet)

When shipping this skeleton, the `03-DATA-MODEL.md` § "Deviations from
the original draft" gets a bullet listing what's NOT in v1:

- **Resource endpoints** (`/projects/:pid/tasks`, `/tasks/:tid/comments`,
  etc.) — these are Phase-3 surface AFTER 3.3 ships (the token UI).
  Adding them now means a much larger spec + authz surface to lock.
  Defer to a Task 3.2.1 follow-up.
- **Idempotency-Key header** — Phase 4 surface. Note as deferred.
- **Hammer / rate-limiting** — separate task. The auth-gate is
  load-bearing; rate-limit gets a follow-up dispatch.
- **Pagination + filtering** — needs at least one resource endpoint
  to make sense. Defer to the resource-endpoint task.

The `lookup_hash` schema addition IS a deviation (it's a new column
beyond the Phase-1.2 spec) — it gets its own bullet, not bundled with
the surface deferments.

## What the spec-lock test file looks like

The exact recipe for the lock file:

```elixir
defmodule Bg.ApiWeb.ApiV1ContractTest do
  use Bg.ApiWeb.ConnCase, async: false  # serial — cross-pipeline contention possible

  # 5 assertions + 2 verify-by-revert anchors, each in its own describe
  describe "assertion 1: bearer-token auth gate" do ... end
  describe "assertion 2: scope enforcement on token revoke" do ... end
  describe "assertion 3: cross-tenant safety (404, not 403, per A1)" do ... end
  describe "assertion 4: error envelope shape (closed-set codes + request_id)" do ... end
  describe "assertion 5: OpenAPI spec generation" do ... end
  describe "verify-by-revert anchor 1: route → spec" do ... end
  describe "verify-by-revert anchor 2: assert_can! → 403" do ... end

  # Helper: asserts the envelope shape + closed-set code + request_id
  defp assert_errors_shape(body, expected_code, expected_status) do
    assert is_list(body["errors"])
    assert length(body["errors"]) >= 1
    assert is_map(body["meta"])
    assert is_binary(body["meta"]["request_id"])
    [first | _] = body["errors"]
    assert first["code"] == Bg.Api.Errors.to_string(expected_code)
    assert first["status"] == expected_status
    assert is_binary(first["title"])
    assert is_binary(first["detail"])
  end
end
```

The `title_for/2` and `to_string/1` calls mean the closed-set is the
SINGLE source of truth — adding a new code to `Bg.Api.Errors` is the
only change needed to wire it into the contract test.
