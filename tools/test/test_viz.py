import os
from pathlib import Path
from arachnix import ir, viz

DEFAULT_FIXTURE = Path(__file__).parent / "fixtures" / "eval.json"
FIXTURE = Path(os.environ.get("ARACHNIX_SIMPLE_EVAL", DEFAULT_FIXTURE))

def test_viz_spec_builds() -> None:
    with FIXTURE.open() as f:
        harness = ir.load(f)

    spec = viz.build_wireviz_spec(harness)
    assert "ecu" in spec["connectors"]
    assert "canBus" in spec["cables"]
    assert any(k.startswith("splice") and "power" in k for k in spec["connectors"])

def test_load_simple_eval() -> None:
    with FIXTURE.open() as f:
        harness = ir.load(f)

    assert harness.ok is False
    assert harness.pin_of("ecu", "CAN_H").number == 1
    assert harness.pin_of("ecu", "12V").number == 3

    # Ordered cable cores + stripped wire labels
    assert [c.label for c in harness.cores_of("canBus")] == ["0", "1"]

    # Rooted 3-way splice on power.v12
    splice = harness.cores["power.v12"].as_splice()
    assert splice is not None
    assert splice.root.ref == ir.PinRef("ecu", "12V")
    assert {b.ref for b in splice.branches} == {
        ir.PinRef("dash", "12V"),
        ir.PinRef("sensor", "12V"),
    }

    # Boundary-safe diagnostic rollup catches child endpoint errors + core warning
    jumper_diags = harness.diagnostics_for("cores.power.jumper")
    assert len(jumper_diags) == 4
