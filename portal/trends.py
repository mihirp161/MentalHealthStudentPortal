"""Counts for the staff trends page.

Only check-ins that students shared are counted, because that is all the staff may see. There are no names, and a
count from 1 to 9 is shown as "fewer than 10", the usual small cell rule for health statistics, so nobody can be
picked out of a small group. When a table adds up to a total that is shown and exactly one cell is hidden, the next
smallest cell is hidden too, so the first one cannot be worked out by subtraction.
"""
import datetime
import json

from . import campus, codebook, community, scoring
from . import db as dbm

MIN_CELL = 10
DAYS = 56


def suppress(rows, total=None):
    """rows is a list of (label, count). Returns (label, count or None) with the small counts hidden."""
    hidden = {i for i, (_, n) in enumerate(rows) if 0 < n < MIN_CELL}
    if total is not None and len(hidden) == 1:
        shown = sorted((n, i) for i, (_, n) in enumerate(rows) if i not in hidden and n > 0)
        if shown:
            hidden.add(shown[0][1])
    return [(label, None if i in hidden else n) for i, (label, n) in enumerate(rows)]


def cell(n):
    return n if n == 0 or n >= MIN_CELL else None


def build(db, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    since = (now - datetime.timedelta(days=DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    rows, codes = dbm.shared_since(db, since)
    n = len(rows)
    out = {"n": n, "days": DAYS, "since": since, "min": MIN_CELL, "enough": n >= MIN_CELL}
    if not out["enough"]:
        return out

    def count(values, keys, labels):
        return suppress([(labels[k], sum(1 for v in values if v == k)) for k in keys], total=len(values))

    out["urgency"] = count([r["urgency"] for r in rows], scoring.URGENCY_ORDER,
                           {"immediate": "Immediate", "urgent": "Urgent", "elevated": "Elevated", "routine": "Routine"})
    out["need"] = count([r["need"] for r in rows], sorted(codebook.NEEDS), codebook.NEEDS)
    bands = {s: s.capitalize() for s in scoring.SEVERITY_ORDER}
    out["phq9"] = count([r["phq9_severity"] for r in rows], scoring.SEVERITY_ORDER, bands)
    out["gad7"] = count([r["gad7_severity"] for r in rows], [s for s in scoring.SEVERITY_ORDER if s != "moderately severe"], bands)

    results = {r["id"]: scoring.followup_results(json.loads(r["followups"] or "{}")) for r in rows}
    asked = [results[r["id"]] for r in rows if "cssrs" in results[r["id"]]["offered"]]
    levels = [f["cssrs"] or "not answered" for f in asked]
    out["cssrs_asked"] = cell(len(asked))
    out["cssrs"] = count(levels, scoring.CSSRS_LEVELS + ["not answered"],
                         {"high": "High", "moderate": "Moderate", "low": "Low", "none": "No yes answers",
                          "not answered": "Not answered"})
    out["taps2"] = []
    for key, label, _, _ in scoring.TAPS2:
        answered = [f["taps2"][key]["score"] for f in results.values() if key in f["taps2"]]
        if key == "other":
            out["taps2"].append((label, cell(len(answered)), cell(sum(1 for s in answered if s >= 1)), "", ""))
        else:
            out["taps2"].append((label, cell(len(answered)), "", cell(sum(1 for s in answered if s == 1)),
                                 cell(sum(1 for s in answered if s >= 2))))
    out["tests"] = []
    for key, t in scoring.TESTS.items():
        taken = [f["tests"][key] for f in results.values() if key in f["tests"]]
        mean = (sum(x["total"] for x in taken) / len(taken)) if len(taken) >= MIN_CELL else None
        out["tests"].append((t["label"], t["validated"], cell(len(taken)), cell(sum(1 for x in taken if x["positive"])), mean))

    concerns = {}
    for r in rows:
        view = {"self_harm_risk": bool(r["self_harm_risk"]), "phq9_total": r["phq9_total"], "gad7_total": r["gad7_total"],
                "context": list(json.loads(r["context"])), "habits": json.loads(r["habits"] or "{}"),
                "codes": codes.get(r["id"], [])}
        for c in codebook.clicc_for(community.topics_for_checkin(view), view["context"]):
            concerns[c] = concerns.get(c, 0) + 1
    out["clicc"] = suppress([(c, concerns.get(c, 0)) for c in codebook.CLICC])

    found, refuted, confirmed = {}, {}, {}
    for cs in codes.values():
        for t in {c["topic"] for c in cs}:
            found[t] = found.get(t, 0) + 1
        for t in {c["topic"] for c in cs if c["confirmed"] is False}:
            refuted[t] = refuted.get(t, 0) + 1
        for t in {c["topic"] for c in cs if c["confirmed"] is True}:
            confirmed[t] = confirmed.get(t, 0) + 1
    out["written"] = [(community.TOPIC_LABELS[t], cell(found[t]), cell(confirmed.get(t, 0)), cell(refuted.get(t, 0)))
                      for t in community.TOPICS if t in found]
    all_codes = [c for cs in codes.values() for c in cs]
    out["written_total"] = cell(len(all_codes))
    out["written_refuted"] = cell(sum(1 for c in all_codes if c["confirmed"] is False))
    out["written_confirmed"] = cell(sum(1 for c in all_codes if c["confirmed"] is True))
    out["with_text"] = cell(sum(1 for r in rows if r["id"] in codes))
    out["prefs"] = suppress([
        ("Asked for a counselor of a certain gender", db.execute(
            "SELECT COUNT(DISTINCT s.id) FROM students s JOIN checkins c ON c.student_id = s.id WHERE c.shared = 1"
            " AND c.created_at >= ? AND s.pref_gender != ''", (since,)).fetchone()[0]),
        ("Asked for a language other than English", db.execute(
            "SELECT COUNT(DISTINCT s.id) FROM students s JOIN checkins c ON c.student_id = s.id WHERE c.shared = 1"
            " AND c.created_at >= ? AND s.pref_language NOT IN ('', 'en')", (since,)).fetchone()[0])])
    out["languages"] = suppress([(campus.LANGUAGE_LABELS[code], db.execute(
        "SELECT COUNT(DISTINCT s.id) FROM students s JOIN checkins c ON c.student_id = s.id WHERE c.shared = 1"
        " AND c.created_at >= ? AND s.pref_language = ?", (since, code)).fetchone()[0])
        for code, _ in campus.LANGUAGES if code not in ("", "en")])
    return out
