# This box: Elixir / BEAM toolchain setup

## The PATH problem, and how it is solved here

`~/.asdf/shims` (and the `asdf` binary itself) are only added to `PATH` in
**interactive** shells, via `~/.bashrc`. A non-interactive shell — which is
what the agent's `terminal` tool runs — therefore could not see `mix`,
`elixir` or `erl`, and every fresh session hit `elixir: command not found`.

**Solved by shims in `~/.local/bin/`** (which IS on the agent's `PATH`):

- `~/.local/bin/elixir`
- `~/.local/bin/mix`

Each is a two-line bash wrapper that puts the asdf shims on `PATH` itself,
sets `ELIXIR_ERL_OPTIONS="+fnu"` (UTF-8 name encoding, so the VM does not
warn), and then `exec`s the real asdf shim:

```bash
#!/usr/bin/env bash
export PATH="$HOME/.asdf/shims:/usr/local/bin:$PATH"
export ELIXIR_ERL_OPTIONS="+fnu"
exec "$HOME/.asdf/shims/elixir" "$@"
```

**So: do not export asdf's PATH yourself.** It is already handled. If `which
mix` returns something under `~/.local/bin`, the toolchain is fine and you
should not "fix" it — adding a second `PATH` export just creates two
resolutions for the same binary.

Verify with:

```bash
which mix          # -> ~/.local/bin/mix
mix --version
```

## asdf itself

`asdf` lives at `~/.asdf/bin/asdf`. It is NOT on the agent's non-interactive
`PATH`; call it by absolute path:

```bash
~/.asdf/bin/asdf current
~/.asdf/bin/asdf list
```

`asdf current` reads the repo's `.tool-versions` and switches automatically.
If a version listed there is not installed, run
`~/.asdf/bin/asdf install <tool> <version>` before doing anything else with
that project.

## elixir-ls

`elixir-ls` is installed as an asdf plugin (`~/.asdf/shims/elixir-ls`).
Pin it per repo with `asdf set -p elixir-ls <version>`, which writes to
`.tool-versions` — do that in the project, not globally.

## Gotcha: `mix` from the wrong directory

A Phoenix umbrella's root `mix.exs` owns the deps for every child app. Run
`mix` from the **root** of the umbrella, not from inside `apps/<child>`.
Running from the child app's directory resolves a different (usually
missing) dependency set and fails with a confusing "function
`Mix.Tasks.Deps.Loadpaths` ... undefined" style error.

## Gotcha: `mix precommit` is the gate

In blackgem_v2 the gate is `mix precommit`, not plain `mix test`. It runs
format checks, Credo, dialyzer and the full test suite. If it comes back
RED, read `references/precommit-attribution.md` before deciding the change
is at fault — the recipe is to re-run the same seed on the base branch and
diff the failure lists.
