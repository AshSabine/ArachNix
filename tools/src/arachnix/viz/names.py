""" Indentifier escaping to survive WireViz syntax.

"""

from __future__ import annotations

import re

from arachnix import ir

__all__ = ["Names"]

# Names. `.` and `:` are Graphviz port syntax; `<`, `>` and `&` end up inside
# HTML labels. Everything else I tried (hyphens, spaces, unicode) renders fine.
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

