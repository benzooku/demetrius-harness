---
name: elixir-beam-dev
---

# `mix phx.new` flag → generated surface matrix (Phoenix 1.8.x)

The most surprising thing about Phoenix 1.8's generator is that the flag catalog is misleading. `--no-html` is a *view* filter; it does NOT exclude the web runtime. `--no-ecto` is the only flag that drops a dep. Almost every flag controls which `lib/<x>_web/*.ex` files get generated, not whether the OTP app starts a web listener.

If you scaffold Phoenix 1.8 child apps under an umbrella with role-specific flags, you must read this table or you'll get unexpected endpoints, sockets, static pipelines, and routers in apps that are supposed to be data-only.

Verified against Phoenix `phx_new 1.8.1`. Pin changes in the user's design will affect this table.

## Quick reference (what each flag controls)

| Flag                           | Skips                                                  | What's still generated                                                                                    |
| ------------------------------ | ----------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| (no flag)                      | (nothing)                                             | Full app: Endpoint, Router, LiveDashboard, LiveView socket, static pipeline, session, all deps.           |
| `--no-html`                    | HTML views, layouts, components, page controllers     | `bg_x_web/endpoint.ex`, router, telemetry, session, LiveDashboard, gettext, mailer. **Phoenix.Endpoint boots and binds a port.** |
| `--no-assets`                  | esbuild + tailwind watchers + `assets/js` + `assets/css` | Endpoint, Router, LiveDashboard, etc.                                                                     |
| `--no-ecto`                    | `Repo`, schema files, migrations, data_case           | Endpoint, Router, etc. **Removes postgrex/ecto_sql/phoenix_ecto deps.** Only flag that removes a dep.  |
| `--no-html --no-assets`        | views + assets                                         | Bare Endpoint + Router + LiveDashboard. Best "API HTTP server" flag combo.                                |
| `--no-ecto --no-html --no-assets` | every web page surface                            | Endpoint that serves only `Bg.XWeb.ErrorJSON` via the api pipeline. Suitable for a pure JSON app.        |
| `--no-mailer`                  | `Mailer` module + mailer config                        | Endpoint, Router, etc.                                                                                   |
| `--no-gettext`                 | gettext backend + priv/gettext                        | Endpoint, Router, etc.                                                                                   |
| `--no-dashboard`               | LiveDashboard routes, mailbox preview, RequestLogger | Endpoint + Router + LiveView socket + static                                                              |
| `--no-live`                    | LiveView socket, `plug :put_root_layout`              | Endpoint + Router still generated; LiveView itself just isn't wired in.                                 |
| `--no-install`                 | `mix deps.get` after generation                        | Otherwise identical to the version without the flag.                                                     |
| `--no-agents-md`               | `AGENTS.md`                                            | (orchestration doc only)                                                                                  |

The **double namespace problem**: when the child app's directory already ends in `web` (e.g. `bg_web`), `--module BgWeb` produces `BgWebWeb` everywhere. Pass `--module <desired_namespace>` explicitly, OR see `umbrella-child-double-namespace.md` for the post-hoc rename.

## What every `phx.new`-generated Phoenix app starts

Regardless of flags, every generated `bg_x_web/endpoint.ex` boots a Bandit listener on the port named in `config/dev.exs` by default. The listener is reachable on `127.0.0.1:<port>` for that single endpoint, even when no routes are mounted. To prevent the listener from starting at all:

```elixir
# config/runtime.exs, inside `if config_env() == :prod do`:
config :bg_core, Bg.CoreWeb.Endpoint, server: false
```

— but the listener will still boot in `:dev` and `:test` by default. If the design says an app is data-only and shouldn't have a web runtime at all, the right path is `mix new bg_core` (plain Elixir) + hand-added Phoenix dep, not `mix phx.new`. See `references/phoenix-1.8-scaffolding.md` for the comparison.

## What gets dropped under each flag combo (umbrella role mapping)

| Role in design           | Recommended flag combo                              | Resulting `lib/bg_x_web/`                                    |
| ------------------------ | --------------------------------------------------- | ------------------------------------------------------------ |
| `bg_core` (data-only)    | `--no-html --no-assets`                              | Endpoint shell + Router (no views); bring your own Phoenix dependency tree |
| `bg_web` (HTML/LiveView) | `--no-ecto`                                          | Full HTML stack with `bg_web_web` namespace (rename!)          |
| `bg_api` (JSON only)     | `--no-ecto --no-html --no-assets`                    | API-only router; one endpoint serving JSON                    |
| `bg_admin`               | `--no-html --no-assets --no-gettext --no-mailer`     | Admin surface still wires LiveDashboard; consider `bg_web` admin module instead |
| `bg_extensions`          | `mix new bg_extensions` (plain, no Phoenix at all)   | Just Elixir modules registered into `Bg.Extensions.Loader`     |

## Why this matters for the per-app architecture boundary check

The design almost always says things like "bg_core is data-only — no web runtime." `mix phx.new --no-html --no-assets` does NOT achieve that; it generates the runtime minus the views. To actually keep `bg_core` endpoint-free you'd have to delete `lib/bg_core_web/`, the Endpoint from the supervisor tree, the Endpoint config blocks, and the `bg_core_web` ConnCase — a 12-file cleanup that's better deferred until Phase 1.3 (where `phx.gen.auth` re-generates the same files anyway).

So: if you're following a strict "data-only" architecture, **plan the cleanup as a Phase 1.3 step**, not as a Task 1.1 step. Task 1.1's job is to scaffold correctly with the right flags. Task 1.2's job is schemas. Task 1.3's job is `phx.gen.auth` *and* the endpoint cleanup.

## Verification command

After scaffolding, always run:

```bash
ls apps/<app>/lib/<app>_web/
grep -E 'Phoenix.Endpoint|use Phoenix\.' apps/<app>/lib/<app>_web/endpoint.ex
mix --app apps/<app> deps.tree | head
```

The first shows what files were generated. The second confirms which endpoint behaviours survived (LiveView socket, Plug.Static, Plug.Session). The third confirms the dependency tree didn't pull in something your flag was supposed to exclude.

## Common misuse — the "model-only" hole

A reasonable-sounding plan: "use `phx.new bg_core --no-html --no-assets` and then never add routes." Reality:

- Endpoint module is still compiled, booted, and bound to a port.
- Endpoint has a default Plug pipeline (parsers, session, method override, etc.).
- Plug.Static and Plug.Session are loaded by default even if the layout never serves a view.

If the design only tolerates the listener being there because it's never reached, you're fine. If the design requires the *OTP application* to be pure data, you need `mix new bg_core` instead of `phx.new`. Document which interpretation the design uses before scaffolding.
