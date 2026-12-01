# Umbrella-context LiveView scaffold: the 12-commit rollout (Phase-2 contexts)

When a task asks for "basic LiveView pages (list/create/show/edit)
for every Phase-2 context" — typically `Bg.Tasks`, `Bg.Milestones`,
`Bg.Documents`, `Bg.Chat`, `Bg.Tags`, `Bg.TimeTracking`,
`Bg.SavedViews`, `Bg.ActivityLogs` — the rollout is mechanical but
the same set of decisions repeats for every context. Capture the
recipes so the next context is faster than the first.

Companion to `phoenix-1.8-audit-patterns.md` (which covers
compile-warning fixes, mount-exception rescue patterns, and the
catch-all `handle_info` pitfall). This file covers the
**scaffolding recipe** that emerges when you build 8+ contexts in
one batch.

## Route registration — must compile before any LiveView exists

`Phoenix.Router`'s `__checks__/0` macro verifies every `live`
target's module exists at compile time. Adding the 22 routes in
one commit (per the plan) produces warnings-as-errors because the
LiveView modules don't exist yet.

**Fix pattern**: ship stub modules in the same router commit —
one stub per route, each defining only the shape needed to satisfy
`__live__/0`:

```elixir
defmodule BgWeb.TaskLive.Index do
  use BgWeb, :live_view
  def mount(_params, _session, socket), do: {:ok, socket}
  def render(assigns), do: ~H"<div>stub</div>"
end
```

Subsequent per-context commits replace these stubs with the real
implementations. The stubs are not deleted as a separate commit —
each per-context commit deletes the stub for the modules it ships.

**Important**: do NOT name the stub file with a leading underscore
(`_route_stub.ex`). Elixir treats `_`-prefixed module names as
"module-undefined" and the stub doesn't actually resolve at compile
time. Put each stub under `live/<context>_live/<verb>.ex` from the
start.

## Per-context `*_attrs_changeset/1` + `*_attrs_changeset/2` in `bg_core`

The pattern from `Bg.Projects.project_attrs_changeset/1`: a public
attrs-only changeset that the New/Edit LiveView can call without
importing `Ecto.Changeset` directly (per
`design/v2/02-ARCHITECTURE.md` § "Forbidden imports outside `bg_core`").

For every new context:

```elixir
@spec <thing>_attrs_changeset(map()) :: Ecto.Changeset.t()
def <thing>_attrs_changeset(attrs) when is_map(attrs) do
  %<Thing>{}
  |> cast(attrs, [<list of form-castable fields>])
  |> validate_required([<user-facing required fields>])
  # domain-specific validates: length, inclusion, format
end

@spec <thing>_attrs_changeset(<Thing>.t(), map()) :: Ecto.Changeset.t()
def <thing>_attrs_changeset(%<Thing>{} = thing, attrs) when is_map(attrs) do
  thing
  |> cast(attrs, [<list of fields, NOT including :organization_id>])
  |> validate_required([<same>])
  # domain-specific validates
end
```

Then point `create_<thing>/2` and `update_<thing>/3` at the public
changeset (NOT the private permissive one). The Phase 2.2 contexts
shipped with permissive private changesets that don't validate
required fields — so an empty form submit crashed at the DB layer
with a `Postgrex.Error 23502 not_null_violation` instead of
re-rendering with validation errors.

**Critical: switch the create/update fns to the public changeset on
the SAME commit as the LiveView.** Otherwise form-level validation
errors don't fire and you get confusing DB-level failures in tests.

After switching, the private permissive `defp <thing>_changeset/1`
becomes unused → `--warnings-as-errors` will block the build. Delete
the arity-1 variant; keep the arity-2 (used by other internal
callers like `change_task_assignee/3` that intentionally skip
form-level validation).

### The `<thing>_attrs_changeset/1` vs `<thing>_attrs_changeset/2` cast-list parity pitfall

