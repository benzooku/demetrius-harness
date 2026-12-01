# Oban worker integration in Phoenix 1.8 umbrellas

The recipe for shipping durable background workers (recurring-task spawn,
email send, report generation, webhook delivery, notification fan-out)
in a Phoenix 1.8 umbrella with `bg_core`-style architecture. Distilled
from blackgem_v2 Task 2.3 (2026-08-11).

## When this matters

You're adding Oban workers to a project where:

- the `bg_core`-style umbrella has a single `Ecto.Repo` and a single
  authorization layer (`Bg.Authz.assert_can!/3`) that takes a
  `%Scope{}`,
- every mutating context function calls `Bg.ActivityLogs.emit/2` on
  success,
- workers need to mutate rows AND emit activity-log entries (so they
  need a `%Scope{}`),
- self-hosters override the queue topology at runtime via an env var,
  and
- the test suite has to keep working with `mix precommit` as the gate.

The six things that bite, in order.

## 1. The "background identity" problem

Workers don't have a human user. `Bg.Authz.assert_can!/3` takes a
`%Scope{}` and returns `:ok | no_return()`. `Bg.ActivityLogs.emit/2`
takes a `%Scope{}` too. The shape of the resolution is:

```elixir
# Bg.Authz.can?/3 short-circuits to true for any scope whose
# organization_member.org_role has {kind: "owner", is_system: true}.
def can?(
      %Scope{organization_member: %{org_role: %{kind: "owner", is_system: true}}},
      _resource,
      _action
    ),
    do: true
```

This means a **synthetic owner scope** is the canonical background-job
identity. The clean shape:

```elixir
# Bg.Accounts (or wherever your Scope module lives)
def system_scope_for_org(org_id) do
  org = Bg.Organizations.get_organization!(org_id)
  system_role = Bg.Organizations.get_system_owner_role!(org_id)
  member = %Bg.Organizations.OrganizationMember{
    organization_id: org_id,
    org_role: system_role
  }
  {:ok, %Scope{user: nil, organization: org, organization_member: member}}
end
```

Re-export as `Bg.Authz.system_scope_for_org/1` so workers don't have
to alias `Accounts`. Two pitfalls:

1. The `organization_member` MUST be preloaded with
   `org_role: [:permissions]` at construction time. If you build a raw
   `organization_member` row and pass it to `can?/3`, the
   `effective_keys/1` call chain will hit
   `Ecto.Association.NotLoaded` and crash. The preloaded role lookup
   belongs in the `system_scope_for_org/1` function, not in each
   worker.
2. `user: nil` is fine for `can?/3` (it short-circuits on the role)
   but breaks any function that does `scope.user.id` directly. Audit
   every emit/2 callsite that defaults `actor_user_id` to
   `scope.user.id` — the worker must pass `actor_user_id: nil`.

If `activity_logs.actor_user_id` is NOT NULL at the DB level, you
have a choice: (a) make the column nullable (one-line migration,
legitimate scope expansion for system-emitted events), or (b) seed a
per-org "system" user. Pick (a) unless the design has a specific
reason to attribute every audit row to a real user.

## 2. Queue topology — the source of truth

The queue list (e.g. `[default: 10, mailers: 5, webhooks: 20, reports: 2]`)
lives in `02-ARCHITECTURE.md` § "bg_core". Every queue the project
ships has to appear in `Oban.config() |> Keyword.get(:queues)` at
boot time, **even if no worker for that queue exists yet**. Otherwise
`use Oban.Worker, queue: :webhooks` falls back to `:default` and
your isolation is silently lost.

Three config files change:

```elixir
# config/config.exs — shared defaults.
#
# IMPORTANT: `Oban.Plugins.Cron` is registered as a Plugin via the
# `plugins:` keyword on the Oban config — NOT as a sibling child
# of `Oban` in `application.ex`. See § 4 below for the full rule
# and the boot-error you'd hit if you get it wrong.
config :bg_core, Oban,
  engine: Oban.Engines.Basic,
  queues: [default: 10, mailers: 5, webhooks: 20, reports: 2],
  plugins: [
    {Oban.Plugins.Cron, crontab: [
      {"*/5 * * * *", Bg.Workers.RecurringTasks}
    ]},
    {Oban.Plugins.Lifeline, exit_timeout: 30}
  ]

# config/test.exs — synchronous, no supervisor.
# Keep the plugins: list here aligned with config.exs so boundary
# tests that introspect Application.get_env see the same shape.
config :bg_core, Oban, testing: :inline

# config/runtime.exs — BG_OBAN_QUEUES override
oban_queues = System.get_env("BG_OBAN_QUEUES")
if oban_queues do
  parsed = parse_oban_queues(oban_queues)
  config :bg_core, Oban, queues: parsed
end
```

