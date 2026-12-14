#!/usr/bin/env python3
"""Polynomial arithmetic over Z/pZ (p prime) for verifying own examples.

Coefficients are low-to-high lists: [4, 3, 1] is 4 + 3X + X^2.

Long division needs an invertible leading coefficient, which every nonzero
polynomial has when p is prime. Over a composite modulus the routine raises,
which is the correct signal: the degree rule and division break there.

Self-test:  python3 scripts/poly_modn.py
"""

from __future__ import annotations


def _trim(c, p):
    c = [x % p for x in c]
    while c and c[-1] == 0:
        c.pop()
    return c or [0]


def poly_eval(c, a, p):
    """Value of sum c[i] * X^i at a, modulo p."""
    acc = 0
    for i, co in enumerate(c):
        acc = (acc + co * pow(a, i, p)) % p
    return acc


def poly_mul(a, b, p):
    """Cauchy product c_k = sum_{i+j=k} a_i b_j."""
    out = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] = (out[i + j] + x * y) % p
    return _trim(out, p)


def poly_divmod(num, den, p):
    """Long division. Returns (quotient, remainder), both trimmed.

    The loop runs over the remaining shifts from the top down, so it terminates
    by construction instead of depending on a coefficient cancelling.
    """
    num = _trim(num, p)
    den = _trim(den, p)
    if den == [0]:
        raise ValueError("division by the zero polynomial")
    d = len(den) - 1
    top = len(num) - 1
    q = [0] * max(top - d + 1, 1)
    for shift in range(top - d, -1, -1):
        f = (num[shift + d] * pow(den[-1], -1, p)) % p
        q[shift] = f
        for i, co in enumerate(den):
            num[shift + i] = (num[shift + i] - f * co) % p
    return _trim(q, p), _trim(num[:d] if d else [0], p)


def poly_roots(c, p):
    """All roots in Z/pZ, ascending. Finite by construction."""
    return [a for a in range(p) if poly_eval(c, a, p) == 0]


def poly_factor(c, p):
    """Walk the linear factors off. Returns (lead, [(root, multiplicity), ...])
    or (lead, None) when a factor of degree > 1 remains."""
    cur = _trim(c, p)
    lead = cur[-1]
    out = []
    for _ in range(len(cur)):
        if len(cur) <= 1:
            break
        r = next((a for a in range(p) if poly_eval(cur, a, p) == 0), None)
        if r is None:
            return lead, None
        mult = 0
        while len(cur) > 1 and poly_eval(cur, r, p) == 0:
            cur, rest = poly_divmod(cur, [(-r) % p, 1], p)
            assert rest == [0], "remainder must vanish at a root"
            mult += 1
        out.append((r, mult))
    return lead, out


def _selftest():
    p = 5
    # (X^2 + 3X + 4)(2X + 1) = 2X^3 + 2X^2 + X + 4
    a, b = [4, 3, 1], [1, 2]
    assert poly_mul(a, b, p) == [4, 1, 2, 2]
    # X^3 + 3X^2 + 4 = (X - 1)(X^2 + 4X + 4) + 3, and f(1) = 3
    q, r = poly_divmod([4, 0, 3, 1], [4, 1], p)
    assert q == [4, 4, 1] and r == [3]
    assert poly_eval([4, 0, 3, 1], 1, p) == 3
    # X^3 + 2X + 3 = (X - 4)^2 (X - 2) in F5
    f = [3, 2, 0, 1]
    assert poly_roots(f, p) == [2, 4]
    lead, fac = poly_factor(f, p)
    assert lead == 1 and sorted(fac) == [(2, 1), (4, 2)]
    # degree rule over a field: Grad(fg) = Grad f + Grad g
    assert len(poly_mul(a, b, p)) - 1 == (len(a) - 1) + (len(b) - 1)
    print("PASS: poly_modn self-test")


if __name__ == "__main__":
    _selftest()
