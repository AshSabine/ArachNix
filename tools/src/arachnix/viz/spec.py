""" Build the WireViz/GraphViz spec for a harness.

    classify cores -> layout.order -> orient wires -> pack cable boxes -> emit

Everything up to `emit` is plain data in, plain data out, so it is testable
without rendering anything.
"""

from __future__ import annotations

import html
import math

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from dataclasses import dataclass, field

from itertools import chain
from operator import itemgetter

from arachnix import ir
from . import layout
from .names import Names

__all__ = ["build_spec"]

def esc(text: str) -> str:
    # WireViz does not escape text: a raw `&` or `<` in a label is a Graphviz
    # syntax error. Escaping once is right; there is no double-escaping.
    return html.escape(text, quote=False)

################################## DATACLASSES #################################
#Terminal = tuple[str, int]  # (node id: a connector or splice, 1-based pin)
@dataclass(frozen=True,slots=True)
class Terminal: # connector or splice
    node: str   # node ID
    pin:  int   # 1-based pin

    @property
    def port(self) -> dict[str, list[int]]:
        return {self.node: [self.pin]}

@dataclass(frozen=True,slots=True)
class Wire:
    core:  str
    left:  Terminal
    right: Terminal | None  # None: open-ended

    @property
    def endpoints(self) -> tuple[Terminal, ...]:
        return (self.left, self.right) if self.right else (self.left,)
    
    def span(self, rank: Mapping[str, float]) -> tuple[float, float]:
        return rank[self.left.node], (rank[self.right.node] if self.right else math.inf)

@dataclass(frozen=True,slots=True)
class Star:
    core:     str
    root:     Terminal
    branches: tuple[Terminal, ...]

@dataclass(slots=True)
class Box:
    wires: list[Wire] = field(default_factory=list)
    lo: float = -math.inf
    hi: float =  math.inf

    def try_add(self, wire: Wire, lo: float, hi: float) -> bool:
        new_lo, new_hi = max(self.lo, lo), min(self.hi, hi)
        if new_lo >= new_hi: return False

        self.wires.append(wire)
        self.lo, self.hi = new_lo, new_hi
        return True

@dataclass(frozen=True,slots=True)
class Layout:
    wires: list[Wire]
    splices: dict[str, str]
    rank: dict[str, float]

#    ████████╗ ██████╗ ██████╗  ██████╗ 
#    ╚══██╔══╝██╔═══██╗██╔══██╗██╔═══██╗
#       ██║   ██║   ██║██████╔╝██║   ██║
#       ██║   ██║   ██║██╔═══╝ ██║   ██║
#       ██║   ╚██████╔╝██║     ╚██████╔╝
#       ╚═╝    ╚═════╝ ╚═╝      ╚═════╝ 

def _orient(core: str, a: Terminal, b: Terminal, rank: Mapping[str, float]) -> Wire:
    """Always from the lower rank to the higher."""
    left, right = sorted((a,b), key=lambda t: rank[t.node])
    return Wire(core, left, right)

_pin_key = itemgetter("conn", "pin")
def _star_from_core(cid: str, h: ir.Harness) -> Star | None:
    core = h.cores[cid]
    if not (ends := ir.valid(core)):
        return None

    # this abuses sorted()'s guaranteed stability & boolean->int casts to move
    # the root to index 0 by reversing an inv-match (`k != target`, False<True)
    target = _pin_key(r) if (r := core.get("root")) else None
    keys = sorted(map(_pin_key, ends), key = lambda k: k != target)
    root, *branches = (Terminal(c, h.pin_no[c,p]) for c,p in keys )
    return Star(cid, root, tuple(branches))

