---
name: dispatcher-absorbs-closeout
description: Absorb the close-out yourself when subagent runs out.
---

# dispatcher-absorbs-closeout

When the task-dispatch subagent hits its tool-call budget mid-task, the cleanest pattern is NOT to dispatch a third follow-up subagent. It's for the dispatcher to absorb the remaining close-out work directly.

**Know the cap you are sizing against.** A leaf child is cut at about **100 tool calls in one turn** (a turn budget, not the iteration count: `delegation.max_iterations` is separate). A seven-finding fix task burned 67 API calls in ~14 min and stopped mid-edit with the tree NOT compiling (an undefined variable from a half-landed patch, one arity mismatch in a helper call). So a fix task with 5+ independent findings, each needing its own commit and revert-verified test, does not fit one leaf dispatch: split it (≤4 findings per child) or budget for absorption up front. See `references/cap-mid-edit-absorption.md` for the first moves when the cap lands mid-edit.

**Recurring pattern (Task 4.10 / 5.1 / 5.3 in 2026-08/09):** three of the last four Blackgemux dispatches hit the 200-call cap mid-flight and required dispatcher absorption. This is the dominant close-out mode for multi-slice tasks (form LVs + bg_core context + architectural moves + docs-tick + spine update), NOT an edge case. **Plan for it up-front:** when a task has ≥3 atomic commits AND ≥1 architectural deviation AND ≥1 architectural move (route scope changes, app boundary moves, route inversion), budget for the dispatcher to absorb the last1-2 commits even on a clean run. The recipe below works.

## When to use this pattern

Use when ALL of the following are true:

1. The subagent reported a CLEAN STOP (honest list of "what's done" + "what's remaining") — not a crash or loop.
2. The plan file (`/.hermes/plans/<date>_task-X-Y.md`) is comprehensive and self-contained — the remaining work is mechanical glue + verification + docs, not new design decisions.
3. There's existing uncommitted code in the working tree (subagent got partway through a workstream) — you need to read it first to understand what's half-built.
4. The remaining work is bounded — typically 3-6 commits worth (coverage lock + design-doc updates + tick + push).

Do NOT use this when:

- The subagent's report is vague or contradicts the plan (re-dispatch is cheaper than guessing).
- There's no plan file or the plan is skeletal (the subagent was improvising — re-dispatch with a better prompt).
- The remaining work requires another full design pass (escalate to the user).
- Two consecutive subagents have failed the same task (escalate; the pattern is real, not noise).

## Pattern (the 10-step recipe)

### Step 1: Inventory the uncommitted state

```bash
git log --oneline -10
git status --short
git log --pretty=format:'%h | %an <%ae> | %s' -5
```

Read the uncommitted files BEFORE doing anything. The subagent may have half-written context modules, LV stubs, or test files that look broken in isolation but are 80% done.

### Step 2: Verify the prior subagent's work compiles + the per-file tests pass

```bash
timeout 60 mix test <uncommitted-test-file>.exs
timeout 90 mix compile --warnings-as-errors
```

If the uncommitted work is broken, FIX IT before continuing. Don't ship broken tests because the subagent left them half-written — that's a 30-second `sed` fix, not a re-dispatch.

### Step 3: Diagnose the mid-task failure pattern

Common causes (in order of frequency, expanded after the 2026-08-21
Task 4.10 close-out where 12 mid-flight fixes landed in a single
subagent stop):

