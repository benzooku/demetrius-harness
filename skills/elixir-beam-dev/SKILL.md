---
name: elixir-beam-dev
description: "Elixir/Phoenix dev. asdf, mix, precommit, Ecto 3.13 gotchas."
tags: ["elixir", "phoenix", "liveview", "ecto", "otp", "beam", "erlang", "asdf", "elixir-ls", "mix"]
related_skills: ["lsp-smoke-test", "codebase-onboarding", "systematic-debugging"]
---

# Elixir / BEAM development

Working on an Elixir / Phoenix / Ecto / OTP project. The user's box uses asdf
for version management with Erlang + Elixir installed in non-default locations.
**Read `references/this-box-setup.md` first** — it documents the PATH gotcha
that will otherwise bite you with `elixir: command not found` on every fresh
session.

## When to load this skill

- The user mentions Phoenix, LiveView, Ecto, OTP, Plug, Bandit, Oban,
  Broadway, Nerves, or any BEAM-language project (Elixir / Erlang).
- You need to set up Elixir tooling (asdf, elixir-ls, hex, rebar3).
- **You're writing or running a standalone `.exs` script** (no Mix project),
  reading a file or stdin, or someone asks how to "compile it to an exe" — read
  `references/standalone-scripts-and-escript.md` for the run commands, the
  `Enum.frequencies` / `map_reduce` / `product` recipes, the map-ordering trap,
  and what an escript actually is (one file, still needs Erlang's `escript` on
  PATH — not a portable binary).
- **You're benchmarking Elixir code, or turning a pile of one-file puzzle
  scripts into a Mix project** — same reference. It carries the
  `:timer.tc` vs Benchee rule (one timing is noise; read the deviation, not the
  average), the per-day layout that makes `mix run` / `mix test --only` work
  per day, the stdin/stdout harness shape (redirect to run, `capture_io/2` to
  test, `StringIO` group leader to bench), and the rule that matters most
  there: **wrap the user's code in one function and change nothing else** —
  no `solve/1`, no `parse!/1`, no helper extraction. They asked for a project
  around their code, not a rewrite of it. It also carries the benchmark-scope
  discipline: when asked whether a number measures only their code, time each
  component separately instead of asserting what is inside the timed region.
  And the boot-layer breakdown for "does it compile or parse at runtime":
  `lib/` modules are compiled ahead of time, so a per-run cost is Mix boot,
  not parsing, and measuring the layers is what proves it.
  Two rules from that reference that get violated otherwise: a faster variant
  goes in a NEW `dayNN_ai.ex` beside theirs, never into their file, and a
  solution reading `/dev/stdin` cannot be fed by `capture_io/2` — it needs a
  real process and a real redirect, because `System.cmd/3` has no `:input`
  option.
- A `.tool-versions` file is in the repo and you need to act on it.
- The task involves `mix` commands, `iex`, `mix precommit`, `mix ecto.*`,
  or Ecto query DSL.
- You're about to debug something inside `iex` (`respawn`, `:debugger`,
  `:observer`).
- **You're adding Oban workers** to an umbrella (or a non-umbrella
  Phoenix app) and the worker needs a `%Scope{}` for `Authz.assert_can!`
  or `ActivityLogs.emit/2`. Read `references/oban-worker-integration.md`
  for the system-scope pattern, the queue topology wiring (config +
  runtime override), `Oban.Testing` mode for `async: false` test files,
  and the cron registration gotchas. The "background identity" problem
  is a real design call that needs to be made before the first worker
  ships, not after.
- **You're auditing / fixing an existing Phoenix 1.8 project** — read
  `references/phoenix-1.8-audit-patterns.md` for the bug classes and
  test recipes that recur in that work. Use it before reading the
  project's docs and before assuming the bug list is complete — run
  `mix precommit` first, then re-read the audit with the failures in
  mind. If precommit ends RED, read
  `references/precommit-attribution.md` BEFORE deciding whether the
  task is clean or regressed — the recipe is to re-run precommit on
  the BASE branch (`HEAD~N`) with the same seed and diff the failure
  lists. A red precommit unique to the work branch is a regression;
  a red precommit that's a subset of the base failures is
  pre-existing and tickable as a separate cleanup. Captured from
  blackgem_v2 Task 3.10 close-out (2026-08-15).
