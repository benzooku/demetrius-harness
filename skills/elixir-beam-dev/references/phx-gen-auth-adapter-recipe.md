# `phx.gen.auth` adapter recipe — checklist for umbrella ports

When porting `phx.gen.auth` output to a multi-app umbrella layout,
the temptation is to "simplify" the auth module. **Don't.** Every
piece of the canonical 300-line `UserAuth` exists for a security
reason, and tests in `auth_test.exs.eex` will fail in confusing ways
if any piece is missing or substituted.

This checklist enumerates the canonical pieces that MUST survive the
port. For the symptom-by-symptom diagnosis of what breaks when a
piece is missing, see
`references/phoenix-1.8-audit-patterns.md` § "phx.gen.auth adaptation
pitfalls".

## Source of truth

```
deps/phoenix/priv/templates/phx.gen.auth/
├── auth.ex.eex                    # The UserAuth module
├── auth_test.exs.eex              # The tests
├── session_controller.ex.eex      # login/logout/update-password
├── session_controller_test.exs.eex
├── conn_case.exs.eex              # log_in_user/2, register_and_log_in_user/1
├── context_fixtures_functions.ex.eex
├── context_functions.ex.eex       # The Accounts context functions
├── schema.ex.eex                  # The User schema (BG.User)
├── schema_token.ex.eex            # The UserToken schema
├── scope.ex.eex                   # The Scope struct
├── notifier.ex.eex                # UserNotifier (Swoosh emails)
├── registration_live.ex.eex       # /users/register LiveView
├── login_live.ex.eex              # /users/log-in LiveView
├── confirmation_live.ex.eex       # /users/log-in/:token LiveView
├── settings_live.ex.eex           # /users/settings LiveView
├── routes.ex.eex                  # The auth routes block
└── migration.ex.eex               # The users + users_tokens migration
```

When in doubt, diff your port against these files. The test files
in particular are the spec.

## Required pieces (none optional)

### Cookie protocol: `sign: true`, NOT `Phoenix.Token.encrypt`

```elixir
@remember_me_options [
  sign: true,                    # <-- critical
  max_age: @max_cookie_age_in_days * 24 * 60 * 60,
  same_site: "Lax"
]

defp write_remember_me_cookie(conn, token) do
  conn
  |> put_session(:user_remember_me, true)
  |> put_resp_cookie(@remember_me_cookie, token, @remember_me_options)
end

# On the read path:
defp ensure_user_token(conn) do
  if token = get_session(conn, :user_token) do
    {token, conn}
  else
    conn = fetch_cookies(conn, signed: [@remember_me_cookie])   # <-- critical
    if token = conn.cookies[@remember_me_cookie] do
      {token, conn |> put_token_in_session(token) |> put_session(:user_remember_me, true)}
    else
      nil
    end
  end
end
```

Do NOT use `Phoenix.Token.encrypt/4` here. The cookie value must
round-trip as the raw token, not as an opaque `"XCP.…"` blob.

### Broadcast channel: `Endpoint.broadcast`, NOT `Phoenix.PubSub.broadcast`

```elixir
def disconnect_sessions(tokens) do
  Enum.each(tokens, fn %{token: token} ->
    BgWeb.Endpoint.broadcast(user_session_topic(token), "disconnect", %{})   # <-- critical
  end)
end
```

The test subscribes via `BgWeb.Endpoint.subscribe(topic)`. If you
broadcast via `Phoenix.PubSub.broadcast(BgWeb.PubSub, topic, %{})`,
the message reaches the right PubSub server but on the wrong
channel from the test's perspective.

### Session token reissue flow

The reissue flow exists because canonical generators reissue a
session token after `@session_reissue_age_in_days` (default 7). If
you skip this, the `reissues a new token after a few days` test
fails.

```elixir
@session_reissue_age_in_days 7

def fetch_current_scope_for_user(conn, _opts) do
  with {token, conn} <- ensure_user_token(conn),
       {user, token_inserted_at} <- Accounts.get_user_by_session_token(token) do
    conn
    |> assign(:current_scope, Scope.for_user(user))
    |> maybe_reissue_user_session_token(user, token_inserted_at)
  else
    nil -> assign(conn, :current_scope, Scope.for_user(nil))
  end
end

defp maybe_reissue_user_session_token(conn, user, token_inserted_at) do
  token_age = DateTime.diff(DateTime.utc_now(:second), token_inserted_at, :day)
  if token_age >= @session_reissue_age_in_days do
    create_or_extend_session(conn, user, %{})   # reissues + rewrites cookie
  else
    conn
  end
end
```

### `renew_session/2` taking the user

