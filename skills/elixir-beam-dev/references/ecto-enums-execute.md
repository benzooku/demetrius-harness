---
name: elixir-beam-dev
---

# Ecto 3.13 Postgres enum types — `execute/2` is mandatory

Ecto's domain-specific schema migration DSL doesn't understand Postgres-native `CREATE TYPE … AS ENUM (…)`. If you use `Ecto.Enum` with type `:string` + `values: [...]`, Ecto validates values in the application layer but **does not create the underlying Postgres type**. Without a separate `execute/2` call, your migration crashes the first time anything tries to insert a value with a column type that doesn't exist.

The canonical pattern: one migration per enum family, `execute/2` only, with a `down/0` that drops the types in reverse order. Then every column migration references the enum by name.

Verified against Ecto 3.13.5 and Postgres 16.

## The minimum viable enum migration

```elixir
defmodule Bg.Core.Repo.Migrations.CreateEnums do
  use Ecto.Migration

  def up do
    execute("""
    CREATE TYPE task_status AS ENUM (
      'backlog',
      'todo',
      'in_progress',
      'in_review',
      'done',
      'cancelled'
    )
    """)

    execute("CREATE TYPE task_importance AS ENUM ('low', 'medium', 'high', 'urgent')")
    # ... one execute per family
  end

  def down do
    execute("DROP TYPE task_importance")
    execute("DROP TYPE task_status")
  end
end
```

The schema module then uses `Ecto.Enum`:

```elixir
defmodule Bg.Tasks.Task do
  use Ecto.Schema

  @behaviour Bg.Core.Schema  # if you wire a behaviour for scopes/types

  schema "tasks" do
    field :status, Ecto.Enum,
      values: [:backlog, :todo, :in_progress, :in_review, :done, :cancelled],
      type: :string
  end
end
```

The `type: :string` matters: it tells Ecto to talk to the column as `text`-shaped storage on the Postgres side. Postgres validates the value against the named enum at insert.

## Why not `Ecto.Migration.create/2`?

`create table/2`, `create index/2`, `create constraint/2` exist; `create type/2` does not. Ecto's migration DSL was deliberately scoped to schema operations, not type-system operations. Don't try `create type(:task_status, :enum, [...])` — the macro doesn't exist.

## TDD recipe for an enum migration (use this)

RED step:

```elixir
defmodule Bg.Schema.EnumsMigrationTest do
  use Bg.Core.DataCase, async: false
  alias Bg.Core.Repo

  for name <- [
    :task_status, :task_importance, :org_role_kind, :notification_kind,
    :subscription_status, :webhook_delivery_status
  ] do
    test "Postgres enum #{name} exists" do
      %{rows: [[row]]} =
        Repo.query!("SELECT 1 FROM pg_type WHERE typname = $1", [Atom.to_string(unquote(name))])

      assert row == 1, "expected pg_type row for #{name}"
    end
  end

  test "task_status enum has the documented members in spec order" do
    %{rows: rows} =
      Repo.query!("""
      SELECT enumlabel FROM pg_enum
      WHERE enumtypid = 'task_status'::regtype
      ORDER BY enumsortorder
      """)

    assert Enum.map(rows, &hd/1) == ~w(backlog todo in_progress in_review done cancelled)
  end
end
```

**Mandatory:** the iteration uses `for … do … unquote(name)` because the `test` macro expands in a module scope, which doesn't see closure variables from `Enum.each`. If you write `Enum.each(@names, fn name -> test "..." do ... name ... end end)`, `name` will be undefined inside the test body — `for/unquote` is the fix.

GREEN step: write the migration file above, `mix ecto.migrate`, run the test, watch it go green. Each enum family is one `execute/2` block; one migration per family is the cleanest, but putting all families in a single file is also fine and simplifies ordering.

REFACTOR step: if you used `mix ecto.migrate` against a partial set of enums, drop them in `down/0` before adding new ones so a rollback works mid-flight.

## Common mistakes