The map-based `*_attrs_changeset/1` (form entry point) and the
struct-based `*_attrs_changeset/2` (edit/update entry point) take
the **same attrs map** in callers — `Bg.<Context>.create_X/2`
atomizes the map and pipes to the arity-1, `Bg.<Context>.update_X/3`
atomizes and pipes to the arity-2. They MUST accept the same field
set, including background-only fields like `:completed_at`,
`:recurring_rule`, `:labels`, `:actual_hours`, `:start_date`,
`:reporter_user_id`. If the arity-1 has a NARROWER cast list
(typical: just the form-castable fields), `create_X/2` silently
drops the extra attrs, the row goes in with `nil` defaults, and
**workers that read those attrs (e.g. `Bg.Workers.RecurringTasks`,
which queries `where: not is_nil(t.recurring_rule)`) see nothing
and silently back out** — no error, no log, just no spawns.

The symptom lands in bg_core, not bg_web: the LiveView New form
submits, the row inserts, and the form thinks it succeeded. A
background test like `Bg.Workers.RecurringTasksTest` then goes
RED (`length(new_tasks) == 1` when the cron expects 2 — the
source task has `recurring_rule: nil`, so `tasks_to_spawn/0`
returns `[]`, no spawn, no activity log emit).

**Symmetric fix**: the two changesets must accept the same fields,
or callers like `create_X/2` need to `Ecto.Changeset.put_change/3`
the extra attrs explicitly after the public changeset runs. The
public-changeset symmetry is the cleaner pattern and matches what
`Bg.Projects.project_attrs_changeset/1` does.

**Verify after switching**: from the umbrella root, run
`mix test apps/bg_core/test/bg/<context>/` — the bg_core worker
test that exercises `create_<thing>/2` with the extra attrs is the
ground truth. If it stays green, the cast lists are aligned; if it
goes RED, the arity-1 cast list is too narrow.

This is the most common shape of "Task X.Y close-out: bg_core
failures from a previous LiveView rollout commit." Confirmed
2026-08-12 on blackgem_v2 Task 2.5 — commit `4ab69ba` rewrote
`Bg.Tasks.create_task/2` to use `task_attrs_changeset/1` with a
narrower cast list, breaking `Bg.Workers.RecurringTasksTest`
(`length(new_tasks) == 1` instead of `2`, `length(logs) == 0`
instead of `1`). Fix is one-line: add `:completed_at` and
`:recurring_rule` to the arity-1 cast list at
`apps/bg_core/lib/bg_core/tasks.ex:417–428`.

## Integer id casting in mount

URL path params come in as strings (`%{"id" => "528"}`). Most
`Bg.<Context>.get_<thing>!/2` functions take integer ids only and
match `when is_integer(id)` — passing the string raises
`FunctionClauseError`.

Apply `String.to_integer/1` in the mount, and put `ArgumentError` in
the rescue list alongside `Bg.Authz.Forbidden` and
`Ecto.NoResultsError`:

```elixir
def mount(%{"slug" => slug, "id" => id}, _session, socket) do
  ...
  task_id = String.to_integer(id)
  task = Bg.Tasks.get_task!(scope, task_id)
  ...
rescue
  e in [Bg.Authz.Forbidden, Ecto.NoResultsError, ArgumentError] ->
    socket
    |> put_flash(:error, "Task not found.")
    |> push_navigate(to: ~p"/")
    _ = e
    {:ok, socket}
end
```

**Don't try to be clever with `Ecto.Type.cast/2`** — `String.to_integer/1`
is faster, the failure mode is contained, and `ArgumentError` in the
rescue list is the canonical Phoenix 1.8 idiom. `Bg.Projects.get_project!/3`
already accepts string ids (it has both clauses) — don't add that
shape to other contexts; keep the integer-only signature and cast
at the LiveView boundary.

## `push_navigate` vs `redirect` in mount

In `mount/3`, the ONLY way to redirect is `push_navigate/2` on the
socket (the bare `redirect/2` from `Phoenix.Controller` works on
`%Plug.Conn{}`, not `%Phoenix.LiveView.Socket{}`). The mount's own
return value must be `{:ok, socket}` — `{:noreply, ...}` from a
mount crashes.

