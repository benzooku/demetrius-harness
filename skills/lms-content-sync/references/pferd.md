# PFERD reference

PFERD ("Programm zum Flotten, Einfachen Runterladen von Dateien") is a
crawler that syncs an ILIAS instance (or other targets) into a local
directory. Upstream: https://github.com/Garmelon/PFERD

## Install

```bash
python3 -m venv ~/.local/share/pferd-venv
~/.local/share/pferd-venv/bin/pip install --upgrade git+https://github.com/Garmelon/PFERD@latest
~/.local/share/pferd-venv/bin/pferd --version
```

Requires Python >= 3.11. Released binaries also exist for Linux/Windows/Mac.

## Config file

Default path: `~/.config/PFERD/pferd.cfg`. Sections are `[DEFAULT]`,
`[auth:<name>]`, `[crawl:<name>]`. The crawler's name becomes its output
directory unless `output_dir` says otherwise.

Useful global flags (CLI): `--config PATH`, `--crawler NAME` / `-C`,
`--skip NAME` / `-S`, `--dump-config-to -` (prints resolved config to
stdout), `--explain`, `--report`, `--debug-transforms`.

## Crawler types

| Type | Purpose |
|---|---|
| `kit-ilias-web` | KIT ILIAS (ilias.studium.kit.edu), shibboleth login |
| `ilias-web` | Other ILIAS instances; `base-url`, `client-id`, `login-type` |
| `kit-ipd` | KIT information portal |
| `lfcps` | Schedule-page crawler with per-week folders |
| `local` | Local directory mirroring |

## Options that matter

- `target`: `desktop` (personal dashboard, descends into every course),
  `<course id>`, or a URL.

### The desktop target only lists favourites

`target = desktop` reads the **favourites** block of the dashboard
(`#block_dash_fav_0`). Courses that are enrolled in but not starred are
invisible to it. If the user has to star courses by hand for the sync to see
them, the setup is incomplete: new enrolments in the next semester would be
missed.

The complete list lives in the membership overview:

```
https://ilias.studium.kit.edu/ilias.php?baseClass=ilmembershipoverviewgui
```

It lists every course and group the user is enrolled in, unstarred. It is
not paginated.

