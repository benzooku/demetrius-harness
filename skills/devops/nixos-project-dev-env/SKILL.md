---
name: nixos-project-dev-env
description: "Stand up a project dev env on the NixOS <laptop>."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [nixos, dev-env, postgres, elixir, playwright, thinkpad, e2e]
---

# Standing up a project dev env on the NixOS <laptop>

Class of work: take a project's own setup document (DEVELOPING.md,
INSTALL.md, README), diff it against what the host actually has, close
the gap declaratively in the Nix flake, then **prove** the environment
works end to end.

Trigger this skill when the request is to set up, provision, repair, or
verify a development environment on the <laptop> — Postgres, the
Elixir/Erlang toolchain, assets, a Playwright browser, "make the app
run locally", or "does this box still work".

The host is `<host>`, reached over SSH (`ben@<tailnet-ip>`). Its flake
lives at `~/nixos` (a git repo, branch `master`); deploy with:

```bash
cd ~/nixos
printf '%s\n' "$SUDO_PW" | sudo -S nixos-rebuild switch --flake ~/nixos#main
```

Git identity in that repo is `Your Name <you@example.com>` — pass
it explicitly per commit (`git -c user.name=... -c user.email=...`)
because the shell default drifts.

## Procedure

1. **Read the project's setup doc first.** It is the spec, not a
   suggestion. Every command in it is a claim to verify.
2. **Inventory the host against the doc.** What is already installed,
   at what version, versus what the doc assumes. The gap list is the
   work item. Check the toolchain version explicitly
   (`elixir -v`, `psql --version`) — a satisfying-looking version
   string is not the version the doc names.
3. **Decide gap-by-gap: environment or repository?** Some failures are
   the host, some are the project's own tooling being internally
   inconsistent. See "Env gap vs repo bug" below — deciding this wrong
   sends you to fix the wrong thing.
4. **Write the fix as Nix, not as shell commands.** A package
   installed by hand is gone on the next rebuild. Postgres config,
   the browser binary, and the toolchain all belong in the flake.
5. **Rebuild.** One `nixos-rebuild switch`. Verify the *outcome*, not
   the command's exit code: `systemctl is-active postgresql`,
   `pg_isready -h localhost -p 5432`, `elixir -v`.
6. **Provision the repo.** `mix deps.get` → `mix compile` →
   `mix ecto.create` → `mix ecto.migrate` → `mix assets.setup` →
   `mix assets.build`. Run each one; do not chain them and assume the
   chain passed.
7. **Prove the app boots.** Start it, then `curl` every endpoint and
   assert the status codes. A process that stayed alive is not proof
   it serves.
8. **Run the project's gate**, not just the tests — the gate is what
   CI runs and it catches compile warnings and lint that a bare test
   run misses.
9. **Run any E2E suite separately.** It is usually excluded from the
   gate and needs its own server plus browser setup. See
   `references/phoenix-playwright-e2e.md`.
10. **Update the project's setup doc with every finding that differs
    from it** (see "Correct the doc you worked from"). Commit and push.

## Always-on rules

- **Verify each claim before writing it into the doc.** A doc
  correction is only worth anything if it is TRUE. Test the
  alternative explanation before recording it — a version difference
  that you assumed breaks the build may build fine, and publishing
  that guess sends the next person down a dead end.
- **Say which is env and which is repo.** When a task surfaces defects
  in the project's own test harness, name them as repo defects and
  record them where the next session will read them. Do not
  half-fix a harness you were not asked to fix, and do not report an
  env problem as if it were a code problem.
- **Correct the doc you worked from.** If the project's setup doc was
  wrong or incomplete, the deliverable includes the corrected doc.
  Write findings that differ from it, with the corrected claim stated
  plainly.
- **Apply the edits first, verify once.** When the request is "implement
  it now", stop re-reading and start writing: make every file change,
  then run one verification pass over the whole result. Repeatedly
  re-checking one file between edits reads as stalling and costs more
  wall-clock than the verification was worth.
- **Batch the rebuild.** A `nixos-rebuild switch` takes minutes. Make
  every `home/packages.nix` change in one edit, then rebuild once.
- **Land the work before you lose the host.** When the target machine
  may disconnect, commit and push the artifacts from a second clone or
  a worktree instead of holding them in a temp directory on the box
  that is about to sleep. Unpushed work on a sleeping laptop is lost
  work.
