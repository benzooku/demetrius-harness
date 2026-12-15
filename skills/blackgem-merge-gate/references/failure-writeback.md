# Writing review findings back into the FW entry

The FW entry is the durable record. A finding that lives only in chat is
a finding the next session never sees.

## Which file

| Situation | File |
| --- | --- |
| The task implements an FW entry | That entry, in its open category folder (`~/vault/blackgem/future-work/<category>/<file>.md`) |
| The task has no FW entry (pure build-sequence task) | A NEW entry in `~/vault/blackgem/future-work/bugs/`, next free FW ID |
| The task implements an FW entry that was already retired | Re-open it: `git mv` back from `closed/` into its category folder, drop the `FW-NNN-` filename prefix, flip the status, add the findings. Follow the re-open protocol in `~/vault/blackgem/future-work/closed/README.md` |

Never leave a review-blocked entry in `closed/`. `closed/` means DONE.

## The corpus lives in the vault, in its own git repository

The future-work corpus is at `~/vault/blackgem/future-work/` and is
tracked by `~/vault/blackgem/.git`, NOT by the application repository.
Two consequences for every write-back:

- The `git add` / `git commit` of the entry happens in the VAULT
  repository (`git -C ~/vault/blackgem ...`), not in `blackgem_v2`.
- The entry's own git history is the vault's. `spine-lint` resolves each
  entry's git root independently, so it finds the right commit subject
  for the count check.

The application repository keeps the design book and the spine; the
planning corpus is not in it. A write-back therefore touches TWO
repositories: the vault (the entry) and `blackgem_v2` (the spine). Commit
them separately.

### The two copies of one entry are the same document

While the corpus migration is in flight an entry exists twice: the
canonical file in the vault, and a historical copy in the application
repository under the design book. The vault copy is the same text with
repo-relative paths spelled with the repo root prefixed
(`~/repos/blackgem_v2/apps/...` where the app-repo copy says
`apps/...`).

So edit ONE copy and derive the other mechanically, then assert the two
agree. `scripts/fw-entry-sync.py` does both, and checks the finding count
at the same time. Editing both by hand is how they drift, and a drifted
copy is what `spine-lint` compares the spine against when the branch it
runs on has no `fw_dir` set.

## Next free FW ID

```bash
grep -rhoE '^id: FW-[0-9]+' ~/vault/blackgem/future-work/ \
  | grep -oE '[0-9]+' | sort -n | tail -1
```

Add one. Never reuse an ID — the ID is the join key across the design
book, the triage output, and the git history.

## Frontmatter

Keep the original fields. Change `status`, raise `severity` to the worst
finding's severity, and add the review provenance:

```yaml
---
id: FW-065
status: review-blocked
captured: 2026-10-12
last-seen: 2026-10-26
source: "the user smoke browse 2026-10-12 (webapp walkthrough)"
severity: major
review-blocked-on: 2026-10-26
review-branch: phase/6.5-fw-065-conversation-markdown-only
review-sha: a100bfd
review-reviewers: 2
related:
  - FW-064
---
```

`severity` uses the bugs/ scale: `blocker`, `major`, `minor`,
`cosmetic`, `nit`. Raise it to the worst finding's severity so the triage
ranking reflects reality — the entry is now known-broken, not a vague
idea.

### The branch moved during the review: record BOTH SHAs

`review-sha` is the SHA the verdict was pinned to. If the branch moved
while the review ran, the tip carries commits that NO verdict covers, and
the next session must not read the tip as reviewed.

So the entry records two things: `review-sha:` stays the pinned SHA, and
the body plus the spine name the current tip and say plainly that it is
unreviewed. "Findings are against `<pinned-sha>`; the branch tip is
`<tip-sha>`, four commits later, and no verdict covers it" is the useful
sentence. Recording only the pinned SHA makes a moved branch look
reviewed. Recording only the tip silently re-pins the verdict to code
nobody looked at.

## Body — the findings section

Append this to the entry's body, after the existing sections. Do not
delete the original description: the "why we wanted this" record stays.

