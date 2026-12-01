# Umbrella child apps and the Phoenix double-namespace pitfall

Symptom: under an umbrella, you scaffold a child app whose name already ends
with `Web` (e.g. `bg_web`, `core_web`, `extension_web`) using
`mix phx.new apps/<child> --module <Name> --no-ecto`. The generator emits a
double-namespace `BgWebWeb` instead of the desired `BgWeb`, because Phoenix
automatically appends `Web` to the base module name.

Reference: https://hexdocs.pm/phx_new/Mix.Tasks.Phx.New.html#module-options
("The module names for the web-related modules ... This namespace will be
`<Name>Web` by default. To use a different namespace, pass `--module` explicitly.")

## How the bug manifests

`mix phx.new` defaults to deriving the web namespace from the **base module
name** (the app name in underscored form, capitalized). It does NOT look at
the directory name. So:

| `cd apps/<child>` | `mix phx.new ...` (omits `--module`) | Resulting web namespace |
|---|---|---|
| `bg_web`            | `--module Bg` (or omit)        | `BgWeb` ✓ |
| `bg_web`            | nothing (default)              | `BgWebWeb` ✗ (collision risk) |
| `bg_core`           | nothing (default)              | `BgCoreWeb` ✓ |
| `bg_api`            | `--module Bg.Api` (desired)    | `Bg.ApiWeb` ✓ if `--module` is set, else `Bg.Api` ✗ |

In an umbrella where the directory and the umbrella app name already carry
the `Web` suffix as part of the design (e.g. `bg_web` is the *web* child),
the default produces `BgWebWeb` everywhere — `lib/bg_web_web.ex`,
`lib/bg_web_web/`, `config :bg_web, BgWebWeb.Endpoint`, configs, tests, asset
`@source` paths, dev live-reload regex, etc.

## The fix strategy (umbrella-aware)

You cannot avoid the scaffold by skipping `phx.new` — the generator produces
~14 files (Endpoint, Router, Telemetry, Gettext, Layouts, CoreComponents,
ErrorHTML/JSON, PageController, PageHTML, conn_case, etc.) that are correct
Phoenix 1.8 boilerplate. The fix is to **scaffold correctly the first time**
by passing `--module` explicitly, OR to **rename comprehensively** after.

### Option A: scaffold with `--module` from the start

When generating the child, run from the umbrella **root** and pass `--module`:

```bash
cd /path/to/umbrella
mix phx.new apps/bg_web --module BgWeb --no-ecto --no-assets
# OR for a child like bg_api that uses namespacing:
mix phx.new apps/bg_api --module Bg.Api --no-ecto --no-assets
```

`--module BgWeb` tells Phoenix the web namespace is `BgWeb` (no extra `Web`
appended). The directory becomes `apps/bg_web/`, the OTP app is `bg_web`,
and the web interface module is `BgWeb` — exactly what umbrella designs
often want.

If you already have a child directory with the wrong name, move it out
first (`mv apps/bg_web apps/bg_web.bak`), then `mix phx.new` will create the
right files in the same `apps/bg_web/` path.

### Option B: rename comprehensively after the fact

If the scaffold is already in place with `BgWebWeb`, use `git mv` to relocate
files into the conventional layout (matching what `mix phx.new --module Bg`
would have produced), then global-replace the namespace token.

**Target layout** (matches `mix phx.new --module Bg`):

```
apps/bg_web/
├── lib/
│   ├── bg_web.ex              # the Phoenix web interface module (def controller do, ...)
│   └── bg_web/
│       ├── application.ex
│       ├── endpoint.ex
│       ├── router.ex
│       ├── telemetry.ex
│       ├── gettext.ex
│       ├── components/
│       │   ├── core_components.ex
│       │   └── layouts.ex
│       │   └── layouts/root.html.heex
│       └── controllers/
│           ├── error_html.ex
│           ├── error_json.ex
│           ├── page_controller.ex
│           ├── page_html.ex
│           └── page_html/home.html.heex
└── test/
    ├── support/conn_case.ex
    └── bg_web/
        └── controllers/
            ├── error_html_test.exs
            ├── error_json_test.exs
            └── page_controller_test.exs
```

**Rename steps:**

1. `git mv` (to keep history) every file from `lib/bg_web_web/` into
   `lib/bg_web/`, every test from `test/bg_web_web/` into `test/bg_web/`.
   Delete `lib/bg_web_web.ex` and the empty `lib/bg_web_web/` directory.
2. Replace the placeholder `lib/bg_web.ex` (a domain placeholder in
   archetypal umbrella designs) with the full Phoenix web interface
   module — same shape as `bg_web_web.ex` but with `BgWeb` everywhere.
   Keep `lib/bg_web/application.ex` and `lib/bg_web/mailer.ex` (the
   domain placeholders) untouched if they live alongside.
3. Global rename `BgWebWeb` → `BgWeb` across **all** files that referenced
   it (use `sed -i 's/\bBgWebWeb\b/BgWeb/g'` on the moved files, plus
   `config/*.exs`, `config/runtime.exs`, and `lib/bg_web/application.ex`).
4. Also rename docstring path references inside `*.ex` files (e.g.
   `error_html.ex` has comments pointing at `lib/bg_web_web/controllers/...`
   — they must move too).
5. Update `apps/bg_web/assets/css/app.css` `@source "../../lib/bg_web_web"`
   → `@source "../../lib/bg_web"`.
6. Update `config/dev.exs` live_reload pattern regex
   `lib/bg_web_web/(?:...)` → `lib/bg_web/(?:...)`.
7. Update child `apps/bg_web/mix.exs` only if it hardcodes an asset cd-path
   containing the wrong subfolder (rare — usually fine).

The `BgWebWeb` token is unique enough across a healthy codebase that a
verbatim `sed` works. Confirm with
`grep -RnE 'BgWebWeb|bg_web_web' apps/ config/` afterwards and expect only
zero hits.

## Verification gate

After the rename, the canonical Phoenix 1.8 multi-app gate is:

```bash
# Structural acceptance (e.g. project-specific .hermes/scaffold_acceptance.sh).
# Look for rules like:
#   require_text apps/bg_web/lib/bg_web.ex 'def controller do' '..'
#   grep -Rqs 'BgWebWeb' apps/bg_web config  → must be empty

mix format
mix format --check-formatted
mix precommit   # compile --warnings-as-errors + deps.unlock --unused + format + test
```

All three plus the structural check must pass. Compile-with-warnings-as-errors
catches any leftover `BgWebWeb` reference that sed missed (orphan reference in
a config or embedded template → `(CompileError) module BgWebWeb.Endpoint is not
loaded` or `(ArgumentError) ...`).

## Pitfalls

- **Don't use `git mv` on a path that doesn't exist yet.** Create the
  destination directory first (e.g. `mkdir -p apps/bg_web/lib/bg_web/controllers`).
  Otherwise git refuses with "destination ... already exists".
- **`\bBgWebWeb\b` in sed** — without the word boundaries, `BgWeb` and
  `BgWebWeb` both match `BgWebWeb` and the rename is a no-op. Verify the
  first transformation change with `grep -c BgWebWeb <file>` before/after.
- **Docstring paths in generated files.** `phx.new` puts comments like
  `#   * lib/bg_web_web/controllers/error_html/500.html.heex` inside
  generated modules. `sed` on `BgWebWeb` catches these because the token
  appears, but verify by re-grepping for `bg_web_web/` (lowercase path
  variant) after the rename.
- **One umbrella child is fine in isolation, but the `bg_web` case is
  compositionally hostile.** Two children each named `bg_*` with the same
  `Bg` prefix work because the directory and module names differ. The
  `bg_web` → `BgWeb` collision is specifically because `Web` is the
  default-suffix Phoenix adds. Pick unambiguous child names when you can
  (`bg_client`, `bg_html`) — `bg_web` is a defensible choice but you pay
  the rename cost.
- **`mix precommit` = `compile --warnings-as-errors + deps.unlock --unused +
  format + test`.** The `--deps.unlock --unused` step is what deletes
  stale lock entries when the only ref to a dep was in the deleted
  `bg_web_web*` files. If you skip this step, you can leave behind
  `mix.lock` entries for deps that no longer exist on the dep tree.
- **Design often wants `BgWeb.Layouts`, `BgWeb.CoreComponents`, etc.**
  (no extra `Web`). That's the namespace shape the rename targets. If the
  design instead wants `BgWebWeb.Layouts` on purpose, the rename is wrong
  and you should fix the scaffold command instead.

## Detecting the issue before scaffold

```bash
# In an umbrella child that ends with _web, run the would-be scaffold
# with --dry-run or just --module set explicitly:
cd apps/bg_web && mix phx.new . --module BgWeb --no-ecto --no-assets
# Look at the "Web namespace" line in the planned output.
```

If you see a `BgWebWeb` mention anywhere, that's the bug. Use `--module`
explicitly or be ready to rename.
