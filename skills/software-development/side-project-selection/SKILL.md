---
name: side-project-selection
description: "Use when the user asks what project to build next."
version: 1.0.0
metadata:
  hermes:
    tags: [ideation, project-selection, elixir, side-project, scoping]
    category: software-development
---

# Side-project selection

When the user asks for project ideas ("do you have any ideas", "what should I build", "give me something to work on"), the job is to land ONE project he will still be using in three months, not to produce a menu of interesting-sounding options.

He rejected three rounds of suggestions before the right one landed. Every rejection was a filter below. Apply them before he sees anything.

## Always-on filters

- **Usable after, not a demo.** The bar he named: "actually fun to build and also usable after, something practical or fun to use". A project whose payoff ends when the demo ends gets dropped even when it is technically impressive.
- **Fun to build.** Not fun to look at. Fun to BUILD. The construction is the pleasure.
- **No framework he did not ask for.** "Just Elixir" means no Phoenix. If he names a runtime, honor it and stay inside it.
- **Not his hobbies.** He produces music, that does not make music a coding project. Do not steer a software project toward a hobby unless he asks for it.
- **Technical substance.** He wants the language's real capabilities exercised. "Something technical where I can use Elixir's capabilities in a fun way" is the brief.

## Procedure

### 1. Probe the real environment before generating anything

An idea with a live substrate on his own machine beats any generic list, and the probe often reveals the broken thing that makes the project obvious.

```bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
systemctl list-units --type=service --state=running --no-pager
ss -tlnp
free -h; df -h /; nproc
elixir --version; asdf list erlang; asdf list elixir
journalctl -n 5 --no-pager
```

Hunt for: containers reporting unhealthy, failing health-check streaks, exposed ports, disk near full, services nobody has looked at in months. Any of these is a ready-made project premise. Read the health-check output, not just the status word, so you can say WHY it is broken.

### 2. Generate candidates with four fields each

For every candidate write:

- **What it is** in one sentence, with a concrete mechanism
- **Why fun to build** (the interesting technical crux)
- **Why still useful in three months** (the thing you would open it for on a bad Tuesday)
- **What it exercises** of the language or runtime

A candidate you cannot complete field three for does not go in the list.

### 3. Drop the losers silently

Do not show him the ideas that fail a filter, and do not show near-duplicates. Five good ones beat eight with padding.

### 4. Recommend one, name the runner-up

Lead with the single pick and the reason it wins. Then list the rest as alternates with one line each on why they lost. If the runner-up could be folded into the winner as a later module, say so, because it makes the choice cheaper.

Push back when a candidate is weak. "The git TUI is more fun to build in the abstract but the space is crowded and the payoff is weaker than the cockpit" is a useful sentence. Silence reads as endorsement of everything on the list.

### 5. Offer to scaffold, then stop

Offer to lay down the project skeleton, supervision tree, and tests so he can hit the fun part fast. If he says he will do the rest himself, that is a handoff, not an invitation. Deliver a dense verified facts sheet (version constraints, working commands, the concrete findings from the probe) and stop.

## Choosing a library: verify before recommending

Two checks that have burned time when skipped.

**Runtime requirement.** Check the library's required Erlang/Elixir version against the installed toolchain. Example: the `tuix` terminal UI library needs OTP 29+, because it builds on `:shell.start_interactive/1` and `:io_ansi`, both OTP 29 additions. A box on OTP 28.4.1 cannot use it as-is. Verify against the running VM rather than the docs alone:

```bash
elixir -e 'IO.inspect(function_exported?(:shell, :start_interactive, 1))'
```

**Vintage.** The hex.pm API exposes release count and last-release date without scraping:

```bash
curl -s https://hex.pm/api/packages/NAME | python3 -c \
  "import sys,json; d=json.load(sys.stdin); print(len(d['releases']), d['releases'][0]['version'], d['releases'][0]['inserted_at'][:10])"
```

A library whose last release was years ago means the ecosystem moved past it, even if the README still looks fine.

Details and the upgrade recipe live in `references/elixir-stack-and-library-compat.md`.

## Pitfalls

- **Do not propose before probing.** The probe is what turns a list into a recommendation. It also catches the version constraint that would have blocked the build an hour later.
- **One clarifying question, not a survey.** During idea selection you do not yet have a read, so a single fork question is correct. Use `clarify` with the one constraint that actually changes the answer, recommended option first. Once you have a recommendation, present it rather than asking again.
- **Ask about the fork you can name.** "Which direction pulls you in" with four options beat an open "what do you think", because he can answer a concrete fork in one tap.
- **A rejected idea is information, not a failure.** When he says "nah nothing with music", that is not a request for more music ideas. It narrows the space. Re-propose inside the new constraint.
- **Do not keep offering to scaffold after he takes over.** A facts handoff is the deliverable at that point.

## References

- `references/elixir-stack-and-library-compat.md` — TUI, GUI, numeric and NIF library table with runtime requirements, the asdf OTP upgrade recipe, and the hex.pm maintenance probe.
