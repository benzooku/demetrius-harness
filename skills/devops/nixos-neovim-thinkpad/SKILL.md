---
name: nixos-neovim-thinkpad
description: Use when changing or debugging Neovim/LazyVim on the user's <host>.
version: 1
license: MIT
metadata:
  hermes:
    tags: [neovim, lazyvim, nixos, <host>]
    related_skills: []
---

# Neovim on the NixOS <laptop> (<host>)

## When to Use

- Changing or debugging the user's Neovim/LazyVim setup (options, plugins, LSP,
  formatters, indentation, colorscheme, keymaps).
- Answering questions about his editor config: read the LIVE config over SSH
  first (`~/nixos/home/nvim`), never answer from memory of a default setup.
- Plugin install failures, mason/nix-ld issues, format-on-save not firing.

Working setup: LazyVim **v16.0.1** (pinned), managed by Home-Manager from the
flake at `~/nixos`. Config source of truth is `~/nixos/home/nvim/`.

**`~/.config/nvim` is an out-of-store symlink into the working copy**
(`home.file.".config/nvim" = { source = config.lib.file.mkOutOfStoreSymlink
nvimConfigDir; recursive = false; }` in `home/nvim.nix`). The chain is
`~/.config/nvim` -> `<hash>-home-manager-files/.config/nvim` ->
`<hash>-hm_nvim` -> `~/nixos/home/nvim`.

**Consequence:** editing `~/nixos/home/nvim/...` takes effect IMMEDIATELY, no
rebuild needed. Verified: writing `return 7` into `lua/config/indent.lua` made
`vim.o.shiftwidth` read 7 on the next `nvim --headless` start.

A rebuild is only required when you change something **outside** that
directory - e.g. `home/packages.nix` (new binaries, JDK versions):

```bash
printf '%s\n' "$SUDO_PW" | sudo -S nixos-rebuild switch --flake ~/nixos#main
```

`~/.config/nvim/...` and `~/nixos/home/nvim/...` are the SAME files - the
symlink resolves into the worktree - so editing either works. Prefer the
worktree path: it is the git-tracked one and unambiguous.

Git identity in that repo is `Your Name <you@example.com>`.

## Reaching the <host>

The LAN address can be unreachable (host asleep or route not yet up) while the
tailnet address still answers. Try the tailnet IP first, fall back to LAN:

```bash
ssh ben@198.51.100.52   # tailnet
ssh ben@192.0.2.94 # LAN
```

## Working on the <host> over SSH

Everything runs through two shells - your local one and the remote one - so
quotes, apostrophes and newlines have to survive both.

- **Transfer file CONTENT with `scp`, never as a quoted heredoc.**
  `scp file ben@198.51.100.52:/path` is binary-safe. A heredoc piped
  through `ssh host '...'` is not: the outer single quotes are closed by
  the first apostrophe inside, and the remainder is executed on YOUR
  machine as local commands. Symptom: `bash: line 41: resolve,: command
  not found`, plus a file on the host that is truncated or missing.
- **Put the commit message in a file and `scp` it, then `git commit -F
  <file>`.** `git commit -F -` with a heredoc hits the same quoting trap,
  and one apostrophe in the message (e.g. "nvim-lint's") is enough to
  break it. If the message got mangled, `git commit --amend -F <file>`.
- **Force the committer identity on the command, do not trust the host
  config.** `git -c user.name="the user the user" -c user.email="you@example.com"
  commit -F <file>`, then confirm with
  `git log -1 --pretty=format:'%an <%ae>'`. A remote shell can carry a
  different identity than the local one, and silently rewriting drifted
  history is worse than stopping to ask.
- **Committing is not pushing.** Leave the commit local and offer the push
  unless pushing was part of the ask.
- **Verify what landed before building on it.** After writing a config
  file on the host, parse or grep it there: for XML,
  `python3 -c "import xml.dom.minidom; xml.dom.minidom.parse('...')"`.
  When a tool reports a parse error at a specific line and column in a
  file you just wrote, suspect the transfer before suspecting the tool.
- **Apply the edits first, verify once.** When the request is "implement
  it now", stop re-reading and start writing: make every file change,
  then run one verification pass over the whole result. Repeatedly
  re-checking one file between edits reads as stalling and costs more
  wall-clock than the verification was worth.
- **Batch the rebuild.** A `nixos-rebuild switch` takes minutes. Make
  every `home/packages.nix` change in one edit, then rebuild once.

## Config layout (verify with `ls ~/nixos/home/nvim/lua/config`)

- `lua/config/indent.lua` - returns the indent width as a number. Single
  source of truth for editor options, formatters and the checkstyle config.
- `lua/config/options.lua` - reads `config.indent` and applies
  `shiftwidth`/`tabstop`/`softtabstop`/`expandtab`.
- `lua/config/autocmds.lua` - `FileType` autocmd that re-applies the width
  per buffer, with an `overrides` table for filetypes whose formatter owns the
  style (Elixir/HEEx/Nix = 2 spaces, Go/Make = tabs).
