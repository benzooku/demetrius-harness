# Wiring an enforcement gate into an existing context — arity + fixture gotchas

Captured from blackgem_v2 **Task 4.1** (2026-08-17, branch
`phase/4.1-subscriptions-seat-gate`, commit `5bc0052`). Billing seat-gate:
`Bg.Billing.SeatGate.assert_seat_available/2` wired into
`Bg.Organizations.add_member/4-5` + `remove_member/3`. Four lessons repeat
whenever you add a hard-blocking gate to a widely-used context function.

## 1. Multi-arity + default-arg clause conflict (the compile warning)

If a context function already ships as `/4` and you want to add `opts` for a
`force:` override, do NOT do this:

```elixir
def add_member(scope, org, user, kind), do: add_member(scope, org, user, kind, [])
def add_member(scope, org, user, kind, opts \\ []) when is_atom(kind) do ... end
```

The `opts \\ []` default generates BOTH `/4` and `/5`, so your explicit `/4`
delegate collides with the auto-generated `/4` → compiler warning:

```
this clause for add_member/4 cannot match because a previous clause at line N always matches
```

**Fix:** use a default arg on ONE of the heads only — put `opts \\ []` on the
5-arity head and let the compiler generate `/4`, OR keep explicit `/4` delegate
and give `/5` a bare `opts` arg (no default). The second is cleaner for
documentation:

```elixir
def add_member(scope, %Organization{} = org, %User{} = user, kind),
  do: add_member(scope, org, user, kind, [])

def add_member(scope, org, user, kind, opts) when is_atom(kind) do ... end
```

## 2. The delegate-arity unwrapping trap

When the explicit `/4` delegates to `/5`, pass the SAME shape the `/5` head
patterns on. The failure here was subtle and only surfaced at runtime with a
`FunctionClauseError` on 1 of 1 clauses:

```elixir
# WRONG — unwraps the struct, /5 expects %User{}
def add_member(scope, org, %User{id: user_id}, kind),
  do: add_member(scope, org, user_id, kind, [])   # boom at /5's pattern match

# RIGHT — pass the full struct through
def add_member(scope, org, %User{} = user, kind),
  do: add_member(scope, org, user, kind, [])
```

Rule: a delegating arity head must preserve the argument TERMS exactly; only
add/remove positional args, never unwrap struct fields at the delegate.

## 3. `Repo.get_by!` on the association column, not `Repo.get!` on the PK

In a context that stores an FK to a child row (here `subscriptions` has its
own `id` PK + a UNIQUE `organization_id`), a get by org id must use
`get_by!`, not `get!`:

```elixir
# WRONG — treats org_id as subscriptions.id (the PK)
{:ok, sub} = Repo.get!(Subscription, org_id) |> change(keys) |> Repo.update()

# RIGHT — the unique association column
{:ok, sub} =
  Repo.get_by!(Subscription, organization_id: org_id)
  |> change(keys) |> Repo.update()
```

`get!` fails with `Ecto.NoResultsError` (id doesn't exist as a PK), and
`Repo.get(Organization, org_id)` is fine only for the org's OWN PK lookup.
Index the lookup by whatever column is actually unique in the target table.

## 4. A new hard-blocking gate breaks the shared test fixtures

When you wire a blocking gate (seat limit, quota, etc.) into a context fn that
~hundreds of existing test-fixture call sites already invoke, every org that a
test adds members to trips the gate — because the OLD fixtures assumed
unlimited capacity (here the org schema defaulted `seats: 1` and the owner was
already seated, so `used == seats` and any add returned
`{:error, :seat_limit_reached}`).

**Pattern:** give the general-purpose shared fixture headroom, and test the
gate BOUNDARY only in dedicated gate tests that override the limit per-test.

```elixir
{:ok, org} =
  Organizations.create_organization(user, Enum.into(attrs, %{
    name: "Test Org #{...}",
    slug: "test-org-#{...}",
    seats: 50   # general fixture headroom; gate tests pass seats: 1 explicitly
  }))
```

The regression lock + seat-gate test then construct their own orgs with the
boundary value (`seats: 1` / `seats: 2`) and assert the block. ~15 existing
tests will fail before this change; the fixture headroom is the intended fix,
not a test hack. Document it as a "test-infra note" in the deviation bullet so
a future reader knows why the fixture no longer matches the schema default.

## Bonus: stale struct after a DB write in tests

After `Bg.Billing.seat_starts(org, 2)` updates `organizations.seats`, the
test's in-memory `org` still holds `seats: 1`. Passing that stale struct to a
gate that reads `org.seats` asserts the OLD capacity. Re-fetch before
asserting against the updated row:

```elixir
fresh_org = Repo.get(Organization, org.id)
assert {:ok, _} = Organizations.add_member(scope, fresh_org, member, :member)
```

## Error-shape guidance (this task's binding)

A seat-limit / quota hit is a BILLING/CAPACITY outcome, not a validation
failure and not an authz failure. Return an error ATOM
(`{:error, :seat_limit_reached}`), never an `Ecto.Changeset` (conflates with
validation) and never an `Authz.Forbidden` raise. Overshoot is exposed via a
`force: true` option gated by the SAME permission the base fn already requires
(no new permission key). Verify-by-revert: change the gate guard
(`used >= org.seats` → `used >= org.seats + 1`) → the boundary anchor test goes
RED with `got {:ok, ...} instead of {:error, :seat_limit_reached}` → restore.