**But a URL target does not descend into courses.** Upstream only passes
`crawl_nested_courses=True` for the `desktop` target, so a URL target
returns the course list without any course content. Upstream knows this:
their own e2e suite marks `test_my_courses_overview_target` as `xfail`
("CONFIG.md says the 'My Courses' overview downloads all courses, but PFERD
does not descend into courses when crawling an URL").

To use the complete list you need a local patch that exposes the flag as a
config option. See "Local patches" below.
- `auth`: name of an `[auth:*]` section.
- `tfa_auth`: name of an `[auth:*]` section used for the second factor.
- `redownload`: `never` | `never-smart` (default) | `always` | `always-smart`.
  `never-smart` re-fetches only files whose size/mtime heuristics suggest a
  change. This is what makes re-runs cheap.
- `on_conflict`: `prompt` (default — blocks unattended runs!) | `local-first`
  | `remote-first` | `no-delete` | `no-delete-prompt-overwrite`.
  Always set this explicitly to something non-interactive.
- `transform`: exclusion/rename rules (see below).
- `tasks`, `task_delay`, `http_timeout`: politeness knobs. ILIAS is shared
  infrastructure; `tasks = 1` plus a small `task_delay` is the polite setting.
- `links`: `ignore` | `plaintext` | `fancy` | `internet-shortcut`.
- `videos`: `no` (default) skips embedded video players (Opencast, MediaCast,
  H5P, KIT media portal). It does NOT skip video files uploaded as ordinary
  attachments.
- `forums`: `no` (default).
- `dump_pages`: write every crawled page here, for debugging.

## Authenticator types

`credential-file` (two lines: `username=…` and `password=`), `keyring`,
`pass`, `simple` (username/password inline in the config), `tfa` (prompts
interactively for a code).

**Path resolution gotcha:** a `credential-file` `path` is resolved *relative
to `working_dir`*, not relative to the config file and not through `~`
expansion of the credential section. Use an absolute path.

**2FA gotcha:** the `tfa` authenticator prompts on stdin via `ainput`. It
cannot run inside an unattended timer.

## Transform rules

Rules are `SOURCE ARROW TARGET`, one per line, applied to paths.

Arrow heads:

| Arrow | Meaning |
|---|---|
| `-->` | rename/move, keep target if given |
| `-->>` | apply further rules to the result |
| `->` | rename, drop target |
| `-name->` | match on the last path element's name |
| `-re->` | match with a regex |
| `-name-re->` | regex on the last path element's name |
| `-exact->` | match the whole path exactly |

`!` as target means **exclude**. Exclusion happens before download, so
excluded material never touches disk.

Naming styles: `"Ordner" --> !`, `".*\\.md" -name-re-> !`, and
`"Übung/(\\d+). Übungsblatt.pdf" -re-> "Blätter/Blatt-{i1:02}.pdf"` for
capture groups (`{iN}`) and named groups (`{gN}`).

### Name-matching pitfall

`-name->` matches the last path element **exactly** (case-sensitive).
`"Aufzeichnung"` does not match a folder named `Vorlesungsaufzeichnungen`
or a file named `Vorlesungsaufzeichnung WS 2012-13.txt`. For patterns, use
`-name-re->` with a regex, and remember that German compound nouns often
embed the word with a lowercase first letter: `Vorlesungs**auf**zeichnung`
needs `[Aa]ufzeichnung`.

### A name rule is checked per path segment, not per whole path

`-name-re->` applies the regex to **each path element separately**. A rule
written to exclude the other students' tutorial groups
(`"^Tutorium \\d{2} - .*$" -name-re-> !`) therefore also matches your own
group once it has been renamed to `Tutorien/Tutorium 03 - Mehdi Zouita` —
the segment `Tutorium 03 - Mehdi Zouita` is exactly what the regex asks
for. Your own tutorials vanish with the foreign ones.

Anchor on the **course folder** instead, and match the whole path:

```ini
".*/Tutoriumsmaterial/\\d{2} - .*" -re-> !
".*/Tutorien/Tutorium \\d{2} - .*" -re-> !
```

Rule of thumb: use `-name-re->` only when the *file name itself* is what
you want to filter. As soon as the decision depends on which folder the
file sits in, use `-re->` with a path-level pattern.

### Grouping foreign material out of a course tree

A course tree often contains the tutorial groups of **every enrolled
student**, not just yours: one course shipped 31 foreign groups with
~300 MB of other people's slides. Filtering them is a transform rule, and
the decision needs the path, so it must be a `-re->` rule (see above).

Move the groups you keep into one central folder so the vault pipeline can
find them without knowing every course tree. Verify the result with the
offline harness: it must contain both a case that keeps your own group and
a case that drops a foreign one. A rule set that only contains the
drop-cases passes while quietly deleting your own material.

### Quoting pitfall

Rule sources are parsed with `ast.literal_eval`. Therefore:

- A regex needs doubled backslashes inside a double-quoted source:
  `".*\\.(mp4|webm)$"`.
- A Python raw-string prefix (`r'...'`) is **not** honoured the way Python
  would honour it — the literal is evaluated, so the prefix changes meaning.
- A single-quoted source with a lone backslash raises a Python
  `SyntaxWarning` at parse time and the rule does not apply.

None of these produce a hard error. The rule just quietly does nothing, and
the excluded files land on disk. Verify with
`scripts/test_transform_rules.py`.

## KIT ILIAS login flow

`kit-ilias-web` logs in via Shibboleth:

1. `GET /shib_login.php` on ilias.studium.kit.edu.
2. Redirect to the KIT IdP at `idp.scc.kit.edu`.
3. Form posts `j_username` / `j_password` (plus a `csrf_token`).
4. If 2FA is enabled, a second form appears (`fudis_otp_input` / TAN) and
   the crawler prompts for the code.
5. The IdP returns `RelayState` + `SAMLResponse`, which are posted back to
   ILIAS to complete the login.

The IdP can also accept a WebAuthn/passkey assertion
(`fudis_web_authn_assertion_input`), which PFERD does not drive.

Session cookies are cached in `.cookies` inside the output directory and
reused on later runs, so a re-run often skips the login dance entirely.

## Local patches

Two upstream gaps get patched locally. PFERD is installed from git into a
venv, so a `pip install --upgrade` wipes them. Keep a re-apply script and run
it after every upgrade.

**Patch 1 — descend into courses for URL targets.** Adds a
`crawl_nested_courses` config option (default `false`, so upstream behaviour
is unchanged) and passes it through to `_crawl_url` for URL targets.

In `PFERD/crawl/ilias/ilias_web_crawler.py`:

- Add to `IliasWebCrawlerSection`:

  ```python
  def crawl_nested_courses(self) -> bool:
      return self.s.getboolean("crawl_nested_courses", fallback=False)
  ```

- In `IliasWebCrawler.__init__`, next to `self._target = section.target()`:
  `self._crawl_nested_courses = section.crawl_nested_courses()`
- In `IliasWebCrawler._run`, change
  `await self._crawl_url(self._target)` to
  `await self._crawl_url(self._target, crawl_nested_courses=self._crawl_nested_courses)`

**Patch 2 — store the report even when the crawl fails.** In
`PFERD/crawl/crawler.py`, `Crawler.run()` stores the `.report` only after a
successful `_run()`. An aborted run leaves no baseline, and the next run has
to re-check everything. Wrap the crawl in `try/finally` and call
`store_report()` in the `finally` branch.

**Detection pitfall:** do not grep for `crawl_nested_courses` to check
whether patch 1 is applied. Upstream already uses that name for its internal
function parameter, so the grep matches on pristine upstream code. Grep for
`def crawl_nested_courses` instead.

## Update semantics

- PFERD stores a `.report` file in the output directory describing the last
  run. On the next run it loads it and only fetches what is new or changed.
- Change detection for ILIAS runs on **mtime**, not ETags. The ETag/HEAD
  mechanism only exists in the `kit-ipd` crawler; `kit-ilias-web` passes the
  element's mtime down and compares it against the local file's mtime. The
  local mtime is set to the remote mtime after each download, so an
  unchanged remote file is skipped.
- The `.report` is only written when the run completes. See patch 2 above.
- A file whose *contents* are identical is reported as neither added nor
  changed (the download is compared byte-wise), so "changed" only appears
  when the remote really differs.
- `on_conflict = no-delete` keeps local-only files (nothing is deleted
  locally) but overwrites a local file when the remote version differs.
- `.report` and `.cookies` live inside the output directory, so the output
  directory must be stable and must not be cleaned by a separate job.

## Scheduling on this host

The user crontab is not writable (`crontabs/$USER/` permission denied) and
`/etc/cron.d` is read-only. Use a systemd **user** unit. The user bus needs
its runtime environment exported in the shell you drive it from:

```bash
export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
systemctl --user daemon-reload
systemctl --user enable --now pferd-sync.timer
```

Service template:

```ini
[Unit]
Description=Synchronize KIT ILIAS courses with the local study directory
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/home/<user>/.local/bin/pferd-sync
TimeoutStartSec=6h
Nice=10
IOSchedulingClass=idle
```

Timer template — off-peak plus randomized delay, and catch-up after downtime:

```ini
[Unit]
Description=Daily KIT ILIAS sync (PFERD)

[Timer]
OnCalendar=*-*-* 04:20:00
RandomizedDelaySec=2h
Persistent=true

[Install]
WantedBy=timers.target
```

Wrapper script: call the tool, append stdout/stderr to a dated log under a
logs directory, and record the exit status in the same log. Use
`cmd || status=$?` rather than `set -e` so the status is captured instead of
aborting the script.

## The vault pipeline (ILIAS -> Obsidian notes)

The download is only half the job. The other half: when a course publishes a
new lecture, turn it into study notes in the vault without the user handing
over slides by hand.

### The three layers

| Layer | Lives in | Job |
|---|---|---|
| Download | `~/.config/PFERD/pferd.cfg` + systemd timer | fetch ILIAS into `~/stud/ilias/` |
| Detect | `~/stud/ilias/manifest.json` + `detect.py` | which lecture units are new or changed |
| Write | `~/stud/ilias/vault-state.json` + cron agent | write the notes, update the state |

The writer prompt lives in `templates/vault_writer_prompt.txt` of the
`lms-content-sync` skill. Copy it, adjust the vault path, and pass it to
`hermes cron create` as the job prompt. It is the single place where the
context-budget rules live, so change it there rather than in a one-off
prompt string.

### Detect is per-lecture, not per-file

PFERD reports *files* added or changed. The unit of study is a **lecture**,
so a manifest maps ILIAS paths to lecture units with a regex per course:

```json
{
  "key": "dt",
  "ilias_dir": "2400212 – Digitaltechnik und Rechnerentwurf",
  "vault_dir": "Digitaltechnik und Rechnerentwurf",
  "vorlesung_pattern": "^Vorlesung/Vorlesungsmaterial/VL(?P<nr>\\d+)_(?P<titel>[^/]+)/.*\\.pdf$",
  "uebung_patterns": ["^Übung/Übungsblätter/blatt(?P<nr>\\d+)\\.pdf$"]
}
```

Two lessons that cost real debugging time:

- **Keep lectures and exercises in separate namespaces.** A `blatt01` and a
  `Vorlesung 01` are different things. Sharing the key space makes a
  lecture look changed every time an exercise sheet is added.
- **Fingerprint by content, not mtime.** ILIAS re-serves files with fresh
  timestamps. Hash the file contents; a changed hash means changed content.
  Otherwise every run reports every lecture as "changed" and the agent
  rewrites the whole vault.

### A pattern without a named group crashes the scanner

`m.group("nr")` raises `IndexError` when the regex has no `nr` group (e.g. a
course whose lecture material is one unsplit script). Use
`m.groupdict().get("nr") or "skript"` so a group-less pattern is legal.

### The state file is what stops the rewrite loop

After writing notes, record the lecture's digest and the note paths:

```bash
cd ~/stud/ilias && python3 update_state.py --course dt --vorlesung 02 \
  --themen 9 --notiz "01 Themen/03 Zweierkomplement.md"
```

Without this the next run sees the same lecture as new and rewrites it.
Seed the state for material that is already in the vault, otherwise the first
run believes the entire existing vault is missing.

**The state update is the fragile last step of a long run.** Everything
before it (extraction, note writing, verification) can succeed and still be
thrown away, because the state lives in one command at the very end. Two
ways to make it robust:

- Let the writer do it as part of the same run, and check afterwards that
  the lecture is no longer listed as open. A lecture that is still open
  after a successful-looking run means the state step was skipped.
- When a run dies before it (quota exhausted, process killed), repair the
  state by hand from the notes on disk. The digest comes from the source
  file, so the repair is exact and the next run skips the lecture instead
  of rewriting it. Rewriting instead of repairing wastes the tokens that
  already ran out.

When repairing, group the notes per lecture. A lecture is done when its
notes are complete; the numbering of the note files tells you which
lecture a note belongs to when the file names make that clear.

### Two traps in the transform rules

- **A group that appears twice only downloads once.** The same ILIAS group
  reachable from two places (e.g. the membership overview and the course
  tree) is stored under the *first* path only. If that first path is a
  folder without content, the group looks empty even though it has files.
  Check the ILIAS page directly before assuming the material is missing.
- **`on_conflict = no-delete` never cleans up.** Moving a course to a new
  layout leaves the old directory on disk, and PFERD will not remove it.
  After a layout change, delete the stale directories by hand once, then
  verify the next run does not recreate them.

### The tutorium is a source, not a module

Tutorium material never becomes its own note set. It gets folded into the
existing lecture notes of the target course: extra exercises, extra
explanations, extra examples, extra typical mistakes. The agent cites the
tutorium source in the text, for example
`**Tutorium (Janis Weiß, PDFSEITE 49): ...**`.

Give the tutorium its own job, separate from the lecture jobs. The lecture
job sees a full lecture, the tutorium job sees a few extra pages. Mixing
them makes the context explode and the tutorium part gets dropped.

```bash
hermes cron create "25 7 * * *" "$TUT_PROMPT" --name "Vault-Sync: Tutorium tut03" \
  --deliver origin --script "vault_sync_tut_tut03.sh" --skill lecture-slides-to-vault-notes
```

The tutorium script prints the tutorium key, its source files, the target
course and the file names of the existing notes. The agent then reads only
the notes it actually extends.

Track the tutorium separately in the state, otherwise it stays "changed"
forever and the job reruns every day:

```bash
python3 update_state.py --tutorium tut03    # digest + dateien + status=fertig
```

`vault_dir` in the manifest is relative to `vault_root`. Building a path
from `vault_dir` alone points at the wrong directory and the tutorium job
silently reports "course not processed yet".

### Copy the exercise sheets into the vault

`export_uebungen.py` copies the exercise sheets from the ILIAS mirror into
the vault so nobody has to download them by hand. It runs as the last step
of `pferd-sync`, so a new sheet on ILIAS lands in the vault on the next
morning without any action.

Target layout per course:

```
<course>/Uebungsblaetter/
    README.md                  <- index, rewritten on every run
    Blatt 00.pdf               <- the sheet
    Blatt 00 - Loesung.pdf     <- the model solution
    Folien/Uebung 01.pdf       <- exercise slides
    Code/taskB.zip             <- programming starter files
```

The file names get normalised so they read the same in every course:
`blatt_00.pdf` becomes `Blatt 00.pdf`, `uebung02_ohne_klicks.pdf` becomes
`Uebung 02 - ohne Klicks.pdf`.

The export is idempotent. A file is only copied when its SHA-256 changed,
otherwise Obsidian re-indexes the whole folder every morning. Nothing is
ever deleted: if a sheet disappears from ILIAS, the local copy stays.

Solutions and slides go into their own subfolders on purpose. The model
solution must not sit next to the sheet, or you look at it by accident.

### The regex engine on this host does not match ASCII next to umlauts

This cost an hour. A character class with a non-ASCII character does not
match the ASCII alternative in this Python build:

```python
re.match(r"[Uu]bung", "Übung")   # False  <- expected True
re.match(r"[Ü]bung",  "Übung")   # True
re.match(r"(U|Ü)bung", "Übung")  # True
re.match(r"(?i)^Übung", "Übung") # True
```

So every pattern in `manifest.json` that matched `Übungsblätter`,
`Übungsfolien` or `Übungsmaterialien` silently matched nothing. The
symptom was subtle: the sheets were exported fine (that code walks the
filesystem, it does not use regex) but `detect.py` never reported a new
sheet, because its patterns did not fire.

The fix that works: **write two separate patterns, one per spelling**, and
avoid character classes that mix ASCII and non-ASCII:

```
^Übungsfolien/Übung[^0-9]*(?P<nr>\d+)[^0-9]*\.pdf$
^Übungsfolien/uebung[^0-9]*(?P<nr>\d+)[^0-9]*\.pdf$
```

`[^0-9]*` instead of a literal space works around the same bug.

Always test the patterns against the real filenames:

```python
import os, re
rx = re.compile(pattern)
# walk the course dir, collect every path with "bung" in it
# print the ones that do not match
```

An untested regex in a config file is a silent failure. The export looked
perfect while the detection was dead.

### A bare `[[README]]` resolves to the wrong file

The vault holds one `README.md` per course pack, so Obsidian cannot decide
which one a bare `[[README]]` means. It picks one — in this vault always the
README from an unrelated folder ("Kochen"). Every link of that shape in the
KIT pack (326 of them) pointed at the same wrong file.

The fix is a path relative to the vault root:

```
[[KIT Informatik BSc WS2026-27/Lineare Algebra 1/README]]
```

The vault root is `~/vault`, **not** `~/vault/KIT Informatik BSc WS2026-27/`.
A link written relative to the course folder does not resolve.

The same applies to folder names that repeat per course:
`[[Uebungsblaetter]]` existed four times over and pointed at one of them.
Use `[[<course>/Uebungsblaetter/README]]`.

**The link audit does not catch this.** `check_wikilinks.py` resolves by
basename, so `[[README]]` looks alive even when it points at the wrong
file. Write your own audit that resolves the target *at its path*:

```python
# every wikilink target must exist relative to the vault root
pfade = {relpath_without_ext for every file under VAULT}
ok = ziel in pfade            # NOT: ziel in basenames
```

Also fix the generator, not just the files. The status file is rewritten on
every sync, so a link written from `update_state.py` comes back broken the
next morning. Same for the writer prompt: the rule belongs there, or the
next write run produces the broken link again.

### Two more LaTeX shapes the writer gets wrong

Beyond the escaped-brace problem (see "Check the KaTeX escapes"), the
writer produces two shapes that no amount of careful reading catches:

- `\operatorname|Bild}(\Phi)` — a pipe instead of the opening brace. KaTeX
  reads `|` as the operator name and then chokes on the `}`. Fix: replace
  `\operatorname|` with `\operatorname{`.
- `$$(R, +, \cdot)$ mit $(R,+)$ abelsche Gruppe$$` — display delimiters
  `$$` mixed with inline `$`. KaTeX reports "Can't use function '$' in
  math mode" and Obsidian renders nothing. The formula boundary is not
  derivable from the syntax (`$$\Phi(v) = \lambda v$ mit $v \neq 0$$` can
  be read two ways), so repair those lines individually rather than with a
  generic rule.

Both were in the LA1 pack, which was seeded rather than written, so the
note-level checks never saw them. Run `katex_check.js` over the **whole**
pack, not only the notes a run just wrote. 29493 formulas, 29 errors, all
in seeded material.

### The pack checker must accept the source's section name

A script-based module writes "Beispiele aus dem Skript" where a slides
module writes "Beispiele aus der Vorlesung". A checker that demands one
fixed name reports every seeded note as broken. Accept either.

### One cron job per course, not one for everything

A single agent run over all open lectures does not finish. The PDF
extraction alone runs into hundreds of thousands of context tokens, and the
agent spends its whole budget analysing without writing a single note. One
run over eleven lectures produced nothing after 40 minutes.

Split the work: **one cron job per course**, each with its own script and
its own prompt slot. A course is a few lectures and fits in one run. The
jobs run a few minutes apart so they do not compete for the LLM:

```bash
for k in gti la1 dt ethik prog1; do
  hermes cron create "30 6 * * *" "$PROMPT" --name "Vault-Sync: $k" \
    --deliver origin --script "vault_sync_detect_$k.sh" \
    --skill lecture-slides-to-vault-notes --skill kit-modulhandbuch-vault-pack
done
```

`--script` takes a path under `~/.hermes/scripts/` with no arguments, so
each course needs its own wrapper script. Keep the wrapper trivial and put
the formatting in a Python helper next to `detect.py`:

```bash
#!/usr/bin/env bash
exec bash ~/.hermes/scripts/vault_sync_detect.sh dt
```

The helper prints only that course's open lectures, the exercise sheets and
the matching tutorial files. Keep the output small: dumping the whole
`detect.py --json` into the prompt fills the context with the note lists of
courses that are already finished.

### Watch the first run, do not just schedule it

Trigger the job by hand (`hermes cron run <id>`) and check that it actually
writes notes. A run that extracts everything and then stops without
writing is a context-size problem, not a prompt problem. Check what the
agent did:

```bash
grep 'API call' ~/.hermes/logs/agent.log | tail -5   # context growth
find ~/.hermes/cache/scratch/groups/ -newermt '-10 minutes'   # extraction artifacts
python3 -c "import sqlite3;print(sqlite3.connect('~/.hermes/cron/executions.db').execute('select status,progress_at from executions order by rowid desc limit 1').fetchone())"
```

### Split further: one job per LECTURE for big courses

Even one job per course can be too much. A four-lecture course burned
350k context tokens without writing anything. Split it down to one job per
lecture:

```bash
for vl in 01 02 03 04; do
  hermes cron create "25 6 * * *" "$PROMPT" --name "Vault-Sync: dt VL$vl" \
    --deliver origin --script "vault_sync_detect_dt$vl.sh" ...
done
```

`detect_report.py` takes an optional second argument for the lecture
number and filters on it. One PDF per run keeps the context small enough
that the agent actually writes the notes.

**Give every job its own minute slot.** Two jobs at the same time compete
for the LLM and both slow down. A clean ramp across the morning:

```
06:05 gti    06:15 la1    06:25 dt VL01    06:35 dt VL02
06:45 dt VL03    06:55 dt VL04    07:05 ethik    07:15 prog1
```

**Scope the run to the listed source, not to the course.** An agent that
is told "process the course" will find the other lectures' folders and
write notes for material nobody asked for in this run, which inflates the
context and leaves the state inconsistent. The prompt must name the
source files of exactly one lecture and forbid opening other lecture
folders.

### Check the KaTeX escapes, they break silently

Writing LaTeX inside a Python string is where the tutorium integration
breaks. `\\{` in the file means an escaped backslash followed by a brace,
which KaTeX rejects. Inside a Python string, `\{` is what you want, and
`\\\\{` is what you get.

The check script only sees the file, not the string, so run it after every
write:

```bash
cd /tmp/katex-test && npm install katex   # einmalig
cd /tmp/katex-test && rm -rf test && mkdir test
cp "<vault>/01 Themen/"*.md test/
node katex_check.js test | grep -E 'parse error|geprueft'
```

Two failure modes seen in practice:

- `Expected 'EOF', got '}'` — braces were double-escaped. Fix `\\{` to `\{`.
- `Expected & or \\ or \cr or \end` — the `cases` environment had `\\` (four
  backslashes in the file) instead of `\\` (two in the file), or `\\end{cases}`
  instead of `\end{cases}`.

Regex to fix the doubled escapes in a block:

```python
re.sub(r"\\\\(begin|end)\b", lambda m: "\\" + m.group(1), block)
```

### Verify the math, do not trust the hints

Every hint the agent writes into a note is a claim about a number. Compute
it:

```python
len({"a", 42, "Apfel"})                    # 3
len({frozenset([1,5,6])})                  # 1  (ein Element: die Menge)
len({frozenset()})                         # 1  (|{leere Menge}| = 1)
len({1, frozenset([2,3]), frozenset([4,5,6])})  # 3
```

A quick python recompute caught that the Theta function in the tutorium
handout is not "replace every 1 by 0" but "replace every 1 by 0 **except
the last character**". The agent wrote the wrong version into the note.

### The Token Plan can run out mid-run

A run can die with `HTTP 429: Token Plan usage limit reached`. The notes
written before the limit are on disk, but the state update at the end never
happened, so the next run sees the lecture as open again and rewrites it.

After a 429, check what actually landed and repair the state by hand:

```bash
ls -lt "<vault>/01 Themen/" | head   # was geschrieben wurde
python3 update_state.py --course gti --vorlesung 01 --themen 6 \
  --notiz "01 Themen/47 Notiz.md" --notiz "01 Themen/48 Notiz.md"
```

Repairing the state by hand is right. Rewriting the notes wastes the
tokens that are already gone.

### Never read the whole existing note set

The single biggest context sink. Telling the agent "read the existing
notes first" makes it read 46 files before writing anything, and it runs
out of context during the analysis phase. Give it a procedure instead:

- fetch only the file names (`ls`), that is enough to spot duplicates and
  to continue the numbering
- read a note's content only when that exact note must be changed
- extract one lecture, write it, then move to the next

With that rule the same course went from 0 notes in 40 minutes to a
finished lecture in 8.

### Schedule the agent jobs after the download timer

The download timer fires around 04:20 with a random offset of up to two
hours, so the agent jobs start at 06:10 and run every ten minutes until
06:50. The download is always done before the first agent starts.

## Practical checklist

- [ ] Config path resolution verified (absolute credential path).
- [ ] `on_conflict` set to a non-interactive value.
- [ ] Exclusion rules verified offline with the harness.
- [ ] Login flow confirmed, 2FA question settled.
- [ ] Timer enabled, wrapper logs.
- [ ] First manual run finished and the resulting tree inspected.
- [ ] Disk headroom checked against the post-exclusion material.
- [ ] Completeness source verified: does the target list *all* enrolments, or
      only favourites? If favourites, either add the membership-overview
      target plus patch 1, or tell the user that starring is required.
- [ ] Re-apply script for local patches exists and was tested against a
      fresh install.
- [ ] Every wikilink in the vault resolves **at its path**, not just by
      basename (a bare `[[README]]` points at the wrong file and looks
      alive to a basename audit).
- [ ] KaTeX audit run over the whole pack, including seeded material.
