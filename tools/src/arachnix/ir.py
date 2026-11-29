from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
import json
from typing import Any, Self, TextIO


# ---------------------------------------------------------------------------
# Enums (closed vocabularies emitted by Nix)
# ---------------------------------------------------------------------------

class EndpointStatus(StrEnum):
    SUCCESS = "SUCCESS"
    NO_CONN = "NO CONN"
    NO_PIN = "NO PIN"
    # Add whatever string netlist.nix emits if an endpoint fails syntax parsing
    # (e.g. BAD_SYNTAX = "BAD SYNTAX").


class PinState(StrEnum):
    SATISFIED = "satisfied"
    UNSATISFIED = "unsatisfied"
    OVERSATISFIED = "oversatisfied"
    NC = "nc"


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


# ---------------------------------------------------------------------------
# Value Objects & Entities
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class Bom:
    desc: str | None = None
    mfr: str | None = None
    sku: str | None = None

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> Self:
        return cls(
            desc=raw.get("desc"),
            mfr=raw.get("mfr"),
            sku=raw.get("sku"),
        )


@dataclass(frozen=True, slots=True)
class PinRef:
    """Structural reference to a pin on a connector (drops Nix's `raw` string)."""
    conn: str
    pin: str

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> Self:
        return cls(conn=raw["conn"], pin=raw["pin"])


@dataclass(frozen=True, slots=True)
class Pin:
    index: int  # 0-based position in the JSON array
    name: str | None
    nc: bool
    state: PinState
    supply: int

    @property
    def number(self) -> int:
        """1-based physical cavity number."""
        return self.index + 1

    @classmethod
    def from_dict(cls, index: int, raw: Mapping[str, Any]) -> Self:
        return cls(
            index=index,
            name=raw.get("name"),
            nc=bool(raw["nc"]),
            state=PinState(raw["state"]),
            supply=int(raw["supply"]),
        )


@dataclass(frozen=True, slots=True)
class Endpoint:
    conn: str | None
    pin: str | None
    status: EndpointStatus

    @property
    def ok(self) -> bool:
        return self.status is EndpointStatus.SUCCESS

    @property
    def ref(self) -> PinRef | None:
        if self.conn is None or self.pin is None:
            return None
        return PinRef(self.conn, self.pin)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> Self:
        return cls(
            conn=raw.get("conn"),
            pin=raw.get("pin"),
            status=EndpointStatus(raw["status"]),
        )


@dataclass(frozen=True, slots=True)
class Connector:
    id: str
    conn_type: str | None
    groups: tuple[str, ...]
    pin_count: int
    pins: tuple[Pin, ...]
    bom: Bom | None

    @classmethod
    def from_dict(cls, conn_id: str, raw: Mapping[str, Any]) -> Self:
        return cls(
            id=conn_id,
            conn_type=raw.get("connType"),
            groups=tuple(raw.get("groups", ())),
            pin_count=int(raw["pinCount"]),
            pins=tuple(
                Pin.from_dict(idx, p) for idx, p in enumerate(raw.get("pins", ()))
            ),
            bom=Bom.from_dict(raw["bom"]) if raw.get("bom") else None,
        )


@dataclass(frozen=True, slots=True)
class SpliceTopology:
    """Resolved star topology for a core joining 3 or more valid endpoints."""
    root: Endpoint
    branches: tuple[Endpoint, ...]


@dataclass(frozen=True, slots=True)
class Core:
    id: str
    cable: str | None
    color: tuple[str, ...]
    color_fallback: bool
    dangling: bool
    endpoints: tuple[Endpoint, ...]
    root: PinRef | None

    @property
    def label(self) -> str:
        """Short wire label derived by stripping the `<cable>.` ID prefix."""
        if self.cable:
            return self.id.removeprefix(f"{self.cable}.")
        return self.id

    @property
    def valid_endpoints(self) -> tuple[Endpoint, ...]:
        """Endpoints that resolved cleanly to an existing connector and pin."""
        return tuple(ep for ep in self.endpoints if ep.ok)

    def as_splice(self) -> SpliceTopology | None:
        """Return star topology (root + branches) if this core joins 3+ valid pins."""
        valid = self.valid_endpoints
        if len(valid) < 3:
            return None

        root_idx = 0
        if self.root is not None:
            for idx, ep in enumerate(valid):
                if ep.ref == self.root:
                    root_idx = idx
                    break

        branches = tuple(ep for idx, ep in enumerate(valid) if idx != root_idx)
        return SpliceTopology(root=valid[root_idx], branches=branches)

    @classmethod
    def from_dict(cls, core_id: str, raw: Mapping[str, Any]) -> Self:
        return cls(
            id=core_id,
            cable=raw.get("cable"),
            color=tuple(raw.get("color", ())),
            color_fallback=bool(raw.get("colorFallback", False)),
            dangling=bool(raw.get("dangling", False)),
            endpoints=tuple(
                Endpoint.from_dict(ep) for ep in raw.get("endpoints", ())
            ),
            root=PinRef.from_dict(raw["root"]) if raw.get("root") else None,
        )


