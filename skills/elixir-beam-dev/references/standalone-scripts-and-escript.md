# Standalone Elixir scripts and escript builds

For one-file scripts, puzzle-solving, and "compile this to an exe" asks. None of
this needs a Mix project.

## Running a script

```bash
elixir script.exs                    # the normal case
elixir -e 'IO.puts("inline")'        # one-liner, no file
mix run script.exs                   # inside a project, so deps + compiled modules load
```

Executable directly via shebang: `#!/usr/bin/env elixir` on line 1, then
`chmod +x script.exs && ./script.exs`.

## Reading input

```elixir
path = System.argv() |> List.first() || "input.txt"

lines =
  path
  |> File.read!()                       # raises on a missing file
  |> String.split("\n", trim: true)     # trim: true or a trailing newline gives ""
  |> Enum.map(&String.to_integer/1)
```

- `File.read/1` returns `{:ok, binary}` / `{:error, reason}`; `File.read!/1`
  raises. The bang version is the right default in a script.
- `trim: true` is not optional with `String.to_integer/1`: an empty string
  raises.
- Big files: `File.stream!(path) |> Stream.map(&String.trim/1) |> Enum.map(...)`
  instead of reading the whole thing into memory.
- stdin: `IO.read(:stdio, :eof)`. Exit code: `System.halt(0)`.

## Enum recipes worth reaching for first

```elixir
Enum.frequencies(list)               # %{element => count}, built in
Enum.frequencies_by(list, &fun/1)    # group on a derived key
Enum.product(list)                   # multiply a list; do not hand-roll the reduce
```

Counting by hand is only worth it when extra state rides alongside the count:

```elixir
Enum.reduce(list, %{}, fn x, acc -> Map.update(acc, x, 1, &(&1 + 1)) end)
```

`Map.update/4` is the piece that means "set to 1 if missing, else increment".

### `Enum.map_reduce/3`

```elixir
Enum.map_reduce(enumerable, acc, fn element, acc -> {mapped, new_acc} end)
# => {list_of_mapped, final_acc}
```

- There is no `map_reduce/4`. Check with `function_exported?(Enum, :map_reduce, 4)`.
- The callback MUST return a two-element tuple. Returning a bare value raises
  `MatchError: no match of right hand side value: <n>` — it names the value, not
  the function, so a `MatchError` inside a `map_reduce` means the tuple is missing.
- Use it over `Enum.reduce/3` when the mapped output has to stay in order;
  a reduce that prepends gives the list back reversed.
- Returning `{nil, new_acc}` and destructuring `{_, acc}` is just `reduce` with
  extra ceremony. Reach for `reduce` there.

### Maps have no order — `Enum.take/2` on a map is not "the first N"

Small integer keys make a map *look* sorted, which hides the bug:

```elixir
Enum.frequencies([9, 9, 9, 1, 1, 2, 8, 8, 8, 8]) |> Enum.take(3)
# => [{1, 2}, {2, 1}, {8, 4}]    # not the three most common
```

Sort before taking, and make ties deterministic:

```elixir
counts |> Enum.sort_by(fn {k, v} -> {-v, k} end) |> Enum.take(3)
```

Negating `v` gives descending order without `:desc`. The `k` in the sort key
matters: ties otherwise resolve by map order, which is not the input order.

## escript: one file, still needs the runtime

Requires a Mix project with a module exposing `main/1`:

```elixir
defmodule MyScript do
  def main(args), do: IO.puts(inspect(args))
end
```

`mix.exs` needs the entry point, or the build fails:

```elixir
escript: [main_module: MyScript, name: "myscript"],
```

```bash
mix escript.build && ./myscript foo
```

Without that line: `** (Mix) Could not generate escript, please set :main_module
in your project configuration (under :escript option) to a module that implements
main/1`.

