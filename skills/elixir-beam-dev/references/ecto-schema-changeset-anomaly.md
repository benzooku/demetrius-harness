# Phase-1.x schema `changeset/1` anomaly + the context workaround

Companion to `references/phoenix-1.8-audit-patterns.md`. Scope: when
an Ecto schema in the repo is locked by a design binding
("do NOT rewrite schemas") but its `changeset/1` arity is wrong for
the operations you need from a context (insert AND update). The
canonical recipe is to wrap `Ecto.Changeset.cast/3` in the context
and keep the cast field list there.

## The shape of the anomaly

A fresh-schema `phx.gen.schema` produces:

```elixir
def changeset(struct, attrs) do
  struct
  |> cast(attrs, [:name, :slug, ...])
  |> validate_required([...])
end
```

`struct` is the existing record (for update) or a fresh `%__MODULE__{}`.
Context code does `Repo.update(existing_record)`, which needs a
changeset *on* `existing_record` — calling
`MySchema.changeset(attrs)` returns a changeset on a fresh struct,
which then cannot be used with `Repo.update`.

The Phase-1.2 task in Blackgem Suite v2 shipped schemas like:

```elixir
# apps/bg_core/lib/bg_core/organizations/organization.ex
def changeset(attrs) do
  %__MODULE__{}
  |> cast(attrs, [:name, :slug, :billing_email, :plan, :seats, :seats_used])
end
```

Note the **arity 1**. The body builds the changeset on `%__MODULE__{}`,
not on the passed-in struct. This is unusable for `Repo.update/1` —
and Task 1.4 needed `update_organization/3` to call
`Repo.update(organization)`.

The decision in the design doc / per-task plan file:

> "do NOT rewrite schemas" — Task 1.2 shipped them; Task 1.4 may
> only add context code.

So the fix lives in the context, not the schema. This reference is
the recipe.

## The recipe: context-side `cast/3` wrapper

Define the changeset builder as a *private* function in the context
module. The cast field list lives with the context, not the schema.
`Repo.transact`, `Repo.insert`, and `Repo.update` all use the same
builder:

```elixir
defmodule Bg.Organizations do
  import Ecto.Changeset
  import Ecto.Query, warn: false

  alias Bg.Organizations.Organization

  def update_organization(scope, %Organization{} = org, attrs) do
    Authz.assert_can!(scope, :organization, :write)
    org
    |> organization_changeset(attrs)
    |> Repo.update()
  end

  # ----- private -----

  defp organization_changeset(org, attrs) do
    cast(org, attrs, [:name, :slug, :billing_email, :plan, :seats, :seats_used])
  end
end
```

The cast field list lives here, not in the schema. If a future task
adds a column to the `organizations` table, the migration adds the
column AND the context adds the field to `cast/3` (plus the schema,
which already has the `field :foo, :string` declaration).

## Where the cast list ends up

Two reasonable answers:

### Option A — Cast list in the context (recommended)

The cast field list lives with the context function that uses it.
This means each context function can accept a subset of fields
relevant to that operation:

```elixir
defp organization_changeset(org, attrs),
  do: cast(org, attrs, [:name, :slug, :billing_email, :plan, :seats, :seats_used])

defp organization_member_changeset(member, attrs),
  do:
    cast(member, attrs, [
      :organization_id,
      :user_id,
      :org_role_id,
      :joined_at,
      :last_active_at,
      :invited_by_user_id
    ])
```

Validators live in the context too if you want them. For a
Phase-1.4 context this is sufficient — the only validator the test
suite exercises is `Ecto.Changeset.cast/3`, not uniqueness or required
fields (those belong to a later phase).

### Option B — Cast list in a separate `MyApp.Changesets` module

If you have many contexts, a shared changesets module centralizes
the field lists. Reserved for when you have ~5+ contexts all
touching the same schema and they're drifting in their allowed
fields. Don't bother until then.

## Telemetry + `Repo.transact` interaction

Context functions emit telemetry inside the body. The `Repo.transact`
wraps the whole multi-write so the telemetry event fires once on
the OUTSIDE — not per-step. Pattern:

```elixir
def create_organization(%User{} = actor, attrs) do
  Repo.transact(fn ->
    org = %Organization{}
           |> organization_changeset(attrs)
           |> Repo.insert!()        # bang — we want to abort on bad data

    seed_roles!(org)
    owner_role = fetch_role!(org, "owner")

    %OrganizationMember{}
    |> organization_member_changeset(%{
      organization_id: org.id,
      user_id: actor.id,
      org_role_id: owner_role.id,
      joined_at: DateTime.utc_now(:second)
    })
    |> Repo.insert!()

    :telemetry.execute(
      [:bg, :organizations, :create],
      %{count: 1},
      %{actor_id: actor.id, organization_id: org.id}
    )

    {:ok, org}                     # transact body returns {:ok, value}
  end)
end
```

