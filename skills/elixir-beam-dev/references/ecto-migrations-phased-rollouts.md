# Ecto migrations in an umbrella: phased rollout patterns

A focused resource for the Blackgem Suite v2-style workflow: shipping the full canonical schema in one umbrella (`apps/bg_core`) before `phx.gen.auth` adds the `users` table. Captures the patterns that emerged during Phase 1.2 of `~/repos/blackgem_v2` (12 migrations across 18 schema modules, all green before any auth was generated) and the Task 1.2.1 follow-up that promoted 48 deferred `:bigint` FKs to real constraints.

## The whole-flow mental model

You're shipping a multi-table schema in dependency order. Each migration creates one family of tables. Each schema module is co-located with its table. Tests verify both DB shape AND schema-shape-match. Every migration is one commit; every commit is one RED→GREEN cycle.

The pattern repeats verbatim. Read it once, then iterate.

## Per-migration checklist

Every migration in this kind of rollout has the same shape:

- Migration file: `priv/repo/migrations/YYYYMMDDHHMMSS_<step>.exs`
- `change do` for additive-only migrations; explicit `up/0`/`down/0` for the migration that creates native Postgres types (enums) because the reverse-DDL order matters
- Every PK: `add :id, :bigserial, primary_key: true` (the umbrella spec calls for `bigserial` on every table per `design/v2/03-DATA-MODEL.md` § "Schema-level conventions")
- Every FK to a `bigserial` PK: `references(:other_table, type: :bigint, on_delete: :delete_all)` — `type: :bigint` is mandatory; `on_delete: :delete_all` maps to PG CASCADE
- FK columns whose target is `users`: bare `:bigint` (no `references/2`) until `phx.gen.auth` lands in Task 1.3. Add FK constraints in a follow-up migration. Comment the debt in the schema module's `@moduledoc` so the file explains itself.
- Don't `create index` on FK columns that `references/2` already covers — it crashes with `42P07 duplicate_table`. Use `create index(:table, [:fk_col, :other_col, ...])` only for composite queries.
- Don't `:cascade` on `on_delete` — see the `:cascade` pitfall in SKILL.md
- Schema module: `field :fk_id, :integer` for the FK column (NOT `:bigint`, Ecto 3.13 rejects that), but the *underlying column is `:bigint`*. Ecto's `:integer` type loads fine from an `int8` column.

## Postgres-native enum types

The first migration must create every enum family the project uses via raw SQL. Ecto's schema DSL doesn't manage `CREATE TYPE`.

```elixir
# priv/repo/migrations/YYYYMMDDHHMMSS_create_enums.exs
defmodule MyApp.Repo.Migrations.CreateEnums do
  use Ecto.Migration

  def up do
    execute("CREATE TYPE task_status AS ENUM ('backlog','todo','in_progress','in_review','done','cancelled')")
    execute("CREATE TYPE task_importance AS ENUM ('low','medium','high','urgent')")
    # ... one execute/2 per enum family
  end

  def down do
    execute("DROP TYPE task_importance")
    execute("DROP TYPE task_status")
    # DROP in REVERSE order — PG refuses to drop a type still referenced
  end
end
```

**Don't use `change/0` for this migration.** The reverse-DDL order matters (last-created is first-dropped) and Ecto's reversible migration DSL doesn't know that.

## Test pattern (RED→GREEN, one migration step at a time)