The `BG_OBAN_QUEUES` parser must handle:
- whitespace: `"default: 10, mailers: 5"` (spaces around `:` and `,`)
- missing-queue: `"default:10"` (drops `mailers` entirely — falls back
  to default, with a `Logger.warning`)
- bad value: `"default:banana"` (rejected, with the same warning)

A robust parser:

```elixir
defp parse_oban_queues(str) do
  str
  |> String.split(",", trim: true)
  |> Enum.reduce_while({:ok, []}, fn pair, {:ok, acc} ->
    case String.split(pair, ":", trim: true) do
      [name, limit] ->
        case Integer.parse(limit) do
          {n, ""} -> {:cont, {:ok, [{String.to_atom(name), n} | acc]}}
          _ -> {:halt, {:error, {:bad_limit, pair}}}
        end
      _ ->
        {:halt, {:error, {:bad_pair, pair}}}
    end
  end)
  |> case do
    {:ok, pairs} -> Enum.reverse(pairs)
    {:error, reason} ->
      Logger.warning("BG_OBAN_QUEUES parse failed: #{inspect(reason)} — using default")
      [default: 10, mailers: 5, webhooks: 20, reports: 2]
  end
end
```

## 3. Worker placement

Workers live under `apps/bg_core/lib/bg_core/workers/`, NOT directly
under `apps/bg_core/lib/bg_core/`. The `workers/` subdirectory is
where the dispatcher and other tooling look for them; the path is
project-binding.

```elixir
# apps/bg_core/lib/bg_core/workers/send_email.ex
defmodule Bg.Workers.SendEmail do
  use Oban.Worker, queue: :mailers, max_attempts: 5

  alias Bg.Core.Mailer

  @impl Oban.Worker
  def perform(%Oban.Job{args: %{"to" => to, "subject" => subject} = args}) do
    email =
      Swoosh.Email.new()
      |> Swoosh.Email.to(to)
      |> Swoosh.Email.from({"Blackgem Suite", "no-reply@blackgem.local"})
      |> Swoosh.Email.subject(subject)
      |> Swoosh.Email.text_body(Map.get(args, "text_body", ""))

    with {:ok, _meta} <- Mailer.deliver(email),
         {:ok, scope} <- Bg.Authz.system_scope_for_org(Map.fetch!(args, "organization_id")) do
      Bg.ActivityLogs.emit(scope, verb: "sent", resource_type: "email", resource_id: 0)
      :telemetry.execute([:bg, :workers, :send_email], %{count: 1}, %{organization_id: scope.organization.id})
      :ok
    else
      {:error, reason} -> {:error, reason}
    end
  end
end
```

## 4. Cron registration — the Plugin-vs-child trap

`Oban.Plugins.Cron` (the cron scheduler) is an *Oban Plugin*, NOT a
standalone supervisor process. Plugins attach to the running `Oban`
instance via the `plugins:` top-level config — they are loaded by
Oban's own supervisor during `Oban.start_link/1`. There are two
ways to get this wrong, and both crash boot:

### Wrong shape #1 — `Oban.Plugins.Cron` as a sibling supervisor child

```elixir
# apps/bg_core/lib/bg_core/application.ex — DO NOT DO THIS
children = [
  ...
  {Oban, Oban.config()},
  {Oban.Plugins.Cron, crontab: [...]},   # ← crashes boot
  Bg.CoreWeb.Endpoint
]
```

Boot error:

```
** (ArgumentError) The module Oban.Plugins.Cron was given as a child to a supervisor
    (oban 2.23.1) lib/oban/plugins/cron.ex … :erlang.apply/3
```

`Oban.Plugins.Cron` exports `child_spec/1` that intentionally rejects
the supervisor-child form — it knows it belongs to Oban, not to the
user app's supervision tree.

### Wrong shape #2 — Plugin in `plugins:` but the dep isn't installed

If a project ships `{Oban.Plugins.Cron, crontab: [...]}` in the
`plugins:` config but `:oban_cron` is NOT in `mix.exs`/`mix.lock`
(the base `:oban` package does NOT include the cron plugin — it
lives in the separate `:oban_cron` package on Hex.pm), boot fails:

```
** (ArgumentError) invalid value for :plugins,
   plugin Oban.Plugins.Cron is invalid because it's missing an `init/1` function
    (oban 2.23.1) lib/oban/config.ex:105: Oban.Config.new/1
```

