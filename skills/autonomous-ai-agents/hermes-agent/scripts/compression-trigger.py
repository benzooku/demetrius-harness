#!/usr/bin/env python
"""Print the effective Hermes compression trigger for the configured model.

Run from the Hermes checkout root:

    cd ~/.hermes/hermes-agent && HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}" \
        venv/bin/python <path-to-this-script>

Under a profile, HERMES_HOME must point at the profile dir (e.g.
~/.hermes/profiles/<name>) or the probe reads the DEFAULT profile's config and
reports another model's trigger.

Uses the repo's OWN resolver (`_compute_threshold_tokens`) and context-window
table, so the printed number matches what the running agent will do. A raw
`hermes config get compression` cannot tell you the trigger: the percentage is
applied to (context_length - max_tokens), and the absolute cap only lowers it.

Flags:
    --model NAME        override the configured model.default
    --max-tokens N     show the trigger for one specific output reservation
    --no-config        skip config.yaml entirely
"""

import argparse
import os
import sys

REPO = os.path.expanduser("~/.hermes/hermes-agent")
if os.path.isdir(REPO):
    sys.path.insert(0, REPO)

from agent.context_compressor import ContextCompressor  # noqa: E402
from agent.model_metadata import DEFAULT_CONTEXT_LENGTHS, _longest_key_match  # noqa: E402

RESERVATIONS = (None, 4096, 32768, 65536, 131072)


def hermes_home():
    return os.environ.get("HERMES_HOME") or os.path.expanduser("~/.hermes")


def load_config(path):
    """Read the live config.yaml. Returns {} if it is missing or unreadable.

    Tries every yaml API shape the repo and PyYAML expose, because the checkout
    ships its own `hermes_yaml` wrapper and the shape it exposes is not
    guaranteed to be PyYAML's `safe_load`.
    """
    if not os.path.isfile(path):
        return {}
    yaml = None
    for module_name in ("hermes_yaml", "yaml"):
        try:
            yaml = __import__(module_name)
            break
        except ImportError:
            continue
    if yaml is None:
        print("warning: no yaml module, ignoring config.yaml", file=sys.stderr)
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        doc = None
        for loader in ("safe_load", "load"):
            fn = getattr(yaml, loader, None)
            if fn is None:
                continue
            try:
                doc = fn(text)
                break
            except Exception:
                continue
        if doc is None and hasattr(yaml, "YAML"):
            doc = yaml.YAML(typ="safe").load(text)
    except Exception as exc:  # malformed config, wrong yaml flavour, ...
        print("warning: could not parse %s (%s)" % (path, exc), file=sys.stderr)
        return {}
    return doc if isinstance(doc, dict) else {}


def as_number(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model")
    parser.add_argument("--max-tokens", type=int)
    parser.add_argument("--no-config", action="store_true")
    args = parser.parse_args()

    cfg = {} if args.no_config else load_config(os.path.join(hermes_home(), "config.yaml"))
    model_section = cfg.get("model") if isinstance(cfg.get("model"), dict) else {}
    compression = cfg.get("compression") if isinstance(cfg.get("compression"), dict) else {}

    model = args.model or model_section.get("default") or ""
    raw_threshold = compression.get("threshold")
    threshold = 0.5 if raw_threshold is None else float(raw_threshold)
    cap = as_number(compression.get("threshold_tokens"))

    hit = _longest_key_match(DEFAULT_CONTEXT_LENGTHS, (model or "").lower())
    if not hit:
        print("no context window known for model %r" % model)
        return 1
    key, window = hit

    print("model              %s (table key %r)" % (model or "?", key))
    print("context window     %s" % f"{window:,}")
    print("threshold          %s" % threshold)
    print("threshold_tokens   %s" % ("none (no cap)" if cap is None else f"{cap:,}"))
    print()

    reservations = (args.max_tokens,) if args.max_tokens is not None else RESERVATIONS
    for mt in reservations:
        pct = ContextCompressor._compute_threshold_tokens(window, threshold, mt)
        effective = min(pct, cap) if cap is not None else pct
        which = "no reservation" if mt is None else f"max_tokens={mt:,}"
        print("%-24s pct=%-10s effective=%s" % (which, f"{pct:,}", f"{effective:,}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