The redirect happens via `push_navigate/2` stored on the socket.
`connected?(socket)` does not affect this; even on the static
first-render pass, `push_navigate/2` produces a `<script>` tag in
the rendered HTML that the client-side LiveView JS picks up.

The `phoenix-1.8-audit-patterns.md` file covers the
`rescue [Bg.Authz.Forbidden, Ecto.NoResultsError]` pattern in
detail; this is the same shape with `ArgumentError` added.

## Cross-tenant test contract (every context)

For every Index/New/Show/Edit LiveView, three cross-tenant tests:

1. **Slug from a different org + caller is in another org** →
   redirect to `/` with flash "Organization not found." (or
   equivalent). Not 403, not 404. The 302 is the security boundary;
   per `06-SECURITY.md` A1, the goal is "existence is never leaked",
   and the 302-to-`/` shape does this regardless of whether the
   slug exists or the user is just not a member.

2. **Wrong slug (non-existent)** → same redirect. Same code path
   (`Bg.Authz.scope_for!/2` raises `Forbidden`); proves the slug
   seam is in place.

3. **Cross-tenant id** — for Show/Edit — caller in org B requests
   `id` belonging to org A. The context's `get_<thing>!/2` raises
   `Ecto.NoResultsError`; the rescue clause catches it and redirects
   to `/`. This is the stronger check (proves the bg_core filter
   `where: [organization_id: ^scope.organization.id]` is in place).

3 tests × 8 contexts ≈ 24 cross-tenant assertions. The
`TaskLive.Index` "hides tasks belonging to a different org" test is
the canonical example; copy the shape (build org A + project + task,
build org B, log in as user B, hit org A's URL, assert redirect +
`refute resp_body =~ "SECRET"`).

## LiveView body-format Safe escaping pitfall

`Ecto.Schema` `:map` fields (jsonb columns) cannot render through
`<.input>` even with `type="textarea"` because the default value
`%{}` is not `Phoenix.HTML.Safe`. The crash is
`Protocol.UndefinedError` from `Phoenix.HTML.Form.normalize_value/2`,
NOT from your template.

**Symptom**: the failing LiveView compiles fine but raises on first
render. The stacktrace ends at `core_components.ex:242` (the
`normalize_value/2` line).

**Fix**: omit `:map` jsonb fields from the form. They keep their DB
default (`%{}`) and aren't user-settable in Phase 2. Hit this on
`Bg.SavedViews.SavedView.filters` — drop the `<.input
field={@form[:filters]}>` line from both New and Edit.

## Forbidden-on-empty-submit test contract

When the changeset has `validate_required([:title, :status, ...])`,
`render_submit/2` with `title: ""` must re-render the form with
errors. If `create_task/2` uses a permissive private changeset
(Phase 2.2 default), the empty submit goes through to `Repo.insert`
and crashes with `Postgrex.Error 23502 not_null_violation` instead
of re-rendering.

**Always assert against the rendered HTML containing
"can't be blank"** (or the HTML-escaped form `can&#39;t be blank`).
The `render_submit/2` return value is `{:error, {:live_redirect,
_}}` only on success; on validation failure it's the HTML string.

## Multi-line HEEx class lists and the pitfall sequence

When adding UI affordances to an existing LiveView that the existing
tests cover, the existing tests will start failing with
"`<a class=...>` must be a :string, got: [...]" if the
`<.link>` declaration in `core_components.ex` is `:string` and the
new template passes a class list. Two cases:

1. Forgot the brackets: `class="w-3 h-3"` vs `class={["w-3 h-3", ...]}`.
2. The original `core_components.ex` says `attr :class, :string` —
   relax it to `attr :class, :any`.

For new LiveViews in the rollout, the `:string` declaration is the
default — prefer passing a single string class OR a list, both
work once the declaration is `:any`. Don't change `core_components.ex`
unless you have many callsites breaking at once; the per-LiveView
fix is cheaper.

