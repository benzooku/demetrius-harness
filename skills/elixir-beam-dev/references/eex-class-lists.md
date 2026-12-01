# HEEx `class={[...]}` — the warning-as-errors trap

## The symptom

`mix precommit` is RED with a warning that looks like this:

```
warning: mismatched types for attribute class
  expected: list
  given: string
```

or, for a component that declares its attribute as a string:

```
warning: the attribute class was given a list, but the component declares it as :string
```

## Why it happens

A HEEx component declares the type of each attribute in its `attr` list.
Three shapes are in play:

```elixir
attr :class, :string, default: ~w()
attr :class, :list, default: []
attr :class, :any, default: nil
```

- `:string` → the caller must pass a **string**: `class="flex items-center"`
- `:list` → the caller must pass a **list**: `class={["flex", "items-center"]}`
- `:any` → either is accepted

When the declared type and the passed shape disagree, Phoenix's HEEx engine
emits a warning at compile time. In a project that compiles with
`--warnings-as-errors`, that warning **fails the build**.

## The gotcha in blackgem_v2 specifically

blackgem_v2 does NOT use the stock Phoenix 1.8 `core_components.ex` — it
has its own, and the types differ per component:

| component | declares | pass |
|---|---|---|
| `<.button>` (`core_components.ex:92`) | `attr :class, :string` | a **string** |
| `<.input>` (`core_components.ex:163`) | `attr :class, :any` | either |
| `<.icon>` (`core_components.ex:414`) | `attr :class, :string, default: "size-4"` | a **string** |
| most of `bg_components.ex` | `attr :class, :any` | either |

(Upstream Phoenix 1.8's template declares `:any` everywhere — blackgem
tightened `<.button>` and `<.icon>` to `:string`.)

So the trap in this repo is specifically **`<.button>` and `<.icon>`**: they
take a string, and the idiomatic `class={["flex", "items-center"]}` list
form warns.

## How to fix it

Pick the shape that matches the component's declaration.

**Component declares `:string` → pass a string:**

```heex
<.button class="w-full">Send</.button>
<.button class={@errors != [] && "border-rose-400" || "w-full"}>Send</.button>
```

The `&&` / `||` idiom keeps it a single string: when the condition is
truthy you get the error class, otherwise the default. It is terse; if the
expression gets hard to read, compute it in the template with `assigns`
first.

**Component declares `:list` → pass a list:**

```heex
<.thing class={["w-full", @errors != [] && "border-rose-400"]} />
```

Note that `["a", false]` is fine when the component accepts `:any` or
`:list` — HEEx drops falsy entries from class lists, so a `false` entry
does not render as the string `"false"`. When the component declares
`:string`, a list is not accepted at all, falsy entries or not.

**Component declares `:any` → either works.** Prefer the list form: it is
what `~w()` produces and it composes better.

## Which shape does a given component declare?

Look at the component's `attr` declaration:

```bash
grep -n "attr :class" lib/my_app_web/components/*.ex
```

The `~w()` default in the declaration tells you the expected shape:

- `attr :class, :string, default: ~w()` → default is a **list** but the
  declared type is `:string`. This is the confusing case: Phoenix 1.8's
  own core components look like this. **Pass a string.**
- `attr :class, :list, default: []` → **pass a list.**

When a component's declaration and its default disagree, follow the
**declared type**, not the default. The default is often a bug in the
component; the declared type is what the compiler enforces.

In blackgem_v2 the concrete case is `<.icon>`: it declares
`attr :class, :string, default: "size-4"` — a string default, matching
the type. And `<.input>` declares `:any`, so it takes either.

## When you hit this in blackgem_v2

The `<.button>` and `<.icon>` components from `core_components.ex` are the
ones that bite — both declare `:string`. `bg_web`'s forms use them
heavily, and `mix precommit` runs `compile --warnings-as-errors` (and
`mix test --warnings-as-errors`), so one mismatched `class` attribute
fails the whole gate.

The cheapest way to find every offender in a diff:

```bash
mix compile --force --warnings-as-errors 2>&1 | grep -A3 "mismatched\|attribute class"
```

That prints the file and line of each one. Fix them; do not silence them
with `--no-warnings-as-errors` — that flag is exactly the thing the gate
exists to prevent.