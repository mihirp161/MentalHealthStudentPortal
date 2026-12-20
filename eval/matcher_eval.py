"""Checks the keyword matcher against the hand labeled sentences in sentences.tsv.

    python eval/matcher_eval.py            prints the table and the mistakes, and writes eval/matcher_eval.json

For each topic it counts the sentences where the matcher found the topic and the label has it (true positives),
where it found the topic and the label does not (false positives) and where it missed a labeled topic (false
negatives). Precision is TP / (TP + FP) and recall is TP / (TP + FN). The sentences were written by the same person
who chose the keywords, so these numbers are better than what real student text would give. The way to a fair number
is the one in the README: two trained people code a sample of real notes on their own, their agreement is measured
with Cohen's kappa, and the matcher is then compared with the codes they agree on.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from portal import community  # noqa: E402

GROUPS = {"Sexual wellness": community.SEXUAL_WELLNESS_TOPICS,
          "Risk to self or others": ["crisis"] + community.RISK_TO_OTHERS}


def load(path=os.path.join(HERE, "sentences.tsv")):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            text, _, labels = line.partition("\t")
            rows.append((text, set() if labels.strip() == "-" else {t.strip() for t in labels.split(",")}))
    return rows


def ratio(a, b):
    return round(a / b, 3) if b else None


def evaluate(rows):
    counts = {t: {"tp": 0, "fp": 0, "fn": 0} for t in community.TOPICS}
    mistakes = []
    for text, want in rows:
        got = set(community.detect(text))
        for t in got & want:
            counts[t]["tp"] += 1
        for t in got - want:
            counts[t]["fp"] += 1
        for t in want - got:
            counts[t]["fn"] += 1
        if got != want:
            mistakes.append({"text": text, "label": sorted(want), "found": sorted(got)})

    def summary(topics):
        tp = sum(counts[t]["tp"] for t in topics)
        fp = sum(counts[t]["fp"] for t in topics)
        fn = sum(counts[t]["fn"] for t in topics)
        return {"tp": tp, "fp": fp, "fn": fn, "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn)}

    out = {"sentences": len(rows), "with_a_label": sum(1 for _, w in rows if w), "without": sum(1 for _, w in rows if not w),
           "exact": sum(1 for text, want in rows if set(community.detect(text)) == want),
           "all": summary(list(community.TOPICS)),
           "groups": {name: summary(topics) for name, topics in GROUPS.items()},
           "topics": {t: dict(c, precision=ratio(c["tp"], c["tp"] + c["fp"]), recall=ratio(c["tp"], c["tp"] + c["fn"]))
                      for t, c in counts.items() if any(c.values())},
           "mistakes": mistakes}
    return out


def main():
    res = evaluate(load())
    with open(os.path.join(HERE, "matcher_eval.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    a = res["all"]
    print("%d sentences, %d with a topic and %d without; %d coded exactly right" %
          (res["sentences"], res["with_a_label"], res["without"], res["exact"]))
    print("all topics: precision %.2f, recall %.2f (TP %d, FP %d, FN %d)" % (a["precision"], a["recall"], a["tp"], a["fp"], a["fn"]))
    for name, g in res["groups"].items():
        print("%s: precision %.2f, recall %.2f (TP %d, FP %d, FN %d)" % (name, g["precision"], g["recall"], g["tp"], g["fp"], g["fn"]))
    print("\nmistakes:")
    for m in res["mistakes"]:
        print("  %-62s label %-34s found %s" % (m["text"][:62], ",".join(m["label"]) or "-", ",".join(m["found"]) or "-"))


if __name__ == "__main__":
    main()
