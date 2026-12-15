# Verify-by-revert anchor shapes — extended playbook

Companion to `references/verify-by-revert-anchor-placement.md`,
which documents the **stub-anchor** and **pass-by-wrong-reason**
shapes that don't fit the original 4-check audit recipe. This
file is the structured playbook for handling each shape when
encountered during close-out. Shape 3 also covers how to lock a
branch that only another process can reach mid-call (Ecto
telemetry hook).

## Shape 1: stub-anchor (the guard doesn't exist anywhere)

**Symptom.** The dispatcher prompt's anchor #N references a
guard call (e.g. `Bg.Authz.assert_can!(scope, :task, :read)` in a
worked-example callback) but the worked example doesn't actually
contain that call. The plan description was written from memory
of the spec doc, not from the live source. Reverting "the line"
is a no-op because there's nothing to revert.

**Decision tree.**

```
Does the production-side code that the anchor targets exist?
├── YES → standard 4-check recipe (verify-by-revert-anchor-placement.md § 4-check audit)
└── NO  → stub-anchor shape:
          1. Build the guard INTO a test-side stub (defmodule Foo
             inside the test file with the call).
          2. Anchor = revert the call inside the test stub.
          3. Restore. GREEN.
          4. Commit the test file.
          5. Document the stub-anchor shape in the deviation
             bullet so a future task that ships the real
             production-side anchor can DELETE the test stub.
```

**Reproduction — blackgem_v2 Task 3.6 (2026-08-14), anchor #2.**

Dispatcher prompt:
> Revert the `assert_can!` line to `:ok`. Test should go RED
> with `ForbiddenError` from `Bg.Authz.assert_can!`. Restore. GREEN.

`apps/bg_extensions/lib/bg_ext/docs_linker.ex` — the worked-
example plugin:

```elixir
def on_event(:completed, _scope, task, _metadata) do
  Logger.debug(...)
  :docs_link_attached
end
```

No `Bg.Authz.assert_can!` call. The plan assumed it was there.

**The fix.** Add a `ScopeGated` stub module inside
`apps/bg_core/test/bg/extensions/task_hook_test.exs`:

```elixir
defmodule ScopeGated do
  use Bg.Extensions.TaskHook, events: [:completed]

  def on_event(:completed, scope, _task, _meta) do
    Bg.Authz.assert_can!(scope, :task, :read)
    :scope_ok
  end

  def on_event(_, _, _, _), do: :ok
end
```

Anchor = replace `Bg.Authz.assert_can!(scope, :task, :read)`
with `_ = scope` in the stub. Test goes RED with `Expected
exception Bg.Authz.Forbidden but nothing was raised`. Restore.
GREEN. Commit.

**The wrong fix.** Copy `Bg.Authz.assert_can!` into the
worked-example `DocsLinker` plugin "to make the anchor work".
That ships untested production code — the assertion that the
guard fires is now testing code that was JUST added, not a
pre-existing guard. Future readers can't tell if the production
guard is load-bearing or just decorative.

**Document in the deviation bullet** so the test stub can be
cleaned up later:

> `BgExt.DocsLinker` does NOT call `Bg.Authz.assert_can!`; this
> task models the canonical "plugin must check scope" contract
> via a test-side stub `ScopeGated`. When the production-side
> anchor lands, delete `ScopeGated` and replace the test with
> one that exercises `DocsLinker` directly.

## Shape 2: pass-by-wrong-reason (the test passes but the anchor doesn't exercise the targeted code path)

**Symptom.** The revert happens as instructed. But the test still
passes (no RED). Either the test isn't hitting the code path the
guard modifies, or the test is asserting a different reason for
passing than the guard's rejection logic.

**Diagnostic sequence.** Before reverting the guard, run the
test TWICE:

1. With a known-bad input that targets the **specific clause** the
   guard modifies (e.g. for `Version.parse` + major-version
   comparison, use a parseable too-new version).
2. With the same input WITHOUT the guard. Does it still pass?

If both pass without the guard, the test is exercising a
*different* clause and the anchor is a no-op. The fix is to add
a second fixture that targets the specific clause.

**Reproduction — blackgem_v2 Task 3.6 (2026-08-14), anchor #1.**

Dispatcher prompt:
> Replace `plugin_vsn.major <= core_vsn.major` with `true`. Run
> the loader test that exercises a "too new" plugin
> (`Bg.Extensions.LoaderTest.TooNew`) → should go RED.

The existing `TooNew` fixture declared `api_version: "99.0"`.
But:

```elixir
iex> Version.parse("99.0")
:error      # ← NOT {:ok, %Version{...}}
```

`Version.parse/1` returns `:error` for `"99.0"`. The loader's
`case` clause:

```elixir
{{:ok, plugin_vsn}, {:ok, core_vsn}} ->
  plugin_vsn.major <= core_vsn.major   # ← the targeted guard
_ ->
  false                                # ← unparseable clause (also rejects)
```

The revert changes `plugin_vsn.major <= core_vsn.major` to `true`.
But `Version.parse("99.0")` returns `:error`, so the `_ ->
false` clause fires. The plugin is still rejected. The test
passes for the wrong reason. The anchor is a no-op.

