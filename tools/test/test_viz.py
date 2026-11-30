from __future__ import annotations

import json
import os
import random
import shutil
from pathlib import Path
from typing import Any

import pytest

from arachnix import cli, ir
from arachnix.viz import layout, viz

FIXTURE = Path(os.environ.get("ARACHNIX_SIMPLE_EVAL", Path(__file__).parent / "fixtures" / "eval.json"))


@pytest.fixture
def raw() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text())  # fresh per test, safe to mutate


@pytest.fixture
def h(raw: dict[str, Any]) -> ir.Harness:
    return ir.Harness(raw)


# --- helpers ----------------------------------------------------------------

def _name(x: Any) -> str:
    return next(iter(x)) if isinstance(x, dict) else x


def _edges(spec: dict[str, Any]) -> set[tuple[str, str]]:
    """The left-to-right graph WireViz hands to Graphviz: connector -> cable -> connector."""
    edges: set[tuple[str, str]] = set()
    for c in spec["connections"]:
        if len(c) >= 2:
            edges.add((_name(c[0]), _name(c[1])))
        if len(c) == 3:
            edges.add((_name(c[1]), _name(c[2])))
    return edges


def _acyclic(edges: set[tuple[str, str]]) -> bool:
    indeg = {n: 0 for e in edges for n in e}
    for _, b in edges:
        indeg[b] += 1
    ready, seen = [n for n, d in indeg.items() if d == 0], 0
    while ready:
        n = ready.pop()
        seen += 1
        for a, b in edges:
            if a == n:
                indeg[b] -= 1
                if indeg[b] == 0:
                    ready.append(b)
    return seen == len(indeg)


def random_raw(seed: int, *, self_loops: bool = False) -> dict[str, Any]:
    """A random harness in the shape Nix emits: valid and dangling cores, splices, bad endpoints."""
    rng = random.Random(seed)
    conns = {
        f"c{i}": {"bom": None, "connType": None, "groups": [], "pinCount": 4,
                  "pins": [{"name": f"P{j}", "nc": False, "state": "satisfied", "supply": 1} for j in range(4)]}
        for i in range(rng.randint(2, 6))
    }
    cables: dict[str, Any] = {}
    cores: dict[str, Any] = {}
    for k in range(rng.randint(1, 4)):
        ids = []
        for m in range(rng.randint(1, 4)):
            free, ends = list(conns), []
            for _ in range(rng.choice([0, 1, 2, 2, 2, 3, 3, 4])):
                roll = rng.random()
                if roll < 0.08:
                    ends.append({"conn": None, "pin": None, "status": "NULL"})
                elif roll < 0.16:
                    ends.append({"conn": "ghost", "pin": "A", "status": "NO CONN"})
                elif roll < 0.24:
                    ends.append({"conn": rng.choice(list(conns)), "pin": "ZZ", "status": "NO PIN"})
                elif pool := (list(conns) if self_loops else free):
                    c = rng.choice(pool)
                    if c in free:
                        free.remove(c)
                    ends.append({"conn": c, "pin": f"P{rng.randrange(4)}", "status": "SUCCESS"})
            good = [e for e in ends if e["status"] == "SUCCESS"]
            root = rng.choice(good) if len(good) >= 3 and rng.random() < 0.6 else None
            cid = f"w{k}.{m}"
            cores[cid] = {"cable": f"w{k}", "color": ["#FF0000"], "endpoints": ends,
                          "root": root and {"conn": root["conn"], "pin": root["pin"]}}
            ids.append(cid)
        cables[f"w{k}"] = {"bom": None, "cores": ids}
    return {"ok": True, "results": [], "output": {"connectors": conns, "cables": cables, "cores": cores}}


# --- the evaluation view ----------------------------------------------------

def test_ir_view(h: ir.Harness) -> None:
    assert h.ok is False
    assert (h.pin_no["ecu", "CAN_H"], h.pin_no["ecu", "12V"]) == (1, 3)
    assert [ir.label(c, h.cores[c]) for c in h.cables["canBus"]["cores"]] == ["0", "1"]
    assert len(ir.valid(h.cores["power.gnd"])) == 1  # its ecu#GND endpoint is NO PIN
    # diagnostics roll up from child paths: 3 endpoint errors + the splice warning
    assert len(h.diagnostics("cores.power.jumper")) == 4
    # ...with a boundary: "cores.power" is not a prefix of "cores.power.x" by accident
    assert h.diagnostics("cores.pow") == []


def test_bad_input_degrades_instead_of_crashing(raw: dict[str, Any]) -> None:
    spare = raw["output"]["cores"]["power.spare"]
    spare["endpoints"] += [
        {"conn": None, "pin": None, "status": "NULL"},       # `endpoint-unparseable`
        {"conn": "x", "pin": "y", "status": "NEW STATUS"},   # something Nix grows later
    ]
    for pin in raw["output"]["connectors"]["sensor"]["pins"]:
        if pin["name"] == "GND":                              # wired to a named N/C pin
            pin["nc"], pin["state"] = True, "nc"
    assert len(ir.valid(spare)) == 1
    spec = viz.build_spec(ir.Harness(raw))
    assert [{"sensor": [2]}, {"power": [1]}] in spec["connections"]  # the N/C pin is drawn to


