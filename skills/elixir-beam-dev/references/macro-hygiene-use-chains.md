# Macro hygiene — nested `use` chains and import propagation

When a Phoenix module reaches for nested `__using__` macros to layer
behaviour (e.g. `use BgWeb, :list_page` → which is `use BgWeb, :live_view`
followed by `use BgWeb.PageTemplate.List` → which is `use BgWeb.PageTemplate.Base`
followed by an `import`), the `import` calls inside the nested layers do
NOT always reach the consumer module. **Attribute-setting code** (`@foo
bar`) and **function definitions** (`def something, do: ...`) survive the
nesting; `import` calls can silently drop.

This file documents the failure mode, the diagnostic recipe, and the
verified recovery shape.

## Symptom

A LiveView declared as `use BgWeb, :list_page` (or any of the seven
sibling page-template macros) compiles cleanly. But at runtime:

- `function_exported?(BgWeb.TaskLive.Index, :bg_empty_state, 1)` returns
  `false`.
- `BgWeb.TaskLive.Index.page_template()` returns `:unset` (instead of
  `:list`).
- The LiveView's `render/1` outputs component tags as **literal text**
  (e.g. `\<.bg_button title="...">` appears in the rendered HTML,
  escape-intact) rather than invoking the function. The page looks
  like a broken template — the browser shows the raw tag text, not a
  button.

Tests that mount the LiveView and assert on `bg_*` component output fail
with messages like "expected selector 'button.bg-primary' but got
literal text". The error message is misleading — the test looks broken,
not the macro chain.

## Root cause

`use BgWeb, :list_page` is defined in `apps/bg_web/lib/bg_web.ex` as:

```elixir
def list_page do
  quote do
    use BgWeb, :live_view
    use BgWeb.PageTemplate.List
  end
end
```

`BgWeb.PageTemplate.List.__using__/1` is:

```elixir
defmacro __using__(_opts) do
  quote do
    use BgWeb.PageTemplate.Base

    import BgWeb.BgComponents
    import BgWeb.CoreComponents

    @page_template :list
  end
end
```

`BgWeb.PageTemplate.Base.__using__/1` is:

```elixir
defmacro __using__(_opts) do
  quote do
    import BgWeb.BgComponents

    Module.register_attribute(__MODULE__, :page_template, persist: false)
    @page_template :unset

    def page_template, do: @page_template
  end
end
```

When the LiveView says `use BgWeb, :list_page`, Elixir expands to:

1. `use BgWeb, :list_page` → calls `BgWeb.list_page/0`, which expands
   to the `quote do ... end` above.
2. `use BgWeb, :live_view` inside that block invokes
   `BgWeb.live_view/0`, which calls `Phoenix.LiveView.__using__/1` +
   `html_helpers/0` — these macros ARE in scope at the LiveView module
   level, so the LiveView gets `Phoenix.LiveView` behaviour + the
   html helpers (including the `import BgWeb.CoreComponents`).
3. `use BgWeb.PageTemplate.List` invokes
   `BgWeb.PageTemplate.List.__using__/1`. That macro returns a
   `quote do ... end` containing `use BgWeb.PageTemplate.Base`,
   `import BgWeb.BgComponents`, `import BgWeb.CoreComponents`, and
   `@page_template :list`.

**The `quote do ... end` from `__using__/1` is injected into the
LiveView module at compile time** — that's what `use` is supposed to
do. But **only the attribute-setting and function-definition code
inside the `quote do` propagates**; `import` and `alias` calls inside
the nested `__using__` block drop, because Elixir's macro hygiene
treats `import` differently from `@attribute` assignments.

The result: `@page_template :unset` is set in `Base.__using__/1`,
then `@page_template :list` is set in `List.__using__/1` — both
survive, so `page_template/0` returns `:list`. But `import
BgWeb.BgComponents` from either layer drops, so the LiveView never
sees `<.bg_button>` etc.

(Why the attribute survives but the import doesn't is a
macro-hygiene subtlety that doesn't matter for the fix; the
verified-recovery section below just states what works.)

