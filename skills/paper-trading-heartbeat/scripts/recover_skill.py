#!/usr/bin/env python3
"""Recover paper-trading-heartbeat/SKILL.md from the session database.

WHY THIS EXISTS
---------------
On 2026-10-28 a scripted edit truncated SKILL.md to 0 bytes:

    open(p, 'w').write(s.replace(old, new))   # the `open` truncates
                                               # BEFORE the expression
                                               # is evaluated; a raise
                                               # in between loses the file

The skill lived OUTSIDE any git repo, so there was no backup, and the
`lena` profile's copy was 5 days stale (pre-refactor). The file was
recovered by replaying the recorded mutations out of the Hermes
session database -- see the module docstring of the rebuild step
below for the method.

This script automates that recovery so it is not a one-off.

HOW IT WORKS
------------
1. Find the newest `skill_view` tool result in the session DB whose
   content contains the skill. That is a full snapshot of the file at
   that point in time -- the base.
2. Replay every recorded mutation AFTER that snapshot, in message
   order:
     * `patch(path, old, new)` calls found in execute_code bodies --
       applied directly to the reconstructed text;
     * self-contained python blocks that read and write the file --
       executed against a COPY, with a stub `hermes_tools` module, so
       they run exactly as they did originally.
3. Normalize: drop duplicate lessons and put the 8-series into
   canonical order.

Usage:
    python3 scripts/recover_skill.py [--dry-run] [--out PATH]

The recovered file is written to --out (default: a timestamped file in
the skill directory). It does NOT overwrite the live skill unless
--install is given.

Author: written after the 2026-10-28 truncation incident.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

SKILL_ABS = "~/.hermes/skills/paper-trading-heartbeat/SKILL.md"
STATE_DB = "~/.hermes/state.db"
STUB_DIR = "/tmp/replay_stub"

# Canonical lesson order for the 8-series, with a unique title
# fragment per lesson (the fragment must be in the lesson's TITLE, not
# its body -- lesson 8's body quotes lesson 8e's title).
TITLES = {
    "8":   "A SINGLE-ORDER backtest measures",
    "8a":  "shell gate with a python",
    "8b":  "A position dict that omits",
    "8c":  'A "since start" return hides',
    "8d":  "A cron expression is in LOCAL time",
    "8e":  "produces exactly 0.00%",
    "8f":  "does NOT apply the universe restriction",
    "8g":  "whose parameter is INERT",
    "8h":  "A RE-IMPLEMENTATION of a backtest harness",
    "8i":  "A VALIDATED SIGNAL THAT ONLY AN LLM CAN ACT ON",
    "8j":  "ENTERS AT THE CLOSE OF THE BAR",
    "8k":  "does not model the live RISK GATE",
    "8l":  "OUT-OF-SAMPLE ROW IS BIT-IDENTICAL",
    "8m":  "THE TEST SUITE MAY BE WRITING",
    "8n":  "A FIXED SELECTION ORDER DOES NOT JUST PICK BADLY",
    "8o":  "THE RESEARCH HARNESS WILL DRIFT",
    "8p":  "WHEN A BACKTEST FIGURE IS RETRACTED",
    "8q":  "A HIGHER CONCURRENCY THAT BEATS",
    "8r":  "TEST YOUR SIGNAL AGAINST NO-FILTER-AT-ALL",
    "8s":  "PENDING ORDERS MUST BE CHARGED",
    "8t":  "WITH NO `else` MAKES FAILURE INVISIBLE",
    "8u":  "THE CONTROL ARM OF A COMPARISON",
    "8v":  "TRUNCATES THE FILE BEFORE THE WRITE",
    "8w":  "A DISTRIBUTION OVER SEEDS ONLY EXISTS",
    "8x":  "MUST BE BUILT FROM REAL CURVES",
    "8y":  'THE "HONEST BAR" OF A STUDY',
    "8z":  "A SINGLE WINDOW IS NOT A VERDICT",
    "8aa": "AUDIT THE WHOLE DEFECT CLASS",
    "8ab": 'A ROW LABELLED "SHIPPED"',
    "8ac": "A RULE THAT IS PRINTED BUT NOT APPLIED",
    "8ad": "A STALE BASELINE IS THE MOST DANGEROUS",
}
ORDER = list(TITLES.keys())

STUB_SOURCE = '''
import os, subprocess

WORK = os.environ["REPLAY_WORKFILE"]


def patch(path, old_string, new_string, **kw):
    if not str(path).endswith("SKILL.md"):
        raise ValueError("stub only handles SKILL.md: " + str(path))
    with open(WORK) as f:
        cur = f.read()
    if old_string not in cur:
        raise ValueError("old_string not found")
    with open(WORK, "w") as f:
        f.write(cur.replace(old_string, new_string, 1))
    return {"success": True}


def write_file(path, content, **kw):
    if not str(path).endswith("SKILL.md"):
        raise ValueError("stub only handles SKILL.md: " + str(path))
    with open(WORK, "w") as f:
        f.write(content)
    return {"success": True}


def terminal(command, **kw):
    p = subprocess.run(["bash", "-lc", command], capture_output=True,
                       text=True, timeout=300)
    return {"output": p.stdout, "exit_code": p.returncode,
            "stderr": p.stderr}
'''


def literal(node, env):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return env.get(node.id)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a = literal(node.left, env)
        b = literal(node.right, env)
        if a is not None and b is not None:
            return a + b
    if isinstance(node, ast.JoinedStr):
        parts = []
        for v in node.values:
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                parts.append(v.value)
            else:
                return None
        return "".join(parts)
    return None


def env_of(tree):
    e = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and \
                isinstance(node.targets[0], ast.Name):
            v = literal(node.value, e)
            if v is not None:
                e[node.targets[0].id] = v
    return e


def find_base():
    """Newest skill_view snapshot containing the 8-series."""
    import sqlite3
    c = sqlite3.connect(STATE_DB)
    cur = c.cursor()
    cur.execute("""select id, content from messages
                   where tool_name='skill_view'
                   and content like '%paper-trading-heartbeat%'
                   order by id desc""")
    for mid, content in cur.fetchall():
        try:
            d = json.loads(content)
        except Exception:
            continue
        sk = d.get("content") or ""
        if "8k." in sk and "8j." in sk:
            return mid, sk
    return None, None


def find_bodies():
    """Every execute_code body that touches SKILL.md, in order."""
    import sqlite3
    c = sqlite3.connect(STATE_DB)
    cur = c.cursor()
    cur.execute("""select id, tool_calls from messages
                   where tool_calls is not null and tool_calls != ''
                   order by id""")
    seen = {}
    for mid, tc in cur.fetchall():
        try:
            calls = json.loads(tc)
        except Exception:
            continue
        if isinstance(calls, dict):
            calls = [calls]
        for call in calls:
            fn = call.get("function", {})
            if fn.get("name") != "execute_code":
                continue
            try:
                a = json.loads(fn.get("arguments"))
            except Exception:
                continue
            code = a.get("code", "")
            if "paper-trading-heartbeat/SKILL.md" in code:
                seen[mid] = code
    return [(m, seen[m]) for m in sorted(seen)]


def rebuild(base, bodies):
    workdir = tempfile.mkdtemp()
    workfile = os.path.join(workdir, "SKILL.md")
    with open(workfile, "w") as f:
        f.write(base)

    stub_dir = os.path.join(workdir, "stub")
    os.makedirs(stub_dir, exist_ok=True)
    with open(os.path.join(stub_dir, "hermes_tools.py"), "w") as f:
        f.write(STUB_SOURCE)
    env = dict(os.environ)
    env["REPLAY_WORKFILE"] = workfile
    env["PYTHONPATH"] = stub_dir + ":" + env.get("PYTHONPATH", "")

    n_patch = n_block = 0
    problems = []
    for mid, code in bodies:
        try:
            tree = ast.parse(code)
        except SyntaxError:
            problems.append((mid, "unparseable"))
            continue
        e = env_of(tree)

        if "patch(" in code and ".write(" not in code:
            cur = open(workfile).read()
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fn = node.func
                if (getattr(fn, "id", None) or
                        getattr(fn, "attr", None)) != "patch":
                    continue
                if len(node.args) < 3:
                    continue
                path = literal(node.args[0], e)
                if path is None or not path.endswith("SKILL.md"):
                    continue
                old = literal(node.args[1], e)
                new = literal(node.args[2], e)
                if old is None or new is None or old == new:
                    continue
                if old not in cur:
                    problems.append((mid, "old-not-found: " + old[:50]))
                    continue
                cur = cur.replace(old, new, 1)
                n_patch += 1
            with open(workfile, "w") as f:
                f.write(cur)
            continue

        if ".write(" not in code or SKILL_ABS not in code:
            continue
        patched = code.replace(SKILL_ABS, workfile)
        r = subprocess.run([sys.executable, "-c", patched],
                           capture_output=True, text=True, timeout=300,
                           env=env, cwd=stub_dir)
        if r.returncode == 0:
            n_block += 1
        else:
            err = r.stderr.strip().splitlines()
            problems.append((mid, "FAIL: " + (err[-1] if err else "?")[:110]))

    return open(workfile).read(), n_patch, n_block, problems


def normalize(c):
    """Drop duplicate lessons; relabel the 8-series into canonical order."""
    block_re = re.compile(
        r"^(\d+[a-z]*)\. \*\*(.*?)(?=^\d+[a-z]*\. \*\*|\Z)", re.M | re.S)
    identified = {}
    drop = []
    for m in block_re.finditer(c):
        body = m.group(2)
        for canon, frag in TITLES.items():
            if frag in body[:400]:
                if canon in identified:
                    drop.append((m.start(), m.end()))
                else:
                    identified[canon] = (m.start(), m.end(), body)
                break
    for s, e in sorted(drop, key=lambda x: -x[0]):
        c = c[:s] + c[e:]

    block_re = re.compile(
        r"^(\d+[a-z]*)\. \*\*(.*?)(?=^\d+[a-z]*\. \*\*|\Z)", re.M | re.S)
    spans = {}
    for m in block_re.finditer(c):
        body = m.group(2)
        for canon, frag in TITLES.items():
            if frag in body[:400]:
                spans[canon] = (m.start(), m.end(), body)
                break
    if not spans:
        return c, []
    first_s = min(s for s, e, b in spans.values())
    run_end = max(e for s, e, b in spans.values() if s >= first_s)
    head, tail = c[:first_s], c[run_end:]
    parts = []
    for canon in ORDER:
        if canon in spans:
            s, e, body = spans[canon]
            parts.append(f"{canon}. **{body}")
    return head + "\n".join(parts) + tail, sorted(set(ORDER) - set(spans))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true",
                    help="overwrite the live SKILL.md (backs up first)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    base_id, base = find_base()
    if base is None:
        print("No skill_view snapshot with the 8-series found in the DB.",
              file=sys.stderr)
        return 1
    print(f"base snapshot: message {base_id}, {len(base)} bytes")

    bodies = find_bodies()
    print(f"recorded bodies touching SKILL.md: {len(bodies)}")

    after = [(m, c) for m, c in bodies if m > base_id]
    print(f"bodies after the base: {len(after)}")

    out, n_patch, n_block, problems = rebuild(base, after)
    print(f"patch() calls applied: {n_patch}")
    print(f"rewrite blocks run   : {n_block}")
    if problems:
        print(f"problems ({len(problems)}):")
        for p in problems:
            print("   ", p)

    out, missing = normalize(out)
    print(f"normalized: {len(out)} bytes")
    if missing:
        print(f"lessons NOT recovered: {missing}")
    labels = re.findall(r"^(\d+[a-z]*)\. \*\*", out, re.M)
    got = [l for l in labels if l.startswith("8")]
    print("8-series:", got)

    # Report anything the LIVE file has that the replay could not
    # know about -- e.g. a lesson added by hand after the last
    # recorded session message. The replay can only recover what was
    # RECORDED, so this delta is the caller's job to re-apply.
    if os.path.exists(SKILL_ABS):
        live = open(SKILL_ABS).read()
        live_labels = [l for l in re.findall(r"^(\d+[a-z]*)\. \*\*", live, re.M)
                       if l.startswith("8")]
        extra = [l for l in live_labels if l not in got]
        if extra:
            print("NOTE: the live file also has " + ", ".join(extra) +
                  " -- added live AFTER the last recorded session "
                  "message, so the replay cannot know about it. "
                  "Re-apply those by hand.")

    dest = args.out or (SKILL_ABS + ".recovered")
    with open(dest, "w") as f:
        f.write(out)
    print("written:", dest)

    if args.install:
        shutil.copy2(SKILL_ABS, SKILL_ABS + ".bak-preinstall")
        shutil.copy2(dest, SKILL_ABS)
        print("INSTALLED over", SKILL_ABS, "(backup at .bak-preinstall)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
