# bg_web LiveView-adapter + cross-LV one-time data transfer

Architectural recipe that emerged on blackgem_v2 Task 3.3 (the API
tokens UI). Will recur for every bg_web ↔ bg_api ↔ bg_core
settings-page surface: webhook secrets, notification preferences,
API token rotate, etc. Companion to
`bearer-token-auth-contract.md` (which covers the bg_api
controllers); this file covers the bg_web UI surface that calls
the same context layer through an "adapter" module.

## 1. The "LiveView adapter" pattern (per 04-API-SURFACE.md)

`design/v2/04-API-SURFACE.md` § "What the LiveView adapter looks
like" defines the seam as:

> `Bg.Api.TasksAdapter` is a regular Elixir module that calls the
> same controller actions an external API client would.

In practice, the cleaner reading is "calls the same CONTEXT the
controllers call under the hood, bypassing HTTP" — not "mint
loopback credentials and call controllers over real HTTP." The
resolver from Task 3.3:

**Outcome**: `Bg.<X>Adapter` (in `apps/bg_web/lib/bg_web/api/`) is
a thin module that calls `Bg.<X>` context functions in `bg_core`
directly, with the user's `%Scope{}` plumbed through
`socket.assigns.current_scope` (already populated by the
`:require_authenticated_user` live_session).

**Why NOT over HTTP**:
- bg_web already depends on bg_core (the umbrella dep direction
  is fixed); going through bg_api would invert it.
- Issuing loopback credentials is a security foot-gun (signed
  header `X-Bg-Adapter-User`, per-boot secret, closed in
  production) — the same effects as "Admin can do anything"
  without any audit trail.
- The bg_api controllers are a thin wrapper over `Bg.Api.Auth` —
  the adapter already hits the same context code path. No HTTP
  == no bypass == same authorization surface.

**Adapter shape**:

```elixir
defmodule Bg.Api.TokensAdapter do
  alias Bg.Accounts.Scope
  alias Bg.Api.Auth
  alias Bg.Api.Auth.ApiToken

  @type token_view :: %{
          required(:id) => pos_integer() | nil,
          required(:name) => String.t(),
          required(:scopes) => [String.t()],
          required(:plaintext) => String.t() | nil,
          required(:revoked_at) => DateTime.t() | nil,
          required(:last_used_at) => DateTime.t() | nil,
          required(:expires_at) => DateTime.t() | nil,
          required(:created_at) => DateTime.t()
        }

  @spec list(Scope.t()) :: {:ok, [token_view()]} | {:error, term()}
  def list(%Scope{} = scope) do
    views =
      scope
      |> Auth.list_tokens()
      |> Enum.map(&build_view/1)
    {:ok, views}
  end

  @spec create(Scope.t(), %{name: String.t(), scopes: [String.t()]}) ::
          {:ok, token_view()} | {:error, term()}
  def create(%Scope{} = scope, attrs) do
    # Pre-validate the name BEFORE the call so empty names don't
    # reach the DB layer (which would surface as a not_null_violation
    # instead of the wire-format :validation_failed code).
    case attrs do
      %{name: name, scopes: scopes} ->
        opts = [expires_at: Map.get(attrs, :expires_at)]
        try do
          case Auth.create_token(scope, name, scopes, opts) do
            {:ok, %ApiToken{} = token, plaintext} ->
              {:ok, build_view(token, plaintext)}
            {:error, changeset} ->
              {:error, :validation_failed, changeset_error_detail(changeset)}
          end
        rescue
          Bg.Authz.Forbidden ->
            {:error, :insufficient_scope, "write:api_token required"}
        end
    end
  end

  @spec revoke(Scope.t(), pos_integer()) :: :ok | {:error, :not_found}
  def revoke(%Scope{} = scope, token_id) do
    case Auth.revoke_token(scope, token_id) do
      :ok -> :ok
      :not_found -> {:error, :not_found}
    end
  end

  defp build_view(%ApiToken{} = token, plaintext \\ nil) do
    public = Auth.public_view(token)
    Map.put(public, :plaintext, plaintext)
  end
end
```

**Adapter contract invariants** (the wire-format errors the LiveView
flashes MUST match the JSON API error codes):

- Returns `{:ok, view}` on success, NOT `{:ok, token, plaintext}`
  — the adapter reshapes the context's return so callers don't have
  to know about the schema struct shape.
- Validation failures map to `{:error, :validation_failed, detail}` —
  the same wire-code v1 controllers return. Check `Bg.Api.Errors`
  for the closed set (8 codes as of Task 3.2).