```markdown
## Review findings (2026-10-26)

Independent review of `phase/6.5-fw-065-conversation-markdown-only` at
`a100bfd` (2 reviewers: primary + adversarial). **Merge into `development`
was blocked.** The branch is parked on origin, unmerged — it holds the
partial implementation; cherry-pick the good commits rather than
re-implementing.

### 1. MAJOR — `apps/bg_web/lib/bg_web/live/task_live/board.ex:189` — card body renders the task title without its status

**What:** `card_body/1` returns only `task.title`. The board column a
task lives in is its status, so a card that does not show its status
cannot be distinguished from a card in another column when the board is
read out of context.

**Why it matters:** the board's whole affordance is status-by-column.
A user scanning the "done" column cannot tell a done task from a task
that merely looks done.

**Suggested fix:** include the status label in the card body, or add a
`status` attribute to the `bg_kanban` component and render it in the
card. The second is the better shape — the component already knows the
column key.

### 2. MINOR — `apps/bg_core/lib/bg_core/tasks.ex:412` — `move_task/3` does not emit a distinct telemetry event

**What:** `move_task/3` emits `[:bg, :tasks, :update]`, the same event
as a title edit.

**Why it matters:** board moves cannot be counted separately from
ordinary edits in telemetry.

**Suggested fix:** add `[:bg, :tasks, :move]` and update the telemetry
event catalog. Not merge-blocking on its own.

### Checklist from the spec that was not met

- The spec's exit criterion "the card shows the task's priority" is not
  implemented anywhere in the diff.
- The verify-by-revert anchor for the guest read-only case could not be
  reproduced: reverting the `can_move` guard leaves the test green.
```

**The heading format is load-bearing: the severity token is BARE and
UPPERCASE.** `spine-lint` counts headings with `^###\s+(\d+)\.` and
reads severities with `N (blockers?|majors?|minors?|criticals?|nits?)`,
so a heading written as `### 1. [major] ...` drops out of the count, and a
NIT finding's heading counts toward the total like any other. The
counting script below must match `BLOCKER|MAJOR|MINOR|NIT`. Write
`### 1. MAJOR — <file:line> — <title>` and number the headings
sequentially from 1.

## When the reviewer produced findings but no verdict

A reviewer can die (provider 429, budget cut, crash) after doing the
work but before emitting the verdict. That is a FAIL for the merge and
a SUCCESS for the findings — the two are separate decisions.

**Never synthesize the verdict.** The reviewer never reached a
conclusion, so there is no pass/fail to reconstruct. Inventing one
fabricates a review outcome. File the findings, park the branch, and
let the next gate run produce the verdict.

**Exception that is NOT an exception: the findings themselves imply the
verdict.** If the reviewer's surviving work contains a blocker or
major finding, the verdict is `fail` by the rule "any blocker or major
forces fail" — you are not inventing that, you are applying the
reviewer's own findings to the rule. Record it as a derived verdict
and say so in the entry, so the reader knows it was reconstructed from
the findings rather than emitted by the reviewer.

Note what the Task 6.2 salvage did, because it is the shape to avoid:
it wrote `"verdict": "fail"` into the salvage file while the
provenance block also recorded `schema_valid: false` and a 429 kill.
The FW entry then said "the gate produced NO verdict" while the spine
said `review_status: fail`. Both statements were true of different
things and together they read as a contradiction. Pick one and state
it plainly:
- "the gate produced no verdict; the findings imply fail, so the branch
  is parked" — this is the honest phrasing. Use it.

**Extracting the findings from the transcript.** The live transcript
keeps every assistant message and every tool result:

```bash
L=~/.hermes/cache/delegation/live/<delegation_id>/task-0.log   # task-1.log for the second reviewer

# 1. The reviewer's own reasoning lines carry the conclusions.
grep -E '^[0-9]{2}:[0-9]{2}:[0-9]{2} (think|assistant) ' "$L" | cut -c1-400

# 2. Probe evidence: reviewers that write throwaway probe tests log
#    their observations as "PROBE <X> <label> = <value>" in tool results.
grep -oE 'PROBE [A-Z][^"]*?(=|status=)[^"]{0,160}' "$L" | sort -u

# 3. Gate numbers the reviewer actually got.
grep -E 'tests, [0-9]+ failure' "$L" | tail -10
```

