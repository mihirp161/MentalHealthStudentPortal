import random
import sys
import unittest

sys.setrecursionlimit(10000)
from bench.structs.btree import BTree
from bench.structs.hash_table import HashTable, fnv1a, sum_of_chars
from bench.structs.legacy_btree import BTree as LegacyBTree
from bench.structs.legacy_hash_table import HashTable as LegacyHashTable


class HashTableTests(unittest.TestCase):
    def test_matches_dict_under_random_operations(self):
        for fn in (fnv1a, sum_of_chars):
            rnd = random.Random(7)
            ht, ref = HashTable(fn), {}
            for _ in range(6000):
                key = f"DD{rnd.randrange(1, 900)}"
                if rnd.random() < 0.6:
                    added = ht.put(key, rnd.random())
                    self.assertEqual(added, key not in ref)
                    ref.setdefault(key, ht.get(key))
                else:
                    got = ht.remove(key)
                    self.assertEqual(got is not None, key in ref)
                    ref.pop(key, None)
                self.assertEqual(len(ht), len(ref))
            for k, v in ref.items():
                self.assertEqual(ht.get(k), v)

    def test_grows_and_shrinks(self):
        ht = HashTable()
        for i in range(500):
            ht.put(f"k{i}", i)
        self.assertGreater(ht.slot_count, 256)
        for i in range(500):
            ht.remove(f"k{i}")
        self.assertEqual(ht.slot_count, HashTable.MIN_SIZE)

    def test_trace_counts_comparisons(self):
        ht = HashTable(sum_of_chars)
        ht.put("ab", 1)
        ht.put("ba", 2)                           # anagram, same slot
        t = ht.trace("ba")
        self.assertTrue(t["found"])
        self.assertEqual(t["compared"], 2)
        self.assertEqual(t["chain"], 2)

    def test_original_hash_collapses_the_course_ids(self):
        ids = [f"DD{i}" for i in range(1, 100000)]
        self.assertEqual(len({sum_of_chars(s) for s in ids}), 135)
        self.assertGreater(len({fnv1a(s) % 131072 for s in ids}), 50000)

    def test_legacy_table_still_behaves(self):
        old = LegacyHashTable()
        for i in range(300):
            old.put(f"DD{i}", i)
        self.assertEqual(old.get("DD17"), 17)


class BTreeTests(unittest.TestCase):
    def test_matches_dict_oracle_at_several_orders(self):
        for order in (2, 3, 4, 5, 16, 64):
            for seed in range(8):
                rnd = random.Random(order * 1000 + seed)
                tree, ref = BTree(order), {}
                for step in range(1500):
                    k = rnd.randrange(300)
                    if rnd.random() < 0.6:
                        self.assertEqual(tree.insert(k, step), k not in ref)
                        ref[k] = step
                    else:
                        self.assertEqual(tree.delete(k), k in ref)
                        ref.pop(k, None)
                    if step % 50 == 0:
                        self.assertEqual(tree.check(), [], f"order={order} seed={seed} step={step}")
                self.assertEqual(tree.check(), [])
                self.assertEqual(len(tree), len(ref))
                self.assertEqual(list(tree.items()), sorted(ref.items()))

    def test_trace_agrees_with_get(self):
        tree = BTree(4)
        for k in range(0, 400, 2):
            tree.insert(k, k)
        for k in (0, 2, 398, 7, 401):
            self.assertEqual(tree.trace(k)["found"], k in tree)
        self.assertGreater(tree.trace(200)["nodes"], 1)

    def test_height_stays_small_at_the_course_order(self):
        tree = BTree(500)
        for k in range(50000):
            tree.insert(k)
        self.assertLessEqual(tree.height(), 3)


class LegacyBTreeBugs(unittest.TestCase):
    """The original code, unchanged. These tests document what it does, so they pass while the bugs exist."""

    def test_internal_split_breaks_inserts_at_small_orders(self):
        tree = LegacyBTree(2)
        with self.assertRaises(IndexError):
            for k in random.Random(1).sample(range(1, 1000), 200):
                tree.insert((k, str(k), {}))

    def test_deleting_an_internal_key_raises(self):
        tree = LegacyBTree(500)
        keys = list(range(1, 3001))
        for k in keys:
            tree.insert((k, str(k), {}))
        separator = tree.root.keys[0][0]
        with self.assertRaises((AttributeError, TypeError, IndexError)):   # which one depends on the sibling sizes
            tree.delete(tree.root, separator)


if __name__ == "__main__":
    unittest.main()