- **Adding new enum values without a migration.** Postgres enum values are ordered at creation; adding a new value requires `ALTER TYPE task_status ADD VALUE '...'` in its own migration. Don't try to be clever with `Ecto.Enum`'s allowed list — the Postgres-level constraint wins.
- **Using `unique_index` on an enum column.** Indexes on enum columns work fine, just ensure they're partial or normal (the underlying type is `text`-compatible).
- **Dropping a type that other tables still reference.** Ecto won't tell you; Postgres will refuse. Always check the dependency tree with `\\dT+ <type_name>` or query `pg_depend` before `DROP TYPE`. The `down/0` should drop columns referencing the type before the type itself.
- **Renaming an enum value.** Postgres 10+ supports `ALTER TYPE … RENAME VALUE …`. Add this as a separate migration to keep history clean.
- **Forgetting `type: :string` on the Ecto.Enum field.** Without it, Ecto tries to use the ATOM as the storage type and fails to map to Postgres. Compile error or runtime error depending on the field; either way, the symptom is "Postgres says my enum is invalid."

## When to add a new enum value vs. a new table

If the enum family starts small (4 values) and is highly likely to grow into double digits, prefer a join table (`xxx_type` or `xxx_kind`) over adding enum values forever. Enum values are schema migrations; join tables are inserts. For v2's 12 enum families (per design/v2/03-DATA-MODEL.md § "Schema-level conventions"), none are anticipated to exceed 8 values, so enums are the right call.

## Relationship to the project's auth migration

If `phx.gen.auth` runs *after* your enums (which is the Phase 1.2 → 1.3 order in the build sequence), gen.auth will see the enum types and create its own `user` tables without trying to make them — that's fine. If gen.auth runs *before* your enums, the generated `user` schema may use plain `:string` for enum-equivalent fields, and your later enum migration may end up trying to alter a column type. Default to: **enums first, then `phx.gen.auth`.**

## Schema-migration TDD (creating tables + unique indexes)

Same RED→GREEN→REFACTOR cycle as the enum recipe above, but for `create table` migrations. Use this for every regular table-and-index migration under `priv/repo/migrations/`.

### RED step: table load test + unique-constraint prove

```elixir
defmodule Bg.Schema.OrgProjectMigrationsTest do
  use Bg.Core.DataCase, async: false
  alias Bg.Core.Repo

  describe "table existence" do
    test "organizations" do
      assert table_exists?("organizations")
    end
    # ... one test per table in this migration
  end

  describe "schema module maps to its table" do
    test "Bg.Organizations.Organization" do
      assert Bg.Organizations.Organization.__schema__(:source) == "organizations"
    end
    # ...
  end

  test "organizations.slug is unique at the DB level" do
    Repo.insert!(%Bg.Organizations.Organization{name: "Acme", slug: "acme"})

    assert_raise Postgrex.Error, ~r/duplicate key value/, fn ->
      Repo.query!(
        "INSERT INTO organizations (name, slug, plan, seats, seats_used,
         inserted_at, updated_at)
         VALUES ($1, $2, 'solo', 1, 0, now(), now())",
        ["Acme 2", "acme"]
      )
    end
  end

  defp table_exists?(table) do
    Repo.query!("SELECT to_regclass('public.#{table}')::text IS NOT NULL", [])
    |> Map.get(:rows)
    |> hd()
    |> hd()
    |> Kernel.==(true)
  end
end
```

Three things to notice:

1. **`to_regclass('public.<table>')::text IS NOT NULL`** is the canonical Postgres probe for "does this table exist?" — returns `true`/`false` cleanly. Robust against case-folding and schema naming.
2. **`Repo.query!` for the duplicate-INSERT, not `Repo.insert!`.** Ecto's insert wraps unique violations in `Ecto.ConstraintError`; the raw SQL path throws the raw `Postgrex.Error`, which is what the test wants to assert when the design's intent is "the DB enforces uniqueness, not the application." If you're testing a *changeset-level* constraint, then `Repo.insert!` + `assert_raise Ecto.ConstraintError` is the right shape — but for migration-load tests, the DB layer is what's being proven.
3. **Hardcode table names in the test bodies** — do not iterate. The `for … do; test "..." do … end end` pattern fails because `test` is a macro that expands in module scope, and the closure binding from `for`/`Enum.each` doesn't cross into the macroexpansion. See SKILL.md "Pitfalls": "The unquote-in-test-name trap." For ≤ 20 tables per migration, hardcoded `describe "..." do` blocks read better anyway.

### Multi-column FK / unique pairing

When a migration includes a composite unique index (e.g. `task_dependencies` unique on `task_id + depends_on_task_id + kind`), write the *first* row via the schema layer (so the test gets a real `task_id` value), then the second row via raw SQL hitting the unique violation. The schema-layer insert validates the columns, the SQL path probes the constraint.

