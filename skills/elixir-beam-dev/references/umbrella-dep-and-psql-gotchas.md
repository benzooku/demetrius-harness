# Umbrella dep-graph and psql-substitution gotchas

Three pitfalls that sit at the seam between Mix's dep graph and
shell-built bootstrap scripts. Each one is documented once in
`SKILL.md` and elaborated here with the exact failure transcript and
the working fix recipe.

---

## 1. Duplicate umbrella dep with diverging option lists

### Symptom

`mix deps.get` (and `mix deps.fetch` / `mix.lock` resolution) aborts
with:

```
Dependencies have diverged:
* credo (Hex package)
  the :only option for dependency credo

  > In mix.exs:
    {:credo, "~> 1.7", [env: :prod, hex: "credo", only: [:dev, :test], runtime: false, repo: "hexpm"]}

  does not match the :only option calculated for

  > In apps/bg_core/mix.exs:
    {:credo, "~> 1.7", [env: :prod, hex: "credo", runtime: false, repo: "hexpm"]}

  Remove the :only restriction from your dep
** (Mix) Can't continue due to errors on dependencies
```

### Root cause

Umbrellas frequently declare a dep twice: once at the root `mix.exs`
(for umbrella-level commands like `mix credo --strict` or
`mix deps.audit`) and again in `apps/<child>/mix.exs` (because the
child's source actually requires it — e.g. `use Credo.Check` in
`Bg.Lint.*` modules living under `apps/bg_core`).

Mix treats each `mix.exs`'s dep list as its own and rejects the
resolution when any option mismatches. The `:only` option is the most
common trip-wire because widening a child dep (e.g. dropping
`only: [:dev, :test]` so it sits on the `MIX_ENV=prod` compile graph)
silently diverges from the root's narrower declaration.

### Working fix

When changing a dep's env-scope in one umbrella child:

1. Grep the whole repo for the same `{:<name>,` tuple in every
   `mix.exs`:

   ```bash
   grep -rn '{:<name>,' apps/*/mix.exs mix.exs
   ```

