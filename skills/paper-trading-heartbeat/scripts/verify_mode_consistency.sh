#!/usr/bin/env bash
# verify_mode_consistency.sh
#
# Fast (≤10s) sanity check that the trading-service heartbeat is in
# the mode its env file says it is. Compares:
#   1. ~/.hermes/env/alpaca.env → TRADING_DRY_RUN value
#   2. Last 3 `note` events in today's data/audit/YYYY-MM-DD.jsonl → mode
# and prints whether they agree.
#
# USE WHEN: the user (or anyone) asks "why is the heartbeat in dryrun
# mode again?" — run this BEFORE touching the env. It catches the
# ghost-mode notes pattern (env=0 but audit says dry-run) so you
# don't blindly flip an env that's already correct.
#
# Outputs a single status line per check + a one-line summary:
#   ENV:        TRADING_DRY_RUN=0  → live
#   AUDIT (today's last 3 notes):
#     14:06 UTC  mode=dry-run   decision=trim_mrna_dry_run_only
#     13:06 UTC  mode=dry-run   decision=trim_mrna_dry_run_only
#   DISCREPANCY: env=live (TRADING_DRY_RUN=0) but last N notes claim
#   mode=dry-run. Ghost-mode notes — see pitfall 0a. Do NOT flip
#   the env; the env is correct.
#
# Or:
#   VERDICT: env and last 3 notes agree (live). Heartbeat is in
#   active mode. Nothing to change.

set -euo pipefail

ENV_FILE="${HOME}/.hermes/env/alpaca.env"
AUDIT_DIR="${TRADING_ROOT:-${HOME}/repos/trading-service}/data/audit"
TODAY="$(date -u +%Y-%m-%d)"
AUDIT_FILE="${AUDIT_DIR}/${TODAY}.jsonl"

# 1. Read the env
if [[ ! -r "$ENV_FILE" ]]; then
    echo "ERROR: $ENV_FILE not readable" >&2
    exit 1
fi
ENV_VAL="$(grep -E '^TRADING_DRY_RUN=' "$ENV_FILE" | head -1 | cut -d= -f2)"
ENV_MODE="dry-run"
[[ "${ENV_VAL:-1}" == "0" ]] && ENV_MODE="live"

echo "ENV:        TRADING_DRY_RUN=${ENV_VAL}  → ${ENV_MODE}"

# 2. Read last 3 notes from today's audit
if [[ ! -r "$AUDIT_FILE" ]]; then
    echo "AUDIT:      no file for $TODAY ($AUDIT_FILE)"
    echo
    echo "VERDICT: env=$ENV_MODE. No audit entries today to compare. Nothing to do."
    exit 0
fi

echo "AUDIT (today's last 3 notes):"
# jq is the right tool but keep a python fallback for sandboxes without it
# NOTE: payload shape has historically been either flat
#   {"ts","kind","id","payload":{"mode":..., "decision":..., ...}}
# (correct, post-2026-08-13 commit 2cf9f86) OR double-wrapped
#   {"ts","kind","id","payload":{"payload":{"mode":..., ...}}}
# (legacy Event.now(kind, payload={...}) pitfall-1 bug). The reader
# handles both so historical entries still work.
extract_note='
def get_p(e):
    p = e.get("payload", {})
    if isinstance(p, dict) and isinstance(p.get("payload"), dict):
        return p["payload"]
    return p
[.ts[11:16], get_p(.)["mode"] // "<unset>", get_p(.)["decision"] // "<unset>"]
| @tsv
'
if command -v jq >/dev/null 2>&1; then
    grep '"kind": "note"' "$AUDIT_FILE" \
        | tail -3 \
        | jq -r "$extract_note" \
        | awk '{printf "  %s UTC  mode=%-8s  decision=%s\n", $1, $2, $3}' \
        || echo "  (no note events today)"
else
    grep '"kind": "note"' "$AUDIT_FILE" \
        | tail -3 \
        | python3 -c '
import sys, json
for line in sys.stdin:
    try:
        e = json.loads(line)
        p = e.get("payload", {})
        if isinstance(p, dict) and isinstance(p.get("payload"), dict):
            p = p["payload"]
        ts = e.get("ts", "")[11:16]
        mode = p.get("mode", "<unset>") or "<unset>"
        decision = p.get("decision", "<unset>") or "<unset>"
        print(f"  {ts} UTC  mode={mode:<8s}  decision={decision}")
    except Exception as exc:
        print(f"  (parse error: {exc})")
        '
fi

# 3. Compare — does any of the last 3 notes disagree with the env?
DISAGREE="$(grep '"kind": "note"' "$AUDIT_FILE" \
    | tail -3 \
    | python3 -c '
import sys, json
env_mode = "'"$ENV_MODE"'"
hits = []
for line in sys.stdin:
    try:
        e = json.loads(line)
        p = e.get("payload", {})
        if isinstance(p, dict) and isinstance(p.get("payload"), dict):
            p = p["payload"]
        claim = p.get("mode")
        if claim and claim != env_mode:
            hits.append(e.get("ts", "") + "  " + claim)
    except Exception:
        pass
if hits:
    print("\n".join(hits))
')"

echo
if [[ -n "$DISAGREE" ]]; then
    echo "DISCREPANCY: env=${ENV_MODE} (TRADING_DRY_RUN=${ENV_VAL}) but recent notes claim:"
    echo "$DISAGREE" | sed 's/^/  /'
    echo
    echo "These are ghost-mode notes (pitfall 0a in SKILL.md). The env is"
    echo "correct as-is; the prior agent wrote the wrong mode into the"
    echo "audit log. Do NOT flip the env. Recovery:"
    echo "  - Next tick should re-read the env and log a correction note"
    echo "    naming the prior entries' ids (see inherited-audit-pollution.md)."
    echo "  - Optionally patch the cron prompt to hard-pin the env read."
    exit 2
else
    echo "VERDICT: env and last notes agree (${ENV_MODE}). Heartbeat is in"
    echo "${ENV_MODE} mode. Nothing to change."
    exit 0
fi
