# Cross-tenant security in `bg_core` contexts

The cross-tenant guarantees in `design/v2/06-SECURITY.md` § A1
("request for a resource in a different org returns 404", "no
existence leak") are enforced at TWO layers:

1. **The `bg_core` context function shape** — every public fn takes
   a `%Scope{}`, queries scope by `organization_id`, returns
   `{:error, :not_found}` (or raises `Ecto.NoResultsError`) on
   cross-tenant id lookups.
2. **The `Bg.Authz` resolver** — `can?/3` is the single seam, owner
   short-circuits to `true`, system roles use static bundles,
   custom roles consult the join table.

Layer 1 is enforced by the `bg_core` contexts themselves
(`Bg.Tasks.get_task!/2`, `list_tasks/2`, etc.). This file
documents the most common cross-tenant bug class in this layer —
the **write-context shape that calls `Authz.assert_can!` BEFORE
re-fetching the resource from the caller's org**.

## The bug pattern (confirmed in Phase 1.4 → Phase 2.6)

The canonical shape from `apps/bg_core/lib/bg_core/tasks.ex`
(mirrored across `milestones.ex`, `documents.ex`, `chat.ex`,
`tags.ex`, `time_tracking.ex`, `saved_views.ex`):

```elixir
def update_task(scope, %Task{} = task, attrs) do
  Authz.assert_can!(scope, :task, :write)
  task
  |> task_attrs_changeset(atomize_keys(attrs))
  |> Repo.update()
end

def delete_task(scope, %Task{} = task) do
  Authz.assert_can!(scope, :task, :delete)
  Repo.delete(task)
end
```

The `assert_can!` runs FIRST. `Repo.update/1` / `Repo.delete/1` then
mutates whatever struct the caller passed in — which the caller
may have loaded from a different org. The struct-passing API
(because `update_task(scope, task, attrs)` doesn't take an `id`) is
the seam that makes this exploitable.

### Owner short-circuit → cross-tenant mutation

`Bg.Authz.can?/3` short-circuits to `true` for any scope whose
`organization_member.org_role` has `kind: "owner", is_system: true`
(this is the binding — see `apps/bg_core/lib/bg_core/authz.ex:159-163`).

Concrete attack:

1. Attacker is owner of org A. Logs in normally.
2. Attacker constructs an HTTP request to `/api/v1/tasks/42`
   where `42` is a real task in org B. (How they got the id is
   outside the scope; they could have guessed, intercepted, etc.)
3. `bg_web` resolves `current_scope` to a `Scope{user: attacker,
   organization: org_a, organization_member: <owner row>}`.
4. Controller calls `Bg.Tasks.delete_task(scope_a, task_b)` where
   `task_b` is the row from org B (loaded via the `42` id).
5. `Bg.Authz.assert_can!(scope_a, :task, :delete)` returns `:ok`
   because the owner short-circuit always returns `true`.
6. `Repo.delete(task_b)` deletes org B's row.

This is the **06-SECURITY.md § A1 violation**: a request for a
resource in a different org SHOULD return 404, not a successful
cross-tenant mutation. The fix is a scope-filtered re-fetch
between `assert_can!` and the `Repo` call:

```elixir
def delete_task(scope, %Task{id: id}) do
  Authz.assert_can!(scope, :task, :delete)
  task = get_task!(scope, id)  # scope-filtered; raises NoResultsError
  Repo.delete(task)
end
```

`get_task!/2` already has the `where: t.organization_id == ^org_id
and t.id == ^id` clause. Reusing it makes the cross-tenant case
raise `Ecto.NoResultsError` (which the controller maps to 404 per
A1). Same shape for `update_task/3`, and same shape for every
analogue in milestones / documents / chat / tags / time_tracking /
saved_views.

### Members with `:write` leak too

The owner case is the most dramatic, but members also leak via
the same path. The `:member` system bundle
(`apps/bg_core/lib/bg_core/authz/permission_keys.ex`) includes
`{:write, :task}` (and `:write, :milestone`, etc.). So a
member-of-A caller passing a `task_b` struct succeeds at
`assert_can!(scope_a, :task, :write)` and the update proceeds.
Same fix applies (re-fetch via the scope-filtered getter).

## Test recipe

`Bg.Authz.CrossTenantTest` § 6 (blackgem Task 2.6,
2026-08-12) exercises the gap. Pattern:

```elixir
test "Bg.Tasks.update_task/3 — member-of-A: DEVIATION — leaks (should error)" do
  user_a = user_fixture()
  user_b = user_fixture()

  {org_a, ^user_a, owner_scope_a} =
    organization_fixture(%{slug: "xt6-t-a"}, user_a)
  {_org_b, ^user_b, owner_scope_b} =
    organization_fixture(%{slug: "xt6-t-b"}, user_b)

  {task_b, scope_b} = Bg.TasksFixtures.task_fixture(owner_scope_b)

  member = user_fixture()
  {:ok, _} = Bg.Organizations.add_member(owner_scope_a, org_a, member, :member)
  {:ok, member_scope_a} = Authz.scope_for(member, org_a.id)

  original_title = task_b.title
  result = Bg.Tasks.update_task(member_scope_a, task_b, %{title: "Hijack"})

  # Lock-in (current broken behavior):
  assert match?({:ok, _}, result),
         "DEVIATION: ... if this starts failing, the security fix has landed"

  # The cross-tenant row WAS mutated:
  reloaded = Bg.Tasks.get_task!(scope_b, task_b.id)
  assert reloaded.title == "Hijack"
end
```

The `assert match?({:ok, _}, result), "DEVIATION: ..."` shape is
the lock-in for a known-broken state. When the security fix lands
(one-line scope-filtered re-fetch), this test goes RED with the
DEVIATION message — the message tells the fixer "the security fix
has landed" so they know to update both the code AND the test.

### Why the assertion message matters

The `DEVIATION:` prefix and the explanatory message are searchable
via `grep -rn "DEVIATION:" apps/bg_core/test/`. A future session
that runs into the failing test sees the message in the test output
and knows immediately: this is a tracked deviation, the fix lives
in a future task, update both code and test together. The
alternative — silently failing without context — produces a
"wait, why is this red?" loop that wastes turns.

## The custom-role path has the SAME bug

`Bg.Authz.effective_keys/1` for custom roles (the join-table
branch) returned inverted `{resource, action}` tuples from
`PermissionKeys.from_db_key/1`, so `can?/3` looked up `{action,
resource}` and never matched — every custom-role `can?` returned
`false` regardless of the join-table contents. Dormant bug (no
admin UI for custom roles pre-Phase 2.7).

Fix: one-line `Enum.map/2` swap in `effective_keys/1`:

```elixir
def effective_keys(%OrganizationRole{id: role_id, organization_id: org_id}) do
  from(rp in OrganizationRolePermission,
    join: p in assoc(rp, :permission),
    where: rp.organization_role_id == ^role_id and rp.organization_id == ^org_id,
    select: p.key
  )
  |> Repo.all()
  |> Enum.map(&PermissionKeys.from_db_key/1)
  |> Enum.map(fn {resource, action} -> {action, resource} end)
end
```

Test recipe (`Bg.Authz.PermissionMatrixTest` custom-role block):

```elixir
{:ok, perm} =
  Repo.insert(
    Bg.Organizations.Permission.changeset(%{
      organization_id: org_id,
      key: key,
      description: "..."
    }),
    on_conflict: [set: [description: "..."]],
    conflict_target: [:organization_id, :key]
  )

{:ok, _} =
  Bg.Organizations.OrganizationRolePermission.changeset(%{
    organization_id: org_id,
    organization_role_id: custom_role.id,
    permission_id: perm.id,
    scope: "organization"
  })
  |> Repo.insert()

# add_member doesn't work for kind: "custom" (it looks up by to_string(kind)),
# so insert the OrganizationMember row directly:
{:ok, _} =
  Bg.Organizations.OrganizationMember.changeset(%{
    organization_id: org_id,
    user_id: custom_user.id,
    org_role_id: custom_role.id,
    joined_at: DateTime.utc_now(:second),
    invited_by_user_id: owner_user.id
  })
  |> Repo.insert()

{:ok, custom_scope} = Authz.scope_for(custom_user, org.id)

# Then assert the matrix:
assert Authz.can?(custom_scope, :project, :read)
refute Authz.can?(custom_scope, :task, :write)
assert_raise Forbidden, fn -> Authz.assert_can!(custom_scope, :task, :write) end
```

The `Permission.changeset(%{...}) |> Repo.insert(... on_conflict:
[...], conflict_target: [...])` upsert pattern is required
because `permissions.key` has a unique index per
`(organization_id, key)`.

## The verify-by-revert anchor pattern

For a matrix test that iterates `keys_for_system_role(role)`:

```elixir
test "positive — guest bundle explicitly contains {:read, :project} (verify-by-revert anchor)" do
  guest_scope = Map.fetch!(scope_per_role, :guest)
  assert {:read, :project} in PermissionKeys.keys_for_system_role(:guest)
  assert Authz.can?(guest_scope, :project, :read)
end
```

The matrix test adapts to bundle edits (shrinks when keys are
removed). The anchor test pins one specific key and goes RED on
the targeted revert. Both tests must pass today; the anchor is the
RED-trigger the verify protocol runs against.

## The `from_db_key/1` vs `can?/3` tuple-order contract

`PermissionKeys.from_db_key("read:project")` returns `{:project,
:read}` (resource FIRST) per the contract locked by
`permission_key_set_test.exs`. `can?/3` looks up `{action,
resource}` in the role's key set. System-role bundles
(`keys_for_system_role/1`) return `{action, resource}` tuples, so
they work. The join-table branch of `effective_keys/1` returns
`{resource, action}` tuples and silently fails. The two paths
must agree on tuple order — the fix is in the join-table branch,
NOT in `from_db_key/1` (which has downstream callers like
`to_action/1` that depend on `{resource, action}` shape).

## New write paths: re-check membership, not just the scope struct

A `%Scope{}` is a **snapshot taken at mount**. `Bg.Authz.scope_for!/2`
loads the `organization_member` row once, and a LiveView keeps that
struct in `socket.assigns.scope` for its whole lifetime. So a member
removed from the org after the page mounted still passes
`Authz.assert_can!(scope, :task, :assign)` (their `org_role` struct is
still in the scope), and a new write path that trusts the scope alone
will persist writes for a non-member.

When you add a fourth (or Nth) function that writes a user FK
(`assignee_user_id`, `author_user_id`, ...), grep the sibling write
paths for the membership guard they already call — in blackgem that is
`assert_assignee_in_org!/2` in `Bg.Tasks` — and call it in the new path
before the write. The guard is a DB check, so it also catches a stale
scope. Pattern:

```elixir
def claim_task(%Scope{user: %User{} = user} = scope, %Task{} = task) do
  Authz.assert_can!(scope, :task, :assign)
  scoped = fetch_task!(scope, task.id)      # tenant scope
  assert_assignee_in_org!(scope, user.id)   # membership, DB truth
  ...
end
```

Also handle the scope with **no user**: `Bg.Authz.system_scope_for_org/1`
returns `%Scope{user: nil, organization_member: %{org_role: owner...}}`,
which passes the owner short-circuit in `can?/3` and then crashes on
`scope.user.id` with `BadMapError`. Match `%Scope{user: %User{} = user}`
in the head and add a second clause that raises `Bg.Authz.Forbidden` —
not `Authz.assert_can!(%Scope{}, ...)`, which re-crashes.

## A conditional `update_all` returning 0 rows is ambiguous — classify it

An atomic claim/redeem shaped `Repo.update_all(... where: is_nil(col) ...)`
returns `{0, _}` for three different causes: someone else won the race,
the row was deleted, or the row moved to another org. Returning one
error atom for all three makes the caller flash the wrong message ("already
assigned" for a task that no longer exists). After a zero-row result,
re-read the row org-scoped and branch:

```elixir
if Repo.exists?(from t in Task, where: t.id == ^id and t.organization_id == ^org_id) do
  {:error, :already_assigned}
else
  {:error, :not_found}
end
```

And the re-read after a committed `update_all` must not use the raising
getter (`get_task!/3`) — a row deleted in the gap would raise out of a
function that already wrote. Use `Repo.one/1` and return
`{:error, :not_found}` when it is nil.

## Rescue only the pre-write refusals

In a LiveView `handle_event` that calls a context function which both
pre-checks (raises `Forbidden` / `NoResultsError`) and writes, narrow the
`rescue` to the pre-write refusal only. `rescue [Forbidden, NoResultsError,
ArgumentError]` around the whole call also catches a post-commit re-read
failure (`NoResultsError`) or an emit-chain `ArgumentError`, so a write
that LANDED is reported to the user as "you are not allowed" — and they
retry. Pattern: have the context return `{:error, :not_found}` for the
post-write vanished-row case instead of raising, and rescue only
`Forbidden` (plus pre-write `NoResultsError` distinguished by the
message when the context raises it).

## Where the fix lives

Phase-3 / Task 3.x for the cross-tenant write context fix (a
mechanical refactor across 7 contexts — `tasks`, `milestones`,
`documents`, `chat`, `tags`, `time_tracking`, `saved_views`). The
deviation note in `design/v2/03-DATA-MODEL.md` § "2026-08-12
(Task 2.6 close-out)" records the gap and points to Phase-3.
