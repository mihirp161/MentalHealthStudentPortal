"""Draws the figures of the post from the JSON files in bench/results. usage: python bench/plot.py <output folder>"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, NullFormatter, NullLocator

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
BG, INK, TEAL, ORANGE, BRICK, SLATE, SAND, GREEN, BLUE = "#f6f0e2", "#26323a", "#0f6b6b", "#c9772a", "#a23e3e", "#6b7780", "#ddd3bb", "#4b6b54", "#2f5d8a"

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG, "axes.edgecolor": INK, "axes.labelcolor": INK,
    "text.color": INK, "xtick.color": "#4a5860", "ytick.color": "#4a5860", "font.family": "DejaVu Sans", "font.size": 11,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 12, "axes.titleweight": "normal",
    "figure.titlesize": 13.5, "grid.color": SAND, "grid.linewidth": 0.8, "legend.frameon": False, "legend.fontsize": 9.5,
})


def load(name):
    with open(os.path.join(RES, name)) as fh:
        return json.load(fh)


def save(fig, out, name):
    fig.savefig(os.path.join(out, name), dpi=200, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    print("wrote", name)


def fig1_flag_math(out):
    s = json.load(open(os.path.join(HERE, "screening.json")))
    fig, (a, b) = plt.subplots(1, 2, figsize=(13.2, 5.2), gridspec_kw={"width_ratios": [1.15, 1]})
    xs = [i / 1000 for i in range(5, 501)]
    styles = [(TEAL, "-"), (TEAL, "--"), (ORANGE, "-")]
    for c, (color, ls) in zip(s["curves"], styles):
        ys = [100 * c["sens"] * p / (c["sens"] * p + (1 - c["spec"]) * (1 - p)) for p in xs]
        a.plot([100 * p for p in xs], ys, color=color, ls=ls, lw=2.4, label=c["label"])
    ref = s["prevalence_reference"]
    a.axvline(100 * ref["value"], color=BRICK, ls=":", lw=1.8)
    a.text(100 * ref["value"] + 0.8, 4, "18.5 percent of first-year students\nscreened positive for major depression\nin the WHO survey", color=BRICK, fontsize=9)
    a.axhline(50, color=SLATE, lw=0.8, ls=":")
    a.text(49.5, 51.5, "half of the flags are right", ha="right", color=SLATE, fontsize=9)
    a.set_xlim(0, 50); a.set_ylim(0, 100)
    a.set_xlabel("How common the condition is among the students taking the test (%)")
    a.set_ylabel("Chance that a flagged student has the condition (%)")
    a.set_title("How often a flag is right")
    a.grid(True, axis="y"); a.legend(loc="upper left", bbox_to_anchor=(0.0, 1.0))

    prev, sens, spec = 0.15, 0.88, 0.85
    sick = round(1000 * prev); tp = round(sick * sens); fn = sick - tp; well = 1000 - sick; tn = round(well * spec); fp = well - tn
    cols = 40
    kinds = [("tp", tp, TEAL, TEAL, 1.0), ("fp", fp, ORANGE, ORANGE, 1.0), ("fn", fn, BG, TEAL, 1.6), ("tn", tn, SAND, SAND, 1.0)]
    i = 0
    for _, count, face, edge, lw in kinds:
        for _ in range(count):
            b.scatter(i % cols, -(i // cols), s=46, facecolor=face, edgecolor=edge, linewidth=lw)
            i += 1
    b.set_xlim(-1, cols); b.set_ylim(-(1000 // cols), 1.5); b.axis("off")
    b.set_title("1,000 students, 15 in 100 with the condition")
    handles = [Line2D([], [], marker="o", ls="", color=TEAL, label="flagged, has it (%d)" % tp),
               Line2D([], [], marker="o", ls="", color=ORANGE, label="flagged, does not have it (%d)" % fp),
               Line2D([], [], marker="o", ls="", markerfacecolor=BG, markeredgecolor=TEAL, label="not flagged, has it (%d)" % fn),
               Line2D([], [], marker="o", ls="", color=SAND, label="not flagged, does not have it (%d)" % tn)]
    b.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=2, fontsize=9, title="PHQ-9 at cutoff 10, 88 percent and 85 percent", title_fontsize=9)
    fig.suptitle("At the usual cutoff, close to half of the flagged students do not have the condition", y=1.02)
    save(fig, out, "fig1_flag_math.png")


def chain_counts(fn, n, size):
    counts = {}
    for i in range(1, n + 1):
        h = fn("DD%d" % i) % size
        counts[h] = counts.get(h, 0) + 1
    return sorted(counts.values(), reverse=True)


def fig2_hash_clusters(out):
    sys.path.insert(0, HERE)
    from structs.hash_table import fnv1a, sum_of_chars
    n, size = 99999, 131072
    a_len, b_len = chain_counts(sum_of_chars, n, size), chain_counts(fnv1a, n, size)
    fig, ax = plt.subplots(figsize=(11.5, 5.4))
    ax.plot(range(1, len(b_len) + 1), b_len, color=TEAL, lw=2.6, label="FNV-1a: %s slots in use, longest chain %d" % (format(len(b_len), ","), b_len[0]))
    ax.plot(range(1, len(a_len) + 1), a_len, color=BRICK, lw=2.6, label="sum of the characters: %d slots in use, longest chain %s" % (len(a_len), format(a_len[0], ",")))
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Slots that hold at least one student, from the fullest to the emptiest (log scale)")
    ax.set_ylabel("Students in the slot (log scale)")
    ax.grid(True, which="major"); ax.legend(loc="upper right")
    ax.annotate("the fullest slot holds %s students" % format(a_len[0], ","), xy=(1.15, a_len[0]), xytext=(12, a_len[0] * 0.95), color=BRICK, fontsize=10, va="center")
    ax.annotate("the last slot in use\nholds one student", xy=(len(a_len), a_len[-1]), xytext=(260, 40), color=BRICK, fontsize=9.5,
                arrowprops={"arrowstyle": "-", "color": BRICK})
    ax.set_title("The same table with the original hash function kept 99,999 students in 135 slots out of 131,072", pad=14)
    save(fig, out, "fig2_hash_clusters.png")


def fig3_hash_scaling(out):
    data = load("native_hash.json")["data"]
    names = [("Hash table, original", BRICK, "-", "original table"), ("Hash table, same code, sum of characters", ORANGE, "--", "same code, sum of characters"),
             ("Hash table, FNV-1a", TEAL, "-", "same code, FNV-1a"), ("Python dict", SLATE, ":", "Python dict")]
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5))
    for key, color, ls, label in names:
        rows = [r for r in data if r["structure"] == key]
        a.plot([r["n"] for r in rows], [r["lookup_us"]["median"] for r in rows], color=color, ls=ls, lw=2.4, marker="o", label=label)
        b.plot([r["n"] for r in rows], [r["build_s"] for r in rows], color=color, ls=ls, lw=2.4, marker="o")
    for ax, yl in ((a, "Microseconds per lookup (log scale)"), (b, "Seconds to insert all students (log scale)")):
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("Number of students (log scale)"); ax.set_ylabel(yl); ax.grid(True, which="major")
    a.set_title("One lookup"); b.set_title("Building the table"); a.legend(loc="upper left")
    fig.suptitle("With the original hash the table got slower the more students it held", y=1.02)
    save(fig, out, "fig3_hash_scaling.png")


def fig4_structures(out):
    rows = [r for r in load("native_structures.json")["data"] if r["n"] == 99999]
    rows.sort(key=lambda r: r["lookup_us"]["median"])
    color = {"Hash table, original": BRICK, "Hash table, same code, sum of characters": ORANGE, "Hash table, FNV-1a": TEAL,
             "B-tree order 500, original": BRICK, "B-tree order 500, binary search in nodes": TEAL, "B-tree order 32": TEAL,
             "Sorted list and bisect": SLATE, "Python dict": SLATE, "SQLite primary key": SLATE}
    fig, ax = plt.subplots(figsize=(11.5, 5.8))
    for i, r in enumerate(rows):
        m = r["lookup_us"]["median"]
        ax.barh(i, m, color=color[r["structure"]], height=0.62, xerr=[[m - r["lookup_us"]["min"]], [r["lookup_us"]["max"] - m]], error_kw={"ecolor": INK, "lw": 1, "capsize": 3})
        ax.text(r["lookup_us"]["max"] * 1.08, i, "%.2f µs" % m if m < 10 else "%.0f µs" % m, va="center", fontsize=9.5)
    ax.set_yticks(range(len(rows))); ax.set_yticklabels([r["structure"] for r in rows]); ax.set_xscale("log"); ax.set_xlim(0.02, 260)
    ax.set_xlabel("Microseconds per lookup with 99,999 students (log scale)")
    ax.grid(True, axis="x", which="major")
    ax.legend(handles=[Line2D([], [], color=BRICK, lw=8, label="the course project's code"),
                       Line2D([], [], color=ORANGE, lw=8, label="rewritten table, original hash kept"),
                       Line2D([], [], color=TEAL, lw=8, label="same idea, one detail changed"),
                       Line2D([], [], color=SLATE, lw=8, label="references")], loc="lower right")
    ax.set_title("Both original structures answered about 40 times slower than the same idea written with one small change", pad=14)
    save(fig, out, "fig4_structures.png")


def fig5_orders(out):
    data = load("native_orders.json")["data"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.2))
    fixed = [r for r in data if r["impl"] == "fixed"]
    orig = [r for r in data if r["impl"] == "original" and "error" not in r]
    broke = [r for r in data if "error" in r]
    for ax, tr in ((a, lambda r: r["lookup_us"]["median"]), (b, lambda r: r["build_s"])):
        ax.plot([r["order"] for r in fixed], [tr(r) for r in fixed], color=TEAL, lw=2.4, marker="o", label="fixed tree, binary search in nodes")
        ax.plot([r["order"] for r in orig], [tr(r) for r in orig], color=BRICK, lw=2.4, marker="o", label="original code, linear search in nodes")
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("Order of the tree (log scale)"); ax.grid(True, which="major")
        ax.set_xticks([2, 4, 8, 16, 32, 64, 128, 256, 512, 1000])
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: "%g" % v)); ax.xaxis.set_minor_locator(NullLocator())
        ax.yaxis.set_minor_locator(NullLocator()); ax.yaxis.set_minor_formatter(NullFormatter())
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: "%g" % v))
    a.set_yticks([0.5, 1, 2, 5, 10, 20, 50, 100]); b.set_yticks([0.2, 0.5, 1, 2, 5])
    a.set_ylabel("Microseconds per lookup (log scale)"); b.set_ylabel("Seconds to insert 99,999 students (log scale)")
    lo = min(r["lookup_us"]["median"] for r in fixed)
    a.scatter([r["order"] for r in broke], [lo * 0.5 for _ in broke], marker="X", s=80, color=BRICK, zorder=5)
    a.text(0.27, 0.62, "crashed before reaching 99,999 students\n" + "\n".join("order %d after %s inserts" % (r["order"], format(r["inserted_before_error"], ",")) for r in broke),
           transform=a.transAxes, color=BRICK, fontsize=9, va="top", ha="left")
    a.set_ylim(lo * 0.3, 120)
    a.set_title("One lookup"); b.set_title("Building the tree"); a.legend(loc="upper left")
    fig.suptitle("The original tree got slower as its order grew, and the smaller orders crashed before 99,999 students", y=1.02)
    save(fig, out, "fig5_btree_order.png")


def fig6_failures(out):
    rows = load("native_failures.json")["data"]
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    by = {}
    for r in rows:
        by.setdefault(r["order"], []).append(r["inserted"])
    ax.scatter([o for o, v in by.items() for _ in v], [x for v in by.values() for x in v], color=BRICK, s=34, alpha=0.8, zorder=4, label="first error of one random run")
    ts = sorted(by)
    med = [sorted(by[o])[len(by[o]) // 2] for o in ts]
    ax.plot(ts, med, color=BRICK, lw=1.6)
    ref = [2.8 * t * t for t in (3, 700)]
    ax.plot([3, 700], ref, color=SLATE, ls="--", lw=1.6, label="about 2.8 times the order squared")
    ax.axhline(99999, color=TEAL, lw=2); ax.text(4.2, 99999 * 1.12, "the course dataset, 99,999 students", color=TEAL)
    ax.annotate("order 500, the one the app used:\nfirst error after %s and %s inserts" % tuple(format(x, ",") for x in sorted(by[500])), xy=(500, sorted(by[500])[0]), xytext=(34, 280000), color=BRICK, fontsize=9.5,
                arrowprops={"arrowstyle": "-", "color": BRICK})
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("Order of the tree (log scale)"); ax.set_ylabel("Random inserts before the first error (log scale)")
    ax.grid(True, which="major"); ax.legend(loc="lower right")
    ax.set_title("The B-tree bug stayed hidden because order 500 needs about 590,000 students to trigger it", pad=14)
    save(fig, out, "fig6_failure_threshold.png")


def fig7_wasm(out):
    nat = {(r["n"], r["structure"]): r for r in load("native_structures.json")["data"]}
    py = load("pyodide.json")
    rows = py["structures_20000"]
    fig, ax = plt.subplots(figsize=(11.5, 5.8))
    order = sorted(rows, key=lambda r: r["lookup_us"]["median"])
    h = 0.36
    for i, r in enumerate(order):
        a = nat[(20000, r["structure"])]["lookup_us"]["median"]
        b = r["lookup_us"]["median"]
        ax.barh(i + h / 2, a, height=h, color=SLATE)
        ax.barh(i - h / 2, b, height=h, color=TEAL)
        ax.text(max(a, b) * 1.1, i, "%.1fx" % (b / a), va="center", fontsize=10, color=INK)
    ax.set_yticks(range(len(order))); ax.set_yticklabels([r["structure"] for r in order]); ax.set_xscale("log"); ax.set_xlim(0.02, 200)
    ax.set_xlabel("Microseconds per lookup with 20,000 students (log scale)"); ax.grid(True, axis="x", which="major")
    ax.legend(handles=[Line2D([], [], color=SLATE, lw=8, label="CPython %s on the machine itself" % load("native_hash.json")["machine"]["python"]),
                       Line2D([], [], color=TEAL, lw=8, label="CPython %s compiled to WebAssembly (Pyodide), run by V8 %s" % (py["machine"]["python"], py["v8"].split("-")[0]))], loc="lower right")
    ax.set_title("The same code ran about twice as slow once Python was compiled to WebAssembly", pad=14)
    save(fig, out, "fig7_wasm.png")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "figures")
    os.makedirs(out, exist_ok=True)
    for fn in (fig1_flag_math, fig2_hash_clusters, fig3_hash_scaling, fig4_structures, fig5_orders, fig6_failures, fig7_wasm):
        fn(out)
