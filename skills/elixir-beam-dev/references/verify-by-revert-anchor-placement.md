# Verify-by-revert anchors: the anchor target must EXIST before the test can lock it

The TDD-with-verify-by-reverting protocol asks: "if I revert the
fix, does the test go RED?" The protocol assumes the anchor
target is already in the code being tested. **When the plan
describes an anchor that doesn't yet exist, the test goes GREEN
for the wrong reason — the regressed code path never runs
because the production code never called it in the first place.**

This is a recurring shape in `bg_core`/`bg_api`/`bg_web` work
because the spec docs (`design/v2/`) describe the cross-cutting
guards in terms of function calls to be added "eventually" by some
follow-up task, and the per-task plan inherits the description
without re-checking the actual code.

## Symptom

The test asserts the wire-format reject (e.g. `{:error,
:insufficient_scope, _}` for a guest caller). The factory builds
a guest scope correctly. The adapter forwards to the context. The
context runs without raising. The test goes GREEN with the right
shape, but ALSO goes GREEN when the entire call is removed from
the function — because the call was never there to begin with.

The "verify-by-revert" exercise then deletes the anchor from the
source, the test STILL goes GREEN, the red/green cycle has no
signal, and the close-out commit ships with a regression test that
doesn't actually pin anything.

## Reproducible shape (blackgem_v2 Task 3.3, 2026-08-13)

The plan said:

> **Anchor 1:** Remove `Bg.Authz.assert_can!(scope, :api_token,
> :write)` from `Bg.Api.Auth.create_token/4` → adapter test with
> guest scope goes RED.

The actual `create_token/4` did NOT have that call. The
`Authz.assert_can!` gate was an intended Task 3.3 deliverable
that the plan description assumed was already present. The plan
description was written from memory of the `04-API-SURFACE.md`
spec ("the create endpoint should enforce `:write` on
`:api_token`") rather than from the current code.

The test I wrote first time went GREEN without the gate. The
verify-by-revert (delete the gate) was a no-op — there was no
gate to delete. The red/green cycle burned a compile + test run
to confirm nothing.

## Recipe: always read the anchor target's source before quoting it

Before writing a verify-by-revert test, ALWAYS run:

```bash
grep -nE "assert_can!|Bbg.Authz\.|forbidden_rescue" \
  apps/<app>/lib/<context>.ex
```

If the planned anchor target is missing, the test plan has a
two-step shape:

1. **Add the gate** (this is the actual close-out work — the spec
   required it; the previous task didn't ship it).
2. **Write the test that asserts the gate fires** for the
   unauthorized caller.

The atomic commit shape then becomes:

```
1. The gate (the new defensive code)
2. The test that locks the gate
```

NOT:

```
1. The test (that asserts a gate that doesn't exist)
```

The second shape is the "verify-by-revert trap" — the test goes
GREEN-by-omission, the spec violation is missing, and the close-out
silently ships without the guard.

## Diagnose recipe when the test goes GREEN but the spec is still violated

1. **Read the production code**, not the spec. The spec described
   intent; the code describes reality. If the gate isn't there
   yet, the test is asserting a thing that doesn't exist.
2. **Strip the production code to the bare function that the test
   calls.** If the test asserts "guest goes RED" and the function
   body is `{token, plaintext} = MyMod.create(scope, ...)` with no
   pre-call, then any caller can pass a guest and the test is
   asserting a non-existent guard.
3. **Confirm the gate location**. Common locations:
   - Top of the function (preferred for `Bg.Authz.assert_can!`)
   - Inside a `try/rescue Bg.Authz.Forbidden` block in the caller
   - In the controller, NOT the context (this is the OLD contract
     from Task 3.2 — `Bg.ApiWeb.Controllers.Api.V1.Auth.TokenController.delete/2`
     enforces `delete:api_token` in `authorize_delete/1`, NOT in
     `Bg.Api.Auth.revoke_token/2`)

When the spec says "the gate should be in `create_token/4`" but
the existing gate is in the controller, the implied Task X.Y
delivery is to MOVE the gate into the context — so the adapter
path (which bypasses the controller) also enforces it.

## Related: `add_member_fixture` returns `{:ok, scope}`, not `scope`

This bit me on the same Task 3.3 work. The fixture signature is:

```elixir
def add_member_fixture(scope, org, user, kind \\ :member) do
  {:ok, _member} = Organizations.add_member(scope, org, user, kind)
  Organizations.scope_for(user, org.id)
end
```

`scope_for/2` returns `{:ok, scope} | {:error, :not_a_member}`. The
fixture discards the `{:ok, _}` and returns the WHOLE thing —
which is `{:ok, scope}` not `scope`.

The trap: `guest_scope = add_member_fixture(owner_scope, org,
guest, :guest)` silently assigns `:ok` to `guest_scope`. Then
`TokensAdapter.create(guest_scope, %{...})` calls
`Bg.Api.Auth.create_token(scope=user_id, ...)` — wait, the first
arg is `:ok` (an atom), not a `%Scope{}`. The pattern `%Scope{}`
fails to match, the function returns the catch-all `{:error,
:validation_failed, "name and scopes are required"}`.

The bug looks like a code-path bug in the adapter. It took 30
minutes of `IO.inspect` + `Bg.Authz.can?` + `IO.inspect(scope.__struct__)`
to find the root cause: `guest_scope.__struct__` returned
`#Ecto.Association.NotLoaded` because `guest_scope` was the
tuple `{:ok, scope}` and tuple-element accessors return
`NotLoaded` for non-map positional lookups.

**Fix the test:**

```elixir
{:ok, guest_scope} = add_member_fixture(owner_scope, org, guest, :guest)
```

OR add a one-line dispatch to the fixture that unwraps the
tuple. The fixture would be more ergonomic with `def
add_member_fixture(...) do {:ok, scope} = ...; scope end`, but
that drops the `:not_a_member` surface (which is a real failure
mode if the user is removed from the org during the test). The
explicit `{:ok, scope} =` at the call site is the documented
recipe.

The same trap applies to `Bg.Authz.scope_for/2` and
`Bg.Organizations.scope_for/2` — both return `{:ok, scope} |
{:error, :not_a_member}`. Grep for `scope_for(user` in your
test code; if the result is bound to a single var, the tuple is
sitting there.

## Recipe: the verify-by-revert 4-check audit

When the dispatcher's verifier kicks in, run this before
declaring DONE:

1. **Read the planned anchor target source.** `grep -n "expected_call"
   apps/<app>/lib/<context>.ex` — confirm the call exists.
2. **Read the test that should lock it.** Confirm the test
   asserts the rejection path that the gate produces.
3. **Revert the gate.** Run the test. Must go RED with the
   expected error message.
4. **Restore the gate.** Run the test. Must go GREEN.

Step 1 is the missing piece. I've watched TWO close-out commits
ship without it (Task 2.7 and Task 3.3); the discipline is to
ALWAYS start the verify-by-revert work by reading the source,
not the plan.