The canonical test file looks like this. No `for` + `unquote` gymnastics; no `Enum.each` over closures (those don't propagate into the test macro); no dynamic test names. Plain `describe / test` blocks with hardcoded table names. Helper for `table_exists?/1` lives at the bottom of the file.

```elixir
defmodule MyApp.Schema.TasksMigrationTest do
  use MyApp.DataCase, async: false
  alias MyApp.Repo

  describe "table existence" do
    test "tasks" do
      assert table_exists?("tasks")
    end
    test "task_dependencies" do
      assert table_exists?("task_dependencies")
    end
    # ... one assertion per table in this migration step
  end

  describe "schema module maps to its table" do
    test "MyApp.Tasks.Task" do
      assert MyApp.Tasks.Task.__schema__(:source) == "tasks"
    end
    # ...
  end

  test "tasks unique (project_id, status, position) is enforced" do
    # raw SQL because Repo.insert! translates unique_violation to Ecto.ConstraintError
    Repo.query!("INSERT INTO …", [...])
    assert_raise Postgrex.Error, ~r/duplicate key value/, fn -> … end
  end

  defp table_exists?(table) do
    Repo.query!("SELECT to_regclass('public.#{table}')::text IS NOT NULL", [])
    |> Map.get(:rows) |> hd() |> hd() |> Kernel.==(true)
  end
end
```

### Why raw SQL for uniqueness tests

`Repo.insert!/1` translates PostgreSQL's `unique_violation` (`23505`) into `Ecto.ConstraintError`. If the test asserts on the DB-level constraint (which is the actual production concern — was the unique index created?), matching `Postgrex.Error` is the right thing. Insert via `Repo.query!("INSERT INTO ...")`. It returns the raw `Postgrex.Error` on constraint violation, which `assert_raise` can match.

If you're testing the Ecto changeset layer (e.g. validating that `unique_constraint/3` was declared), match `Ecto.ConstraintError` instead. Different test, different matcher.

### Why `describe / test` over `for` + `unquote`

Three reasons, all confirmed in practice:

1. The `test` macro expands in module scope, not in the closure scope created by `Enum.each(fn -> test … end)`. Closures can't propagate into the macro-expanded test bodies, so `name` is undefined. The `for` form works (compile-time unquote), but the test *name string* cannot use `unquote` because it's a regular Elixir expression at module-compile time, not inside `quote`.

2. Plain `test "tasks" do … end` blocks read like the documentation. Anyone running `mix test --trace` sees the table-by-table breakdown.

3. The `for` + `unquote` trick scales but it's brittle. If you have ≤ 20 tables, the hardcoded form is more durable across Elixir/Ecto upgrades. Use the `for` form only when you have many similar cases (12 enums, FK matrices).

## Indexing rules (in priority order)

1. **Auto-index on every FK column from `references/2`.** Don't reproduce.
2. **Composite indexes on multi-column queries.** `create index(:tasks, [:project_id, :status, :position])` for kanban ordering; the auto-index on `tasks.project_id` is unused for this specific query, so the composite wins. Document with a comment in the migration.
3. **Unique composite indexes for explicit constraints.** `create unique_index(:task_tags, [:task_id, :tag_id])`. The unique constraint owns its own index; you don't get a separate one.
4. **GIN indexes on JSONB / array columns** via raw `execute("CREATE INDEX … USING GIN (column)")`. Required for `tasks.labels` (text[]), `saved_views.filters` (jsonb), `activity_logs.metadata` (jsonb). Ecto's `create index` doesn't support `USING GIN` syntax directly.

## FK constraint placeholder pattern

When you ship a table with a `*_user_id` column whose target (`users`) doesn't yet exist:

```elixir
# Migration
create table(:projects, primary_key: false) do
  add :id, :bigserial, primary_key: true
  add :organization_id, references(:organizations, type: :bigint, on_delete: :delete_all), null: false
  # No references(:users, ...) — users table ships in Task 1.3 via phx.gen.auth
  add :created_by_user_id, :bigint
  # ...
end
```

```elixir
# Schema module
schema "projects" do
  belongs_to :organization, MyApp.Organizations.Organization
  field :created_by_user_id, :integer
  # ...
end
```

`on_delete: :nilify_all` is the right choice for soft references per `01-PRINCIPLES.md` — when a user is deleted, the FK becomes NULL rather than cascading and nuking the row.

### Promoting the placeholder to a real FK (Task 1.2.1 in Blackgem v2)

Once `users` lands, the placeholder needs to become a real FK constraint. Two approaches; pick by column state.

**A. Column doesn't exist yet (e.g. you're adding a brand-new FK column):** use `alter/2` + `modify/3` with `from:`. Ecto drops and recreates the column with the FK in one shot.

```elixir
def change do
  alter table(:projects) do
    modify :created_by_user_id,
      references(:users, type: :bigint, on_delete: :nilify_all),
      from: :bigint
  end
end
```

**B. Column already exists as `:bigint` (the actual Phase 1.2 → 1.2.1 case at scale):** the column shape is right; only the *constraint* is missing. **Do not use `modify ... from: :bigint`** — it works but it drops the column and recreates it (data loss for any populated tables, cascading effect on any other schema reading from it, harder to audit at scale when you have 48 columns to promote). The right primitive is `ALTER TABLE ... ADD CONSTRAINT`, which adds the constraint without touching the column.

