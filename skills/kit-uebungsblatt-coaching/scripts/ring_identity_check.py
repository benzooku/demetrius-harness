#!/usr/bin/env python3
"""Brute-force checker for polynomial identities in Z/nZ.

Use it when a worksheet claim is stated for a commutative ring: verifying over
Q or R hides the commutativity step, because a field has no zero divisors and
no non-commutative behaviour. Z/nZ with a composite n does.

Currently implements the commutative-ring binomial theorem:

    (a + b)^n = sum_{k=0}^{n} C(n,k) a^(n-k) b^k

Usage:
    python3 ring_identity_check.py --mod 4 6 8 --n 8
    python3 ring_identity_check.py --mod 4 6 --n 6 --identity "a^2 + 2ab + b^2"

Exit code 0 if every modulus passes, 1 otherwise.
"""

import argparse
import sys
from itertools import product


def pascal(n):
    """C[i][k] for 0 <= i <= n, with C[i][0] = C[i][i] = 1 and the sheet's
    recursion C[i][k] = C[i-1][k-1] + C[i-1][k] for 1 <= k <= i-1."""
    C = [[0] * (n + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        C[i][0] = 1
        C[i][i] = 1
    for i in range(2, n + 1):
        for k in range(1, i):
            C[i][k] = C[i - 1][k - 1] + C[i - 1][k]
    return C


class Ring:
    def __init__(self, mod):
        self.mod = mod

    def add(self, a, b):
        return (a + b) % self.mod

    def mul(self, a, b):
        return (a * b) % self.mod

    def power(self, x, n):
        """x^0 = 1_R, x^(n+1) = x^n * x, as the sheets define it."""
        r = 1 % self.mod
        for _ in range(n):
            r = self.mul(r, x)
        return r


def check_binomial(mod, n_max):
    """Returns the list of counterexamples (n, a, b, lhs, rhs)."""
    R = Ring(mod)
    C = pascal(n_max)
    bad = []
    for n in range(n_max + 1):
        for a, b in product(range(mod), repeat=2):
            lhs = R.power(R.add(a, b), n)
            rhs = 0
            for k in range(n + 1):
                term = R.mul(C[n][k] % mod, R.mul(R.power(a, n - k), R.power(b, k)))
                rhs = R.add(rhs, term)
            if lhs != rhs:
                bad.append((n, a, b, lhs, rhs))
    return bad


def check_square_expansion(mod, n_max):
    """(a + b)^2 = a^2 + 2ab + b^2 -- the n = 2 case, the warm-up to
    Bemerkung 3.1.6 in the script."""
    R = Ring(mod)
    bad = []
    for a, b in product(range(mod), repeat=2):
        lhs = R.mul(R.add(a, b), R.add(a, b))
        rhs = R.add(R.add(R.power(a, 2), R.mul(2 % mod, R.mul(a, b))), R.power(b, 2))
        if lhs != rhs:
            bad.append((2, a, b, lhs, rhs))
    return bad


IDENTITIES = {
    "binomial": check_binomial,
    "square": check_square_expansion,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod", type=int, nargs="+", default=[4, 6, 8],
                    help="moduli to test in (use composite ones, e.g. 4 6 8)")
    ap.add_argument("--n", type=int, default=8, help="max exponent n")
    ap.add_argument("--identity", choices=sorted(IDENTITIES), default="binomial")
    args = ap.parse_args()

    fn = IDENTITIES[args.identity]
    failed = False
    for mod in args.mod:
        bad = fn(mod, args.n)
        if bad:
            failed = True
            print(f"mod {mod}: FAIL ({len(bad)} counterexamples)")
            for row in bad[:5]:
                print("   n=%d a=%d b=%d lhs=%d rhs=%d" % row)
        else:
            print(f"mod {mod}: PASS (n=0..{args.n}, all a,b)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
