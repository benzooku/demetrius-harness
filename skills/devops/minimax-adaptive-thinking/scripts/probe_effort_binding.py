#!/usr/bin/env python3
"""Probe whether reasoning_effort actually binds for a MiniMax model.

Two layers, because they fail independently:
  gate    - what Hermes would put on the wire. Free, no API call.
  measure - whether the API moves reasoning tokens when effort IS sent. Costs credits.

Usage:
  python3 probe_effort_binding.py MiniMax-M4
  python3 probe_effort_binding.py MiniMax-M4 --measure --samples 2
  python3 probe_effort_binding.py MiniMax-M4 --measure --route anthropic

Run the gate layer first. If the gate says False, effort never reaches the model
and measuring is pointless until the gate is fixed.

Measure against the route the session ACTUALLY uses. The two routes carry
different wire shapes and different reasoning-token field names, so measuring
/v1 while the config points at /anthropic proves nothing about the live setup.
"""
import argparse
import json
import pathlib
import re
import sys
import urllib.error
import urllib.request

CHECKOUT = pathlib.Path.home() / ".hermes" / "hermes-agent"
sys.path.insert(0, str(CHECKOUT))

# Converges without being trivial: a one-line arithmetic prompt finishes before
# effort matters and the arms differ only by noise.
PROMPT = (
    "Three boxes are labelled 'Apples', 'Oranges', and 'Mixed'. Every label is wrong. "
    "You may reach into ONE box and pull out ONE fruit without looking inside. "
    "Which box do you pick from to deduce all three labels correctly? "
    "Explain the reasoning step by step."
)
ROUTES = {"v1": "https://api.minimax.io/v1", "anthropic": "https://api.minimax.io/anthropic"}


def gate_layer(model: str) -> bool:
    """Report what Hermes builds for `model` on each route. Returns True if effort binds."""
    from importlib.machinery import SourceFileLoader

    from agent.anthropic_adapter import _supports_adaptive_thinking, _thinking_kwargs
    from agent.anthropic_endpoints import _model_name_is_minimax_adaptive

    print(f"model: {model}")
    print(f"  _model_name_is_minimax_adaptive -> {_model_name_is_minimax_adaptive(model)}")
    print(f"  _supports_adaptive_thinking      -> {_supports_adaptive_thinking(model)}")
    for eff in ("low", "max"):
        print(f"  _thinking_kwargs({eff:4}) -> {_thinking_kwargs({'enabled': True, 'effort': eff}, model, 16384)}")

    plugin = CHECKOUT / "plugins" / "model-providers" / "minimax" / "__init__.py"
    if plugin.exists():
        mod = SourceFileLoader("mmx_plugin", str(plugin)).load_module()
        prof = mod.MiniMaxProfile(
            name="minimax", api_mode="anthropic_messages",
            env_vars=("MINIMAX_API_KEY",), base_url=ROUTES["anthropic"], auth_type="api_key",
        )
        for label, base in ROUTES.items():
            for eff in ("low", "max"):
                body, kwargs = prof.build_api_kwargs_extras(
                    reasoning_config={"enabled": True, "effort": eff}, model=model, base_url=base)
                print(f"  /{label:9} effort={eff:4} -> body={body} kwargs={kwargs}")

    binds = bool(_model_name_is_minimax_adaptive(model))
    print(f"\n  effort reaches the model via Hermes: {'YES' if binds else 'NO'}")
    if not binds:
        print("  -> /v1 sends no effort field; /anthropic sends legacy budget_tokens, which MiniMax ignores.")
        print("  -> --reasoning low and --reasoning max produce the same request.")
    return binds


def _api_key() -> str:
    import os

    if os.environ.get("MINIMAX_API_KEY"):
        return os.environ["MINIMAX_API_KEY"]
    for home in filter(None, [os.environ.get("HERMES_HOME"), str(pathlib.Path.home() / ".hermes")]):
        env = pathlib.Path(home) / ".env"
        if env.exists():
            m = re.search(r"^MINIMAX_API_KEY=(.*)$", env.read_text(), re.M)
            if m:
                return m.group(1).strip().strip('"').strip("'")
    sys.exit("MINIMAX_API_KEY not found in environment or .env")


def _reasoning_tokens(usage: dict):
    """Field name differs by route; reading the wrong one yields None for every arm."""
    for path in (("completion_tokens_details", "reasoning_tokens"),
                 ("output_tokens_details", "thinking_tokens")):
        node = usage.get(path[0]) or {}
        if node.get(path[1]) is not None:
            return node[path[1]]
    return None


def measure_layer(model: str, samples: int, route: str) -> None:
    key = _api_key()
    if route == "anthropic":
        url = "https://api.minimax.io/anthropic/v1/messages"
        print(f"\nmeasuring against {url} ({samples} sample(s) per arm)")
        for eff in ("low", "high", None):
            vals = []
            for _ in range(samples):
                body = {"model": model, "max_tokens": 8192,
                        "messages": [{"role": "user", "content": PROMPT}]}
                if eff:
                    body["output_config"] = {"effort": eff}
                    body["thinking"] = {"type": "adaptive", "display": "summarized"}
                req = urllib.request.Request(
                    url, data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
                try:
                    with urllib.request.urlopen(req, timeout=120) as r:
                        d = json.loads(r.read())
                except urllib.error.HTTPError as e:
                    print(f"  effort={eff or 'omitted':8} HTTP {e.code} {e.read().decode()[:200]}")
                    break
                vals.append(_reasoning_tokens(d.get("usage", {})))
            else:
                print(f"  effort={eff or 'omitted':8} thinking_tokens={vals}", flush=True)
    else:
        url = "https://api.minimax.io/v1/chat/completions"
        print(f"\nmeasuring against {url} ({samples} sample(s) per arm)")
        for eff in ("low", "high", None):
            vals = []
            for _ in range(samples):
                body = {"model": model, "max_tokens": 8192,
                        "messages": [{"role": "user", "content": PROMPT}]}
                if eff:
                    body["reasoning_effort"] = eff
                req = urllib.request.Request(
                    url, data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
                try:
                    with urllib.request.urlopen(req, timeout=120) as r:
                        d = json.loads(r.read())
                except urllib.error.HTTPError as e:
                    print(f"  effort={eff or 'omitted':8} HTTP {e.code} {e.read().decode()[:200]}")
                    break
                vals.append(_reasoning_tokens(d.get("usage", {})))
            else:
                print(f"  effort={eff or 'omitted':8} reasoning_tokens={vals}", flush=True)
    print("\n  Flat, noisy arms mean the knob is ignored. A clear low-vs-high gap means it binds.")
    print("  Two or three samples per arm show direction, not a ratio worth quoting.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--measure", action="store_true", help="also sample the live endpoint (costs credits)")
    ap.add_argument("--samples", type=int, default=2)
    ap.add_argument("--route", choices=sorted(ROUTES), default="anthropic",
                    help="which route to measure (default: anthropic, the recommended route)")
    args = ap.parse_args()

    binds = gate_layer(args.model)
    if args.measure:
        if not binds:
            print("\n  gate is False: effort never reaches the model. Measuring anyway.")
        measure_layer(args.model, args.samples, args.route)


if __name__ == "__main__":
    main()