**The transcript truncates long lines** — the log writer elides the tail
with a `…(+N chars)` marker, so a reviewer's own final summary may be
partly lost even when the reasoning lines survive. Extract the
individual probe result lines rather than hoping for the summary; they
are the primary evidence anyway.

**Write each finding with its evidence.** A finding carries the probe
line that proves it (`PROBE C WRITE PERSISTED DESPITE RAISE = true`),
because the next session has to re-verify rather than trust the prose.
Severity comes from the reviewer's own classification.

**A finding that needs re-verification is still a finding.** When two
probes disagree about the same behaviour, file it as a finding with the
disagreement stated and mark it "re-verify before fixing" — a
speculative finding is still a lead; silence is not.

### When the verdict FILE is gone: recover the verdict, do not re-review

The scratch directory is pruned on idle, so a verdict file a reviewer
wrote can be gone by the time the write-back happens. The review is
still recoverable, because the reviewer's own final message is stored in
`~/.hermes/state.db` and the delegation transcripts keep every assistant
message.

```python
import sqlite3
db = sqlite3.connect("~/.hermes/state.db")
tables = [r[0] for r in db.execute("select name from sqlite_master where type='table'")]
print("tables:", tables)
for t in tables:
    print(t, [r[1] for r in db.execute(f"pragma table_info({t})")])
```

Read the schema, then pull the reviewer session's last assistant message
whose content parses as JSON with a `verdict` key. The delegation
transcripts are the fallback:
`~/.hermes/cache/delegation/live/<delegation_id>/task-N.log`.

Re-reviewing because the FILE vanished spends the whole round again and
produces a second, different set of findings that nobody reconciles with
the first. Recover the verdict, then write it back.

## Checklist

1. `status:` is `review-blocked`.
2. `severity:` raised to the worst finding's severity.
3. `review-blocked-on`, `review-branch`, `review-sha` present.
4. Every finding has a severity, a file reference, what/why/fix.
5. Non-blocking findings are included but marked as such.
6. Unmet spec criteria are listed explicitly — a missing exit criterion
   is a finding in its own right.
7. The parked branch and its SHA are named in the body, so the next
   session can resume rather than restart.
8. The entry is in an OPEN category folder, not `closed/`.
9. The parent index row in `~/vault/blackgem/future-work/README.md` shows
   `review-blocked` in its Status column.
10. The spine's `next_task` names this FW entry as the fix target.
11. The writeback was applied to `development`'s copy of each file, not
    copied across from the parked branch — `development` may have moved
    past the branch's base while the review ran.
12. Any retirement chore prepared before the gate ruled was DROPPED,
    not stashed — a stashed retirement is one `git stash pop` away from
    closing a bug that is still open.
13. Every reviewer of the round is accounted for, and findings from more
    than one reviewer are attributed in the body.
14. The finding headings use the bare uppercase severity token the count
    script matches.
15. If the branch moved during the review, the entry names both the pinned
    SHA and the current tip, and says that no verdict covers the tip.

## The count must be the same everywhere

Walk the reviewer's finding list item by item and write down the number
you actually wrote. Then make the spine and the commit subject say the
SAME number.

This is not pedantry. On the Task 6.2 close-out (2026-10-26) the FW-068
entry was written with **9** findings while the spine and the commit
subject both said **7**. Two numbers for one review means the next
session cannot tell whether two findings were dropped or two were
invented — and it will not go looking.

The same close-out lost two probe-verified MAJOR findings entirely:
the activity-log emit that raises `Forbidden` *after* the row is
already committed, and `create_task/2` writing no activity-log row at
all. Both had PROBE evidence. Both are real defects. Neither reached
the entry.

**Rule: the reviewer's finding list is the source of truth for the
count. If you cannot account for every item in it, say so explicitly
in the entry rather than silently writing a smaller list.**

### A round with several reviewers: the count is the UNION

One gate round can run two independent reviewers, each with its own
finding list. The entry must carry BOTH lists and the count is their
union, not one reviewer's number.

