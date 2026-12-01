# Wall-clock test fixture drift

How to recognise a test failure that is caused by the calendar moving
rather than by a source regression, and how to fix it at the source.

## Recognising it

*(project-specific example -> project adapter notes)*

The mechanism: a test fixture pins `@now` to a hard-coded `DateTime`
(a close-out date), while the code under test calls `Date.utc_today/0`
for a wall-clock comparison. The two drift apart whenever the wall
clock crosses a date the fixture assumed was "in the future" — an
open-overdue check turns a `due_date` that the fixture considers
future into one the wall clock considers past.

## What to do at dispatch time

**Do NOT block the dispatch.** Do not route it to a cleanup subagent
from the dispatch skill either.

1. Stamp a bullet in the plan file's "Pre-existing failure inventory"
   section naming the failing test (file + line) and the drift.
2. Pass that text into the subagent prompt as explicit out-of-scope.
3. Ship the feature task.

The wall-clock drift must not become a blocker for unrelated work. The
task's own plan-vs-reality check will catch any drift the wall clock
introduces before close-out.

## The two remediations

**Recipe (a) — forward-date the fixture.** Bump `@now` to a date far
enough in the future that `Date.utc_today/0` reads as "past" relative
to the fixture's own `due_date` claims.

- Pro: zero source change.
- Con: the fix rots every N months and has to be re-applied. The
  wall-clock-vs-fixture coupling stays in the test, where the next
  contributor rediscovers it.

**Recipe (b) — inject `now` into the source. Prefer this.** When the
function under test already takes a `%DateTime{} = now` argument (and
advertises purity in its moduledoc), replace the wall-clock read with
that argument.

- Pro: zero fixture drift, ever. The function becomes genuinely pure
  with respect to its `now` argument.
- Con: changes the "today" semantics of a pure-fn signature. Verify
  the existing test contract does not assume wall-clock behaviour
  elsewhere — cheap: grep all callers, confirm they already pass
  `now`, then run the targeted test to confirm the semantic flip
  matches the test's expectations.

Recipe (b) is correct whenever the function's moduledoc says "pure"
AND the callers already supply `now`. Both preconditions are checkable
in a five-minute pre-flight before the fix lands.

## Why the dispatch skill does not pick one

The dispatcher's job is to ship the feature task, not to decide which
remediation a cleanup task should use. Record the finding, keep it out
of scope, and let the cleanup task choose. The relevant follow-up
task should pick recipe (b) when the pure-fn precondition holds and
recipe (a) otherwise.
