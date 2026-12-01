# Plugin-system + behaviour-macro gotchas

Distilled from `blackgem_v2` Task 3.6 (2026-08-14) — building the
`Bg.Extensions.*` behaviour surface + `apps/bg_extensions` worked
examples + three verify-by-revert anchors. These are the footguns
the plan/docs don't say out loud. **Read this before shipping any
`use Bg.Extensions.<Behaviour>` macro or plugin registry.**

---

## 1. `Module.get_attribute/2` raises on compiled modules — use `module_info(:attributes)` instead

When a behaviour's `__using__/1` macro stores config in a custom
attribute via `Module.register_attribute(__MODULE__, :my_attr,
accumulate: true, persist: true)`, downstream code that wants to
read it from a compiled module **must not** use
`Module.get_attribute/2` or even `Module.get_attribute/3`. Both
raise:

```
** (ArgumentError) could not call Module.get_attribute/2 because
   the module Foo.Bar is already compiled. Use the Module.__info__/1
   callback or Code.fetch_docs/1 instead.
```

The working pattern is to read from `module_info(:attributes)`
which returns a keyword list:

```elixir
defp behaviour_attributes(module) do
  Code.ensure_loaded(module)
  attributes = module.module_info(:attributes)

  case Keyword.get(attributes, :behaviour_attributes) do
    nil -> nil
    list when is_list(list) -> List.first(list)
    other -> other
  end
end
```

The `:behaviour_attributes` key comes from the macro side:

```elixir
defmacro __using__(opts) do
  quote bind_quoted: [opts: opts] do
    Module.register_attribute(__MODULE__, :behaviour_attributes,
      accumulate: true,
      persist: true
    )

    @behaviour Bg.Extensions.TaskHook
    @behaviour_attributes %{kind: :task_hook, events: events, ...}
  end
end
```

`accumulate: true` makes the value a list of all assignments
(usually one entry per macro call). `persist: true` is what makes
the attribute readable after the module has compiled. **Both flags
are required** — without `persist`, the attribute evaporates after
compilation; without `accumulate`, the second `@behaviour_attributes
...` overwrites the first.

---

## 2. `apply/3` arity comes from the LIST length, not the macro

`apply(mod, :fun, args)` calls `mod.fun(args...)`. So `args` length
MUST equal the callback's arity. Subagent trap:

```elixir
# Bg.Extensions.TaskHook defines on_event/4:
def on_event(event, scope, task, metadata)

# Dispatch.call looks up by {:task_hook, :completed} (event is the KEY)
# Caller passes [scope, task, metadata] (3 args, NOT 4).
# Dispatcher should prepend the event: [event, scope, task, metadata] (4 args).

# WRONG — dispatcher prepending event when caller already included it:
Dispatch.call({:task_hook, :completed}, [event, scope, task, metadata])
# → apply(plugin, :on_event, [event, scope, task, metadata])
# → plugin.on_event/4 matches ✓

# ALSO WRONG — dispatcher not prepending but caller passes 3 args:
Dispatch.call({:task_hook, :completed}, [scope, task, metadata])
# → apply(plugin, :on_event, [scope, task, metadata])
# → plugin.on_event/3 → FunctionClauseError "function .../3 is undefined"
```

