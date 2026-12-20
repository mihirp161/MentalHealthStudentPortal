"""Writes the saved benchmark results that the Benchmarks page of the portal shows.

    python bench/summary.py [output file]        default: portal/benchmarks.json

Every number comes from the JSON files in bench/results, so rerunning the benchmarks and this script updates the
page. The figures are drawn by plot.py (python bench/plot.py portal/static/bench) and named in each entry.
"""
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")


def load(name):
    with open(os.path.join(RES, name)) as fh:
        return json.load(fh)


def us(v):
    return round(v, 2) if v < 10 else round(v, 1)


def machine(m):
    return "%s %s on %s (%s)" % (m["implementation"], m["python"], m["cpu"], m["machine"])


def build():
    structures = load("native_structures.json")
    rows99 = [r for r in structures["data"] if r["n"] == 99999]
    by_name = {r["structure"]: r for r in rows99}
    orig, fnv = by_name["Hash table, original"], by_name["Hash table, FNV-1a"]
    hashing = load("native_hash.json")
    orders = load("native_orders.json")
    failures = load("native_failures.json")
    deletes = load("native_deletes.json")
    wasm = load("pyodide.json")
    native = machine(structures["machine"])
    entries = []

    entries.append({
        "id": "hash_clusters", "title": "Where 99,999 student IDs land in the hash table", "figure": "fig2_hash_clusters.png",
        "caption": "The course project's hash function added up the characters of an ID, so DD12 and DD21 always landed in the "
                   "same slot. With 99,999 students the table used %d of its %s slots and a lookup compared %s keys on average. "
                   "FNV-1a spread the same IDs over %s slots." % (orig["used"], format(orig["slots"], ","),
                                                               format(round(orig["mean_compared"]), ","), format(fnv["used"], ",")),
        "columns": ["Hash table", "Slots in use", "Longest chain", "Keys compared per lookup", "Microseconds per lookup"],
        "rows": [[name.replace("Hash table, ", ""), format(r["used"], ","), format(r["longest"], ","), format(r["mean_compared"], ",.1f"),
                  us(r["lookup_us"]["median"])]
                 for name, r in by_name.items() if name.startswith("Hash table")],
        "machine": native, "source": "bench/results/native_structures.json"})

    sizes = sorted({r["n"] for r in hashing["data"]})
    names = ["Hash table, original", "Hash table, same code, sum of characters", "Hash table, FNV-1a", "Python dict"]
    cell = {(r["n"], r["structure"]): r["lookup_us"]["median"] for r in hashing["data"]}
    entries.append({
        "id": "hash_scaling", "title": "The original hash table got slower as it grew", "figure": "fig3_hash_scaling.png",
        "caption": "A lookup in the original table took %s microseconds with 1,000 students and %s with 99,999, because the "
                   "chains grew with the table. With FNV-1a it stayed near one microsecond."
                   % (us(cell[(1000, names[0])]), us(cell[(99999, names[0])])),
        "columns": ["Students", "Original", "Same code, sum of characters", "FNV-1a", "Python dict"],
        "rows": [[format(n, ",")] + [us(cell[(n, k)]) for k in names] for n in sizes],
        "unit": "microseconds per lookup, the median of seven runs",
        "machine": machine(hashing["machine"]), "source": "bench/results/native_hash.json"})

    ranked = sorted(rows99, key=lambda r: r["lookup_us"]["median"])
    entries.append({
        "id": "structures", "title": "Nine ways to find one student among 99,999", "figure": "fig4_structures.png",
        "caption": "The original hash table took %d times as long per lookup as the same table with FNV-1a, and the original "
                   "B-tree %d times as long as the same tree with a binary search inside each node. Python's own dict is the "
                   "fastest of all." % (round(orig["lookup_us"]["median"] / fnv["lookup_us"]["median"]),
                                         round(by_name["B-tree order 500, original"]["lookup_us"]["median"]
                                               / by_name["B-tree order 500, binary search in nodes"]["lookup_us"]["median"])),
        "columns": ["Structure", "Microseconds per lookup", "Seconds to build"],
        "rows": [[r["structure"], us(r["lookup_us"]["median"]), round(r["build_s"], 3)] for r in ranked],
        "machine": native, "source": "bench/results/native_structures.json"})

    fixed = {r["order"]: r for r in orders["data"] if r["impl"] == "fixed"}
    original = {r["order"]: r for r in orders["data"] if r["impl"] == "original"}
    rows = []
    for order in sorted(set(fixed) | set(original)):
        f, o = fixed.get(order), original.get(order)
        rows.append([order, us(f["lookup_us"]["median"]) if f else "",
                     "" if not o else ("crashed after %s inserts" % format(o["inserted_before_error"], ",") if "error" in o
                                       else us(o["lookup_us"]["median"]))])
    entries.append({
        "id": "btree_order", "title": "B-tree order: the fixed tree against the original", "figure": "fig5_btree_order.png",
        "caption": "The original tree searched each node from left to right, so a bigger order made it slower, and at the smaller "
                   "orders it crashed before it held all 99,999 students. The fixed tree was fast at every order.",
        "columns": ["Order", "Fixed tree", "Original code"], "rows": rows, "unit": "microseconds per lookup with 99,999 students",
        "machine": machine(orders["machine"]), "source": "bench/results/native_orders.json"})

    runs = {}
    for r in failures["data"]:
        runs.setdefault(r["order"], []).append(r["inserted"])
    entries.append({
        "id": "failures", "title": "When the original B-tree first breaks", "figure": "fig6_failure_threshold.png",
        "caption": "Random inserts until the first error, five runs per order (two for order 500). The order the app used, 500, "
                   "needed about %s students before the bug showed, which is why the course dataset of 99,999 never hit it."
                   % format(int(round(statistics.median(runs[500]), -4)), ","),
        "columns": ["Order", "Runs", "Median inserts before the first error", "Fewest", "Most"],
        "rows": [[o, len(v), format(round(statistics.median(v)), ","), format(min(v), ","), format(max(v), ",")]
                 for o, v in sorted(runs.items())],
        "machine": machine(failures["machine"]), "source": "bench/results/native_failures.json"})

    d = deletes["data"]
    entries.append({
        "id": "deletes", "title": "Deleting from the original B-tree", "figure": None,
        "caption": "Each run put %s random keys into the original tree of order %d and then deleted half of them in random "
                   "order. %d of the %d runs stopped with an error before the deletes were done."
                   % (format(d["n"], ","), d["order"], d["outcomes"].get("raised", 0), d["runs"]),
        "columns": ["Runs", "Stopped with an error"] + ["%s" % k for k in sorted(d["errors"])],
        "rows": [[d["runs"], d["outcomes"].get("raised", 0)] + [d["errors"][k] for k in sorted(d["errors"])]],
        "machine": machine(deletes["machine"]), "source": "bench/results/native_deletes.json"})

    nat20 = {r["structure"]: r["lookup_us"]["median"] for r in structures["data"] if r["n"] == 20000}
    py = sorted(wasm["structures_20000"], key=lambda r: r["lookup_us"]["median"])
    ratios = [r["lookup_us"]["median"] / nat20[r["structure"]] for r in py]
    entries.append({
        "id": "wasm", "title": "The same code in the browser", "figure": "fig7_wasm.png",
        "caption": "The demo runs Python compiled to WebAssembly. The same benchmark code, run that way, took a median of %.1f "
                   "times as long per lookup as on the machine itself." % statistics.median(ratios),
        "columns": ["Structure", "On the machine", "In WebAssembly", "Times as long"],
        "rows": [[r["structure"], us(nat20[r["structure"]]), us(r["lookup_us"]["median"]), "%.1f" % q] for r, q in zip(py, ratios)],
        "unit": "microseconds per lookup with 20,000 students",
        "machine": "%s, and %s %s compiled to WebAssembly (Pyodide) run by Node %s" % (native, wasm["machine"]["implementation"],
                                                                                     wasm["machine"]["python"], wasm["node"]),
        "source": "bench/results/pyodide.json"})
    return {"entries": entries}


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "portal", "benchmarks.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(build(), fh, indent=1)
        fh.write("\n")
    print("wrote", out)