**An escript is not a portable executable.** The generated file starts with
`#! /usr/bin/env escript`, so it needs Erlang's `escript` on `PATH`. With a
stripped `PATH=/usr/bin:/bin` it dies with `env: 'escript': No such file or
directory`. Say this up front when someone asks to "compile it to an exe".

## What the other options actually produce

- `mix release` — a directory (`bin/`, `erts-<vsn>/`, `lib/`, `releases/`) with
  a start/stop/remote service wrapper. Built for long-running OTP apps with a
  supervision tree. Wrong shape for a script that prints a number and exits.
- A real single-file native binary needs a third-party wrapper (Burrito,
  Bakeware). Worth it only when shipping to a machine with no Erlang.
- For puzzle-style work, `elixir day01.exs` stays the right call; escript is the
  answer when one executable file is specifically wanted.

## Benchmarking

`:timer.tc/1` needs no dep and returns `{microseconds, result}`:

```elixir
{us, result} = :timer.tc(fn -> solve.(list) end)
IO.puts("#{result} in #{Float.round(us / 1000, 2)} ms")
```

**Never report a single `:timer.tc` reading as the speed.** The same function
measured five times in a row can vary by well over 50% on a small box, and the
first call additionally carries JIT and first-touch cost. Warm up once, then
measure, or use Benchee.

Benchee for anything you intend to compare:

```elixir
# mix.exs
{:benchee, "~> 1.4", only: :dev}
```

```elixir
# bench/day01_bench.exs — run with: MIX_ENV=dev mix run bench/day01_bench.exs
Benchee.run(
  %{"candidate_a" => fn -> solve_a(numbers) end,
    "candidate_b" => fn -> solve_b(numbers) end},
  time: 3,
  warmup: 1,
  print: [fast_warning: false]
)
```

Read the **deviation**, not the average. Two implementations at ±9% are the
same speed, and a "1.02x slower" verdict inside that spread is noise, not a
result. `time: 3, warmup: 1` keeps a run to seconds; the defaults are longer.

Time the whole solve function rather than a fragment, so numbers stay
comparable between days.

## Stdin/stdout grading harnesses

Some puzzle servers do not read a file at all: they pipe the input into the
process on standard input and compare standard output. That changes three
things at once.

```elixir
numbers =
  IO.read(:stdio, :eof)
  |> String.split("\n", trim: true)
  |> Enum.map(&String.to_integer/1)
```

- **The run command needs a redirect.** `mix aoc 1` on its own blocks forever
  waiting on stdin; the invocation is `mix aoc 1 < inputs/aoc1.txt`. Verify
  both forms, the `<` redirect and `cat file | mix aoc 1`, since the server
  will use one of them.
- **The test asserts on captured stdout**, not on a return value, because the
  solution prints:

```elixir
import ExUnit.CaptureIO

assert capture_io(input, fn -> Day01.solve() end) == "25145320\n"
```

`capture_io/2`'s first argument is the stdin content. Keep a small example
case alongside the real-input one so a broken pipeline fails before it
reaches the real input.

### Reading stdin fast

`IO.read(:stdio, :eof)` goes through the io protocol and is slow: on a few
thousand short lines it measured around 13 ms, against well under 1 ms for
the computation it feeds. Read the pipe directly instead:

```elixir
{:ok, data} = :file.read_file(~c"/dev/stdin")
```

**Match the `{:ok, binary}` tuple.** `:file.read_file/1` returns a tuple, not
a binary; passing it straight into `String.split` fails with a clause error
that points at `String.split/3` and says nothing about the real mistake.

Options that do NOT work on a pipe, so do not reach for them:

- `:file.open(~c"/dev/stdin", [:read, :binary, :raw])` — `:badarg`, raw mode
  cannot read a pipe.
- `:file.read(0, :eof)` — `:badarg`.
- `IO.binread(:stdio, :eof)` — works, but costs the same as `IO.read`.

