#!/usr/bin/env python3
"""Audit recent Hermes sessions for tool-call spiral signatures.

The narration rarely says "let me check" -- the volume does. This walks
~/.hermes/state.db and reports the sessions whose tool-call pattern looks
like a spiral rather than hard work.

Usage:
    python3 scripts/agent-behavior-audit.py [--days 21] [--top 10]

Exit code is always 0; this is a report, not a gate.
"""
import argparse
import json
import os
import re
import sqlite3
import sys
from collections import Counter

BUILD_RE = re.compile(
    r"^\s*(?:mix\b|pytest\b|npm\s+(?:run|test|build)\b|pnpm\b|yarn\b|npx\b|"
    r"cargo\b|go\s+(?:build|test|vet)\b|make\b|gradle\b|./gradlew\b|mvn\b|"
    r"dotnet\b|tsc\b|webpack\b|vite\b|rollup\b|eslint\b|ruff\b|mypy\b|"
    r"tox\b|nox\b|rspec\b|jest\b|vitest\b|bundle\s+exec\b|"
    r"python\s+-m\s+(?:pytest|unittest)\b|docker\s+(?:build|compose)\b)",
    re.IGNORECASE,
)


def hermes_home():
    return os.environ.get("HERMES_HOME") or os.path.expanduser("~/.hermes")


def open_db(home):
    path = os.path.join(home, "state.db")
    if not os.path.exists(path):
        sys.exit(f"no state.db at {path}")
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def tool_calls(con, session_id):
    rows = con.execute(
        "select content from messages where session_id=? and role='tool'",
        (session_id,),
    ).fetchall()
    cmds = []
    for (content,) in rows:
        if not content:
            continue
        try:
            parsed = json.loads(content)
        except Exception:
            continue
        if isinstance(parsed, dict):
            cmd = parsed.get("command")
            if isinstance(cmd, str):
                cmds.append(cmd)
    return cmds


def longest_build_run(cmds):
    run = best = 0
    for cmd in cmds:
        head = re.split(r"&&|\|\||;", cmd)[0].strip()
        if BUILD_RE.match(head):
            run += 1
            best = max(best, run)
        else:
            run = 0
    return best


def audit(con, days, top):
    cutoff = int(__import__("time").time()) - days * 86400
    sessions = con.execute(
        "select id, source, message_count, tool_call_count, api_call_count, "
        "started_at from sessions where started_at > ? "
        "order by tool_call_count desc limit ?",
        (cutoff, top),
    ).fetchall()

    rows = []
    for sid, source, msgs, tcalls, acalls, started in sessions:
        cmds = tool_calls(con, sid)
        if not cmds:
            continue
        build_share = sum(1 for c in cmds if BUILD_RE.match(re.split(r"&&|\|\||;", c)[0].strip()))
        rows.append(
            {
                "session": sid,
                "source": source,
                "tool_calls": tcalls or len(cmds),
                "api_calls": acalls,
                "build_cmds": build_share,
                "build_share": round(build_share / len(cmds), 2),
                "longest_build_run": longest_build_run(cmds),
                "distinct_cmds": len(set(cmds)),
            }
        )
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=21)
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args()

    con = open_db(hermes_home())
    rows = audit(con, args.days, args.top)

    if not rows:
        print("no sessions with tool calls in the window")
        return

    print(f"{'session':<26} {'src':<9} {'tools':>6} {'api':>5} "
          f"{'build%':>7} {'run':>4} {'uniq':>5}")
    for r in rows:
        print(f"{r['session'][:26]:<26} {r['source'] or '-':<9} {r['tool_calls']:>6} "
              f"{(r['api_calls'] or 0):>5} {r['build_share']:>7} "
              f"{r['longest_build_run']:>4} {r['distinct_cmds']:>5}")

    print("\nSpiral signatures (any one is a flag, all three together is a spiral):")
    print("  build%      high = one command shape dominates")
    print("  run         longest consecutive run of the same command shape")
    print("  uniq        distinct commands vs total calls; low = the same call repeated")
    print("\nNext: references/agent-behavior-tuning.md for the four fix layers.")


if __name__ == "__main__":
    main()