```elixir
test "task_dependencies unique (task_id, depends_on_task_id, kind)" do
  org = Repo.insert!(%Bg.Organizations.Organization{name: "Acme", slug: "acme"})
  project = Repo.insert!(%Bg.Projects.Project{organization_id: org.id, name: "Web", key: "WEB"})
  task_a = Repo.insert!(%Bg.Tasks.Task{organization_id: org.id, project_id: project.id, title: "A"})
  task_b = Repo.insert!(%Bg.Tasks.Task{organization_id: org.id, project_id: project.id, title: "B"})

  Repo.query!(
    "INSERT INTO task_dependencies
     (organization_id, task_id, depends_on_task_id, kind, inserted_at, updated_at)
     VALUES ($1, $2, $3, 'blocks', now(), now())",
    [org.id, task_a.id, task_b.id]
  )

  assert_raise Postgrex.Error, ~r/duplicate key value/, fn ->
    Repo.query!(
      "INSERT INTO task_dependencies
       (organization_id, task_id, depends_on_task_id, kind, inserted_at, updated_at)
       VALUES ($1, $2, $3, 'blocks', now(), now())",
      [org.id, task_a.id, task_b.id]
    )
  end
end
```

### GIN indexes (jsonb / array / tsvector)

For `CREATE INDEX … USING GIN (…)` on jsonb columns like `notifications.payload`, `activity_logs.metadata`, `saved_views.filters`:

```elixir
test "notifications.payload has a GIN index" do
  %{rows: rows} =
    Repo.query!(
      "SELECT 1 FROM pg_indexes
       WHERE tablename = $1 AND indexname = $2",
      ["notifications", "notifications_payload_gin"]
    )
  assert length(rows) == 1
end
```

`pg_indexes.indexname` is the public catalog; `pg_indexes.indexdef` gives the full `USING GIN (…)` clause if you need to assert the operator family too.

### Indexes on columns declared with `:bigint` placeholders

When a `user_id` column is `:bigint` (because `users` lands later with `phx.gen.auth`), the FK isn't declared yet but the test still needs to verify it. The pattern:

1. Declare `:bigint` in the migration with no `references/2` wrapper.
2. Schema module: `field :user_id, :integer` (Ecto 3.13 doesn't know `:bigint` — see SKILL.md pitfall).
3. Test: the unique/FK proves skip the column entirely, or hit it via raw SQL with a literal `user_id = 7`. Pre-flight the parent row with raw `Repo.query!(...)` if the row has NOT NULL constraints on the `:bigint` placeholder; the schema layer won't let you build an instance without the field.

### Anti-failure: how NOT to test

- ❌ Don't write a test that calls `Bg.Some.list/0` and asserts on the result — that's a context test, not a migration-load test. The point of these tests is "the migration ran and the SQL is what we expect," not "the context layer works."
- ❌ Don't `assert Bg.Organizations.Organization.__schema__(:fields) == [:id, :name, …]`. The fields list is sourced from the schema module's `field/2` macro, not from the migration. Schema-vs-mismatch assertions belong to a separate "schema reflects migration" structural check (Credo + DBGenerator diff, or a custom Mix task), not to per-migration tests.
- ❌ Don't reuse the `DataCase` sandbox for cross-migration FK tests. `DataCase` rolls each test back; FK constraints across migrations (e.g. `notifications.message_id → messages.id` in step 9 after `messages` lands in step 5) require both rows to commit. If you find yourself wanting to assert cross-migration constraints, run the test in a separate migration-load test that uses `Repo.query!` (no sandbox), or split into per-migration assertions only.

### Verified against Ecto 3.13.6 + Postgres 16

This is the canonical pattern for Phase 1.2-style schema rollouts in the blackgem-suite v2 build, but the shape applies to any Ecto 3.13 / Postgres 16 project that ships migrations as part of a phased rollout (Phase 1.2 shipped 16 migrations over the same session using exactly this recipe across 6 test files, 50+ tests, all red before migrate and green after). If you find yourself wanting to write a test that *doesn't* fit the shape — list-of-fields assertions, FK-cross-migration tests, or schema-layer tests — that's a signal to write a *different* test, not to bend this recipe.

See also: `phx-new-app-surface-matrix.md` for the broader question of which flag generates what; `phoenix-1.8-audit-patterns.md` for audit-time patterns; the test recipe is foreshadowed in this file and used in the Phase 1.2 plan at `.hermes/plans/2026-08-02_phase-1-2-schemas.md`.
