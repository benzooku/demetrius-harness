# The release half — cutting v2.0.0

Depth for the Task 4.6.x RELEASE half on blackgem_v2: the cosign
workflow, the CHANGELOG, and the two one-way doors the agent must not
cross alone.

---

## What already existed when this task started

Do NOT rebuild these — verify they are present and move on:

- `releases:` blocks in `mix.exs` (umbrella root) + all four app
  `mix.exs` files (`bg_core`, `bg_web`, `bg_api`, `bg_admin`).
- `rel/env.sh`, `rel/env.bat`, `rel/vm.args.eex`.
- The Dockerfile's release-stage swap: `COPY --from=builder
  /app/_build/prod/rel/blackgem_v2 /app` + `ENTRYPOINT
  ["/usr/local/bin/docker-entrypoint.sh"]` + `CMD ["/app/bin/blackgem_v2",
  "start"]`.
- `MIX_ENV=prod mix release` builds clean and produces
  `_build/prod/blackgem_v2-2.0.0.tar.gz`.

**The repo had NO `.github/` directory at all** — no CI of any kind, not
just no release workflow. That is the actual gap, and it is why
"add a cosign workflow" means "add CI".

## The GHCR path — verify the target exists FIRST

Three files disagreed about the image path, and the most-repeated one
was wrong:

| Source | Path |
|---|---|
| `design/v2/09-BUILD-SEQUENCE.md` row 4.6.x | `ghcr.io/your-handle/blackgem_v2` |
| `docker-compose.yml` (commented line) | `ghcr.io/blackgem/suite` |
| `INSTALL.md` | `ghcr.io/blackgem/suite:v2.1.0` |
| `design/v2/11-SELF-HOSTING.md` | `ghcr.io/blackgem/suite` |

The majority pointed at a GitHub **org that does not exist**:

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://api.github.com/orgs/blackgem   # 404
curl -s https://api.github.com/users/your-handle | grep '"type"'                    # "User"
```

`your-handle` is a User, not an Org. So the image could never have been
pushed to `ghcr.io/blackgem/suite` — the release would have failed
after the tag was cut. The correct path is the source repo's own
namespace: `ghcr.io/your-handle/blackgem_v2`.

Fix ALL THREE (build-sequence row, compose comment, INSTALL.md,
11-SELF-HOSTING.md) to the verified path. The build-sequence row is
the spec source of truth — update it, don't just align the docs to it.

**Do NOT rename the local build tag.** `image: blackgem/suite:${SUITE_VERSION}`
in `docker-compose.yml` is a *local Docker daemon name*, not a registry
path. It never reaches a registry, so it does not need to match — and
renaming it breaks anyone with the image cached locally.

**`INSTALL.md` is test-pinned.** `Bg.Ops.InstallMdTest`
(`apps/bg_core/test/bg/ops/install_md_test.exs`) regex-pins the
`## Quickstart` / `## Install` / `## Upgrades` / `## Backups` /
`## Restore` headings, the literal `docker compose up`, and the
backup/restore command references. Editing the image path is fine;
renumbering or restructuring the headings is not. Regression lock:
`mix test apps/bg_core/test/bg/ops/install_md_test.exs --seed 0`.

## The two one-way doors — the agent does NOT cross them

1. **`git tag v2.0.0`** — irreversible in practice. The spine marked
   this task "pending the user's call". Prepare everything; let him cut
   the tag.
2. **Pushing to GHCR** — needs `gh auth login` (not authenticated on
   the dispatch host) and a registry token. The workflow runs on
   GitHub's runners after the tag lands, so the push is *triggered*,
   not performed locally.

Ship the workflow, the changelog, the path fix, and a verification
that the release artifact builds. Report the two commands the user runs.
Do not create the tag "to save a step".

## Workflow shape — sign AND verify

`.github/workflows/release.yaml`:

- Trigger: `push` on tags `v*.*.*`. Branch pushes never build a
  release image.
- Permissions: `contents: read`, `packages: write`,
  **`id-token: write`** (required for cosign keyless).
- Multi-arch `linux/amd64,linux/arm64`. The pinned base digest
  (`sha256:1cb25c0…`) is an OCI **index** carrying amd64 + arm64 +
  arm/v7 + 386 + ppc64le — verified with `docker buildx imagetools
  inspect` — so one digest serves a multi-platform build.
- `docker/build-push-action@v6` with OCI labels carrying the version,
  revision (build SHA), and created date.
- `sigstore/cosign-installer@v3`, then `cosign sign --yes` with
  `--certificate-identity-regexp` +
  `--certificate-oidc-issuer=https://token.actions.githubusercontent.com`.
- **Then `cosign verify` as its own step** — a release that cannot
  verify its own signature fails the job instead of shipping an
  unverifiable image. Verify the `latest` alias too.

**No `build-args:` block.** The Dockerfile declares exactly two ARGs
(`ELIXIR_VERSION`, `BG_DASHBOARD_ENABLED`). Docker silently ignores an
undeclared build-arg, so `BG_BUILD_SHA=...` would produce a green build
and an image where the SHA never arrived. The SHA rides in the OCI
labels instead — that is the honest surface, and `docker inspect` reads
it.

## CHANGELOG.md — every claim checked against its source

Repo-root `CHANGELOG.md` is the release-notes surface, following Keep a
Changelog + SemVer. It is SEPARATE from the in-app changelog at
`/changelog` (rendered from `apps/bg_web/priv/static/changelog/`,
generated by `mix changelog` from the commit log).

Derive the content from the phase close-outs in the spine + the closed
FW entries, not from memory. Two claims that needed correcting during
the drafting pass:

- **Pentest disposition.** The engagement report says two exploitable
  findings were fixed (a CRITICAL authz leak in org backup export, a
  HIGH SSRF in webhook URL registration) plus **two MEDIUM observations
  deliberately left unfixed** and one LOW. "All findings fixed" is
  false. Quote the disposition.
- **Unreleased section.** Entries already on `development` (FW-064
  markdown rendering, FW-065 wiki-links) are IN the v2.0.0 tag, not
  "Unreleased". The Unreleased section lists only work that is not on
  `development` yet.

Also: the release notes must not promise a package path that does not
exist. The verify command in the CHANGELOG has to be the command that
actually works against the path you publish to.

## The worktree pattern for a parallel branch

The release half was worked on while a subagent held another branch in
the same repo. Do NOT `git checkout` a second branch in the main
working tree — the subagent's commits would land on the wrong parent.

```bash
git worktree add -b phase/4.6.x-release-prep <scratch-path> development
```

**The `deps/` symlink is not gitignored.** `gitignore`'s `/deps/`
pattern matches directories; a symlink is not a directory to git, so
`git check-ignore -v deps` reports it unignored and a `git add -A`
would commit a symlink to an absolute path. Link it for the build,
then stage explicit paths (or remove the symlink) before committing.

## Verification before calling the half done

```bash
export PATH="$HOME/.asdf/shims:$HOME/.asdf/bin:$PATH"
mix precommit --seed 0              # GREEN, count unchanged
mix test apps/bg_core/test/bg/ops/install_md_test.exs --seed 0   # 3/0
python3 -c "import yaml; yaml.safe_load(open('docker-compose.yml'))"
python3 -c "import yaml; yaml.safe_load(open('.github/workflows/release.yaml'))"
MIX_ENV=prod mix release --overwrite   # exit 0
```
