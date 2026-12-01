# Oban Web dashboard + health probe wiring (blackgem_v2 Task 4.2)

Install a live Oban job dashboard and an enriched `/health` probe into a
Phoenix 1.8 umbrella. Captured 2026-08-17 from blackgem_v2 Task 4.2.

## The dashboard: use `oban_web`, NOT `phoenix_live_dashboard`

**`phoenix_live_dashboard` 0.9.x has NO Oban page.** Verified: `grep -rln oban`
across the whole 0.9.0 package returns nothing (pages are only home,
request_logger, ecto_stats, ports, processes, metrics, memory_allocators,
os_mon, sockets, ets, applications — no `oban_page.ex`, no `:oban` config).
It *cannot* render an Oban job dashboard. If a spec names "Oban Web
dashboard", do not reach for `phoenix_live_dashboard`.

**`oban 2.23` does NOT bundle `oban_web` either.** Task briefs that claim
"Oban.Web is already present inside oban" are wrong for 2.23.x. `oban_web`
(the OSS Apache-2.0 dashboard from the Oban authors) and its `oban_met`
transitive are **separate hex packages** you must add.

`oban_web ~> 2.12` deps (all already-present or necessary, no HTTP client):
`jason ~> 1.2`, `phoenix ~> 1.7`, `phoenix_html`, `phoenix_pubsub`,
`phoenix_live_view ~> 1.0`, `oban ~> 2.21`, `oban_met ~> 1.1`. Verified
compatible with Phoenix 1.8.9 / LiveView 1.1.32 / Oban 2.23.1.

## Mounting the dashboard in an umbrella

`oban_dashboard` is a router macro from `Oban.Web.Router`:

```elixir
# apps/<x>/lib/<x>/router.ex
import Oban.Web.Router

if BgWeb.Dashboard.enabled?() do
  scope "/" do
    pipe_through :browser
    oban_dashboard "/dashboard"   # defaults oban_name: Oban, socket_path "/live"
  end
end
```

- Uses the existing `/live` socket (no new socket needed).
- Keep the dep **always-on** (all envs) and gate the ROUTE at compile time
  with `if` — don't use `only: [:dev]` because a :staging env isn't always a
  standalone Mix env (`only: [:dev]` would silently drop it from staging).
- `oban_dashboard` takes `resolver:`, `oban_name:`, `as:`, `on_mount:`,
  `csp_nonce_assign_key:`, `logo_path:` options. Default `on_mount` includes
  `Oban.Web.Authentication` but no auth wall by default — fine for a
  dev/staging operator tool.

## Env gate as a pure, unit-testable function (prove :prod exclusion)

Make the guard extractable so you can prove the `:prod` exclusion without
booting `:prod`:

```elixir
defmodule BgWeb.Dashboard do
  @dashboard_envs [:dev, :staging]
  def enabled?(env \\ Mix.env()), do: env in @dashboard_envs
end
```

Router calls it inside a compile-time `if`, so `:prod`/`:test` never even
compile the dashboard routes. Unit-test the truth table (dev/staging true,
prod/test false) AND assert `/dashboard` is absent from
`Phoenix.Router.routes(BgWeb.Router)` in the `:test` env (the default
precommit env — this proves precommit never exercises the dashboard).

**Live-proof route presence without a web request** (each env is a separate
`mix` invocation):

```bash
# dev
MIX_ENV=dev mix run --no-start -e \
  'IO.inspect(Enum.any?(Phoenix.Router.routes(BgWeb.Router), &(to_string(&1.path) =~ "dashboard")), label: "dev")'
# => true
# prod (pass a dummy DB URL/SECRET_KEY_BASE; runtime.exs requires DATABASE_URL)
DATABASE_URL=ecto://postgres:postgres@localhost/x SECRET_KEY_BASE=$(openssl rand -hex 32) \
MIX_ENV=prod mix run --no-start -e \
  'IO.inspect(Enum.any?(Phoenix.Router.routes(BgWeb.Router), &(to_string(&1.path) =~ "dashboard")), label: "prod")'
# => false
```

Also run `MIX_ENV=prod mix compile --warnings-as-errors` (the Dockerfile
gate) to confirm your always-on dep compiles clean in prod even though the
route is absent.

## Health probe: reading the RUNNING Oban instance

- `Oban.queues/0` does NOT exist in Oban 2.23. Use `Oban.check_all_queues/0`
  (default instance name is the `Oban` module). It returns one map per
  running queue with keys `:queue`, `:limit`, `:paused`, and `:running` —
  after the check, `:running` is a **list of job ids** (`Engine.check_meta`
  `Map.put(meta, :running, jids)`), so count it with `length/1`, don't report
  it as a number directly.
- Never start a new Oban instance in the probe — only introspect the one in
  the supervision tree. Wrap the whole call in `rescue` + `catch :exit` and
  report `%{status: "down"}` on any error (e.g. the Registry isn't running).
- Under `testing: :inline` (test env), `check_all_queues` returns `[]` (no
  producers run) → report `%{status: "up", queues: %{}}`. Deterministic for
  tests.

## Two recurring Elixir gotchas hit here

- `Application.spec(:app, :vsn)` returns a **charlist** (`~c"0.1.0"`), not a
  binary — `List.to_string/1` it before putting it in a JSON payload
  (otherwise `is_binary` assertions on the JSON body fail).
- Uptime seconds the simple robust way: `:erlang.statistics(:wall_clock)`
  returns `{total_ms, _}`, so `div(total_ms, 1000)`.

## Umbrella-root `mix run` only boots root-dep apps

`mix run --no-halt` from the umbrella ROOT starts the applications in the
root's dep graph; a child app that no other child depends on (e.g. `bg_api`
if only `bg_web`/`bg_core` are referenced) will NOT have its endpoint up.
Run from `apps/<that_app>` to boot it — but note the pre-existing topology
gotcha: booting `bg_core` standalone can fail at app start if `bg_core`'s
plugin loader (`Bg.Extensions.Loader.boot`) expects `BgExt.*` plugins from a
`sibling` umbrella app (e.g. `bg_extensions`) that isn't in the current app's
dep graph. That's an app-boot artifact, not a code bug; a correct full
umbrella boot works. For JSON-endpoint verification, prefer the precommit
test suite over a live curl of an isolated app.