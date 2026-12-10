"""A minimal, dependency-free directed acyclic graph.

The graph knows node names and the edges between them, nothing more. It has no idea
what a node *does*. Keeping graph algorithms separate from execution makes both easier
to test, and lets the same graph code serve planning, scheduling and visualisation.
"""

from __future__ import annotations

import heapq
from collections import deque
from collections.abc import Iterable, Iterator


class CycleError(ValueError):
    """Raised when an edge would introduce a cycle."""

    def __init__(self, cycle: list[str]) -> None:
        self.cycle = cycle
        super().__init__("cycle detected: " + " -> ".join(cycle))


class DAG:
    """A directed acyclic graph of string-named nodes.

    An edge ``upstream -> downstream`` means "upstream must finish before downstream
    starts". Acyclicity is checked on every insert, so a ``DAG`` is always valid.

    Wherever an algorithm is free to choose between nodes, it prefers the order in
    which they were added. That makes every result deterministic and easy to test.
    """

    def __init__(self) -> None:
        self._order: dict[str, int] = {}
        self._downstream: dict[str, set[str]] = {}
        self._upstream: dict[str, set[str]] = {}

    # -- construction -------------------------------------------------------------

    def add_node(self, node: str) -> None:
        """Add ``node`` if it is not already present."""
        if node not in self._order:
            self._order[node] = len(self._order)
            self._downstream[node] = set()
            self._upstream[node] = set()

    def add_edge(self, upstream: str, downstream: str) -> None:
        """Add ``upstream -> downstream``, creating either node if needed.

        Raises:
            CycleError: if the edge would create a cycle. The graph is left unchanged.
        """
        if upstream == downstream:
            raise CycleError([upstream, downstream])
        # A new edge u -> v closes a cycle exactly when v can already reach u.
        if upstream in self and downstream in self:
            path = self._path(downstream, upstream)
            if path is not None:
                raise CycleError([upstream, *path])
        self.add_node(upstream)
        self.add_node(downstream)
        self._downstream[upstream].add(downstream)
        self._upstream[downstream].add(upstream)

    # -- inspection ---------------------------------------------------------------

    def __contains__(self, node: object) -> bool:
        return node in self._order

    def __iter__(self) -> Iterator[str]:
        return iter(self._order)

    def __len__(self) -> int:
        return len(self._order)

    def __repr__(self) -> str:
        return f"DAG(nodes={len(self)}, edges={len(self.edges)})"

    @property
    def nodes(self) -> list[str]:
        """All nodes, in insertion order."""
        return list(self._order)

    @property
    def edges(self) -> list[tuple[str, str]]:
        """All ``(upstream, downstream)`` pairs, in a stable order."""
        return [(u, v) for u in self._order for v in self._sorted(self._downstream[u])]

    def upstream(self, node: str) -> list[str]:
        """Nodes with an edge into ``node`` (its direct dependencies)."""
        return self._sorted(self._upstream[self._require(node)])

    def downstream(self, node: str) -> list[str]:
        """Nodes with an edge out of ``node`` (its direct dependents)."""
        return self._sorted(self._downstream[self._require(node)])

    def ancestors(self, node: str) -> list[str]:
        """Every node ``node`` transitively depends on."""
        return self._reachable(self._require(node), self._upstream)

    def descendants(self, node: str) -> list[str]:
        """Every node that transitively depends on ``node``."""
        return self._reachable(self._require(node), self._downstream)

    def roots(self) -> list[str]:
        """Nodes with no dependencies: where execution can begin."""
        return [n for n in self._order if not self._upstream[n]]

    def leaves(self) -> list[str]:
        """Nodes nothing depends on: the graph's final outputs."""
        return [n for n in self._order if not self._downstream[n]]

    # -- algorithms ---------------------------------------------------------------

    def topological_sort(self) -> list[str]:
        """Order nodes so every edge points forward (Kahn's algorithm).

        Repeatedly take a node whose dependencies are all done, then "remove" it by
        decrementing its dependents' remaining in-degree. Ties go to the node added
        first. Runs in O(V log V + E).
        """
        remaining = {n: len(self._upstream[n]) for n in self._order}
        ready = [(self._order[n], n) for n, count in remaining.items() if count == 0]
        heapq.heapify(ready)
        order: list[str] = []
        while ready:
            _, node = heapq.heappop(ready)
            order.append(node)
            for child in self._downstream[node]:
                remaining[child] -= 1
                if remaining[child] == 0:
                    heapq.heappush(ready, (self._order[child], child))
        if len(order) != len(self):  # pragma: no cover - add_edge prevents this
            raise RuntimeError("graph contains a cycle; DAG invariant was violated")
        return order

    def layers(self) -> list[list[str]]:
        """Group nodes into layers whose dependencies all sit in earlier layers.

        Nodes in the same layer never depend on each other, so they could run in
        parallel. The number of layers is the length of the longest path through the
        graph: the minimum number of sequential steps, however many workers you have.
        """
        depth: dict[str, int] = {}
        for node in self.topological_sort():
            depth[node] = 1 + max((depth[p] for p in self._upstream[node]), default=-1)
        result: list[list[str]] = [[] for _ in range(1 + max(depth.values(), default=-1))]
        for node in self._order:
            result[depth[node]].append(node)
        return result

    def subgraph(self, nodes: Iterable[str]) -> DAG:
        """The graph induced by ``nodes``: those nodes and the edges between them."""
        keep = {self._require(n) for n in nodes}
        sub = DAG()
        for node in self._order:
            if node in keep:
                sub.add_node(node)
        for upstream, downstream in self.edges:
            if upstream in keep and downstream in keep:
                sub.add_edge(upstream, downstream)
        return sub

    def to_mermaid(self, direction: str = "TD") -> str:
        """Render as a Mermaid flowchart (GitHub Markdown and mermaid.live render it)."""
        ids = {node: f"n{i}" for i, node in enumerate(self._order)}
        lines = [f"flowchart {direction}"]
        lines += [f'    {ids[node]}["{node}"]' for node in self._order]
        lines += [f"    {ids[u]} --> {ids[v]}" for u, v in self.edges]
        return "\n".join(lines)

    # -- helpers ------------------------------------------------------------------

    def _require(self, node: str) -> str:
        if node not in self._order:
            raise KeyError(f"unknown node: {node!r}")
        return node

    def _sorted(self, nodes: Iterable[str]) -> list[str]:
        return sorted(nodes, key=self._order.__getitem__)

    def _reachable(self, start: str, edges: dict[str, set[str]]) -> list[str]:
        seen: set[str] = set()
        stack = [start]
        while stack:
            for neighbour in edges[stack.pop()]:
                if neighbour not in seen:
                    seen.add(neighbour)
                    stack.append(neighbour)
        return self._sorted(seen)

    def _path(self, start: str, goal: str) -> list[str] | None:
        """Shortest downstream path from ``start`` to ``goal`` (breadth-first)."""
        parent: dict[str, str | None] = {start: None}
        queue = deque([start])
        while queue:
            node = queue.popleft()
            if node == goal:
                path: list[str] = []
                cursor: str | None = node
                while cursor is not None:
                    path.append(cursor)
                    cursor = parent[cursor]
                return path[::-1]
            for child in self._sorted(self._downstream[node]):
                if child not in parent:
                    parent[child] = node
                    queue.append(child)
        return None
