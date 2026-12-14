# Java toolchain on the <host>

JDK 25, Maven, JDTLS and checkstyle, all wired for a Maven workflow.

## Packages (`home/packages.nix`)

```nix
jdk25
# Maven on JDK 25: nixpkgs' maven pins JAVA_HOME to the default JDK (21),
# so wrap it and point JAVA_HOME at jdk25.
(pkgs.writeShellScriptBin "mvn" ''
  export JAVA_HOME=${pkgs.jdk25.home}
  exec ${pkgs.maven}/bin/mvn "$@"
'')
# Checkstyle for nvim-lint (Java linting), running on JDK 25.
(pkgs.writeShellScriptBin "checkstyle" ''
  export JAVA_HOME=${pkgs.jdk25.home}
  exec ${pkgs.jdk25.home}/bin/java -jar ${pkgs.checkstyle}/share/checkstyle/checkstyle-all.jar "$@"
'')
```

The wrappers are required. nixpkgs' `maven` pins its own JDK, and by-name
packages do not accept `.override` (see Pitfall 5b in SKILL.md).

After a `packages.nix` change: `nixos-rebuild switch --flake ~/nixos#main`.
The binaries land in `/etc/profiles/per-user/ben/bin`, so `java`, `mvn` and
`checkstyle` are on PATH in a new shell.

## JDTLS needs a JDK 25 runtime

The Eclipse bundles in JDTLS 1.63 declare `osgi.ee=JavaSE version=25`.
Under Java 21 the server dies immediately:

```
Client jdtls quit with exit code 13 and signal 0
```

The direct launcher log says `An error has occurred. See the log file` and
points at `<config-dir>/<timestamp>.log`.

Mason's `jdtls.py` prefers `JAVA_HOME` over the `java` on PATH. So
`lua/config/java.lua` resolves the Nix store JDK and exports `JAVA_HOME`:

```lua
local java = dir .. "/java"
local real = vim.fn.resolve(java)          -- follows symlinks into /nix/store
if real:match("^/nix/store/") and real:sub(-9) == "/bin/java" then
  local home = vim.fn.fnamemodify(real, ":h:h")
  if vim.fn.executable(home .. "/bin/javac") == 1 then
    return home                            -- only trust a real JDK
  end
end
```

`vim.fn.resolve` is the key step - `/etc/profiles/per-user/ben/bin/java` is a
symlink, and the JDK home is two levels above the resolved `bin/java`.

## Maven as the project model

The LazyVim java extra (`lazyvim.plugins.extras.lang.java`) wires up
`nvim-jdtls`. Its root markers already include `pom.xml`, `maven.xml` and
`.mvn`. Configure the import side in `lua/plugins/lsp.lua` on the
`mfussenegger/nvim-jdtls` spec:

```lua
opts.settings = vim.tbl_deep_extend("force", opts.settings or {}, {
  java = {
    import = {
      maven = { enabled = true },
      gradle = { enabled = false },
      gradle_wrapper = { enabled = false },
    },
    format = {
      tabSize = indent,
      insertSpaces = true,
    },
  },
})
```

Note: the plugin key in `require("lazy.core.config").plugins` is
`nvim-jdtls`, not `mfussenegger/nvim-jdtls`.

### `java.format.formatter` is not a real key in JDTLS 1.63

The bundle only knows `java.format.enabled`, `java.format.insertSpaces`,
`java.format.tabSize`, `java.format.comments.enabled`,
`java.format.onType.enabled`, `java.format.settings.url` and
`java.format.settings.profile`. There is no `java.format.formatter` and no
Google formatter bundle - setting it is silently ignored.

JDTLS 1.63 also does not advertise `documentFormattingProvider`, so the LSP
cannot format Java. conform.nvim does it instead, via `google-java-format`
with `--aosp` (Google style is 2 spaces, AOSP is 4).

## The ruleset: Prog Sheet 2 (current)

`home/nvim/checkstyle/checkstyle-sheet2.xml` is the course's "Prog Sheet 2"
ruleset. It is a strict superset of sheet 1: same 70 modules plus the Blatt 2
block (RedundantModifier, EmptyBlock, PackageName, MissingSwitchDefault,
PackageDeclaration, ParameterAssignment, IllegalInstantiation).

`home/nvim/checkstyle/checkstyle-sheet1.xml` stays next to it, and
`lua/plugins/linting.lua` points at the sheet currently being worked on.
Only that path changes when a new sheet appears.

Two Blatt 2 rules that bite in practice:

- `PackageDeclaration` wants the package to match the directory, and
  `PackageName` wants `^[a-z]+(\.[a-z][a-z_]*[a-z])*$`. A package with a digit
  in it (`kitogram2`) fails the pattern, and a file at the Maven source root
  instead of in a package directory reports "Package name is not same as
  directory".
- `EmptyBlock` with `option=text` rejects an empty `if` body.

The `Indentation` module reads the width from the properties file that nvim
writes from `lua/config/indent.lua`, so checkstyle keeps agreeing with the
editor and the formatters:

```xml
<module name="Indentation">
    <property name="severity" value="warning"/>
    <property name="basicOffset" value="${indentWidth}"/>
    <property name="lineWrappingIndentation" value="${indentWidth}"/>
    <property name="caseIndent" value="${indentWidth}"/>
    <property name="throwsIndent" value="${indentWidth}"/>
    <property name="arrayInitIndent" value="${indentWidth}"/>
</module>
```