- **You're porting `phx.gen.auth` output to an umbrella or otherwise
  "adapting" the generator** — read
  `references/phx-gen-auth-adapter-recipe.md` BEFORE you start. The
  canonical generator (`deps/phoenix/priv/templates/phx.gen.auth/`)
  is the spec; every piece of the 300-line `UserAuth` module exists
  for a security reason. The recipe enumerates each canonical piece
  that must survive the port (cookie protocol, broadcast channel,
  reissue flow, `renew_session` arity, both cookie-write clauses)
  with the symptoms that surface when a piece is missing or
  substituted.
- **You're shipping a JSON API surface with bearer-token auth + a
  generated OpenAPI spec** — read
  `references/bearer-token-auth-contract.md` BEFORE you start. The
  recipe covers the seven non-obvious mechanics that trip the
  first pass: bcrypt is NOT a lookup key (you need a deterministic
  `lookup_hash` alongside it), `Plug.RequestId` doesn't put
  `request_id` on `conn.assigns` by default (pass `assign_as:
  :request_id`), `OpenApiSpex.Plug.PutApiSpec` + `Paths.from_router/1`
  returns empty paths unless every route declares `operation :foo,
  spec: ...` (hand-build the Paths map instead), the spec envelope
  is a pure function on `Bg.ApiWeb.RenderError`, the
  `Bg.ApiWeb.ApiV1ContractTest` lock file with 5 assertions + 2
  verify-by-revert anchors is the durable contract, the two-hash
  migration is nullable + no-backfill, and the cross-tenant 404 vs
  403 distinction is enforced in `Bg.Api.Auth.revoke_token/2`, NOT
  in the controller. Distilled from blackgem_v2 Task 3.2 (2026-08-13).