- Authorization rejections surface as
  `{:error, :insufficient_scope, "<verb>:<resource> required"}` —
  the same wire-code the bearer plug raises. The adapter rescues
  `Bg.Authz.Forbidden` (NOT the `Authz.assert_can!/3` raise) and
  reshapes it. v1 controllers do the same.
- No `bg_*` dependencies — the adapter is pure Elixir, no HEEx.

**Adapter tests** (12-15 minimum per adapter):
- happy paths for each function
- the empty-list / not-found paths surface the wire-format codes
  the LV flashes
- the cross-tenant lock is pinned (creating as user_a, listing as
  user_b does NOT leak)
- the authz gate is pinned (guest scope → `{:error, :insufficient_scope, _}`)
- the same-wire-code property: if `Bg.Api.Errors` evolves, the
  adapter's error tuple stays in lockstep

## 2. The cross-LV one-time data transfer problem

A common settings-page flow is "user submits form on one LV →
intermediate LV renders the one-time sensitive value (token plaintext,
webhook secret, generated password) → user confirms → LV GCs the
sensitive value → redirects to list page". The candidates:

| Transport | Why rejected |
| --- | --- |
| URL fragment (`?secret=...`) | leaks into browser history, copy-paste receipts, referrer headers |
| `Phoenix.Flash` with `:info` | root layout's `<.flash_group>` renders it as a toast — UI leak |
| `socket.assigns` across `push_navigate` | `push_navigate` kills the LV process — assigns are dropped |
| `push_patch` (same LV process) | URL still changes; same URL fragment risk |
| `connect_params` | opaque client payload, but the new LV mounts fresh and needs the data |

**Resolution**: tiny in-process `:ets` table (`MyApp.OneShotCache`)
keyed by a server-side random string. The form LV writes, the
display LV reads + acks (or the TTL drops the entry after 60s).

```elixir
defmodule BgWeb.PlaintextCache do
  @table :bg_web_plaintext_cache
  @ttl_ms :timer.seconds(60)

  # Boot-time initialization (idempotent). Call from Application.start/2.
  @spec ensure_table() :: {:ok, :ets.tid() | :existing}
  def ensure_table do
    case :ets.info(@table) do
      :undefined ->
        {:ok, :ets.new(@table, [:set, :public, :named_table, read_concurrency: true])}
      info when is_list(info) -> {:ok, :existing}
    end
  end

  @spec put(%{required(:plaintext) => String.t(), optional(any()) => any()}) ::
          {:ok, String.t()}
  def put(entry) when is_map(entry) do
    key = generate_key()
    expires_at = System.monotonic_time(:millisecond) + @ttl_ms
    stored =
      entry
      |> Map.put(:__expires_at, expires_at)
      |> Map.put(:cache_key, key)
    :true = :ets.insert_new(@table, {key, stored})
    {:ok, key}
  end

  # Idempotent read — the LV reads this from `mount/3`.
  @spec peek(String.t()) :: map() | nil
  def peek(key) when is_binary(key) do
    case :ets.lookup(@table, key) do
      [{^key, entry}] ->
        if entry[:__expires_at] > System.monotonic_time(:millisecond) do
          Map.delete(entry, :__expires_at)
        else
          nil
        end
      [] -> nil
    end
  end

  # Explicit GC — the display LV calls this from its "acknowledge"
  # event handler. The entry is also dropped by TTL on cache hit
  # expiry.
  @spec delete(String.t()) :: :ok | :error
  def delete(key) when is_binary(key) do
    case :ets.delete(@table, key) do
      true -> :ok
      false -> :error
    end
  end

  @spec clear() :: :ok
  def clear do
    case :ets.info(@table) do
      :undefined -> :ok
      _ -> :ets.delete_all_objects(@table)
    end
    :ok
  end

  defp generate_key, do: :crypto.strong_rand_bytes(32) |> Base.url_encode64(padding: false)
end
```

**Wire it into the application**:

```elixir
def start(_type, _args) do
  _ = BgWeb.PlaintextCache.ensure_table()
  children = [
    # ... other children ...
  ]
  Supervisor.start_link(children, opts)
end
```

No child spec needed — `:ets.new/2` returns the table-id, and the
table self-registers under `:named_table` for cross-process lookup.

