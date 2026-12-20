"""Everything that changes from one campus to the next. The demo campus and its contacts are invented.

The phone numbers use the 555-0100 to 555-0199 range, which is reserved for fiction, and the email address uses
example.edu like the student accounts, so nobody real is called or written to because of the demo.
"""
import datetime

NAME = "State University"

COUNSELING = {
    "name": "State University Counseling Center",
    "phone": "(217) 555-0142",
    "email": "counseling@example.edu",
    "hours": "Monday to Friday, 8 am to 5 pm",
}

# How soon a counselor promises to reach out after a student shares a check-in, in business days.
# 0 means the same day. The keys are the urgency levels from scoring.URGENCY_ORDER.
REACH_OUT_DAYS = {"immediate": 0, "urgent": 1, "elevated": 3, "routine": 5}

# A student gets a reminder when the newest check-in is this many days old.
REMINDER_DAYS = 14

# What a student can ask for in a counselor. Clients whose preferences were accommodated dropped out of therapy
# less often and did a little better (Swift, Callahan, Cooper and Parkin, 2018, a meta-analysis of 53 studies), so
# the portal asks, shows the request next to the case, and leaves the assignment to people. The languages are the
# ones this demo center lists; a real center would list its own.
GENDERS = [("", "No preference"), ("woman", "A woman"), ("man", "A man"), ("nonbinary", "A non-binary counselor")]
GENDER_LABELS = dict(GENDERS)
GENDER_WORDS = {"woman": "is a woman", "man": "is a man", "nonbinary": "is non-binary"}
LANGUAGES = [("", "No preference"), ("en", "English"), ("es", "Spanish"), ("zh", "Mandarin"), ("hi", "Hindi"),
             ("ar", "Arabic"), ("ht", "Haitian Creole"), ("vi", "Vietnamese"), ("ko", "Korean"),
             ("other", "Another language")]
LANGUAGE_LABELS = dict(LANGUAGES)
LANGUAGE_OTHER_MAX = 40


def language_name(code, other=""):
    if code == "other":
        return other or "another language"
    return LANGUAGE_LABELS.get(code, "")


def preference_text(s):
    """The student's request in plain words, or an empty string when there is none."""
    gender, lang = s["pref_gender"] or "", s["pref_language"] or ""
    parts = []
    if gender in GENDER_WORDS:
        parts.append(GENDER_WORDS[gender])
    if lang in LANGUAGE_LABELS and lang:
        parts.append("speaks " + language_name(lang, s["pref_language_other"] or ""))
    if not parts:
        return ""
    text = "a counselor who " + " and ".join(parts)
    if lang and s["interpreter_ok"]:
        text += " (an interpreter is fine)"
    return text


def matches(s, staff):
    """Counselors who fit the request: both parts, only the gender, only the language. Nobody is assigned by this,
    it only helps the person who picks up the case."""
    gender, lang = s["pref_gender"] or "", s["pref_language"] or ""
    out = {"asked": bool(gender or lang), "both": [], "gender": [], "language": []}
    if not out["asked"]:
        return out
    for st in staff:
        g_ok = not gender or st["gender"] == gender
        l_ok = not lang or lang in (st["languages"] or "").split(",")
        if g_ok and l_ok:
            out["both"].append(st)
        elif g_ok and gender:
            out["gender"].append(st)
        elif l_ok and lang:
            out["language"].append(st)
    return out


def reach_out_text(urgency):
    days = REACH_OUT_DAYS.get(urgency, REACH_OUT_DAYS["routine"])
    if days == 0:
        return "today"
    return "within %d business day%s" % (days, "" if days == 1 else "s")


def due_date(stamp, urgency):
    """The last day of the promise, counted in business days (Monday to Friday) from the day of sharing."""
    day = datetime.datetime.strptime(stamp[:10], "%Y-%m-%d").date()
    left = REACH_OUT_DAYS.get(urgency, REACH_OUT_DAYS["routine"])
    while left > 0:
        day += datetime.timedelta(days=1)
        if day.weekday() < 5:
            left -= 1
    return day