Oban's `Config.new/1` introspects each plugin module for an
`init/1` callback. Without the dep installed, `Oban.Plugins.Cron`
is a phantom module — the compiler is happy, but Oban's runtime
validator rejects it.

**Why this slips through `mix precommit`:** the registration is
gated to non-test envs (either explicitly with `Mix.env() != :test`
in the supervisor, OR because the `plugins:` config is empty in
`config/test.exs`). `mix test` never instantiates the Plugin, so the
missing dep / wrong shape only surfaces on a real boot (`docker
compose up`, `iex -S mix phx.server`, `mix run --no-halt`).

### Correct shape

```elixir
# 1. apps/bg_core/mix.exs — declare the dep
defp deps do
  [
    {:oban, "~> 2.18"},
    {:oban_cron, "~> 0.1"},           # ← required for Oban.Plugins.Cron
    ...
  ]
end

# 2. config/config.exs — Plugin via the Oban config
config :bg_core, Oban,
  repo: Bg.Core.Repo,
  queues: [default: 10, mailers: 5, webhooks: 20, reports: 2],
  plugins: [
    {Oban.Plugins.Cron, crontab: [
      # every 5 minutes
      {"*/5 * * * *", Bg.Workers.RecurringTasks}
    ]}
  ]

# 3. config/test.exs — strip plugins in test mode if they crash
#    the inline engine (the cron plugin only matters in non-test).
config :bg_core, Oban, testing: :inline, plugins: []

# 4. apps/bg_core/lib/bg_core/application.ex — DO NOT add the
#    Plugin to the user-supervisor children. The Plugin is loaded
#    by Oban's own supervisor.
def start(_type, _args) do
  children = [
    Bg.Core.Telemetry,
    Bg.Core.Repo,
    {Phoenix.PubSub, name: Bg.Core.PubSub},
    {Oban, Application.get_env(:bg_core, Oban)},   # ← carries plugins
    Bg.CoreWeb.Endpoint
  ]
  Supervisor.start_link(children, strategy: :one_for_one, name: Bg.Core.Supervisor)
end
```

The cron expression is a 5-field standard crontab (`* * * * *`).
The worker argument is a module atom, not a string.

### Audit recipe — did I leave the cron plugin half-wired?

Run all three; if any one fails, the Plugin is not actually loaded
in the running container, regardless of what the config file says:

```bash
# 1. Is the dep present?
grep -E '"(oban|oban_cron)"' mix.lock

# 2. Does the config reference the Plugin form (tuple with crontab)?
grep -A3 'plugins:' config/config.exs

# 3. Does the supervisor NOT list the Plugin as a sibling child?
grep -E 'Oban.Plugins.Cron|Oban.Cron' apps/bg_core/lib/bg_core/application.ex
# Expected: no matches (or only in a comment / disabled TODO).

# 4. Final check — does boot succeed and the plugin announce itself?
docker compose logs app | grep -i 'cron'
```

