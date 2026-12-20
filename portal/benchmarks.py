"""The saved benchmark results of the course project's data structures, shown on the Benchmarks page.

bench/summary.py writes benchmarks.json from the raw results in bench/results, and bench/plot.py draws the figures
that the entries name. Nothing here runs a benchmark.
"""
import functools
import json
import os
import re

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "benchmarks.json")
NUMBER = re.compile(r"-?[\d,]*\.?\d+")


@functools.lru_cache(maxsize=1)
def entries():
    with open(PATH, encoding="utf-8") as fh:
        return json.load(fh)["entries"]


def pick(entry_id):
    """The entry with that id, or the first one when the id is missing or unknown."""
    for entry in entries():
        if entry["id"] == entry_id:
            return entry
    return entries()[0]


def is_number(value):
    if isinstance(value, bool):
        return False
    return isinstance(value, (int, float)) or (isinstance(value, str) and NUMBER.fullmatch(value) is not None)


def table(entry):
    """The entry's table with every column marked as numbers or text, so that columns of numbers line up on the
    right, also where the numbers were written as text with thousands separators. Empty cells do not count."""
    numeric = [all(is_number(row[i]) for row in entry["rows"] if row[i] != "") for i in range(len(entry["columns"]))]
    return {"columns": list(zip(entry["columns"], numeric)), "rows": [list(zip(row, numeric)) for row in entry["rows"]]}
