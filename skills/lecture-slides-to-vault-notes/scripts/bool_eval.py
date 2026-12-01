#!/usr/bin/env python3
"""Boolesche Formeln aus Notizen auswerten und gegen eine Wahrheitstabelle pruefen.

Warum ein eigener Parser statt einer Regex->Python-Uebersetzung:
  * LaTeX-Operatoren brauchen eine feste Praezedenz. In Python bindet 'and'
    staerker als 'or', was bei \\wedge/\\lor zum falschen Ergebnis fuehrt.
  * 'and'/'or' liefern Truthy-Werte, keine 0/1 - die Formeln werden aber
    als 0/1-Werte gebraucht (z.B. fuer Quersummen).
  * \\neg X muss zu (1 - X) werden, nicht zu 'not X'.
  * Ein Ausdruck wie 'bc' ist eine Konjunktion zweier Variablen (Juxtaposition).

Unterstuetzte Operatoren:
  \\wedge \\land \\cdot \\times   ->  AND
  \\lor    \\vee                   ->  OR
  \\oplus                       ->  XOR
  \\leftrightarrow               ->  XNOR (a == b)
  \\to \\rightarrow \\Rightarrow    ->  IMPLIKATION  ((1-a) | b)
  \\neg \\lnot                    ->  NOT
  \\text{...}                    ->  0  (Konstanten wie 'Bias')

Aufruf:
    python3 bool_eval.py <datei.md> [<marker vor der Formel>]
Beispiel:
    python3 bool_eval.py notiz.md "Segment C"

Ohne eigenes Skript: check(expr, vars, table) bzw. check_equal(...) benutzen.
"""
import re
import sys

TOKEN_RE = re.compile(r"""
    (?P<num>[01])
  | (?P<var>[A-Za-z])
  | (?P<lparen>\()
  | (?P<rparen>\))
  | (?P<and>\\wedge|\\land|\\cdot|\\times)
  | (?P<or>\\lor|\\vee)
  | (?P<xor>\\oplus)
  | (?P<iff>\\leftrightarrow)
  | (?P<imp>\\to|\\rightarrow|\\Rightarrow)
  | (?P<not>\\neg|\\lnot)
  | (?P<assign>=)
  | (?P<ws>\s+)
""", re.X)


def tokenize(tex):
    toks, i = [], 0
    while i < len(tex):
        if tex[i] in "{},!":
            i += 1
            continue
        if tex.startswith("\\,", i) or tex.startswith("\\;", i) or tex.startswith("\\!", i):
            i += 2
            continue
        m = TOKEN_RE.match(tex, i)
        if not m:
            raise AssertionError(f"unbekanntes Zeichen {tex[i]!r} in {tex[:90]!r}")
        i = m.end()
        if m.lastgroup != "ws":
            toks.append((m.lastgroup, m.group()))
    return toks


class Parser:
    def __init__(self, toks):
        self.t = toks
        self.i = 0

    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else (None, None)

    def next(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def expect(self, kind):
        k, v = self.next()
        assert k == kind, f"erwartet {kind}, war {k} ({v})"

    def parse(self):
        e = self.p_iff()
        assert self.i == len(self.t), f"Rest: {self.t[self.i:]}"
        return e

    def p_iff(self):
        left = self.p_imp()
        if self.peek()[0] == "iff":
            self.next()
            right = self.p_imp()
            return lambda env: 1 if left(env) == right(env) else 0
        return left

    def p_imp(self):
        left = self.p_xor()
        if self.peek()[0] == "imp":
            self.next()
            right = self.p_imp()
            return lambda env: (1 - left(env)) | right(env)
        return left

    def p_xor(self):
        left = self.p_or()
        while self.peek()[0] == "xor":
            self.next()
            right = self.p_or()
            left = (lambda l, r: (lambda env: l(env) ^ r(env)))(left, right)
        return left

    def p_or(self):
        left = self.p_and()
        while self.peek()[0] == "or":
            self.next()
            right = self.p_and()
            left = (lambda l, r: (lambda env: l(env) | r(env)))(left, right)
        return left

    def p_and(self):
        left = self.p_unary()
        while True:
            k = self.peek()[0]
            if k == "and":
                self.next()
                right = self.p_unary()
            elif k in ("var", "num", "lparen"):
                right = self.p_unary()          # Juxtaposition = AND
            else:
                break
            left = (lambda l, r: (lambda env: l(env) & r(env)))(left, right)
        return left

    def p_unary(self):
        k, v = self.peek()
        if k == "not":
            self.next()
            inner = self.p_unary()
            return lambda env: 1 - inner(env)
        if k == "lparen":
            self.next()
            e = self.p_iff()
            self.expect("rparen")
            return e
        if k == "assign":                      # 'C = ' Praefix
            self.next()
            return self.p_iff()
        if k == "var":
            self.next()
            name = v
            return lambda env: env[name]
        if k == "num":
            self.next()
            val = int(v)
            return lambda env: val
        raise AssertionError(f"unerwartetes Token {k} ({v})")


def compile_tex(tex):
    """Kompiliert einen LaTeX-Ausdruck zu einer Funktion env->{0,1}."""
    tex = re.sub(r"^\s*[A-Za-z]\s*=\s*", "", tex.strip())
    tex = re.sub(r"\\(?:text|textbf|mathrm|mathbf|operatorname)\{[^}]*\}", "0", tex)
    tex = re.sub(r"\\(?:left|right|displaystyle|big|Big)\b", " ", tex)
    return Parser(tokenize(tex)).parse()


def eval_formula(fn, env):
    v = fn(env)
    assert v in (0, 1), f"Ergebnis nicht 0/1: {v}"
    return v


def check(label, tex, vars_, table):
    """table: dict (Tuple der Variablenwerte) -> erwarteter Wert 0/1."""
    try:
        fn = compile_tex(tex)
    except AssertionError as e:
        print(f"FEHLER {label}: Parser: {e}")
        return False
    bad = []
    for vals, exp in table.items():
        got = eval_formula(fn, dict(zip(vars_, vals)))
        if got != exp:
            bad.append((vals, exp, got))
    if bad:
        print(f"FEHLER {label}: {bad}")
        return False
    print(f"OK   {label}")
    return True


def check_equal(label, tex_a, tex_b, vars_, assignments):
    """Prueft, dass zwei Ausdruecke bei allen Belegungen denselben Wert liefern."""
    try:
        fa, fb = compile_tex(tex_a), compile_tex(tex_b)
    except AssertionError as e:
        print(f"FEHLER {label}: Parser: {e}")
        return False
    bad = []
    for vals in assignments:
        env = dict(zip(vars_, vals))
        va, vb = eval_formula(fa, env), eval_formula(fb, env)
        if va != vb:
            bad.append((vals, va, vb))
    if bad:
        print(f"FEHLER {label}: {bad}")
        return False
    print(f"OK   {label}")
    return True


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    path = sys.argv[1]
    text = open(path, encoding="utf-8").read()
    if len(sys.argv) > 2:
        i = text.index(sys.argv[2])
        text = text[i:]
    blocks = [m.group(1).strip() for m in re.finditer(r"\$\$(.+?)\$\$", text, re.S)]
    print(f"{len(blocks)} Formelbloecke gefunden - bitte mit check() pruefen.")
    for b in blocks:
        print("  ---", b[:100].replace("\n", " "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
