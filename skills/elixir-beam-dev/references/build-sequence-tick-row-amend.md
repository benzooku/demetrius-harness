# Build-sequence tick-row self-reference amend chain

When a per-task deliverable lives in the same repo as the build-sequence
table that ticks it (`design/v2/09-BUILD-SEQUENCE.md` in blackgem_v2),
the tick row's "Implemented as `<sha>`" note has a chicken-and-egg
problem:

- The tick row goes into the SAME commit as the deliverable.
- The commit SHA isn't known until after the commit lands.
- Putting a placeholder in the row leaves the row authoritative-looking
  and wrong (downstream readers will treat `0000000` as real).

Captured 2026-08-15 from blackgem_v2 Task 3.9 (`EXTENSIONS.md`
close-out), mirroring Task 3.8's `c9db75f → 4e0c7b0` close-out amend.

## The pattern (two-amend chain, three commits)

1. **Pre-amend commit (the work commit).** Commit the deliverable +
   the tick row together. Put a placeholder SHA in the row text
   (e.g. `0000000`). Note in the row that it's a placeholder, e.g.:

   > `0000000` is a placeholder SHA — the real SHA will land in the
   > follow-up amend per the Task 3.8 `c9db75f → 4e0c7b0`
   > close-out amend precedent.

   The SHA of THIS commit is `<sha-pre-amend>` (in Task 3.9:
   `73256b9`).

2. **First amend (replaces the placeholder).** Replace `0000000` with
   `<sha-pre-amend>` from step 1. `git add` + `git commit --amend
   --no-edit`. The SHA of THIS commit is `<sha-amend-1>` (in Task 3.9:
   `2cd62a7`).

3. **Close-out amend (records the chain in the row).** Add a clause
   to the row text recording BOTH `<sha-pre-amend>` and
   `<sha-amend-1>` so downstream readers can resolve the
   self-reference forward:

   > `` `<sha-pre-amend>` was the pre-amend SHA (placeholder
   > `0000000` → real `<sha-pre-amend>`); `<sha-amend-1>` is the
   > post-amend SHA. ``

   Commit this either as a `--amend --no-edit` of step 2 (if you want
   the close-out row text to land in the same SHA as the placeholder
   replacement) OR as a fresh commit (Task 3.8 used a fresh
   commit, Task 3.9 used an amend — both work; pick what matches the
   project's existing precedent).

4. **Optional: 3+ commit chains.** If step 3 was a fresh commit
   rather than an amend, you've now got a `<sha-amend-1>` commit AND
   a `<sha-closeout>` commit. Update the row text once more to
   record all three. Do NOT infinite-regress — stop once the row's
   documented SHA matches the current HEAD.

## Don't

- **Don't leave a placeholder in a merged row.** Even with the
  footnote, a placeholder that lives past the close-out amend is a
  bug — readers will cite `0000000` as the SHA. The amend chain is
  cheap; just do it.
- **Don't pre-populate the spine's `last_commit_sha` field** with
  the pre-amend SHA if you know another amend is coming. Write the
  spine ONCE at the end, pointing at the FINAL HEAD. The
  blackgem_v2 dispatcher reads `git rev-parse HEAD` after the work
  is fully done.
- **Don't infinite-regress on the SHA chain.** Two amends is the
  standard (placeholder → pre-amend → close-out). Three if you
  really need them. Beyond that, the row text becomes unreadable
  and the chain should be re-thought (maybe split the task into
  two deliverables, each with its own row).

## Why this lives in the row text, not just in the commit message

Git commit messages are mutable (amend rewrites them, force-push
loses them in some workflows, GitHub UI hides them past a certain
length). The build-sequence row is durable prose that future
readers cite. The chain has to be readable from the row alone —
don't rely on `git log -p` to reconstruct it.