Recipe for the `@promotions` list + `add_fk_stmt/4` helper:

```elixir
defmodule MyApp.Repo.Migrations.PromoteDeferredBigintFks do
  use Ecto.Migration

  # [{table, column, ref_table, on_delete_atom}, ...]
  @promotions [
    {"organization_members", "user_id", "users", :cascade},
    {"organization_members", "invited_by_user_id", "users", :"set null"},
    {"projects", "created_by_user_id", "users", :"set null"}
    # ... one entry per deferred FK in the schema
  ]

  defp add_fk_stmt(table, column, ref_table, on_delete) do
    on_delete_sql =
      case on_delete do
        :cascade -> "CASCADE"
        :"set null" -> "SET NULL"
        :restrict -> "RESTRICT"
      end

    "ALTER TABLE #{table} ADD CONSTRAINT #{table}_#{column}_fkey " <>
      "FOREIGN KEY (#{column}) REFERENCES #{ref_table}(id) ON DELETE #{on_delete_sql}"
  end

  def up do
    for {table, column, ref_table, on_delete} <- @promotions do
      execute(add_fk_stmt(table, column, ref_table, on_delete))
    end
  end

  def down do
    @promotions
    |> Enum.reverse()
    |> Enum.each(fn {table, column, _ref, _on_delete} ->
      execute("ALTER TABLE #{table} DROP CONSTRAINT #{table}_#{column}_fkey")
    end)
  end
end
```

**Three rules that bite if you skip them:**

1. **One `ALTER TABLE` per `execute/2` call — never a multi-statement string.** Postgrex's prepared-statement protocol rejects multi-command strings with `ERROR 42601 (syntax_error) cannot insert multiple commands into a prepared statement`. The first instinct is to write `execute("""ALTER TABLE a ADD CONSTRAINT ...; ALTER TABLE b ADD CONSTRAINT ...;""")`. Don't. Iterate a list and emit one `execute/2` per FK. The recipe above is the only shape that runs.

2. **Name every constraint `<table>_<column>_fkey`.** Postgres convention; lets later migration tools introspect or drop cleanly. Names also make the `pg_constraint` audit query obvious.

3. **On-delete atom vocabulary for the `@promotions` list** uses Postgres vocabulary since you're emitting raw SQL: `:cascade` / `:"set null"` / `:restrict`. The Ecto DSL's `:delete_all` / `:nilify_all` values are NOT what you want here — they map to CASCADE / SET NULL but only inside `references/2`. The helper pattern-matches the raw-Postgres atom names; if you're tempted to use `:delete_all` in `@promotions`, you forgot which DSL you're in. (See the `:cascade` pitfall in SKILL.md for the equivalent Ecto-side trap.)

**Audit recipe — "did the constraint actually land with the right ON DELETE?":**

```elixir
# In a regression test, query pg_constraint for every promoted FK.
%{rows: [[ref]]} =
  Repo.query!(
    "SELECT confrelid::regclass::text
       FROM pg_constraint
      WHERE conname = $1 AND contype = 'f'",
    ["#{table}_#{column}_fkey"]
  )
assert ref == ref_table

# For ON DELETE behaviour, exercise the boundary in tests:
#   CASCADE   — delete parent, child vanishes; assert child count drops
#   SET NULL  — delete parent, child FK becomes NULL (verify with reload)
#   RESTRICT  — delete parent, raises FK violation
```

Don't trust that the migration "ran green" — that only confirms Ecto parsed the SQL, not that the constraint exists with the right semantics. **Verify-by-reverting:** drop the constraint with `ALTER TABLE ... DROP CONSTRAINT`, re-run the test, must go red. Then re-add via SQL and confirm green. Drop+re-add in the same session takes 5 seconds and is the canonical gate that your regression tests are tied to the constraint, not to coincidence. The Blackgem v2 Task 1.2.1 commit shipped 31 such tests; the protocol was run for both the constraint drop and the schema `belongs_to` revert.

### Schema module upgrade when the promotion lands

When the FK constraint lands in a follow-up migration, the schema module's `field :foo_id, :integer` declaration becomes `belongs_to :foo, TargetSchema`. Two shapes:

