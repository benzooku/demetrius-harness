# Regression discipline + audit-log-emission test recipes

Test patterns for `design/v2/12-TESTING.md` § "Regression discipline" —
the lifecycle of a known bug's lock-in test inside a `bg_core` umbrella.
Captured from blackgem_v2 Task 2.7 (2026-08-12).

## Three files every Phase-2 umbrella should ship

### 1. `Bg.RegressionsTest` — the living changelog of fixed bugs

One file, one module, one `async: false` (deterministic seed-run order).
Each `describe "BUG-N"` block covers a single bug. Tests assert the
**current** contract; the audit step reverts the fix and confirms the
test goes RED.

**Anchoring a cast-list regression** (the recurring class — relevant when
contexts ship `*_attrs_changeset/1` arity-1 forms):

```elixir
test "preserves :recurring_rule on a map input that includes it" do
  cs = Bg.Tasks.task_attrs_changeset(%{
    title: "T", status: "todo", importance: "medium",
    recurring_rule: "daily"
  })
  assert Ecto.Changeset.get_field(cs, :recurring_rule) == "daily"
end
```

The verify-by-revert target is the cast list in the source. Remove the
field from the cast list, the test goes RED with `nil` vs the expected
string. Restore, GREEN.

**Anchoring a system-scope emit regression** (the class when a worker
calls into a context that probes `scope.user.id`):

```elixir
test "emits a row with actor_user_id: nil when caller is a system scope" do
  {org, _user, _scope} = organization_fixture()
  {:ok, system_scope} = Bg.Accounts.system_scope_for_org(org.id)
  {:ok, %ActivityLog{} = log} = ActivityLogs.emit(system_scope,
    verb: "created", resource_type: "test", resource_id: 1)
  assert log.actor_user_id == nil
end
```

The verify-by-revert target is the eager `scope.user.id` default. The
fix path is `Keyword.get_lazy(opts, :actor_user_id, fn -> scope.user && scope.user.id end)`.

**Anchoring a tuple-order contract bug** (the class when a custom
data path returns `{a, b}` but the consumer expects `{b, a}`):

```elixir
test "join-table branch returns {action, resource} tuples (matching can?/3)" do
  # ... build a custom role with one permission row ...
  role = Bg.Core.Repo.get!(Bg.Organizations.OrganizationRole, custom_role.id)
  keys = Bg.Authz.effective_keys(role)
  assert {:read, :project} in keys
end
```

The verify-by-revert target is the `|> Enum.map(&from_db_key/1)` line.
Swap the tuple order back to `{resource, action}` and the test goes RED
with `{:read, :project} not in keys`. Restore, GREEN.

### 2. `Bg.Core.DataCaseTest` — wiring lock (no behavior to revert)

Per the plan's verify-by-reverting table: "skip — this file locks the
wiring, not a behavior; nothing to revert." The shape is *structural*
and pivots to a **source-grep** test pattern (see the corresponding
pitfall in the SKILL.md).

Coverage:

- `function_exported?(Bg.Core.DataCase, :setup_sandbox, 1)` — the
  setup callback anchor
- `File.read!("data_case.ex") =~ ~r/setup tags do/` — the setup/1 body
- `File.read! =~ ~r/setup_sandbox\(tags\)/` — the per-test ownership
- `File.read! =~ ~r/Sandbox\.stop_owner/` — the on_exit cleanup
- `File.read! =~ ~r/use ExUnit\.CaseTemplate/` — the `use` macro
- `File.read! =~ ~r/Repo\.insert!\(/` per-fixture (count bounded at 1
  each for the two documented exceptions, 0 everywhere else)
- Per-fixture happy-path call → returns `{resource, scope}` tuple whose
  second element is a `%Scope{}`

The grep assertions must be tight enough that removing the locked
string breaks the test (i.e. `=~ ~r/setup_sandbox\(tags\)/` is tight;
`=~ ~r/setup_sandbox/` is too loose — it matches the documentation
comment too).

### 3. `Bg.Core.AuditLogEmissionTest` — per-surface audit-log assertions

Per the spec at `12-TESTING.md` § "Regression discipline":
> the audit log assertions

For Phase-2 the audit log ONLY fires from the worker layer:

```elixir
test "Bg.Workers.RecurringTasks emits a created activity-log row on spawn" do
  {org, _user, scope} = organization_with_scope_fixture()
  _source = source_task_fixture(org, scope,
    recurring_rule: "daily", status: "done",
    completed_at: add(-86_400), due_date: add(-1))
  perform_job(RecurringTasks, %{"trigger" => "cron"}, [])

  logs = ActivityLogs.list_activity_logs(scope, resource_type: "task")
  assert length(logs) == 1
  log = hd(logs)
  assert log.verb == "created"
  assert log.resource_type == "task"
  assert log.actor_user_id == nil  # system scope
end
```

**The guest-deny anchor** (the canonical verify-by-revert target):