- `lua/plugins/*.lua` - lualine, formatting, lsp, treesitter overrides.
- `lua/config/java.lua` - resolves the Nix store JDK and exports `JAVA_HOME`
  for JDTLS.
- `lua/plugins/linting.lua` - checkstyle through nvim-lint.
- `checkstyle/checkstyle-sheet1.xml` and `checkstyle/checkstyle-sheet2.xml` -
  the course's rulesets ("Prog Sheet 1" / "Prog Sheet 2"). The indentation
  width comes from a properties file that nvim writes from `config.indent`.
  `lua/plugins/linting.lua` points at the sheet currently being worked on.

See `references/indentation.md` for the full indentation model and
`references/java-toolchain.md` for the Java/Maven/JDTLS/checkstyle setup.

## Pitfall 1: Mason servers need nix-ld

Mason downloads plain Linux binaries linked against glibc. NixOS ships only a
stub loader, so they die with "Could not start dynamically linked executable".

- `programs.nix-ld.enable = true;` in `nix/configuration.nix` provides the loader.
- The module's `environment.sessionVariables` (`NIX_LD`, `NIX_LD_LIBRARY_PATH`)
  only apply to **new logins**. A running Hyprland session does not have them.
  Set them again in `init.lua` via `vim.env` so servers start there too.
- The `/lib64/ld-linux-x86-64.so.2` symlink is applied by
  `systemd-tmpfiles-resetup.service` during the switch - **no reboot needed**.
- Verify with a real binary, not just the symlink:
  `~/.local/share/nvim/mason/packages/alejandra/bin/alejandra --version`

## Pitfall 2: Mason installs nothing in headless mode

mason-lspconfig v2 skips `ensure_installed` when `platform.is_headless`. The
LSP servers are therefore never installed by a `nvim --headless` run.

Install them in a real (tmux/pty) session, or drive the registry API yourself.
Do **not** call `pkg:install()` while LazyVim's own mason-lspconfig sync is in
flight - that errors with "Package is already installing".

## Pitfall 3: conform must not be lazy

LazyVim v16 loads conform lazily, but conform's `init` registers the formatter
via `LazyVim.on_very_lazy()`. The `VeryLazy` event fires **before** lazy
plugins are loaded, so the registration never happens and format-on-save
silently does nothing - no error, just no formatting.

Fix: `lazy = false` on the conform spec. Keep LazyVim's own `init`/`config`;
setting `plugin.config` for conform is explicitly warned against by LazyVim.

## Pitfall 4: headless tests run before VimEnter

`nvim --headless -c "..."` executes commands **before** `VimEnter` fires, so
`VeryLazy` never runs and `BufWritePre` hooks do not exist yet. A
format-on-save test in headless mode will always look broken.

Test behaviour in a real session:

```bash
tmux new-session -d -s t "bash /tmp/test.sh"   # script starts nvim, writes via vim.defer_fn
```

## Pitfall 5: nvim-treesitter on `main`

