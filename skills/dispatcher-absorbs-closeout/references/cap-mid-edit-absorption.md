# Absorbing a turn-cap stop that landed mid-edit

Signature: the child's summary says it hit the tool-call cap partway through a finding, lists commits landed, and names uncommitted files. It usually says the tree does not compile, and it leaves the last finding half-applied — a patch that rewrote a call site and never bound the variable it now references, or changed an argument list without changing the helper's arity.

## First moves, in order

1. `git status -s && git log --oneline <base>..HEAD` — confirm which commits landed, and that author is `Your Name <you@example.com>` with the credit line. `git diff` the uncommitted files before running anything: the half-applied patch is readable in the diff.
2. Fix the compile error FIRST. Do not run the full gate to discover it — `mix compile` (or a targeted `mix test <file>`) tells you in seconds. Read the mount/function you are completing, make the local variable actually bound, and align any changed arity at every call site (`grep -n 'helper(' apps/`).
3. Run only the targeted test files for the touched area, then commit the remaining finding as its own atomic commit with the same message convention and credit line.
4. Run the FULL gate once (`MIX_TEST_PARTITION=<own> mix precommit --seed 0`), record the per-app counts and exit code, then push the branch and verify `git rev-parse HEAD origin/<branch>` match.
5. Commit the plan file you wrote if it was left untracked (it sits in `.hermes/plans/`).

## Sizing the next dispatch

- Cap a leaf dispatch at ~4 independent findings (each = code change + regression test + atomic commit). Above that, split it or expect to absorb the tail.
- A child that stops mid-edit without committing its last finding still counts as a partial absorb, not a failure: 6 of 7 findings landed clean is the signal the model is fine and the bundle was too big.
- When you absorb, you own the verification: targeted file tests first, full gate after, then push.

## Two more traps the absorb hits

- **`mix precommit` runs `mix format`, so absorbing a close-out that touches
test files or design docs often leaves the tree dirty after a green gate.**
`git checkout -- <paths>` reverts that churn; after the close-out commit, run
`mix format --check-formatted` (exit 0) as the format gate, not the bare
precommit. A pushed branch whose tip is not format-clean fails CI's
clean-tree step even though local precommit says green.
- **An absorbed docs edit that shifts lines breaks citations. `03-DATA-MODEL.md`
puts newest deviation bullets at the TOP of the section and `09-BUILD-SEQUENCE.md`
rows are single enormous lines; inserting a bullet moves every line below and
makes `wiki-stale`'s `file.md#L<n>` and `file.md:<n>` citations stale. Edit
with a targeted patch anchored on a short string, verify with
`git diff --numstat` that the deletion count is what you intended, then re-run
`wiki-stale` and re-point whatever moved before declaring the close-out done.