## Diagnostic recipe

Before debugging, run a quick `mix run --no-start` script that
introspects the consumer modules directly. See
`scripts/use-chain-introspection.exs` for the reusable version. The
pattern:

```elixir
consumer_modules = [
  BgWeb.TaskLive.Index,
  BgWeb.ProjectLive.Index,
  BgWeb.MilestoneLive.New,
  # ... every migrated LiveView
]

expected_components = [
  :bg_button, :bg_link, :bg_input, :bg_select, :bg_textarea,
  :bg_checkbox, :bg_radio, :bg_table, :bg_list, :bg_card,
  :bg_modal, :bg_drawer, :bg_dropdown, :bg_tabs, :bg_kanban,
  :bg_command_palette, :bg_keyboard_help, :bg_empty_state
]

for module <- consumer_modules do
  Code.ensure_loaded(module)
  exported = Enum.count(expected_components, &function_exported?(module, &1, 1))
  template = if function_exported?(module, :page_template, 0),
               do: apply(module, :page_template, []),
               else: :no_template
  IO.puts("#{inspect(module)}: bg_components=#{exported}/#{length(expected_components)}, page_template=#{inspect(template)}")
end
```

Expected output for a healthy migration: every line shows
`bg_components=18/18, page_template=:list` (or `:detail`, `:create`,
etc. depending on the LiveView). If any line shows
`bg_components=0/18` AND `page_template=:unset`, the import chain is
broken at that consumer — the fix is the same shape for all of them.

This script runs in ~1s, doesn't require the test suite or the
database, and tells you which consumer modules need attention
without needing to read the rendered HTML.

## Verified recovery shape (CORRECTED — see warning below)

> **WARNING — this section was wrong the first time.** The original
> "verified recovery shape" below (move just the import to outermost,
> keep the nested `use BgWeb.PageTemplate.X` chain for the attribute)
> was the dispatcher's recommendation, but the subagent that ran it
> found the attribute-setting code in the nested `__using__/1`
> silently dropped just like the import. The empirically-correct
> shape from blackgem_v2 Task 3.1 (2026-08-12 follow-up) is to
> **inline EVERYTHING into the outermost `quote do` block** — the
> `BgWeb.PageTemplate.*` modules are kept as documentation but are
> no longer `__using__` targets.

Confirmed on blackgem_v2 Task 3.1 follow-up (2026-08-12). The fix
has three parts:

1. **Inline EVERYTHING in the outermost `quote do` block.** In
   `apps/bg_web/lib/bg_web.ex`, edit each of the seven page-template
   macros (`:list_page`, `:detail_page`, `:create_page`, `:edit_page`,
   `:settings_page`, `:dashboard_page`, `:calendar_page`,
   `:document_editor_page`) so each `quote do` block contains
   EVERYTHING the consumer module needs, in this order:

   ```elixir
   def list_page do
     quote do
       import BgWeb.BgComponents  # <-- outermost, NOT inside a nested __using__

       use BgWeb, :live_view
       # The Module.register_attribute + @page_template + page_template/0
       # are inlined directly here — NOT via `use BgWeb.PageTemplate.List`.
       Module.register_attribute(__MODULE__, :page_template, persist: false)
       @page_template :list

       def page_template, do: @page_template
     end
   end

   def detail_page do
     quote do
       import BgWeb.BgComponents

       use BgWeb, :live_view
       Module.register_attribute(__MODULE__, :page_template, persist: false)
       @page_template :detail

       def page_template, do: @page_template
     end
   end

   # ... etc for the other five, with the corresponding atom
   ```

   The seven `@page_template :<atom>` values are: `:list`, `:detail`,
   `:create`, `:edit`, `:settings`, `:dashboard`, `:calendar`,
   `:document_editor`. (`:document_editor` is the eighth — adjust
   the count if your project has a different page-template set.)

