"""usage: python bench/run_native.py <experiment> [output file]

Experiments: hash, structures, orders, failures, deletes. Results are written as JSON next to the other results.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


def main():
    exp = sys.argv[1]
    os.makedirs(RESULTS, exist_ok=True)
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(RESULTS, "native_%s.json" % exp)
    t = time.time()
    if exp == "hash":
        data = core.hash_scaling([1000, 2000, 5000, 10000, 20000, 50000, 99999])
    elif exp == "structures":
        data = core.structures(99999) + core.structures(20000)
    elif exp == "orders":
        data = core.order_sweep()
    elif exp == "failures":
        data = core.failure_thresholds()
    elif exp == "deletes":
        data = core.delete_failures()
    else:
        raise SystemExit("unknown experiment")
    with open(out, "w") as fh:
        json.dump({"experiment": exp, "machine": core.machine(), "seconds": time.time() - t, "data": data}, fh, indent=1)
    print(exp, "done in %.0f s ->" % (time.time() - t), out)


if __name__ == "__main__":
    main()
