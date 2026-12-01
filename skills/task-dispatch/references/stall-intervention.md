# Stall intervention — the subagent that reads instead of writes

Playbook for a dispatched subagent that has stopped producing artifacts.
Applies to `task-dispatch` (dispatch + monitor) and
`$DISPATCH_VERIFY_SKILL` (the project verification ladder).

## The failure shape

The child's own transcript looks healthy: it reports progress, names the
next thing it will check, and shows reasoning about the design. Its tool
calls keep succeeding. Nothing errors.

What it does NOT do is write. `git status` in the repo stays clean, no
commit appears, and the transcript fills with reads — file opens,
`grep`s, `awk` extracts of the same files, exploratory `$RUN_COMMAND` snippets
against scratch code.

The tell in the child's own words is repeated near-identical phrasing:
"let me verify the last remaining unknown", "one final read before I
write", "now I have the full picture". Each such statement is followed
by another read. The child believes each read is its last one.

**Why it happens.** The child was handed a plan that says to verify call
shapes against the source before using them. It complies — repeatedly,
because each read surfaces one more small unknown, and it has no signal
for when "enough verified" is reached. It has no reason to stop reading
and no rule telling it that reading is finished. A child with an
unbounded budget and no terminal condition reads until it is interrupted.

**Why it is not self-correcting.** Nothing in the child's context
changes between read N and read N+1. The plan file still says "read the
source", still does not contain the answers, and the child's success
model is "understand before writing". Steering with "be more efficient"
or "stop over-verifying" leaves every premise intact, so the child
correctly concludes it needs one more fact — and reads again.

## Measuring it

```bash
L=~/.hermes/cache/delegation/live/<delegation_id>/task-0.log
echo "calls: $(grep -c 'tool     | ->' $L)"
echo "turns: $(grep -c 'assistant|' $L)"
echo "writes: $(grep -cE 'write_file\(|\| patch\(' $L)"
cd <repo> && git status --short
```

- `writes == 0` and `calls` in the double digits → stalled.
- `turns` is the budget that actually binds (`delegation.max_iterations`,
  default 200). A child issuing 4-6 parallel calls per turn consumes
  calls far faster than turns, so it can burn 180 calls inside 50 turns
  and still have budget — it will keep stalling indefinitely unless
  steered. Do not wait for the cap.
- `git status --short` is the authoritative write signal. The transcript's
  `write_file` count can lag: a child that writes via `execute_code` +
  `patch` may not match the grep pattern.

## Escalation ladder

Each rung hands over MORE resolved fact than the last. The child's
problem is missing facts, not missing urgency.

### Rung 1 — supply the facts it keeps re-reading

Paste the exact values, verbatim, and say they are verified:

- exact function names + arities + which are `def` vs `defp`
- exact call shapes (`opts` keyword lists, tuple orders, argument order)
- enum values and their storage types (string vs atom)
- closed-set contents (permission bundles, activity-log verbs)
- the one source snippet the implementation must mirror

> Here are the facts you keep re-deriving. They are verified — use them
> directly, do not re-check them: [list].

### Rung 2 — supply the code for the highest-value slice

Give the literal body to write. A child told "your next call must be a
write" but not given what to write will read to find out.

Include the shape decisions you want it to make, so it does not re-open
them:

> Write exactly this, then run the targeted test: [code].
> Note the no-op case: use `fetch_change/2` so an update that leaves the
> field unchanged is not rejected. Do not widen the guard to the
> no-change path.

### Rung 3 — name the next tool call and the deadline

> Your NEXT tool call must be a write. If your next call is another
> read, you will fail this task. The facts above are complete; there is
> nothing left to verify.

### Rung 4 — priority order with landing points

When budget is uncertain, order by value and say what each step's commit
contains, so a partial run still ships the load-bearing part:

1. the security guard + its regression test
2. the audit-trail emission + its test
3. the read-side helper + its tests
4. the UI surfaces

> Land steps 1-2 first and COMMIT them. If you run out of budget, a
> committed guard beats a complete plan. Steps 3-4 are optional.

### Rung 5 — stop the child and take the work over