Two mismatches to expect in this ruleset:

- `LineLength` max is 140, but `google-java-format --aosp` wraps at 100. The
  formatter is stricter than checkstyle here.
- `SuppressWarnings` with `format=".*"` flags *any* `@SuppressWarnings`, and
  `IllegalType` bans `java.util.Date`, `Vector`, `Hashtable` and `Stack`.

JDTLS reports some of the same things (UnusedImports, TodoComment), so both
`Java` and `checkstyle` diagnostics show up for the same file. Not a
conflict, just duplicate coverage from the LSP and the linter.

## checkstyle through nvim-lint

LazyVim already ships `nvim-lint`, so no new plugin is needed. Two gotchas:

1. **Checkstyle 14 emits SARIF with `file:/` URIs.** nvim-lint's stock SARIF
   parser expects `file:///`, so it cannot resolve the path. Parse the SARIF
   locally instead of using the stock parser.
2. The rules file lives at `home/nvim/checkstyle/checkstyle-sheet1.xml`. The
   indentation width comes from a properties file that nvim writes at
   startup, so checkstyle agrees with the editor:

```
indentWidth=4
```

The config references it as `${indentWidth}`.

### Swapping in a different ruleset

the user's course ships the ruleset as a file ("Prog Sheet 1"). To adopt one:

- Copy it to `home/nvim/checkstyle/checkstyle-sheetN.xml` and point
  `lua/plugins/linting.lua` at that path. Sheets are numbered so later ones
  land next to it and only one path has to change.
- Keep it byte-identical apart from the `Indentation` module, which gets
  `basicOffset`/`lineWrappingIndentation`/`caseIndent`/`throwsIndent`/
  `arrayInitIndent` set to `${indentWidth}`. Without that, checkstyle
  falls back to its own default of 4 and silently stops tracking
  `config.indent`.
- Validate the whole file against the installed checkstyle before wiring
  it in - one unsupported module aborts the entire run:
  `checkstyle -f plain -c <file> -p <props> Some.java`.
- Prove the property actually binds by running the same file twice with
  different `indentWidth` values. A 2-space file must pass at 2 and fail
  at 4.

### `condition` only applies on the LazyVim path

`linter.condition` is honoured by LazyVim's lint plugin (it filters the
linter list before calling `lint.try_lint`), not by nvim-lint's own
`try_lint()`. A raw `require("lint").try_lint()` therefore lints a stray
`.java` file even when the `condition` says "only inside a Maven project".
That is not a bug in the condition - it is the difference between the two
entry points. Verify the save path in a real session if it matters.

Also note: nvim-lint's `try_lint` takes linter NAMES, and
`lint.get_namespace(name)` returns a namespace ID, not a namespace object.
Read diagnostics with
`vim.diagnostic.get(0, { namespace = lint.get_namespace("checkstyle") })`.

### Headless nvim cannot run a tmux-free session

`nvim --headless` works for the lint check (it does load the plugins and
`lint.try_lint()` fires), but a real tmux session is needed for anything
that depends on `BufWritePre` or `VeryLazy`. Note that a headless
`nvim --headless -c ...` runs before `VimEnter`, so format-on-save tests
always look broken there.

### Two formatters can disagree about line length

The shipped sheet allows `LineLength max=140`, while `google-java-format
--aosp` wraps at 100. The formatter will therefore rewrap lines the
ruleset considers legal. If that fights, pick one limit and apply it to
both - do not silently rewrite a course ruleset.

### The LSP lints the same rules

JDTLS reports `UnusedImports` and `TodoComment` on its own, so a file
violating both checkstyle and the LSP shows the diagnostic twice, under
two different sources. That is expected, not a duplicate-linter bug.

Restrict linting to real Maven projects, otherwise every stray `.java` file
gets linted:

```lua
condition = function(ctx)
  return vim.fs.find("pom.xml", { path = ctx.dirname, upward = true })[1] ~= nil
end
```

## Formatting

`google-java-format` defaults to 2-space Google style. Use `--aosp` for 4
spaces, which matches `config.indent`:

```lua
["google-java-format"] = { prepend_args = { "--aosp" } }
```

## Verifying

```bash
export PATH=/etc/profiles/per-user/ben/bin:$PATH
java -version                          # 25.0.4.1
mvn -version | grep "Java version"     # 25.0.4.1
checkstyle --version                   # 14.0.0

# JDTLS attaches and picks the Maven root (real session, see Pitfall 4)
#   CLIENTS=1  name=jdtls  root=/path/to/project
#   JAVA_HOME=/nix/store/...-openjdk-25.../lib/openjdk
```

A checkstyle run against a file with a tab, an unused import and an
unbraced `if` should report all three, and the indentation message must say
"expected level should be 4".

Check `client.request_sync` arguments carefully when driving the LSP
directly: it takes a buffer NUMBER, not an encoding string, and
`vim.lsp.util.apply_text_edits` needs an explicit buffer plus a position
encoding. Read the function signature instead of guessing the argument
order - a wrong guess fails with a validation error that names the
parameter, not the real problem.

To confirm the ruleset is live, check that the diagnostics name the
checkstyle source and that the rules you added to the sheet are the ones
firing (e.g. `AvoidStarImport` for `import java.util.*;`).