**Public access rights (`:public` vs `:protected`)**: use
`:public`, even though it's slightly less defensive. The
`:protected` default means writes need the OWNING process — the
bg_web main process at boot. Tests run in DIFFERENT processes
(the test process). `:ets.insert` from the test process with
`:protected` access raises `ArgumentError: insufficient access
rights`. With `:public`, the cache is correct as long as you
trust the seeds (you do).

### 2a. The LV-twice-mount lifecycle trap

`Phoenix.LiveViewTest.live/2` (and real browsers via `live_socket`)
mount the target LV TWICE — once for the disconnected HTTP GET, once
for the connected WebSocket. The first `mount/3` reading the cache
DELETES the entry (a single-take-and-delete API would). The second
mount sees `nil` and incorrectly redirects away.

**Fix**: split the cache into `peek/1` (idempotent, used by
`mount/3`) + `delete/1` (explicit GC from the acknowledge handler).
The mount calls `peek/1` both times and sees the entry. The user
clicks "I have saved it" → the LV fires the `acknowledge` event →
the handler calls `delete/1`. TTL is the fallback for abandoned
sessions.

**Heuristic**: any short-lived one-shot transfer between two
LiveView routes needs `peek` + `delete` semantics, NOT
`take` semantics. Don't be clever and combine them.

### 2b. The URL shape

```
POST /users/settings/api-tokens/new    → push_navigate(/users/settings/api-tokens/saved?k=<key>)
GET  /users/settings/api-tokens/saved?k=<key>  → renders plaintext (one-time)
                                            → user clicks "I've saved it"
                                            → handle_event("acknowledge") → PlaintextCache.delete(key) → push_navigate(/users/settings/api-tokens)
```

The `:saved` URL is distinct from `:new` so:
- The form's POST-action URL doesn't collide with the saved view's
  GET-route.
- Browser refresh on `/saved?k=<key>` AFTER TTL expiry → cache miss
  → redirects to `/users/settings/api-tokens` with an error flash.

## 3. The Phoenix.HTML.Form without Ecto schema

The form for the New LV needs `field={@form[:name]}` etc. so
`<.input>` can render. There's no schema, just a plain data map.
Build the form struct directly:

```elixir
defp blank_form do
  %Phoenix.HTML.Form{
    source: {:token, nil},
    impl: Phoenix.HTML.FormData.Map,
    id: "token",
    name: "token",
    data: %{},
    errors: [],
    action: nil,
    hidden: [],
    params: %{"name" => "", "expiry" => ""},
    options: [method: "post"]
  }
end

defp build_form(attrs) do
  %Phoenix.HTML.Form{
    source: {:token, nil},
    impl: Phoenix.HTML.FormData.Map,
    id: "token",
    name: "token",
    data: %{},
    errors: [],
    action: :validate,
    hidden: [],
    params: %{"name" => attrs["name"] || "", "expiry" => attrs["expiry"] || ""},
    options: [method: "post"]
  }
end
```

Then `handle_event("save", %{"token" => attrs}, socket)` parses
the attrs map and pipes them to the adapter's `create/2`. The
adapter returns either `{:ok, view}` (succeed → cache + navigate)
or `{:error, code, detail}` (fail → re-render form with flash).

This avoids importing `Bg.<Context>.<Schema>.changeset/2` in
bg_web (the schema lives in `bg_core`, and bg_web must NOT depend
on it). The `Phoenix.HTML.FormData.Map` impl is what makes
`<.input field={@form[:name]}>` resolve against the
`params:` map.

## 4. The `bg_checkbox` multi-value pitfall

`bg_checkbox` (in `bg_components.ex`) hardcodes `value="true"` in
its internal `<input>` tag:

```elixir
<input
  type="checkbox"
  id={@id}
  name={@name}
  value="true"     # <-- HARDCODED
  checked={@checked}
  ...
/>
```

This means `bg_checkbox` is single-checkbox semantics only. It
CANNOT carry a multi-value picker like the API-token scope
multi-select (`token[scopes][]` with each `<input>` carrying a
different `value=`).

**Fix**: render the multi-value picker with raw HTML:

```heex
<%= for action <- actions do %>
  <label class="inline-flex items-center gap-2 text-sm text-ink">
    <input
      type="checkbox"
      name="token[scopes][]"
      id={"scope-#{resource}-#{action}"}
      value={PermissionKeys.db_key(resource, action)}
      class="size-4 rounded-sm border border-rule bg-paper focus-ring-accent"
    />
    <span>{action_label(action)}</span>
  </label>
<% end %>
```

This is the textbook HTML multi-checkbox pattern (`name="x[]"`
+ multiple `<input type="checkbox">` siblings with different
`value=` attributes). LiveView's `form/3` with `"scopes" => [...]`
parses them back into a list on submit.

