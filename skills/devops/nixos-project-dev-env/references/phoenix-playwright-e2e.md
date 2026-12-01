# Phoenix + Playwright E2E: the parts that bite

Depth for step 9 of the dev-env procedure. These are the failure modes
that look like something else, and each one cost real time to
diagnose.

## The test server may start and bind nothing

A Phoenix `:test` config normally sets `server: false` on every
endpoint — correct for the ExUnit suite, which starts its own endpoint
supervisor. `mix phx.server` normally overrides that via
`Application.put_env(:phoenix, :serve_endpoints, true)`.

But if `config/runtime.exs` gates `server: true` behind an env var
(a common pattern for release boots), runtime config is evaluated
AFTER the compile-time config and wins. The server then starts, binds
nothing, and the symptom is a **hang**, not a config error:

```bash
PHX_SERVER=1 MIX_ENV=test mix phx.server   # <- the flag that actually works
curl -o /dev/null -w '%{http_code}\n' http://127.0.0.1:4100/   # 000 without it
```

`000` plus an EMPTY log file is the fingerprint: the process started,
the socket never did. Read the log before suspecting the app.

## The LiveView socket is origin-checked

Phoenix rejects a WebSocket whose `Origin` header does not match the
endpoint's configured `url: [host: ...]`. If the endpoint says
`localhost` and the browser navigates to `127.0.0.1`, the socket is
refused and the page never becomes interactive.

The symptom is every spec timing out in the same helper, at
`page.waitForLoadState("networkidle")`, with a 30 s timeout — which
reads as "the app is slow" rather than "the handshake was rejected".
Check the server log for the origin-mismatch message; it names both
sides.

**Rule: the browser's baseURL host must equal the endpoint's
`url: [host: ...]`.** They are not interchangeable just because they
resolve to the same machine.

## The browser is resolved by absolute path, not $PATH

`channel: "chrome"` tells Playwright to use the OS browser instead of
downloading a bundled Chromium. Playwright resolves that channel
against a **fixed list of absolute paths** — on Linux the first is
`/opt/google/chrome/chrome`. A browser on `$PATH` is invisible to it,
and the error names the path it wanted:

```
Chromium distribution 'chrome' is not found at /opt/google/chrome/chrome
```

See `templates/chrome-playwright.nix` for the Nix staging, including
why the link must target the wrapper script rather than the raw store
binary.

## Playwright needs its own ffmpeg

When the config records video (`video: "retain-on-failure"`), Playwright
uses a purpose-built ffmpeg it ships separately and will **not** fall
back to a system one:

```bash
cd e2e && npx playwright install ffmpeg
```

Without it every spec fails at `browserContext.newPage` with
`Executable doesn't exist at ~/.cache/ms-playwright/ffmpeg-*/ffmpeg-linux`,
which surfaces as a cascade of timeouts rather than an obvious
"missing dependency".

## The seed-file handoff is where producer/consumer bugs live

The common E2E shape: an ExUnit seam seeds the database and writes a
JSON file, then shells out to Playwright, which reads that file. Two
classes of defect live in that handoff, and both look like "the suite
is broken":

- **Path mismatch.** The seam computes its repo root from
  `__DIR__` and resolves to the wrong directory, so it writes the
  seed where Playwright does not look (or vice versa). Check the
  producer's path derivation against the consumer's
  `resolve(__dirname, "..", "..")` — a one-level difference in
  `../..` count is invisible until you print both paths.
- **Key-casing mismatch.** The seam emits snake_case JSON keys; the
  consumer's TypeScript type declares camelCase. Every field then
  reads as `undefined` and the specs silently fall back to their
  defaults, so the suite "runs" but asserts nothing real.

Neither is fixable from the host. Both are repo defects — see "Env gap
vs repo bug" in the parent skill.

## Diagnosing a red E2E suite: fix the env first, then judge the specs

Work in this order, and do not judge the specs until the environment
is proven good:

1. Browser launches (no "distribution not found").
2. ffmpeg present (no "Executable doesn't exist").
3. Server reachable on the expected port (no `000`).
4. WebSocket connects (no origin-mismatch in the server log).
5. Seed file found and its fields non-empty.

Only after 1-5 hold is a remaining spec failure a spec failure. Most
"the whole suite fails" reports are one of steps 1-5 wearing a
different hat — and a suite that fails at step 5 tells you nothing
about the specs, because none of them ran against real data.