```elixir
defp create_or_extend_session(conn, user, params) do
  token = Accounts.generate_user_session_token(user)
  remember_me = get_session(conn, :user_remember_me)
  conn
  |> renew_session(user)                          # <-- arity 2, takes user
  |> put_token_in_session(token)
  |> maybe_write_remember_me_cookie(token, params, remember_me)
end

defp renew_session(%{assigns: %{current_scope: %Scope{user: %Accounts.User{id: uid}}}}, %Accounts.User{id: uid}), do: conn
defp renew_session(conn, _user) do
  delete_csrf_token()
  conn
  |> configure_session(renew: true)
  |> clear_session()
end
```

The first clause preserves the session when the same user re-logs in
(avoids CSRF token churn for open tabs). The second clause clears
on a fresh login. Arity matters — arity 1 cannot match the guard.

### Both cookie-write clauses in `maybe_write_remember_me_cookie/4`

```elixir
defp maybe_write_remember_me_cookie(conn, token, %{"remember_me" => "true"}, _),
  do: write_remember_me_cookie(conn, token)
defp maybe_write_remember_me_cookie(conn, token, _params, true),         # <-- second clause required for reissue path
  do: write_remember_me_cookie(conn, token)
defp maybe_write_remember_me_cookie(conn, _token, _params, _), do: conn
```

The second clause is what makes the reissue flow write a cookie even
when params don't carry `remember_me` — because the
`:user_remember_me` session flag is still `true`.

### `require_authenticated_user/2` exists as a public function

`on_mount :require_authenticated` only works for LiveViews. For
controller-level guards, you need:

```elixir
def require_authenticated_user(conn, _opts) do
  if conn.assigns.current_scope && conn.assigns.current_scope.user do
    conn
  else
    conn
    |> put_flash(:error, "You must log in to access this page.")
    |> maybe_store_return_to()
    |> redirect(to: ~p"/users/log-in")
    |> halt()
  end
end
```

This is what `pipe_through [:require_authenticated_user]` resolves
to at request time (with `plug_init_mode: :runtime`).

## Module-naming substitutions only

When porting to an umbrella, the **only** changes to the canonical
output should be module-name substitutions:

| Canonical | Umbrella (example) |
| --- | --- |
| `MyApp.Accounts` | `Bg.Accounts` |
| `MyApp.Accounts.User` | `Bg.Accounts.User` |
| `MyApp.Accounts.UserToken` | `Bg.Accounts.UserToken` |
| `MyApp.Accounts.Scope` | `Bg.Accounts.Scope` |
| `MyApp.Accounts.UserNotifier` | `Bg.Accounts.UserNotifier` |
| `MyAppWeb.UserAuth` | `BgWeb.UserAuth` |
| `MyAppWeb.Endpoint` | `BgWeb.Endpoint` |
| `MyApp.Repo` | `Bg.Core.Repo` |
| `~p"/users/log-in"` | `~p"/users/log-in"` (same) |
| `users_sessions:<base64>` | `users_sessions:<base64>` (same) |

Anything beyond name substitutions is a smell.

## Things to NOT do

- **Don't** add a `remember_me_salt` config + `Application.put_env`
  runtime fallback. The canonical generator doesn't have one. It
  uses `sign: true`, which uses the endpoint's `secret_key_base`.
- **Don't** use `Phoenix.Token.encrypt/4` for the remember-me cookie.
  It works for the value lifecycle, but breaks the round-trip test
  (`get_session(conn, :user_token) == conn.cookies[...]`).
- **Don't** drop the reissue-age flow because "we don't need it yet".
  The test exercises it.
- **Don't** combine `renew_session/2` into a single-arity function.
  The same-user guard requires the second argument.
- **Don't** put auth code in `bg_core`. The entire `BgWeb.UserAuth`
  module belongs to `bg_web`. The data (User schema, UserToken
  schema, Accounts context, UserNotifier) belongs to `bg_core`. See
  `design/v2/01-PRINCIPLES.md` P1.

## Verification after the port

```bash
# 1. Compile clean
mix compile --warnings-as-errors

# 2. Run the full test suite — should be 0 failures
mix test

# 3. Verify the boundary is still intact
mix test apps/bg_core/test/bg_core/auth_boundary_test.exs

# 4. Verify-by-revert the boundary test (move a User schema to bg_web,
#    confirm test goes RED, move it back)
```

If any test in `apps/bg_web/test/bg_web/user_auth_test.exs` fails
with the symptoms in
`references/phoenix-1.8-audit-patterns.md` § 1-5, the canonical
piece is missing — diff against `deps/phoenix/priv/templates/phx.gen.auth/auth.ex.eex`.