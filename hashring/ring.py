"""Consistent hashing.

The problem: you have N cache or storage nodes and a key needs to live on one
of them. `hash(key) % N` is the obvious answer and it is wrong in production -
change N by one and almost every key moves, so every cache goes cold at once.

Consistent hashing fixes that by hashing *nodes and keys into the same space*
and giving each key to the next node clockwise from it on the ring. Adding a
node takes its share from its neighbours only, so roughly 1/(N+1) of keys move
instead of nearly all of them.

Virtual nodes are what make it fair. One point per node gives lumpy ranges: a
node that happens to sit in a large gap takes far more keys than the others.
Instead each node is placed at many points (replicas), which smooths the
distribution - and lets weights work by giving a node proportionally more
points.
"""
from __future__ import annotations

import bisect
import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class Node:
    name: str
    weight: int
    replicas: int


def _hash(value: str) -> int:
    """Stable 128-bit hash, so the ring is identical across processes and runs."""
    return int.from_bytes(hashlib.md5(value.encode("utf-8")).digest()[:8], "big")


class HashRing:
    """A hash ring of weighted nodes.

    `replicas` is the number of virtual points per unit of weight: a node with
    weight 2 gets twice as many points as a node with weight 1.
    """

    def __init__(self, replicas: int = 160):
        if replicas < 1:
            raise ValueError("replicas must be at least 1")
        self._replicas = replicas
        self._points: list[int] = []          # sorted virtual point hashes
        self._owners: dict[int, str] = {}     # point -> node name
        self._nodes: dict[str, Node] = {}

    def add_node(self, name: str, weight: int = 1) -> None:
        if name in self._nodes:
            raise ValueError(f"node {name!r} is already on the ring")
        if weight < 1:
            raise ValueError("weight must be at least 1")

        self._nodes[name] = Node(name=name, weight=weight, replicas=self._replicas * weight)
        for i in range(self._replicas * weight):
            point = _hash(f"{name}#{i}")
            # A collision would silently steal another node's range, so refuse it
            # rather than pretend the ring is fair when it is not.
            if point in self._owners:
                raise ValueError(f"hash collision at {point} between {name!r} and {self._owners[point]!r}")
            self._owners[point] = name
            bisect.insort(self._points, point)

    def remove_node(self, name: str) -> None:
        node = self._nodes.pop(name, None)
        if node is None:
            raise ValueError(f"unknown node {name!r}")
        for i in range(node.replicas):
            point = _hash(f"{name}#{i}")
            self._owners.pop(point, None)
            index = bisect.bisect_left(self._points, point)
            if index < len(self._points) and self._points[index] == point:
                self._points.pop(index)

    def get_node(self, key: str) -> str:
        """Return the node that owns a key."""
        if not self._points:
            raise ValueError("the ring is empty")
        point = _hash(key)
        # First node clockwise from the key, wrapping to the start.
        index = bisect.bisect_right(self._points, point)
        if index == len(self._points):
            index = 0
        return self._owners[self._points[index]]

    def nodes(self) -> list[str]:
        return sorted(self._nodes)

    def points(self) -> int:
        return len(self._points)

    def distribution(self, keys: list[str]) -> dict[str, int]:
        """How many of the given keys each node owns."""
        counts = {name: 0 for name in self._nodes}
        for key in keys:
            counts[self.get_node(key)] += 1
        return counts

    def share(self, keys: list[str]) -> dict[str, float]:
        """Each node's share of the keys as a percentage."""
        counts = self.distribution(keys)
        total = len(keys) or 1
        return {name: count * 100.0 / total for name, count in counts.items()}
