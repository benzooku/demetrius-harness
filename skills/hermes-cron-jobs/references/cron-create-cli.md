# Creating jobs with the `hermes cron create` CLI

Prefer the CLI over the model-facing `cronjob` / `cronjob_manage` tools
for creation. The CLI writes every field it accepts into `jobs.json`; the
model tools **drop undeclared fields** — pass `reasoning_effort` or
`enabled_toolsets` through them and the value silently never lands,
which produces a "the setting is not taking effect" bug that looks like
a scheduler problem and is not one.

```bash
hermes cron create "<schedule>" "<prompt>" \
  --name <human-name> \
  --deliver discord:<chat_id> \
  --workdir /abs/path/to/repo \
  --reasoning-effort medium
```

## Flags that matter and are easy to miss

| Flag | Effect |
|---|---|
| `--workdir` | Absolute path; injects `AGENTS.md` / `CLAUDE.md` / `.cursorrules` from that directory as project context and sets the cwd for the job's tools |
| `--reasoning-effort` | `none\|minimal\|low\|medium\|high\|xhigh\|max\|ultra` |
| `--no-agent` | Script-only mode; the script's stdout is delivered verbatim, no LLM runs, zero tokens. Requires `--script` |
| `--script` | Path relative to `~/.hermes/scripts/` — not an absolute path, and not a path inside a repo |
| `--continuity` | Each run wakes with the job's own previous output injected, so it can dedupe and continue where it left off |
| `--paused` / `--paused-reason` | Create disabled in one write, with an auditable reason |
| `--deliver` | `origin` / `local` / `platform:chat_id[:thread_id]`. `local` suppresses failure notices entirely |
| `--failure-deliver` | Override the target for FAILURE notices only; omit to make failures follow `--deliver` |
| `--repeat` | Optional repeat count |

`hermes cron edit <id>` takes the same flags for changing an existing
job; pass an empty string to clear a field (e.g. `--script ""`).

## Long prompts: file + subprocess argv list, never a shell string

A multi-kilobyte prompt pasted into a shell heredoc invites quoting
mishaps. Write the prompt to `~/.hermes/cron/prompts/<name>.txt` and
read it from there, passing it as an argv list so there is no quoting
surface at all:

```python
import subprocess
prompt = open("~/.hermes/cron/prompts/my-job.txt").read()
subprocess.run(["hermes", "cron", "create", "0 9 * * *", prompt,
                "--name", "my-job",
                "--deliver", "discord:<chat_id>"], check=True)
```

## A cron prompt must be fully self-contained

The cron session has no current-chat context and no access to the plan
file or the session that authored it. Every rule, path, threshold and
report format the job needs goes in the prompt text itself. A prompt
that says "follow the plan" or "as described above" is broken — the job
has no "above".

## Verify the round-trip after creating

`hermes cron list` shows a summary, but the field-level truth is
`~/.hermes/cron/jobs.json`:

```bash
python3 -c "
import json
for j in json.load(open('~/.hermes/cron/jobs.json')):
    if '<job-name>' in (j.get('name') or ''):
        print(j['name'], '| workdir:', j.get('workdir'),
              '| no_agent:', j.get('no_agent'), '| script:', j.get('script'),
              '| effort:', j.get('reasoning_effort'),
              '| prompt len:', len(j.get('prompt') or ''))"
```

A `prompt len` of 0 on an agent-mode job means the prompt never
persisted.

## Creating a job that touches a shared repo

A scheduled agent job that works in a checkout another session may also
be working needs a **no-op guard script**, run first, whose exit status
is checked at the TOP of the job's prompt. The guard refuses to proceed
when any of these hold:

- the checkout is not on the expected branch
- the working tree is dirty with changes the job did not make
- a live delegation names this repo
- a live process has its cwd inside the repo

Two details that bite:

- The guard must exclude its **own process ancestry** — the job runs
  with the repo as cwd, so an ancestry check would make the guard block
  itself on every run.
- The delegation check must be **scoped to this repo** — an unrelated
  project's running subagent is not a conflict.

Make the no-op a legitimate, REPORTED outcome ("guard blocked: another
session holds this repo"). A guard that blocks loudly on its first run
is doing its job, not failing.

## The child ceiling a fanning-out job must clear

Cron sessions are one-shot and are charged against
`delegation.oneshot_max_children`. The default ceiling of 2 leaves zero
slack: an implementer plus a reviewer is already 2.

Size it for the WORST case path of the project's workflow. With the
blackgem fix loop (binding F6: up to 4 rounds, round 1 = primary +
adversarial = 2 reviewers, rounds 2-4 = 1 delta reviewer each, plus the
implementer, plus a confirm after nit fixes) the worst case is
~1 + 2 + 3 + 1 = 7 children in one cycle — 12 leaves headroom.

```bash
hermes config set delegation.oneshot_max_children 12
hermes config set delegation.max_iterations 400
```

Verify with `hermes config get`. Use the CLI, not a config-file edit, and
not the `cronjob` tool (it drops the field).

## Watchdog jobs: stateful alert scripts

A watchdog that suppresses a repeated warning by writing a state file
will treat your hand-run verification as "already warned" and go silent —
so the FIRST scheduled tick delivers nothing and the job looks broken in
production while being perfectly healthy.

Verify such a script twice: once to prove it emits, then clear the dedupe
state file and verify again to prove the de-dupe works. Clear the state as
the LAST action of verification so the first real tick is not suppressed.