**Decision rule:** when the behaviour's callback signature includes
the lookup key (e.g. `:task_hook` callback takes the event), the
dispatcher MUST prepend the key to the caller's args. When the
callback signature does NOT include the lookup key (e.g.
`:notification_channel.deliver/3` where the kind is the key but the
args don't include it), the dispatcher must NOT prepend.

Symptom of getting it wrong: `function .../N is undefined or
private` where N is one off from expected.

---

## 3. `Version.parse/1` requires `X.Y.Z` — `"2.0"` fails

```elixir
iex> Version.parse("2.0")
:error

iex> Version.parse("2.0.0")
{:ok, %Version{major: 2, minor: 0, patch: 0}}
```

**Always use `"X.Y.Z"` in plugin defaults and tests.** If your
behaviour macro defaults `api_version: "2.0"` and the loader uses
`Version.parse/1` for an `api_version` guard, every plugin will
fail to load — silently, because the parse-failure branch returns
`:incompatible`.

Symptom: `Loader: refusing Foo.Plugin — api_version "2.0" is
incompatible with bg_core 0.1.0`.

The behaviour default for `api_version` MUST be a fully-qualified
semver string. Same goes for test fixtures that declare
`api_version: "0.1"` — use `"0.1.0"`.

---

## 4. `Task.Supervisor.async_nolink/3` returns `%Task{}` (not `{:ok, %Task{}}`)

| Function | Return |
|---|---|
| `Task.Supervisor.start_child(sup, fun)` | `{:ok, pid}` |
| `Task.Supervisor.async_nolink(sup, fun)` | `%Task{ref: ..., owner: ..., pid: ...}` |
| `Task.Supervisor.start_link()` | `{:ok, pid}` |
| `Task.Supervisor.children(sup)` | `[pid, ...]` (raw pids, no structs) |

Mixing the two shapes silently drops task tracking. For an async
dispatcher, **use `async_nolink`** and pattern-match the returned
`%Task{}` directly:

```elixir
task = Task.Supervisor.async_nolink(sup, fn -> ... end)
# → %Task{ref: ref, owner: self(), pid: pid}

# Task.yield wants the FULL %Task{} (needs the :owner field):
Task.yield(task, 5_000)
# → {:ok, return_value}
```

---

## 5. `Task.yield/2` requires `%Task{}` — passing `ref` raises FunctionClauseError

`Task.yield(ref, timeout)` raises:

```
** (FunctionClauseError) no function clause matching in Task.yield/2

   #1 #Reference<...>
   #2 5000

   def yield(-%Task{ref: ref, owner: owner} = task-, timeout)
```

The clause expects the **full `%Task{}` struct** (so it can read
`owner` to know which mailbox to drain). Passing the bare `ref`
field fails the pattern match. **Always pass the whole struct.**

```elixir
# WRONG:
defp wait_for_task(%Task{ref: ref}) do
  Task.yield(ref, 5_000)
end

# RIGHT:
defp wait_for_task(%Task{ref: ref} = task) do
  case Task.yield(task, 5_000) || Task.shutdown(ref, :brutal_kill) do
    {:ok, value} -> value
    nil -> nil
  end
end
```

---

## 6. `Task.Supervisor.children/1` returns pids, not `%Task{}` structs

Don't try to drain the supervisor after-the-fact by walking
`Task.Supervisor.children/1` — you get bare pids, not the `%Task{}`
structs needed for `Task.yield`. **Track tasks in the reduce that
launched them**:

```elixir
defp dispatch(:task_hook, plugins, args) do
  tasks =
    Enum.reduce(plugins, [], fn plugin, acc ->
      case Task.Supervisor.async_nolink(task_supervisor(), fn ->
             apply(plugin, :on_event, args)
           end) do
        %Task{} = task -> [task | acc]
        other -> Logger.warning(...); acc
      end
    end)

  results =
    tasks
    |> Enum.reverse()
    |> Enum.map(&wait_for_task/1)
    |> Enum.reject(&is_nil/1)

  if results == [], do: :ok, else: {:ok, results}
end
```

---

## 7. ETS `:set` overwrites same-key inserts; use `:bag` for plugin registries

A plugin registry where multiple plugins can register for the same
`{kind, key}` lookup MUST use `:bag` mode, not `:set`:

```elixir
# WRONG — second insert overwrites first:
:ets.insert(table, {{:task_hook, :completed}, PluginA})
:ets.insert(table, {{:task_hook, :completed}, PluginB})
:ets.match_object(table, {{:task_hook, :"$1"}, :_})
# → [PluginB]   # PluginA is gone

# RIGHT — :bag keeps both:
:ets.new(table, [:bag, :named_table, :protected, read_concurrency: true])
```

Symptom: dispatch returns the wrong number of plugin results (or
zero, if the test happened to register the lexicographically-later
plugin second and that one's `on_event` was the one the test
asserted against).

This is the same as the canonical "many workers, one queue"
pattern — `:bag` for many-to-one mappings.

---

## 8. ETS `lookup/2` returns `{key, value}` tuples — extract via `elem(&1, 1)`

```elixir
:ets.lookup(table, {:task_hook, :completed})
# → [{:task_hook, :completed, PluginA}]   # wait no —

:ets.lookup(table, {:task_hook, :completed})
# → [{{:task_hook, :completed}, PluginA}]   # 2-tuple, key + value

:ets.match_object(table, {{:task_hook, :"$1"}, :_})
# → [{{:task_hook, :event1}, PluginA}, {{:task_hook, :event2}, PluginA}, ...]
```

Both `lookup/2` and `match_object/2` return tuples wrapping the
stored value. The registry's `list/1` and `lookup/1` API should
`Enum.map(&elem(&1, 1))` to return just the modules:

```elixir
def lookup({kind, key}) do
  case :ets.info(@table) do
    :undefined -> []
    _ ->
      :ets.lookup(@table, {kind, key})
      |> Enum.map(&elem(&1, 1))
      |> Enum.sort()
  end
end
```

Symptom: tests asserting `PluginA in result` fail with
`right: [{{:task_hook, :completed}, PluginA}]`.

---

## 9. `assert/2` is NOT auto-imported in `lib/` modules — only in `test/`

`Bg.Extensions.TestHelpers` lives in `apps/bg_core/lib/bg/extensions/`
(production code). It must NOT use `assert/2` — that macro comes
from `ExUnit.Assertions` which is only imported by `use ExUnit.Case`
inside the `test/` tree.

```elixir
# WRONG — won't compile in lib/:
def assert_dispatched(thunk, _expected) do
  result = thunk.()
  assert result == :ok          # ← ** (CompileError)
  result
end

# RIGHT — return the value, let the test caller `assert`:
def assert_dispatched(thunk, _expected) when is_function(thunk, 0) do
  thunk.()
end
```

Test code can wrap with its own `assert`:

```elixir
use Bg.Extensions.TestHelpers

test "..." do
  result = assert_dispatched(fn -> dispatch_task_hook(:completed, %{}, %{}) end, :ok)
  assert result == {:ok, [:ok]}
end
```

---

## 10. `Req.Test` ownership model — use a pre-configured `%Req.Request{}` for plugin HTTP stubs

`Req.Test.stub(name, plug)` requires the calling process to be the
owner; ownership is process-based and stored in the
`Req.Test.Ownership` registry. For plugin tests where the plugin
calls `Req.post(url, ...)` from a process that may not match the
test process, this gets fiddly fast.

**Simpler path:** make the plugin accept a `req:` option in its
config map, and have the test pass a `%Req.Request{}` with a custom
plug:

```elixir
# In the plugin:
def deliver(_scope, _notification, config) do
  req = Map.get(config, :req) || Req.new()
  Req.post(req, url: webhook_url, json: body)
end

# In the test:
defp stub_status(status) do
  Req.new(plug: {BgExt.SlackStubPlug, status: status})
end

# SlackStubPlug:
def call(conn, opts) do
  conn |> Plug.Conn.resp(Keyword.get(opts, :status, 200), "{}") |> Plug.Conn.halt()
end
```

Then `deliver/3` is called with `%{webhook_url: ..., req: stub_req}`
and the round-trip is exercised through the stub plug without ever
leaving the BEAM.

---

## 11. `Bg.Lint.PluginDiscipline` regression tests — scope matters

The `Bg.Lint.PluginDiscipline` Credo check (BG1002) only walks
`apps/bg_extensions/lib/`. To add a regression test that proves the
check would catch `use Ecto.Schema` in a fake plugin file, the test
must:

1. Pass `filename:` to `Credo.SourceFile.parse/2` that matches the
   `@scoped_app_path` literal exactly:
   `"~/<repo>/apps/bg_extensions/lib/some_plugin.ex"`.
   Relative paths or non-matching roots get filtered out before the
   check sees them.

2. Use the **exact phrase** the check emits in `format_issue/2`'s
   `message:` field — tests pattern-match `issue.message =~ "..."`
   against literal substrings of the check's own format strings.

3. Put the source string in the test body (not on disk). The check
   never touches a file — it operates on the parsed AST in
   `Credo.SourceFile`. On-disk fake-plugin fixtures are a waste.

```elixir
test "the check flags `use Ecto.Schema` in a fake plugin file" do
  source = """
  defmodule BgExtFakePlugin do
    use Bg.Extensions.TaskHook, events: [:created]
    use Ecto.Schema
    schema "fake_table" do
      field :name, :string
    end
    def on_event(_, _, _, _), do: :ok
  end
  """

  source_file = SourceFile.parse(source, @in_scope_extensions)
  issues = PluginDiscipline.run(source_file, [])

  messages = Enum.map(issues, & &1.message)
  assert Enum.any?(messages, &(&1 =~ "use Ecto.Schema")),
         "expected check to flag `use Ecto.Schema`, got: #{inspect(messages)}"
end
```

---

## 12. Five-behaviour `__using__/1` boilerplate — extract to a macro helper

When shipping 5 behaviour macros (TaskHook, MentionResolver,
NotificationChannel, SavedViewExport, AuthProvider), each with its
own config keys + a `@behaviour_attributes` map, the
`Module.register_attribute/3` + `@behaviour Bg.Extensions.<Name>` +
`@behaviour_attributes %{kind: ..., ...}` boilerplate is repeated
five times verbatim.

**Don't** try to share a single macro across all five behaviours —
each behaviour needs its own callback typespec, its own validation
in `__using__/1` (e.g. `prefix:` must be a string, `kind:` must be
an atom), and its own `@behaviour` declaration.

**Do** centralize the *attribute-persistence* boilerplate:

```elixir
# In Bg.Extensions.Helpers (internal, not exposed):
defmacro persist_behaviour_attrs!(kind, attrs) do
  quote do
    Module.register_attribute(__MODULE__, :behaviour_attributes,
      accumulate: true,
      persist: true
    )

    @behaviour_attributes unquote(Macro.escape(Map.put(attrs, :kind, kind)))
  end
end

# In each behaviour macro:
defmacro __using__(opts) do
  quote bind_quoted: [opts: opts] do
    require Bg.Extensions.TaskHook
    events = Keyword.get(opts, :events, []) |> Bg.Extensions.TaskHook.__validate_events__()

    @behaviour Bg.Extensions.TaskHook

    Bg.Extensions.Helpers.persist_behaviour_attrs!(:task_hook, %{
      events: events,
      api_version: Keyword.get(opts, :api_version, "2.0.0"),
      async_worker: Keyword.get(opts, :async_worker, nil)
    })
  end
end
```

Without this, all five `__using__/1` macros drift subtly (one gets
`persist: false`, another forgets `accumulate: true`) and the
loader/registry tests pass for four of them and fail on the fifth.

---

## 13. `Bg.Extensions.Dispatch.call/2` return-shape contract

The dispatcher returns different shapes per behaviour kind. Pick the
shape that matches the dispatcher's success-vs-failure boundary,
not "always wrap in `{:ok, _}`":

| Kind | On success | On no plugin | On plugin error |
|---|---|---|---|
| `:task_hook` | `:ok` or `{:ok, [plugin_results]}` | `:ok` | `:ok` (errors logged, don't roll back) |
| `:notification_channel` | `:ok` | `{:error, :no_channel}` | `{:retry, when}` or `{:error, reason}` |
| `:saved_view_export` | `{:ok, binary}` | `{:error, :no_exporter}` | `{:error, reason}` |
| `:mention_resolver` | `{:ok, mention}` | `:unknown` | first-match wins |
| `:auth_provider` | whatever the plugin returns | `:error` | `:error` (logged) |
| Unknown kind | — | `{:error, :unknown_kind}` | — |

For `:notification_channel`, do **not** wrap each plugin's return
in `{:ok, _}` and `Enum.find` for `:ok` — that loses `:retry` /
`:error` info the Oban worker pipeline depends on. Use
`Enum.reduce_while/3` and halt on the first `:ok`:

```elixir
Enum.reduce_while(plugins, {:error, :no_plugin}, fn plugin, _acc ->
  case safe_apply(plugin, :deliver, args) do
    :ok -> {:halt, :ok}
    {:retry, _} = r -> {:cont, r}
    other -> {:cont, other}
  end
end)
```

For `:task_hook`, the dispatcher's `:ok` is the **no-op success**
(no plugins registered OR all plugins returned `:ok`). Plugins that
return `{:error, ...}` are logged and counted as success at the
dispatch level — extension failures do NOT roll back the originating
operation. This is documented behavior; tests should assert
`{:ok, [:plugin1_return, {:error, :crashed}, :plugin3_return]}` not
strip the errors out.

---

## 14. Verify-by-revert anchors: track ALL THREE even when TDD is interrupted

The Task 3.6 plan called for three verify-by-revert anchors
(api_version guard, scope-filter guard, async path). Subagent
convention is to:

1. Write the test that locks the guard's CORRECT behavior.
2. **Revert the guard** (e.g. delete the `unless version_ok?(...)`
   clause).
3. Re-run the test — it must go RED with the documented failure
   message (e.g. `"incompatible api_version refused"`).
4. Restore the guard — test goes GREEN.
5. Commit the restored state (NOT the reverted-then-reapplied
   state — see `references/umbrella-dep-and-psql-gotchas.md` §
   "post-verify-by-reverting history-cleanup" for the
   `git reset --hard` + `cherry-pick` recipe).

When the session hits max_iterations **before step 4**, the
subagent must report the anchor as **NOT EXECUTED**, not as
"verified". The dispatcher verifies the regression lock by
inspecting the commit diff, not the report text.

This is also true for the regression lock test (`Bg.Schema.Task36CoverageTest`):
a test that ships GREEN on day-1 because the production code
happens to satisfy the assertion is a false positive. The test
must demonstrate RED-then-GREEN.

---

## 15. `apps/bg_extensions` umbrella-child scaffold recipe

When a new umbrella child is added (Phase 3.6 added
`apps/bg_extensions`):

1. **Root `mix.exs` does NOT need editing** — `apps_path: "apps"`
   auto-discovers each `apps/*/mix.exs`. Don't add a `path:`
   entry; don't add to `:in_umbrella` deps.

2. **Child `mix.exs`** has no `mod:` (no supervision tree of its
   own) — `extra_applications: [:logger, :runtime_tools]` only.
   Plugins are pure behaviour modules, not OTP applications.

3. **Child `mix.exs` deps** must include `{:bg_core, in_umbrella:
   true}` and any plugin-specific deps (`{:req, "~> 0.5"}` for
   the Slack plugin). Phoenix-less, Ecto-less — anything else is
   a discipline violation caught by `Bg.Lint.PluginDiscipline`.

4. **Child `test/test_helper.exs`** calls
   `Ecto.Adapters.SQL.Sandbox.mode(Bg.Core.Repo, :manual)` so
   tests can co-exist with the umbrella-wide sandbox.

5. **`:enabled_extensions` in root `config/config.exs`** is gated
   on `Mix.env() != :test` — tests register throwaway plugins via
   `Bg.Extensions.TestHelpers.register_extension/1` and need an
   empty registry at boot.

---

## 16. Pattern: `Bg.Extensions.Registry` GenServer + lazy-init for test

The registry GenServer is started by `Bg.Core.Application.start/2`
in `:dev`/`:prod`. In `:test`, the umbrella's
`Bg.Core.Application` doesn't boot (tests don't start the OTP
supervisor tree unless explicitly told to).

Two options:

**Option A** — explicit `start_supervised!` in every test's
`setup`. Verbose; easy to forget.

**Option B** (the working one) — lazy `ensure_started/0` in the
registry's `register/1`, `lookup/1`, `list/1`, `reset/0` client
functions:

```elixir
defp ensure_started do
  case Process.whereis(__MODULE__) do
    nil ->
      case start_link([]) do
        {:ok, pid} -> pid
        {:error, {:already_started, pid}} -> pid
      end
    pid -> pid
  end
end

def register(module) do
  GenServer.call(ensure_started(), {:register, module})
end
```

The `init/1` callback wipes any pre-existing ETS table (left over
from a previous test's GenServer lifetime), so the registry is
clean on first use.

**Don't** register the registry in `:test` via `Bg.Core.Application`
— that would boot Oban + Ecto + PubSub + Endpoint just to register
plugins. Lazy init keeps plugin tests cheap.

---

## See also

- `references/verify-by-revert-anchor-placement.md` — anchors must
  exist in the source before the test can lock them. Complements
  §14 above.
- `references/macro-hygiene-use-chains.md` — `use BgWeb, :<template>`
  nested-chain import-drop bug. Complements §1 (both are about
  macro-time attribute persistence).
- `references/umbrella-dep-and-psql-gotchas.md` § post-verify-by-
  reverting cleanup recipe. Complements §14.
- `references/phoenix-1.8-audit-patterns.md` — compile-warning
  recipes; relevant when the dispatch / registry code emits unused
  aliases or unreachable clauses (the `:unknown_kind` clause in
  `Dispatch.call/2` is a frequent offender).
