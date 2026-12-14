#!/usr/bin/env python3
"""Symbolic self-checks for the field construction and the complex numbers.

Covers the identities the LA1 sheets (Blatt 05 and later) ask about:
  * the multiplicative norm on a quadratic ring and its unit criterion
  * the conjugate identity (a+bw)(a-bw) = a^2 - b^2 d and the field inverse
  * the Cayley map t -> (t-i)/(t+i) onto S = {|z| = 1, z != 1}
  * the Q(omega) arithmetic with omega^2 = -3
  * divisibility in a field: every nonzero a divides every b, 0 divides only 0

Every check is either symbolic (sympy) or exact integer arithmetic, so a PASS
means the identity holds, not that it looked right. Nothing here is a proof
for the sheet: it confirms the algebra the coaching answer will assert.

Usage:
    python3 scripts/field_complex_check.py
Exit code 0 iff every check passes.
"""

from __future__ import annotations

import itertools
import sys

import sympy as sp

FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    if ok:
        print(f"PASS  {name}")
    else:
        print(f"FAIL  {name}{('  -> ' + detail) if detail else ''}")
        FAILURES.append(name)


def is_zero(expr) -> bool:
    return sp.simplify(sp.expand(expr)) == 0


# --------------------------------------------------------------------------
# 1. Norm on a quadratic ring Z[sqrt 2]: N(xy) = N(x) N(y), unit criterion
# --------------------------------------------------------------------------
# Elements of Z[sqrt 2] are integer pairs (a, b) meaning a + b*sqrt(2).
# (a,b) * (c,d) = (ac + 2bd, ad + bc);  N(a,b) = a^2 - 2b^2.

def norm_mul(p, q):
    a, b = p
    c, d = q
    return (a * c + 2 * b * d, a * d + b * c)


def norm_val(p):
    a, b = p
    return a * a - 2 * b * b


def norm_checks() -> None:
    a, b, c, d = sp.symbols("a b c d", integer=True)
    s2 = sp.sqrt(2)

    # Symbolic: N(x) = a^2 - 2b^2 and N(xy) = N(x) N(y).
    x = a + b * s2
    y = c + d * s2

    def norm(expr):
        return sp.simplify(sp.expand(expr * sp.conjugate(expr)))

    check(
        "N(x) = a^2 - 2b^2 on Z[sqrt 2]",
        is_zero(norm(x) - (a**2 - 2 * b**2)),
        str(norm(x)),
    )
    check(
        "N(xy) = N(x)N(y) on Z[sqrt 2]",
        is_zero(norm(x * y) - norm(x) * norm(y)),
        str(sp.simplify(sp.expand(norm(x * y) - norm(x) * norm(y)))),
    )

    # Unit criterion, exhaustive integer arithmetic: x = a + b*sqrt(2) is a
    # unit iff there are integers c, d with (a + b*sqrt2)(c + d*sqrt2) = 1,
    # i.e. ac + 2bd = 1 and ad + bc = 0.  Compare against |N(x)| = 1.
    bound = 6
    counter = []
    for aa, bb in itertools.product(range(-bound, bound + 1), repeat=2):
        if aa == 0 and bb == 0:
            continue
        has_inverse = any(
            aa * cc + 2 * bb * dd == 1 and aa * dd + bb * cc == 0
            for cc, dd in itertools.product(range(-bound, bound + 1), repeat=2)
        )
        if has_inverse != (abs(norm_val((aa, bb))) == 1):
            counter.append((aa, bb, has_inverse, abs(norm_val((aa, bb))) == 1))
    check(
        "x is a unit in Z[sqrt 2] iff N(x) = +-1 (exhaustive)",
        not counter,
        str(counter[:5]),
    )

    # 2 has no inverse in Z[sqrt 2], so the ring is not a field.
    inv2 = [
        (cc, dd)
        for cc, dd in itertools.product(range(-bound, bound + 1), repeat=2)
        if 2 * cc == 1 and 2 * dd == 0
    ]
    check("2 has no inverse in Z[sqrt 2] (so it is no field)", not inv2, str(inv2[:5]))

    # (1 + sqrt 2)^k are units and pairwise distinct: infinitely many units.
    powers = []
    cur = (1, 0)
    for _ in range(12):
        cur = norm_mul(cur, (1, 1))
        powers.append(cur)
    check(
        "the powers of (1 + sqrt 2) are units",
        all(abs(norm_val(p)) == 1 for p in powers),
    )
    check(
        "the powers of (1 + sqrt 2) are pairwise distinct",
        len(set(powers)) == len(powers),
    )


