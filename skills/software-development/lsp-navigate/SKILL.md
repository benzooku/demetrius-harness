---
name: lsp-navigate
description: "Find where code is defined and used via a real language server: go-to-definition, find-all-references, hover types and specs, workspace symbol search. Use instead of grep when you need to know where a function lives, who calls it, or what type something is. Works for Elixir, Python, Go, Rust, TypeScript."
---

# LSP navigation

Ask a language server where things are, instead of grepping for them.

Grep matches comments, strings, test fixtures and the definition itself
equally, and then you spend context reading the candidates. The language
server knows the answer.

## When to use this

| You want | Tool |
|---|---|
| Where is this function/module defined? | `lsp_definition` |
| Who calls this? | `lsp_references` |
| What type is this? What does this function return? | `lsp_hover` |
| What is defined in this project? | `lsp_workspace_symbols` |

## How to point at a symbol

Give the **line** and the **symbol name**. Do not compute a column:

```json
{"path": "~/repos/blackgem_v2/apps/bg_core/lib/bg_core/tasks.ex",
 "line": 50,
 "symbol": "create_task"}
```

`symbol` is found on the line for you. If you omit it, the plugin takes
the first plausible identifier on the line, which is usually right but
sometimes lands on a keyword.

`line` is 1-based, like every editor. `column` is 0-based and only needed
when the line holds more than one symbol you care about.

## What it needs

A language server on PATH. On this host that is `elixir-ls` (via asdf
shims) for Elixir, and `pyright` for Python. Check with:

```bash
hermes lsp status
```

Install one with `hermes lsp install <server>`.

## Elixir specifics

- The server indexes from a **build directory**. The plugin points it at
  the project's existing `_build/<env>`, so it reads a compiled tree
  that is already there and compiles nothing.
- `autoBuild` is **off** on purpose. Letting elixir-ls drive `mix compile`
  would run a build inside the repo while a merge gate may be running,
  and it writes a second `_build` beside the real one.
- The first query in a session takes a few seconds while the server
  indexes the opened document. Later queries on the same file are fast.
- In a Mix umbrella, use the umbrella root for `lsp_workspace_symbols`.
  The plugin resolves the outermost `mix.exs` on its own.

## Example

```
lsp_references(path=".../tasks.ex", line=50, symbol="create_task")
-> apps/bg_core/test/support/fixtures/tasks_fixtures.ex line 45
-> apps/bg_web/lib/bg_web/live/task_live/new.ex line 89
```

Two hits across two apps. A grep for `create_task(` would have given 25
lines including the `@spec`, the `def`, and every test assertion, and you
would still not know which ones matter.

## The plugin

`~/.hermes/plugins/lsp-navigate/` — ships its own minimal JSON-RPC client
rather than reaching into Hermes core, so deleting the directory
consequences nothing.