So `:file.read_file/1` on `/dev/stdin` is the fastest form that actually runs.
Pair it with `:binary.split(data, "\n", [:global])` and
`:erlang.binary_to_integer/1` rather than `String.split` + `String.to_integer`;
the binary variants skip a copy and measured roughly 20% faster end to end.
Handle the empty trailing element explicitly, since `:binary.split` with
`:global` keeps it and `String.split(..., trim: true)` would not:

```elixir
data
|> :binary.split("\n", [:global])
|> Enum.reduce(%{}, fn
  "", acc -> acc
  line, acc -> Map.update(acc, :erlang.binary_to_integer(line), 1, &(&1 + 1))
end)
```

### Testing a solution that reads /dev/stdin

Once a solution reads `/dev/stdin` directly, **`capture_io/2` can no longer
feed it** — `capture_io` replaces the group leader, not the file descriptor,
so the solution reads the real (empty) stdin and the test sees the wrong
answer. Assert `"1\n"` and you will get `"1\n"`.

Test it the way the server runs it: a real process with a real redirect.

```elixir
@ebin Path.expand("../../_build/#{Mix.env()}/lib/<app>/ebin", __DIR__)

defp solve(input) do
  path = Path.join(System.tmp_dir!(), "probe_#{System.unique_integer([:positive])}.txt")
  File.write!(path, input)

  try do
    {output, 0} =
      System.cmd("bash", ["-c", "elixir -pa #{@ebin} -e 'Mod.solve()' < #{path}"],
        stderr_to_stdout: true
      )

    output
  after
    File.rm(path)
  end
end
```

**`System.cmd/3` has no `:input` option.** Passing one raises
`ArgumentError: invalid option :input`. Write a temp file and redirect through
a shell, as above. Mark the module `async: false` and use a unique temp name
per test.

### Disabling the JIT

It cannot be done at runtime on a stock build. `+JMsingle` and `+JPperf`
appear in `erl +h` but only tune the JIT, and `erlang:system_info(emu_flavor)`
still reports `jit` with either set. JIT is compiled into the emulator binary,
so without a second emulator (a non-JIT build) there is nothing to select:
`erl -emu_flavor foo` lists what exists, usually `smp` only.

Check that before spending calls on flag permutations. If a non-JIT BEAM is
genuinely wanted it means rebuilding Erlang or adding a package, which is a
system change worth raising with the user first. For the usual question behind
the ask — why the first run is slower — the answer is warmup, and
`warmup: 1` in Benchee already handles it.

- **The bench has to fake stdin, and the number stops meaning what it did.**
  `solve/0` has nothing to read inside a Benchee loop, so open a `StringIO`
  as the group leader per iteration:

```elixir
input = File.read!("inputs/aoc1.txt")

Benchee.run(
  %{"day01" => fn ->
    {:ok, io} = StringIO.open(input)
    Process.group_leader(self(), io)
    Day01.solve()
  end},
  time: 3,
  warmup: 1
)
```

That setup sits inside the measurement, so the result is "pipeline plus fake
stdin" and is not comparable to an earlier file-based figure. Say so when
reporting it. For a clean number on the computation alone, add a second
Benchee entry whose function inlines the pipeline over a pre-read list,
leaving the user's module untouched.

**`Process.group_leader/2` swallows everything after it.** Swapping the group
leader to a `StringIO` redirects the process's output permanently, so a probe
that times several components goes silent after the first swap and looks like
it hung. Capture the real leader before any swap and restore it around each
timed region:

```elixir
real_leader = Process.group_leader()

time = fn fun, n ->
  {us, _} = :timer.tc(fn -> for _ <- 1..n, do: fun.() end)
  Process.group_leader(self(), real_leader)   # or later output is lost
  Float.round(us / n / 1000, 3)
end
```

**Measure the split before claiming what a benchmark covers.** "Does this
number measure only my code?" is answerable, not a matter of opinion. Time
each component over the same iteration count and report the parts:

