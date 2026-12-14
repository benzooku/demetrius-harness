# The supervisor queue pattern

For an unattended stretch where a cron tick keeps work moving while the
human is away. The cron prompt carries the rules; a file carries the
state.

## Why a file and not a longer prompt

A prompt that contains the whole plan drifts out of date on the first
tick that learns something. A file can be edited by the tick itself,
committed, and read by the next tick. It also gives the human a single
artifact to read in the morning instead of a stack of inbox messages.

## The file's shape

A markdown file in a git repo the tick can commit to:

1. **Hard rules.** The non-negotiables, written as prohibitions, not
   preferences. Anything the tick must never do (merge without a
   verdict, touch a graded system, spend money, push to a protected
   branch, run a build while another agent holds the repo). A tick with
   a long queue and a short budget will cut corners on anything phrased
   as a preference.
2. **Supervision recipe.** The exact commands for judging whether work
   is alive, with thresholds. See the liveness pitfall in SKILL.md.
3. **The queue.** Numbered items, each with the evidence already
   gathered, the next bounded action, and a note on what makes it
   illegal to start. Mark blocked items with what unblocks them and who
   can unblock them.
4. **Log.** One line per action, fixed format, factual. No narration of
   intent.

## What a tick does

Read the file. Judge liveness. Pick the next legal bounded item. Do it.
Append one log line. Commit the file. Return a short status as the final
message, since that is what gets delivered.

## Rules that make it work

- **One bounded step per tick.** The tick dies on inactivity, and a
  half-finished multi-step task leaves a mess the next tick must
  reconstruct.
- **Work too big for a tick gets recorded, not attempted.** Name it
  `needs-long-session` with what it needs. That is a reported outcome,
  not a failure.
- **A blocked item gets a written question, then the tick moves on.**
  The human is asleep; stalling on a decision wastes the whole night.
- **Write findings before investigating more.** A cap hit mid-write
  loses the finding.
- **The tick may not start work the queue forbids.** A backlog gate or
  a review-blocked entry is a real constraint, not a suggestion, and a
  tick with spare budget is exactly when an agent talks itself past one.
- **Verify before recording a number.** A tick's measurement goes into a
  file a later session treats as fact.

## Ending the run

Schedule the last tick before the human wakes and let the job expire or
pause itself. Say in the prompt what the tick should do on its final
run, so the morning status line is written deliberately rather than
being whichever tick happened to run last.
