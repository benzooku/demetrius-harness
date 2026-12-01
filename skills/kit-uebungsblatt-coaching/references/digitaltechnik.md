# Digitaltechnik und Rechnerentwurf (KIT, WS 2026/27)

Course pack: `~/vault/KIT Informatik BSc WS2026-27/Digitaltechnik und
Rechnerentwurf/`

```
01 Themen/          atomic notes, NN-prefixed (01 Entwicklung ... 32 Hammingcode)
00 Übersichten/     chapter overviews
Folien/             VL decks + "Uebung NN - ... - annotiert.pdf"
Uebungsblaetter/    Blatt NN.pdf
```

Notes worth knowing by topic (numbers shift, so list the folder before citing):
Zahlensysteme 06–11, Euklid/Horner 08–10, Vorzeichen/Einer/Zweierkomplement
12–14, Exzess/Offset 15, Festkomma/Gleitkomma 16–17, Normalisierung 18,
Zahlenbereich 20, IEEE-754 23–24, BCD 26, Parität/Hamming 30–32.

Worksheet extraction: the PDF text layer drops base subscripts, so
`376_9` reads as `3769`. Render and read the image when the base matters.

## Task families and how to verify each

| Task | Method | Verification |
|---|---|---|
| Dezimal → andere Basis | Horner oder Euklid | `int(s, base)` round-trip |
| Basis b → Dezimal | Horner-Schema | compare with `Fraction` |
| Basen mit Zweierpotenz-Bezug | Gruppieren in Bit-Gruppen | regroup and compare |
| Zweierkomplement → Dezimal | Bit invertieren, +1 | signed int conversion |
| IEEE-754 lesen | Felder auslesen | `struct.unpack('>f', ...)` |
| IEEE-754 schreiben | Normalisieren, Felder setzen | `struct.pack('>f', ...)` |
| Horner in Basis b | Horner-Schema | compare with `int()` |

## Base conversion: when grouping applies

Grouping (Bits in Blöcke der Größe log2(base)) works **only** when one base is a
power of the other, because the grouping length must divide the other base.

- 2 ↔ 8 (groups of 3), 2 ↔ 16 (groups of 4): direct grouping.
- 16 ↔ 8: **8 is not a power of 16**, so the direct grouping rule does not
  apply and hex digits cannot be re-grouped into octal digits.
- But 16 and 8 are both powers of 2, so route through binary: hex → binary
  (4 bits per digit) → octal (3 bits per group). Still pure grouping, no
  arithmetic. This is shorter than the decimal route the lecture presents, and
  both are acceptable if the Rechenweg is shown.
- Genuinely non-power-of-two bases (3, 7, 10, 25, ...) always go via decimal
  or Horner.

Grouping mechanics: the comma does not count as a position. Pad the integer
part on the left and the fraction part on the right so both sides fill whole
groups. A fraction in a power-of-two base terminates if and only if the
denominator after reduction is a power of the base.

Note: some vault notes say "16 → 8 geht nur über Dezimal". That is imprecise:
the binary intermediate works. If a student cites the note, correct it and name
the path.

## IEEE-754 single (32 Bit): read a bit pattern

Fields: 1 sign bit, 8 exponent bits (bias 127), 23 mantissa bits.

1. Sign bit 31: `Vz = 1` means negative. Nothing else happens, no two's
   complement, no inversion. Magnitude bits are identical to the positive case.
2. Exponent bits 30–23 read as an **unsigned** integer `C`. Not two's
   complement.
3. `Exp = C − 127`.
4. Special cases first: `C = 255` → ∞ (mantissa 0) or NaN. `C = 0` → ±0
   (mantissa 0) or subnormal, value `(-1)^Vz · (M/2^23) · 2^-126` with **no**
   implicit 1.
5. Mantissa bits 22–0 read as `M`. The leading 1 is implicit, so the
   significand is `1 + M/2^23`.
6. `x = (-1)^Vz · (1 + M/2^23) · 2^Exp`.

**Where the bias comes from** (derive it, do not memorize it): the field holds
0–255 unsigned; IEEE reserves code 0 (zero/subnormal) and 255 (∞/NaN), leaving
254 codes. The largest exponent is +127 (largest positive value an 8-bit signed
integer holds, and the one that produces the known float32 max). A symmetric
range −126…+127 uses exactly 254 values. The offset must map code 1 → −126 and
code 254 → +127, which forces `bias = 127`. Formula for both formats:
`bias = 2^(k−1) − 1` with k exponent bits (8 → 127, 11 → 1023). Bias 128 would
put the reserved codes at −128 and +127 and lose the top exponent.

**Why the mantissa is divided by 2^23**: the 23 stored bits are *fraction*
bits. Bit i from the left has integer weight 2^(23−i) but fractional weight
2^−i, so `M/2^23` is exactly the fraction. The implicit leading 1 carries
weight 2^0, hence `1 + M/2^23`. The fraction lies in [0, 1−2^−23), so the
significand lies in [1, 2), which is the normalization condition.

**Exponent algebra**: `2^a · 2^b = 2^(a+b)`, `2^a / 2^b = 2^(a−b)`. Combining
the mantissa fraction with the exponent is a division, so the exponent
**decreases** by 23: `M/2^23 · 2^e = M · 2^(e−23)`. A sum (the `1 +`) cannot be
folded into a power of two at all. Fraction-free form: `(2^23 + M) · 2^(e−23)`.

## IEEE-754 single: write a decimal number

