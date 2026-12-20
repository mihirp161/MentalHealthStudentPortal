"""Benchmarks of the course project's structures against improved ones.

The same file runs on a normal Python (run_native.py) and inside Pyodide (run_pyodide.mjs), so both numbers come
from identical code. Every experiment returns plain dicts that are written to JSON and drawn by plot.py.

Method: each lookup number is the time of a pass of 5,000 random successful lookups divided by 5,000, measured
seven times after a warm up pass, with the garbage collector paused. The table keeps the median and the extremes.
The loop and the function call are part of every number, because every structure pays for them in the same way.
"""
import gc
import platform
import random
import sqlite3
import statistics
import sys
import time
from bisect import bisect_left

from structs.btree import BTree
from structs.hash_table import HashTable, fnv1a, sum_of_chars
from structs.legacy_btree import BTree as LegacyBTree
from structs.legacy_hash_table import HashTable as LegacyHashTable

sys.setrecursionlimit(20000)
RECORD = {"n": 1}


def ids_for(n):
    return ["DD%d" % i for i in range(1, n + 1)]


def machine():
    cpu = "unknown"
    try:
        with open("/proc/cpuinfo") as fh:
            cpu = next(line.split(":", 1)[1].strip() for line in fh if line.startswith("model name"))
    except Exception:
        pass
    return {"python": sys.version.split()[0], "implementation": platform.python_implementation(), "platform": sys.platform,
            "cpu": cpu, "machine": platform.machine()}


def timed(fn):
    t = time.perf_counter()
    out = fn()
    return out, time.perf_counter() - t


def lookups(fn, probe, repeats=7, warm=500):
    for k in probe[:warm]:
        fn(k)
    gc.collect()
    gc.disable()
    runs = []
    try:
        for _ in range(repeats):
            t = time.perf_counter()
            for k in probe:
                fn(k)
            runs.append((time.perf_counter() - t) / len(probe) * 1e6)
    finally:
        gc.enable()
    return {"median": statistics.median(runs), "min": min(runs), "max": max(runs)}


# ---- builders --------------------------------------------------------------------------------------
def build_legacy_hash(ids):
    t = LegacyHashTable()
    for s in ids:
        t.put(s, RECORD)
    return t


def build_hash(ids, fn):
    t = HashTable(fn)
    for s in ids:
        t.put(s, RECORD)
    return t


def build_legacy_btree(ids, order):
    t = LegacyBTree(order)
    for s in ids:
        t.insert((hash(s), s, RECORD))
    return t


def build_btree(ids, order):
    t = BTree(order)
    for s in ids:
        t.insert(s, RECORD)
    return t


def build_sqlite(ids):
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE t (id TEXT PRIMARY KEY, n INTEGER) WITHOUT ROWID")
    c.executemany("INSERT INTO t VALUES (?, 1)", ((s,) for s in ids))
    c.commit()
    return c


def chain_stats(table):
    lengths = [len(s) for s in table._slots]
    total = sum(lengths)
    used = [c for c in lengths if c]
    return {"slots": len(lengths), "used": len(used), "longest": max(lengths),
            "mean_compared": sum(c * (c + 1) / 2 for c in used) / total}


def legacy_depth(tree):
    d, node = 1, tree.root
    while not node.leaf:
        node = node.child[0]
        d += 1
    return d