- **You're building an Elixir plugin / extension surface** (`use
  Bg.Extensions.<Behaviour>` macros, plugin registries, dispatcher
  dispatch) — read `references/elixir-plugin-system-gotchas.md`
  BEFORE writing the `__using__/1` macro or the registry ETS table.
  Covers: `Module.get_attribute` vs `module_info(:attributes)` for
  persisted compile-time config (the latter is the only path that
  works on compiled modules); `apply/3` arity-from-list trap (passing
  the event in both the lookup key AND the args gives arity/N+1);
  `Version.parse("2.0")` returning `:error` (defaults must be
  `"2.0.0"`); `Task.Supervisor.async_nolink` vs `start_child` return
  shapes; `Task.yield/2` requiring the full `%Task{}` struct (not
  just the ref); ETS `:bag` vs `:set` for many-to-one plugin
  lookups; `assert/2` not auto-imported in `lib/` modules; `Req.Test`
  ownership model + the simpler pre-configured
  `%Req.Request{plug: ...}` pattern; `Bg.Lint.PluginDiscipline`
  regression-test scope. Distilled from blackgem_v2 Task 3.6
  (2026-08-14).
- **You're shipping a `bg_web` LiveView that writes through the bg_api / bg_core context layer** — read
  `references/bg-web-liveview-adapter.md` BEFORE you start. The
  recipe covers: the adapter pattern (call the bg_core context
  directly with the user's `%Scope{}`, NOT over loopback HTTP); the
  cross-LV one-time-data transfer problem (URL fragment +
  `Phoenix.Flash` + `push_navigate` each leak the secret — use a
  tiny `:ets` table with `peek/1 + delete/1` semantics); the
  LV-twice-mount lifecycle trap (`Phoenix.LiveViewTest.live/2`
  mounts the target LV twice, so a `take/1`-style one-shot read is
  empty after the first mount); the `bg_checkbox` multi-value
  pitfall (it hardcodes `value="true"` — multi-checkbox pickers
  need raw `<input type="checkbox">` with `name="x[]"`); the
  per-row action button shape (`phx-click + phx-value-id`) with
  `bg_modal` confirmation; and the `Phoenix.HTML.Form` with-no-schema
  pattern (built directly from
  `%Phoenix.HTML.Form{impl: Phoenix.HTML.FormData.Map, ...}` when
  the form has no schema and bg_web must not import one). **Section
  10 covers the LiveComponent pitfalls** (mount/1 does not see
  props; `handle_event`/`handle_params` require `{:noreply, socket}`,
  not `{:ok, socket}`; HEEx drops `phx-value-*` attrs whose value
  is `false`; `bg_list` is not slot-friendly; `render_component/2`
  doesn't work for LiveComponents — mount via `live/2` instead).
  Distilled from blackgem_v2 Tasks 3.3 + 3.5 (2026-08-13).
- **You're writing a "verify-by-revert" anchor test for a guard
  the PLAN describes** — read `references/verify-by-revert-anchor-placement.md`
  BEFORE you write the test. The plan describes anchors in terms of
  function calls to be added "eventually" by some follow-up task,
  and the plan inherits the description without re-checking the
  actual code. If the planned anchor target is missing in the
  source, the test goes GREEN for the wrong reason (the
  regressed code path never ran). The 4-check audit recipe at
  the bottom of that file (`grep -n "expected_call"` → write test
  → revert → re-apply) is the discipline that catches the gap.
  Captured from blackgem_v2 Task 3.3 (2026-08-13).
- **You're wrapping a context call in `rescue` inside a LiveView `handle_event`** — rescue only the PRE-write refusals (`Forbidden`, the org-scoped `NoResultsError` from the fetch). If the context commits a write and then re-reads or emits, an exception from that later step must not be rescued into a permission-denial flash: return an error tuple from the context (e.g. `{:error, :not_found}`) and map it in the handler. Also don't rescue `ArgumentError` around a context call — it would only come from the emit chain after the write. Every handler branch that reloads `:task` must rebuild the assigns derived from it (form + options), or the page shows a stale selection after a lost race. A helper that rebuilds those assigns must keep the mount's permission guard (`if can_assign, do: options(...), else: []`), or the guard lives only on the mount path and a future caller of the helper renders a populated option list.
- **You're writing or reviewing an Ecto schema's `changeset/1`**
  and the field has a `default:` — read
  `references/ecto-schema-changeset-anomaly.md` § "The `cast/3`
  no-op trap" BEFORE you rely on `validate_change/3` firing for
  `events: []` (or any value matching the schema default). The
  `cast/3` no-op makes the validator silently miss the case; the
  fix is `force_change/3` per-field. The same reference documents
  the `Repo.transact/1` return-shape contract (`{:ok, _}` only —
  bare `:ok` raises `ArgumentError`), which is a recurring footgun
  in worker record-write paths. Captured from blackgem_v2 Task
  3.4 (2026-08-13).
- **You're wiring an enforcement gate (seat limit, quota, plan cap)
  into an EXISTING context function** — read
  `references/ecto-gate-wiring-arity-fixture-gotchas.md` BEFORE you
  write the `/5` opts variant. Covers: the multi-arity + default-arg
  clause-conflict compile warning (`opts \\ []` on `/5` collides with
  an explicit `/4` delegate — put the default on one head OR give /5 a
  bare arg), the delegate-arity unwrapping trap (must preserve struct
  terms, not unwrap to a scalar), `get_by!` on the unique association
  column instead of `get!` on the child PK, the stale-struct-after-DB-
  write test trap, and the fixture-headroom pattern (give the shared
  org/member fixture generous capacity + test the gate boundary in
  dedicated tests that override it), plus the "error ATOM not a
  changeset/not a Forbidden-raise" binding. Captured from blackgem_v2
  Task 4.1 (2026-08-17).
- **You're calling `Oban.insert/1` from a context function that
  has its own tests, in a project with `Oban.Testing: :inline`**
  — read `references/oban-worker-integration.md` pitfall #9
  BEFORE wrapping the `Oban.insert/1` in `try/rescue/catch`. In
  test mode the worker runs synchronously inside the insert call,
  so a worker raise propagates up through the caller. The
  dispatcher / redeliver tests will fail with a phantom stack
  trace that names `Oban.Engines.Inline.insert_job` mid-stack —
  symptom of a worker bug surfacing through caller tests. The
  `safely_enqueue/1` pattern (best-effort + log) is the fix.
  Captured from blackgem_v2 Task 3.4 (2026-08-13).
- **You're adding a live Oban job dashboard and/or an enriched health
  probe to a Phoenix umbrella** — read
  `references/oban-web-dashboard-and-health-probe.md` BEFORE reaching for
  `phoenix_live_dashboard`. It has NO Oban page in 0.9.x and `oban 2.23`
  does not bundle `oban_web` — use the separate `oban_web` (Apache-2.0)
  dep via the `oban_dashboard` router macro. Also covers the env-gate-as-
  pure-function testability pattern that proves the `:prod` route
  exclusion (`mix run --no-start -e` route introspection per env), the
  `Oban.check_all_queues/0` health-probe API (`Oban.queues/0` doesn't
  exist in 2.23; `:running` is a jid list — count with `length/1`), the
  `Application.spec/2` charlist gotcha (`List.to_string/1` before JSON),
  and the umbrella-root `mix run` app-boot-graph scope. Captured from
  blackgem_v2 Task 4.2 (2026-08-17).

## If another session loaded `codebase-onboarding` first

That's the correct pre-cursor — that skill does parallel exploration of the
repo and produces an audit doc. This skill takes over once you've decided
"yes this is Elixir / Phoenix, let me actually compile and run it."

---

## Core workflow

### 1. Toolchain on PATH (already handled — verify, do not re-export)

`mix` and `elixir` resolve through wrapper scripts in `~/.local/bin/` that
put asdf's shims on PATH themselves. **Do not export asdf's PATH yourself**
— that creates a second resolution for the same binary and hides a real
breakage.

Verify (do not "fix"):

```bash
which mix          # -> ~/.local/bin/mix
mix --version
```

If `which mix` is EMPTY, the wrapper is missing or broken — that is the
only case where you touch PATH. `asdf` itself is NOT on the agent's
non-interactive PATH; call `~/.asdf/bin/asdf` by absolute path.

### 2. Read the project's `.tool-versions`

This single file pins every BEAM-language version the project cares about.
The Phoenix convention is to commit it:

```
erlang 28.4.1
elixir 1.19.5-otp-28
```

`asdf current` reads this and switches versions automatically. If a version
listed isn't installed, run `~/.asdf/bin/asdf install <tool> <version>`
before doing anything else.

**Pitfall:** `elixir-ls` is NOT in `.tool-versions` by default. Add it if
you want it pinned per-repo. Otherwise install it ad-hoc:

```bash
~/.asdf/bin/asdf plugin add elixir-ls          # juantascon/asdf-elixir-ls
~/.asdf/bin/asdf install elixir-ls latest
~/.asdf/bin/asdf set -p elixir-ls 0.31.1       # pins to this repo only
```

### 3. Install deps + create DB

```bash
mix deps.get
mix ecto.create            # only if no dev DB exists
mix ecto.migrate           # applies priv/repo/migrations
mix run priv/repo/seeds.exs
```

DB credentials come from `config/dev.exs` → `MyApp.Repo` (or whatever
the app's Repo is). Override via `DATABASE_URL` env var where needed.

**Pitfall — test and dev databases are separate.** Umbrella
`config/test.exs` typically sets
`database: "myapp_test#{System.get_env("MIX_TEST_PARTITION")}"`, distinct
from `myapp_dev` in `config/dev.exs`. Anything you do via `mix run` (or
`psql` against the dev DB) does NOT affect what `mix test` sees. If a
test fails on a constraint that you "just dropped" with `mix run`, you
dropped it in the wrong database. For verify-by-reverting exercises
(drop a constraint, confirm test goes red, re-add), run the SQL against
the TEST database: `PGPASSWORD=… psql -U postgres -h localhost -d
myapp_test -c "ALTER TABLE … DROP CONSTRAINT …"`. Don't forget to restore
the constraint after.

### 4. Verify the build before running

```bash
mix compile                # warnings only
mix compile --warnings-as-errors    # the precommit gate
```

**Many Phoenix projects put `compile --warning-as-errors` in `mix precommit`.**
Treat any warning as a real failure to fix, not noise. Common culprits:
- unused variables (prefix with `_`)
- grouped-clause warnings (move clauses next to each other)
- `class=` on a component declared `:string` getting a list
  (HEEx class list syntax — see `references/eex-class-lists.md`)

If precommit fails, run the failing piece alone first to see all output
cleanly. Then `mix format` and `mix test --failed` until green.

### 5. Run the server

```bash
iex -S mix phx.server       # foreground + REPL (preferred for debugging)
# or
mix phx.server              # foreground, no REPL
```

Visit `http://localhost:4000`.

