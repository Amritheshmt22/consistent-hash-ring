"""Command line demo: python3 -m hashring

Prints the key distribution for a four-node ring, then adds a fifth node and
shows how many keys moved - which is the whole argument for consistent hashing.
"""
from __future__ import annotations

import argparse

from .ring import HashRing


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="hashring", description="Consistent hashing demo")
    parser.add_argument("-k", "--keys", type=int, default=10000, help="number of keys to distribute")
    parser.add_argument("-r", "--replicas", type=int, default=160, help="virtual nodes per unit weight")
    parser.add_argument("--weighted", action="store_true", help="give node-c weight 2 and node-d weight 3")
    args = parser.parse_args(argv)

    keys = [f"user:{i}" for i in range(args.keys)]
    ring = HashRing(replicas=args.replicas)

    initial = ["node-a", "node-b", "node-c", "node-d"]
    for name in initial:
        weight = 1
        if args.weighted and name == "node-c":
            weight = 2
        if args.weighted and name == "node-d":
            weight = 3
        ring.add_node(name, weight=weight)

    print(f"ring with {len(initial)} nodes and {ring.points()} virtual points")
    print(f"total weight: {sum(n.weight for n in ring._nodes.values())}")
    print("\nkey distribution:")
    for name, pct in sorted(ring.share(keys).items()):
        bar = "#" * int(pct / 2)
        print(f"  {name:8s} {pct:5.1f}%  {bar}")

    before = {key: ring.get_node(key) for key in keys}
    ring.add_node("node-e")
    moved = sum(1 for key in keys if ring.get_node(key) != before[key])
    print(f"\nafter adding node-e ({ring.points()} points):")
    print(f"  keys moved: {moved} of {len(keys)} ({moved * 100.0 / len(keys):.1f}%)")
    print(f"  ideal move: {100.0 / 5:.1f}% (1 of 5 nodes' worth)")
    print("\nwith plain modulo hashing, adding a node would move almost every key.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