# ---- experiments -----------------------------------------------------------------------------------
def structures(n, samples=5000, seed=11, repeats=7, only=None):
    """Build time and lookup time of every structure with the IDs DD1 to DDn."""
    ids = ids_for(n)
    shuffled = ids[:]
    random.Random(seed).shuffle(shuffled)               # insertion order does not follow the key order
    probe = random.Random(seed + 1).choices(ids, k=samples)
    plans = [
        ("Hash table, original", lambda: build_legacy_hash(shuffled), lambda t: t.get),
        ("Hash table, same code, sum of characters", lambda: build_hash(shuffled, sum_of_chars), lambda t: t.get),
        ("Hash table, FNV-1a", lambda: build_hash(shuffled, fnv1a), lambda t: t.get),
        ("B-tree order 500, original", lambda: build_legacy_btree(shuffled, 500), lambda t: (lambda s: t.search(hash(s)))),
        ("B-tree order 500, binary search in nodes", lambda: build_btree(shuffled, 500), lambda t: t.get),
        ("B-tree order 32", lambda: build_btree(shuffled, 32), lambda t: t.get),
        ("Sorted list and bisect", lambda: sorted(shuffled), lambda t: (lambda s: t[bisect_left(t, s)])),
        ("Python dict", lambda: {s: RECORD for s in shuffled}, lambda t: t.get),
        ("SQLite primary key", lambda: build_sqlite(shuffled), lambda c: (lambda s: c.execute("SELECT n FROM t WHERE id = ?", (s,)).fetchone())),
    ]
    rows = []
    for name, build, make_lookup in plans:
        if only and name not in only:
            continue
        obj, b = timed(build)
        row = {"n": n, "structure": name, "build_s": b, "lookup_us": lookups(make_lookup(obj), probe, repeats)}
        if name.startswith("Hash table"):
            row.update(chain_stats(obj))
        rows.append(row)
        del obj
    return rows


def hash_scaling(sizes, samples=5000, repeats=5):
    """The original table, the same table with the same hash, and the same table with FNV-1a, as the data grows."""
    out = []
    for n in sizes:
        out += structures(n, samples=samples, repeats=repeats,
                          only=("Hash table, original", "Hash table, same code, sum of characters", "Hash table, FNV-1a", "Python dict"))
    return out


def order_sweep(n=99999, samples=5000, repeats=5):
    ids = ids_for(n)
    random.Random(5).shuffle(ids)
    probe = random.Random(6).choices(ids, k=samples)
    rows = []
    for order in (2, 3, 4, 8, 16, 32, 64, 128, 250, 500, 1000):
        tree, b = timed(lambda: build_btree(ids, order))
        rows.append({"impl": "fixed", "order": order, "n": n, "build_s": b, "lookup_us": lookups(tree.get, probe, repeats),
                     "height": tree.height(), "nodes": tree.node_count()})
    for order in (16, 32, 64, 128, 250, 350, 500, 750, 1000):
        row = {"impl": "original", "order": order, "n": n}
        tree = LegacyBTree(order)
        done, t = 0, time.perf_counter()
        try:
            for s in ids:
                tree.insert((hash(s), s, RECORD))
                done += 1
        except Exception as e:
            row.update(error=type(e).__name__, inserted_before_error=done)
            rows.append(row)
            continue
        row["build_s"] = time.perf_counter() - t
        row["height"] = legacy_depth(tree)
        row["lookup_us"] = lookups(lambda s: tree.search(hash(s)), probe, repeats)
        rows.append(row)
    return rows


def first_failure(order, seed, limit):
    """How many random inserts the original B-tree takes before an internal node splits and it raises."""
    rnd = random.Random(seed)
    tree = LegacyBTree(order)
    for i in range(1, limit + 1):
        try:
            tree.insert((rnd.getrandbits(62), "k", None))
        except Exception as e:
            return {"order": order, "seed": seed, "inserted": i - 1, "error": type(e).__name__}
    return {"order": order, "seed": seed, "inserted": None, "limit": limit}


def failure_thresholds(orders=(4, 8, 16, 32, 64, 128), seeds=(1, 2, 3, 4, 5), big=(500,), big_limit=1_600_000, big_seeds=(1, 2)):
    rows = [first_failure(o, s, 400_000) for o in orders for s in seeds]
    rows += [first_failure(o, s, big_limit) for o in big for s in big_seeds]
    return rows


def delete_failures(n=5000, order=500, runs=100):
    """Delete half of n random keys from the original tree, many times, and count how each run ends."""
    from collections import Counter
    outcomes, messages = Counter(), Counter()
    for seed in range(runs):
        rnd = random.Random(seed)
        keys = rnd.sample(range(1, 10 * n), n)
        t = LegacyBTree(order)
        for k in keys:
            t.insert((k, str(k), {}))
        try:
            for k in rnd.sample(keys, n // 2):
                t.delete(t.root, k)
        except Exception as e:
            outcomes["raised"] += 1
            messages[type(e).__name__] += 1
            continue
        outcomes["finished"] += 1
    return {"n": n, "order": order, "runs": runs, "outcomes": dict(outcomes), "errors": dict(messages)}
