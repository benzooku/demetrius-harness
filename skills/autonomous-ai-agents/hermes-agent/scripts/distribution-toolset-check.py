#!/usr/bin/env python3
"""Resolve which toolsets a candidate distribution config actually enables.

A distribution's `config.yaml` decides what the target machine can do, and the
blocks involved interact: `platform_toolsets` pins a platform's list,
`known_plugin_toolsets` records the plugin toolsets seen on a platform, and
`known_builtin_toolsets` records the built-ins the user declined. Dropping one
of them can silently switch a toolset OFF without any error at install time.

Read the config, apply the removals a distribution would make, and print the
resolved set for each platform so the effect is visible instead of inferred.

Usage:
  distribution-toolset-check.py CONFIG.yaml [--platform cli] [--drop KEY]
                          [--drop KEY.SUBKEY] [--profile-dir DIR]

  --drop KEY            remove a top-level config key before resolving
  --drop KEY.SUBKEY     remove a nested key path before resolving
  --profile-dir DIR     Hermes home whose plugins provide the toolset registry
                        (default: the parent of the config's directory)

Run it with the core checkout's venv python, not the system python:
  ~/.hermes/hermes-agent/venv/bin/python distribution-toolset-check.py CONFIG.yaml
The system python lacks the core's yaml dependency, so the import fails before
the probe runs.
"""

import argparse
import copy
import pathlib
import sys


def load_yaml(path):
    try:
        import ruamel.yaml as yaml
    except ImportError:
        sys.exit(
            "ruamel.yaml is missing. Run this with the core checkout's venv "
            "python: ~/.hermes/hermes-agent/venv/bin/python"
        )
    with open(path) as handle:
        return yaml.YAML(typ="safe").load(handle)


def drop_path(config, dotted):
    """Remove a key path from a nested dict, leaving siblings untouched."""
    parts = dotted.split(".")
    node = config
    for part in parts[:-1]:
        if not isinstance(node, dict) or part not in node:
            return
        node = node[part]
    if isinstance(node, dict):
        node.pop(parts[-1], None)


def resolve(config, platform, profile_dir):
    sys.path.insert(0, str(profile_dir))
    from tools.toolsets import _get_platform_tools
    return _get_platform_tools(config, platform)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("config")
    parser.add_argument("--platform", action="append", default=None)
    parser.add_argument("--drop", action="append", default=[], dest="drops")
    parser.add_argument("--profile-dir", default=None)
    args = parser.parse_args()

    config_path = pathlib.Path(args.config).expanduser()
    if not config_path.is_file():
        sys.exit(f"no such config file: {config_path}")
    profile_dir = pathlib.Path(
        args.profile_dir or config_path.parent
    ).expanduser()
    platforms = args.platform or ["cli"]

    base = load_yaml(config_path)
    for dotted in args.drops:
        drop_path(base, dotted)

    for platform in platforms:
        try:
            enabled = resolve(copy.deepcopy(base), platform, profile_dir)
        except Exception as exc:  # a probe that cannot answer is not a result
            print(f"{platform}: ERROR {type(exc).__name__}: {exc}")
            continue
        print(f"{platform}: {len(enabled)} toolsets")
        for name in sorted(enabled):
            print(f"  {name}")


if __name__ == "__main__":
    main()