For tailwind / esbuild rebuilds to take effect, assets must be built once:
`mix assets.setup && mix assets.build`. In dev they rebuild on the fly.

---

## Reference files in this skill

- `references/verify-by-revert-anchor-placement.md` — anchors must exist in the source before the test can lock them. **READ FIRST** when writing a verify-by-revert test for a plan-described guard.
- `references/this-box-setup.md` — exact paths and exports for this host
- `references/elixir-regex-gotchas.md` — three pitfalls with `/.../`
  sigil vs `~r/.../` sigil, capture-group shapes for `Regex.run`, and
  `\z` vs `\Z` for file content. Hit when writing text-grep / structure
  pinning tests.
- `references/eex-class-lists.md` — the `class={[...]}` gotcha with
  component declarations and how to fix mismatched `Icon` / `input`
  components
- `references/phx-new-app-surface-matrix.md` — what each
  `mix phx.new` flag actually controls (and what it does NOT). Critical
  for umbrellas where one child app is supposed to be data-only but
  the generator still produces an Endpoint. Read before scaffolding.
- `references/ecto-enums-execute.md` — creating Postgres-native enum
  types (one per enum family) via `execute/2`, with the TDD pattern that
  uses `for ... unquote(name) ...` to generate per-enum tests.
- **`references/precommit-attribution.md`** — the BASE-branch re-run
  recipe for task close-outs. When `mix precommit --seed 0` ends
  red, re-run it on `HEAD~N` with the same seed and diff the failure
  lists to attribute regressions vs. pre-existing baseline bugs.
  Includes the failure-attribution matrix and a worked example
  (blackgem_v2 Task 3.10, 2026-08-15). Read this BEFORE writing
  `last_precommit: red | green` to the spine or ticking a build-
  sequence row whose precommit is red. Also covers the
  pre-dispatch sibling discipline: re-run the gate yourself before
  dispatching, because the spine's `tests_passing` /
  `tests_failing` numbers are a stale cached assumption until
  a fresh re-run confirms them (worked example: blackgem_v2
  Task 3.10.x, 2026-08-17 — spine said 8, fresh run said 7 with
  one NEW failure not in the spine's list).
- **`references/ecto-schema-changeset-anomaly.md`** — when a schema ships
  with the wrong-arity `changeset/1` (attrs only) and you can't
  rewrite it, the context has to wrap `cast/3` itself. The pattern
  for Phase-1.2 v2 schemas (`Bg.Organizations`, `Bg.Projects`),
  including the cast-field-list ownership question, telemetry
  interaction, the `Repo.insert!` vs `Repo.insert` choice inside
  `Repo.transact`.
- **`references/ecto-gate-wiring-arity-fixture-gotchas.md`** — wiring an
  enforcement gate into an existing context: multi-arity + default-arg
  clause conflict, delegate-arity struct-unwrap trap, `get_by!` vs
  `get!` on the association column, stale-struct-after-write in tests,
  and the shared-fixture headroom pattern for gate boundaries.
  Captured from blackgem_v2 Task 4.1 (2026-08-17).
- **`references/umbrella-dep-and-psql-gotchas.md`** — three pitfalls at
  the seam between Mix's dep graph and shell-built bootstrap
  scripts: (1) umbrellas with a duplicate dep declared in the root
  `mix.exs` AND a child `apps/<x>/mix.exs` reject `mix deps.get` when
  the option lists (`only:`, `runtime:`, `targets:`) disagree; (2) the
  post-verify-by-reverting history-cleanup recipe (drop the
  `Revert …` + `Reapply …` noise commits via `git reset --hard` +
  `cherry-pick`); (3) the psql `:'VAR'` substitution trap that turns
  `PASSWORD :'DB_PASSWORD'` into a server-side syntax error inside
  `DO $$ … $$` blocks — fix with top-level `SELECT format(... %L,
  :'DB_PASSWORD') WHERE NOT EXISTS (...) \gexec`, not bash-layer
  sed/printf substitution.
- `references/phoenix-1.8-scaffolding.md` — gotchas from a fresh
  `phx.new` + `phx.gen.auth` build: mailer stubbing, embed_templates
  paths, flash_group, on_mount session map, on_mount redirect,
  infinite-redirect bug, real file uploads, calendar/photo cell CSS,
  Playwright + headless Chrome verification flow
- `references/umbrella-child-double-namespace.md` — when a Phoenix child
  app's directory name ends with `Web` (e.g. `bg_web`), `mix phx.new`
  defaults to a `BgWebWeb` double-namespace; how to scaffold correctly
  with `--module` from the start, and how to rename comprehensively after
  the fact (the case where the wrong shape is already in the repo)
- **`references/oban-worker-integration.md`** — wiring Oban 2.x into a
  Phoenix 1.8 umbrella. The "background identity" problem and the
  system-scope pattern (`Bg.Authz.system_scope_for_org/1`), the queue
  topology + the `BG_OBAN_QUEUES` runtime override parser, the
  `Oban.Testing` `:inline` test mode and the `async: false` gotcha, the
  `Oban.Cron` child-spec shape (NOT inside `Oban.config()`), the
  worker placement rule (`apps/bg_core/lib/bg_core/workers/`), and the
  per-worker scope hygiene pattern. Distilled from blackgem_v2 Task
  2.3 (2026-08-11).
- **`references/oban-web-dashboard-and-health-probe.md`** — wiring the
  Oban Web dashboard (`oban_web` + the `oban_dashboard` router macro;
  NOT `phoenix_live_dashboard`, which has no Oban page in 0.9.x; NOT
  bundled in `oban` 2.23) plus an enriched `/health` probe reading the
  running Oban instance via `Oban.check_all_queues/0`. Includes the
  env-gate-as-pure-function pattern (prove `:prod` route absence via
  `mix run --no-start -e` `Phoenix.Router.routes` introspection per
  env), the `Application.spec/2` charlist-vsn gotcha, and the
  umbrella-root `mix run` boot-graph scope + sibling-app plugin-loader
  boot artifact. Captured from blackgem_v2 Task 4.2 (2026-08-17).
- `references/umbrella-context-liveview-scaffold.md` — the
  12-commit rollout pattern when "basic LiveView pages (list/create/
  show/edit) for every Phase-2 context" lands as one task. Covers
  the stub-then-replace router pattern, the per-context
  `*_attrs_changeset/1` + `/*_attrs_changeset/2` pair, the
  cross-tenant test contract per context, the verify-by-reverting
  recipe for both layers (bg_web grep + bg_core filter).
