# Publishing a signed container image

Depth for the "publish this image to a registry with a signature"
workflow. Complements the SKILL.md's Image management section, which
covers building and pushing locally.

---

## 1. Verify the registry target EXISTS before writing the workflow

A release workflow that pushes to a path nobody owns fails at the
worst moment — after the tag is cut. Check the target first:

```bash
# Is it an org or a user? The API paths differ.
curl -s -o /dev/null -w "org: %{http_code}\n" https://api.github.com/orgs/<org>
curl -s -o /dev/null -w "user: %{http_code}\n" https://api.github.com/users/<user>
curl -s https://api.github.com/users/<user> | grep '"type"'
```

`404` means private-or-missing — distinguish with the other endpoint
before concluding. A `User` account cannot own an org-namespaced
package path.

**The registry path must be consistent across every file that names
it.** A release usually touches several: the compose file, the
install guide, the design doc, the build-sequence row. When they
disagree, the majority is not automatically right — check which one
matches the actual repo namespace and fix the others to match.

**Local build tags are not registry paths.** `image: myapp:${TAG}` in
a compose file is a *local daemon name*; `ghcr.io/org/app:${TAG}` is
a registry path. Only the latter needs to agree with the publish
target. Renaming the local tag is a breaking change for anyone with
the image cached locally, and buys nothing.

## 2. Only pass build-args the Dockerfile declares

```bash
grep -n '^ARG ' Dockerfile
```

Docker **silently ignores** a build-arg the Dockerfile does not
declare. Passing `build-args: BUILD_SHA=...` when no matching `ARG`
exists produces a green build and an image where the value is simply
absent — a false promise that the metadata reached the app.

If the value needs to reach the image, either declare the `ARG` (and
`ENV` it, or consume it in a `LABEL`) or carry it in the OCI labels
the build tooling sets. State plainly in the workflow which one you
did.

## 3. A pinned digest may be an OCI index (multi-arch) or a single manifest

Before promising a multi-platform build, confirm the pinned digest
resolves to an index carrying every platform you claim:

```bash
docker buildx imagetools inspect <image>@sha256:<digest>
```

Look for a `Platform:` line per architecture. An index digest is the
same for all platforms — which is why one pin serves a multi-arch
build — while a single-manifest digest pins one platform and fails
the others. `docker manifest inspect` failing on a digest is not
proof of a bad pin; use `imagetools inspect`.

## 4. Sign AND verify in the same workflow

Keyless signing (OIDC + Rekor) needs no stored private key, so there
is nothing to rotate or leak. The signing identity is the workflow
itself:

```yaml
permissions:
  contents: read
  packages: write
  id-token: write      # required for keyless signing
```

The **verify step is what makes the release trustworthy** — a workflow
that signs but never verifies can ship an image nobody can verify:

```bash
cosign sign --yes "$IMAGE:$VERSION" \
  --certificate-identity-regexp="^https://github\.com/OWNER/REPO/\.github/workflows/release\.yaml@refs/tags/v.*$" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com"

cosign verify "$IMAGE:$VERSION" \
  --certificate-identity-regexp="..." \
  --certificate-oidc-issuer="..." \
  --verbose
```

The identity regexp pins three things: the repo, the workflow file,
and the tag ref. A verifier needs those plus the OIDC issuer — no
public key to distribute. Publish that exact verify command in the
release notes; a signature nobody can reproduce is not a signature.

Verify the `latest` alias too — it is a second tag pointing at the
same digest and it needs the same guarantee.

## 5. Tagging and pushing are one-way doors — prepare, don't execute

Cutting a release tag and pushing to a registry are **not reversible**
in any practical sense. When the credentials aren't on this host, or
the user hasn't chosen the version, prepare the artifacts and leave
the tag alone:

- Write the workflow, the changelog, the label metadata.
- Verify the release artifact builds and boots.
- Report what is ready and what the user must run.

Do not create the tag speculatively. "Pending the user's call" in the
plan means pending, not implied.

## 6. Every claim in release notes is a claim — verify it against source

Release notes are customer-facing assertions about what shipped. Each
one gets checked against the artifact it describes:

| Claim | Check against |
|---|---|
| "N findings fixed" | the engagement report's disposition table — note findings that were *deliberately* left unfixed |
| "N tests passing" | a live gate run, not a plan's estimate |
| "image is published at X" | the registry API, not the compose comment |
| "feature Y works" | the code that ships it |

Security findings are the easiest to overstate: a report that says
"two exploitable findings fixed, two MEDIUM observations left unfixed
by design" must not become "all findings fixed." Quote the
disposition, including what was intentionally not done and why.
