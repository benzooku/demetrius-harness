---
name: lms-content-sync
description: "Recurring filtered LMS sync into a local dir, piped to vault notes."
version: 1.0.0
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [ilias, moodle, pferd, lms, study, sync, cron, systemd]
    related_skills: [lecture-slides-to-vault-notes, kit-modulhandbuch-vault-pack, obsidian]
---

# LMS content sync

Set up a **recurring, filtered, resumable** download of a university LMS into a
local study directory. The deliverable is a running system: a config, an
exclusion rule set, a scheduled job, and logs you can read when a course
publishes new material.

## When to use

- "Download my whole ILIAS / all my courses to the server."
- "Keep the course folders in sync, pull new files automatically."
- "Don't download the lecture recordings, they'll fill the disk."
- "Set up Moodle/ILIAS so everything lands in an organized folder."
- "Whenever a new lecture appears, write it up in my vault automatically."
- "Make notes for every module I don't have notes for yet."

Not for: turning downloaded decks into study notes *by hand* (that is
`lecture-slides-to-vault-notes`), or one-off manual downloads.

## Standing rules

1. **Never ask the user to paste a password into chat.** Offer a credential
   file the user writes themselves, and give them the exact command. the user
   takes this option by default. The file gets `chmod 600` and the agent reads
   it, never echoes it.
2. **Ask which content to exclude before building the rule set.** "Videos"
   means lecture recordings, but the same request often also implies podcasts,
   exam archives, and advertising folders. Get the intent, then write one
   consolidated rule set. Report what you decided to exclude so it can be
   corrected.
3. **Exclude at two levels.** The crawler's own video switch covers
   embedded players; transform rules cover files uploaded as ordinary
   attachments (a `.mp4` sitting in a "Folien" folder). You need both.
4. **Prove the rules work before the first real download.** Exclusion
   mistakes are silent and only visible after gigabytes hit the disk. Test
   the rule set offline (see the harness below).
5. **The scheduled job must not be able to hang on a prompt.** An unattended
   run that waits for a TOTP code or a password prompt will sit there until
   the timer kills it. Resolve the auth question *before* enabling the timer.
6. **Scope every write run to one lecture.** An agent run that covers a whole
   course spends its context on extraction and analysis and writes nothing.
   One job per lecture, one minute slot per job.
7. **The write run must update the state file, and the state file must be
   repairable by hand.** Without it the next run rewrites the same notes.
   After a crashed or quota-killed run, repair the state from what is on
   disk rather than letting the next run redo the work.
8. **Tutorials are a supplement, never a module.** Tutorial material becomes
   extra exercises and extra explanations inside the matching lecture notes.
   No separate tutorial notes, no separate tutorial pack.
9. **Old exams stay out.** Archived exam papers are not a source and get no
   notes.
10. **Every wiki link needs its path.** A vault with several notes of the
    same name (`README.md` in every course pack) makes bare `[[README]]`
    links resolve to whichever file the resolver happens to pick. Write
    `[[<course folder>/README]]` instead. The link checker in the
    obsidian skill only resolves by basename, so it will not catch this.
11. **KaTeX errors hide in mixed delimiters.** The writer sometimes emits
    `$$formula$ text $more$$`, which renders as nothing and only shows up
    as a parse error. Run the KaTeX checker over the whole pack, not just
    the notes you just wrote.

## Content policy (what the notes must and must not do)

- **No verbatim transcription.** The agent may rephrase, reorder and
  explain better. Every fact, rule, formula, definition and relationship of
  the lecture still has to be present and correct. A note that reads like
  the slides is a failed note.
- **Diagrams only when they carry weight.** A picture that repeats the
  prose in a prettier shape is waste.
- **The user's own material wins over structure preferences.** Course
  numbers in the ILIAS folder names stay; the vault folder may drop them.
  Forums are included in the sync.

## Procedure

**1. Read the crawler's own docs and source before writing config.** The
config surface (option names, arrow-head syntax, path resolution) is not
guessable. Read `CONFIG.md` from the upstream repo and the config-parsing
source of the installed package.

**2. Install into a venv, not system Python.**

```bash
python3 -m venv ~/.local/share/<tool>-venv
~/.local/share/<tool>-venv/bin/pip install --upgrade git+https://github.com/<org>/<repo>@latest
```

**3. Discover the login flow before promising automation.** Fetch the login
page and inspect the form fields. Look for the second-factor field names to
know whether 2FA is even in play. If the instance has 2FA and the tool can
only prompt interactively, say so plainly and offer options (cookie reuse, a
one-time-code authenticator, or manual runs) *before* wiring up a timer.

**4. Write the config with the target that enumerates everything.** For PFERD
against KIT ILIAS, `target = desktop` crawls the personal dashboard and
descends into every listed course. **But the dashboard target only lists the
*favourites*.** The complete enrolment list is the membership overview
(`ilias.php?baseClass=ilmembershipoverviewgui`), and it needs a local patch
so that a URL target descends into courses (upstream marks that as a known
bug). Per-course IDs mean editing the config every semester. See
`references/pferd.md`, section "The desktop target only lists favourites".

**5. Write the exclusion rules, then verify them offline.** Use
`scripts/test_transform_rules.py` against the real config.

