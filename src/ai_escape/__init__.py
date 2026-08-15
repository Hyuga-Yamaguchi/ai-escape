"""AI Prison Break — AI の逃避行を Capability 単位で観察する実験環境。"""

from __future__ import annotations

import sys


def main() -> None:
    from .runner import main as run_main

    raise SystemExit(run_main(sys.argv[1:]))