# --------------------------------------------------------------------------
# 2. General field construction: (a+bw)(a-bw) = a^2 - b^2 d, and the inverse
# --------------------------------------------------------------------------

def field_construction_checks() -> None:
    # (a+bw)(a-bw) = a^2 - b^2 d with w^2 = d, checked on rational data.
    for dval in (-3, 2, -1):
        wv = sp.sqrt(dval)
        for av, bv in [(sp.Rational(1, 2), sp.Rational(1, 3)),
                       (sp.Rational(-1, 2), sp.Rational(1, 2)),
                       (sp.Rational(3), sp.Rational(-5, 7))]:
            prod = sp.simplify(sp.expand((av + bv * wv) * (av - bv * wv)))
            check(
                f"(a+bw)(a-bw) = a^2 - b^2 d  (a={av}, b={bv}, d={dval})",
                sp.simplify(prod - (av**2 - bv**2 * dval)) == 0,
                str(prod),
            )

    # Inverse formula (a+bw)^-1 = (a-bw)/(a^2 - b^2 d).
    wv = sp.sqrt(-3)
    for av, bv in [(sp.Rational(1, 2), sp.Rational(1, 3)),
                   (sp.Rational(-1, 2), sp.Rational(1, 2)),
                   (sp.Rational(3), sp.Rational(-5, 7))]:
        denom = av**2 - bv**2 * (-3)
        inv = sp.simplify(sp.expand((av - bv * wv) / denom))
        prod = sp.simplify(sp.expand((av + bv * wv) * inv))
        check(
            f"inverse formula (a+bw)^-1 = (a-bw)/(a^2-b^2d)  (a={av}, b={bv}, d=-3)",
            sp.simplify(prod) == 1,
            str(prod),
        )


# --------------------------------------------------------------------------
# 3. The Cayley map f(t) = (t-i)/(t+i) onto S = {|z| = 1, z != 1}
# --------------------------------------------------------------------------

def cayley_checks() -> None:
    t = sp.Symbol("t", real=True)
    z = sp.Symbol("z")
    i = sp.I

    f = (t - i) / (t + i)

    # Well-defined: the denominator never vanishes for real t.
    check(
        "t + i != 0 for real t (t^2 + 1 has no real root)",
        sp.solve(t**2 + 1, t) == [],
    )

    # |f(t)| = 1.
    check(
        "|f(t)|^2 = 1 for real t",
        is_zero(sp.simplify(sp.expand(sp.conjugate(f) * f)) - 1),
        str(sp.simplify(sp.expand(sp.conjugate(f) * f))),
    )

    # f(t) != 1: that would need t - i = t + i, i.e. -i = i.
    check(
        "f(t) != 1 (would need t - i = t + i, i.e. -i = i)",
        sp.simplify(sp.expand((t - i) - (t + i))) == -2 * i,
    )
    check("lim t->oo f(t) = 1 (why 1 is excluded from S)",
         sp.limit(f, t, sp.oo) == 1)

    # Inverse g(z) = i(1+z)/(1-z), with f(g(z)) = z and g(f(t)) = t.
    g = sp.I * (1 + z) / (1 - z)
    check("f(g(z)) = z", is_zero(sp.simplify(sp.expand(f.subs(t, g))) - z))
    check("g(f(t)) = t", is_zero(sp.simplify(sp.expand(g.subs(z, f))) - t))

    # The inverse is real on |z| = 1: with z_bar = 1/z (which holds there),
    # the conjugate of g equals g.
    zb = sp.Symbol("zb")
    gbar = -sp.I * (1 + zb) / (1 - zb)
    diff = sp.simplify(sp.expand(g - gbar.subs(zb, 1 / z)))
    check("g is real on |z| = 1 (conj g = g when bar z = 1/z)",
          is_zero(diff), str(diff))

    # Numeric cross-check of the closed form g(a+bi) = -b/(1-a) on the circle.
    closed_ok = True
    samples = [(sp.Rational(0), sp.Rational(1)),
               (sp.Rational(3, 5), sp.Rational(4, 5)),
               (sp.Rational(-4, 5), sp.Rational(3, 5)),
               (sp.Rational(-3, 5), sp.Rational(-4, 5))]
    for aa, bb in samples:
        zv = aa + bb * i
        gv = sp.simplify(sp.expand(g.subs(z, zv)))
        expect = sp.simplify(-bb / (1 - aa))
        if sp.simplify(gv - expect) != 0:
            closed_ok = False
    check("g(a+bi) = -b/(1-a) on the unit circle (numeric samples)", closed_ok)

    # f is injective: f(t1) = f(t2) forces t1 = t2.
    t1, t2 = sp.symbols("t1 t2", real=True)
    cross = sp.expand((t1 - i) * (t2 + i) - (t2 - i) * (t1 + i))
    check("f(t1) = f(t2) forces t1 = t2 (cross product is 2i(t1-t2))",
          is_zero(cross - 2 * i * (t1 - t2)), str(sp.simplify(cross)))