- Needs the `tree-sitter` CLI: add `pkgs.tree-sitter` to `home.packages`.
- **There is no `TSInstallSync` on `main`** - only `TSInstall` (async). A
  `:TSInstallSync` call fails with "Not an editor command". Use the API:
  `require("nvim-treesitter.install").install({ "lua", "heex" })`.
  The install is asynchronous: wait for it to finish. A language is NOT
  silently skipped - if it does not appear, the process was killed early
  (headless exit aborts pending installs: "Neovim exited while the following
  packages were installing. Installation was aborted").
- **Parser names on `main` differ from the stable branch.** There is no `git`
  (it is `git_config`, from tree-sitter-git-config) and no `jsonc` (JSONC is
  covered by the `json` parser). An `ensure_installed` list with the old names
  never installs and fails silently.
- Parsers land in `stdpath("data")/site/parser/`, not in the plugin dir.
  Verify with `ls ~/.local/share/nvim/site/parser/ | wc -l` and diff that
  against the `ensure_installed` list.
- Fallback when the installer misbehaves: build by hand and drop the `.so` in
  place. `tree-sitter generate && tree-sitter build` in the grammar checkout
  produces a working `parser.so`:
  ```bash
  git clone --depth 1 https://github.com/gbprod/tree-sitter-gitcommit
  cd tree-sitter-gitcommit && git checkout <revision>
  tree-sitter generate && tree-sitter build
  cp parser.so ~/.local/share/nvim/site/parser/gitcommit.so
  ```
- The `injections` option only exists on the stable branch. On `main` the
  shipped `runtime/queries/<lang>/injections.scm` decides what is injected.
  For HEEx, upstream ships the Elixir injection; the HTML markup itself is
  highlighted by the heex grammar (`tag_name` -> `@tag`).

## Pitfall 5b: by-name nixpkgs packages do not take `.override`

`maven.override { jdk_headless = jdk25_headless; }` fails with

```
error: A definition for option `home-manager.users.ben.home.packages."..."'
is not of type `package'. Definition values: ... <function, args: {callPackage,
fetchurl, jdk_headless, lib, makeWrapper, stdenvNoCC, testers}>
```

By-name packages are exposed as functions, so `.override` hands back a
function instead of a derivation. To point a package at a different JDK,
wrap it:

```nix
(pkgs.writeShellScriptBin "mvn" ''
  export JAVA_HOME=${pkgs.jdk25.home}
  exec ${pkgs.maven}/bin/mvn "$@"
'')
```

## Pitfall 6: Lua 5.1 syntax traps

- `nil` is a reserved word: use `["nil"] = { ... }` for the nil_ls settings.
- Lua 5.1 rejects bare string-literal table keys: write `["@lsp.type.class"]`,
  not `"@lsp.type.class" = ...`. A whole colorscheme can silently fail to load
  because of this.

## Pitfall 7: conform is the one plugin that must not be lazy

LazyVim loads conform lazily, which breaks format-on-save (see Pitfall 3).
Everything else keeps LazyVim's defaults.

## LazyVim v16 wiring that matters

- Colorscheme: `opts = { colorscheme = "matrix" }` on the LazyVim spec.
- Picker/Explorer: `vim.g.lazyvim_picker` / `vim.g.lazyvim_explorer` must be
  set **before** `require("lazy").setup()` runs.
- LSP: nvim-lspconfig **v2** (`vim.lsp.config` / `vim.lsp.enable`). Server
  names differ from Mason package names: `elixirls`->elixir-ls,
  `lua_ls`->lua-language-server, `nil_ls`->nil, `cssls`->css-lsp,
  `html`->html-lsp.
- Which-Key v3: `opts_extend = { "spec" }` on LazyVim's spec means the `spec`
  key is *extended*, everything else in `opts` is deep-merged. Verify with
  `require("lazy.core.config").plugins["which-key.nvim"].opts` - not
  `require("which-key.config").options`, which is empty before `setup()`.

## Before installing anything: check what is already there

An "install X into my nvim" ask is usually already satisfied. Read the live
state first and report it, rather than installing on top of a working setup.

```bash
ssh ben@198.51.100.52 'ls ~/.local/share/nvim/mason/packages/'
ssh ben@198.51.100.52 'grep -n "ensure_installed" -A 30 ~/nixos/home/nvim/lua/plugins/lsp.lua'
ssh ben@198.51.100.52 'cat ~/.local/share/nvim/mason/packages/<pkg>/VERSION'
```

A package present under `mason/packages/` with a symlink in `mason/bin/` and an
entry in `opts.servers` is installed and wired. The deliverable is then proof it
attaches, not an install.

**Prove an LSP works with a real request round trip, not just a client count.**
A client name in `vim.lsp.get_clients()` shows nvim started the server, not that
the server answers. Send `textDocument/documentSymbol` and assert a nil error:

- write the probe `.lua` + a small sample file of the target language locally,
  `scp` both to `/tmp` on the host (never a heredoc through ssh, see above);
- drive nvim in a **tmux** session with `vim.defer_fn` (headless runs before
  `VimEnter`, see Pitfall 4), have the probe write its result to a file, and
  poll for that file from the ssh side;
- `scp` the driver `.sh` too, then `ssh host 'bash /tmp/driver.sh'`.

The probe prints `filetype`, the client count and names, and the
`documentSymbol` error/count. Clean up the `/tmp` files on the host afterwards.

## Elixir LSP status (verified 2026-12-08)

elixirls is installed and working. Nothing to set up.

- Mason package `elixir-ls` v0.31.1 (receipt `2026-11-02-joyful-yogurt`) at
  `~/.local/share/nvim/mason/packages/elixir-ls/`, symlinked as
  `~/.local/share/nvim/mason/bin/elixir-ls`.
- Declared in `lua/plugins/lsp.lua` under `opts.servers.elixirls` with
  `dialyzer.enable = false` and `formatter.mix_format = true`, line_length 98.
- Elixir 1.19 and Erlang 28 come from Nix (`beamPackages.elixir_1_19`,
  `beam28Packages.erlang` in `home/packages.nix`), so no asdf on the <host>.
- Attach proof: opening an `.ex` file in a real tmux session gives
  `clients: 1, name=elixirls` and a successful `textDocument/documentSymbol`
  round trip.

Running the server binary bare from `/` logs "Elixir sources not found
(checking in /)". That is only the missing project context, not a broken
install. It does not appear inside a real project.

**Maven is not a Neovim package manager.** A request to install a language
server "with maven" names the wrong tool — Maven builds Java projects. Mason is
the Neovim package manager here (and matches the user's standing "machs mit mason,
nicht über nix" call). Say the mismatch in one line, name the tool you used
instead, and carry on.

## Verification commands

```bash
# colorscheme + picker + explorer + formatters (real session!)
tmux new-session -d -s v "nvim -c 'lua vim.defer_fn(function() ... end, 9000)'"

# LSP attaches
#   elixir clients=1 -> elixirls
#   lua clients=1 -> lua_ls
#   py clients=2 -> pyright, ruff

# keymap reference from the live config
nvim --headless -c "luafile /tmp/keymaps-dump.lua"
```