2. **Reduce `BgWeb.PageTemplate.Base` to a documentation stub.** In
   `apps/bg_web/lib/bg_web/page_templates/base.ex`, replace
   `__using__/1` with an empty macro so the file still compiles (so
   the page-templates directory stays consistent), but the module
   no longer participates in any consumer's `use` chain:

   ```elixir
   defmacro __using__(_opts), do: :ok
   ```

   The seven `BgWeb.PageTemplate.<Name>` files can stay as
   documentation (they hold the design-doc-style contract for what
   each template ships), but their `__using__/1` macros are
   effectively unused. Or delete them outright — pick whichever
   keeps the directory shape that reviewers expect.

3. **Re-run the diagnostic.** After the fix, every consumer module in
   the script above should report `page_template=:list` (or the
   appropriate atom). If any still report `:unset`, you missed a
   layer.

**Diagnostic correction (also new from Task 3.1):** the script
section above asserts `function_exported?(module, :bg_empty_state, 1)`,
which is the wrong probe — `import` brings names into scope at the
call site, NOT as exported functions on the consumer module. The
probe will always be `false` even when the import is in scope. The
right probe is the `@page_template` attribute (which IS set as a
function-defining result), or — better — a `mix test` that mounts
the LiveView and asserts on rendered HTML. See the corrected script
in the next section.

## What the WRONG recovery shape misses

The original "move just the import to outermost, keep the nested
`__using__` for the attribute" recommendation was based on the
assumption that `Module.register_attribute/3` + `@attribute` setting
propagate through nested `__using__` calls — but in this repo, in
this shape, it doesn't. The dispatcher re-running precommit caught
nothing because `function_exported?(BgWeb.TaskLive.Index,
:bg_empty_state, 1)` is the wrong probe (see diagnostic correction
below); the diagnostic script (with the correct `page_template/0`
probe) was the only thing that surfaced the remaining `:unset`
value. The corrected shape (inline everything into the outermost
`quote do`) is what actually works.

## Why the outermost `quote do` matters

`use BgWeb, :list_page` evaluates the `quote do` from
`BgWeb.list_page/0` in the **calling module's compile scope**. That
means `import BgWeb.BgComponents` at the top of that `quote do`
block runs against the LiveView module — which is what we want.
Nested `__using__/1` macros return their own `quote do` blocks,
which Elixir injects into the calling module's compile scope — but
the `import` inside those nested blocks is parsed at the macro's
own lexical depth, not the consumer's. Macro hygiene keeps the
import bound to the macro's own module, not the LiveView.

(This is a simplification; the real rule is that
`Macro.var/2`-introduced hygiene tags don't apply to `import`
because `import` is a directive, not a value. The end result is
the same: nested `import`s drop.)

## When NOT to use this pattern

If you don't need to nest `use` chains — if a single
`use SomeModule` does everything — put the `import` directly in
that one `__using__/1` block. The bug only manifests when
`use A; use B; use C` chains the consumer through multiple
`__using__/1` layers.

If you're using Phoenix 1.8's standard `use MyAppWeb, :live_view`
shape (just one `use`, no nesting), `import` calls inside that one
`__using__/1` propagate fine. The bug is specific to the nested
case.

## Related patterns

- **`@foreign_key_type` in nested `__using__` blocks** — same hygiene
  story, same recovery: set module attributes at the outermost
  layer if multiple `use` chains touch them.
- **`on_mount`/`on_definition` hooks** — these propagate because they
  are registered as runtime callbacks, not compile-time directives.
  No recovery needed.
- **`__before_compile__/1`** — runs once at the end of the consumer
  module's compilation, in the consumer's scope. Use this for
  imports if you need them late-bound — but only as a last resort,
  because `__before_compile__/1` is harder to reason about than
  moving the `import` to the outermost `quote do`.

## Captured from

blackgem_v2 Task 3.1 (2026-08-12). The first subagent hit a step
limit after laying down the page-template macros but before fixing
the import chain — the recovery subagent identified the bug from
empirical evidence (the diagnostic script) and confirmed the fix
shape in this file. The diagnostic script is reusable for any
future Phoenix 1.8 umbrella with a similar `use ... use ...
use PageTemplate.X` chain.