Captured from blackgem_v2 Task 3.5 follow-up (2026-08-13): the Task
3.5 subagent shipped `{Oban.Plugins.Cron, crontab: [...]}` as a
supervisor child (wrong shape #1) and never added the `:oban_cron`
dep (wrong shape #2). `mix precommit` stayed green because both
mistakes were test-mode-gated; only a fresh `docker compose up -d
app` on a wiped DB exposed the boot loop. The hot-fix was to disable
the registration entirely (TODO comment + append fix paths to the
plan file) until the proper wiring lands.

## 5. Test mode

```elixir
# config/test.exs
config :bg_core, Oban, testing: :inline
```

With `:inline` mode, `Oban.insert/2` runs the worker synchronously
in the test process. No Oban supervisor, no async, no retry. The
Ecto sandbox owns the connection for the worker's `perform/1`.

Two safe test patterns:

```elixir
# Pattern A: integration-shape test, async: false
use Bg.Core.DataCase, async: false

test "SendEmail enqueues and delivers" do
  assert {:ok, %Oban.Job{}} =
           Bg.Workers.SendEmail.new(%{to: "x@y", subject: "hi", organization_id: 1})
           |> Oban.insert()
  # job ran inline; check Swoosh.Test mailbox
  assert_email_sent("x@y", subject: "hi")
end
```

```elixir
# Pattern B: enqueue-only test, async: true OK
use Bg.Core.DataCase, async: true

test "RecurringTasks enqueues without running" do
  assert {:ok, %Oban.Job{}} =
           Bg.Workers.RecurringTasks.new(%{trigger: "manual_test"})
           |> Oban.insert()
end
```

Pick A for the worker body; pick B for the call sites that just
enqueue.

### Test-mode pitfalls from the worker integration story (Task 2.4)

Eight subtle gotchas that the boundary + worker test suites hit on
blackgem_v2 (2026-08-11). Each one wastes a round-trip if you don't
know it ahead of time:

1. **`Oban.config().queues == []` in `:inline` mode.** `Oban.Config.new/1`
   zeros out the queue list when `testing: :inline` or `:manual`
   (see `deps/oban/lib/oban/config.ex` line 94). A boundary test
   that asserts `Oban.config().queues |> Keyword.has_key?(:notifications)`
   will always fail. The source of truth is the application env:
   ```elixir
   Application.get_env(:bg_core, Oban) |> Keyword.get(:queues, [])
   ```
   This is the only path that returns the compile-time queue topology
   in test mode.

2. **`assert_enqueued/2` finds `[]` in `:inline` mode.** The job
   IS inserted, then immediately executed synchronously, then moved
   to `:completed` state. `Oban.Testing.job_exists?/2` filters on
   `state IN ["available", "scheduled", "suspended"]`. After inline
   execution the state is `:completed`, so the assertion fails.
   Workarounds: (a) drive the worker via `assert_email_sent` /
   `assert_received` / `refute_receive` for the side effects, or
   (b) use `perform_job/2` directly instead of `Oban.insert/2` when
   you want to bypass the queue entirely.

3. **`Ecto.Changeset.cast/4` requires a map, not a keyword list.**
   If your context fn takes `keyword()` opts (the common
   `Bg.Notifications.deliver/2` shape), build the cast attrs as a
   map internally:
   ```elixir
   attrs =
     %{recipient_user_id: ..., kind: ..., ...}
     |> Map.reject(fn {_k, v} -> is_nil(v) end)
   Ecto.Changeset.cast(%Notification{}, attrs, [:recipient_user_id, :kind, ...])
   ```
   Passing a keyword list to `cast/4` blows up with
   `Ecto.CastError: expected params to be a :map, got: [...]`.

4. **`Phoenix.PubSub.broadcast/3` requires the server name as the
   first argument.** `Bg.Core.PubSub` is just the `name:` registration
   on `Phoenix.PubSub`, NOT a wrapper module. The correct call is
   `Phoenix.PubSub.broadcast(Bg.Core.PubSub, "topic", msg)`. The
   `alias Bg.Core.PubSub` then `PubSub.broadcast(...)` pattern
   fails compile with `module is not available`.

5. **Source-slicing helpers from prior tasks walk to EOF.** The
   `slice_balanced/2` / `collect_balanced` shape (e.g. from
   `Task23CoverageTest`) scans from the function's `def` to the end
   of the file (it stops at list-exhaustion, not at depth 0). For
   a function that's the LAST one in the module, this is fine. For
   a function that's followed by more functions, the slice swallows
   the tail and trips false-positive `refute` assertions. The fix
   is a `greedy_function_source/3` helper that slices from
   `def name(` to the START of the next `def ` / `defp `:
   ```elixir
   defp greedy_function_source(mod, name, _arity) do
     source = read_full_module_source(mod)
     case :binary.match(source, "def #{name}(") do
       {start, _} ->
         rest = :binary.part(source, start, byte_size(source) - start)
         case find_next_def(rest) do
           :nomatch -> rest
           {next_offset, _} -> :binary.part(rest, 0, next_offset)
         end
       _ -> ""
     end
   end
   ```
   Used by `Task24CoverageTest` for the `mark_read!/2` source-grep
   assertions (the `upsert_preference/2` body that follows would
   otherwise trigger a false `refute Authz.assert_can!` failure).

6. **`Ecto.Enum` doesn't register `:enums` in `__info__(:attributes)`.**
   The canonical check is the parameterized mapping:
   ```elixir
   {:parameterized, {_mod, %{mappings: mappings}}} =
     Bg.Notifications.Notification.__schema__(:type, :kind)
   assert Enum.sort(Keyword.keys(mappings)) == @valid_kinds
   ```
   `Keyword.keys/1` (not `Map.keys/1`) — `mappings` is a keyword
   list, not a map.

7. **`Swoosh.TestAssertions.get_sent_mail/0` is private.** To drain
   the test mailbox when prior test fixtures have left emails
   (e.g. `user_fixture/2` fires a magic-link email during org setup),
   the workaround is to call `assert_email_sent(subject: "prior
   subject")` first — it pops the first matching email off the
   mailbox. Then the next `assert_email_sent(...)` matches the new
   email. Repeated `assert_email_sent` calls are the canonical way
   to drain a mailbox between assertions.

8. **Fixtures auto-enqueue via `Oban.insert/2` in `:inline` mode.**
   A `notification_fixture/2` that calls `Notifications.deliver/2`
   INLINE fires the dispatched worker before the test gets to drive
   it. If the worker test is asserting `perform_job/2` triggers
   side effects, the fixture has already triggered them. The fix
   is a `notification_fixture_raw/2` that inserts the row directly
   via `Repo.insert` (bypassing the context's auto-enqueue) so the
   test owns the worker invocation.

9. **Inline engine runs the worker synchronously INSIDE
   `Oban.insert/1`.** With `testing: :inline`, the call
   `WebhookDeliveryWorker.new(args) |> Oban.insert()` runs the
   worker's `perform/1` on the calling test process, in the same
   transaction context as the caller. This means a worker that
   raises (a transport error, a `Repo.transact` `ArgumentError`
   from the wrong return shape, an `Ecto.StaleEntryError` from a
   lost race) propagates back to the caller as if the caller had
   raised. A `dispatch/2` that called `enqueue_delivery/1` (which
   called `Oban.insert/1`) now appears to crash on a phantom
   `Req.post` failure in tests where the dispatcher is the unit
   under test, not the worker.

   The fix is a `try/rescue/catch` around the `Oban.insert/1`
   call so a worker raise cannot poison the caller's return value.
   For `Bg.Webhooks`, the call site is `safely_enqueue/1`:

   ```elixir
   defp safely_enqueue(%WebhookDelivery{id: id}) do
     try do
       case %{"delivery_id" => id}
            |> WebhookDeliveryWorker.new()
            |> Oban.insert() do
         {:ok, _job} -> :ok
         {:error, reason} ->
           Logger.warning("webhook delivery enqueue failed: #{inspect(reason)}")
       end
     rescue
       e -> Logger.warning("webhook delivery enqueue raised: #{Exception.message(e)}")
     catch
       kind, reason ->
         Logger.warning("webhook delivery enqueue #{kind}: #{inspect(reason)}")
     end
   end
   ```

   The pattern: `enqueue_delivery/1` is best-effort. The row is
   already inserted; the worker is the side-effect. A worker
   raise should be logged and dropped, not bubbled.

   **Symptoms that mean this pitfall hit:** a dispatch or redeliver
   test fails with a stack trace that names `Oban.Queue.Executor`
   / `Oban.Engines.Inline.execute_job` BETWEEN the caller's
   frames (so the raise originated in the worker, not the
   caller). Look for `Oban.Engines.Inline.insert_job` in the
   trace and check whether the worker has a `Repo.transact` /
   `cast/3` / HTTP-call bug that should have been caught by the
   worker's own tests, but instead is surfacing through the
   caller's tests.

## 6. Per-worker scope hygiene

Every worker that calls `Bg.Authz.assert_can!` or `Bg.ActivityLogs.emit/2`
needs the same two lines at the top of `perform/1`:

```elixir
def perform(%Oban.Job{args: %{"organization_id" => org_id} = args}) do
  with {:ok, scope} <- Bg.Authz.system_scope_for_org(org_id) do
    # ... worker body uses `scope` for everything that needs a Scope
  end
end
```

Don't pull the org_id out of the args and pass it to a context
function as a raw integer — context functions take `%Scope{}` and
will reject the call (or worse, accept a partial scope and silently
lose the authz check). The pattern is: build the scope once at the
top of `perform/1`, use it for every emit/assert_can, return
`{:ok, value}` on success.

## Verifying the integration

Three quick checks after wiring all six steps:

1. `mix compile --warnings-as-errors` — every worker compiles, no
   unused `Repo` aliases, no missing preloads.
2. `mix precommit` — at least one test per worker exercises the
   happy path AND one exercises a failure (retry / discard).
3. A boundary test that introspects the Oban supervisor and asserts
   every queue in the design doc has an entry. Pin this in
   `Task<phase>.Worker.ObanConfigCoverageTest` so removing a queue
   trips a regression.

If any check fails, the most common causes are (in order of
frequency): missing queue in `Oban.config()` (jobs go to
`:default`), un-preloaded `org_role` in `system_scope_for_org/1`
(`Ecto.Association.NotLoaded` in tests), and `Oban.Plugins.Cron`
declared as a sibling supervisor child instead of via `plugins:`
in the Oban config (see § 4 — wrong shape #1).

## Worked example

`~/repos/blackgem_v2/.hermes/plans/2026-08-11_task-2-3.md` is
the canonical 24 KB plan that wired Oban into the blackgem_v2
umbrella. The plan file's "Design decisions (binding)" section
documents the same six steps in the project-specific context.
