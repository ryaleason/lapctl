#!/usr/bin/env python3
"""Legacy entrypoint preserving `python3 bot.py` compatibility."""

import os
import sys

SRC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from lapctl.main import main  # noqa: E402

LEGACY_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

if __name__ == "__main__":
    main(legacy_json_path=LEGACY_CONFIG_PATH)