## Stub-then-replace pattern for the 11-12 commits

```
1. routes         — router commit, ships stub modules only
2. tasks-live     — replaces TaskLive.{Index,New,Show,Edit} stubs
3. milestones-live
4. documents-live
...
11. audit         — coverage test + verify-by-reverting
12. tick          — tick row in 09-BUILD-SEQUENCE.md
```

Each per-context commit:
- Deletes the stub files it replaces (or overwrites them).
- Adds the bg_core `*_attrs_changeset/1` + `*_attrs_changeset/2`.
- Switches the create_/update_ fns to the public attrs changeset.
- Updates the router only if the new context needs new routes
  (it doesn't — they're in commit 1).
- Runs `mix test apps/bg_web/test/bg_web/live/<context>_live/`
  scoped to just that context before moving to the next one.

Per-context commit must end with `mix precommit` green at the
context-test scope (NOT the full umbrella — the audit commit does
that). This catches cross-context regression early.

## `<%= %>` in HEEx: `<%= for ... do %>` is fine, but `for` cannot generate `test` blocks

When generating test cases from a list (e.g. one test per route),
`Enum.each(fn -> test "..." do ... end end)` fails with
"undefined variable name" because `test` is a macro that expands
in module scope, but the closure binding from `Enum.each`'s
anonymous function is invisible there. Use `for` instead:

```elixir
for name <- @route_names do
  test "route #{name} resolves to #{name_to_module(name)}" do
    ...
  end
end
```

This works in the boundary regression test at
`apps/bg_web/test/bg_web/task_2_5_coverage_test.exs` for the "every
route resolves to a module that exists" assertion. The `for` loop
expands at compile time so the `test` macro sees the variables.

## Stub module deletion lives in the per-context commit, not a follow-up

When you replace `BgWeb.TaskLive.Index` stub with the real
implementation, the old stub content is overwritten. The real
implementation file has the same path. Do NOT land a separate
"delete stubs" commit at the end — that creates an artificial
commit in the bisect history that adds nothing.

If a stub is no longer needed (e.g. you decided not to ship a
context), delete it in the same commit where the router comment
says it's pending. Don't leave dead stubs for the next session to
discover as warnings-as-errors failures.

## The "+~50 tests per context" budget is real

Plan-budgeted tests for one context's 4 LiveViews:
- Index: 4-6 tests (render happy, empty state, cross-tenant, guest
  CTA visibility, auth redirect)
- New: 4-5 tests (render form, save round trip, empty submit errors,
  non-member redirect, guest no-write redirect)
- Show: 4-5 tests (render, cross-tenant, wrong slug, auth redirect,
  edit CTA visibility)
- Edit: 4-5 tests (render with existing data, update round trip,
  cross-tenant, wrong slug, guest no-write redirect)

= ~16-21 tests per context. For 8 contexts that's ~130-170 tests.
Phase 2.5 landed at +76 (with the contexts that only ship
Index+New/Edit at the lower end). Plan-budgeted "+27 to 36" was the
floor, not the actual.

Each context's tests should be in
`apps/bg_web/test/bg_web/live/<context>_live/{index,new,show,edit}_test.exs`,
matching the production code path. Don't consolidate into one
giant test module per context — the per-verb test module is the
readability unit.

## Boundary regression test (`task_2_5_coverage_test.exs`)

Single test module that pins the cross-cutting shape:

```elixir
defmodule BgWeb.Task25CoverageTest do
  use BgWeb.ConnCase, async: true

  test "every live route resolves to a module that exists" do
    routes = BgWeb.Router.__routes__()
    |> Enum.filter(&match?({:live, _, _, _, _, _, _}, &1))

    for {:live, _verb, path, _plug, _opts, _private, _} <- routes do
      assert Code.ensure_loaded?(module_for_path(path)),
        "live route #{path} has no module"
    end
  end

  test "no LiveView module imports Ecto or Bg.Core.Repo" do
    for lib <- Path.wildcard("apps/bg_web/lib/bg_web/live/**/*.ex") do
      contents = File.read!(lib)
      refute contents =~ ~r/use Bg\.Core/, "#{lib} uses bg_core directly"
      refute contents =~ ~r/import Ecto\b/, "#{lib} imports Ecto"
      refute contents =~ ~r/Bg\.Core\.Repo\b/, "#{lib} references Repo"
    end
  end
end
```