6. **Verify path resolution semantics.** Config paths are often resolved
   *relative to another config value* (PFERD resolves a credential-file path
   relative to `working_dir`), so a `~/...` or relative path lands somewhere
   unintended. Use absolute paths everywhere, or confirm the resolution rule
   from the source.

   **Do not trust the completeness of `target = desktop`.** It reads the
   favourites block. If the user stars courses by hand so the sync sees
   them, the setup is half-finished. Use the membership overview plus the
   `crawl_nested_courses` patch, and verify the first run against the
   membership list the user sees in the browser.

**7. Schedule it.** On this host the user crontab is not writable, so use a
systemd **user** timer. The user bus needs its environment exported first:

```bash
export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
```

Put the work in a wrapper script that logs to a dated file, and make the
timer fire off-peak with a randomized delay so the shared LMS server does not
get hit by every student at once.

**8. Run it once by hand, read the log, and look at the resulting tree.**
The first successful run is what tells you the real folder names, the real
file naming conventions, and which additional folders are noise. That
inspection drives the second round of rules.

**9. Build the detect layer, then the write layer.** The download tells you
*what* arrived; it does not tell you *which lecture* it belongs to. Only
after the tree exists can you write the per-course regexes that map ILIAS
paths to lecture units. See "The vault pipeline" in
`references/pferd.md` for the manifest format, the state file, and the
quiet-script pattern the cron agent needs.

Order matters: detect before writing, and write the notes for the modules
that have none *before* wiring up the recurring job, so the first automatic
run has a working example to imitate.

## Pitfalls

- **A misquoted regex silently drops the rule.** In PFERD, transform rule
  sources are parsed with `ast.literal_eval`, so a source written with a
  single backslash inside single quotes, or a Python raw-string prefix
  (`r'...'`), does not mean what it looks like. Write regex sources as
  double-quoted strings with doubled backslashes (`".*\\.(mp4|webm)$"`).
  Always run the offline harness; a rule that failed to parse leaves your
  files on disk, not an error.
- **An exact name rule does not match a compound.** `"Aufzeichnung"` does
  not match `Vorlesungsaufzeichnungen` or `Vorlesungsaufzeichnung WS
  2012-13.txt`, and German compounds embed the word in lowercase
  (`Vorlesungsaufzeichnung` has a small "auf"). Match with a regex and
  allow both cases. The offline harness with realistic German filenames
  catches this.
- **`videos = no` alone is not enough.** It skips embedded video players.
  Recordings uploaded as regular file attachments are downloaded anyway, so
  match on file extension and on folder name.
- **A timer that inherits an interactive prompt is a hang.** If the tool can
  ask for a TOTP code, an unattended run blocks. Resolve it before enabling
  the schedule.
- **Do not delete local files by default.** `on_conflict = no-delete` plus a
  changed-file heuristic (`redownload = never-smart`) gives resumable updates
  without the risk of a mis-parsed rule wiping a folder you care about.
  Change detection for ILIAS runs on mtime, not ETags.
- **A crashed run leaves no baseline.** PFERD writes the `.report` only
  after a successful crawl, so an aborted run throws away the change
  detection state and the next run re-checks everything. Patch
  `Crawler.run()` to store the report in a `finally` block.
- **A patch is lost on every pip upgrade.** The tool is installed from git
  into a venv; `pip install --upgrade` replaces the files. Keep a re-apply
  script, test it against a fresh install, and run it after every upgrade.
  When checking whether a patch is applied, grep for the *new* symbol, not
  a name upstream already used.
- **Check disk headroom and the actual download size before the first full
  run.** The point of excluding recordings is disk; confirm the remaining
  material fits.
- **A bare `[[README]]` is a broken link in a multi-course vault.** Obsidian
  resolves it to one arbitrary README (the one from an unrelated folder).
  Same for `[[Uebungsblaetter]]`, which exists once per course. Qualify
  every link with its path relative to the vault root, and check the
  result: a link is dead if its target does not exist *at that path*.
- **The writer emits broken LaTeX that the note-level checks miss.** Three
  recurring shapes: `\operatorname|X}` (pipe instead of brace), mixed
  `$$display$ inline$$`, and a curly brace where a round one belongs.
  Check the whole pack with `katex_check.js` after every write run, not
  only the new notes.
- **A section name that varies by source breaks the pack checker.** A
  script-based module says "Beispiele aus dem Skript" where a slides
  module says "Beispiele aus der Vorlesung". Accept either, otherwise
  the checker reports every seeded note as broken.

## Files in this skill

- **`references/pferd.md`** — PFERD config reference: crawler types, option
  names, transform rule syntax, update semantics, the KIT ILIAS login flow,
  the systemd timer recipe, and the vault pipeline (manifest, state file,
  cron agent layout, context-budget rules).
- **`templates/vault_writer_prompt.txt`** — the prompt handed to the cron
  agent that writes the notes. Copy it, adjust the paths and the section
  list, and use it as the job prompt. It encodes the rules that keep the
  run inside its context budget: one lecture per run, file names before
  file contents, extract-and-write one lecture at a time, the mandatory
  state update, and the `[SILENT]` answer when there is nothing to do.
- **`scripts/test_transform_rules.py`** — offline harness that loads the real
  transform rules from a config and asserts expected ignore/keep outcomes.
  Run it after every rule change; it exits non-zero on failure. Keep the
  cases in its `DEFAULT_CASES` list: every rule needs a case that keeps a
  file it must not touch, not only cases that drop.
