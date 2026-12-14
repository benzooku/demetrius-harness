"""Kernel of a matrix over Q or over F_p (p prime), by row reduction.

Used to check claims like "L(A,0) = {0}" or "the kernel has two elements"
before handing them over, and to build own counterexamples for a Lernnotiz.

Usage:
    python3 scripts/kernel_check.py            # self-test, prints PASS/FAIL
    python3 scripts/kernel_check.py --q "[[1,1],[1,1]]"
    python3 scripts/kernel_check.py --p 2 "[[1,1],[1,1]]"

Prints: rank, nullity, a basis of the kernel, and the kernel size when finite.
"""

import argparse
import sys
from fractions import Fraction


def _reduce(rows, modulus=None):
    """Gauss-Jordan. Returns (pivot columns, reduced rows)."""
    rows = [list(r) for r in rows]
    if not rows:
        return [], []
    n = len(rows[0])
    pivots = []
    r = 0
    for c in range(n):
        if r >= len(rows):
            break
        piv = next((i for i in range(r, len(rows))
                    if (rows[i][c] % modulus != 0 if modulus else rows[i][c] != 0)), None)
        if piv is None:
            continue
        rows[r], rows[piv] = rows[piv], rows[r]
        inv = (1 / rows[r][c]) if modulus is None else pow(int(rows[r][c]), -1, modulus)
        rows[r] = [(v * inv) % modulus if modulus else v * inv for v in rows[r]]
        for i in range(len(rows)):
            if i != r and (rows[i][c] % modulus != 0 if modulus else rows[i][c] != 0):
                f = rows[i][c]
                rows[i] = [(a - f * b) % modulus if modulus else a - f * b
                           for a, b in zip(rows[i], rows[r])]
        pivots.append(c)
        r += 1
    return pivots, rows


def kernel(rows, modulus=None):
    """Basis of {x : Ax = 0} as a list of vectors."""
    pivots, red = _reduce(rows, modulus)
    n = len(rows[0])
    free = [c for c in range(n) if c not in pivots]
    basis = []
    for f in free:
        v = [0] * n
        v[f] = 1
        for r, p in enumerate(pivots):
            v[p] = (-red[r][f]) % modulus if modulus else -red[r][f]
        basis.append(v)
    return basis


def kernel_size(rows, p):
    """Number of solutions of Ax = 0 over F_p."""
    return p ** len(kernel(rows, p))


def _selftest():
    ok = True

    def check(name, got, want):
        nonlocal ok
        good = got == want
        ok = ok and good
        print(f"{'PASS' if good else 'FAIL'}  {name}: got {got}, want {want}")

    # over Q
    check("kernel of [[1,1],[1,1]] has dimension 1",
          len(kernel([[1, 1], [1, 1]])), 1)
    check("kernel of identity is trivial",
          kernel([[1, 0], [0, 1]]), [])
    check("kernel of zero matrix has dimension 2",
          len(kernel([[0, 0], [0, 0]])), 2)

    # over F_2
    check("F_2 kernel of [[1,1],[1,1]] has 2 elements",
          kernel_size([[1, 1], [1, 1]], 2), 2)
    check("F_2 kernel of identity is trivial",
          kernel_size([[1, 0], [0, 1]], 2), 1)

    # a nontrivial kernel vector really solves the system
    A = [[1, 1], [1, 1]]
    for v in kernel(A):
        assert all(sum(a * x for a, x in zip(row, v)) == 0 for row in A)
    print("PASS  every returned basis vector satisfies Ax = 0")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--p", type=int, default=None, help="prime modulus; omit for Q")
    ap.add_argument("matrix", nargs="?", help="nested list literal")
    args = ap.parse_args()

    if args.matrix is None:
        sys.exit(0 if _selftest() else 1)

    rows = eval(args.matrix, {"__builtins__": {}})  # trusted literal from the operator
    if args.p:
        rows = [[Fraction(v) % args.p for v in row] for row in rows]
    basis = kernel(rows, args.p)
    rank = len(rows[0]) - len(basis)
    print(f"rank {rank}, nullity {len(basis)}")
    print("kernel basis:", basis)
    if args.p:
        print("kernel size:", args.p ** len(basis))
    sys.exit(0 if all(
        all(sum(a * x for a, x in zip(row, v)) % (args.p or 1) == 0 for row in rows)
        for v in basis) else 1)


if __name__ == "__main__":
    main()