```elixir
test "raises Forbidden for a guest scope (no :audit on :activity_log)" do
  owner_user = user_fixture()
  {_org, ^owner_user, owner_scope} = organization_fixture(...)
  guest = user_fixture()
  {:ok, _} = Bg.Organizations.add_member(owner_scope, ..., guest, :guest)
  {:ok, guest_scope} = Bg.Authz.scope_for(guest, ...)

  assert_raise Forbidden, fn ->
    ActivityLogs.emit(guest_scope, verb: "created",
      resource_type: "task", resource_id: 1)
  end
end
```

Revert target: remove `Authz.assert_can!(scope, :activity_log, :audit)`
from `ActivityLogs.emit/2`. The guest call silently succeeds, the test
goes RED with "expected `Forbidden` raise, nothing was raised."

**The cross-tenant scope filter** (separate anchor — covers the
`list_activity_logs` reader side):

```elixir
test "scope_a does NOT see org_b's activity-log row" do
  {org_a, _, scope_a} = organization_with_scope_fixture()
  {org_b, _, scope_b} = organization_with_scope_fixture()
  {:ok, _} = ActivityLogs.emit(scope_b, verb: "created",
    resource_type: "task", resource_id: 99)
  assert ActivityLogs.list_activity_logs(scope_a) == []
  assert length(ActivityLogs.list_activity_logs(scope_b)) == 1
end
```

Revert target: drop the `where: l.organization_id == ^org_id` filter
from the `list_activity_logs` base query. The reader sees the row
across tenants, the test goes RED.

**The "absence as DEVIATION" pattern** — when a context does NOT emit
today, lock the gap explicitly:

```elixir
describe "DEVIATION: Phase-2 contexts do NOT emit audit-log rows" do
  test "Bg.Tags.create_tag/2 does NOT emit an activity-log row" do
    {_, _, scope} = organization_with_scope_fixture()
    _tag = TagsFixtures.tag_fixture(scope)
    logs = ActivityLogs.list_activity_logs(scope)
    assert logs == [],
      "DEVIATION: Bg.Tags.create_tag/2 emitted an audit-log row " <>
      "(Phase 3 surface change — update this test to assert the " <>
      "new positive contract)"
  end
end
```

The discipline is the inverse of the `DEVIATION:` pattern in
`cross-tenant-security.md` (which captures broken behavior): here we
capture **missing** behavior. When the future fix lands, the test
fails with a clear "if this fails, the fix has landed" signal — the
implementer either updates the test to the positive contract or
surfaces this deviation in their PR. Don't sneak `ActivityLogs.emit/2`
calls into the contexts as part of an "audit log assertions" task —
that's a separate Phase-3 surface change.

## Verify-by-reverting procedure (the audit step)

The audit commit is the load-bearing one. The protocol:

1. **Save the real-commit SHAs first.** `git log --oneline -10` and
   copy the commit SHAs you'd be resetting to. After `git reset --hard`,
   those SHAs are unreachable and `git cherry-pick` cannot find them.
2. **Revert surgically.** Edit the source file (delete the cast-list
   field, remove the `assert_can!` call, swap the tuple order — whatever
   the target is) with `write_file` or Python `str.replace`. Do NOT
   commit the revert.
3. **Run the targeted test.** `mix test path/to/test.exs:line` or
   `mix test --only describe:"BUG-N"`. Confirm RED.
4. **Restore the source.** Same path, same tool, but with the original
   content. `mix test` confirms GREEN.
5. **Run `mix precommit` on the full suite.** Confirm the SVG of
   restored + work + audit + tick is GREEN as a whole.

The audit step does NOT typically land a separate commit for the
revert + restore dance. The git tree is clean at the end (the work
commit + the audit commit + the tick commit). Confirmed 2026-08-12 on
blackgem Task 2.7: BUG-3 cast-list revert took 3 RED tests, then
restore took 16 GREEN — total wall time ~90 seconds.

## Commit order discipline (the close-out pattern)

The five-commit pattern across `bg_core` task close-outs:

1. `test(bg_core): Task X.Y — <delivery-unit-1>` — the test file
2. `test(bg_core): Task X.Y — <delivery-unit-2>` — the next test file
3. ...
4. `docs(design): Task X.Y audit — <deviation-summary>` — the audit step
5. `docs(build): tick Task X.Y — <closing one-liner>` — the tick commit

Each commit message body must describe the deliverable + the
verify-by-reverting confirmations + the deviation (if any). The
close-out pattern reads the commit log as a wall of test evidence,
not a wall of "stuff happened."

## Cross-references

- `oban-worker-integration.md` — system_scope_for_org/1 + the
  `actor_user_id: nil` pattern that the BUG-2 test above exercises.
- `cross-tenant-security.md` — the `DEVIATION:` lock-in pattern for
  broken behavior; this file's `DEVIATION:` pattern for missing
  behavior is the inverse.
- `phoenix-1.8-audit-patterns.md` — the structural-regression test
  pattern at `regressions_test.exs` lives in the same family as
  boundary regression tests in `Bg.Schema.TaskNNCoverageTest`.