@dataclass(frozen=True, slots=True)
class Cable:
    id: str
    bom: Bom | None
    conns: tuple[str, ...]
    cores: tuple[str, ...]  # Ordered core IDs

    @classmethod
    def from_dict(cls, cable_id: str, raw: Mapping[str, Any]) -> Self:
        return cls(
            id=cable_id,
            bom=Bom.from_dict(raw["bom"]) if raw.get("bom") else None,
            conns=tuple(raw.get("conns", ())),
            cores=tuple(raw.get("cores", ())),
        )


@dataclass(frozen=True, slots=True)
class Diagnostic:
    id: str
    path: str
    severity: Severity
    stage: str
    msg: str
    ignored: bool

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> Self:
        return cls(
            id=raw["id"],
            path=raw["path"],
            severity=Severity(raw["severity"]),
            stage=raw["stage"],
            msg=raw["msg"],
            ignored=bool(raw.get("ignored", False)),
        )


@dataclass(frozen=True, slots=True)
class Stats:
    checked: int
    failed: int

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> Self:
        return cls(checked=int(raw["checked"]), failed=int(raw["failed"]))


# ---------------------------------------------------------------------------
# Top-Level Harness IR + Query Helpers
# ---------------------------------------------------------------------------

def _path_matches(path: str, prefix: str) -> bool:
    """Boundary-safe prefix match: `cores.power` matches `cores.power.gnd`, not `cores.power2`."""
    if path == prefix:
        return True
    return path.startswith(prefix) and path[len(prefix)] in (".", "[")


@dataclass(frozen=True, slots=True)
class Harness:
    ok: bool
    connectors: dict[str, Connector]
    cables: dict[str, Cable]
    cores: dict[str, Core]
    results: tuple[Diagnostic, ...]
    stats: Stats

    # Internal lookup indexes built once on initialization
    _pin_index: dict[PinRef, Pin] = field(init=False, repr=False, compare=False)
    _pin_cores: dict[PinRef, tuple[Core, ...]] = field(
        init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        pin_index: dict[PinRef, Pin] = {}
        for conn in self.connectors.values():
            for pin in conn.pins:
                if not pin.nc and pin.name is not None:
                    pin_index.setdefault(PinRef(conn.id, pin.name), pin)

        pin_cores_mut: dict[PinRef, list[Core]] = {}
        for core in self.cores.values():
            seen: set[PinRef] = set()
            for ep in core.valid_endpoints:
                ref = ep.ref
                if ref is not None and ref not in seen:
                    seen.add(ref)
                    pin_cores_mut.setdefault(ref, []).append(core)

        object.__setattr__(self, "_pin_index", pin_index)
        object.__setattr__(
            self,
            "_pin_cores",
            {ref: tuple(cs) for ref, cs in pin_cores_mut.items()},
        )

    def pin_of(self, conn_id: str, pin_name: str) -> Pin | None:
        """Look up a declared non-N/C Pin by connector ID and pin name."""
        return self._pin_index.get(PinRef(conn_id, pin_name))

    def cores_of(self, cable_id: str) -> tuple[Core, ...]:
        """Resolve a cable's ordered core IDs into Core objects."""
        return tuple(self.cores[cid] for cid in self.cables[cable_id].cores)

    def cores_at(self, conn_id: str, pin_name: str) -> tuple[Core, ...]:
        """Return all cores validly terminated on a given connector pin."""
        return self._pin_cores.get(PinRef(conn_id, pin_name), ())

    def diagnostics_for(
        self, prefix: str, *, include_ignored: bool = False
    ) -> tuple[Diagnostic, ...]:
        """Collect all diagnostics at or beneath a hierarchical IR path."""
        return tuple(
            d
            for d in self.results
            if (include_ignored or not d.ignored) and _path_matches(d.path, prefix)
        )

    @property
    def dangling_cores(self) -> tuple[Core, ...]:
        return tuple(c for c in self.cores.values() if c.dangling)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Self:
        out = data["output"]
        # Accepts either `connectors` or legacy `conns` during schema migration
        raw_conns = out["connectors"] if "connectors" in out else out["conns"]

        return cls(
            ok=bool(data["ok"]),
            connectors={
                cid: Connector.from_dict(cid, c) for cid, c in raw_conns.items()
            },
            cables={
                cid: Cable.from_dict(cid, cb) for cid, cb in out["cables"].items()
            },
            cores={
                cid: Core.from_dict(cid, c) for cid, c in out["cores"].items()
            },
            results=tuple(Diagnostic.from_dict(r) for r in data.get("results", ())),
            stats=Stats.from_dict(data["stats"]),
        )


# ---------------------------------------------------------------------------
# Public Entrypoints
# ---------------------------------------------------------------------------

def loads(text: str) -> Harness:
    """Parse an ArachNix evaluation JSON string into a Harness IR."""
    return Harness.from_dict(json.loads(text))


def load(stream: TextIO) -> Harness:
    """Read and parse an ArachNix evaluation JSON document from a file or stdin."""
    return Harness.from_dict(json.load(stream))