- `references/cross-tenant-security.md` — the cross-tenant
  security contract for `bg_core` contexts and the bug class that
  recurs in every write context. Confirmed 2026-08-12 on blackgem
  Task 2.6.
- `references/macro-hygiene-use-chains.md` — when Phoenix 1.8
  macros nest, the nested `import` calls AND `@attribute` assignments
  can silently drop. Symptom: LiveView renders `<.bg_button>` as
  literal text. The **corrected** recovery shape: inline EVERYTHING
  directly in the outermost `quote do` block of each
  `BgWeb.<template>/0` macro. Captured from blackgem_v2 Task 3.1
  (2026-08-12).
- `references/regression-discipline-test.md` — the
  `Bg.RegressionsTest` + `Bg.Core.DataCaseTest` +
  `Bg.Core.AuditLogEmissionTest` recipe for `12-TESTING.md` §
  "Regression discipline". The three files Phase-2 ships, the
  source-grep test pattern, the guest-deny + cross-tenant scope
  anchors, and the "absence as DEVIATION" pattern. Captured from
  blackgem_v2 Task 2.7 (2026-08-12).
- `references/phoenix-1.8-audit-patterns.md` — bug classes that recur
  when *fixing* an existing Phoenix 1.8 project. Covers compile-warning
  recipes, real-bug recipes, test recipes, and `phx.gen.auth`
  adaptation pitfalls.