**Don't submit a PR that just "adds `:value` to bg_checkbox"**
without also handling the `bg_checkbox_group/1` case (which is a
genuine new primitive). For now, the convention is to render raw
HTML for multi-value pickers and call this out in the deviation
log. Future follow-up: extend `bg_checkbox` to `:value` AND ship
`bg_checkbox_group/1` so notification preferences and role
permissions UIs can use it.

## 5. `import BgWeb.BgComponents` in legacy LiveViews

The task description adds `<.bg_link>` to `BgWeb.UserLive.Settings`
(which uses bare `use BgWeb, :live_view` from `phx.gen.auth`).
Bare `use BgWeb, :live_view` does NOT import `BgComponents`.
Compile error: undefined function bg_link/1.

**Fix**: add `import BgWeb.BgComponents` directly below the `use`:

```elixir
def BgWeb.UserLive.Settings do
  use BgWeb, :live_view
  import BgWeb.BgComponents

  on_mount {BgWeb.UserAuth, :require_sudo_mode}
  ...
end
```

The seven page-template macros (`use BgWeb, :list_page`, etc.)
ALREADY do the import internally. The bare `use :live_view` does
not. The difference exists because of the import-chain fix in Task
3.1 — the page-template macros inline the import + the
`@page_template` attribute to avoid the dropped-`__using__` chain.
Bare-`live_view` modules are an exception that needs explicit
imports. Confirmed 2026-08-13 on blackgem_v2 Task 3.3.

## 6. Per-row action buttons in `bg_table` with `bg_modal` confirmation

The "Revoke" button on the API tokens Index row needs to:
1. Capture the row's token id at click-time.
2. Show the confirmation modal.
3. Confirm-clicks → revoke via `TokensAdapter.revoke/2`.
4. Cancel-clicks → close the modal, no state change.

The shape:

```heex
<.bg_table id="api-tokens-table" rows={@tokens}>
  <:col :let={token} label="Name">{token.name}</:col>
  <:action :let={token}>
    <.bg_button
      :if={@can_delete && is_nil(token.revoked_at)}
      variant="danger"
      size="sm"
      phx-click="revoke_request"
      phx-value-id={token.id}
    >
      Revoke
    </.bg_button>
  </:action>
</.bg_table>

<.bg_modal :if={@revoke_target != nil} id="revoke-modal" title="Revoke this API token?" show>
  <p class="text-sm text-ink/80">Any client using this token will lose access immediately.</p>
  <:actions>
    <.bg_button variant="secondary" phx-click="revoke_cancel">Cancel</.bg_button>
    <.bg_button variant="danger" phx-click="revoke_confirm">Revoke token</.bg_button>
  </:actions>
</.bg_modal>
```

```elixir
def handle_event("revoke_request", %{"id" => id}, socket) do
  {:noreply, assign(socket, :revoke_target, String.to_integer(id))}
end

def handle_event("revoke_cancel", _params, socket) do
  {:noreply, assign(socket, :revoke_target, nil)}
end

def handle_event("close_modal", %{"id" => "revoke-modal"}, socket) do
  {:noreply, assign(socket, :revoke_target, nil)}
end

def handle_event("revoke_confirm", _params, socket) do
  scope = socket.assigns.scope
  id = socket.assigns.revoke_target
  case TokensAdapter.revoke(scope, id) do
    :ok ->
      {:noreply, socket
        |> assign(:revoke_target, nil)
        |> put_flash(:info, "API token revoked.")
        |> refresh_tokens(scope)}
    {:error, :not_found} ->
      {:noreply, socket
        |> assign(:revoke_target, nil)
        |> put_flash(:error, "Token could not be revoked.")
        |> refresh_tokens(scope)}
  end
end
```

**Three thing to notice**:

1. `phx-click="revoke_request" phx-value-id={token.id}` — the
   `phx-value-*` attrs become the `%{"id" => "<int>"}` map in
   the event payload. Use this for any per-row action.

2. **The button verb is the destructive verb** (UX rule 4
   forbids "OK / Cancel" or similar abstractions in destructive
   dialogs). Use "Revoke token", not "Confirm" or "OK".

3. **The close-X on `bg_modal`** fires `phx-click={JS.push("close_modal", value: %{id: @id})}` — the event name is `close_modal`
   (NOT `close_drawer` or similar). Always handle `close_modal`
   on the LV if you use `<.bg_modal>`.