def _expand_star(
    s: Star,
    rank: Mapping[str, float],
    names: Names,
    h: ir.Harness
) -> tuple[list[Wire], tuple[str, str, float] | None]:
    # dangling: reaches only one connector
    if not s.branches:
        return [Wire(s.core, s.root, None)], None

    # no splices
    if len(s.branches) == 1:
        return [_orient(s.core, s.root, s.branches[0], rank)], None
    
    # Splice exists
    node = names.derive(f"splice_{s.core}")
    root_rank = rank[s.root.node]
    ahead = (r for b in s.branches if (r := rank[b.node]) > root_rank)
    pos   = min(ahead, default=root_rank + 1.0) - 0.5 

    hub = Terminal(node, 1)
    local_rank = {**rank, node: pos}
    wires = [
        _orient(s.core, s.root, hub, local_rank),
        *(_orient(s.core, hub, b, local_rank) for b in s.branches)
    ]
    
    return wires, (node, ir.label(s.core, h.cores[s.core]), pos)

def _star_edges(stars: Iterable[Star]) -> Iterable[tuple[str,str]]:
    return (
        (s.root.node, b.node)
        for s in stars
        for b in s.branches
        if b.node != s.root.node
    )

def adjacency(
    nodes: Iterable[str],
    edges: Iterable[tuple[str, str]]
) -> dict[str, set[str]]:
    """ Build a dictionary describing connector adjacency.
    Connectors sharing a core are neighbors (splices link roots to branches).
    """

    adj: dict[str, set[str]] = {n: set() for n in nodes}
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)

    return adj

def lower(
    h: ir.Harness,
    names: Names,
    order: Sequence[str] = ()
) -> Layout:
    """-> (wires, splice id -> label, rank of every connector and splice)."""
    # Per core, in declared order: its valid terminals, and which one is the root.
    cids = chain.from_iterable(cab["cores"] for cab in h.cables.values())
    stars: list[Star] = [s for cid in cids if (s := _star_from_core(cid, h)) is not None]

    # Connectors that share a core are neighbours (a splice links root to branches).
    adj: dict[str, set[str]] = adjacency(h.connectors, _star_edges(stars))
    rank = {c: float(i) for i, c in enumerate(layout.order(adj, order))}

    wires: list[Wire] = []
    splices: dict[str, str] = {}
    for s in stars:
        star_wires, splice = _expand_star(s, rank, names, h)
        wires.extend(star_wires)
        if splice is None: continue

        node, label, pos = splice
        splices[node] = label
        rank[node] = pos

    return Layout(wires, splices, rank)

#    ██████╗  █████╗  ██████╗██╗  ██╗
#    ██╔══██╗██╔══██╗██╔════╝██║ ██╔╝
#    ██████╔╝███████║██║     █████╔╝ 
#    ██╔═══╝ ██╔══██║██║     ██╔═██╗ 
#    ██║     ██║  ██║╚██████╗██║  ██╗
#    ╚═╝     ╚═╝  ╚═╝ ╚═════╝╚═╝  ╚═╝

def pack(wires: Sequence[Wire], rank: Mapping[str, float]) -> list[list[Wire]]:
    """Split one cable's wires into boxes that Graphviz can draw without a cycle.

    A box sits between its left terminals and its right terminals, so it can take
    a wire only while every left rank stays below every right rank. If each box
    obeys that, every edge in the whole graph points from lower rank to higher,
    and no cycle can form. An open-ended wire has no right terminal (rank +inf).
    """
    boxes: list[Box] = []
    for w in wires:
        # Stops at first box to accept the wire.
        lo, hi = w.span(rank)
        if not any(b.try_add(w, lo, hi) for b in boxes):
            boxes.append(Box([w], lo, hi))

    return [b.wires for b in boxes]

#    ███████╗███╗   ███╗██╗████████╗
#    ██╔════╝████╗ ████║██║╚══██╔══╝
#    █████╗  ██╔████╔██║██║   ██║   
#    ██╔══╝  ██║╚██╔╝██║██║   ██║   
#    ███████╗██║ ╚═╝ ██║██║   ██║   
#    ╚══════╝╚═╝     ╚═╝╚═╝   ╚═╝   

