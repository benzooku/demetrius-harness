# Indentation model on the <host> LazyVim setup

One number, three consumers, one per-filetype exception table.

## The number

`~/nixos/home/nvim/lua/config/indent.lua` returns a plain integer (currently 4).
It is the single source of truth.

## Consumers

1. `lua/config/options.lua` - reads `require("config.indent")` and sets
   `expandtab`, `shiftwidth`, `tabstop`, `softtabstop` globally.
2. `lua/config/autocmds.lua` - a `FileType *` autocmd that re-applies the
   width to every buffer, consulting an `overrides` table.
3. Formatters and the checkstyle config read the same number, so editor
   options and formatted output stay consistent.

## The overrides table

Filetypes whose style is owned by their formatter, not by the editor:

| filetype | width | expandtab |
|---|---|---|
| elixir, eelixir, heex, nix | 2 | true |
| go, make, makefile, mkfile, gitcommit, gitrebase | 8 | false (tabs) |

`mix format` indents Elixir with 2 spaces and `alejandra` formats Nix with 2,
so those stay at 2. Changing them to 4 without changing the formatter config
makes the formatter re-break the indentation on every save.

To widen Elixir/Nix properly: keep `indent.lua` as the global value and add a
project-level formatter config (`mix format --indent 4` / a `.formatter.exs`
with the right `inputs`).

## Reading the statusline indicator

The `spaces:N` segment in the lower right is the lualine `indent()` function in
`lua/plugins/lualine.lua`. It reads `vim.bo.shiftwidth` of the CURRENT buffer,
so it is buffer-local, not global. A value of 2 in an `.ex`, `.heex` or `.nix`
buffer is expected; it does not mean the global default changed.

## Runtime ftplugin overrides

Neovim's bundled runtime ftplugins set their own local `shiftwidth` for some
filetypes (elixir, yaml, ruby, scala, sass, graphql, heex, ...). The
`FileType` autocmd in `autocmds.lua` runs after them, so it wins - but only
for filetypes not listed in `overrides`.

To find what a runtime ftplugin forces:

```bash
R=$(nvim --headless -c "echo \$VIMRUNTIME" -c q 2>&1 | tr -d "\r" | tail -1)
grep -H "setlocal.*shiftwidth" $R/ftplugin/*.vim
grep -H "setlocal.*shiftwidth" $R/indent/*.vim
```

## Verifying a change

```bash
# global default
nvim --headless -c "lua print('sw='..vim.o.shiftwidth, 'ts='..vim.o.tabstop)" -c qa

# per buffer, per filetype
nvim --headless /tmp/t.ex   -c "lua print('ex sw='..vim.bo.shiftwidth)"   -c qa
nvim --headless /tmp/t.yaml -c "lua print('yaml sw='..vim.bo.shiftwidth)" -c qa
```

Remember: after editing the flake, redeploy before verifying, otherwise you
are still measuring the old store path.