- **Write the commit message to a file, then `git commit -F <file>`.**
  A heredoc piped through `ssh host '...'` breaks on the first
  apostrophe in the message - the remote shell then executes the rest
  of your message as local commands. `scp` the message file over, and
  `git commit --amend -F <file>` to fix a message that got mangled.
- **Leave the host as you found it, minus the fix.** Stop the servers
  you started, remove scratch dirs, leave the working tree clean.

## Env gap vs repo bug

A setup task surfaces failures of two kinds, and they call for opposite
responses.

- **Env gap** — the host is missing or misconfigured something. Fix it
  in the flake, rebuild, re-verify.
- **Repo bug** — the project's own tooling contradicts itself: a
  harness writes its artifact to one path while the consumer reads
  another, or a producer emits keys the consumer's type does not
  declare. No amount of host configuration fixes this. Record it as a
  repo defect, name both sides of the contradiction, and park it.

The tell for a repo bug: the producer and the consumer disagree with
each other, and neither side is wrong about the world — they are just
wrong about each other. When you find one, do not "work around it" by
hand-editing artifacts to make the suite pass; that hides the defect
and leaves the next session with a suite that passes for no reason.

## Pitfalls

- **`mix ecto.drop` is MIX_ENV-sensitive.** Without `MIX_ENV=test` it
  drops the **dev** database. If you meant the test database you just
  destroyed your dev data (and left the pollution you meant to remove
  in place). Write the env explicitly:
  `MIX_ENV=test mix ecto.drop && MIX_ENV=test mix ecto.create && MIX_ENV=test mix ecto.migrate`.
  A reset that appears to "not work" (the rows are still there) is
  this, not a failed drop.
- **The unversioned `elixir` package is a minor version behind
  `elixir_1_19`.** Every app's `mix.exs` says `elixir: "~> 1.15"`, so
  the old one satisfies the constraint and compiles. This is a
  **parity** difference against the project's `.tool-versions`, not a
  breakage — pick `beamPackages.elixir_1_19` +
  `beam28Packages.erlang` so your box matches the pin, but do not
  describe it as required to build.
- **`mix deps.get` creates rebar3 on demand.** nixpkgs' Elixir ships
  no rebar3, but the dependency that needs one triggers
  `mix local.rebar` itself. You only hit the hard error if you
  compile in a shell that never ran `deps.get`.
- **A seeded or E2E-run database poisons the next gate run.** Rows the
  harness committed outside the sandbox survive in the test database
  and break count-based assertions in unrelated apps. A "regression"
  that only appears after you ran the E2E suite is contamination, not
  a code defect — reset the test DB and re-run before believing it.
- **`ensureDatabases` creates empty databases.** It does not run
  migrations. The tables still need `mix ecto.migrate`.
- **Pin the Postgres version explicitly.** Unpinned, NixOS picks the
  version for the host's `system.stateVersion`, which can be a major
  jump above the version the project targets. Pin it to match CI.
- **Playwright resolves `channel: "chrome"` by absolute path, not
  `$PATH`.** On Linux the first path it probes is
  `/opt/google/chrome/chrome`. A browser on `$PATH` is invisible to
  it. The symlink must target the nix **wrapper script**
  (`bin/google-chrome-stable`), not the raw store binary — the raw
  binary cannot find its own `.pak`/`.so` files and dies on launch.
- **A `mix` command run while something else is using the same build
  directory corrupts it.** Half-replaced beams produce errors in
  files the change never touched.

## Templates

- `templates/postgresql.nix` — Postgres module with loopback trust
  auth, declared databases, and an explicit version pin.
- `templates/chrome-playwright.nix` — Chrome staged where Playwright's
  `chrome` channel actually looks for it.

## References

- `references/phoenix-playwright-e2e.md` — Phoenix LiveView E2E
  specifics: the test-server flag, the origin check, the seed-file
  handoff, and the browser/ffmpeg prerequisites.

## Related

- `nixos-neovim-thinkpad` — the same host, editor setup.
- `nixos-nm-iwd-8021x` — the same host, WiFi.
- `blackgem-dispatch-verify` — the blackgem verification ladder and
  its database-partition rules.