```elixir
pipeline_only        # the user's computation over a pre-parsed list
parse_only           # split + to_integer on the raw input
fake_stdin_setup     # StringIO.open + group_leader
io_read_only         # IO.read(:stdio, :eof) from the StringIO
io_puts_only         # IO.puts to the StringIO
full_solve           # everything, for reference
```

The IO calls are not free and not proportional to the pipeline: `IO.read` on
a few thousand lines can be several times the cost of the computation it
feeds, while `StringIO.open` + `group_leader` and `IO.puts` are close to
nothing.

Two properties of the fake stdin are worth measuring rather than assuming.
The cost scales with **bytes**, not call count: a tenth of the input reads
about ten times faster, so on a larger puzzle input the read share grows and
a figure from a small input understates it. And the device type matters: a
real file io-device as group leader costs somewhat more than a `StringIO` on
the same bytes, which makes a `StringIO` bench a mild underestimate of the
real pipe. Time both before telling someone their number is close to what
the server will see. Guessing the split produces a report that is confidently wrong about
what was measured; running it produces numbers the user can check. When the
components do not add up to the whole, that gap is itself the finding.

State what the timed region contains in the report, every time. A benchmark
number without its scope is a claim the reader cannot audit.

## Where a run's wall clock actually goes

Someone asking whether a solution "compiles and then runs, or parses at
runtime" deserves a measurement, because the answer is neither of the two
things the question implies.

Modules under `lib/` are **compiled ahead of time** to `.beam` files in
`_build/<env>/lib/<app>/ebin/`. Nothing is parsed per run. What a per-run
invocation pays is boot, in layers:

```bash
erl -noshell -eval init:stop()      # bare VM, milliseconds
elixir -e ':ok'                     # VM + Elixir stdlib
mix compile                         # Mix boot + staleness check, nothing to do
mix run --no-compile --no-start     # Mix boot without the checks
mix <task>                          # Mix boot + app.start + your work
elixir -pa _build/dev/lib/<app>/ebin -e 'Mod.solve()'   # skip Mix entirely
```

Time each layer instead of guessing which one dominates. The jump from the
bare VM to `elixir -e` is the standard library loading; the jump from
`elixir -e` to anything `mix` is Mix's own task machinery. A per-day puzzle
run can be over 99% boot, with the actual solve in single-digit milliseconds.

Confirm that boot is the cost rather than compilation by timing a
`mix compile` after `touch`ing the source against a no-op compile. When the
two are nearly identical, compilation is not what the run is paying for.

Report the split when someone asks about performance, because it decides
whether optimising is even possible: if the harness times the whole process,
the pipeline is irrelevant and the only lever is skipping Mix (the `-pa ebin`
form above, or an escript). If the harness times internally, the pipeline
number is the one that matters.

**Try variants before proposing an optimisation.** Write three or four
plausible rewrites of the hot pipeline, time them over the same iteration
count, and compare the spread against the deviation. When every variant lands
inside the noise band, the honest answer is that no win is available, and
saying so is more useful than shipping a "faster" version that measures the
same. Hand-rolled replacements for built-ins (`Enum.frequencies` versus a
`reduce` + `Map.update`) are the usual candidates and usually tie.

The exception is IO, and it is worth checking first: a solution that reads
stdin pays for the io protocol before it does any work, so the read is
usually the dominant term, not the pipeline. See "Reading stdin fast" above.
Before proposing any optimisation, time the read and the computation
separately so the report names the real cost.

When the whole-process wall clock is what gets graded, none of this moves the
number and the honest answer is that there is nothing to win in the pipeline.
Measure both, then say which one the grading actually sees.

## Per-day Mix project layout

When a folder of `dayNN.exs` scripts outgrows itself, this shape gives run,
test and bench per day without an umbrella:

```
lib/<app>/dayNN.ex          # ONE function, solve/0, holding the user's own code
lib/mix/tasks/<name>.ex     # `mix <name> <day>`
test/<app>/dayNN_test.exs   # every test tagged @tag :dayNN
bench/dayNN_bench.exs       # Benchee script
inputs/aocN.txt
```

