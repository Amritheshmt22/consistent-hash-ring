# consistent-hash-ring

A consistent hash ring with virtual nodes, in Python. It answers the question
every distributed cache has to answer - "which node owns this key?" - without
the catastrophic reshuffle that `hash(key) % N` causes when N changes.

```
$ python3 -m hashring -k 5000
ring with 4 nodes and 640 virtual points
total weight: 4

key distribution:
  node-a    22.3%  ###########
  node-b    26.9%  #############
  node-c    24.4%  ############
  node-d    26.4%  #############

after adding node-e (800 points):
  keys moved: 1034 of 5000 (20.7%)
  ideal move: 20.0% (1 of 5 nodes' worth)
```

20.7% of keys moved when a fifth node joined, against an ideal of 20%.
Modulo hashing would have moved about 80%.

## What it does

- `HashRing(replicas=160)` with `add_node(name, weight)`, `remove_node(name)`,
  `get_node(key)`, `distribution(keys)` and `share(keys)`.
- Nodes and keys are hashed into the same 64-bit space; a key belongs to the
  first node clockwise from it, wrapping at the end.
- **Virtual nodes**: each unit of weight places `replicas` points on the ring,
  which is what makes the distribution even instead of lumpy.
- **Weights**: a node with weight 2 gets twice the points, and therefore
  roughly twice the keys.
- 12 tests, including the two properties that matter: the distribution stays
  near even, and adding or removing a node moves only its share.

## How it works

```
        hash space (0 ─────────────────────────────────▶ 2^64)
points:   a#0   c#1   b#0   d#2   a#1   c#0   b#3   d#0
            │     │     │     │     │     │     │     │
key "user:42" hashes here ──┘
                            └──▶ next point clockwise is b#0, so node b owns it
```

**Why modulo breaks.** With `hash(key) % N`, changing N from 4 to 5 changes the
divisor, so the remainder changes for almost every key: roughly 80% of keys move
and every cache on every node goes cold at once. The ring avoids this because a
key's owner depends on the *neighbours* of its position, not on how many nodes
exist. A new node only takes the arc between its predecessor and itself.

**Why one point per node is not enough.** A single point per node gives each
node a random-sized arc - with four nodes, one can easily take 60% of the keys.
Placing many virtual points per node (160 here) averages the arcs out. More
replicas means a smoother split, at the cost of a bigger lookup table; 100-200
is the usual range.

**Lookups are a binary search.** The points live in a sorted list, so a lookup
is `bisect_right` and one array index - O(log V) where V is the number of
virtual points, not the number of keys.

**Collisions are refused, not ignored.** Two nodes landing on the same point
would silently give one node the other's range. `add_node` raises instead of
pretending the ring is fair.

## Key files

| File | What is inside |
| --- | --- |
| `hashring/ring.py` | `HashRing`: the sorted point list, `add_node`, `remove_node`, `get_node`, distribution helpers. |
| `hashring/cli.py` | The demo above: distribution before and after a node joins, plus `--weighted`. |
| `hashring/__main__.py` | Lets `python3 -m hashring` work. |
| `tests/test_ring.py` | 12 tests: determinism, even distribution, weights, minimal movement on join/leave, error cases. |

## How to run

Needs Python 3.10+. No dependencies.

```bash
python3 -m hashring                        # 10k keys, 4 nodes, then a 5th joins
python3 -m hashring -k 100000 -r 320       # smoother split with more virtual nodes
python3 -m hashring --weighted             # node-c weight 2, node-d weight 3

python3 -m unittest discover -s tests -t .
```

## What I learned

- **Consistency is a property you can test.** "Only its share moves" is not a
  feeling: hash 20,000 keys, add a node, count how many changed owner, and
  assert it lands between 8% and 35%. That test would fail immediately for a
  modulo implementation.
- **Virtual nodes are the difference between a ring and a useful ring.** With
  one point per node the spread is visibly unfair; with 160 the four nodes land
  within a few points of 25% each.
- **Weights fall out of the same mechanism.** There is no separate weighted
  code path - weight is just "how many points", which is a good sign the
  abstraction is right.
- **A hash collision is a correctness bug, not a curiosity.** Two nodes on one
  point means one node owns another's arc; raising is better than quietly
  serving the wrong data.

## Limits and next steps

- MD5 truncated to 64 bits is fine for placement (it is not a security
  boundary); a faster hash like xxhash would be the choice at high volume.
- Replication is not built in: for N replicas, walk the ring and take the next
  N distinct nodes.
- No rebalancing logic - it tells you which keys moved, it does not move data.
- Next steps: replica walks, a bounded-load variant (cap each node's share),
  and a persistent ring layout so every client agrees without recomputing.

## AI assistance

Built with an AI pair programmer (Instinct) writing code, tests and this README
alongside me. The design, the measurements and running the suite were done in
the same session. Treat it as AI-assisted work, not purely hand-written code.
