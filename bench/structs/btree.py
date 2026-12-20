"""B-tree with the usual textbook insert and delete (CLRS chapter 18).

`order` is the minimum degree t, so every node except the root holds between t-1 and 2t-1 keys. Keys can be any
values that compare with each other. Compared with the course project's tree this one fixes the node split for
internal nodes (the left half must keep t children, not t-1), uses a delete that works for internal keys, and
searches inside a node with a binary search. The tree can also describe what a lookup did through `trace`.
"""
from bisect import bisect_left


class Node:
    __slots__ = ("leaf", "keys", "vals", "kids")

    def __init__(self, leaf):
        self.leaf = leaf
        self.keys = []
        self.vals = []
        self.kids = []


class BTree:
    def __init__(self, order=32):
        if order < 2:
            raise ValueError("order must be at least 2")
        self.t = order
        self.root = Node(True)
        self._n = 0

    def __len__(self):
        return self._n

    @property
    def order(self):
        return self.t

    # ---- lookup -------------------------------------------------------------------------------------
    def get(self, key, default=None):
        node = self.root
        while True:
            i = bisect_left(node.keys, key)
            if i < len(node.keys) and node.keys[i] == key:
                return node.vals[i]
            if node.leaf:
                return default
            node = node.kids[i]

    def __contains__(self, key):
        sentinel = object()
        return self.get(key, sentinel) is not sentinel

    def trace(self, key):
        """Descends like get() but counts the nodes visited and the key comparisons of a binary search in each node."""
        node, visited, compared = self.root, 0, 0
        while True:
            visited += 1
            lo, hi = 0, len(node.keys)
            while lo < hi:
                mid = (lo + hi) // 2
                compared += 1
                if node.keys[mid] < key:
                    lo = mid + 1
                else:
                    hi = mid
            if lo < len(node.keys):
                compared += 1
                if node.keys[lo] == key:
                    return {"found": True, "nodes": visited, "compared": compared, "height": self.height()}
            if node.leaf:
                return {"found": False, "nodes": visited, "compared": compared, "height": self.height()}
            node = node.kids[lo]

    def height(self):
        h, node = 1, self.root
        while not node.leaf:
            node = node.kids[0]
            h += 1
        return h

    def node_count(self):
        count, stack = 0, [self.root]
        while stack:
            n = stack.pop()
            count += 1
            stack.extend(n.kids)
        return count

    def items(self):
        def walk(n):
            if n.leaf:
                yield from zip(n.keys, n.vals)
            else:
                for i, k in enumerate(n.keys):
                    yield from walk(n.kids[i])
                    yield k, n.vals[i]
                yield from walk(n.kids[-1])
        return walk(self.root)

    # ---- insert -------------------------------------------------------------------------------------
    def insert(self, key, value=None):
        """Adds key. An existing key gets its value replaced. Returns True when the key is new."""
        node = self.root
        while True:
            i = bisect_left(node.keys, key)
            if i < len(node.keys) and node.keys[i] == key:
                node.vals[i] = value
                return False
            if node.leaf:
                break
            node = node.kids[i]
        root = self.root
        if len(root.keys) == 2 * self.t - 1:
            new_root = Node(False)
            new_root.kids.append(root)
            self.root = new_root
            self._split_child(new_root, 0)
        self._insert_nonfull(self.root, key, value)
        self._n += 1
        return True

    def _insert_nonfull(self, x, key, value):
        while not x.leaf:
            i = bisect_left(x.keys, key)
            if len(x.kids[i].keys) == 2 * self.t - 1:
                self._split_child(x, i)
                if key > x.keys[i]:
                    i += 1
            x = x.kids[i]
        i = bisect_left(x.keys, key)
        x.keys.insert(i, key)
        x.vals.insert(i, value)

    def _split_child(self, x, i):
        t = self.t
        y = x.kids[i]
        z = Node(y.leaf)
        x.keys.insert(i, y.keys[t - 1])
        x.vals.insert(i, y.vals[t - 1])
        x.kids.insert(i + 1, z)
        z.keys, z.vals = y.keys[t:], y.vals[t:]
        y.keys, y.vals = y.keys[: t - 1], y.vals[: t - 1]
        if not y.leaf:
            z.kids = y.kids[t:]
            y.kids = y.kids[:t]              # t children stay on the left. The course code kept t-1, which broke the node.

    # ---- delete -------------------------------------------------------------------------------------
    def delete(self, key):
        if key not in self:
            return False
        self._delete(self.root, key)
        self._n -= 1
        return True

    def _delete(self, x, key):
        t = self.t
        i = bisect_left(x.keys, key)
        if i < len(x.keys) and x.keys[i] == key:
            if x.leaf:
                x.keys.pop(i)
                x.vals.pop(i)
                return
            left, right = x.kids[i], x.kids[i + 1]
            if len(left.keys) >= t:
                pk, pv = self._max_entry(left)
                x.keys[i], x.vals[i] = pk, pv
                self._delete(left, pk)
            elif len(right.keys) >= t:
                sk, sv = self._min_entry(right)
                x.keys[i], x.vals[i] = sk, sv
                self._delete(right, sk)
            else:
                self._merge(x, i)
                self._delete(x.kids[i], key)
            return
        if x.leaf:
            return
        if len(x.kids[i].keys) < t:
            i = self._fill(x, i)
        self._delete(x.kids[i], key)

    @staticmethod
    def _max_entry(x):
        while not x.leaf:
            x = x.kids[-1]
        return x.keys[-1], x.vals[-1]

    @staticmethod
    def _min_entry(x):
        while not x.leaf:
            x = x.kids[0]
        return x.keys[0], x.vals[0]

    def _fill(self, x, i):
        t = self.t
        if i > 0 and len(x.kids[i - 1].keys) >= t:
            child, left = x.kids[i], x.kids[i - 1]
            child.keys.insert(0, x.keys[i - 1])
            child.vals.insert(0, x.vals[i - 1])
            x.keys[i - 1], x.vals[i - 1] = left.keys.pop(), left.vals.pop()
            if not left.leaf:
                child.kids.insert(0, left.kids.pop())
            return i
        if i < len(x.kids) - 1 and len(x.kids[i + 1].keys) >= t:
            child, right = x.kids[i], x.kids[i + 1]
            child.keys.append(x.keys[i])
            child.vals.append(x.vals[i])
            x.keys[i], x.vals[i] = right.keys.pop(0), right.vals.pop(0)
            if not right.leaf:
                child.kids.append(right.kids.pop(0))
            return i
        if i > 0:
            self._merge(x, i - 1)
            return i - 1
        self._merge(x, i)
        return i

    def _merge(self, x, i):
        left, right = x.kids[i], x.kids[i + 1]
        left.keys += [x.keys[i]] + right.keys
        left.vals += [x.vals[i]] + right.vals
        if not left.leaf:
            left.kids += right.kids
        x.keys.pop(i)
        x.vals.pop(i)
        x.kids.pop(i + 1)
        if x is self.root and not x.keys:
            self.root = left

    # ---- checking -----------------------------------------------------------------------------------
    def check(self):
        """Returns a list of broken rules, empty when the tree is a valid B-tree of this order."""
        problems = []
        depths = set()

        def walk(n, depth, lo, hi):
            if n.leaf:
                depths.add(depth)
            if n is not self.root and not (self.t - 1 <= len(n.keys) <= 2 * self.t - 1):
                problems.append(f"node with {len(n.keys)} keys at depth {depth}")
            if n is self.root and len(n.keys) > 2 * self.t - 1:
                problems.append("root is over full")
            if any(n.keys[j] >= n.keys[j + 1] for j in range(len(n.keys) - 1)):
                problems.append(f"keys out of order at depth {depth}")
            if lo is not None and n.keys and n.keys[0] <= lo:
                problems.append("key below its range")
            if hi is not None and n.keys and n.keys[-1] >= hi:
                problems.append("key above its range")
            if not n.leaf:
                if len(n.kids) != len(n.keys) + 1:
                    problems.append(f"{len(n.keys)} keys but {len(n.kids)} children at depth {depth}")
                    return
                bounds = [lo] + n.keys + [hi]
                for j, c in enumerate(n.kids):
                    walk(c, depth + 1, bounds[j], bounds[j + 1])

        walk(self.root, 0, None, None)
        if len(depths) > 1:
            problems.append("leaves at different depths")
        return problems