The grep must be tight enough that removing the boundary check
breaks the test. Don't write `refute contents =~ "Repo"` — that
matches `_repo` substrings and is too broad. Match the exact
module path `Bg.Core.Repo` (with the dot).

**Two probes that are NOT stable and should NOT be used to assert
"every LiveView has a render/1 that produces non-empty HEEx":**

- `Phoenix.LiveView.DSL.render/1` — undefined in many Phoenix
  LiveView versions (the test will compile-error with
  `function Phoenix.LiveView.DSL.render/1 is undefined`). Don't
  rely on the DSL module as a public API.
- `Phoenix.LiveViewTest.render_component/2` — this is a MACRO,
  not a function. Calling it as `render_component(mod, %{})` from
  a test raises `UndefinedFunctionError: function
  Phoenix.LiveViewTest.render_component/2 is undefined or private.
  However, there is a macro with the same name and arity`. Don't
  reach for it.

Use this source-grep shape instead:

```elixir
test "render/1 on every LiveView module defines a non-empty ~H sigil" do
  for mod <- @phase_2_live_view_modules do
    Code.ensure_loaded(mod)
    assert function_exported?(mod, :render, 1), "#{inspect(mod)} has no render/1"

    source = mod.module_info(:compile)[:source]
            |> List.to_string()
            |> File.read!()

    assert source =~ ~r/def\s+render\([^)]*\)\s+do/,
           "#{inspect(mod)} does not define `def render(...)`"
    assert source =~ ~r/~H\s*"""/,
           "#{inspect(mod)} does not contain a ~H\"\"\"...\"\"\" HEEx template"

    case Regex.run(~r/~H\s*"""([\s\S]*?)"""/, source) do
      [_, body] ->
        assert String.trim(body) != "",
               "#{inspect(mod)} renders to empty HEEx (empty template body)"
      _ ->
        flunk("#{inspect(mod)} has no parseable ~H\"\"\"...\"\"\" block")
    end
  end
end
```

This combines `function_exported?(mod, :render, 1)` (cheap
introspection) with a regex probe for `def render(...)\s+do` and
a body-extraction regex against the `~H"""..."""` sigil. The
assertion stays tight: empty bodies or missing templates fail
cleanly without touching the unstable DSL/macro APIs.

**Source-grepping the router for module references**: the router
uses the SCOPE-ALIASED short form (`TaskLive.Index`, not
`BgWeb.TaskLive.Index`) because of `scope "/", BgWeb do` in
`apps/bg_web/lib/bg_web/router.ex`. When the boundary regression
test greps the router source to confirm every Task 2.5 module
is wired, strip the `BgWeb.` prefix from `inspect(mod)` before
the substring match. Confirmed 2026-08-12 on blackgem_v2 Task 2.5.

## Verify-by-reverting checklist for the boundary regression

Per `design/v2/10-AI-CODING-GUIDE.md`, the regression test must go
RED when the fix is reverted. For the bg_web boundary grep:

1. Add `import Ecto` to one LiveView module.
2. Run `task_2_5_coverage_test.exs` — the boundary grep test
   should go RED.
3. Remove `import Ecto`.
4. Run again — GREEN.

For the per-context cross-tenant rejection:

1. Comment out the `where: [organization_id: ^scope.organization.id]`
   filter in `Bg.Tasks.list_tasks/2`.
