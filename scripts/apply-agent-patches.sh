#!/usr/bin/env bash
# Re-apply the MiniMax adaptive-thinking patches to a Hermes source checkout.
#
# Usage: apply-agent-patches.sh [checkout-path]
#
# The checkout path defaults to $HERMES_AGENT_DIR, then $HOME/.hermes/hermes-agent.
#
# This script never runs `hermes update`, never commits, and never switches
# branches. It probes the checkout for the already-applied state and only
# applies the delta when the probe says the patch is missing.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DIST_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DELTA="$DIST_ROOT/patches/hermes-agent/combined-delta.patch"

if [ "$#" -ge 1 ] && [ -n "$1" ]; then
  CHECKOUT="$1"
elif [ -n "${HERMES_AGENT_DIR:-}" ]; then
  CHECKOUT="$HERMES_AGENT_DIR"
else
  CHECKOUT="$HOME/.hermes/hermes-agent"
fi

if [ ! -d "$CHECKOUT" ]; then
  echo "ERROR: Hermes checkout not found: $CHECKOUT" >&2
  exit 1
fi

if [ ! -e "$CHECKOUT/.git" ]; then
  echo "ERROR: not a git repository: $CHECKOUT" >&2
  exit 1
fi

if [ ! -f "$DELTA" ]; then
  echo "ERROR: delta patch not found: $DELTA" >&2
  exit 1
fi

PROBE='from agent.anthropic_endpoints import _model_name_is_minimax_adaptive as f; print([(m, f(m)) for m in ("MiniMax-M3.1-Flash","MiniMax-M3","MiniMax-M4","DeepSeek-Flash")])'

run_probe() {
  cd "$CHECKOUT"
  if [ -x venv/bin/python ]; then
    venv/bin/python -c "$PROBE"
  elif [ -x .venv/bin/python ]; then
    .venv/bin/python -c "$PROBE"
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c "$PROBE"
  else
    echo "ERROR: no python interpreter found in $CHECKOUT" >&2
    return 1
  fi
}

is_applied() {
  local out
  if ! out="$(run_probe 2>/dev/null)"; then
    return 1
  fi
  printf '%s\n' "$out"
  # M3.1-Flash, M4 and the MiniMax-hosted DeepSeek-Flash must all be gated in.
  if printf '%s\n' "$out" | grep -q "('MiniMax-M3.1-Flash', True)" \
     && printf '%s\n' "$out" | grep -q "('MiniMax-M4', True)" \
     && printf '%s\n' "$out" | grep -q "('DeepSeek-Flash', True)"; then
    return 0
  fi
  return 1
}

echo "Hermes checkout: $CHECKOUT"

echo "Probe before:"
if OUT="$(is_applied)"; then
  echo "$OUT"
  echo "STATUS: already applied - nothing to do."
  exit 0
else
  echo "${OUT:-<probe failed: patch not present>}"
  echo "STATUS: patch not live - applying delta."
fi

cd "$CHECKOUT"
echo "Applying: $DELTA"
if git apply --3way "$DELTA"; then
  echo "git apply --3way: OK"
else
  echo "ERROR: git apply --3way failed. The checkout has conflicting changes; resolve by hand." >&2
  exit 1
fi

echo "Probe after:"
OUT="$(run_probe)" || {
  echo "ERROR: probe failed after applying the delta." >&2
  exit 1
}
echo "$OUT"

if printf '%s\n' "$OUT" | grep -q "('MiniMax-M3.1-Flash', True)" \
   && printf '%s\n' "$OUT" | grep -q "('MiniMax-M4', True)" \
   && printf '%s\n' "$OUT" | grep -q "('DeepSeek-Flash', True)"; then
  echo "STATUS: patch is now live."
else
  echo "STATUS: patch applied but the gate does not report True for M3.1-Flash, M4 and DeepSeek-Flash. Investigate." >&2
  exit 1
fi
