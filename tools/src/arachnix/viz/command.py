"""

"""

from __future__ import annotations

import argparse

import sys
import shutil
import subprocess
import tempfile

import json

from pathlib import Path
from typing import Any

from arachnix import ir
from .spec import build_spec

__all__ = ["register", "run", "render"]

#     ██████╗██╗     ██╗
#    ██╔════╝██║     ██║
#    ██║     ██║     ██║
#    ██║     ██║     ██║
#    ╚██████╗███████╗██║
#     ╚═════╝╚══════╝╚═╝

def render(spec: dict[str, Any], out_dir: Path, name: str = "harness") -> int:
    """Run the external `wireviz` executable on a spec; returns its exit code."""
    exe = shutil.which("wireviz")
    if exe is None:
        raise RuntimeError("`wireviz` executable not found on PATH")
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="arachnix-viz-") as tmp:
        path = Path(tmp) / f"{name}.yml"  # JSON is valid YAML
        path.write_text(json.dumps(spec, indent=2), encoding="utf-8")
        cmd = [exe, str(path), "--output-dir", str(out_dir), "--output-name", name]
        return subprocess.run(cmd, check=False).returncode


def register(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("viz", help="render ArachNix IR with WireViz")
    p.add_argument("eval", nargs="?", default="-", help="eval.json path (or '-' for stdin)")
    p.add_argument("-o", "--output-dir", default=".", help="output directory (default: current dir)")
    p.add_argument("-n", "--name", default="harness", help="output filename stem (default: harness)")
    p.add_argument(
        "--order", type=lambda s: [x for x in s.split(",") if x], default=[], metavar="ID,ID,...",
        help="connectors to place leftmost, in this order (the rest are placed automatically)",
    )
    p.add_argument("--json", action="store_true", help="print the WireViz spec to stdout instead of rendering")
    p.set_defaults(func=run)


def run(h: ir.Harness, args: argparse.Namespace) -> int:
    try:
        spec = build_spec(h, args.order)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    # A core with no valid endpoint has no box to carry its diagnostics, so say so here.
    for cid, core in h.cores.items():
        if not ir.valid(core):
            print(f"note: core {cid} has no valid endpoint and is not drawn", file=sys.stderr)
            for d in h.diagnostics(f"cores.{cid}"):
                print(f"  [{d['severity'].upper()}] {d['msg']}", file=sys.stderr)

    if args.json:
        sys.stdout.write(json.dumps(spec, indent=2) + "\n")
        return 0
    try:
        return render(spec, Path(args.output_dir), name=args.name)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 127
