# Formal-language notation for GTI worksheets

Source of truth in the vault: `01 Themen/13`, `16`, `18`–`25` (see `vault-map.md`).

## Words and alphabets

- Alphabet $A$: finite, nonempty set of symbols.
- Word over $A$: map $w: [n] \to A$, length $|w| = n$, $[n] = \{1..n\}$, $[0] = \emptyset$.
- $\varepsilon$: the word of length 0, $\varepsilon: \emptyset \to A$. $A^0 = \{\varepsilon\}$,
  so $|\{\varepsilon\}| = 1$ and $\{\varepsilon\} \neq \emptyset$.
- $A^n = \{w \in A^* \mid |w| = n\}$, $|A^n| = |A|^n$.
- $A^* = \bigcup_{i \in \mathbb{N}_0} A^i$: all finite words over $A$.
- $w[i] := w(1)w(2)\dots w(i)$: prefix of length i.
- $|w|_x$: number of occurrences of symbol x in w.

## Concatenation

- $w_1 \cdot w_2$: write words one after another, order matters.
- Not commutative; associative; $\varepsilon$ neutral.
- $w^0 = \varepsilon$, $w^n = w \cdot w^{n-1}$ for $n \geq 1$ (word power).
- For languages: $L_1 \cdot L_2 = \{w_1 w_2 \mid w_1 \in L_1, w_2 \in L_2\}$;
  $L^0 = \{\varepsilon\}$, $L^n = L \cdot L^{n-1}$.

## Closure

- $L^* = \bigcup_{i \in \mathbb{N}_0} L^i$ (Kleene closure), $L^+ = \bigcup_{i \in \mathbb{N}^+} L^i$.
- $L^* = L^0 \cup L^+$, and $\emptyset^* = \{\varepsilon\}$.
- `L⁺` excludes the zero-factor case, not the empty word: if $\varepsilon \in L$ then
  $\varepsilon \in L^1 \subseteq L^+$. `L \ {ε}` is a different set.

## Precedence

`·` binds tighter than `∪`. So `X·Y ∪ Z` reads as `(X·Y) ∪ Z`.
Evaluate innermost-out: closure/star first, then product, then union.

## Choosing between alternatives

- `∪` joins two *sets*. It never joins two words. `x ∪ y` for words is meaningless.
- "This word or that word": `v ∈ {x, y}`, or `v ∈ L₁` when `L₁` is the named set.
- Disjunction is equivalent: `v = x ∨ v = y`.
- For a language: `L = {x} ∪ {y}`.
- A product of two languages is again a language (a set of words), not one word:
  `L₁ · L₂ = { w₁w₂ | w₁ ∈ L₁, w₂ ∈ L₂ }`. To name a single word from it you must
  instantiate the free parameters.
- `{x}^n` for a single word `x` is the singleton language `{(x)^n}`: exactly `n`
  copies, not "arbitrarily many".

## Reading a language definition off the sheet

A definition like `L = {△□}* · {#} ∪ {△△}` is evaluated **innermost-out**, one
operator per step:

1. the closure `{△□}*` — the language of all concatenations of the one word `△□`;
2. the product with `{#}` — append `#` to each of those;
3. the union with `{△△}` — add that one word.

Keep the result symbolic (`{(△□)^n # | n ∈ ℕ₀} ∪ {△△}`) until a count forces
concrete values. Counting facts that drive the answers: an element of `L₂` has at
most one `#`; an element of `L₂²` has at most two.

## Counterexample invariants

To exhibit `w̄ ∈ A* \ L`, find a property that holds for every element of `L`
(hence for every word of `L*`) and violate exactly that property.

- **First symbol.** If every element of `L` starts with `s`, every word of `L*`
  starts with `s`. A word starting with something else is outside.
- **Last symbol.** In `X* · L`, the final factor is an element of `L`, so every
  such word ends on a symbol that occurs at the end of an element of `L`.
- **Forbidden adjacency.** If no element of `L` contains two given symbols next to
  each other, no word of `L*` does either.
- **Parity.** If elements of `L` contribute an even number of some symbol, words
  built from them carry an even count.

## Empty things are not the same thing

- $\varepsilon$: the empty **word** (length 0). $A^0 = \{\varepsilon\}$, so
  $\{\varepsilon\} \neq \emptyset$.
- $\emptyset$: the empty **set** / the empty **language**. As a language it
  contains no word at all, while $\{\varepsilon\}$ contains one word.
- $\emptyset$ as an *element* of a power set: $2^M = \{A \mid A \subseteq M\}$ always
  contains $\emptyset$, since $\emptyset \subseteq M$ for every $M$ (also for
  $M = \emptyset$). This is why $|2^M| = 2^{|M|}$ counts it.
- In $A \cup 2^A$ the two operands hold different kinds of objects: $A$ holds
  objects, $2^A$ holds sets. Their intersection is the set of objects of $A$
  that happen to be subsets of $A$, so
  $|A \cup 2^A| = |A| + |2^A| - |A \cap 2^A|$, and the "sum" identity can fail
  (e.g. $A = \{\{1\}, 2\}$ gives 5 instead of 6).

## Regular expressions

Alphabet of helper symbols $Z = \{\cup, (, ), *, \emptyset\}$; the carrier alphabet $A$
contains none of them. A regular expression over $A$ is a word over $A \cup Z$ built by
exactly these rules, and nothing else is one:

1. $\emptyset$ is an RA.
2. Every $a \in A$ is an RA.
3. If $R_1, R_2$ are RAs, so are $(R_1 \cup R_2)$ and $(R_1 R_2)$.
4. If $R$ is an RA, so is $(R^*)$.

Language of an RA:

$$L(\emptyset) = \emptyset,\quad L(a) = \{a\},\quad L(R_1 \cup R_2) = L(R_1) \cup L(R_2),$$
$$L(R_1 R_2) = L(R_1) \cdot L(R_2),\quad L(R^*) = L(R)^*$$

The star sits on the closing bracket: `(R*)`, not `R*`.

Bracket-saving: outer brackets may be dropped; star before dot before cup; repeated
binary operators are left-associated.

## Worksheet conventions seen in GTI sheets

- `w̄` (w with a bar) is a naming convention for the counterpart word, in worksheets
  usually the one **not** in the language: `w ∈ L`, `w̄ ∈ A* \ L`. Read the sheet's own
  gloss; it is not a defined operator.
- `L(R)` notation for the language of a regular expression R.
- `2^A` is the power set of A, `|2^A| = 2^|A|`.
