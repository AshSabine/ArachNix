"""`arachnix-tools viz`: draw a harness with WireViz.

    classify cores -> layout.order -> orient wires -> pack cable boxes -> emit -> wireviz

Everything up to `emit` is plain data in, plain data out, so it is testable
without rendering anything. Only `render` touches the outside world.
"""

from __future__ import annotations

import argparse

import sys
import shutil
import subprocess
import tempfile

import html
import json
import math
import re

from collections.abc import Sequence
from pathlib import Path
from typing import Any, NamedTuple

from arachnix import ir
from arachnix.viz import layout

Terminal = tuple[str, int]  # (node id: a connector or splice, 1-based pin)


class Wire(NamedTuple):
    core: str
    left: Terminal
    right: Terminal | None  # None: open-ended


def esc(text: str) -> str:
    # WireViz does not escape text: a raw `&` or `<` in a label is a Graphviz
    # syntax error. Escaping once is right; there is no double-escaping.
    return html.escape(text, quote=False)

# Names. `.` and `:` are Graphviz port syntax (the original `syntax error near
# ':'`); `<`, `>` and `&` end up inside HTML labels. Everything else I tried
# (hyphens, spaces, unicode) renders fine.
_BAD = re.compile(r"[.:<>&]")

class Names:
    """Real ids (connectors, cables) are checked and kept as the user wrote them;
    derived ids (splices, extra cable boxes) are made unique against all of them."""

    def __init__(self, h: ir.Harness) -> None:
        self.used: set[str] = set()
        for what, ids in (("connector", h.connectors), ("cable", h.cables)):
            for raw in ids:
                if bad := sorted(set(_BAD.findall(raw))):
                    raise ValueError(
                        f"{what} {raw!r} contains {' '.join(bad)}, which can't appear in a "
                        "diagram node name; rename it in the harness"
                    )
                if raw in self.used:  # WireViz can't tell a connector from a cable of that name
                    raise ValueError(f"{what} {raw!r} clashes with another diagram node name")
                self.used.add(raw)

    def derive(self, base: str) -> str:
        stem = _BAD.sub("_", base)
        name, n = stem, 1
        while name in self.used:
            n += 1
            name = f"{stem}_{n}"
        self.used.add(name)
        return name

#    ████████╗ ██████╗ ██████╗  ██████╗ 
#    ╚══██╔══╝██╔═══██╗██╔══██╗██╔═══██╗
#       ██║   ██║   ██║██████╔╝██║   ██║
#       ██║   ██║   ██║██╔═══╝ ██║   ██║
#       ██║   ╚██████╔╝██║     ╚██████╔╝
#       ╚═╝    ╚═════╝ ╚═╝      ╚═════╝ 

def lower(
    h: ir.Harness, names: Names, order: Sequence[str] = ()
) -> tuple[list[Wire], dict[str, str], dict[str, float]]:
    """-> (wires, splice id -> label, rank of every connector and splice)."""
    # Per core, in declared order: its valid terminals, and which one is the root.
    stars: list[tuple[str, list[Terminal], int]] = []
    for cab in h.cables.values():
        for cid in cab["cores"]:
            core = h.cores[cid]
            ends = ir.valid(core)
            terms = [(e["conn"], h.pin_no[e["conn"], e["pin"]]) for e in ends]
            root = core.get("root")
            idx = next(
                (i for i, e in enumerate(ends) if root and (e["conn"], e["pin"]) == (root["conn"], root["pin"])),
                0,
            )
            stars.append((cid, terms, idx))

    # Connectors that share a core are neighbours (a splice links root to branches).
    adj: dict[str, set[str]] = {c: set() for c in h.connectors}
    for _, terms, r in stars:
        for i, t in enumerate(terms):
            if i != r and t[0] != terms[r][0]:
                adj[t[0]].add(terms[r][0])
                adj[terms[r][0]].add(t[0])
    rank = {c: float(i) for i, c in enumerate(layout.order(adj, order))}

    def wire(core: str, a: Terminal, b: Terminal) -> Wire:
        """Always from the lower rank to the higher."""
        return Wire(core, a, b) if rank[a[0]] < rank[b[0]] else Wire(core, b, a)

    wires: list[Wire] = []
    splices: dict[str, str] = {}
    for cid, terms, r in stars:
        if len(terms) == 1:  # dangling: follows its cable but reaches one connector
            wires.append(Wire(cid, terms[0], None))
        elif len(terms) == 2:
            wires.append(wire(cid, *terms))
        elif len(terms) > 2:  # a splice: trunk in from the root, branches out
            root, branches = terms[r], terms[:r] + terms[r + 1:]
            node = names.derive(f"splice_{cid}")
            splices[node] = ir.label(cid, h.cores[cid])
            # As far right as possible: just before the nearest branch on the root's right.
            ahead = [rank[b[0]] for b in branches if rank[b[0]] > rank[root[0]]]
            rank[node] = min(ahead) - 0.5 if ahead else rank[root[0]] + 0.5
            hub = (node, 1)
            wires.append(wire(cid, root, hub))
            wires.extend(wire(cid, hub, b) for b in branches)
    return wires, splices, rank

