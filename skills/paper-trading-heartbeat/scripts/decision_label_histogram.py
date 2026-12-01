#!/usr/bin/env python3
"""Decision-label histogram for the paper-trading heartbeat.

Run from the trading-service repo root:

    python3 ~/.hermes/skills/paper-trading-heartbeat/scripts/decision_label_histogram.py
    python3 ~/.hermes/skills/paper-trading-heartbeat/scripts/decision_label_histogram.py --days 5
    python3 ~/.hermes/skills/paper-trading-heartbeat/scripts/decision_label_histogram.py --cap-threshold 40

Reads `data/audit/YYYY-MM-DD.jsonl` (one file per day, append-only),
extracts the `decision` field from every `note` event (handles the
nested-payload variant), and prints:

- A descending-count table of every decision label.
- The percentage of cap-binding variants (`no_trade_at_position_cap*`).
- An exit code of 1 if cap-binding variants exceed the threshold
  (default 40%) so this can be wired into a cron / pre-deploy gate.

Verified 2026-08-21 — the 5/5 cap was 60% of last 12 ticks' decisions,
which triggered the user request to bump `max_positions` to 10.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from collections import Counter


CAP_BINDING_VARIANTS = (
    "no_trade_at_position_cap",
    "no_trade_pre_open_at_position_cap",
    "no_trade_at_position_cap_with_justified_hold",
)


def _extract_decision(payload):
    """`note` payloads sometimes wrap fields under payload.payload."""
    if not isinstance(payload, dict):
        return None
    d = payload.get("decision")
    if d:
        return d
    inner = payload.get("payload")
    if isinstance(inner, dict):
        return inner.get("decision")
    return None


def collect(days: int) -> Counter:
    files = sorted(glob.glob("data/audit/2026-*.jsonl"))[-days:]
    counts: Counter = Counter()
    for path in files:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                if ev.get("kind") != "note":
                    continue
                d = _extract_decision(ev.get("payload", {}))
                if d:
                    counts[d] += 1
    return counts


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--days", type=int, default=10,
                   help="Number of trailing daily JSONL files to scan (default 10)")
    p.add_argument("--cap-threshold", type=float, default=40.0,
                   help="Cap-binding % that exits non-zero (default 40)")
    p.add_argument("--repo", default="~/repos/trading-service",
                   help="Path to trading-service repo (default ~/repos/trading-service)")
    args = p.parse_args(argv)

    os.chdir(args.repo)

    counts = collect(args.days)
    if not counts:
        print(f"_(no decision labels found in last {args.days} day(s))_")
        return 0

    total = sum(counts.values())
    cap_total = sum(counts.get(v, 0) for v in CAP_BINDING_VARIANTS)
    cap_pct = (cap_total / total) * 100 if total else 0

    print(f"Decision labels (last {args.days} trading day(s), total {total}):")
    print()
    print(f"  {'count':>5}  {'pct':>6}  decision")
    print(f"  {'-----':>5}  {'---':>6}  --------")
    for label, n in counts.most_common():
        pct = (n / total) * 100 if total else 0
        print(f"  {n:>5}  {pct:>5.1f}%  {label}")

    print()
    print(f"Cap-binding variants (any of: {', '.join(CAP_BINDING_VARIANTS)}):")
    print(f"  {cap_total}/{total} = {cap_pct:.1f}%")
    threshold = args.cap_threshold
    if cap_pct > threshold:
        print(f"  -> ABOVE threshold {threshold:.0f}% — cap is structurally too tight.")
        print(f"     Consider bumping LIMITS['max_positions'] in src/trading/config.py.")
        return 1
    print(f"  -> within threshold ({threshold:.0f}%). No action.")
    return 0


if __name__ == "__main__":
    sys.exit(main())