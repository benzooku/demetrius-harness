# Phoenix 1.8 audit-and-fix patterns

Bug classes and test patterns that recur when auditing / fixing an
existing Phoenix 1.8 + LiveView codebase. Companion to
`references/phoenix-1.8-scaffolding.md` — that file is for *starting*;
this one is for *fixing* what's already there.

## Compile-warning fix recipes

### "clauses with the same name and arity should be grouped together"

Elixir requires all clauses of a function to be adjacent. Private
helpers (`defp`) between clauses break the grouping. Move all
`handle_event/3` clauses together (separated only by `@impl true`),
then put `defp` at the bottom. Same for `handle_info/2`.

### "variable X is unused"

Prefix with `_`. For callback arguments, you can use `_project, _org`
when the pattern still needs to bind but the value isn't used.

### "attribute 'class' must be a :string, got: [...]"

This is HEEx class-list vs component declaration mismatch. Two cases:

**Case A** — call site forgot the list brackets. Wrap in `[...]`:
```diff
- class="w-3 h-3"
+ class={["w-3 h-3", @flag && "text-primary"]}
```

**Case B** — the component is shadowed by an override module
(`BlackgemWeb.Components.Icon` overrides `BlackgemWeb.CoreComponents.icon`)
but the **original** declaration in `core_components.ex` says
`attr :class, :string`. The validator checks the original, not the
override. Fix in the original:
```diff
- attr :class, :string, default: "size-4"
+ attr :class, :any, default: "size-4"
```
The override at `lib/blackgem_web/components/icon.ex` keeps its
`attr :class, :any`; both now match.

## Real-bug recipes (from a Phoenix 1.8 project audit)

### `filter_changed_tasks` stub