## 7. `Phoenix.LiveViewTest.live/2` returns

`live/2` returns one of:
- `{:ok, view, html}` — successful mount, `html` is the rendered
  HTML for the disconnected render.
- `{:error, {:live_redirect, %{to: path, ...}}}` — mount called
  `push_navigate` (or the LV itself fired `redirect`); the test
  caller has to assert against `result` to see the redirect.
- `{:error, {:live_exception, exception}}` — mount crashed.

**There is NO `live_redirected_to/1` helper**. The redirection
target comes through the `{:error, {:live_redirect, %{to: path}}}`
tuple. Pattern match against it:

```elixir
result = view |> form(...) |> render_submit()
assert {:error, {:live_redirect, %{to: destination}}} = result
assert destination =~ ~s(/api-tokens/saved?k=)
```

This bites every LiveView test on the second try. Save the
MatchError from the first attempt.

## 8. LiveView test: `use BgWeb.ConnCase, async: false`

The TokenAdapter / token state can leak between tests via the
ETS cache. Use `async: false` and a `setup` block that clears
the cache:

```elixir
use BgWeb.ConnCase, async: false

alias BgWeb.PlaintextCache

setup do
  PlaintextCache.clear()
  :ok
end
```

Without this, a plaintext entry from a prior test could be
picked up by a later test whose `?k=` matches by accident (the
keys are 256-bit random so collisions are astronomically rare,
but the test should still be deterministic).

## 9. Where these patterns recur (next-surface checklist)

When the next settings-page surface lands (Webhook secret display,
Notification Preferences, API Token Rotate, etc.), the recipe
above is reusable verbatim. The divergence points:

- Webhook secrets: similar `peek + delete` for the reveal flow,
  plus a separate `Bg.Api.WebhooksAdapter` with `list/create/reveal/rotate/revoke`.
- Notification preferences: NOT one-time sensitive, so use plain
  `<.form>` with no cache; the adapter is just `Bg.Api.NotificationPrefsAdapter.list/upsert`.
- API Token Rotate (future): same New+Plaintext LV shape, but the
  rotation happens server-side and only the new plaintext is shown.
- Any "user configures a third-party integration" flow will
  re-use the multi-value checkbox pattern (notification channel
  pickers, integration scopes).

Captured 2026-08-13 on blackgem_v2 Task 3.3. Will recur.

## 10. LiveComponent pitfalls (Task 3.5 hard lessons)

Four traps bit hard when shipping the notification bell +
`/users/settings/notifications` LV. All are non-obvious and recur
for any `Phoenix.LiveComponent` mounted via `<.live_component>`.

### 10a. `mount/1` does NOT receive props — props arrive in `update/2`

`<.live_component>` props (`current_scope={@current_scope}`, etc.)
are **not** visible inside `mount/1`. The mount socket only carries
`flash`, `__changed__`, and `myself`. The props arrive in the
first `update/2` call.

Symptom: `mount/1` reads `socket.assigns.current_scope` and raises
`KeyError` (or returns `nil` if you guard for it). The bell then
renders empty until the parent's `handle_params` re-assigns the
scope AND triggers a re-render.

**Fix**: do the heavy lifting in `update/2`. Use `mount/1` only
for default assigns (`open?: false`, `unread_count: 0`, etc.):

```elixir
def mount(socket) do
  {:ok,
   socket
   |> assign(:open?, false)
   |> assign(:unread_count, 0)
   |> assign(:recent, [])
   |> assign(:current_scope, nil)}
end

def update(%{current_scope: %Scope{} = scope} = assigns, socket) do
  {:ok,
   socket
   |> assign(assigns)
   |> assign(:open?, socket.assigns[:open?] || false)
   |> assign(:unread_count, Adapter.unread_count_for_user(scope))
   |> assign(:recent, Adapter.recent_for_user(scope, scope.user.id))}
end

def update(assigns, socket), do: {:ok, assign(socket, assigns)}
```

The second `update/2` clause is the "disconnected render with
empty scope" fallback — important because the first disconnected
render happens before the parent LV resolves the membership.
Without it, the catchall clause tries to pattern-match on a Scope
that doesn't exist yet and either crashes or silently skips the
read.

### 10b. `handle_event/3` and `handle_params/3` callbacks

