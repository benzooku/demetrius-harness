# Verify-by-revert anchor shapes — extended playbook

Companion to `references/verify-by-revert-anchor-placement.md`,
which documents the **stub-anchor** and **pass-by-wrong-reason**
shapes that don't fit the original 4-check audit recipe. This
file is the structured playbook for handling each shape when
encountered during close-out.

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

## See also

- `references/verify-by-revert-anchor-placement.md` — the
  original 4-check audit recipe; the standard shape is the
  starting point before falling through to the stub-anchor or
  pass-by-wrong-reason shapes here.
- `references/elixir-plugin-system-gotchas.md` § 3 (`Version.parse`)
  + § 7 (`:bag` vs `:set`) — the underlying mechanics that
  drive the pass-by-wrong-reason shape.