2. Align the option lists. Two patterns work:
   - **Delete the duplicate** at the root if the child already
     provides it (the more common fix; the root's purpose was just
     "make sure the dep is fetchable for the umbrella's `mix
     precommit` aliases", and the child's declaration satisfies
     that once it's widened).
   - **Copy the same option list verbatim** to both sides.

3. Re-run `mix deps.get` to confirm both sides agree.

### Worked example

Bug 6 in blackgem Task 1.7.2 (2026-08-04): widening Credo in
`apps/bg_core/mix.exs` from `only: [:dev, :test]` to compile-only
triggered the divergence against the root's
`{:credo, "~> 1.7", only: [:dev, :test], runtime: false}`.
Resolution: dropped `only: [:dev, :test]` from the root's declaration
and updated both comment blocks to reflect the unified rationale.

---

## 2. Verify-by-reverting leaves `Revert …` + `Reapply …` noise

### The protocol (from `SKILL.md` pitfalls — repeat for completeness)

When a regression test goes RED only against the buggy code:

1. Commit the red test (`dadd975`)
2. Commit the fix (`e1b286f`)
3. Verify: `git revert <fix_sha>` → run test → must go RED
4. Re-apply: `git revert <revert_sha>` → run test → must go GREEN

Steps 3 and 4 add a `Revert "fix(…)"` commit and a
`Reapply "fix(…)"` commit. Both are pure verification scaffolding —
they bloat `git log --oneline`, confuse reviewers ("did the fix get
reverted?"), and break any commit-SHA references in the docs.

### Cleanup recipe

Before reporting back to the dispatcher:

```bash
# 1. Capture the SHAs of the real (non-revert) commits before reset.
git log --oneline -10 > /tmp/real-commits.txt

# 2. Reset to the red-test commit (drops both revert commits and the
#    reapply — they all sit above the reset point).
git reset --hard <red_test_sha>

# 3. Replay the real work in order.
git cherry-pick <fix_sha> <any_side_fix_shas...>

# 4. Verify: log should look like
#    <side_fix> -> <fix> -> <red_test> -> ...
git log --oneline -5
```

### What NOT to do

`git rebase -i` works but is fragile here. A
`GIT_SEQUENCE_EDITOR='sed -i "2d;3d"'` typo that deletes the wrong
pick aborts the rebase with "Could not apply …" and your only safety
net is `git reflog`. The reset-and-cherry-pick sequence fails loudly
at every step (good) instead of silently producing an empty
interactive session (bad).

### Workaround for "I forgot to save the SHAs before reset"

If you already reset and forgot to save the SHAs:

```bash
git reflog                          # shows everything, including
                                    # unreachable commits for ~30 days
git log --oneline <sha_from_reflog> # inspect the candidate
git cherry-pick <sha_from_reflog>
```

`git reflog` is the only safety net for the reset. Don't trust it
beyond the default 30-day retention.

### Same recipe for absorbing `mix format` fixes

The same `reset --hard` + `commit --amend` + `cherry-pick` chain is
the cleanest way to recover from a `mix format` issue that surfaces
AFTER committing a test file. `mix precommit` includes
`mix format --check-formatted` (or its inline equivalent), so a new
test file with even minor whitespace, blank-line, or chain-indent
slips will fail the gate. Don't add a third "fix formatting" commit
to the work — the task spec's "clean history" rule forbids it.
Recipe:

```bash
# 1. Red test is at RED_SHA, fix is at GREEN_SHA, both on top of
#    PARENT_SHA. Format drift is in the test file (RED_SHA's tree).
git log --oneline -5     # capture RED_SHA, GREEN_SHA, PARENT_SHA

# 2. Reset to PARENT_SHA, run format, amend the test.
git reset --hard PARENT_SHA
mix format <test_file>
git add <test_file>
git commit --amend ...   # if you have a draft commit set up
# OR reset back to RED_SHA, then cherry-pick the fix:
git reset --hard RED_SHA
mix format <test_file>
git add <test_file>
git commit --amend --no-edit

# 3. Replay GREEN_SHA on top.
git cherry-pick GREEN_SHA

# 4. Verify clean. The log should look like:
#    GREEN_SHA -> RED_SHA (with format absorbed) -> PARENT_SHA
git log --oneline -5
```

Confirmed 2026-08-04 on blackgem Task 1.7.2 (Bug 7): first commit
came out unformatted, three round-trips of `reset --hard` + `format`
+ `commit --amend` + `cherry-pick` were needed to land 2 clean
commits without a temp formatting commit.

---

## 3. psql `:'VAR'` substitution does NOT cross `DO $$ … $$` blocks

### Symptom

A `docker-entrypoint-initdb.d/*.sh` script (mounted into the
official `postgres:16` image) tries to pipe a SQL heredoc to `psql`:

```bash
psql \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  --variable=ON_ERROR_STOP=1 \
  --variable=DB_PASSWORD="$DB_PASSWORD" \
  <<'SQL'

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bg_owner') THEN
    CREATE ROLE bg_owner
      WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
      PASSWORD :'DB_PASSWORD';
  END IF;
END
$$;

SQL
```

Postgres returns:

```
ERROR:  syntax error at or near ":" at character 179
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bg_owner') THEN
ERROR:  syntax error at or near ":"
            CREATE ROLE bg_owner
              WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
LINE 6:       PASSWORD :'DB_PASSWORD';
                       ^
```

The role is never created. Downstream (e.g. an entrypoint that
connects as `bg_owner` to run `mix ecto.migrate`) times out with
`bg_owner role never became available; aborting`.

### Why `psql -v KEY=VALUE` is not enough

`psql -v KEY=VALUE` (or `--variable=KEY=VALUE`) only registers the
variable with psql's *interactive* parser. Inside a multi-statement
`DO $$ … $$` block, the entire text is sent to the Postgres server
verbatim — the server has no concept of `:KEY`, only `:name` which
expects a `PREPARE`-style bind parameter. The `:'KEY'` colon-quote
form is a psql-side substitution; it's parsed and replaced with the
variable's value BEFORE the SQL hits the server, but ONLY at the
top-level statement level. Inside a `DO` block the substitution
phase never runs and the server sees raw `:'KEY'`.

This isn't a Mix/Ecto problem — it's plain psql semantics. A future
Phoenix self-hoster will hit it again the moment they need to
create roles dynamically from a `docker-entrypoint-initdb.d/`
script.

### Working fix — preferred: top-level `SELECT format(... %L, :'VAR') \gexec`

Build the SQL at the top-level psql parser using `format(... %L, ...)`
to literal-escape the password, then send the generated SQL back to
the server with `\gexec`. The `WHERE NOT EXISTS (...)` guard makes
the shape idempotent on re-run:

```sql
SELECT format(
    'CREATE ROLE bg_owner WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD %L',
    :'DB_PASSWORD'
  )
  WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bg_owner')
\gexec
```

Why this is safe:

1. `:'DB_PASSWORD'` resolves at the top-level psql parser (outside
   the `DO` block), so the variable substitution runs.
2. `format(... %L, value)` literal-escapes the password value
   (single-quote doubling, backslash safety), so the generated SQL
   is injection-safe even when the password contains quotes or
   backslashes. `%L` is the format spec for "literal-escape as a
   SQL string literal".
3. `\gexec` sends the generated SQL back to the server for execution.
4. The `WHERE NOT EXISTS (...)` guard preserves the original
   idempotency — the `format` expression evaluates to NULL on a
   re-run (no row to format), so no SQL is generated and the
   exists check is a no-op.

The whole construction lives inside the shell heredoc:

```bash
psql \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  --variable=ON_ERROR_STOP=1 \
  --variable=DB_PASSWORD="$DB_PASSWORD" \
  <<'SQL'

SELECT format(
    'CREATE ROLE bg_owner WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD %L',
    :'DB_PASSWORD'
  )
  WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bg_owner')
\gexec

-- (repeat for bg_app, bg_readonly)

SQL
```

This is the canonical safe shape. Use it for any new
`/docker-entrypoint-initdb.d/*.sh` script that creates roles
dynamically.

### Fallback — bash-layer substitution (when the SQL has to stay inside a `DO` block)

If you genuinely need the SQL inside a `DO` block (e.g. for a
looped multi-statement that bash can't easily express), substitute
the password in bash before the heredoc and use a sentinel token:

```bash
: "${DB_PASSWORD:?DB_PASSWORD required}"

# Escape the password for safe single-quoted SQL embedding:
# every ' becomes ''
escaped_pw=$(printf %s "$DB_PASSWORD" | sed "s/'/''/g")

sed "s/__BG_DB_PASSWORD__/'$escaped_pw'/g" <<'SQL' | \
  psql --username "$POSTGRES_USER" \
       --dbname "$POSTGRES_DB" \
       --variable=ON_ERROR_STOP=1

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bg_owner') THEN
    CREATE ROLE bg_owner
      WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
      PASSWORD '__BG_DB_PASSWORD__';
  END IF;
END
$$;

SQL
```

Printf variant (single statement):

```bash
printf '%s\n' "DO \$\$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bg_owner') THEN CREATE ROLE bg_owner WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD '$escaped_pw'; END IF; END \$\$;" \
  | psql --username "$POSTGRES_USER" \
         --dbname "$POSTGRES_DB" \
         --variable=ON_ERROR_STOP=1
```

The bash-side `sed`/`printf` is risky in two ways: (a) the password
leaks into shell history if the script is run interactively, and (b)
the bash escaping of `'`, `\\`, and shell metacharacters is fragile.
The `format + \gexec` shape above avoids both — prefer it.

### Things that do NOT work

- **`current_setting('app.db_password')` in PL/pgSQL** — there's no
  session-level parameter for arbitrary application values; you can
  set a `SET LOCAL` variable but it's bound to the transaction and
  the `DO` block runs in its own implicit transaction.
- **`EXECUTE format('... %L ...')` inside a `DO` block** — the
  value still has to reach the server; the `format` function runs
  on the server side against an empty `:'DB_PASSWORD'`. UNLESS the
  value rides in via `\set` (psql REPL only) or via the `format +
  \gexec` pattern above.
- **`\set DB_PASSWORD 'foo'` followed by `:DB_PASSWORD`** — the
  psql `\set` substitution does work, but only inside psql's REPL,
  not inside a heredoc piped to `psql -c`. And `--variable=` and
  `-v` are NOT the same as `\set`.

### Worked example

Bug 7 in blackgem Task 1.7.2 (2026-08-04): the prod-mode Docker
build succeeded, the `db` container came up healthy, the `app`
entrypoint timed out waiting for `bg_owner`, the Postgres init logs
showed `syntax error at or near ":"`. The fix is the `format +
\gexec` pattern above. The fix shipped as commit `40f3cd0` and a
regression test in `apps/bg_core/test/bg/ops/init_sh_runtime_test.exs`
walks the heredoc with a DO-block depth counter and pins both that
no `PASSWORD :'DB_PASSWORD'` literal lives inside any `DO $$ ... $$`
block AND that the safe `format(... %L, :'DB_PASSWORD')` shape is
present.

### Regression test pattern (parse-only, no execution)

The test mirrors the production setup at the file level — read the
heredoc body, walk it with a DO-block depth counter, and assert:

1. No `PASSWORD :'DB_PASSWORD'` literal lives inside any
   `DO $$ ... $$` block.
2. The safe `SELECT format(... %L, :'DB_PASSWORD') ... \gexec`
   shape is present at the top level.

```elixir
test "Bug 7 — no PASSWORD :'DB_PASSWORD' substitution inside DO $$ ... $$ blocks" do
  body = heredoc_body()
  refute password_interp_inside_dollar_block?(body), "..."
end

test "Bug 7 — DB_PASSWORD is interpolated via top-level parser (format %L or \\set)" do
  body = heredoc_body()
  has_safe_shape =
    body =~ ~r/SELECT\s+format\([^)]*%L[^)]*:['"]?DB_PASSWORD/i or
      body =~ ~r/\\set\s+\w+\s+:'?DB_PASSWORD/i or
        body =~ ~r/format\(['"]CREATE ROLE[^']*%L/ims
  assert has_safe_shape, "..."
end
```

The `password_interp_inside_dollar_block?/1` helper walks the body
line-by-line, tracking `DO $$` opens and `$$;` closes. The test
must produce RED against the buggy heredoc and GREEN against the
fixed one — that's the verify-by-revert protocol.

---

## See also

- `references/phoenix-1.8-audit-patterns.md` — the umbrella
  bug-class catalogue that this file complements (those are
  application-level; these three are dep-graph and
  bootstrap-script level).
- `references/ecto-migrations-phased-rollouts.md` — covers related
  topic (the `MIGRATE_URL` plumbing that runs AFTER init.sh
  succeeds).

---

## 4. `docker compose` env-var forwarding must match every shell
consumer (Bug 8 — collected 2026-08-05)

### Symptom

`docker-entrypoint.sh` probes `bg_owner` readiness with:

```bash
PGPASSWORD="${DB_PASSWORD:-}" psql \
  --host="$DB_HOST" --port="$DB_PORT" \
  --username=bg_owner --dbname=blackgem \
  --no-align --tuples-only --command="SELECT 1"
```

The `app` service in `docker-compose.yml` sets `DATABASE_URL` and
`MIGRATE_URL` (which expand `${DB_PASSWORD}` *inside the URL
string*), but does NOT set a standalone `DB_PASSWORD:` env var. So
the probe runs with `PGPASSWORD=""` — empty password — fails md5
auth, exhausts the 60-iteration wait loop, and aborts with
`bg_owner role never became available; aborting`. The walkthrough
reproduces this on a fresh DB every time.

### Root cause

docker-compose env-var substitution is positional: every `${VAR}`
in `docker-compose.yml` is replaced by the host env var of the
same name at compose-time. A line like
`DATABASE_URL: ecto://bg_app:${DB_PASSWORD}@db:5432/blackgem`
expands `${DB_PASSWORD}` inside the URL string and produces a
correct URL, but it does **not** propagate `DB_PASSWORD` as a
standalone env var into the container's process env. Any shell
process inside the container that reads `$DB_PASSWORD` directly
sees an empty string.

### Working fix — add the standalone env var

In `docker-compose.yml`'s `app:` `environment:` block, add:

```yaml
environment:
  DATABASE_URL: ecto://bg_app:${DB_PASSWORD}@db:5432/blackgem
  MIGRATE_URL: ecto://bg_owner:${DB_PASSWORD}@db:5432/blackgem
  # Bug 8 fix: docker-entrypoint.sh probes bg_owner readiness with
  # `PGPASSWORD="${DB_PASSWORD:-}" psql ...`. DATABASE_URL/MIGRATE_URL
  # above expand ${DB_PASSWORD} *inside the URL string* — that part is
  # fine — but the probe reads $DB_PASSWORD directly, so we need a
  # standalone env var forwarding it.
  DB_PASSWORD: ${DB_PASSWORD}
```

Add the line even when the URL already has the password baked in.
Same `compose-env.sh` source file the host runs (which exports
`DB_PASSWORD`) satisfies both the URL expansion and the
standalone-var path.

### Regression test (parse-only, no execution)

In `apps/bg_core/test/bg/ops/docker_compose_test.exs`, assert the
app service's `environment:` block contains the line
`DB_PASSWORD: ${DB_PASSWORD}`:

```elixir
test "app service forwards DB_PASSWORD as a standalone env var (Bug 8)" do
  yaml = File.read!(@compose_path)
  app_block = extract_service_block(yaml, "app")
  assert app_block =~ ~r/^\s*DB_PASSWORD:\s*\$\{DB_PASSWORD\}/m,
         "app service must include `DB_PASSWORD: ${DB_PASSWORD}` so the " <>
         "entrypoint's `PGPASSWORD=\"${DB_PASSWORD:-}\" psql ...` probe can " <>
         "authenticate as bg_owner"
end
```

Run the verify-by-revert protocol: revert the YAML line, test goes
RED; restore, test goes GREEN. Confirmed 2026-08-05 on blackgem
Task 1.7.3.

---

## 5. Append-only DDL guards on migration-owned tables
(Bug 9 — collected 2026-08-05)

### Symptom

`priv/repo/init.sh` (mounted into Postgres' `initdb.d/` as a bash
wrapper) ends with explicit REVOKEs to enforce the append-only
invariant on `activity_logs` and `webhook_deliveries`:

```sql
REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER
  ON TABLE public.activity_logs FROM bg_app;
REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER
  ON TABLE public.webhook_deliveries FROM bg_app;
```

On a fresh DB, the two tables do NOT exist when init.sh runs (they
are created by migrations `20260615000020_create_activity_logs.exs`
and `20260615000021_create_webhooks_and_deliveries.exs`, which
run AFTER init.sh completes). The bare top-level REVOKEs raise
`ERROR: relation "activity_logs" does not exist`, the script
aborts under `set -euo pipefail`, and the Postgres data-dir init
fails before `bg_owner` is even available.

### Why the earlier `DO` loop doesn't save us

The script has an earlier `DO $$ ... $$` block (around lines
165-200) that loops over `pg_class` to grant per-table
permissions, and it correctly skips tables that don't exist yet.
The trailing unconditional REVOKEs do NOT — they are bare SQL
statements, not wrapped in a `DO` block, so there is no
existence-check before the DDL runs.

### Working fix — wrap in a `DO` block with `to_regclass` guard

```sql
DO $$
BEGIN
  IF to_regclass('public.activity_logs') IS NOT NULL THEN
    REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER
      ON TABLE public.activity_logs FROM bg_app;
  END IF;
  IF to_regclass('public.webhook_deliveries') IS NOT NULL THEN
    REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER
      ON TABLE public.webhook_deliveries FROM bg_app;
  END IF;
END
$$;
```

`to_regclass('public.<table>')` returns NULL when the relation
doesn't exist; the IF guard short-circuits and the REVOKE is
skipped. On a partially-migrated DB or after migrations run, the
guard sees a non-NULL `regclass` and the REVOKE fires.

### Regression test (parse-only, no execution)

In `apps/bg_core/test/bg/ops/init_sh_runtime_test.exs`, assert
both `to_regclass('public.activity_logs')` and
`to_regclass('public.webhook_deliveries')` strings appear in the
heredoc body:

```elixir
test "Bug 9 — append-only REVOKE is wrapped in to_regclass guard" do
  body = heredoc_body()

  assert body =~ ~r/to_regclass\(\s*'public\.activity_logs'\s*\)/,
         "init.sh must guard the activity_logs REVOKE with " <>
         "`to_regclass('public.activity_logs') IS NOT NULL`"

  assert body =~ ~r/to_regclass\(\s*'public\.webhook_deliveries'\s*\)/,
         "init.sh must guard the webhook_deliveries REVOKE with " <>
         "`to_regclass('public.webhook_deliveries') IS NOT NULL`"
end
```

The grep test is tight: replacing either `to_regclass(...)` with a
bare `REVOKE ... ON TABLE ...` trips it. Confirmed 2026-08-05 on
blackgem Task 1.7.3.
