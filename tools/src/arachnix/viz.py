from __future__ import annotations
from typing import Any

from pathlib import Path
import argparse

import sys
import shutil
import subprocess
import tempfile

import json
import html

from arachnix import ir

def _wire_color(core: ir.Core) -> str:
    return ":".join(core.color) if core.color else "#888888"

def _bom_fields(bom: ir.Bom | None) -> dict[str, Any]:
    if bom is None:
        return {}
    fields: dict[str, Any] = {}
    if bom.mfr:
        fields["manufacturer"] = bom.mfr
    if bom.sku:
        fields["mpn"] = bom.sku
    return fields

def _wv_text(text: str) -> str:
    return html.escape(text, quote=False)

def _diag_notes(diags: tuple[ir.Diagnostic, ...]) -> str | None:
    if not diags:
        return None
    return "\n".join(f"[{d.severity.upper()}] {_wv_text(d.msg)}" for d in diags)

def _wv_id(raw: str) -> str:
    return raw.lstrip(":").replace(".", "_").replace(":", "_")


def build_wireviz_spec(harness: ir.Harness) -> dict[str, Any]:
    """Lower an ArachNix Harness IR into a WireViz document dict."""
    connectors: dict[str, dict[str, Any]] = {}
    cables: dict[str, dict[str, Any]] = {}
    connections: list[list[Any]] = []
    connected_conns: set[str] = set()

    # 1. Connectors
    for conn in harness.connectors.values():
        labels = ["NC" if p.nc else _wv_text(p.name or "") for p in conn.pins]
        labels.extend([""] * max(0, conn.pin_count - len(labels)))
        entry: dict[str, Any] = {
            "pincount": conn.pin_count,
            "pinlabels": labels,
            **_bom_fields(conn.bom),
        }

        if conn.conn_type:
            entry["type"] = _wv_text(conn.conn_type)
        elif conn.bom and conn.bom.desc:
            entry["type"] = _wv_text(conn.bom.desc)

        notes = _diag_notes(harness.diagnostics_for(f"connectors.{conn.id}"))
        if notes:
            entry["notes"] = notes
        connectors[conn.id] = entry

    # Helper: append a conductor to a WireViz cable and return its 1-based wire index
    def add_wire(cable_id: str, core: ir.Core, *, bundle: bool = False) -> int:
        if cable_id not in cables:
            cab = harness.cables.get(cable_id)
            entry: dict[str, Any] = {
                "colors": [],
                "wirelabels": [],
                **(_bom_fields(cab.bom) if cab else {}),
            }
            if bundle:
                entry["category"] = "bundle"
            if cab:
                notes = _diag_notes(harness.diagnostics_for(f"cables.{cab.id}"))
                if notes:
                    entry["notes"] = notes
            cables[cable_id] = entry

        cables[cable_id]["colors"].append(_wire_color(core))
        cables[cable_id]["wirelabels"].append(_wv_text(core.label))
        return len(cables[cable_id]["colors"])

    def pin_selector(ep: ir.Endpoint) -> dict[str, list[int]]:
        assert ep.conn is not None and ep.pin is not None
        pin = harness.pin_of(ep.conn, ep.pin)
        assert pin is not None
        connected_conns.add(ep.conn)
        return {ep.conn: [pin.number]}

    # 2. Cores -> Cables & Connections (ordered by cable, then loose cores)
    ordered_cores = [
        core
        for cab_id in harness.cables
        for core in harness.cores_of(cab_id)
    ] + [c for c in harness.cores.values() if c.cable is None]

    for core in ordered_cores:
        valid = core.valid_endpoints
        cable_id = core.cable or core.id
        is_loose = core.cable is None

        if len(valid) == 0:
            continue

        if len(valid) == 1:
            # Dangling / open-ended wire
            wire_idx = add_wire(cable_id, core, bundle=is_loose)
            connections.append([pin_selector(valid[0]), {cable_id: [wire_idx]}])

        elif len(valid) == 2:
            # Standard point-to-point wire
            wire_idx = add_wire(cable_id, core, bundle=is_loose)
            connections.append([
                pin_selector(valid[0]),
                {cable_id: [wire_idx]},
                pin_selector(valid[1]),
            ])

        else:
            # 3+ endpoints: trunk into a synthetic splice node, then bundle out to branches
            splice = core.as_splice()
            assert splice is not None
            splice_id = f"splice_{_wv_id(core.id)}"
            connectors[splice_id] = {
                "pincount": 1,
                "pinlabels": [_wv_text(core.label)],
                "type": f"Splice ({_wv_text(core.label)})",
                "show_name": False,
            }

            trunk_idx = add_wire(cable_id, core, bundle=is_loose)
            connections.append([
                pin_selector(splice.root),
                {cable_id: [trunk_idx]},
                splice_id,
            ])

            branch_cable = f"{_wv_id(core.id)}_split"
            for branch_ep in splice.branches:
                b_idx = add_wire(branch_cable, core, bundle=True)
                connections.append([
                    splice_id,
                    {branch_cable: [b_idx]},
                    pin_selector(branch_ep),
                ])

    # 3. Ensure unconnected connectors still render
    for conn_id in harness.connectors:
        if conn_id not in connected_conns:
            connections.append([conn_id])

    return {
        "connectors": connectors,
        "cables": cables,
        "connections": connections,
    }

#     ██████╗██╗     ██╗
#    ██╔════╝██║     ██║
#    ██║     ██║     ██║
#    ██║     ██║     ██║
#    ╚██████╗███████╗██║
#     ╚═════╝╚══════╝╚═╝                       

def render_wireviz(harness: ir.Harness, out_dir: Path, name: str = "harness") -> int:
    """Serialize IR to a temporary JSON spec and invoke `wireviz` via subprocess."""
    exe = shutil.which("wireviz")
    if exe is None:
        raise RuntimeError("`wireviz` executable not found on PATH")

    spec = build_wireviz_spec(harness)
    out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="arachnix-viz-") as tmp:
        spec_path = Path(tmp) / f"{name}.yml"  # JSON is valid YAML for WireViz
        spec_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")

        result = subprocess.run(
            [exe, str(spec_path), "--output-dir", str(out_dir), "--output-name", name],
            check=False,
        )
        return result.returncode


def register(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("viz", help="render ArachNix IR with WireViz")
    p.add_argument("eval", nargs="?", default="-", help="eval.json path (or '-' for stdin)")
    p.add_argument("-o", "--output-dir", default=".", help="output directory (default: current dir)")
    p.add_argument("-n", "--name", default="harness", help="output filename stem (default: harness)")
    p.add_argument("--json", action="store_true", help="print WireViz JSON spec to stdout instead of rendering")
    p.set_defaults(func=_run)

def _run(harness: ir.Harness, args: argparse.Namespace) -> int:
    if args.json:
        sys.stdout.write(json.dumps(build_wireviz_spec(harness), indent=2) + "\n")
        return 0

    try:
        return render_wireviz(harness, Path(args.output_dir), name=args.name)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 127