#    ██████╗  █████╗  ██████╗██╗  ██╗
#    ██╔══██╗██╔══██╗██╔════╝██║ ██╔╝
#    ██████╔╝███████║██║     █████╔╝ 
#    ██╔═══╝ ██╔══██║██║     ██╔═██╗ 
#    ██║     ██║  ██║╚██████╗██║  ██╗
#    ╚═╝     ╚═╝  ╚═╝ ╚═════╝╚═╝  ╚═╝

def pack(wires: Sequence[Wire], rank: dict[str, float]) -> list[list[Wire]]:
    """Split one cable's wires into boxes that Graphviz can draw without a cycle.

    A box sits between its left terminals and its right terminals, so it can take
    a wire only while every left rank stays below every right rank. If each box
    obeys that, every edge in the whole graph points from lower rank to higher,
    and no cycle can form. An open-ended wire has no right terminal (rank +inf).
    """
    boxes: list[list[Any]] = []  # [wires, highest left rank, lowest right rank]
    for w in wires:
        left = rank[w.left[0]]
        right = rank[w.right[0]] if w.right else math.inf
        for box in boxes:
            if max(box[1], left) < min(box[2], right):
                box[0].append(w)
                box[1], box[2] = max(box[1], left), min(box[2], right)
                break
        else:
            boxes.append([[w], left, right])
    return [box[0] for box in boxes]

#    ███████╗███╗   ███╗██╗████████╗
#    ██╔════╝████╗ ████║██║╚══██╔══╝
#    █████╗  ██╔████╔██║██║   ██║   
#    ██╔══╝  ██║╚██╔╝██║██║   ██║   
#    ███████╗██║ ╚═╝ ██║██║   ██║   
#    ╚══════╝╚═╝     ╚═╝╚═╝   ╚═╝   

def _bom(bom: dict[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if bom and bom.get("mfr"):
        out["manufacturer"] = bom["mfr"]
    if bom and bom.get("sku"):
        out["mpn"] = bom["sku"]
    return out


def _note(d: dict[str, Any], who: str | None = None) -> str:
    return f"[{d['severity'].upper()}] {esc(who) + ': ' if who else ''}{esc(d['msg'])}"


def build_spec(h: ir.Harness, order: Sequence[str] = ()) -> dict[str, Any]:
    """Lower an evaluated harness into a WireViz document dict."""
    names = Names(h)
    wires, splices, rank = lower(h, names, order)

    connectors: dict[str, Any] = {}
    for cid, conn in h.connectors.items():
        pins = conn["pins"]
        labels = ["NC" if p["nc"] else esc(p["name"] or "") for p in pins]
        entry: dict[str, Any] = {
            "pincount": conn["pinCount"],
            "pinlabels": labels + [""] * max(0, conn["pinCount"] - len(labels)),
            **_bom(conn.get("bom")),
        }
        if kind := conn.get("connType") or (conn.get("bom") or {}).get("desc"):
            entry["type"] = esc(kind)
        if notes := [_note(d) for d in h.diagnostics(f"connectors.{cid}")]:
            entry["notes"] = "\n".join(notes)
        connectors[cid] = entry
    for node, text in splices.items():
        connectors[node] = {
            "pincount": 1, "pinlabels": [esc(text)],
            "type": f"Splice ({esc(text)})", "show_name": False,
        }

    by_cable: dict[str, list[Wire]] = {}
    for w in wires:
        by_cable.setdefault(h.cores[w.core]["cable"], []).append(w)

    cables: dict[str, Any] = {}
    connections: list[list[Any]] = []
    shown: set[str] = set()  # a core's diagnostics appear once, on the first box drawing it
    for cab_id, cab_wires in by_cable.items():
        for n, box in enumerate(pack(cab_wires, rank)):
            box_id = cab_id if n == 0 else names.derive(cab_id)
            entry = {
                "colors": [":".join(h.cores[w.core]["color"]) or "#888888" for w in box],
                "wirelabels": [esc(ir.label(w.core, h.cores[w.core])) for w in box],
            }
            notes: list[str] = []
            if n == 0:
                entry.update(_bom(h.cables[cab_id].get("bom")))
                notes += [_note(d) for d in h.diagnostics(f"cables.{cab_id}")]
            else:
                # Continuation of a split cable: left in, WireViz's BOM would list
                # the one physical cable once per box.
                entry["ignore_in_bom"] = True
            for w in box:
                if w.core not in shown:
                    shown.add(w.core)
                    label = ir.label(w.core, h.cores[w.core])
                    notes += [_note(d, label) for d in h.diagnostics(f"cores.{w.core}")]
            if notes:
                entry["notes"] = "\n".join(notes)
            cables[box_id] = entry

            for i, w in enumerate(box, start=1):
                link: list[Any] = [{w.left[0]: [w.left[1]]}, {box_id: [i]}]
                if w.right:
                    link.append({w.right[0]: [w.right[1]]})
                connections.append(link)

    # WireViz only draws connectors that appear in a connection.
    touched = {t[0] for w in wires for t in (w.left, w.right) if t}
    connections.extend([cid] for cid in h.connectors if cid not in touched)
    return {"connectors": connectors, "cables": cables, "connections": connections}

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