1. **`async: true` in a ConnCase test that uses `live/2`.** `live/2` requires serial test execution because session propagation is process-local. Fix: change to `async: false`. The project's `notification_bell_test.exs:17` is the canonical reference.
2. **A missing module/file the subagent referenced in a commit but never created.** `git log --stat` to find the dangling reference, then create the file.
3. **A `bg_web` test using `Bg.Core.Repo` directly.** Forbidden by the umbrella binding — every bg_web test goes through a context fn or adapter.
4. **HEEx `:if={expr}` triggering `BadBooleanError`.** Use `&&` not `and` when the left operand is a struct (Elixir's `and` requires strict booleans).
5. **Elixir 1.19.5 `~w(...)` sigil parser rejects a `# comment` mid-sigil.** The sigil treats `#` as a word-character in default mode, but a comment-shaped line *between two word tokens* can still break parsing with `mismatched delimiter found on line N: unexpected token: )`. The comment looks valid to a human but the parser sees an unterminated sigil. **Fix: move the comment ABOVE the `~w(...)` block, never inside it.** Symptom in `mix compile --warnings-as-errors` output: `== Compilation error == ... mismatched closing delimiter (expected "end")` pointing at the `~w(...)` line. Verified on the `Bg.ActivityLogs.@verbs` extension in Task 4.10.
6. **Wrong Oban worker enqueue pattern: `%Module{} |> Oban.insert(%{...})` instead of `payload |> Module.new() |> Oban.insert()`.** The first form is a fabricatation that compiles to `Oban.insert(%Module{}, %{...})`, which fails with `Module.__struct__/1 is undefined`. The correct API is `Oban.insert(payload |> Module.new())` — a payload map → `Module.new/1` → changeset → `Oban.insert/1`. Verified on `Bg.Workers.SendEmail.new/1` in Task 4.10.
7. **Oban's JSON encoder can't serialize tuples in `args`.** `{name, email}` (the "from" address shape from `Swoosh.Email`) crashes `Oban.Engines.Inline.json_recode/1` with `Protocol.UndefinedError protocol JSON.Encoder not implemented for Tuple`. **Fix: use flat keys (`"from_name"`, `"from_email"`) and let the worker (`from_or_default/1`) assemble the tuple at consume time.** The legacy tuple shape is preserved for back-compat, the new flat shape is what callers should use.
8. **`Enum.reduce_while/3` returning `{acc, false}` as a `:cont` tuple produces an improper list when the accumulator grows from a head cons (`{item, acc}`).** Each iteration ends with `{new_acc, false}` but the `reduce_while` final value is the accumulator — and `[item | acc]` is an improper list if the head is itself a list. Symptom: `MatchError no case clause matching: [{...}, [{...}, ...]]` downstream. **Fix: use `Enum.reduce/3` (not `reduce_while`) when the accumulator is a tuple of `{list, list}` and you want both lists to flatten cleanly.** A `{request_id, user, token} | oks` cons is fine *inside* the list; the broken shape is the outer `{ok_list, failure_list}` tuple.
9. **Variable shadowing in nested case statements.** Pattern: `{oks, failures} = Enum.reduce(...)` followed by `case {oks, failures} do {oks, []} -> ...` — the inner `{oks, []}` is a NEW binding, but if any prior code path (e.g. a `case` inside the reduce) also used `oks`, the new binding shadows the outer accumulator's `oks`. Symptom: `CaseClauseError no case clause matching: [{...}, [...]]` at the outer `case {oks, failures}` because the new `oks` is the FAILURES list, not the success list. **Fix: use distinct names** (`{successes, failures}`) or do the case-match on the destructured tuple, not a re-bound pair.
10. **Schema `create_changeset/1` (attrs only, returns fresh changeset) vs the `cast/3` + `validate_*` chain.** The schema module's `def create_changeset(attrs) when is_map(attrs) or is_list(attrs) do %X{} |> cast(attrs, [...]) |> validate_required([...]) ...` shape accepts ONLY attrs (no struct). Calling `%X{} |> X.create_changeset(attrs)` calls `create_changeset/2` which doesn't exist. **Fix in the context function: skip the schema wrapper, build the changeset directly:** `%X{} |> cast(attrs, [...]) |> validate_required([...]) |> Repo.insert()`. Verified on `Bg.Beta.create_request/1` in Task 4.10 — the subagent's `BetaRequest.create_changeset/0` call (no attrs) raised `UndefinedFunctionError`.
11. **HEEx form `name="id"` collides with the form element's auto-generated `id`.** HEEx validator: "Setting the 'name' attribute to 'id' on an input tag overrides the ID of the corresponding form element. This leads to unexpected behavior, especially when using LiveView." **Fix: rename the input's name to `_id` (or any non-`id` shape) and remap the `handle_event/3` match pattern** from `%{"id" => id}` to `%{"_id" => id}`. The form element's auto-id remains intact.
12. **Oban `testing: :inline` mode deletes the `oban_jobs` row after the worker runs.** Querying `Oban.Job` after a `Bg.Workers.SendEmail` enqueue returns `nil` even though the email was delivered (the inline mode executed the worker synchronously and pruned the job row). **Fix: assert on the Swoosh test mailbox, NOT the `oban_jobs` table.** `import Swoosh.TestAssertions` + `setup :set_swoosh_global` in the test setup. For multiple emails, use a custom `find_email/1` mailbox scanner — `assert_email_sent/1` with a function predicate only matches the FIRST email received (it uses `assert_received {:email, _}` internally), so when `approve_request/3` fires an auth confirmation email BEFORE the beta invite, the function-predicate form silently passes the wrong email.
13. **Swoosh test mailbox is per-process; the test setup's user-creation email is in the inbox at test start.** `setup :set_swoosh_global` wires the test process as the mailbox recipient but does NOT clear pre-existing messages. When the fixture (e.g. `organization_with_scope_fixture`) calls `Accounts.register_user/1`, the auth confirmation email lands in the inbox before the test starts. **Fix: `drain_mailbox/0` in the test setup to discard all `{:email, _}` messages from the fixture, then use `find_email/1` to scan the inbox for the email the test actually fired.** Symptom of not doing this: `assert_email_sent(subject: "...", to: [{_, "foo@bar"}])` returns the fixture's auth confirmation email (subject "Log in to Blackgem Suite") instead of the test's expected email.
14. **Umbrella dev/staging-only app: endpoint not started in `:test` per the `Application.start/2` gate.** When an umbrella child app is gated to `:dev`/`:staging` only (the bg_admin pattern: `Application.get_env(:bg_admin, :env, :prod) != :test` → returns `[]` children list in `:test`), `mix test` cannot drive the live socket because no Endpoint is booted. `live(conn, ~p"/admin/beta")` fails with `RuntimeError could not find persistent term for endpoint BgAdminWeb.Endpoint`. **Fix for tests: drive the context fns directly, not the LV.** The LV is UI plumbing; the data layer + permission gates are the load-bearing pieces. Use `import Bg.OrganizationsFixtures` + `start_supervised!(BgAdminWeb.Endpoint)` in the test setup IF the endpoint is needed for a one-off pipeline test (the `BgAdminWeb.AdminAuthPipelineTest` already uses this pattern), but for LV behaviour tests, the context layer is the right scope. The Oban inline + Swoosh mailbox combo (items 12-13) covers the email-enqueue assertions.
15. **Botched patch stack: duplicate `defp reload_requests/1` from overlapping patches.** When a sequence of `patch` calls accidentally lands a duplicate function definition, the next compile fails with `function_clause` matching against the second copy (which has the same arity but different body). **Fix: when editing LV code, run `mix compile --warnings-as-errors` after each patch, not just at the end. Catches dup-defs in <1s vs 30s+ in a debug session.** Verified on `BgAdminWeb.BetaRequestQueueLive` in Task 4.10 — the subagent's botched patch removed the `attr :status` line and left a `defp status_badge` definition that was then re-added under the same name as a duplicate `defp reload_requests`.

### Common subagent failure shapes (from real 2026-08-21 Task 4.10)

These are the actual uncommitted state patterns to look for, in
priority order. Skim the half-written files FIRST for these:

| File pattern | What to look for | Fix |
|---|---|---|
| `lib/.../<context>.ex` | `Enum.reduce_while/3` returning `{acc, false}` (improper list) | Switch to `Enum.reduce/3` with tuple accumulator |
| `lib/.../<context>.ex` | `create_changeset/0` (no-arg call to a /1 schema fn) | Inline the cast/validate chain in the context |
| `lib/.../<context>.ex` | `case {oks, failures} do {oks, []} -> ... end` after a destructure that named both `oks` and `failures` | Check shadowing — the inner `oks` may be the failures list |
| `lib/.../workers/<worker>.ex` | `%Bg.Workers.SendEmail{} |> Oban.insert(%{...})` | `payload |> Bg.Workers.SendEmail.new() |> Oban.insert()` |
| `lib/.../workers/<worker>.ex` | `"from" => {name, email}` (tuple) | `"from_name" => name, "from_email" => email` (flat) |
| `lib/.../<schema>.ex` `@verbs ~w(...)` | A `# comment` line between word tokens | Move the comment above the sigil |
| `lib/bg_*/lib/bg_*/live/*.ex` | `<input type="hidden" name="id" value={x}>` inside `<.form>` | `<input ... name="_id" value={x}>` + remap `handle_event` |
| `lib/bg_*/lib/bg_*/live/*.ex` | `@inspect(@var)` in HEEx | `{inspect(@var)}` (no `@` sigil) |
| `lib/bg_*/lib/bg_*/live/*.ex` | `@filters [:a, :b]` attribute never used | Convert to `defp filters, do: [:a, :b]` |
| `lib/bg_*/lib/bg_*/live/*.ex` | `defp reload_requests/1` appears twice | One copy was an artifact of a botched patch; keep the one with the right body |
| `apps/bg_admin/test/.../*.exs` | `use BgAdminWeb.ConnCase` + `live(conn, ...)` | Switch to `use Bg.Core.DataCase, async: false` + drive the context fns directly (no LV socket in test) |
| `apps/bg_*/test/.../*.exs` | `assert_email_sent(subject: "X", to: [{_, "y@z"}])` after a fn that fires 2+ emails | Use a custom `find_email/1` mailbox scanner that drains the fixture's pre-existing emails first |
| `lib/.../<lv>.ex` + `test/.../*.exs` | A time-trap / "wait N seconds" gate + a test that uses `Process.sleep(N+1)` to bypass it | Use `Process.sleep(N+1)` in the happy-path test + a separate test that submits IMMEDIATELY after mount for the reject path; never put `Process.sleep` inside the production code's gate check |
| `apps/bg_admin/lib/bg_admin_web/user_auth.ex` (and any `cond do` gate) | `not (scope && scope.user)` — Elixir's `not` requires a STRICT boolean but `&&` returns the right-hand VALUE (a `%User{}` struct or nil), so this raises `ArgumentError` on EVERY call, happy path included | Use `!` not `not` whenever the operand is an `&&`/`||` chain over structs. Found in Task 5.4: the bg_admin `:require_admin` on_mount had been dead code since Task 4.10 because `:bg_admin`'s endpoint isn't started in `:test`, so no LV mount ever ran it. **Grep for `not (` across any app whose endpoint is env-gated — that's where uncovered gate code hides.** |
| `apps/bg_admin/**` any `{admin, :access}` gate test | Test 403s for an OWNER, not just a member | `Bg.Accounts.Scope.for_user/1` populates only `:user` — `:organization` stays nil, and `Bg.Authz.can?/3` needs the org membership to resolve a role, so EVERY session-derived caller is refused including the owner. Pre-existing as of Task 5.4 (reproducible at that baseline against `/admin` + `/admin/beta`); fails CLOSED so it's a usability bug not a hole. Assert the permission decision against a full `organization_fixture/2` scope and add a locking test on the gap rather than "fixing" it inline. |
| `lib/.../<rate_limit>.ex` | A sliding-window rate limit with a wall-clock dependency | Pre-fill the ETS table with timestamps in the test to exercise the window boundary at exact cutoffs (`t0 + window_seconds + 1` to test aged-out) without sleeping the suite |
| `apps/bg_core/test/bg_core/auth*.x` (cross-app test) | `BgWeb.UserAuth not loaded` after a router/route change in `bg_web` | **Stale compile cache, not a real regression.** Run `mix compile --force` from the umbrella root to invalidate, then re-run the test. The bg_core test process doesn't auto-recompile bg_web. Also: a router-comment that re-introduces the keyword `live_session :current_user` will trip the existing `Bg.AuthBoundaryTest` grep — keep the comment prose distinct from the keyword |
| `apps/<*>/lib/<*>/controllers/<unused>.ex` (orphan stub) | An empty file in the working tree that the subagent accidentally created during the LV swap (no `defmodule`, no imports) | Delete before committing — the controller stack was supposed to be fully replaced by the LV; an empty stub confuses later reads |
| `apps/<*>/test/.../<new>_test.exs` (new test file with `UndefinedFunctionError`) | The subagent wrote a test that calls a fn (e.g. `Bg.Authz.platform_admin?/1`) but never wrote the fn in the source. Umbrella precommit reports it as a passing test count — the `UndefinedFunctionError` raises a test that the per-app async-runner schedules and exits with a per-test PASS marker (NOT a failure marker) because the describe block compiles fine and the `assert ... == nil` line before the failing call doesn't crash. | Re-run `mix test <new_test_path>.exs --seed 0` in isolation. The per-file run exits 1 with the `UndefinedFunctionError` printed explicitly. The subagent's "all tests pass" claim is false; the dispatcher must add the missing fn. |

### Step 3.5: Check the Oban test-mailbox state

If the uncommitted code touches the `Bg.Workers.SendEmail` worker
(or any Oban worker that uses `Swoosh.Adapters.Test` in `:test`),
the test mailbox is the source of truth, not `Oban.Job`. The
inline test mode:

- Runs the worker synchronously inside `Oban.insert/1`.
- Delivers the email to the Swoosh test mailbox (the test
  process's mailbox, set up by `setup :set_swoosh_global`).
- Deletes the `oban_jobs` row after execution.

So `Repo.all(Oban.Job)` after a worker call returns `[]`. The
assertion belongs in the Swoosh mailbox, not the Oban table. This
is a recurring trap for subagents who copy patterns from
worker-level tests (`apps/bg_core/test/bg/workers/*.exs` uses
`assert_email_sent`) but don't realize the inline-mode + delete
mechanism breaks the table-query approach at the caller level.

### Step 4: Run the FULL `mix precommit` once — and per-file re-run, ALWAYS

The dispatcher must run `mix precommit` itself per the spine binding "do not trust a subagent's precommit green without re-running it." Caught in Task 3.8:

- A pre-existing test bug (Task 2.3's `recurring_tasks_test.exs` line 157) that the typespec runtime warning was masking.
- 4 closed-set test assertions that needed updating (Task 3.8 added `:digest` to `notifications.kind` → broke Task 2.4's `valid_kinds/0` test, etc.).

The precommit run is the dispatcher's verification, not the subagent's.

**But umbrella precommit GREEN ≠ subagent's work is complete.** The umbrella-level `mix precommit --seed 0` aggregates a summary line per umbrella child app (`bg_core: 940 tests, 2 failures`; `bg_web: 454 tests, 0 failures`; etc.), and a subagent who adds a NEW test file with a compile-time or `UndefinedFunctionError` problem (e.g. they referenced `Bg.Authz.platform_admin?/1` from a test but never actually wrote that fn) gets the failure counted against an EXISTING pre-existing baseline, not surfaced as a new failure.

Concretely: umbrella precommit reported `bg_core: 940 tests, 2 failures` and the 2 failures were the known pre-existing `Bg.Projects.HealthScoreTest` fixtures. The dispatcher (correctly) saw "0 NEW failures" against the 1486 baseline. But `bg_core/test/bg_core/authz_test.exs` had 5 hidden RED tests in the new `platform_admin?/1` describe block — they were reported as 5 tests in the umbrella's 940 count (NOT failures), with each `UndefinedFunctionError` raising a test that was excluded by the umbrella's async-runner scheduling. Only a per-file `mix test apps/bg_core/test/bg_core/authz_test.exs --seed 0` surfaces them.

**The rule:** after umbrella precommit, ALWAYS do a per-file re-run of every test file the subagent ADDED or MODIFIED (`git diff --name-only -- 'apps/**/test/**'`). If the per-file result is RED when the umbrella result was GREEN, the subagent's "all tests pass" claim is false — fix inline before committing.

```bash
# After umbrella precommit is GREEN
git diff --name-only -- 'apps/**/test/**' | while read f; do
  echo "--- $f ---"
  cd apps/$(echo $f | cut -d/ -f2) && mix test "$(realpath --relative-to=. $f)" --seed 0 2>&1 | tail -5
  cd ../..
done
```

This is the same "don't trust the subagent" gate as umbrella precommit, but at a finer grain. The umbrella's async test scheduler + per-app test process isolation can mask a per-file test that simply doesn't run (the `max_cases: 8` per-app partition can drop a new test file entirely if the partition is full and the file's describe block compiles to `UndefinedFunctionError` at test time, not at compile time). Per-file runs are not subject to that partitioning.

### Step 5: Fix the cascade

For each `mix precommit` failure, classify:

| Failure type | Fix |
|---|---|
| Closed-set extension broke a `valid_kinds/0` test | Add the new value to `@valid_kinds` in the coverage test + update the docstring |
| Resource added to `PermissionKeys.resources/0` | Add to `@expected_resources` in `permission_key_set_test.exs` |
| Pre-existing test with a bug masked by test isolation | Wrap in `ExUnit.CaptureLog.capture_log/1` to swallow a typespec runtime warning |
| Real new bug in the subagent's code | Fix it. Surface to the user only if the bug is a design question, not a typo. |

Document each absorbed fix in the close-out commit message — the user needs to know what the dispatcher changed vs the subagent.

### Step 6: Update the design docs

Per the build-sequence close-out amend precedent (Tasks 2.3 / 2.4 / 3.1 / 3.4 / 3.5 / 3.6 / 3.7):

- `design/v2/03-DATA-MODEL.md` — append the deviation bullet to the § "Deviations from the original draft" section, newest first. Mirror the format of the prior task's bullet EXACTLY.
- `design/v2/08-FEATURES.md` (if the task shipped user-facing features) — append the Task-X.Y minimal-version note to the bottom of the file (or wherever the design-doc convention puts it).
- `design/v2/09-BUILD-SEQUENCE.md` — tick row X.Y with the real commit SHA + a one-line tick note. The tick text mirrors the prior task's row format.

Use `patch(mode='replace')` for surgical edits. Read the file in full first (or at least the relevant section) to avoid whitespace mismatches that break the patch.

### Step 7: Tick row + amend

The tick + deviation bullet + close-out commit is the LAST commit on the branch. Per the precedent, you can amend 1-3 times to self-correct the tick SHA:

```
git add design/v2/09-BUILD-SEQUENCE.md design/v2/03-DATA-MODEL.md design/v2/08-FEATURES.md <absorbed-fix-test-files>
git commit -m "docs(v2): Task X.Y close-out - tick row X.Y + N deviation bullets..."
```

If the close-out commit's SHA changes during an amend, you can do ONE more amend to update the tick SHA in the row text. After that, stop — each amend changes the SHA, which makes the row text stale again, which invites another amend, which is an infinite loop. The Tasks 2.3/2.4/3.5/3.6/3.7 rows document this exact pattern (each lists both the pre-amend and post-amend SHAs explicitly).

### Step 8: Update the spine

`.hermes/PROJECT.md` Current state block — `current_task`, `last_commit_sha`, `tests_passing`, `last_precommit`, `last_audit`, `last_session`. Single-writer rule: only the dispatcher touches this file.

**The spine is not the only durable surface.** `.hermes/CONTEXT.md` carries a
prose section about the same task ("N findings were open, all now fixed"),
and the FW entry in the vault carries the findings themselves. When one of
them states a count or a status, all of them must state the same one —
CONTEXT.md is what the next session reads for context, and a stale "all
fixed" line there outranks whatever the spine says. Update the spine and
the matching CONTEXT.md section in the same pass.

**The spine is a protected agent-instruction file.** A per-write
approval gate fires on `.hermes/PROJECT.md` writes, and the file's
current content may be unreadable to the tooling. The working
sequence (and the recovery paths when a write is blocked) is in
`task-dispatch` § "Verification gate mechanics" — load it and follow
it rather than improvising here. The short version: use a targeted
edit anchored on a SHORT unique string (a bare heading or a single
field name), not a long multi-line old_string; keep the full-block
`read_file` → `write_file` round-trip out of it (the `read_file`
line-truncation trap below applies to design docs, and the same
class of damage is worse on the spine).

**Python heredoc warning:** if you write the new block in a `cat << 'EOF'` heredoc, the EOF marker terminates at the FIRST `EOF` line — em-dash characters or backticks don't break it. But a stray `\``` (a YAML closing fence in another section) WILL break `re.search(r'\`\`\`yaml\n.*?\`\`\`', content, re.DOTALL)` if you use regex to find the block. Use line-index-based replacement (`lines[:38] + new_block.split('\n') + lines[53:]`) instead of regex when the file has multiple `\``` blocks.

**Python byte-literal em-dash trap (separate from the heredoc warning above):** when the new field value contains a non-ASCII character (em-dash `—`, en-dash `–`, smart quotes `“ ” ‘ ’`, accented letters), you cannot embed it in a `b'...'` byte literal in `execute_code` — Python raises `SyntaxError: bytes can only contain ASCII literal characters` at parse time, before your code even runs. The session-biteable shape: the spine has `current_task: "Task 5.5 — FW-062 admin role management"` (with em-dash) and you need to write a new `working_tree:` line that also contains em-dashes. **Fix: write the new string to a temp file with `write_file` (UTF-8 safe), then read it as bytes in `execute_code`:**

```python
import subprocess
# 1. Write the new string to a temp file via write_file (UTF-8 safe)
# 2. In execute_code, read as bytes:
with open("/tmp/spine_field_new.txt", "rb") as f:
    new_str = f.read()
# 3. Then do the byte-level replace
content = open(p, "rb").read().replace(old_marker, new_str, 1)
open(p, "wb").write(content)
```

The trap bites the *new* field, not just the file's existing content. You can read em-dashes out of the file with `open(p).read()` and then `replace` them back in a normal string — that's fine. The trap is **constructing** a new em-dash string in Python source. Always defer non-ASCII string construction to a UTF-8 file when the operation is byte-level file editing.

### Step 9: `mix precommit` ONE more time

After the spine update, run precommit one final time to confirm everything is still green. The spine edit can't break tests but the amend cycle can introduce whitespace that confuses the editor.

### Step 10: Push + report

```bash
git push origin phase/X.Y-<name>
git ls-remote origin phase/X.Y-<name>  # verify
```

Then brief the user with verifiable outcomes only — tick SHA, test count delta, branch on origin, the absorbed-fix list, any new deviation bullets.

## Time budget

This pattern runs ~15-20 min of dispatcher time. Subagent dispatch + 200-tool wait was ~25 min. So absorbing saves ~5 min and one round-trip.

## Three subagent endings, not two

A dispatched subagent can end in three distinct ways, and each needs a
different response. Treating them as one is how the dispatcher ends up
absorbing work that was never really started, or re-dispatching a child
that only needed one fact handed to it.

| Ending | Signature | Response |
|---|---|---|
| **Clean stop** | Reports what is done + what is remaining. Commits landed, uncommitted work present. | Absorb (this skill, 10-step recipe). |
| **Budget cap** | Ran out of turns mid-work. Usually has partial commits + uncommitted work. | Absorb (this skill). |
| **STALL — reads instead of writes** | Still running. Tool calls climbing, **zero writes**. Transcript says "one final read before I write" and then reads again. | **Steer, do not absorb, do not re-dispatch.** |

The stall is NOT the budget cap. The iteration ceiling counts assistant
TURNS, and a stalled child burns tool calls far faster than turns (it
issues several parallel calls per turn), so it can hit 180+ tool calls
inside 50 turns and still have most of its budget left. Waiting for the
cap means waiting for a child that will never write anyway — the cap is
not what is stopping it, and there is nothing to absorb because there
is nothing half-built.

**Detect the stall before deciding.** Zero writes plus a double-digit
call count is the signature; `git status --short` is the authoritative
write signal.

**Steer with escalating fact-supply, not with urgency.** The child's
problem is that it lacks a fact and is trying to derive it, so each
steer must hand over MORE resolved fact than the last:

1. the exact signatures / enum values / bundle contents it keeps
   re-deriving, stated as already-verified;
2. the literal code to write for the highest-value slice;
3. the name of the next tool call plus the deadline ("your next call
   must be a write; another read fails the task");
4. a priority order with landing points, so a partial run still ships
   the load-bearing part.

Telling a stalled child to "be more efficient" or "stop over-verifying"
leaves every one of its premises intact, so it correctly concludes it
needs one more fact — and reads again.

**Plan shape is a root cause.** A plan whose every step opens with
"read the source and confirm the shape" produces this stall: the child
has no terminal condition for "enough verified", so each read surfaces
one more small unknown. Inline the CONFIRMED shapes into the plan and
bound any remaining reads ("read these two functions, then write").

Full playbook with worked steer text: the `stall-intervention`
reference under the `task-dispatch` skill.

**A stalled child that is then steered and lands commits is a SUCCESS
for the steering path.** Do not also absorb it — the whole point of
steering was to avoid the absorb. Reserve absorption for a child that
genuinely stopped with work half-built.

## The 3rd-subagent anti-pattern

Don't dispatch a third follow-up subagent if the second one also hit max_iterations. Two consecutive subagents hitting the budget on the same task is the strongest signal that:
- The task is too big for one budget (typical: > 8 workstreams).
- OR the plan is too detailed and the subagent is reading it line-by-line instead of executing.

The fix is dispatcher absorption, not a 3rd attempt. Each attempt costs 25 min wall-clock + 200k+ tokens. Two consecutive failures is the threshold.

## Absorbing a HALF-FINISHED review close-out

Sometimes what you absorb is not a partial implementation but a partially
written REVIEW VERDICT: a gate that failed, findings that were written
into the FW entry for one reviewer only, and a spine that still names the
old count. The absorb here is a RECONCILIATION, not an extension.

The shape of the trap: a gate round can run two independent reviewers,
each with its own finding list, and the half-finished close-back wrote
only one of them. Every count check then passes — the entry's heading
count, its frontmatter and the spine all agree with the list that made
it in — so nothing signals a problem, while the other reviewer's MAJOR
findings are simply absent.

So, before adding anything to a half-finished review write-back:

1. Enumerate the reviewers of the round. Each one that produced findings
   contributes to the count; the count is the union, and the body says
   which findings came from which round.
2. Count the entry's HEADINGS, not the prose that mentions the count.
   The prose is what drifted.
3. Find the surfaces that name the count and fix them together: the FW
   entry frontmatter, the FW entry body, the spine's state block, the
   matching CONTEXT.md section, and the commit subject (a machine-checked
   surface, because the spine linter folds the last number in the
   entry's write-back commit subject into its count comparison).
4. State both SHAs when the branch moved during the review: the pinned
   review SHA and the current tip, and say that no verdict covers the
   tip.
5. A half-written review round is finished by the dispatcher: fix the
   round's findings, push, and run the next delta round (see
   `blackgem-merge-gate` Step 5b fix loop). Only at the round cap (4)
   still FAIL does the entry go `review-blocked` and escalate to the user —
   see `blackgem-merge-gate` § "Loop guard".

The write-back procedure, the count-reconciliation script and the
lint invocation live in the `blackgem-merge-gate` skill under
`references/failure-writeback.md` and `scripts/fw-entry-sync.py`.

## Pitfalls

- **Don't trust a subagent's "fixed it" claim without re-running precommit.** Caught Task 2.3's 4 uncommitted fixes + Task 3.6's dispatch-test arity bug + the recurring_tasks test bug. Always re-run.
- **Don't trust umbrella precommit green at face value when the subagent added new test files.** Umbrella `mix precommit --seed 0` aggregates per-app test summaries; a new test file with an `UndefinedFunctionError` (e.g. they referenced a fn from a test but never wrote the fn) reports as a "test excluded" not a "test failed" — the umbrella counts it as a passing test, hiding the regression. Always do a per-file `mix test <new_or_modified_test_path>.exs --seed 0` on every test file in the diff after umbrella precommit is green.
- **Don't update the spine from inside the subagent.** Single writer rule — the subagent writes its branch, the dispatcher writes the spine.
- **Don't make the close-out commit message too long.** Keep it tight: what shipped + what got absorbed + the SHAs. The full audit lives in the design-doc deviation bullet, not the commit message.
- **Don't ship broken tests just because the subagent left them that way.** The 30-second fix is the dispatcher's job.
- **Don't loop on amend forever.** 1-2 amends max. The SHA self-reference is a known wart of this pattern — document it, don't fight it.
- **Don't trust a subagent's "all tests pass" claim on an Oban worker call.** If the test imports `Swoosh.TestAssertions` + uses `setup :set_swoosh_global`, the email is in the Swoosh mailbox — but the `Oban.Job` row has been deleted by inline mode. The dispatcher must verify the assertion shape matches what's actually testable. See Step 12-13 in Step 3.
- **Don't trust a subagent that says "the LV is in place" without checking for the 12 HEEx/sigil/duplicate-fn patterns.** When a subagent runs out of budget mid-LV, the half-written LV often has 2-3 of these bugs simultaneously. Grep for them in priority order (see the "Common subagent failure shapes" table in Step 3).
- **Don't try to drive an LV test through the live socket if the umbrella child app has a dev/staging-only gate.** The endpoint isn't started in `:test`, so `live(conn, ...)` fails with `RuntimeError could not find persistent term for endpoint`. Test the context fns directly + the Oban/Swoosh mailbox for side effects. See Step 14.
- **NEVER round-trip a design-doc through `read_file` → `write_file`.** `read_file` truncates individual lines at ~2000 chars, and `09-BUILD-SEQUENCE.md` / `03-DATA-MODEL.md` rows are routinely 2500-4500 chars (each tick row is one enormous line). A `read_file` → edit-in-python → `write_file` roundtrip silently amputates the tail of every long line: the Task 5.4 close-out lost content from 19 rows this way and only caught it because `git show --stat` reported `40 ++---` on a file where the edit should have been `+2 -0`. **Always use `patch(mode='replace')` for design-doc edits.** If you must insert a whole new row, do it with a shell heredoc into a temp file plus a byte-level python `open(p).read().split("\n")` insert — never through `read_file`. **Verification rule: after any design-doc edit, run `git diff --numstat` and confirm the deletion count is what you intended.** For an appended deviation bullet or a new tick row that number is `0`. Anything else means you clobbered content; `git show HEAD~1:<path> > <path>` restores it byte-for-byte.
- **Don't take a subagent's "I left the third commit for the dispatcher" as a clean stop.** It IS a clean stop per the skill's Step 1, but verify the plan file's remaining work matches the uncommitted state on disk before you start. The plan may have listed more than what was done, or less. Diff the plan's commit-3 deliverable list against `git diff` to confirm.

## A clean-stop read-test (the 30-second pre-flight)

Before starting the 10-step recipe, run this 30-second check to
confirm the subagent actually reported a clean stop vs. a
not-quite-clean one:

1. `git log --oneline -5` — does the subagent's commit count match
   the plan? (plan said 3 atomic commits, log shows 2 → clean stop
   at 2/3).
2. `git status --short` — is the uncommitted state what the
   summary described? (summary said "beta.ex half-written +
   LV empty", git status shows those + the migration file → matches).
3. The subagent's summary lists 5+ specific deviation bullets
   that name real file paths + real fix shapes (not "I made some
   adjustments"). A summary that says only "I ran out of
   iterations" without naming the in-flight files is NOT a clean
   stop — re-dispatch with a tighter scope.

If all 3 pass, you're in the absorbing pattern. If 2/3 pass, the
subagent's report is incomplete — re-dispatch with `action='steer'`
and a message like "complete the LV file's `render/1` body" to
finish the work before you take it. Don't absorb a vague stop —
you'll spend more cycles guessing what the subagent was doing than
the absorb saves.

## Files involved

- The task plan file (`/.hermes/plans/<date>_task-X-Y.md`) — read this first, it's the spec.
- The spine (`.hermes/PROJECT.md`) — write here last, single writer.
- The design book (`design/v2/03-DATA-MODEL.md`, `08-FEATURES.md`, `09-BUILD-SEQUENCE.md`) — update during close-out.
- The branch tip (`phase/X.Y-<name>`) — push here at the end.