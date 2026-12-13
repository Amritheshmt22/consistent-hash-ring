import unittest

from hashring.ring import HashRing


def make_ring(nodes, replicas=160):
    ring = HashRing(replicas=replicas)
    for name in nodes:
        ring.add_node(name)
    return ring


class HashRingTests(unittest.TestCase):
    def test_single_node_owns_everything(self):
        ring = make_ring(["only"])
        for i in range(50):
            self.assertEqual(ring.get_node(f"key-{i}"), "only")

    def test_lookup_is_deterministic(self):
        first = make_ring(["a", "b", "c"])
        second = make_ring(["a", "b", "c"])
        for i in range(100):
            key = f"key-{i}"
            self.assertEqual(first.get_node(key), second.get_node(key))

    def test_empty_ring_raises(self):
        with self.assertRaises(ValueError):
            HashRing().get_node("key")

    def test_duplicate_node_rejected(self):
        ring = make_ring(["a"])
        with self.assertRaises(ValueError):
            ring.add_node("a")

    def test_unknown_node_removal_rejected(self):
        with self.assertRaises(ValueError):
            make_ring(["a"]).remove_node("nope")

    def test_bad_arguments_rejected(self):
        with self.assertRaises(ValueError):
            HashRing(replicas=0)
        ring = make_ring([])
        with self.assertRaises(ValueError):
            ring.add_node("x", weight=0)

    def test_distribution_is_reasonably_even(self):
        ring = make_ring(["a", "b", "c", "d"])
        keys = [f"user:{i}" for i in range(20000)]
        share = ring.share(keys)
        # Perfectly even would be 25% each; virtual nodes should stay close.
        for name, pct in share.items():
            self.assertGreater(pct, 15.0, f"{name} got only {pct:.1f}%")
            self.assertLess(pct, 35.0, f"{name} got {pct:.1f}%")

    def test_weights_shift_traffic(self):
        ring = HashRing(replicas=200)
        ring.add_node("small", weight=1)
        ring.add_node("big", weight=3)
        keys = [f"k{i}" for i in range(20000)]
        share = ring.share(keys)
        # A 1:3 weight split should land near 25/75.
        self.assertGreater(share["big"], 60.0)
        self.assertLess(share["big"], 90.0)
        self.assertGreater(share["small"], 10.0)

    def test_adding_a_node_moves_only_its_share(self):
        keys = [f"user:{i}" for i in range(20000)]
        ring = make_ring(["a", "b", "c", "d"])
        before = {key: ring.get_node(key) for key in keys}

        ring.add_node("e")
        moved = sum(1 for key in keys if ring.get_node(key) != before[key])
        fraction = moved / len(keys)
        # Ideal is 1/5 = 20%; anything close to 100% would mean the ring is not
        # consistent at all.
        self.assertGreater(fraction, 0.08, f"only {fraction:.1%} moved")
        self.assertLess(fraction, 0.35, f"{fraction:.1%} moved, too many")

    def test_removing_a_node_moves_only_its_share(self):
        keys = [f"user:{i}" for i in range(20000)]
        ring = make_ring(["a", "b", "c", "d"])
        before = {key: ring.get_node(key) for key in keys}

        ring.remove_node("c")
        moved = sum(1 for key in keys if ring.get_node(key) != before[key])
        fraction = moved / len(keys)
        self.assertGreater(fraction, 0.08)
        self.assertLess(fraction, 0.45)

    def test_removing_all_nodes_empties_the_ring(self):
        ring = make_ring(["a", "b"])
        ring.remove_node("a")
        ring.remove_node("b")
        self.assertEqual(ring.points(), 0)
        with self.assertRaises(ValueError):
            ring.get_node("key")

    def test_virtual_nodes_control_point_count(self):
        self.assertEqual(HashRing(replicas=10).__class__(replicas=10).points(), 0)
        ring = HashRing(replicas=10)
        ring.add_node("a")
        self.assertEqual(ring.points(), 10)
        ring.add_node("b", weight=2)
        self.assertEqual(ring.points(), 30)


if __name__ == "__main__":
    unittest.main()