**Do not decompose the user's solution.** When porting a script they wrote,
wrap the body in a single `solve/0` and change nothing else: no `solve/1`
overload, no `parse!/1`, no `input_path/0`, no helper extraction, no renaming
of their bindings, no hoisting the input path into a module attribute.
Splitting a working pipeline into testable helpers is the obvious
"improvement" and it is not wanted. The ask is a project around their code,
not a rewrite of it, and a restructure forces them to re-read code they
already understood.

**Why the temptation is strong, and what it costs.** A script written as a
top-level pipeline has no seam for a test to hold, so the instinct is to add
one: an arity for the parsed list, a parse helper, a path accessor. Every one
of those is defensible in isolation and together they are a rewrite the user
did not order. The helper shape is *your* design preference, not a
requirement of Mix, and Mix works perfectly well with one function that reads
its own input and prints its answer. Before adding any seam, ask whether the
thing the user asked for actually needs it: a test can assert on captured
stdout, and a bench can inline the pipeline in its own script. If a seam is
genuinely unavoidable, say so and get agreement before writing it.

Prove it: `diff -w` the new body against the original script. It should come
back empty apart from the `def`/`end` wrapper. Say in the report that the
only changes are the wrapper and the indentation.

**A faster version goes in a NEW file, never into theirs.** When asked to
write something that performs better, add `lib/<app>/dayNN_ai.ex` beside
`dayNN.ex` and leave theirs exactly as it is. They want to compare the two,
and editing their file to be faster removes the baseline they were comparing
against. Same for the tests: a separate `dayNN_ai_test.exs`, tagged
`@tag :dayNN_ai`, so `mix test --only dayNN` still means their code alone.

Report both figures and say which file each belongs to. If the end-to-end
wall clock does not move because boot dominates, say that plainly rather than
letting a 13x in-process win imply a 13x improvement overall.
- The Mix task resolves the module by name, so a missing day fails with a
  message naming the file to create instead of an undefined-function crash:

```elixir
defmodule Mix.Tasks.Aoc do
  use Mix.Task
  @shortdoc "Runs one day, e.g. mix aoc 1"

  def run([day]) do
    Mix.Task.run("app.start")

    module = Module.concat([Aoth26, "Day#{String.pad_leading(day, 2, "0")}"])

    unless Code.ensure_loaded?(module) do
      Mix.raise("no module #{inspect(module)} - create lib/aoth26/day#{String.pad_leading(day, 2, "0")}.ex")
    end

    module.solve()
  end

  def run(_), do: Mix.raise("usage: mix aoc <day>")
end
```

Call `module.solve()` bare when the solution prints its own answer. An
`IO.puts` wrapper around it prints the answer twice, or prints `:ok` when the
solution ends in `IO.puts`.

- `@tag :dayNN` on every test in that day's file is what makes
  `mix test --only dayNN` work. Without the tag, ExUnit's default `:test` tag
  excludes everything.
- **Freeze the answer before restructuring.** Run the existing script a few
  times and record its output, then assert that value in the new test. That is
  what proves the port changed nothing.
- Keep the original script in place unless asked to delete it. It still runs,
  and removing a working file is not part of "make it a Mix project".

## How puzzle sites grade submissions

Advent of Code and its clones grade a **single answer value typed into a form
on the site**. No repo, no zip, no code upload; your code never leaves the
machine. Each day has two parts, part two unlocks only after part one is
accepted, and the input file is generated per account, so a solution that
passes only the sample text is not a solution.

When the sample passes and the real input fails, the bug is in parsing or in an
assumption the sample was too small to break.

The format is not fixed across years: the current event may run fewer puzzles
than the classic 25 and may have dropped the global leaderboard, so check the
event page instead of quoting an old shape. The site owner's stated position is
that the puzzles are for humans and AI should not solve them; treat that as the
norm rather than a technical restriction, and say so before pointing an agent
at a puzzle repo.