**Both** `handle_event/3` AND `handle_params/3` MUST return
`{:noreply, socket}` (or `{:reply, map, socket}`). They CANNOT
return `{:ok, socket}` — the compiler does not warn about this,
and the test runtime crashes with:

    ** (ArgumentError) invalid return from
       BgWeb.SomeLive.handle_event/3 callback.
       Expected one of:
           {:noreply, %Socket{}}
           {:reply, map, %Socket{}}
       Got: {:ok, #Phoenix.LiveView.Socket<...>}

I shipped two LVs that returned `{:ok, ...}` from both handlers
and lost ~30 minutes diagnosing. The temptation is strong because
`mount/3` DOES return `{:ok, socket}`. Don't be fooled — the
callback shapes are NOT uniform.

```elixir
# mount/3 — returns {:ok, socket}
def mount(_params, _session, socket), do: {:ok, assign(socket, ...)}

# handle_params/3 — returns {:noreply, socket}
def handle_params(_params, _url, socket), do: {:noreply, refresh(socket, scope)}

# handle_event/3 — returns {:noreply, socket}
def handle_event("save", _params, socket), do: {:noreply, put_flash(socket, :info, "saved")}
```

If your handler needs to call `refresh/1` (a private helper that
returns the socket), the return shape is `{:noreply, refresh(socket, scope)}`,
NOT `{:ok, refresh(socket, scope)}`.

### 10c. `phx-value-enabled={false}` is omitted by HEEx

When a checkbox toggle needs to send "the new state after this
click", the natural write is:

```heex
<input type="checkbox" phx-click="toggle" phx-value-enabled={not cell_enabled?(...)} />
```

But HEEx drops any attribute whose value is `false` (it's the
same rule that hides `:if={false}` blocks). The handler then
never receives an `"enabled"` key in the event payload, and the
clause `def handle_event("toggle", %{"enabled" => enabled_str}, ...)`
no longer matches.

**Fix**: encode the value as a string, not a boolean:

```heex
<input type="checkbox" phx-click="toggle" phx-value-enabled={toggle_to_value(...)} />
```

```elixir
# Always returns a string ("true" or "false") so the attribute
# always renders in the HTML.
defp toggle_to_value(prefs, kind, channel) do
  if cell_enabled?(prefs, kind, channel), do: "false", else: "true"
end
```

And in the handler, make `enabled` optional with `Map.get/2`
defaulting to "false", OR validate both `"true"` and `"false"`
explicitly in `safe_boolean/1`.

### 10d. `bg_list` is not slot-friendly — iterate raw `<div>`s instead

`bg_list` in `bg_components.ex` iterates `@item` (an attribute
list), NOT slot entries. Trying to use the slot pattern from
`bg_table` (`:item :for={n <- entries}`) silently renders the
wrapper but no rows.

```heex
<!-- DOES NOT WORK — slot entries aren't rendered -->
<.bg_list :if={@inbox.total > 0} id="notifications-inbox">
  <:item :for={n <- @inbox.entries}>
    <div>{n.label}</div>
  </:item>
</.bg_list>

<!-- USE THIS — raw <div :for> inside a manually-styled wrapper -->
<div :if={@inbox.total > 0} id="notifications-inbox"
     class="bg-paper border border-rule rounded-md divide-y divide-rule">
  <div :for={n <- @inbox.entries} class="px-4 py-3">
    <.link navigate={notification_path(n)}>{n.label}</.link>
  </div>
</div>
```

`bg_table` uses `<:col :let={...}>` slots and DOES work that way.
`bg_list` was never updated to accept slot entries — a
follow-up could either add a `<:item :let={...}>` slot to
`bg_list` or document that it's deprecated in favor of raw
`<div :for>` blocks. Until then, treat `bg_list` as a styling
helper for a `<div :for>` you write yourself.

### 10e. `render_component/2` does NOT work for LiveComponents

The `bg_components_test.exs` pattern of generating a tiny module
that wraps a HEEx template and calling `render_component/2` on it
ONLY works for function components. For `Phoenix.LiveComponent`
modules, `render_component/2` crashes with `ArgumentError` on the
first render because `@myself` (set by the parent LV during
mount) is missing.

**Fix**: mount the LiveComponent via a host LV using `live/2`:

```hextest
# DON'T — crashes on @myself
html = render_component(&NotificationBell.render/1, current_scope: scope)

# DO — mount via the host LV
{:ok, _view, html} = conn |> log_in_user(user) |> live(~p"/some/route")
```

The component's `update/2` runs naturally as part of the LV
mount lifecycle, and the rendered HTML includes the component's
output. This is the only reliable pattern for LiveComponent
tests.

Captured 2026-08-13 on blackgem_v2 Task 3.5.