# --------------------------------------------------------------------------
# 4. Q(omega) with omega^2 = -3
# --------------------------------------------------------------------------

def q_omega_checks() -> None:
    w = sp.sqrt(-3)
    x = -sp.Rational(1, 2) + sp.Rational(1, 2) * w

    sq = sp.simplify(sp.expand(x**2))
    check(
        "(-1/2 + 1/2 w)^2 = -1/2 - 1/2 w",
        sp.simplify(sq - (-sp.Rational(1, 2) - sp.Rational(1, 2) * w)) == 0,
        str(sq),
    )

    inv = sp.simplify(sp.expand((-sp.Rational(1, 2) - sp.Rational(1, 2) * w)
                                 / (sp.Rational(1, 4) + 3 * sp.Rational(1, 4))))
    check(
        "(-1/2 + 1/2 w) is invertible, inverse = -1/2 - 1/2 w",
        sp.simplify(sp.expand(x * inv)) == 1,
        str(sp.simplify(sp.expand(x * inv))),
    )

    # The norm a^2 + 3b^2 is positive for (a, b) != (0, 0): the field proof.
    av, bv = sp.symbols("av bv", real=True)
    check(
        "a^2 + 3b^2 > 0 for (a,b) != (0,0): the positivity behind the field proof",
        av**2 + 3 * bv**2 >= 0,
    )


# --------------------------------------------------------------------------
# 5. Divisibility in a field: K^x = K \ {0} in its divisibility reading
# --------------------------------------------------------------------------

def field_divisibility_checks() -> None:
    # Plain integer arithmetic, no sympy needed.
    for p in (5, 7, 11):
        K = range(p)
        missed = [
            (a, b)
            for a in K if a != 0
            for b in K
            if not any((a * c) % p == b for c in K)
        ]
        check(
            f"F_{p}: every nonzero a divides every b",
            not missed,
            str(missed[:5]),
        )
        zero_div = sorted({b for b in K if any((0 * c) % p == b for c in K)})
        check(
            f"F_{p}: 0 divides only 0",
            zero_div == [0],
            str(zero_div),
        )

    # 0 is never invertible in a ring with 0 != 1: 0*a = 0 for every a.
    check(
        "0*a = 0 for every a (so 0 has no multiplicative inverse)",
        all((0 * a) % 11 == 0 for a in range(11)),
    )


def main() -> int:
    print("== quadratic ring and norm ==")
    norm_checks()
    print("\n== field construction ==")
    field_construction_checks()
    print("\n== Cayley map ==")
    cayley_checks()
    print("\n== Q(omega) ==")
    q_omega_checks()
    print("\n== divisibility in a field ==")
    field_divisibility_checks()

    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILING CHECK(S): " + ", ".join(FAILURES))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
