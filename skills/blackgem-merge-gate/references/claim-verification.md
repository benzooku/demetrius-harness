# Claim verification — checking what the docs say about the code

A branch's close-out is prose about code: design docs, code comments,
commit messages, the build-sequence row, the FW entry's Resolution.
Every sentence that says what the code DOES is a claim. A claim nobody
checked is a rumour the next session repeats as fact.

This is the audit a reviewer runs over those claims, and the checklist
the dispatcher runs again before landing.

## The taxonomy

| Claim shape | How it fails | Mechanical check |
| --- | --- | --- |
| "X checks A and B" | only one half was checked | search the cited path for A and for B |
| "X raises Y" | Y is raised somewhere else, or the path swallows it | trace the path; assert the exception type |
| "the guard runs on every save" | it runs only when the attrs contain the key | read the `if` condition; assert both branches |
| "the diff is N commits from SHA Z" | counted wrong, or counted the wrong base | `git rev-list --count BASE..BRANCH`, `git rev-parse BRANCH` |
| a code comment explaining a mechanism | the explanation was never checked | treat the comment as a claim and verify it |
| "tests cover it" | the test asserts something adjacent | revert the fix and watch the test go RED |

## The rules

1. **A claim about code names the file and line that implements it.**
   No citation means a story. Cite it or cut it.
2. **A compound claim needs both halves.** "Checks A and B" is the
   single most productive finding: one half checked, one half assumed.
3. **Comments are claims.** An explanatory comment in a touched file
   that states a mechanism is a finding when the mechanism is wrong,
   because the next reader builds on it.
4. **Numbers are checkable, so check them.** Commit counts, line
   numbers and SHAs have exact commands. Never eyeball them. A count
   written into the close-out prose counts `base..tip` AFTER the
   close-out commit that carries it lands — count it before that commit
   and the number is already one short, because the close-out commit
   itself sits on top of the reviewed SHA. Re-run `git rev-list --count`
   after the commit and correct any prose that quotes the old number.
5. **Revert sensitivity for behavioural claims.** A claim that code
   behaves a certain way is only verified when the test goes RED when
   the behaviour is removed. A test that stays GREEN on revert proves
   nothing about the behaviour.

## Provenance — answer with commits, not with denials

When a claim or a defect is questioned, establish where it came from
before answering:

```bash
git log -S'<symbol>' --oneline -- <path>   # which commit introduced it
git log --oneline -- <path>                # who touched the file
git blame -L <from>,<to> -- <path>         # which line wrote it
```

Report the actual commits and dates, including when your own commits
produced part of it. Exculpating yourself wholesale is as wrong as
blaming yourself wholesale: the next session reads the provenance and
trusts it, so it has to be true.

Provenance also decides the fix. A one-off slip is a one-off fix. A
recurring class (the same unchecked claim shape showing up in several
commits) is a process defect and gets a backlog task with a mechanical
checker, plus a binding so the rule applies to future work.

## The mechanical checker

A rule written in prose is a rule nobody checks, which is the failure
mode itself. The durable form is a script that:

- takes the known-BAD instances (the claims that were false) as input
  and REJECTS them. If the checker passes the known-bad cases it is
  vacuous and must not be trusted;
- accepts the corrected instances;
- runs where the other project checkers run, so nobody can skip it.

Scope it to what the class of claim actually asserts: named symbols
exist, cited lines resolve, both halves of a compound claim are
reachable, the named exception is the one raised.