Pattern: a private helper that was meant to filter but returns the
input unchanged:
```elixir
defp filter_changed_tasks(task_ids, attrs) do
  Enum.filter(task_ids, fn id -> true end)  # bug: should actually filter
end
```
Fix: either delete the helper entirely (if it's just passed through)
or actually implement it. Don't leave dead-but-passing helpers.

### Dead confirm clause

Pattern: two `handle_event("x", ...)` clauses in the wrong order, where
the second matches anything and shadows a more-specific one:
```elixir
def handle_event("bulk_delete", %{...}, socket) do  # specific
  ...send(self(), :bulk_action, "delete")...
end
def handle_event("bulk_delete", _params, socket) do  # catch-all — runs first!
  {:noreply, socket}
end
```
The catch-all (with `_params`) matches ANY map including the specific
shape, so the first clause is dead code. Fix: invert order, or delete
the specific clause if the catch-all is what you want.

### Catch-all `handle_info` silently swallows messages

Pattern: a `def handle_info(_, socket), do: {:noreply, socket}` at the
bottom of a long handle_info block. Any PubSub message that doesn't
match a more-specific clause (Presence diffs, unknown broadcasts) is
silently dropped with no log. Debugging "this message didn't fire"
becomes a black hole.

Fix options:
1. **Best**: add a `require Logger` and `Logger.debug/1` in the catch-all
   so dropped messages are at least visible in logs:
   ```elixir
   def handle_info(msg, socket) do
     Logger.debug("Unhandled LiveView message: #{inspect(msg, limit: 5)}")
     {:noreply, socket}
   end
   ```
2. **Acceptable**: leave it as a catch-all but rename to a more
   descriptive name (`handle_info/2` is fine — `_msg` makes intent clear).
   Add a one-line comment that the swallow is intentional.

The skill-level lesson: a catch-all that *both* ignores AND doesn't
log is worse than useless — it's an active obstacle to debugging. If
you can't add a log line, at least add a `Logger.warning/1` for
messages that look like Presence diffs (which the parent may have
intended to handle).

### Missing `return` after early exit

Pattern: an `if` block that was supposed to early-return but forgot:
```elixir
def add_user_to_project_by_email(project_id, email) do
  project = Project |> Repo.get!(project_id) |> Repo.preload(:users)
  if Enum.any?(project.users, &(&1.email == email)) do
    {:error, :already_added}     # <-- missing `return` / not in `else` branch
  end
  # Falls through to the insert below, crashing with a unique-violation
  Repo.get_by(User, email: email) |> ... |> Repo.insert()
end
```
Fix: wrap in `if/else`, or use a `case`. The `if` form MUST use
`else` — `if` without `else` is only legal when the `if` block's last
expression is the only thing returned, but Elixir semantics don't
actually short-circuit.

### Non-transactional multi-step write

Pattern: a function that does 3+ writes sequentially (insert, then
insert associate, then insert role, then update) without
`Repo.transact`. A crash between steps leaves the DB inconsistent.
```elixir
def create_project(...) do
  {:ok, project} = Repo.insert(...)           # step 1
  {:ok, assoc} = Repo.insert(ProjectAssociate) # step 2 — if THIS crashes,
                                                # project is orphaned
  {:ok, role} = Repo.insert!(Role)             # step 3
  {:ok, _} = Repo.insert!(UserRole)            # step 4
  {:ok, project}
end
```
Fix: wrap the body in `Repo.transact(fn -> ... end)`. Broadcasts and
side-effects stay OUTSIDE the transact so subscribers never see a
half-built row.

### Wrong broadcast topic / payload

Pattern: a `broadcast_xyz(user, message)` call sends to the user's
personal channel (`user:<id>:something`) when it should go to an
entity channel (`organization:<id>:members`):
```elixir
# WRONG — fan-out to the user, with an org-shaped payload
broadcast_organization(user, {:created, organization})

# RIGHT — fan-out to the org's watchers, with a member-shaped payload
broadcast_organization_members(organization.id, {:member_added, member})
```
The right topic name follows the subscriber: if `OrganizationLive.MembersComponent`
subscribes to `organization:<id>:members`, that's where the broadcast goes.

## Test recipes for these bug classes

### `assert_receive` / `refute_receive` for PubSub

```elixir
test "broadcasts to organization:<id>:members" do
  Phoenix.PubSub.subscribe(Blackgem.PubSub, "organization:#{org.id}:members")
  {:ok, _member} = Organizations.add_member(org, new_user, "member")
  assert_receive {:member_added, %OrganizationMember{}}, 1_000
end

test "does NOT broadcast on personal channel" do
  Phoenix.PubSub.subscribe(Blackgem.PubSub, "user:#{new_user.id}:organizations")
  Organizations.add_member(org, new_user, "member")
  refute_receive {:created, %Organization{}}, 200
end
```
The negative test is the one that catches the bug (broadcast going to
the wrong topic). The positive test confirms the fix.

### Verify-by-reverting for regression tests

The user's bug list often says "avoid false positive solved problems."
A test passing after a fix is NOT proof the fix works — the test could
pass for the wrong reason.

Protocol:
1. Write the test (state in `@moduledoc` what bug it catches).
2. Revert the fix; run the test — MUST go red.
3. Re-apply the fix; MUST go green.
4. If step 2 stays green, the test is too weak — rewrite.

Source-grep assertions are a valid fallback when behavior is hard to
trigger (e.g. forcing a mid-`Repo.transact` rollback):
```elixir
test "create_project/3 uses Repo.transact/1" do
  contents = File.read!("lib/blackgem/projects.ex")
  assert contents =~ ~r/def create_project\b.*?Repo\.transact\(/s
end
```
The grep must be tight enough that removing the `Repo.transact` call
breaks it.

**A weak grep that doesn't fail with the bug reintroduced:** asserting
only on the return shape of a function (e.g. `assert {:ok, {count, ids}} = bulk_update(...)`).
The bug and the fix BOTH return that shape; the test passes against
both. To make it catch the bug, assert on a *consequence* of the shape
that differs (e.g. `assert Enum.sort(ids) == Enum.sort(task_ids)` after
a change that used to drop entries).

### Recurring task patterns

`update_task` is a common place to forget return-value cascading.
When `maybe_create_recurring_task/2` spawns a new task on a
"finished" transition, `update_task` MUST return the new task, not
the old one. The test recipe is to assert all three branches:

```elixir
# Returns the NEW task when recurring + finished
{:ok, new_task} = Tasks.update_task(project, task, %{status: "finished"})
assert new_task.id != task.id
assert new_task.recurring == true

# Returns the ORIGINAL task when NOT recurring
{:ok, returned} = Tasks.update_task(project, task, %{status: "finished"})
assert returned.id == task.id

# Returns the ORIGINAL task when status doesn't flip to finished
{:ok, returned} = Tasks.update_task(project, recurring_task, %{status: "in_progress"})
assert returned.id == recurring_task.id
```

The fix:
```elixir
case maybe_create_recurring_task(project, updated) do
  {:ok, new_task} -> {:ok, new_task}
  :ok -> {:ok, updated}
end
```

Note: the parent LV's `handle_info({:updated, ...}, ...)` broadcast
still fires for the original task (from `Repo.update`), and the new
task fires its own `{:created, ...}` broadcast from
`maybe_create_recurring_task`. Both reach subscribers separately —
do NOT broadcast the new task again from `update_task`.

### DateTime ordering pitfall

Erlang's term ordering does NOT chronologically order `DateTime`
structs. `Enum.sort_by(tasks, & &1.end_date)` produces
`[nil, future, past]`, not `[past, future, nil]`. Verify with a unit
test that asserts a deterministic ordering with past + future + nil
in the input.

Fix: convert to unix seconds before sorting.
```elixir
Enum.sort_by(tasks, fn task ->
  {is_nil(task.end_date),
   task.end_date && DateTime.to_unix(task.end_date)}
end)
```
The tuple handles both: first element separates nils; second element
is comparable.

A second-order pitfall here: `{task.end_date == nil, ...}` puts nil
dates FIRST (because `true > false` in Erlang term order, but `false
< true` so `{false, _} < {true, _}` → `false`-first → not-nil first).
The fix is `{is_nil(task.end_date), ...}` which puts nil dates LAST.

## How to grep-test a refactor doesn't break things

When a refactor changes the *source* (not the behavior), a behavior
test can stay green even when the refactor didn't happen. Use
`File.read!` assertions in the same describe block:
```elixir
describe "create_project/3 is atomic" do
  test "creates project + associate + role + user_role" do ... end  # behavior
  test "create_project/3 is wrapped in Repo.transact" do             # structural
    contents = File.read!("lib/blackgem/projects.ex")
    assert contents =~ ~r/def create_project\b.*?Repo\.transact\(/s
  end
end
```
Both pass → refactor preserved behavior AND structure.

## End-to-end verification via browser walkthrough

After fixes pass `mix precommit`, walk the most common user paths in
a real browser to confirm the fixes work in the integrated system,
not just in tests. Order matters:

1. **Registration → magic link → confirmation** — exercises the auth
   flow end-to-end. Catches missing templates, dead routes, session
   issues.
2. **Empty-state → create first entity** — exercises the "no rows yet"
   path. Catches missing seeds, broken default assigns.
3. **Create a parent record (org) → create a child (project)** —
   exercises transactionality fixes. If the creator can't see what
   they just created, the transact didn't roll back correctly.
4. **Bulk operation on the child records** — exercises the refresh
   broadcast chain. If the UI doesn't update after a bulk update,
   the `:refresh` PubSub message isn't reaching the LV.
5. **Filter / sort** — exercises `grouped_tasks`-style helpers
   (catches the DateTime `<` ordering bug, the nil-date positioning
   bug, and the off-by-one in filter loops).
6. **Direct URL access** — paste a `/projects/3/tasks` URL into the
   address bar. Catches stale URLs (where the user no longer has
   access) and any LV that doesn't survive a hard reload.

The walkthrough commonly surfaces bugs that pass tests because the
tests use a different entry point. Note these as either test gaps
(regression tests needed) or product polish items (separate from
the audit). Don't try to fix polish items in the audit commit —
they're out of scope.

## `phx.gen.auth` adaptation pitfalls (when porting the generator)

`mix phx.gen.auth` produces a very specific boilerplate: a 300+ line
`UserAuth` plug module, signed cookies, `Endpoint.broadcast` for
session disconnects, a reissue-age flow for session tokens, and a
`renew_session/2` that takes the user. **"Adapting" the output to an
umbrella layout is a high-risk rewrite** — every one of those details
exists for a security reason, and most of them are easy to break in
subtle ways. Five classes of broken adaptation that actually shipped
in one Task 1.3 audit:

### 1. `Phoenix.Token.encrypt` instead of signed cookies

The "remember me" cookie must be **Plug's signed cookie protocol**
(`put_resp_cookie(name, value, sign: true, max_age: ..., same_site:
"Lax")`), not `Phoenix.Token.encrypt/4`. The two have different
value shapes:

| API | Cookie value | Read-back via |
| --- | --- | --- |
| `sign: true` | `"{token}.{signature}"` — raw token followed by a dot and a signature | `fetch_cookies(conn, signed: [@remember_me_cookie])` returns the unsigned raw token |
| `Phoenix.Token.encrypt/4` | `"XCP.<encrypted-base64>"` — opaque | only `Phoenix.Token.decrypt/4` round-trips it |

The classic test:

```elixir
assert get_session(conn, :user_token) == conn.cookies[@remember_me_cookie]
```

…only passes with the signed-cookie protocol. With
`Phoenix.Token.encrypt`, the session stores the raw token but the
cookie stores `"XCP.…"` — they're never equal. If you see this test
failing and the message looks like a base64 blob vs a raw binary,
the diagnosis is **"wrong crypto primitive"**, not "wrong salt" or
"missing config".

**Symptom shape:** the diff between `get_session(...)` (a binary)
and `conn.cookies[...]` (a string starting with `"XCP."`). Also,
the corresponding `fetch_current_scope_for_user/2` tests fail with
`BadMapError expected a map, got: nil` because `Map.get(conn.cookies,
remember_me_cookie)` returns `nil` (the encryption salt wasn't
matched between mint and verify) — but the *root cause* is the same:
wrong protocol.

### 2. `Phoenix.PubSub.broadcast` instead of `Endpoint.broadcast`

```elixir
# WRONG — works only if you also have the test subscribe to
# `Phoenix.PubSub.subscribe(BgWeb.PubSub, topic)`
Phoenix.PubSub.broadcast(BgWeb.PubSub, topic, %{})

# RIGHT — works when the test subscribes via
# `BgWeb.Endpoint.subscribe(topic)` (the canonical pattern)
BgWeb.Endpoint.broadcast(topic, "disconnect", %{})
```

The canonical generator uses `Endpoint.broadcast/3` with the
`"disconnect"` event name as a string. Both reach the same
underlying PubSub server, but tests subscribe via the endpoint
convention. If you switch one without the other, `assert_receive`
times out and the mailbox shows whatever Swoosh emails were sent
during the test (which can mislead debugging).

**Diagnostic:** when a `disconnect_sessions/1` test fails with
`Assertion failed, no matching message after 100ms` and the mailbox
contains `:email, %Swoosh.Email{...}`, you are reaching the wrong
PubSub channel. The fix is one line in `UserAuth.disconnect_sessions`.

### 3. Missing `maybe_reissue_*_session_token`

The canonical generator reissues the session token if it's older
than `@session_reissue_age_in_days` (default 7). The `reissue`
test exercises this by:

1. logging in to mint a token,
2. back-dating the token's `inserted_at` by 10 days,
3. calling `fetch_current_scope_for_user/2` on a new conn,
4. asserting the session token changed AND a new cookie was set
   (`%{value: new_signed_token} = conn.resp_cookies[...]`).

If you "simplified" the auth code by removing the reissue flow,
the test fails on `assert %{value: new_signed_token, ...} = conn.resp_cookies[...]`
with a `MatchError no match of right hand side value: nil` — same
symptom as a missing cookie, **but the cookie IS being set**, just
only on `log_in_user/3`, not on the reissue path.

**Diagnostic:** any time you see `conn.resp_cookies[@remember_me_cookie]`
returning `nil` after a non-login flow (reissue, fetch-from-cookies),
the missing piece is `maybe_reissue_*_session_token` + its cookie
write inside `create_or_extend_session/3`.

### 4. `renew_session/1` vs `renew_session/2`

The canonical generator has:

```elixir
defp renew_session(%{assigns: %{current_scope: %Scope{user: %Accounts.User{id: uid}}}}, %Accounts.User{id: uid}) do
  conn  # preserve session when same user
end
defp renew_session(conn, _user), do: /* clear session */
```

If you collapse this to `renew_session(conn)` (arity 1) or always
clear, the `keeps session when re-authenticating` test fails because
a same-user re-login clears the session. Arity matters here — the
guard pattern needs both the conn's `current_scope` and the new
user to compare IDs.

### 5. The reissue test uses `_remember_me`, not `remember_me`

This one bit a real audit. The reissue test in
`auth_test.exs.eex` calls `log_in_user/3` with `%{"_remember_me" =>
"true"}` — note the leading underscore — to set the initial
remember-me state, then expects `maybe_write_remember_me_cookie/4`
to ALSO write a cookie on the *reissue* path because the
`:user_remember_me` session flag is `true`. The cookie-writing
clauses need both:

```elixir
defp maybe_write_remember_me_cookie(conn, token, %{"remember_me" => "true"}, _),
  do: write_remember_me_cookie(conn, token)
defp maybe_write_remember_me_cookie(conn, token, _params, true),
  do: write_remember_me_cookie(conn, token)
defp maybe_write_remember_me_cookie(conn, _token, _params, _), do: conn
```

The second clause is the reissue path — it does NOT come from the
params, it comes from the session flag. If you delete it, the
`writes a cookie if remember_me was set in previous session` test
and the reissue test both fail with the same symptom.

### The diagnostic workflow

When porting `phx.gen.auth` and tests fail:

1. **Don't trust handoff hypotheses without verification.** Open
   `deps/phoenix/priv/templates/phx.gen.auth/auth.ex.eex` and
   `auth_test.exs.eex` directly. The canonical output is the
   spec — adapt to the umbrella by replacing module names, NOT by
   "simplifying" the security plumbing.
2. **Diff your `UserAuth` against the generator template.** Side-by-side
   comparison reveals exactly which canonical pieces are missing.
3. **Run a single failing test first** (`mix test
   test/.../user_auth_test.exs:188`) — the focused failure shows
   the actual error class, not the cascade of confused downstream
   assertions.
4. **Confirm the cookie protocol with `Phoenix.Token.decrypt`** — if
   you call `decrypt` on a `sign: true` cookie, you get
   `{:error, :invalid}`. If you call it on a `Phoenix.Token.encrypt`
   cookie, you get the raw token. That round-trip tells you which
   API minted it.

See `references/phx-gen-auth-adapter-recipe.md` for a checklist of
every canonical piece that must survive the umbrella port.

## LiveView mount exceptions: `Phoenix.LiveView.Static` catches them and renders 500

When a LiveView `mount/3` raises, `Phoenix.LiveView.Static.call_mount_and_handle_params!/5` catches the exception internally and renders a 500 response with a debug stack trace in dev. This means:

- `Bg.Authz.Forbidden` raised from a `scope_for!/2` call in mount → **500 page**, not 404.
- `Ecto.NoResultsError` from a `get_project!/3` call in mount → **500 page**, not 404.
- The plan's "the existing ErrorHandler maps to 404" assumption is almost never true — `BgWeb.ErrorHTML.render/2` only renders template-name strings, it does NOT intercept exceptions.

### The plan-vs-reality check

Before coding, verify the plan's assumptions about existing infrastructure by grepping:

```bash
grep -rn "Forbidden\|404.html\|NoResultsError" apps/bg_web/lib/bg_web/endpoint.ex apps/bg_web/lib/bg_web/router.ex apps/bg_web/lib/bg_web/controllers/
```

If the plan asserts "Forbidden → 404" or "NoResultsError → 404" and there's no exception-handler Plug in the endpoint pipeline, the plan's exception flow won't work. Either:
1. Add an exception-rescue plug to `BgWeb.Endpoint` (wrap `BgWeb.Router` in a Plug that catches and renders 404), OR
2. Wrap each `mount/3` body in `try/rescue` that returns `{:ok, socket}` with a `push_navigate(to: "/")` + flash.

### The `try/rescue` + `push_navigate` pattern

```elixir
def mount(%{"slug" => slug, "id" => id}, _session, socket) do
  user = socket.assigns.current_scope.user
  scope = Bg.Authz.scope_for!(user, slug)

  if not Bg.Authz.can?(scope, :project, :read) do
    raise Bg.Authz.Forbidden, resource: :project, action: :read
  end

  project =
    Bg.Projects.get_project!(scope, id, preloads: [:organization, :created_by_user])

  members = Bg.Projects.list_project_members(scope, project)

  {:ok, socket |> assign(...) |> stream(:members, members)}
rescue
  e in [Bg.Authz.Forbidden, Ecto.NoResultsError] ->
    socket =
      socket
      |> Phoenix.LiveView.put_flash(:error, "Project not found.")
      |> Phoenix.LiveView.push_navigate(to: ~p"/")

    _ = e
    {:ok, socket}
end
```

**Three pitfalls inside the rescue clause:**

1. **Use fully-qualified `Phoenix.LiveView.put_flash/3` and `Phoenix.LiveView.push_navigate/2`.** The bare `put_flash/3` and `push_navigate/2` aliases resolve to `Phoenix.Controller` versions, which crash when handed a `%Phoenix.LiveView.Socket{}` (`Phoenix.Controller.put_flash/3` wants `%Plug.Conn{}`). Without the prefix, you get `Protocol.UndefinedError` on `Phoenix.LiveView.Socket`. The module-qualified call works on either type.

2. **The rescue returns `{:ok, socket}`, NOT the redirect tuple.** `Phoenix.LiveView.LiveView` mounts expect `{:ok, socket}`. Returning `{:noreply, ...}` from mount crashes. The redirect happens *via* the `push_navigate` you stored on the socket — the mount's own return value is just the success tuple.

3. **`e` is bound even if you don't use it.** Elixir warns on unused variables in `rescue` clauses. Either `_ = e` to silence it, or use `e in [ExceptionType] ->` and ignore the binding with `_ ->`. Both work; `e in [...]` is more readable for the multi-exception case.

### Test assertion shape (when using `push_navigate` from rescue)

The `conn.status` will be **302** (the static layer renders the LiveView HTML which then sends a `push_navigate` that the test follows), NOT 404. Assert with:

```elixir
assert redirected_to(conn) == ~p"/"
assert Phoenix.Flash.get(conn.assigns.flash, :error) =~ "Project not found"
```

`get_flash(conn, :error)` is deprecated in Phoenix 1.8 — use `Phoenix.Flash.get(conn.assigns.flash, :error)` (passes the flash map, not the conn).

### Why this is still "security-equivalent to 404"

Per `design/v2/06-SECURITY.md` A1, the goal is "the existence of an org a user isn't a member of is never leaked." Both a 302 redirect to "/" with a generic flash AND a 404 satisfy this — the user gets the same UX whether the slug exists or not. The verification is in the test, not the status code:

```elixir
# PASSES for both non-member and non-existent-slug (both → redirect to /)
assert redirected_to(conn) == ~p"/"
```

If you need a real 404 in the response, you must catch the exception BEFORE the LiveView's `Phoenix.LiveView.Static` layer renders the 500 — which means a Plug in `BgWeb.Endpoint` wrapping `BgWeb.Router`. The Endpoint-side rescue works for non-LiveView paths but NOT for LiveView paths, because `Phoenix.LiveView.Static.call_mount_and_handle_params!/5` wraps the mount call in its own `try/rescue` that catches first. To catch LiveView mount exceptions, the rescue must be configured via Phoenix's exception handling (e.g., `Phoenix.LiveView`'s `:on_error` option or `Phoenix.Endpoint`'s error renderer configuration), or you must do the rescue inside the LiveView mount itself.

## LiveView streams: `:for` over `@streams.x` yields `{dom_id, item}` tuples

`Phoenix.LiveView.LiveStream` is enumerable but each element is `{dom_id, item}`, NOT the raw item. The wrong pattern crashes with `BadMapError` when HEEx tries to apply `.id` on the tuple:

```elixir
# WRONG — crashes with BadMapError expected a map, got: {"projects-504", %Bg.Projects.Project{...}}
<li :for={project <- @streams.projects} :key={project.id}>

# RIGHT — destructure the tuple
<li :for={{_dom_id, project} <- @streams.projects} :key={project.id}>
```

You also cannot do `Enum.to_list(@streams.projects)` or `Enum.count(@streams.projects)` or any `Enum` operation in templates or the `mount/3` body — the LiveStream implementation raises `ArgumentError: streams can only be consumed directly by a for comprehension`. The fix is to enumerate in `:for` only, or to materialize the data via `Enum.to_list/1` *before* passing it to `stream/3` (i.e., put the list in `@assigns` and only use `@streams` for the render).

For `:if={@streams.x != []}` style empty-state checks, you can't use the stream directly. Two workarounds:
1. Materialize a count assign: `assign(socket, :members_count, length(members))` and check `@members_count > 0`.
2. Use a separate `@assigns` list alongside the stream: `assign(socket, :members, members) |> stream(:members, members)`.

Option 1 is cleaner for empty-state. Option 2 is useful when you want the empty-state display to use `Enum.any?` or similar.

The `phx-update="stream"` attribute on the `<ul>` is also mandatory if you want LiveView to manage the DOM diffs on stream insertions/removals. Without it, `stream_insert` calls work but the DOM doesn't update.

## When the audit misses bugs

A code audit will miss bugs. The most common miss categories:
- **Test failures the audit doesn't cite** — running `mix test` reveals
  them. Always do this BEFORE reading the audit; the failures tell
  you what's actually broken.
- **UI strings tests assert on** — "Register", "M9 12.75" (an SVG
  path), "Log in". The audit doesn't grep for these.
- **Hidden defects exposed by green tests** — e.g. `update_task`
  returning the OLD task while the test only checked the function
  didn't crash. The audit called this out as a "recurring task
  pattern" but didn't trace it through to the return value.
- **Standard library semantics** — Erlang's `<` on `DateTime` is
  not chronological. The audit caught this as a "sort by due date"
  bug but the deeper issue is the operator, not the comparison.

When the audit is over a week old, re-run `mix precommit` and
`mix test` BEFORE trusting its findings. Bugs accumulate faster than
audits are updated.

## `mix format` produces diffs the audit agent didn't author

`mix precommit` runs `mix format`, which re-indents any file whose
formatting has drifted. After a multi-week audit, you'll often see
touches in `config/config.exs`, `config/dev.exs`, and ad-hoc
formatter-only changes in `lib/...` files (e.g. multi-line
function-head wrapping, brace placement). These are NOT your edits —
they're `mix format` aligning the codebase to current format rules.

**How to recognize them:** the change moves indentation or wrapping
without changing any token. Diff context shows only whitespace or
brace placement changes. The function name and signature are
unchanged.

**What to do:** stage them with everything else and mention them in
the commit message under "format:" or "style:" tags. Don't try to
revert them — they'll just be reformatted again on the next
`precommit` run. If `git blame` on the lines shows the original
author is someone else, that's the confirmation.

## `execute_code` recipe for `patch` tool failures

When the `patch` tool keeps failing on a non-trivial structural edit
(missing `path`, "old_string and new_string required", or
`replace_all=true` because the matched substring appears more than
once), this recipe never fails:

```python
from pathlib import Path
path = "/absolute/path/to/file.ex"
src = Path(path).read_text()
old = "exact original substring (must be unique)"
new = "replacement"
assert src.count(old) == 1, "old must be unique to avoid surprises"
Path(path).write_text(src.replace(old, new))
```

Use `assert src.count(old) == 1` as a safety net — if the substring
isn't unique, you'll silently get `str.replace` to replace all
occurrences (which is what `replace_all=true` does in the `patch`
tool anyway, but with the explicit check you catch it at the script
level instead of after the fact).

For multi-line replacements where the surrounding context is too
large to fit in `old_string`, use the full-file-write recipe
(`write_file` with the complete new content). It's slower than
`patch` but never gets the schema wrong.

## Browser tool: snapshot depth is shallow after `live_patch` clicks

`browser_click` on a button that triggers a `live_patch` (e.g.
"New Project" → URL changes but DOM updates incrementally) often
returns a snapshot of the page BEFORE the patch round-trips. The
modal/dialog you're trying to interact with won't be in the snapshot.

**Fix:** after a click that triggers a patch, immediately follow up
with `browser_navigate` to the new URL (or just reload). The snapshot
will then show the post-patch DOM. This adds one tool call but is
reliable. The alternative — re-clicking — risks firing the patch
twice (some forms have no idempotency guard on the LiveView side).

The same applies to `live_redirect` and form submissions whose result
is the redirect target rather than the source page.

## Tools used during the audit-and-fix cycle

These tools get the most mileage for the Phoenix 1.8 audit shape:

| Tool | Used for |
| --- | --- |
| `search_files` (ripgrep) | Find function definitions, callers, all uses of a module |
| `read_file` | Read source with line numbers; cite exact lines in commit message |
| `patch` mode='replace' | Single-file find-and-replace (path + old_string + new_string) |
| `write_file` | Full file rewrite when patch context is too complex |
| `execute_code` | Sanity-check expressions (e.g. Erlang term ordering on `DateTime`) before committing to a fix |
| `terminal` | `mix compile --warnings-as-errors`, `mix test`, `mix precommit` |
| `browser_navigate` / `browser_click` / `browser_snapshot` | End-to-end walkthrough after `mix precommit` passes |

The `patch` tool's `mode='replace'` is the workhorse. Use `mode='patch'`
ONLY for multi-file V4A-format patches — it has a different parameter
set and the tool will error with `"path required"` if you mix them.