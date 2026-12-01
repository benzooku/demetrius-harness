# Elixir regex gotchas — a focused reference

Three pitfalls that bit a Task 1.7 ops-test session on the blackgem_v2
umbrella (writing five test files that parse `docker-compose.yml`,
`Dockerfile`, `priv/repo/init.sql`, `ENV.md`, and `INSTALL.md` as text
and assert structural contracts with regex). Each one is cheap to hit
and expensive to debug if you don't recognize the symptom.

## 1. `$` inside `/.../` sigil regexes throws a parse error

**Symptom:**

```
mix format failed for file: apps/bg_core/test/bg/ops/x_test.exs
** (SyntaxError) invalid syntax found on apps/bg_core/test/bg/ops/x_test.exs:121:34:
     error: unexpected token: "$" (column 34, code point U+0024)
     │
 121 │           refute line =~ /:latest$/,
     │                                  ^
```

**Cause:** The `/.../` regex sigil is Elixir's older form. Inside it,
`$` is interpreted as a sigil delimiter (paired with the opening `/`),
not a regex end-of-string anchor. The lexer bails before the regex
ever runs.

**Fix:** Use `~r/...$/` (the `~r/.../` sigil) instead, or escape `$` as
`\$`. The `~r/.../` sigil uses `~r` / `~r` as delimiters and treats `$`
as a regex anchor.

```elixir
# WRONG — parse error
refute line =~ /:latest$/, "must be pinned"

# RIGHT — works
refute line =~ ~r/:latest$/, "must be pinned"
```

**Defensive grep** before running `mix format`:

```bash
rg '=~ /\$' apps/ test/
```

If you find matches, replace each `=~ /...$/` with `=~ ~r/...$/` (or
`String.ends_with?(s, "...")` if the pattern is a literal suffix).

## 2. `Regex.run` on `~r/.../ims` returns only the full match unless there's a capture group

**Symptom:**

```
** (CaseClauseError) no case clause matching:
     ["format('GRANT INSERT, SELECT ON TABLE public.%I TO bg_app'"]
```

The pattern matched, but `Regex.run` returned a single-element list
(the full match) with no captures — so the `[_, privs] -> ...` pattern
falls through.

**Cause:** `Regex.run/2` returns a list. With no capture groups, the
list has one element (the full match). With one capture group, the
list has two (`[full_match, capture_1]`). A `case` with `[_, privs]`
expects two elements; one element crashes.

**Fix:** Wrap the piece you actually want in `(...)`:

```elixir
# WRONG — no capture, Regex.run returns 1-element list
~r/format\(\s*'GRANT\s+INSERT,\s*SELECT\s+ON\s+TABLE public\.%I\s+TO bg_app'/ims

# RIGHT — one capture group, Regex.run returns 2-element list
~r/format\(\s*'GRANT\s+(INSERT,\s*SELECT)\s+ON\s+TABLE public\.%I\s+TO bg_app'/ims
```

**Defensive practice:** Before wiring a regex into a `case` or
`Enum.map`, test it interactively:

```bash
iex> Regex.scan(~r/YOUR_PATTERN/, sample_text)
[[full_match, "capture_1"], [full_match, "capture_1"], ...]
```

Count the elements in the first match. If your code expects 2, the
regex must have exactly one `(...)` capture group. If your code
expects 1, the regex must have ZERO capture groups (literal match
only).

## 3. Trailing newline defeats `\z` (end-of-string anchor)

**Symptom:** A pattern that should match a Markdown section returns
`nil`:

```elixir
Regex.run(~r/^## Heading\s*\n([\s\S]*?)(?=^## |\z)/im, doc)  # => nil
```

…even though `## Heading` clearly exists in `doc`.

**Cause:** `\z` matches absolute end-of-string. Files written by
`write_file` always end in `\n`, so the position before the final `\n`
isn't `\z`. Elixir's PCRE uses `\Z` for "end of string OR right before
the final newline" — most file-content regexes want this.

**Fix:** Use `\Z` instead of `\z`:

```elixir
# WRONG — fails when the file ends in \n
~r/^## Heading\s*\n([\s\S]*?)(?=^## |\z)/im

# RIGHT — matches end-of-string-or-before-final-newline
~r/^## Heading\s*\n([\s\S]*?)(?=^## |\Z)/im
```

Same applies to `\A` vs `\a` at start of string (rare; most file
content starts cleanly).

**Alternative:** sidestep the anchor entirely with an open-ended
capture:

```elixir
# RIGHT — captures everything from the heading to EOF, then trim in code
~r/^## Heading[^\n]*\n([\s\S]*)/im
```

This works because `[\s\S]*` is greedy and matches to the end of the
string regardless of trailing newlines. The trade-off: if your match
needs to STOP at the next `## ` heading, you still need the lookahead
with `\Z`.

## Putting it together — a worked example

A test that extracts the body of an `## Backups` section from a
Markdown doc and asserts it mentions `pg_dump`:

```elixir
@spec extract_section(String.t(), String.t()) :: String.t()
defp extract_section(doc, heading) do
  case Regex.run(
         ~r/^## #{Regex.escape(heading)}[^\n]*\n([\s\S]*?)(?=^## |\Z)/im,
         doc
       ) do
    [_, body] -> body
    nil -> ""
  end
end

test "Backups section mentions pg_dump" do
  install = File.read!("INSTALL.md")
  body = extract_section(install, "Backups")
  assert body =~ "pg_dump", "Backups section must mention pg_dump"
end
```

Three pitfalls, all addressed in the same six-line function:

- `~r/.../` — uses the `~r` sigil so `$` is a regex anchor (would not
  bite this particular pattern, but the habit is load-bearing — see
  pitfall #1 for when it does)
- `(?=^## |\Z)` — uses `\Z` not `\z` so the trailing newline doesn't
  defeat the lookahead
- `[^\\n]*\n` after the heading matches the optional parenthetical
  suffix (e.g. `## Backups` vs `## Backups (daily)`) without needing
  `\b` which behaves inconsistently between PCRE implementations

## Quick reference — when to use which sigil

| Sigil | Anchor chars OK? | Interpolates? | Use when |
| --- | --- | --- | --- |
| `/.../` | **NO** — `$` is a sigil terminator | No | Short, anchor-free regexes in legacy code |
| `~r/.../` | YES | No (use `#{...}` directly) | Default for new code |
| `~R/.../` | YES | Yes (interpolations evaluated) | You need string interpolation |

**Default to `~r/.../`.** Only reach for `/.../` when matching an old
codebase's style; the `/.../` form will silently break on anchor
characters the moment you add one.