Steering is not free: each steer costs a turn and makes the child
re-read everything it has already read. When two steers in a row
produce no writes, the child is not slow, it is not going to land this
work, and every further steer burns the session's budget without
producing an artifact.

Stop the child and finish the task yourself. Its partial work is
salvageable: read the diff it left uncommitted, keep the parts that
are sound, complete the rest. A user reads a stalled child as wasted
budget, so the rule is not "always delegate" but "delegate what the
child can actually finish, and take over the rest".

### Retract the read obligation explicitly

If the plan told the child to verify call shapes, say so:

> You no longer need to verify the call shapes — they are supplied
> above. Stop reading source and write.

A child that believes it still owes verification will keep verifying,
no matter how many times it is told to hurry.

## The dispatcher can stall too — and compaction is the amplifier

The failure shape above is the child stalling. The **parent** stalls the
same way, and it is easier to miss because the parent is the session you
are sitting in.

Signature in the parent's own transcript: the same near-identical
sentence over and over ("I have the mechanism nailed down, let me confirm
the last facts before I touch anything"), each time followed by one more
read, and no artifact at the end of hours of tool calls.

**Compaction turns a slow investigation into a permanent loop.** Each
context compaction drops the findings the investigation had accumulated,
so the agent restarts the same discovery phase from zero and re-derives
what it already knew. One compaction = one lost phase. Two compactions on
one unchanged task = the loop is structural, not bad luck, and it will
not self-correct.

**Measure it on the parent:**

```sql
-- state.db: writes vs reads, compactions, and the repeated sentence
SELECT tool_name, count(*) FROM messages
WHERE session_id='<id>' AND role='tool' GROUP BY tool_name;

SELECT count(*) FROM messages
WHERE session_id='<id>' AND role='user' AND content LIKE '%CONTEXT COMPACTION%';

SELECT id, timestamp, substr(content,1,140) FROM messages
WHERE session_id='<id>' AND role='assistant' AND length(content)>50
ORDER BY timestamp;
```

**The tell:** many tool calls, **zero** `write_file`/`patch` calls, and
assistant rows repeating one sentence. Read-heavy with no write is a
stall regardless of how many calls it made.

**Intervention is different from the child's.** You cannot supply facts to
yourself. The lever is the task boundary: state the correction you
already have, then do the write. If the investigation's premise was wrong
(the user named a file that is not the one in play), say so in one line
and move to the artifact.

**Prevention on the dispatcher side:** put the write early. A dispatcher
that has already created the branch, written the plan file, and dispatched
the subagent has deliverables even if its later investigation stalls.

## Meanwhile: verify what is already committed

The child's committed steps can be verified in parallel without touching
its tree.

```bash
git worktree add --detach <scratch-dir> <sha>
ln -sfn <main-repo>/deps <scratch-dir>/deps
```

`$DEPS_DIR/` is gitignored, so a fresh worktree has none and every `mix` call
fails with "the dependency is not available". The symlink is not covered
by the trailing-slash ignore rule (git sees a symlink, not a directory),
so stage explicit paths and never `git add -A` in that worktree.

Then run verify-by-revert inside the worktree: revert the fix, confirm
the targeted test goes RED, restore, confirm GREEN. This is the same
RED→GREEN contract the project verification ladder requires, performed
on the dispatcher's terms rather than racing the child's next commit.

## Traps

- **Do not mistake a slow child for a stalled one.** A child that writes
  files, commits, and reports progress is slow, not stalled. Check
  `git status` and the commit log before intervening.
- **Do not stop a child that is nearly done.** Steering a child that has
  already written the code can make it re-read and re-derive. Confirm
  zero writes before escalating.
- **Do not count the child's self-reported progress.** It reports
  "writing the code now" as a transition between reads.
- **A child that hits the budget cap having written nothing is a
  plan problem, not a cap problem.** If the plan's per-step instructions
  each require a round of verification, the plan's shape produced the
  stall. Cut the verification steps out of the plan and inline the
  facts instead.
- **A child killed by provider credit exhaustion is not a stalled child
  and not a salvage case.** It has no findings and no envelope to
  rebuild. Switch the delegation provider to one with credit and
  re-dispatch; see the provider-failover rule in the merge-gate skill.