# --- the diagram ------------------------------------------------------------

def test_fixture_diagram(h: ir.Harness) -> None:
    spec = viz.build_spec(h)
    assert "ecu" in spec["connectors"] and "canBus" in spec["cables"]
    splice = next(k for k in spec["connectors"] if k.startswith("splice") and "power" in k)

    # ecu#12V is the declared root: ecu -> box -> splice -> box -> {dash, sensor}
    edges = _edges(spec)
    assert any(_name(c[0]) == "ecu" and _name(c[-1]) == splice for c in spec["connections"] if len(c) == 3)
    assert len({a for a, b in edges if b == splice}) == 1
    assert len({b for a, b in edges if a == splice}) == 1

    # a core's diagnostics are shown once, not once per box
    notes = "\n".join(c.get("notes", "") for c in spec["cables"].values())
    assert notes.count("pin 'GND' is not declared on connector 'ecu'") == 1


def test_split_cable_is_one_bom_line(raw: dict[str, Any]) -> None:
    raw["output"]["cables"]["power"]["bom"] = {"desc": None, "mfr": "Acme", "sku": "PWR-18"}
    boxes = [c for k, c in viz.build_spec(ir.Harness(raw))["cables"].items() if k.startswith("power")]
    assert len(boxes) > 1  # the cable really was split for drawing
    assert [b.get("mpn") for b in boxes].count("PWR-18") == 1
    assert [b.get("ignore_in_bom", False) for b in boxes].count(False) == 1


def test_no_cycles_on_random_harnesses() -> None:
    """The bug behind the 'arbitrary sides': a wire drawn each way round makes a cycle."""
    for seed in range(300):
        spec = viz.build_spec(ir.Harness(random_raw(seed)))
        assert _acyclic(_edges(spec)), f"cycle for seed {seed}"
        names = [*spec["connectors"], *spec["cables"]]
        assert len(names) == len(set(names)) and not any(set(".:<>&") & set(n) for n in names), seed
    # a jumper between two pins of one connector is a real loop; it just must not crash
    assert viz.build_spec(ir.Harness(random_raw(7, self_loops=True)))["connections"]


def test_text_is_escaped(raw: dict[str, Any]) -> None:
    """WireViz doesn't escape: a raw `&` or `<` in a label is a Graphviz syntax error."""
    next(r for r in raw["results"] if r["path"] == "connectors.dash")["msg"] = "x<y & z"
    notes = viz.build_spec(ir.Harness(raw))["connectors"]["dash"]["notes"]
    assert "x&lt;y &amp; z" in notes


# --- layout and names -------------------------------------------------------

def test_layout() -> None:
    adj = {"ecu": {"dash", "sensor"}, "dash": {"ecu"}, "sensor": {"ecu"}}
    assert layout.order(adj) == ["ecu", "dash", "sensor"]          # hub leftmost
    assert layout.order(adj, ["sensor"]) == ["sensor", "ecu", "dash"]  # pinned first
    with pytest.raises(ValueError, match="nope"):
        layout.order(adj, ["nope"])


def test_names(raw: dict[str, Any], h: ir.Harness) -> None:
    names = viz.Names(h)
    assert names.derive("power") == "power_2"  # "power" is a real cable
    assert (names.derive("a.b"), names.derive("a:b")) == ("a_b", "a_b_2")  # unique, never merged

    for bad in ["a.b", "a:b", "a<b", "a>b", "a&b"]:
        r = json.loads(json.dumps(raw))
        r["output"]["connectors"][bad] = r["output"]["connectors"].pop("dash")
        with pytest.raises(ValueError, match="rename it"):
            viz.build_spec(ir.Harness(r))

    raw["output"]["cables"]["ecu"] = raw["output"]["cables"].pop("canBus")  # same name as a connector
    with pytest.raises(ValueError, match="clashes"):
        viz.build_spec(ir.Harness(raw))


# --- command line, and real WireViz (skipped when absent, as in the Nix build) --

def test_cli_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["viz", str(FIXTURE), "--json"]) == 0
    out, err = capsys.readouterr()
    assert "ecu" in json.loads(out)["connectors"]
    assert "core power.jumper has no valid endpoint" in err  # its diagnostics aren't silently lost


@pytest.mark.skipif(shutil.which("wireviz") is None, reason="wireviz not on PATH")
def test_wireviz_renders(raw: dict[str, Any], h: ir.Harness, tmp_path: Path) -> None:
    assert viz.render(viz.build_spec(h), tmp_path) == 0
    assert (tmp_path / "harness.svg").exists()
    next(r for r in raw["results"] if r["path"] == "connectors.dash")["msg"] = "x<y & z"
    assert viz.render(viz.build_spec(ir.Harness(raw)), tmp_path) == 0  # escaped text survives Graphviz
    for seed in range(8):
        assert viz.render(viz.build_spec(ir.Harness(random_raw(seed))), tmp_path) == 0, seed
