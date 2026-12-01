# Ecto raw-table queries (no schema module) — three silent gotchas

Companion to `references/ecto-schema-changeset-anomaly.md`. Scope: when a context function reads a table via raw-table `from(t in "table_name", ...)` instead of through a schema module. None of the three pitfalls appear until the field is actually used.

## Pitfall #1: Missing `select:` clause — `Ecto.QueryError` at field access

When you write:

```elixir
from(t in "tasks", where: t.organization_id == ^org_id) |> Repo.all()
```

The `t` is an "embedded" struct with no fields. Reading `t[:status]` or calling `Map.fetch!(t, :status)` raises:

```
** (Ecto.QueryError) queries that do not have a schema need to
explicitly pass a :select clause in query:
    from t0 in "tasks", where: t0.organization_id == ^1
```

The fix is to add `select:` either as a literal column list or with `map(t, [...])`:

```elixir
from(t in "tasks",
  where: t.organization_id == ^org_id,
  select: map(t, [:id, :status, :due_date, :completed_at])
)
|> Repo.all()
```

`map(t, fields)` projects to a `%{}` keyed by atoms, ready for `Map.get(&1, :status)` and pattern match. Do not omit `:select` and rely on the empty-struct return — the error is loud but avoidable, and it bites again every time the function is reused.

## Pitfall #2: `max(timestamp_col)` returns `NaiveDateTime`, not `DateTime`

Even with `select:` supplied, an aggregate like `max(l.inserted_at)` over a `:utc_datetime` column returns a **`NaiveDateTime`** (Postgres `timestamp without time zone` semantics on the aggregate side). If your module's `@type` promises `%DateTime{}` and your consumer calls `DateTime.compare(naive, other)`, you get:

```
** (FunctionClauseError) no function clause matching in DateTime.compare/2
    # 1: ~N[2026-08-14 21:44:28.000000]
    # 2: ~U[2026-07-15 21:44:28Z]
```

The fix is a `coerce_utc/1` shim that handles the three shapes the aggregate can return:

```elixir
defp coerce_utc(%NaiveDateTime{} = ndt) do
  case DateTime.from_naive(ndt, "Etc/UTC") do
    {:ok, dt} -> dt
    _ -> DateTime.utc_now(:second)  # graceful fallback, log if needed
  end
end

defp coerce_utc(%DateTime{} = dt), do: dt
defp coerce_utc(_), do: DateTime.utc_now(:second)
```

The fallback (`DateTime.utc_now(:second)`) is intentionally a sensible failure mode rather than `nil` — downstream `DateTime.compare/2` calls require a real `DateTime.t()`, and returning `nil` would crash every consumer. Log via `require Logger; Logger.warning(...)` if you want production-visibility on the coercion path.

This bites specifically when computing `last_active_at = max(activity_logs.created_at)` per user in a derived view (`Bg.People`). The struct's `@type` field is `DateTime.t()`, but the SQL aggregate is `NaiveDateTime` — the type contract and the wire shape disagree quietly.

## Pitfall #3: `from(t in "tasks")` doesn't preload associations

`from(t in "tasks")` is a raw table reference. Ecto cannot infer an `Ecto.Schema` for `tasks` (the schema module exists, but raw `from/2` doesn't bind it). If you `Repo.preload(t, [:user])` afterward, you get the association loaded on the typed struct — but if the raw `from/2` is your entry point and you forgot the preload, accessing `task.user.email` raises `#Ecto.Association.NotLoaded<…>`.

The fix is the same `select:` discipline as #1 — project the columns you actually need AND pre-preload via the schema module's `Repo.all(Bg.Tasks.Task)` form when you need associations. The raw `from(t in "table", ...)` form is best reserved for pure aggregates (`count`, `sum`, `max`) and column-projection reads where no association navigation is needed.

## When raw-table is the right choice

Counter-examples to the "always use the schema" instinct:

- **Cross-app reporting.** A `:bg_api` controller is allowed to read `tasks` directly via `from(t in "tasks", ...)` when it doesn't want to depend on the `:bg_core` schema module boundary. The select-clause + map-shape contract enforces the boundary.
- **Aggregations over multiple tables where the schema module doesn't fit.** A "project health score" derived view (`Bg.Projects.HealthScore.compute/2`) reads `tasks` raw, projects to a typed `task_row` shape, and computes the score in pure Elixir. Pulling the schema module into the pure-function module would couple it to Ecto beyond what's needed.

When you do go raw-table, the **minimal pattern** is:

```elixir
from(t in "table",
  where: ...,
  group_by: ...,
  select: %{key: agg_fn(t.col), ...}   # explicit projection; no association
)
```

## Arity-1 changeset builder — `Repo.insert!(%Schema{...})` direct path

Some `phx.gen.schema`-era schemas ship with an arity-1 `changeset/1` (attrs only, no struct arg) — common in the Phase 1.x v2 shapes where the schema is `cast(%__MODULE__{}, attrs, [...])` rather than `cast(struct, attrs, [...])`. Calling `Schema.changeset/2` raises `UndefinedFunctionError`.

When you need to insert a row from a context function AND the schema's `changeset/1` is arity-1:

```elixir
# WRONG — UndefinedFunctionError
%NotificationPreference{}
|> NotificationPreference.changeset(%{...})
|> Repo.insert()

# RIGHT — set every field directly on the struct
%NotificationPreference{
  organization_id: org_id,
  user_id: user.id,
  kind: "digest",
  channel: "email",
  enabled: true
}
|> Repo.insert!()
```

`Repo.insert!` on a fully-populated struct is the right tool for **fixture / seed paths** (tests, crons, one-shot bootstrap) where every field is known and you don't need validation. Production writes that take user input still need a `cast/3` wrapper — see `references/ecto-schema-changeset-anomaly.md` § "The recipe: context-side `cast/3` wrapper" for the context-side pattern.

This bite is the **direct counterpart** to the arity-1 anomaly: the schema's `changeset/1` is unusable for `Repo.update/1`, and for `Repo.insert/1` from a context that has all-field attrs, the only `changeset/1` is the arity-1 attrs-only version (also unusable for a typed `__MODULE__{}`). The bypass: the struct already is a fully-typed record — `Repo.insert!(%Schema{...})` reads the field declarations and writes the row directly, no changeset needed.

## Verified against

- blackgem_v2 Task 3.8 (2026-08-14): `Bg.People.last_active_index/1` hit Pitfall #2 (NaiveDateTime coercion); `Bg.Reports.project_task_counts/3` + `Bg.Projects.health_score_for_id/3` + `list_tasks_for_project/2` hit Pitfall #1 (select clause).