2. Run the `TaskLive.IndexTest` cross-tenant test — should go RED
   (the SECRET task leaks into the user's view).
3. Restore the filter.
4. Run again — GREEN.

Two red/green cycles minimum, on different layers (one bg_web
grep + one bg_core filter). This is what makes the `mix precommit`
GREEN at the audit commit trustworthy.

## User-scoped LiveViews (no `:slug` URL param)

For contexts like `Bg.SavedViews` where the route shape is
`/saved-views` (no `:slug`), the existing `:require_authenticated_user`
live_session still gives you `socket.assigns.current_scope.user` but
NOT a chosen organization (a user can belong to many orgs). The
bg_core `list_saved_views/2` takes a `%Scope{}` with
`organization.id` populated, so the LiveView must build one.

**Recipe**:

```elixir
def mount(_params, _session, socket) do
  user = socket.assigns.current_scope.user
  if is_nil(user), do: raise(Bg.Authz.Forbidden, resource: :saved_view, action: :read)

  case first_org_id(user) do
    {:ok, org_id} ->
      case Bg.Authz.scope_for(user, org_id) do
        {:ok, scope} ->
          # use `scope` — it has org_role preloaded, can? works
          ...
        {:error, :not_a_member} ->
          # shouldn't happen — membership was just queried — but guard anyway
          ...
      end

    :none ->
      socket
      |> put_flash(:error, "No organization membership.")
      |> push_navigate(to: ~p"/")
      {:ok, socket}
  end
end

defp first_org_id(user) do
  case Bg.Organizations.list_memberships(user) do
    [first | _] -> {:ok, first.organization_id}
    _ -> :none
  end
end
```

Don't try to short-circuit with `Bg.Authz.scope_for(user, nil)` —
that returns `{:error, :not_a_member}`. Always go through
`list_memberships/1` first to get the org_id, then `scope_for/2` to
get a properly-preloaded `%Scope{}` (the `org_role` association
MUST be populated for `Bg.Authz.can?/3` to work — bare `Repo.get`
on `OrganizationMember` doesn't preload it).

## Read-only LiveViews (ActivityLogs per A9)

Per `design/v2/06-SECURITY.md` A9, the activity log is append-only:
no New/Edit LiveViews, just an Index. The contract:

- `Bg.ActivityLogs.emit/2` is the only writer.
- `Bg.ActivityLogs.list_activity_logs/2` is the only reader (Task
  2.5 added this as an additive helper).
- The LiveView renders a read-only list. No form, no submit.
- Permissions: `{:read, :activity_log}` is in the `:member` bundle,
  NOT the `:guest` bundle. Guests hit `Forbidden` and redirect to
  `/` — different from the project/tasks LiveViews where guests
  CAN read but not write.

If a future task asks for a "delete activity log entry" UI, the
right answer is "no — A9 forbids it at the DB layer; the LiveView
should not exist either." The `bg_app` role has `UPDATE, DELETE,
TRUNCATE` revoked on `activity_logs` (Phase 1.7.2 migration).

## Per-context fixture reuse

The fixtures in `apps/bg_core/test/support/fixtures/` (e.g.
`Bg.TasksFixtures.task_fixture/2`) build the parent entities
automatically (project, milestone) before the target entity. Use
them as-is — don't rebuild the project manually just to attach a
task. The fixture is the canonical shape.

For cross-tenant tests, build TWO organizations explicitly:

```elixir
test "cross-tenant rejection" do
  user_a = user_fixture()
  {org_a, ^user_a, scope_a} = organization_fixture(%{slug: "x-a"}, user_a)
  {project_a, _} = project_fixture(scope_a, %{name: "PA", key: "PA"})

  user_b = user_fixture()
  {_org_b, ^user_b, _scope_b} = organization_fixture(%{slug: "x-b"}, user_b)

  conn = conn |> log_in_user(user_b) |> get(~p"/o/#{org_a.slug}/projects/#{project_a.id}/...")

  assert redirected_to(conn) == ~p"/"
  refute conn.resp_body =~ "SECRET"
end
```

The `_scope_b` discard pattern is fine — `scope_b` exists in the
DB but we don't need it on the test side. Don't reformat to
`scope_b` just because `mix precommit` warns on unused underscored
variables — `_scope_b` is the correct annotation that the value is
intentionally discarded.