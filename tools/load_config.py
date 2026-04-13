#!/usr/bin/env python3
"""Shared config loader for competitor analysis tools.

Loads a client config JSON and provides easy access to all sections.
Falls back to Kaizanate defaults when no config is specified.

Usage in other tools:
    from load_config import load_config, add_config_arg
    # In argparse setup:
    add_config_arg(parser)
    # After parsing:
    config = load_config(args.config)
    client_domain = config["client"]["domain"]
"""

import json
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CONFIG = os.path.join(BASE_DIR, "configs", "kaizanate_competitor_analysis.json")


def add_config_arg(parser):
    """Add --config argument to an argparse parser."""
    parser.add_argument(
        "--config",
        default=None,
        help="Path to client config JSON (default: configs/kaizanate_competitor_analysis.json)",
    )


def load_config(config_path=None):
    """Load and return client config dict."""
    path = config_path or DEFAULT_CONFIG
    if not os.path.isabs(path):
        path = os.path.join(BASE_DIR, path)

    if not os.path.exists(path):
        print(f"ERROR: Config file not found: {path}")
        sys.exit(1)

    with open(path) as f:
        config = json.load(f)

    # Strip _instructions if present
    config.pop("_instructions", None)

    # Resolve logo path relative to project root
    logo = config.get("branding", {}).get("logo_path", "")
    if logo and not os.path.isabs(logo):
        config["branding"]["logo_path"] = os.path.join(BASE_DIR, logo)

    return config