- `references/phx-gen-auth-adapter-recipe.md` — checklist for umbrella
  ports of `phx.gen.auth`. Read this BEFORE porting `phx.gen.auth`,
  and diff your output against it after.
- `references/bearer-token-auth-contract.md` — the seven
  non-obvious mechanics for shipping a JSON API with bearer-token
  auth + a generated OpenAPI spec. Captured from blackgem_v2 Task 3.2
  (2026-08-13).
- `references/verify-by-revert-anchor-placement.md` — the
  "anchors must exist in the source before the test can lock them"
  trap. Plan-described anchors often reference a guard call that
  isn't yet in the code (the plan inherited the description from a
  spec doc, not from the live source). The test then goes GREEN
  for the wrong reason — the regressed code path never ran. The
  4-check audit recipe (grep → write test → revert → re-apply)
  catches the gap. The `add_member_fixture`-returns-`{:ok, scope}`
  tuple-unwrapping trap is also embedded here. Captured from
  blackgem_v2 Task 3.3 (2026-08-13).
- `references/bg-web-liveview-adapter.md` — the `bg_web`
  LiveView-adapter pattern + cross-LV one-time-data transfer +
  per-row `bg_table` action buttons + `bg_modal` confirmation +
  multi-value checkbox pitfall + the `Phoenix.HTML.Form`
  without-Ecto-schema pattern **+ Section 10: LiveComponent
  pitfalls** (mount/1 vs update/2, handle_event return shape,
  phx-value-* false-attr omission, bg_list slot shape,
  render_component/2 limitation). Captured from blackgem_v2
  Tasks 3.3 + 3.5 (2026-08-13).
