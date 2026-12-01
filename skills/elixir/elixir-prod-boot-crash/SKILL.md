---
name: elixir-prod-boot-crash
description: "Use when MIX_ENV=prod boot crashes but mix test is green."
---

# Elixir prod-boot crash — test-mode-mask pattern

## When to load

You just hit one of these:

1. `mix test` is GREEN but `docker compose up` (or `MIX_ENV=prod mix phx.server`) crashes the supervisor during `Application.start/2`. Stack trace shows either:
   - `** (ArgumentError) The module X was given as a child to a supervisor but it does not implement child_spec/1.` — module name is correct in tree but the runtime doesn't find `child_spec/1` on it.
   - `** (BadArityError) #Function<.../N in Mod.fun> with arity N called with 1 argument ({X, Y})` — captured-function shape calling a fn that expects positional args with a tuple-as-single-arg.
2. A test-env-specific `Mix.env() == :test` config branch in `Application.start/2` returns `[]` (or `nil`) for a supervisor child, masking the prod-boot path.
3. You see this in a docker log: `Application bg_core exited: exited in: Bg.Core.Application.start(:normal, [])` followed by the two error shapes above.

## Root-cause families (two load-bearing shapes, both seen in blackgem_v2)

### Shape A — dead module name (Task 3.10.y)

**Symptom:** `** (ArgumentError) The module Oban.Cron was given as a child to a supervisor but it does not implement child_spec/1.`

**Cause:** A library upgrade renamed the module (Oban 2.x renamed `Oban.Cron` → `Oban.Plugins.Cron`). The source code still references the dead name. The supervisor `child_spec/1` lookup runs at boot, fails fast.

**Mask:** `oban_cron_plugin/0` (or analogous fn) returns `[]` when `Mix.env() == :test`, so the broken `{Oban.Cron, ...}` child is never started under `mix test`.

**Fix:** rename the module in `Application.start/2`'s children list. No other changes.

### Shape B — captured-function tuple splat (Task 3.10.z)

**Symptom:** `** (BadArityError) #Function<.../2 in Bg.Extensions.Loader.register_plugin> with arity 2 called with 1 argument ({BgExt.DocsLinker, []})`

**Cause:** `Enum.each(list, &Mod.fun/N)` — `Enum.each/2` calls the fn with ONE argument (the current element, here a `{module, opts}` tuple). `&Mod.fun/N` is shorthand for `fn x -> Mod.fun(x) end` (arity-1 lambda wrapping the call). It does NOT splat tuples into positional args. The captured fn receives the whole tuple as its first arg, and `Mod.fun/N` (arity N>1) raises `BadArityError`.

**Mask:** `Application.get_env(:bg_core, :enabled_extensions, [])` returns `[]` in `:test` (the test-env default), short-circuiting the `boot/0` fn at the `[] -> :ok` branch before reaching the broken `Enum.each` call. Only `MIX_ENV=prod` (or `:dev`/`:staging`) reaches the broken branch.

**Fix:** replace `Enum.each(list, &Mod.fun/N)` with `Enum.each(list, fn x -> ... end)` (or `fn {a, b, ...} -> Mod.fun(a, b, ...) end` to splat the tuple explicitly).

## Mental model for the captured-function shape (Shape B)

- `&Mod.fun/N` ≈ `fn x -> Mod.fun(x) end` — arity-1 lambda wrapping the call.
- It does NOT splat tuples. The right mental model is "wrap one arg, call the fn with that one arg."
- For splat, you need an explicit pattern match: `fn {m, o} -> Mod.fun(m, o) end`.
- Don't confuse with `apply/3` — `apply(Mod, :fun, [arg1, arg2])` DOES splat its list argument into positional args. `Enum.each(list, &Mod.fun/N)` does NOT splat; it calls `Mod.fun(element)` for each `element` in `list`.

## The regression-lock shape (works for both A and B)

Since the bug only fires in non-test envs, you cannot boot the app to test it. The lock must:

1. **Source-text grep anchor**: assert the source file contains the LIVE shape (and refutes the dead shape). Reads the production file via `File.read!/1` + `String.contains?/2` / `=~ /regex/`. Goes RED if the shape is reverted.
2. **Source-text grep anchor (negative)**: refute the DEAD shape. Goes RED if the dead shape comes back.
3. **Semantic anchor**: directly call the affected fn / supervisor child resolver in `:test` mode, after using `Application.put_env/3` + `on_exit` to flip the env config to the prod-shape (non-empty list, non-`:test` plugin config, etc.). Goes RED with the exact `BadArityError` / `ArgumentError` shape if the fix is reverted.

Template at `apps/bg_core/test/bg/regressions/bg_test_310y_test.exs` (Shape A) + `apps/bg_core/test/bg/regressions/bg_test_310z_test.exs` (Shape B). Both use the same 3-anchor pattern.

The `Application.put_env/3` + `on_exit` pattern from `loader_test.exs:57-60` is the canonical way to exercise the prod-config branch inside `:test`:

```elixir
test "the prod-config branch works" do
  previous = Application.get_env(:bg_core, :enabled_extensions)
  Application.put_env(:bg_core, :enabled_extensions, [{SomePlugin, []}])
  on_exit(fn -> Application.put_env(:bg_core, :enabled_extensions, previous) end)

  assert :ok = Loader.boot()
  assert SomePlugin in Registry.list(:task_hook)
end
```

## Verify-by-revert discipline

1. GREEN baseline with fix in tree → all 3 anchors pass.
2. Revert the production-code fix → all 3 anchors flip RED (source-text anchors with messages naming the dead shape; semantic anchor with the exact `BadArityError` / `ArgumentError` shape from the docker log).
3. Restore the fix → all 3 anchors GREEN again.
4. The semantic anchor's stack trace MUST match the docker log's stack trace shape (modulo function-reference IDs) — this is the empirical proof that the test exercises the prod-boot path.

## Don't do this

- Don't remove the `Mix.env() == :test` mask — it's load-bearing for test isolation (we don't want `mix test` to load real plugins or spin up cron schedules). Keep the mask + add the semantic anchor that exercises the prod-config branch via `put_env`.
- Don't change `:oban` version pin or other dependencies just to make the boot work — that's masking the real bug.
- Don't tick the box before `mix precommit --seed 0` is GREEN. The test-env-mask pattern means precommit CAN be green with the bug live; the regression lock is the only thing that catches it. Verify-by-revert is the gate.

## Cross-reference

- Task 3.10.y (Oban.Cron rename) — `apps/bg_core/lib/bg_core/application.ex:76` — deviation bullet `2026-08-17 (Task 3.10.y close-out)` in `design/v2/03-DATA-MODEL.md:1225`.
- Task 3.10.z (lambda fix) — `apps/bg_core/lib/bg/extensions/loader.ex:44` — deviation bullet `2026-08-17 (Task 3.10.z close-out)` in `design/v2/03-DATA-MODEL.md:1227`.
- Both tasks' regression locks: `apps/bg_core/test/bg/regressions/bg_test_310{y,z}_test.exs`.
- The general pattern ("test-mode mask hides prod-boot crash") is the load-binding going forward: if a future task adds another `Mix.env() == :test` branch to `Application.start/2`, it MUST come paired with a semantic regression lock that exercises the prod-config branch via `put_env` + `on_exit`. Add this to the design doc's "Bindings" section if/when the next such task lands.