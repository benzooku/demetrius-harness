# INSTALL.md pin — `Bg.Ops.InstallMdTest` recipe

`apps/bg_core/test/bg/ops/install_md_test.exs` is a regex-pin test that
locks the **shape** of the customer-facing install guide. It runs in ~0.03s
in isolation; check it before any INSTALL.md edit, and re-check after.

## What the test pins

```elixir
# From apps/bg_core/test/bg/ops/install_md_test.exs
test "INSTALL.md exists with the Quickstart block and references docker compose up" do
  assert install =~ ~r/## Quickstart/
  assert install =~ "docker compose up"
end

test "all four required sections (Install / Upgrades / Backups / Restore) are present" do
  for heading <- ~w(Install Upgrades Backups Restore) do
    assert install =~ ~r/^## #{heading}\b/im
  end
end

test "Backups + Restore sections describe the actual ops procedure" do
  backups = extract_section(install, "Backups")
  restore = extract_section(install, "Restore")
  assert backups =~ "backup" or backups =~ "pg_dump"
  assert restore =~ "pg_restore" or restore =~ "mix bg.org.import"
end
```

Six pin points total:

1. `INSTALL.md` exists at repo root (referenced by README.md).
2. `## Quickstart` heading exists.
3. Literal string `docker compose up` appears somewhere in INSTALL.md.
4. `## Install`, `## Upgrades`, `## Backups`, `## Restore` all appear as
   level-2 headings.
5. `## Backups` body includes the word `backup` OR `pg_dump`.
6. `## Restore` body includes `pg_restore` OR `mix bg.org.import`.

## Running just this test

```bash
cd ~/repos/blackgem_v2
export PATH="$HOME/.asdf/shims:$PATH"
mix test apps/bg_core/test/bg/ops/install_md_test.exs --seed 0
# Expected: 3 tests, 0 failures
```

The full `mix precommit --seed 0` covers this but takes 30+ seconds. Use
the isolated run during edits.

## When you're touching INSTALL.md

Three-arm pattern from Task 4.9 (FW-048 fix) — when the change is a
**workflow contract** that affects the Quickstart (e.g. "always rebuild
the image before bringing the stack up"):

1. **Edit the Quickstart block** to bake the new step ABOVE the existing
   `docker compose up` line. Add a 2-4 line comment block above the new
   command referencing the FW entry (e.g. "see FW-048 + testing-pass § 1.0
   for why this matters").

2. **Add a small bash helper** at `bin/<name>` (5-7 lines, `chmod +x`,
   `bash -n` clean) that wraps the new step + the existing `up -d` flow.
   This is the dev-loop ergonomic win — it removes the "did I remember
   to rebuild?" cognitive load.

3. **Deliberately NOT touch the test pin.** The test pins the customer
   path's shape; the fix lives in (a) the docs (so customers see the new
   step documented) and (b) the helper (so devs don't have to remember
   it). The test stays GREEN by construction because none of its six pin
   points are touched.

## Editing other INSTALL.md sections

If you only need to add a note to § 1.2 / § 2.1 / § 2.2 (e.g. "if you have
edited `apps/*` since the last build, run `docker compose build --no-cache`
first"), just add a 1-line comment block. No helper script needed for
non-customer-path sections; the helper is only for the dev-loop Quickstart.

If the section you're adding the note to doesn't have a `docker compose up
-d` line in the first place (Task 4.9 lesson: § 1.1 had only a heading, no
body), **don't manufacture one** to satisfy the "5 sites" deliverable. The
deliverable is "note next to each existing line", not "5 notes". Surface
the deviation bullet in the FW entry's `## Resolution` and proceed.

## Adding new sections to INSTALL.md

If a new top-level section is needed (e.g. `## Plugins`, `## Observability`,
`## Troubleshooting`), the install_md_test only pins the four existing
sections — adding a 5th is fine. BUT the design source-of-truth at
`design/v2/11-SELF-HOSTING.md` enumerates which sections are customer-facing;
adding a new top-level section requires updating that doc + the design-doc
index in the spine's `## Design-doc index` block.

## When the test goes RED

In order of likelihood:

1. **Heading renumber**: somebody renamed `## Install` to `## 1. Install`
   (the regex `^## #{name}\b` doesn't match `## 1. Install`). Revert
   numbering or update the test to `~r/^##\s+#{name}\b/`.
2. **Body content drift**: a § Backups rewrite removed the `backup` or
   `pg_dump` keyword. Re-add it or update the test to allow the new
   keyword.
3. **Heading deletion**: a section was removed. Confirm with the design
   source-of-truth, then either restore or update the test's expected
   list.

NEVER just relax the test to make it green. The pin is load-bearing for
the customer docs contract — see the "ops-tests pin doc shape" pitfall in
`task-dispatch/SKILL.md`.