- **`references/elixir-plugin-system-gotchas.md`** — 16 footguns
  hit while building the five `Bg.Extensions.<Behaviour>` macros +
  the plugin registry GenServer + dispatcher + `apps/bg_extensions`
  worked examples. Use as a checklist before writing any new
  behaviour's `__using__/1` macro or plugin registry. Captured from
  blackgem_v2 Task 3.6 (2026-08-14).
- `references/build-sequence-tick-row-amend.md` — the
  placeholder-SHA → pre-amend-SHA → close-out-amend chain for
  build-sequence tick rows that name a commit SHA in the SAME
  commit as the work. Use before ticking any row that cites a SHA.
  Captured from blackgem_v2 Task 3.9 (2026-08-15).
- `references/verify-by-revert-anchor-shapes.md` — the
  **stub-anchor** shape (the guard doesn't exist anywhere;
  build it into the test stub), the **pass-by-wrong-reason**
  shape (the anchor target's input triggers a different clause
  than the guard modifies; add a parseable/parseable-or-correct-
  mode fixture), and the **race-branch** shape (a branch only
  another process can reach mid-call — lock it with a
  `[:bg, :core, :repo, :query]` telemetry hook, and never use
  `not Process.get(flag)` in the handler: it raises on nil and
  telemetry silently detaches the handler, leaving the test green).
  Companion to
  `references/verify-by-revert-anchor-placement.md` which
  covers the standard 4-check audit shape. Captured from
  blackgem_v2 Task 3.6 (2026-08-14). Updated 2026-08-14 with the
  cross-reference to `verify-by-revert-anchor-placement.md` §
  "Pass-by-wrong-reason shape" so future readers of gotcha § 3
  (`Version.parse("2.0")` returns `:error`) can find the
  verify-by-revert connection.
- `references/standalone-scripts-and-escript.md` — standalone `.exs` scripts,
  file/stdin input, `Enum` recipes (`frequencies`, `map_reduce`, `product`,
  deterministic top-N), escript vs `mix release` vs a real binary, benchmarking
  with `:timer.tc` and Benchee, the per-day Mix project layout, and how puzzle
  sites grade submissions.
- `scripts/install-elixir-ls.sh` — repeatable install recipe
- `scripts/lsp-smoke-test.py` — JSON-RPC smoke test for the Elixir-LS
- `scripts/use-chain-introspection.exs` — `mix run --no-start` script
  that audits every consumer module of a `use`-chain in ~1s. Used to
  diagnose the nested-`__using__/1` import-drop bug covered in
  `references/macro-hygiene-use-chains.md`. Edit the
  `consumer_modules` list at the top to point at your LiveViews.

## See also

- `lsp-smoke-test` — for verifying any LSP works before relying on it
- `codebase-onboarding` — for first entry into a repo (this skill
  takes over after the audit phase)
- `systematic-debugging` — for runtime bugs that survive past "looks
  right in the source". The audit-patterns reference in this skill is
  the static-analysis counterpart: when the bug is in the source, not
  the runtime behavior.
