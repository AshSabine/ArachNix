"""Left-to-right order of connectors: the one thing WireViz can't decide.

WireViz does no layout of its own. It hands Graphviz a left-to-right graph in
which the first element of each connection goes left of the last, so emission
order directly corresponds to layout. Draw one wire `ecu -> dash` and another
`dash -> ecu` and Graphviz is handed a cycle. Fixing one total order and drawing
every wire from lower to higher makes cycles impossible.

`order` is the seam for a smarter solver (e.g. NetworkX crossing minimisation):
it takes a plain adjacency dict and returns connector ids left to right; position
is rank. Anything that returns a permutation of the connectors can replace it.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence

__all__ = ["order"]

def order(adj: dict[str, set[str]], pinned: Sequence[str] = ()) -> list[str]:
    """Default: the best-connected connector is the hub and goes leftmost, the
    rest follow by distance from it (ties by name). `pinned` ids go first, in
    the given order, because no heuristic can know the intended picture."""
    unknown = [c for c in pinned if c not in adj]
    if unknown:
        raise ValueError(f"unknown connector(s) in order: {', '.join(unknown)}")

    depth: dict[str, int] = {}
    for seed in sorted(adj, key=lambda c: (-len(adj[c]), c)):
        if seed in depth:
            continue
        depth[seed] = 0
        queue = deque([seed])
        while queue:
            cur = queue.popleft()
            for nxt in sorted(adj[cur]):
                if nxt not in depth:
                    depth[nxt] = depth[cur] + 1
                    queue.append(nxt)

    rest = sorted((c for c in adj if c not in pinned), key=lambda c: (depth[c], c))
    return [*pinned, *rest]