```elixir
# Plain case — the inferred foreign key name matches the column.
#   tasks.assignee_user_id (column) → tasks.assignee_user (assoc)
schema "tasks" do
  belongs_to :assignee_user, Bg.Accounts.User
end

# Custom foreign key name — when the column doesn't follow
# `<assoc_singular>_id` or you want a clearer association name.
#   projects.created_by_user_id (column) → projects.created_by_user (assoc)
schema "projects" do
  belongs_to :created_by_user, Bg.Accounts.User,
    foreign_key: :created_by_user_id
end
```

`foreign_key:` is the right tool when the column name doesn't end in `_id` (e.g. `last_read_message_id` → `last_read_message` reads better than the inferred `last_read_message_id_id`) or when you want a clearer association name (`created_by_user` reads better than `created_by`).

After the upgrade, the column stays in the `cast/3` list in `changeset/1` as `:assignee_user_id` / `:created_by_user_id` — Ecto's `belongs_to` exposes the `_id` field on the struct, and that's what `changeset` writes. Do NOT add `:assignee_user` (the association name without `_id`) to `cast/3` unless you want preload-override semantics; the FK-id field is the actual writer.

The user-visible payoff: `Repo.preload(struct, :association_name)` now works (it didn't when the schema declared a plain `:integer` field). Test it explicitly in the regression suite.

### `Repo.delete!/1` wraps FK violations in `Ecto.ConstraintError`

When a `RESTRICT` FK should fire and you assert against it via `Repo.delete!/1`, the exception you get is `Ecto.ConstraintError`, not `Postgrex.Error`. The message includes a changeset-shaped breakdown (`* "task_comments_author_user_id_fkey" (foreign_key_constraint)`) which doesn't match `~r/foreign key/` reliably across PG/Ecto versions.

To assert against the raw FK violation, bypass Ecto:

```elixir
assert_raise Postgrex.Error, ~r/foreign key/, fn ->
  Repo.query!("DELETE FROM users WHERE id = $1", [user.id])
end
```

Same pattern as the "Why raw SQL for uniqueness tests" paragraph above — `Repo.query!/1` doesn't translate the error, so you get the raw `Postgrex.Error` to match against. Use this in regression tests that prove `RESTRICT` blocks the parent delete. (`Ecto.ConstraintError` is the right matcher when you're testing the changeset layer — declaring `foreign_key_constraint/3` with the constraint name. Different test, different matcher.)

### Test database vs dev database

Ecto's umbrella `config/test.exs` sets `database: "blackgem_v2_test#{System.get_env("MIX_TEST_PARTITION")}"`, separate from dev's `blackgem_v2_dev`. **Anything you do via `mix run` (or `psql` against the dev DB) does not affect what `mix test` sees.** If a test fails on a constraint that you "just dropped" with `mix run`, you dropped it in the wrong database.

For verify-by-reverting-the-FK-constraint: do the drop+re-add against the TEST database. Easiest way: `PGPASSWORD=postgres psql -U postgres -h localhost -d blackgem_v2_test -c "ALTER TABLE … DROP CONSTRAINT …"`, then `mix test test/bg/schema/...`, then restore the constraint with another `psql ... ADD CONSTRAINT ...`. Don't forget to restore — leaving the test DB broken will bite the next session.

### The tracked-debt requirement (binding)

The placeholder pattern only stays safe if the FK promotion step is **tracked in the build sequence**, not just in the migration moduledoc. A common failure mode that shipped in Blackgem v2's Phase 1.2:

1. Migration moduledoc says "FK constraint is added in a follow-up migration."
2. The follow-up migration is never written.
3. No row in `09-BUILD-SEQUENCE.md` names the promotion.
4. `phx.gen.auth` ships `users` and the FKs stay as bare `bigint` indefinitely — silently violating the design's referential-integrity guarantees at the DB layer.

**Audit protocol when shipping a placeholder migration:**

