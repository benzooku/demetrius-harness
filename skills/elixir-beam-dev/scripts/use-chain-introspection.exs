#!/usr/bin/env elixir
# Use-chain introspection — verify that nested `__using__/1` chains
# correctly propagate `import` calls + module attributes into
# consumer modules.
#
# Usage:
#   cd apps/<consumer_app>   # the app that defines `use BgWeb, :list_page` etc.
#   mix run --no-start /path/to/this/script.exs
#
# The script prints one line per consumer module:
#   `<module>: bg_components=N/M, page_template=:atom | :unset | :no_template`
#
# - `bg_components=N/M` — N out of M expected components are exported
#   by the consumer module. If M is the full component list and N is 0,
#   the `import` didn't propagate from the nested `__using__/1` chain.
# - `page_template` — the value of the `@page_template` attribute as
#   seen by the consumer. `:unset` means the attribute-setting code
#   inside the nested `__using__/1` also didn't propagate (severe case).
#   `:no_template` means no `page_template/0` function was defined
#   (the consumer never went through the `__using__` chain at all).
#
# Edit the `consumer_modules` list to point at YOUR migrated LiveViews
# (or whatever consumer modules you're auditing). The script does not
# touch the filesystem; it's read-only introspection.
#
# Captured from blackgem_v2 Task 3.1 (2026-08-12). See
# `references/macro-hygiene-use-chains.md` for the full pattern + the
# verified recovery shape.

# ---------- EDIT THIS LIST FOR YOUR PROJECT ----------
consumer_modules = [
  BgWeb.TaskLive.Index,
  BgWeb.ProjectLive.Index,
  BgWeb.MilestoneLive.New,
  BgWeb.DocumentLive.Show,
  BgWeb.ConversationLive.Index,
  BgWeb.TagLive.Edit,
  BgWeb.TimeEntryLive.New,
  BgWeb.SavedViewLive.New,
  BgWeb.ActivityLogLive.Index
]

expected_components = [
  :bg_button,
  :bg_link,
  :bg_input,
  :bg_select,
  :bg_textarea,
  :bg_checkbox,
  :bg_radio,
  :bg_table,
  :bg_list,
  :bg_card,
  :bg_modal,
  :bg_drawer,
  :bg_dropdown,
  :bg_tabs,
  :bg_kanban,
  :bg_command_palette,
  :bg_keyboard_help,
  :bg_empty_state
]
# ---------- END EDIT SECTION ----------

broken_count =
  Enum.reduce(consumer_modules, 0, fn module, acc ->
    Code.ensure_loaded(module)

    exported_count =
      Enum.count(expected_components, &function_exported?(module, &1, 1))

    template =
      cond do
        function_exported?(module, :page_template, 0) ->
          apply(module, :page_template, [])

        true ->
          :no_template
      end

    IO.puts(
      "#{inspect(module)}: bg_components=#{exported_count}/#{length(expected_components)}, page_template=#{inspect(template)}"
    )

    if exported_count < length(expected_components) or template == :unset or
         template == :no_template do
      acc + 1
    else
      acc
    end
  end)

IO.puts("---")

if broken_count == 0 do
  IO.puts("OK — every consumer module has all expected components + a page_template atom.")
else
  IO.puts(
    "#{broken_count} consumer module(s) have a broken `use` chain. See `references/macro-hygiene-use-chains.md` for the verified recovery shape."
  )

  System.halt(1)
end