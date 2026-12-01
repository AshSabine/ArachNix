"""Read-only view of an ArachNix evaluation.

The JSON that `arachnix eval` prints is the contract, and Nix owns its schema and
has already validated it. This module deliberately does *not* mirror that schema
in Python classes: a second copy would have to be kept in step by hand. Data stays
as the plain dicts Nix produced; this module only adds the few queries every tool
needs. A field Nix adds or an enum value Nix grows can't break loading - nothing
here enumerates them.
"""

from __future__ import annotations

import json
from typing import Any, TextIO


class Harness:
    def __init__(self, data: dict[str, Any]) -> None:
        out = data["output"]

        self.connectors: dict[str, Any] = out.get("connectors") or {}
        self.cables: dict[str, Any] = out.get("cables") or {}
        self.cores: dict[str, Any] = out.get("cores") or {}

        self.results: list[dict[str, Any]] = data.get("results", [])
        self.ok: bool = data["ok"]

        # (connector, pin name) -> 1-based cavity number; the first match wins.
        self.pin_no: dict[tuple[str, str], int] = {}
        for cid, conn in self.connectors.items():
            for n, pin in enumerate(conn.get("pins", []), start=1):
                if pin["name"] is None: continue
                self.pin_no.setdefault((cid, pin["name"]), n)

    def diagnostics(self, path: str, *, include_ignored: bool = False) -> list[dict[str, Any]]:
        """Results at or beneath an IR path, e.g. "cores.power.gnd" (boundary-safe)."""
        return [
            r for r in self.results
            if (include_ignored or not r["ignored"])
            and (r["path"] == path or r["path"].startswith((f"{path}.", f"{path}[")))
        ]


def valid(core: dict[str, Any]) -> list[dict[str, Any]]:
    """The endpoints that resolved to a real connector and pin."""
    return [e for e in core["endpoints"] if e["status"] == "SUCCESS"]


def label(core_id: str, core: dict[str, Any]) -> str:
    """Short wire label: the core's id without its `<cable>.` prefix."""
    return core_id.removeprefix(f"{core['cable']}.")


def load(stream: TextIO) -> Harness:
    return Harness(json.load(stream))