- Every placeholder FK column must have a build-sequence row naming when it gets promoted (e.g. `Task 1.2.1 — promote deferred bigint FK columns to references(...)`).
- That row must explicitly reference the moduledocs that admitted the deferral, so the next agent (or you, six weeks later) can find the debt.
- The follow-up row should be marked as a **prerequisite of the next task that depends on `users`** (e.g. Task 1.3's row says "run 1.2.1 immediately after"). Without that line, the build sequence's natural ordering allows 1.3 → 1.4 to ship without the FKs ever landing.

**Audit recipe:**

```bash
# Find every moduledoc that admits a deferred FK
grep -rl 'follow-up migration\|promoted in\|added in a follow' \
  apps/bg_core/priv/repo/migrations/

# Cross-check against the build sequence — every moduledoc admission
# needs a corresponding row in 09-BUILD-SEQUENCE.md
```

A mismatch (moduledoc admits deferral, no build-sequence row) is the exact signal the session-level audit found. Treat it as a real bug, not a future-task hint.

**Concrete sign when ticking a build-sequence row:** if the row's note says "Migrations 1-N shipped, schema modules for every table" but `grep -c 'references(:users' apps/bg_core/priv/repo/migrations/*.exs` returns 0, the FK promotion row hasn't landed yet. Tick with the corrected scope, or land the promotion migration first.

## Schema module factory pattern

Every schema module follows the same shape:

```elixir
defmodule MyApp.Resources.Resource do
  use Ecto.Schema
  import Ecto.Changeset

  @primary_key {:id, :id, autogenerate: true}

  schema "resources" do
    belongs_to :organization, MyApp.Organizations.Organization
    # ... other belongs_to + fields
    field :some_user_id, :integer  # placeholder FK to users, NOT :bigint
    timestamps(type: :utc_datetime)
  end

  def changeset(attrs) do
    %__MODULE__{}
    |> cast(attrs, [...])  # mirror the schema field list exactly
  end
end
```

Always generate the `changeset/1` alongside the module in the same commit. Two-step protocol:

1. Schema module with no changeset function (`cast` not yet wired).
2. Add `changeset/1` in a follow-up commit that's the trigger for context functions (Task 2.2 work) — for now, keep them dumb.

Phase 1.2 only ships `cast`-only changesets because context function bodies are Task 2.2 work. Don't write `validate_required` etc. in this phase.

## Commit granularity

One commit per migration step, per the plan in `.hermes/plans/YYYY-MM-DD_phase-1-2-schemas.md`:

```
feat(bg_core): Phase 1.2 step 1 — create Postgres enum types
feat(bg_core): Phase 1.2 steps 3+4 — orgs, roles, permissions, projects
feat(bg_core): Phase 1.2 steps 5+6+7 — tasks, milestones, documents
...
```

Forensic history, easy to bisect, easy to roll back. If you want bigger commits, group by STEP (e.g. step 5+6+7 = tasks + milestones + documents in one commit) — that still produces readable history.

For the follow-up promotion (Task 1.2.1 in Blackgem v2), one commit is correct: a single promotion migration + N schema `belongs_to` upgrades + a regression test file. Don't split the schema upgrades per table — the design intent is "every deferred FK gets promoted in one coordinated step", and splitting creates intermediate states where some FKs are constrained and some aren't.

## Pre-commit gate per migration

After every migration:

```bash
mix precommit     # compile --warnings-as-errors + format + test
```

If `mix precommit` reports a warning, the schema module or migration has a problem — stop and fix before the next migration. Common culprits specific to this work:

- Grouped-clause warnings (move functions next to each other).
- Unused alias (the schema modules import `Ecto.Changeset` even when `changeset/1` is unused — that's fine in this phase because the function exists; but unused aliases from extracted helpers do crash `mix precommit`).
- Documentation warnings from `@moduledoc` with leading blank lines.

The canonical structural check is `.hermes/scaffold_acceptance.sh` (see earlier in this skill), but it covers umbrella structure, not per-migration shape. The `describe "table existence"` + `describe "schema module maps to its table"` pattern in the test file IS your migration-shape check.

## What this doc doesn't cover

- Context function bodies (Task 2.2 — `Bg.Projects.create_project/2` etc.). Phase 1.2 only ships migration + schema. Context function work lives separately.
- Auth flows and `current_scope` plumbing (Task 1.3). Touching `users` schema or seeding happens in Task 1.3.
- Boundary enforcement at compile time (Phase 1.6). The structural check is currently in `.hermes/scaffold_acceptance.sh`; Phase 1.6 replaces it with a Credo rule.