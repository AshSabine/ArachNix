# imports
from __future__ import annotations

import argparse
import sys

from collections.abc import Sequence
from pathlib import Path

from arachnix import ir
from arachnix.viz import viz

def load_harness(path: str) -> ir.Harness:
    if path == "-": return ir.load(sys.stdin)

    with Path(path).open(encoding="utf-8") as f:
        return ir.load(f)

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="arachnix-tools")
    sub = parser.add_subparsers(dest="cmd", required=True)

    viz.register(sub)
    return parser

def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    harness = load_harness(args.eval)
    return args.func(harness, args)

if __name__ == "__main__": raise SystemExit(main())