Two points:

1. **Inside `Repo.transact`, use `Repo.insert!` (or `Repo.update!`),
   not `Repo.insert`** — a non-bang returns `{:error, changeset}`
   which the transact body must handle. Easiest: bang-on-all-failure
   inside the body, bang-on-all-failure inside `seed_roles!/1`
   (`Enum.map` with `Repo.insert!`).
2. **Telemetry fires inside the body, AFTER all writes succeed.** If
   a step rolls back the transact, the telemetry event won't fire —
   correct behavior (don't broadcast a half-built world).

## The `cast/3` no-op trap (`validate_change/3` silently doesn't fire)

A separate anomaly from the arity issue: when a schema field has a
default value (e.g. `field :events, {:array, :string}, default: []`),
casting that default back over itself is a silent no-op. The
underlying Ecto logic (`deps/ecto/lib/ecto/changeset.ex` `cast_field/9`
line 929):

```elixir
if not force? and Ecto.Type.equal?(type, current, value) do
  :missing              # cast_field returns :missing
else
  {:ok, value, valid?}
end
```

`:missing` means the field does NOT enter `:changes`. The result:
`validate_change(:events, ...)` and `validate_required([:events])` both
**never fire** on `events: []`. The user gets back `{:ok, row}` with
`events: []`, silently bypassing the validation.

The trap is real and easy to miss — the schema validates `events: nil`,
`events: [:bad]`, `events: ["unknown"]`, but NOT `events: []`. The
"empty list" case is the only one that looks valid at a glance.

**The fix** (`Bg.Webhooks.Webhook.changeset/1`, Task 3.4):

```elixir
def changeset(attrs) do
  %__MODULE__{}
  |> cast(attrs, [..., :events, ...])
  |> validate_required([:organization_id, :url, :secret])
  |> validate_change(:url, fn :url, url -> validate_url(url) end)
  |> force_events_validation()       # <-- new step
  |> validate_change(:events, fn :events, list -> validate_events(list) end)
end

defp force_events_validation(%Ecto.Changeset{params: params} = cs)
     when is_map(params) do
  raw =
    cond do
      Map.has_key?(params, "events") -> Map.get(params, "events")
      Map.has_key?(params, :events)  -> Map.get(params, :events)
      true -> nil
    end

  if is_nil(raw) do
    cs
  else
    force_change(cs, :events, raw)   # bypasses the equal? check
  end
end

defp force_events_validation(%Ecto.Changeset{} = cs), do: cs
```

`force_change/3` uses `put_in(changeset.changes[key], value)` with no
equality check (unlike `put_change/3`, which also short-circuits). This
forces `:events` into `:changes` whenever the caller passed the key in
`params`, so `validate_change/3` fires on `events: []` as well as
`events: ["bad"]`.

**When to apply this pattern:** any schema field with a `default:`
where the user might pass that default back in. The schema-level
`default:` makes the cast a no-op. Document the validator inline —
the next person who sees `force_events_validation/1` may try to
"simplify" it back to a no-op and re-introduce the bug.

**Alternative — use `cast/3` with `force_changes: true`** (per-field
override is NOT possible in Ecto 3.13; the option forces ALL permitted
fields). Acceptable when the schema has only 1-2 fields, but the
`force_change/3` per-field pattern is cleaner.

## The `Repo.transact/1` return shape

`Repo.transact(fn -> ... end)` returns `{:ok, value}` (the value
returned by the body) or `{:error, reason}` (if the body called
`Repo.rollback/1`). Common bug:

```elixir
# WRONG — treating the result as a tuple unwrap
res = Repo.transact(fn -> {:ok, foo} end)
elem(res, 1)  # crashes — res is `{:ok, foo}`, not `{tag, value}`

# RIGHT
{:ok, foo} = Repo.transact(fn -> {:ok, foo} end)
```

**The hard contract** (Ecto 3.13+,
`deps/ecto/lib/ecto/repo/transaction.ex` line 11):

```elixir
case fun.(repo) do
  {:ok, result}    -> result
  {:error, reason} -> adapter_meta.adapter.rollback(adapter_meta, reason)
  other ->
    raise ArgumentError,
          "expected to return {:ok, _} or {:error, _}, got: #{inspect(other)}"
end
```

The inner `fn -> ... end` MUST return `{:ok, _}` or `{:error, _}`.
**Anything else raises `ArgumentError`.** Including bare `:ok`,
`:continue`, or `nil`. This bites hard when the inner fn is a
worker record-write where the natural end-state is `:ok`:

```elixir
# WRONG — bare :ok from the inner fn
defp record_success!(...) do
  Repo.transact(fn ->
    Repo.update_all(...)        # returns {1, nil}, discarded
    :ok                          # <-- ArgumentError: expected {:ok, _}
  end)
end

# RIGHT — wrap in {:ok, _}
defp record_success!(...) do
  Repo.transact(fn ->
    Repo.update_all(...)
    {:ok, delivery.id}           # whatever — just wrap it
  end)
end
```

The "wrap the result in `{:ok, _}`" rule is the same as for
`Ecto.Multi`. The rule of thumb: the LAST expression in any
`Repo.transact(fn)` body is `{:ok, <the thing the caller wants>}`.

A nested `Repo.transact` inside another is a Postgres savepoint —
tests will pass against an outer `mix test` but the semantics are
not "the inner failures are observed by the outer." If you really
need nested checkpoints, use `Repo.checkpoint/1` (Ecto 3.13+). For
multi-write context functions, one outer `Repo.transact` is correct.

## `Ecto.Changeset.cast/3` vs `Ecto.Changeset.change/2`

`cast/3` is the right pick for user-supplied attrs (it enforces the
field allowlist + type conversion). `change/2` is for internal
programmatic updates where you already trust the keys (e.g. setting
`created_by_user_id` from the actor). The rule of thumb:

- A field a caller passes in via `attrs` → in `cast/3`'s allowlist.
- A field the context sets from the actor / scope → use
  `Ecto.Changeset.put_change/3` after `cast/3`, or build with
  `Ecto.Changeset.change/2` on top of the cast result.

In `Bg.Projects.create_project`, `organization_id` MUST come from
the scope (defense against cross-org injection). The context's
`Map.put(attrs, :organization_id, org_id)` runs *before* `cast/3`,
so the allowlist includes `:organization_id` but the value comes
from the scope. The attribute owner wins, not the attr caller.

## Worked example: `Bg.Organizations.create_organization/2`

Source commit: Task 1.4 (`feat(bg_core): Task 1.4 — Bg.Authz +
Bg.Organizations + Bg.Projects`, SHA `7100b25`). Five-step
multi-write all inside one `Repo.transact`:

1. `Repo.insert!` the organization row.
2. `seed_roles!/1` — inserts four system roles + their permission
   joins, also inside their own `Enum.map` of `Repo.insert!`.
3. `Repo.insert!` the owner membership.
4. `:telemetry.execute/3` for `:bg, :organizations, :create`.
5. Return `{:ok, org}`.

The `seed_roles!/1` function signature is `def seed_roles!(org) ::
[OrganizationRole.t()}` — public so tests + future tasks can
seed roles without going through `create_organization/2`. Owned by
the context, not the schema, because it crosses multiple tables.
That's a boundary the schema can't enforce without violating
single-context ownership (P3 in `design/v2/01-PRINCIPLES.md`).

## Worked example: `Bg.Projects.create_project/3`

The "cross-org attrs cannot override the scope" assertion
(`test creates a project in the caller's org` in
`bg_core/test/bg_core/projects_test.exs`) is the test that
distinguishes this recipe from a naive implementation. The
context's `Map.put(attrs, :organization_id, org_id)` line
**must come before the cast**, so the scope wins over the attr:

```elixir
def create_project(%Scope{} = scope, attrs, actor \\ nil) do
  Authz.assert_can!(scope, :project, :write)
  actor = actor || scope.user
  org_id = scope.organization.id

  res =
    %Project{}
    |> project_changeset(Map.put(attrs, :organization_id, org_id))
    |> put_created_by(actor)
    |> Repo.insert()
  ...
end
```

If you reorder (cast first, then `Map.put` then `Repo.insert`) the
attr value would win — a real cross-org injection bug. The test
catches the reorder.

## When the wrapping gets cumbersome

If a context ends up with seven or eight private changeset builders
(typical for contexts that touch 3+ schemas), extract them into a
`MyApp.MyContext.Changesets` module:

```elixir
defmodule Bg.Projects.Changesets do
  import Ecto.Changeset
  def project(p, attrs),
    do: cast(p, attrs, [:organization_id, :name, :key, ...])
  def project_member(m, attrs),
    do: cast(m, attrs, [:organization_id, :project_id, :user_id, :role_id, :joined_at])
end
```

The context imports `Bg.Projects.Changesets` and uses
`project_changeset/2` etc. Decide based on file length —
`Bg.Organizations` and `Bg.Projects` in Task 1.4 were each ~300 LoC
and the inline builders were fine. If a context grows past ~500
LoC, extract.

## See also

- `references/phoenix-1.8-audit-patterns.md` — the v1.5-style multi-write
  bugs (non-transactional multi-step write, missing `return`,
  wrong broadcast topic) that this recipe avoids
- `references/ecto-migrations-phased-rollouts.md` — for the matching
  migration patterns (FK promotion, bigint follow-ups)