1. Convert the decimal to binary by hand (integer part by powers of two,
   fraction part by repeatedly doubling).
2. Normalize: shift the point so exactly one 1 stands left of it → `1.M · 2^e`.
3. `C = e + 127`.
4. Mantissa: take the bits right of the point, pad to 23. The implicit 1 is not
   stored.
5. Sign bit, then assemble.

**Rounding** (the step that is easy to forget): most decimals are not exactly
representable (0.1 repeats forever in binary). Keep 23 fraction bits and round
the rest. IEEE default is round-to-nearest, ties-to-even. If the dropped part
is > half an ulp round up, < half round down, exactly half round to even.

Short form for the sheet:
`e = floor(log2|x|)`, `C = e + 127`,
`M = round((|x|/2^e − 1) · 2^23)`.

## Normalisierung vs. Subnormalität

Two different questions that get merged into one. Keep them apart in prose.

- **Normalisierung** is an *uniqueness* question. Without it one value has many
  bit patterns (0,001 = 0,0001100…·2⁰ = 0,0011000…·2⁻¹ = …). The rule "first
  digit after the point is 1" gives every value exactly one pattern, so every
  bit pattern can carry a distinct value.
- **Subnormalität** is a *range* question, and an *additional* class with its
  own decoding rule, not an alternative to normalization. It fills the gap
  between 0 and the smallest normal number.

The decoder branches on the exponent field **first**. It does not attach an
implicit 1 and then look at the exponent:

```
C != 0  →  x = (-1)^Vz · (1 + M/2^m) · 2^(C−bias)     normal
C == 0  →  x = (-1)^Vz · (M/2^m)    · 2^(1−bias)     subnormal, no implicit 1
```

`2^(1−bias)` = 2^−126 for single: the subnormal exponent is pinned to the
smallest normal one. Forcing the implicit 1 onto a subnormal pattern changes
the value instead of repairing it. For single, pattern
`0|00000000|10000000000000000000000` (M = 2^22): IEEE gives 2^−127 =
5.877471754111438e−39; with a forced implicit 1 and exp = −127 you get 1.5×
that. Show the factor when he asks.

What the subnormal class trades: exponent code 0 is not "wasted information".
Using it as a normal exponent −127 would cover [2^−127, 2^−126); using it as
subnormal covers (0, 2^−126) with a uniform **absolute** spacing of 2^−149
instead of a relative 2^−23. Price: one bit of relative precision. Gain: 23
bits more downward range. Largest subnormal (1−2^−23)·2^−126 sits directly
below minreal 2^−126, so the ranges abut with no gap.

## 64-Bit-Format (double) und die Zählung in Aufgabe 4.3

Fields: 1 sign, 11 exponent bits (bias 1023), 52 mantissa bits. Exponent codes
0 and 2047 are reserved, so 2046 codes carry normalized numbers.

```
N_norm   = 2 · (2^11 − 2) · 2^52 = 2 · 2046 · 2^52 = 18 428 729 675 200 069 632
N_denorm = 2 · (2^52 − 1)                          =  9 007 199 254 740 990
```

General form for k exponent bits and m mantissa bits:
`N_norm = 2·(2^k − 2)·2^m`, `N_denorm = 2·(2^m − 1)`.

The implicit leading 1 contributes **no extra factor** to either count: it is
a decoding convention, not a stored bit, so it buys one bit of precision per
pattern but adds no patterns. There is no `·2` for the implicit 1, and the
mantissa count stays `2^m`.

Consistency check that belongs in the sheet:
`N_norm + N_denorm + 2(±0) + 2(±∞) + 2·(2^52 − 1)(NaN) = 2^64`.

Do not hand out a bare 2^64 for the normalized count. The two reserved exponent
codes are exactly the argument the task wants.

For 32-bit single: `2·254·2^23 = 4 261 412 864` normalized,
`2·(2^23 − 1) = 16 777 214` subnormal. The 2^32 / 2^31 figures belong to
single, not to the double format the task asks about.

When he asks a counting question, the answer is: the two counts, the one-line
counting rule, and the sum check. Do not append a section on how subnormals
trade range against precision; that is a separate question and belongs to the
answer only when he asks it.

## Verification recipes

```python
import struct
# read: bit pattern -> value
bits = "10011001010000000000000000001000"
val = struct.unpack('>f', bytes(int(bits[i:i+8], 2) for i in range(0, 32, 8)))[0]

# write: value -> bit pattern
b = struct.unpack('>I', struct.pack('>f', -17.75))[0]
print(f"{b:032b}")

# base conversion round-trip
print(int("1EE7", 16), 17347 == int(format(int("1EE7",16), "o")))
```

For fractional parts use `fractions.Fraction` so the comparison is exact, not
float-approximate.

## Vault notes that are imprecise

- "16 → 8 nur über Dezimal" (Zweierpotenzbasen note): the binary intermediate
  works. Correct the note when the student hits it.
- The IEEE-754 detail note covers *reading* in full but only has a four-line
  "Verfahren zum Schreiben" stub. A worked write example (decimal → fields) is
  a genuine gap; offer to add it.
- No vault note covers the 64-bit format at all (bias 1023, 11/52 split, the
  counting for the 64-bit task). Real gap, and he will hit it in the same
  sheet as the single-precision tasks.
- The Normalisierung note and the IEEE-754 detail note never state that
  normalization is an *uniqueness* rule while subnormality is a *range* rule,
  and never frame the subnormal class as "fixed exponent, absolute mantissa".
  He reaches for the confusion himself, so flag it when it comes up.