**The fix.** Add a `TooNewParseable` fixture with a parseable
too-new version:

```elixir
defmodule TooNewParseable do
  use Bg.Extensions.TaskHook,
    events: [:created],
    api_version: "99.0.0"   # parseable; major > current (0.1.0)
end
```

Write the anchor test against `TooNewParseable`. Now the revert
→ `true` lets the plugin through (because the parseable path is
exercised), and the test goes RED with `assert :skipped = ...
/ left: :skipped  right: :ok`.

**Document both fixtures** in the test file so future readers
know which one tests which clause:

```elixir
defmodule TooNew do
  # `api_version: "99.0"` is unparseable by Version.parse/1 → this
  # exercises the unparseable clause (`_ -> false`) NOT the major-
  # version clause. Use TooNewParseable below for the anchor.
  use Bg.Extensions.TaskHook, events: [:created], api_version: "99.0"
end

defmodule TooNewParseable do
  # `api_version: "99.0.0"` is parseable; the major-version clause
  # is what rejects it. Anchor #1 reverts that clause → RED.
  use Bg.Extensions.TaskHook, events: [:created], api_version: "99.0.0"
end
```

**Sibling shape — ETS `:bag` vs `:set`.** A test that inserts
two modules with the same key into a `:bag` table and asserts
both are present passes even if the table is secretly `:set`
(because the test inserts in the right order — the second insert
*appears* to be present, but a third test that re-inserts in
the opposite order would fail). The fix is to write the test
with three inserts in an order that exposes the bug if the
table is the wrong mode, OR to use `:ets.match_object/2` to
verify the count.

## Shape 3: unreachable race branch (the only path that mutates mid-call is another process)

**Symptom.** A context function has a branch that only executes when the
row changes between two statements of the same call: a conditional
`Repo.update_all` that matches 0 rows because the row was deleted after
the precondition read, or a post-update re-read that returns `nil`
because the row vanished after the write. A test cannot reach those
branches by arranging state before the call — the pre-write
`fetch_task!/2` raises first, and the suite stays GREEN when the branch
is deleted. The reviewer's correct finding is "fixed but not
test-locked".

**Fix: interleave from an Ecto telemetry handler.** `Repo` emits
`[:bg, :core, :repo, :query]` for `Bg.Core.Repo` (the prefix is
`Module.split(repo)` underscored, plus `:query`). Attach a handler that
runs in the CALLING process — so a `Repo.delete_all` inside it lands on
the very next statement — and fire it on the first query that matches
the phase you need:

```elixir
defp delete_task_on_query(task_id, pred) do
  handler_id = "race-#{System.unique_integer([:positive])}"
  flag = :"race_done_#{handler_id}"

  :telemetry.attach(handler_id, [:bg, :core, :repo, :query], fn _event, _m, meta, _cfg ->
    # Explicit comparison: `not Process.get(flag)` RAISES on nil ->
    # telemetry catches it, DETACHES the handler, and the test passes
    # vacuously. See the trap below.
    if Process.get(flag) != true and pred.(meta) do
      Process.put(flag, true)
      Repo.delete_all(from t in Task, where: t.id == ^task_id)
    end
  end, nil)

  handler_id
end
```

Then detach the handler with `on_exit(fn -> :telemetry.detach(handler_id) end)`
registered inside the helper, not as a trailing statement in the test — a
failing assertion (the exact case the test exists for) would otherwise leave
the handler attached globally for the rest of the run. Lock BOTH orderings
with two tests:

- delete between the precondition read and the update -> `{:error, :not_found}`
  (revert the discriminator to a bare `{:error, :already_assigned}` -> RED);
- delete between the update and the re-read -> `{:error, :not_found}`
  (revert the `nil` branch to `raise` -> RED).

**Trap that makes the test vacuous.** Anonymous telemetry handlers that
raise are caught by `:telemetry`, which logs "Handler ... has failed and
has been detached" and keeps going. `not Process.get(key)` raises
`ArgumentError` when `key` is nil (an unset process dictionary value is
`nil`, not `false`), so the handler dies on its first invocation, the
delete never runs, and the test passes for the wrong reason. Always
`Process.get(flag) != true`. And check the hook actually fired once with a
throwaway probe (`send(parent, {:hit, ...})` + `assert_receive`) before
trusting the RED/GREEN matrix.

**Close-out wording.** "Locked" means the test goes RED when the
production hunk it covers is reverted. A test that merely exercises the
branch (or the pre-write refusal's cousin) is not a lock, and a reviewer
will say so.

## See also

- `references/verify-by-revert-anchor-placement.md` — the
  original 4-check audit recipe; the standard shape is the
  starting point before falling through to the stub-anchor or
  pass-by-wrong-reason shapes here.
- `references/elixir-plugin-system-gotchas.md` § 3 (`Version.parse`)
  + § 7 (`:bag` vs `:set`) — the underlying mechanics that
  drive the pass-by-wrong-reason shape.