_BOM_FIELDS: Mapping[str, str] = {
    "mfr": "manufacturer",
    "sku": "mpn"
}
def _bom(bom: Mapping[str, Any] | None) -> dict[str, Any]:
    if not bom: return {}
    return {dst: bom[src] for src, dst in _BOM_FIELDS.items() if bom.get(src)}

def _note(d: dict[str, Any], who: str | None = None) -> str:
    return f"[{d['severity'].upper()}] {esc(who) + ': ' if who else ''}{esc(d['msg'])}"

def _wire_color(core: Mapping[str, Any]) -> str:
    return ":".join(core["color"]) or "#888888"

def _connector_entry(
    cid: str,
    conn: dict[str, Any],
    h: ir.Harness
) -> dict[str, Any]:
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
    
    return entry

def _splice_entry(text: str) -> dict[str, Any]:
    return {
        "pincount": 1,
        "pinlabels": [esc(text)],
        "type": f"Splice ({esc(text)})",
        "show_name": False,
    }

def _box_entry(
    cab_id: str,
    box:    Sequence[Wire],
    first:  bool,
    diag:   Iterable[str],
    h:      ir.Harness
) -> dict[str, Any]:
    # This avoids WireViz double-counting continuation boxes.
    meta = _bom(h.cables[cab_id].get("bom")) if first else {"ignore_in_bom": True}
    cab_notes = [_note(d) for d in h.diagnostics(f"cables.{cab_id}")] if first else []
    core_notes = [
        _note(d, ir.label(cid, h.cores[cid]))
        for cid in diag
        for d in h.diagnostics(f"cores.{cid}")
    ]

    # Build entry
    entry: dict[str, Any] = {
        "colors": [_wire_color(h.cores[w.core]) for w in box],
        "wirelabels": [esc(ir.label(w.core, h.cores[w.core])) for w in box],
        **meta,
    }

    if notes := cab_notes + core_notes:
        entry["notes"] = "\n".join(notes)
   
    return entry

def _wire_link(
    box_id: str,
    idx:    int,
    w:      Wire
) -> list[Any]:
    tail = [w.right.port] if w.right else []
    return [w.left.port, {box_id: [idx]}, *tail] 

def build_spec(h: ir.Harness, order: Sequence[str] = ()) -> dict[str, Any]:
    """Lower an evaluated harness into a WireViz document dict."""
    names = Names(h)
    low = lower(h, names, order)

    connectors: dict[str, Any] = {
        cid: _connector_entry(cid, conn, h)
        for cid, conn in h.connectors.items()
    } | {
        node: _splice_entry(text)
        for node, text in low.splices.items()
    }

    by_cable: defaultdict[str, list[Wire]] = defaultdict(list)
    for w in low.wires:
        by_cable[h.cores[w.core]["cable"]].append(w)

    cables: dict[str, Any] = {}
    connections: list[list[Any]] = []
    shown: set[str] = set()  # a core's diagnostics appear once, on the first box drawing it

    packed = (
        (cab_id, n, box)
        for cab_id, cab_wires in by_cable.items()
        for n, box in enumerate(pack(cab_wires, low.rank))
    )

    for cab_id, n, box in packed:
        box_id = cab_id if n == 0 else names.derive(cab_id)

        # dict.fromkeys preserves first-seen order while deduplicating core ids
        unseen = list(dict.fromkeys(w.core for w in box if w.core not in shown))
        shown.update(unseen)

        cables[box_id] = _box_entry(cab_id, box, n==0, unseen, h) 
        connections.extend(_wire_link(box_id, i, w) for i,w in enumerate(box, start=1))

    # WireViz only draws connectors that appear in a connection.
    touched = {t.node for w in low.wires for t in w.endpoints}
    connections.extend([cid] for cid in h.connectors if cid not in touched)
    return {"connectors": connectors, "cables": cables, "connections": connections}