The failure is quiet because each reviewer's list looks complete on its
own: the write-back takes the list it finds first, and the other
reviewer's findings never reach the entry. Nothing flags it. The entry's
heading count, its frontmatter and the spine all agree with the list
that made it in, so every count check passes while MAJOR findings are
missing.

So enumerate the reviewers of the round before you write, and check each
one in:

- one reviewer, one verdict artifact: one list
- two reviewers: the union, and the entry says it is the union
- a reviewer that died with no verdict: its findings still count if it
  produced any; if it produced none it contributes nothing, and the entry
  says so

When findings come from more than one reviewer, attribute them in the
body: "5 findings from the primary reviewer, 4 from the adversarial
reviewer" tells the next session which are unaddressed. "9 findings"
does not.

**The union dedupes; it does not sum.** When both reviewers report the
same defect (same file, same mechanism, different wording), it is ONE
heading with both attributed, e.g. `(raised by both reviewers)`. A
primary list of 3 and an adversarial list of 5 with 2 overlapping is 6
headings, not 8, and the frontmatter `review-findings:` / spine /
commit-subject count is the HEADING count. State the arithmetic in the
section intro ("6 distinct findings — union of both lists; N primary,
M adversarial, K both") so a later reader can reconcile it against the
two original verdicts without re-reading them.

### Count the entry's headings — never trust prose about the count

Prose drifts. The entry's own body is the only thing a later session
actually reads, and the numbers in prose (the spine's `current_task`,
the spine's `last_review`, the commit subject, the chat reply) drift
away from it without anybody noticing.

**Mechanically count the entry's findings before you publish any
number about them:**

```bash
python3 - <<'PY'
import re
p = "~/vault/blackgem/future-work/behaviour/07-task-assignee-ui.md"
t = open(p).read()
sec = t[t.find("## Review findings"):]
heads = re.findall(r'^### (\d+)\. (BLOCKER|MAJOR|MINOR|NIT) — (.+)$', sec, re.M)
from collections import Counter
c = Counter(h[1] for h in heads)
print(f"total={len(heads)}  {dict(c)}")
for n, sev, title in heads:
    print(f"  {n:>2}. {sev:<7} {title[:70]}")
PY
```

Then check **every** surface against that output:

- the entry's headings (authoritative)
- the entry's frontmatter `review-findings:` — it must equal the heading count
- the spine's `current_task` — the **severity breakdown** in prose, not
  just the total
- the spine's `last_review` — same breakdown again
- the spine's `next_task` — the number of findings to fix
- the commit subject

**And the corpus files around the entry.** The checklist above lists the
surfaces the lint compares, but the vault carries the same count in
places the lint never reads, and those are what a human reads first:

- the corpus `README.md`'s index row for the entry (its Status column
  and any count in the title);
- the vault's own `Roadmap today.md` and `MIGRATION-STATE.md`, which
  summarise the rounds in prose;
- **sibling entries that quote this review's count.** On FW-068 the
  systemic-cause entry FW-070 said "four false claims" while its own
  evidence table listed five, and the primary reviewer's round added
  three more of the same class.

A neighbouring file that states a number about the same review is part
of the write-back. If it is wrong, the next session reads the wrong
number before it ever opens the entry — and `spine-lint` will not
catch it, because the lint only compares the surfaces it knows about.

**Round counts name the round, not the write-back.** A roadmap line
like "Round 1: 4 findings" is about what the FIRST review found (12 on
FW-068, 10 of them closed by the fix round), not about how many the
first write-back carried. Both numbers are real; a roadmap that mixes
them up is wrong in a way nobody notices, because the write-back count
is the one already in the reader's head.

**The commit subject is a machine-checked surface, not just a habit.**
`spine-lint` reads `git log -1 --format=%s` on the entry path inside the
entry's own git root (the vault) and folds the last number in that
subject into the count comparison. A subject without the number, or with
the wrong one, fails the lint for the next session. Put the count in the
subject: `docs(future-work): FW-068 review-blocked — 9 findings`.

The **breakdown** drifts independently of the total, so "12 findings" can
be right while "5 major and 1 minor" in the same sentence is wrong. Count
per severity as well as per total.

**Reconcile the COUNTS of an existing write-back. Do not re-verify its
claims.** A write-back produced by an earlier session can undercount the
reviewer's actual list (findings dropped when the prose was written) AND
disagree with the spine (a separate drift). When you touch a
`review-blocked` entry for any reason, run the count above and reconcile
all of the surfaces before building on it — a next session that reads an
entry listing 9 when the review found 12 will fix 9 of 12 defects and
believe it finished.

Note what this is and is not. It is a COUNT check: compare the entry's
heading count and severity breakdown against the number in the frontmatter,
the spine and the commit subject. It is NOT a re-verification of the
findings themselves — do not re-run the probes, re-read the code, or
re-open the branch to decide whether a filed finding is still true. If
this session is the one that just received the verdict, write the
findings down VERBATIM (Step 5b rule 5) and let the count check catch
the only thing that actually drifts.

## Severity is the reviewer's call

Keep the severity the reviewer assigned. The dispatcher may argue with
it, but if you change it, the entry has to say why and by how much —
the severity drives the triage ranking, and a silently-downgraded
blocker disappears from the top of the queue.

The one thing the dispatcher does decide: **any finding with severity
`blocker` or `major` forces `fail`**, even if the reviewer wrote
`"verdict": "pass"`. The dispatcher is the tiebreaker, not the
reviewer's self-assessment.

## Spine after a FAIL

```yaml
review_status: fail
last_review: "2026-10-26 — FW-065 — FAIL (2 reviewers, 1 major + 1 minor finding; 1 unmet spec criterion). Branch phase/6.5-fw-065-conversation-markdown-only @ a100bfd parked on origin, NOT merged. Findings in ~/vault/blackgem/future-work/behaviour/06-conversation-markdown-only-with-wiki-links.md section Review findings."
```

`current_task` stays on the same task. `next_task` names the FW entry.
Set `backlog_gate: "OPEN — <FW-ID> is review-blocked (tier-0); fix it
before any new FW work."` so the gate reads from the spine as well as the
triage, and point `next_task_name` at the FW entry too (the `gate-target`
check joins those fields).

**Carry the plan file onto `development`.** The task's plan file is
committed on the phase branch, so `current_task_plan` in the spine on
`development` points at a file that does not exist there and
`spine-lint`'s `F1` check FAILS. In the same write-back commit on
`development`, restore it from the parked branch:
`git show origin/<branch>:.hermes/plans/<plan>.md > .hermes/plans/<plan>.md`
so the fix session has the spec and the pointer resolves.

**The vault repo is local-only.** `~/vault/blackgem` has no `origin`
remote (its only remote, `app`, points at the app repo). Commit the
entry there and do not run `git push origin` for the vault; the
write-back is a local commit in that repo. Push only the app repo's
`development` commit.

## Run the lint on the canonical corpus, and watch the byte budget

Which corpus the lint compares depends on the branch it runs on.
`spine-lint.json` on the corpus-migration branches sets `fw_dir` to the
vault, while `development` has no `fw_dir` and resolves the copy that
still lives under the design book. Run it with
`--fw-dir ~/vault/blackgem/future-work` to compare the canonical vault
copy regardless of branch, and keep the in-repo copy in step until the
migration lands, or the two drift and the lint compares the spine
against a stale one.

```bash
spine-lint --fw-dir ~/vault/blackgem/future-work .hermes/PROJECT.md
```

The spine also has a hard size budget (F6, 12 KiB). A write-back that
says more than the previous one (a third reviewer, a longer escalation
note) can push it over, and the lint then fails on size while every
count is correct. Write the entry first, write the spine to match it,
run the lint, then trim prose from the fields that are pure history
(`working_tree`, `last_hotfix`) to get back under budget. Never trim the
count fields to make room: those are the surfaces the count check
compares.

## After a PASS — record the verdict in the Resolution section

The retired entry's `## Resolution` section says the review passed, so
the history shows the work was independently checked:

```markdown
Independent review: PASS (1 reviewer, 0 blocking findings, 1 minor
finding recorded below). Gate re-run on the merged `development` tree:
GREEN at PASSED/FAILED.
```
