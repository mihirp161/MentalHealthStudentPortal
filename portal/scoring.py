"""Scoring for the questionnaires used by the check-in and for the follow-up questions after it.

PHQ-9 (depression) and GAD-7 (anxiety) were developed by Robert Spitzer, Janet Williams, Kurt Kroenke and
colleagues, and can be used and reproduced without asking for permission. They are screening tools. A score
is a reason to have a conversation with a person and it is not a diagnosis.

TAPS-1 is the first part of the Tobacco, Alcohol, Prescription medication, and other Substance use (TAPS) Tool
from the NIDA Clinical Trials Network, which is in the public domain. Any answer other than "never" is a
positive screen for that substance, and TAPS-2, the second part, is the next step: two to four yes or no
questions about the past three months for each substance. The original asks men about 5 or more drinks in a day
and women about 4 or more in separate questions, and here the two are merged into one question. TAPS-2 asks about
cigarettes only, so a student who only vapes scores 0 on its tobacco part.

The follow-up questions after a positive answer to the last PHQ-9 question are the screener of the Columbia
Suicide Severity Rating Scale (C-SSRS), recent version, which Columbia lets anyone use for free in their own setting.
Its triage is the usual one: a yes to question 4 or 5, or to question 6 within the past three months, is high risk;
a yes to question 3, or to question 6 longer ago, is moderate; a yes to only 1 or 2 is low.

For a habit the student ticked, the portal asks the four questions of the ICD-11 based tests by Halley Pontes and
colleagues: the Gaming Disorder Test (2021), the Gambling Disorder Test (2025) and the Social Media Disorder Test
(Wartberg and colleagues, 2023, published under CC BY 4.0, whose wording is used here). For AI chatbots, dating apps,
trading, loot boxes and shopping the same four questions are adapted, and those versions have not been validated.
Each answer runs from 1 (never) to 5 (very often) for the past twelve months. Research counts an answer of 4 or 5
as meeting that criterion, and all four as a positive result. There is no clinical cutoff.

The AI statement and the list of things a student feels addicted to are self-report questions written for this
portal. Nobody has validated them, so they decide which follow-up questions are asked, and they count on their own
only when the student skips those questions.

Urgency, from the top:
- immediate: any answer other than "not at all" to the last PHQ-9 question (the one rule kept from the course
  project), or text about suicide or about hurting someone that the student did not mark as "not what I meant".
- urgent: a severe score on either questionnaire, or text about a possible HIV exposure, a sexual assault or
  violence in a relationship.
- elevated: a moderate score or worse; a positive four question test; a TAPS-2 score of 2 or more for alcohol or
  a drug; or three points, where a point is a life event box, or a habit answer whose follow-up was skipped.
- routine: everything else.
Within "immediate" the queue puts a high C-SSRS result or a confirmed risk to others first.
"""

ANSWERS = [(0, "Not at all"), (1, "Several days"), (2, "More than half the days"), (3, "Nearly every day")]

PHQ9_ITEMS = [
    "Little interest or pleasure in doing things",
    "Feeling down, depressed, or hopeless",
    "Trouble falling or staying asleep, or sleeping too much",
    "Feeling tired or having little energy",
    "Poor appetite or overeating",
    "Feeling bad about yourself, or that you are a failure, or have let yourself or your family down",
    "Trouble concentrating on things, such as schoolwork or reading",
    "Moving or speaking so slowly that other people could have noticed, or being so fidgety or restless that you have been moving around a lot more than usual",
    "Thoughts that you would be better off dead, or of hurting yourself in some way",
]

GAD7_ITEMS = [
    "Feeling nervous, anxious, or on edge",
    "Not being able to stop or control worrying",
    "Worrying too much about different things",
    "Trouble relaxing",
    "Being so restless that it is hard to sit still",
    "Becoming easily annoyed or irritable",
    "Feeling afraid as if something awful might happen",
]

CONTEXT = [
    ("missed_classes", "I have missed several classes recently"),
    ("substance_change", "My drinking, smoking or other substance use has changed"),
    ("recent_loss", "I recently lost a close relative or friend"),
    ("relationship_stress", "I am going through relationship or family trouble"),
    ("conduct_stress", "I am under stress because of an academic integrity or conduct issue"),
    ("job_change", "I recently left or lost a job"),
    ("prior_diagnosis", "I was diagnosed with a mental health condition before"),
    ("in_treatment", "I currently take medication or see someone for it"),
]
CONTEXT_LABELS = dict(CONTEXT)
NOTE_MAX = 500

# ---- AI, habits and substances ------------------------------------------------------------------------------
AI_ITEM = "I feel I am addicted to AI tools or chatbots (LLMs), and I have been spending a lot of time with them."
AGREE = [(0, "Strongly disagree"), (1, "Disagree"), (2, "Neither agree nor disagree"), (3, "Agree"), (4, "Strongly agree")]
AGREE_LABELS = dict(AGREE)

DECLINED = -1
FREQUENCY = [(0, "Never"), (1, "Less than monthly"), (2, "Monthly"), (3, "Weekly"), (4, "Daily or almost daily"),
             (DECLINED, "Prefer not to say")]
FREQUENCY_LABELS = dict(FREQUENCY)

TAPS1_ITEMS = [
    ("tobacco", "Tobacco",
     "In the past 12 months, how often have you used any tobacco product (for example, cigarettes, e-cigarettes, cigars, pipes, or smokeless tobacco)?",
     "E-cigarettes include vapes."),
    ("alcohol", "Alcohol",
     "In the past 12 months, how often have you had 5 or more drinks containing alcohol in one day (4 or more if you are a woman)?",
     "One standard drink is about 1 small glass of wine (5 oz), 1 beer (12 oz), or 1 single shot of liquor."),
    ("drugs", "Drugs",
     "In the past 12 months, how often have you used any drugs including marijuana, cocaine or crack, heroin, methamphetamine (crystal meth), hallucinogens, ecstasy/MDMA?",
     ""),
    ("prescription", "Prescription medicines",
     "In the past 12 months, how often have you used any prescription medications just for the feeling, more than prescribed or that were not prescribed for you?",
     "For example opiate pain relievers (OxyContin, Vicodin, Percocet, methadone), medications for anxiety or sleeping (Xanax, Ativan, Klonopin) or medications for ADHD (Adderall, Ritalin)."),
]
TAPS1_KEYS = [k for k, _, _, _ in TAPS1_ITEMS]
TAPS1_LABELS = {k: label for k, label, _, _ in TAPS1_ITEMS}

# The keys are stored with every check-in, so a key is never renamed or reused. The groups only shape the form.
ADDICTION_GROUPS = [
    ("Substances", [
        ("alcohol", "Alcohol"),
        ("nicotine", "Nicotine or vaping"),
        ("cannabis", "Cannabis"),
        ("drugs", "Other drugs"),
        ("prescription", "Prescription medicines"),
    ]),
    ("Betting, trading and spending", [
        ("gambling", "Gambling or sports betting"),
        ("prediction_markets", "Prediction markets (Kalshi, Polymarket)"),
        ("fantasy_sports", "Fantasy sports apps"),
        ("sweepstakes", "Sweepstakes or social casinos"),
        ("trading", "Day trading, crypto or options"),
        ("shopping", "Shopping or spending"),
    ]),
    ("Games and apps", [
        ("gaming", "Video games"),
        ("loot_boxes", "Loot boxes, gacha or skin betting"),
        ("social_media", "Social media or my phone"),
        ("dating_apps", "Online dating apps"),
    ]),
]
ADDICTIONS = [item for _, items in ADDICTION_GROUPS for item in items]
ADDICTION_LABELS = dict(ADDICTIONS)
OTHER_MAX = 120

SEVERITY_ORDER = ["minimal", "mild", "moderate", "moderately severe", "severe"]
URGENCY_ORDER = ["immediate", "urgent", "elevated", "routine"]

CRISIS = {
    "headline": "If you are thinking about hurting yourself, you do not have to deal with it alone right now.",
    "lines": [
        ("988 Suicide and Crisis Lifeline (United States)", "Call or text 988, any time of the day or night."),
        ("Crisis Text Line", "Text HOME to 741741."),
        ("Emergency", "Call 911 or go to the nearest emergency room."),
    ],
}

# ---- follow-up questions ------------------------------------------------------------------------------------
YES_NO = [(1, "Yes"), (0, "No")]

CSSRS_ITEMS = [
    ("q1", "Have you wished you were dead or wished you could go to sleep and not wake up?"),
    ("q2", "Have you actually had any thoughts of killing yourself?"),
    ("q3", "Have you been thinking about how you might do this?"),
    ("q4", "Have you had these thoughts and had some intention of acting on them?"),
    ("q5", "Have you started to work out or worked out the details of how to kill yourself? Did you intend to carry out this plan?"),
    ("q6", "Have you ever done anything, started to do anything, or prepared to do anything to end your life?"),
    ("q6_recent", "Was this within the past three months?"),
]
CSSRS_KEYS = [k for k, _ in CSSRS_ITEMS]
CSSRS_LEVELS = ["high", "moderate", "low", "none"]

# key, label, the first question, the questions asked after a yes. Every question is about the past 3 months.
TAPS2 = [
    ("tobacco", "Tobacco", "Did you smoke a cigarette containing tobacco?", [
        "Did you usually smoke more than 10 cigarettes each day?",
        "Did you usually smoke within 30 minutes after waking?"]),
    ("alcohol", "Alcohol", "Did you have a drink containing alcohol?", [
        "Did you have 5 or more drinks containing alcohol in a day (4 or more if you are a woman)?",
        "Have you tried and failed to control, cut down or stop drinking?",
        "Has anyone expressed concern about your drinking?"]),
    ("marijuana", "Marijuana", "Did you use marijuana (hash, weed)?", [
        "Have you had a strong desire or urge to use marijuana at least once a week or more often?",
        "Has anyone expressed concern about your use of marijuana?"]),
    ("stimulants", "Cocaine, crack or methamphetamine", "Did you use cocaine, crack, or methamphetamine (crystal meth)?", [
        "Did you use cocaine, crack, or methamphetamine (crystal meth) at least once a week or more often?",
        "Has anyone expressed concern about your use of cocaine, crack, or methamphetamine (crystal meth)?"]),
    ("heroin", "Heroin", "Did you use heroin?", [
        "Have you tried and failed to control, cut down or stop using heroin?",
        "Has anyone expressed concern about your use of heroin?"]),
    ("opioids", "Prescription opioids", "Did you use a prescription opiate pain reliever (for example, Percocet or Vicodin) not as prescribed or that was not prescribed for you?", [
        "Have you tried and failed to control, cut down or stop using an opiate pain reliever?",
        "Has anyone expressed concern about your use of an opiate pain reliever?"]),
    ("sedatives", "Medication for anxiety or sleep", "Did you use a medication for anxiety or sleep (for example, Xanax, Ativan, or Klonopin) not as prescribed or that was not prescribed for you?", [
        "Have you had a strong desire or urge to use medications for anxiety or sleep at least once a week or more often?",
        "Has anyone expressed concern about your use of medication for anxiety or sleep?"]),
    ("adhd", "Medication for ADHD", "Did you use a medication for ADHD (for example, Adderall or Ritalin) not as prescribed or that was not prescribed for you?", [
        "Did you use a medication for ADHD (for example, Adderall or Ritalin) at least once a week or more often?",
        "Has anyone expressed concern about your use of medication for ADHD (for example, Adderall or Ritalin)?"]),
    ("other", "Other drugs", "Did you use any other illegal or recreational drug (for example, ecstasy/molly, GHB, poppers, LSD, mushrooms, special K, bath salts, synthetic marijuana ('spice'), whip-its, etc.)?", []),
]
TAPS2_KEYS = [k for k, _, _, _ in TAPS2]
TAPS2_LABELS = {k: label for k, label, _, _ in TAPS2}
TAPS2_SIZE = {k: 1 + len(more) for k, _, _, more in TAPS2}
TAPS2_OTHER_WHAT = "What were the other drug(s) you used?"
TAPS2_LEVELS = {0: "no use in the past 3 months", 1: "problem use", 2: "higher risk"}
# which parts of TAPS-2 follow a positive TAPS-1 answer, a ticked substance, or a substance found in what was written
TAPS2_FOR_TAPS1 = {"tobacco": ["tobacco"], "alcohol": ["alcohol"], "drugs": ["marijuana", "stimulants", "heroin", "other"],
                   "prescription": ["opioids", "sedatives", "adhd"]}
TAPS2_FOR_TICK = {"alcohol": ["alcohol"], "nicotine": ["tobacco"], "cannabis": ["marijuana"],
                  "drugs": ["stimulants", "heroin", "other"], "prescription": ["opioids", "sedatives", "adhd"]}
TAPS2_FOR_TOPIC = {"alcohol": ["alcohol"], "nicotine": ["tobacco"], "cannabis": ["marijuana"],
                   "drugs": ["stimulants", "heroin", "opioids", "sedatives", "adhd", "other"]}

TEST_SCALE = [(1, "Never"), (2, "Rarely"), (3, "Sometimes"), (4, "Often"), (5, "Very often")]
TEST_INSTRUCTION = "Please indicate how often the following issues occurred on average over the past twelve months until today."
TEST_ITEMS = [
    "I have had difficulties controlling my {a} activity.",
    "I have given increasing priority to {b} over other life interests and daily activities.",
    "I have continued {b} despite the occurrence of negative consequences.",
    "I have experienced significant problems in life (e.g., personal, family, social, education, occupational) due to the severity of my {a} behavior.",
]
# a: the word before "activity" and "behavior"; b: the words after "priority to" and "continued"
TESTS = {
    "gambling": {"label": "Gambling and betting", "a": "gambling", "b": "gambling", "validated": True,
                 "name": "Gambling Disorder Test", "cite": "Pontes, Selak, Žmavc and Griffiths, 2025",
                 "scope": "Gambling here includes sports betting, casino games, poker, the lottery and scratch-offs, "
                          "prediction markets, fantasy sports apps with money prizes, and sweepstakes casinos. The "
                          "test was validated for gambling in general, and counting the last three as gambling is "
                          "this portal's choice."},
    "gaming": {"label": "Video games", "a": "gaming", "b": "gaming", "validated": True,
               "name": "Gaming Disorder Test", "cite": "Pontes and colleagues, 2021", "scope": ""},
    "social_media": {"label": "Social media", "a": "social media", "b": "social media use", "validated": True,
                     "name": "Social Media Disorder Test", "cite": "Wartberg and colleagues, 2023", "scope": ""},
    "loot_boxes": {"label": "Loot boxes, gacha or skin betting", "a": "loot box and gacha",
                   "b": "buying loot boxes or gacha pulls", "validated": False, "name": "Adapted test",
                   "cite": "the same four questions", "scope": ""},
    "trading": {"label": "Day trading, crypto or options", "a": "trading", "b": "trading", "validated": False,
                "name": "Adapted test", "cite": "the same four questions",
                "scope": "Trading here means day trading, options, crypto or other fast trading, not saving for the "
                         "long term."},
    "shopping": {"label": "Shopping or spending", "a": "shopping", "b": "shopping and spending", "validated": False,
                 "name": "Adapted test", "cite": "the same four questions", "scope": ""},
    "dating_apps": {"label": "Online dating apps", "a": "dating app", "b": "using dating apps", "validated": False,
                    "name": "Adapted test", "cite": "the same four questions", "scope": ""},
    "ai": {"label": "AI chatbots", "a": "AI chatbot", "b": "using AI chatbots", "validated": False,
           "name": "Adapted test", "cite": "the same four questions", "scope": ""},
}
TEST_FOR_TOPIC = {"gambling": "gambling", "prediction_markets": "gambling", "fantasy_sports": "gambling",
                  "sweepstakes": "gambling", "trading": "trading", "shopping": "shopping", "gaming": "gaming",
                  "loot_boxes": "loot_boxes", "social_media": "social_media", "dating_apps": "dating_apps", "ai": "ai"}
# the ticked boxes use the same names as the topics they point to, except two substances
TICK_TOPIC = {k: k for k, _ in ADDICTIONS}
TICK_TOPIC.update(prescription="drugs")


def test_items(key):
    t = TESTS[key]
    return [text.format(a=t["a"], b=t["b"]) for text in TEST_ITEMS]


def _check(answers, size, name):
    if len(answers) != size:
        raise ValueError(f"{name} needs {size} answers")
    for a in answers:
        if not isinstance(a, int) or a < 0 or a > 3:
            raise ValueError(f"{name} answers must be whole numbers from 0 to 3")


def phq9_severity(total):
    return "minimal" if total <= 4 else "mild" if total <= 9 else "moderate" if total <= 14 else "moderately severe" if total <= 19 else "severe"


def gad7_severity(total):
    return "minimal" if total <= 4 else "mild" if total <= 9 else "moderate" if total <= 14 else "severe"


def clean_habits(habits):
    """Checks the answers to the AI, habit and substance questions and returns them in one shape.

    An empty or missing value means the student was not asked, which is the case for check-ins from before these
    questions existed. "Prefer not to say" is kept as DECLINED and counts as no answer.
    """
    habits = habits or {}
    ai = habits.get("ai")
    if ai is not None and (not isinstance(ai, int) or ai not in AGREE_LABELS):
        raise ValueError("the AI answer must be a whole number from 0 to 4")
    taps = {}
    for key, value in (habits.get("taps") or {}).items():
        if key not in TAPS1_LABELS:
            continue
        if not isinstance(value, int) or value not in FREQUENCY_LABELS:
            raise ValueError("TAPS-1 answers must be whole numbers from -1 to 4")
        taps[key] = value
    addictions = [k for k, _ in ADDICTIONS if k in set(habits.get("addictions") or [])]
    other = " ".join(str(habits.get("other") or "").split())[:OTHER_MAX]
    return {"ai": ai, "taps": taps, "addictions": addictions, "other": other}


def habit_flags(habits):
    """What can count toward 'elevated': every positive TAPS-1 answer, every thing the student feels addicted to
    (the free text counts as one), and agreeing with the AI statement."""
    h = clean_habits(habits)
    taps_positive = [k for k in TAPS1_KEYS if h["taps"].get(k, 0) >= 1]
    flags = ["taps:" + k for k in taps_positive] + ["addiction:" + k for k in h["addictions"]]
    if h["other"]:
        flags.append("addiction:other")
    if h["ai"] is not None and h["ai"] >= 3:
        flags.append("ai")
    return flags


# ---- which follow-up questions to ask ---------------------------------------------------------------------
def offered_sections(phq9, habits, codes=()):
    """The follow-up sections for a check-in, in the order they are shown: "cssrs", "taps2:<part>", "test:<key>".

    codes are the codes found in what the student wrote (see codebook.py); a substance or a habit found there
    opens its questions the same way a ticked box does.
    """
    h = clean_habits(habits)
    written = [c["topic"] for c in codes if c.get("confirmed") is not False]
    parts, tests = set(), set()
    for key in TAPS1_KEYS:
        if h["taps"].get(key, 0) >= 1:
            parts.update(TAPS2_FOR_TAPS1[key])
    for tick in h["addictions"]:
        parts.update(TAPS2_FOR_TICK.get(tick, []))
        if TICK_TOPIC[tick] in TEST_FOR_TOPIC:
            tests.add(TEST_FOR_TOPIC[TICK_TOPIC[tick]])
    for topic in written:
        parts.update(TAPS2_FOR_TOPIC.get(topic, []))
        if topic in TEST_FOR_TOPIC:
            tests.add(TEST_FOR_TOPIC[topic])
    if h["ai"] is not None and h["ai"] >= 3:
        tests.add("ai")
    out = ["cssrs"] if (phq9[8] >= 1 or "crisis" in written) else []
    out += ["taps2:" + k for k in TAPS2_KEYS if k in parts]
    out += ["test:" + k for k in TESTS if k in tests]
    return out


def clean_followups(f):
    """Checks stored or submitted follow-up answers and returns them in one shape. Unknown keys are dropped and a
    four question test only counts when all four answers are there."""
    f = f or {}
    offered = [s for s in (f.get("offered") or []) if s == "cssrs" or (s.startswith("taps2:") and s[6:] in TAPS2_SIZE)
               or (s.startswith("test:") and s[5:] in TESTS)]
    cssrs = {}
    for k, v in (f.get("cssrs") or {}).items():
        if k in CSSRS_KEYS and v in (0, 1):
            cssrs[k] = v
    taps2 = {}
    for k, v in (f.get("taps2") or {}).items():
        if k in TAPS2_SIZE and isinstance(v, list) and v and v[0] in (0, 1):
            v = [x if x in (0, 1) else None for x in v[:TAPS2_SIZE[k]]]
            taps2[k] = v if v[0] == 1 else [0]
    tests = {}
    for k, v in (f.get("tests") or {}).items():
        if k in TESTS and isinstance(v, list) and len(v) == 4 and all(isinstance(x, int) and 1 <= x <= 5 for x in v):
            tests[k] = v
    other_drug = " ".join(str(f.get("other_drug") or "").split())[:OTHER_MAX] if taps2.get("other") == [1] else ""
    return {"offered": offered, "done": bool(f.get("done")), "cssrs": cssrs, "taps2": taps2, "tests": tests,
            "other_drug": other_drug}


def cssrs_level(answers):
    """Columbia screener triage. Questions 3 to 5 count only after a yes to question 2, and the question about the
    past three months only after a yes to question 6. None when nothing was answered."""
    if not answers:
        return None
    yes = {k for k, v in answers.items() if v == 1}
    thoughts = "q2" in yes
    behavior = "q6" in yes
    if thoughts and ({"q4", "q5"} & yes) or (behavior and "q6_recent" in yes):
        return "high"
    if (thoughts and "q3" in yes) or behavior:
        return "moderate"
    if {"q1", "q2"} & yes:
        return "low"
    return "none"


def taps2_score(answers):
    """The number of yes answers, where the questions after the first count only after a yes to the first."""
    if not answers:
        return None
    return sum(1 for x in (answers if answers[0] == 1 else answers[:1]) if x == 1)


def test_result(answers):
    met = sum(1 for x in answers if x >= 4)
    return {"total": sum(answers), "met": met, "positive": met == 4}


def followup_results(f):
    f = clean_followups(f)
    out = {"offered": f["offered"], "done": f["done"], "cssrs": cssrs_level(f["cssrs"]), "taps2": {}, "tests": {},
           "other_drug": f["other_drug"]}
    for k, v in f["taps2"].items():
        s = taps2_score(v)
        level = TAPS2_LEVELS[min(s, 2)]
        if k == "other":
            level = "used" if s else "no use"
        elif k == "tobacco" and not s:
            level = "no cigarettes in the past 3 months"
        out["taps2"][k] = {"score": s, "level": level}
    for k, v in f["tests"].items():
        out["tests"][k] = test_result(v)
    return out


def _covered(habits, flags, f, codes):
    """The habit flags whose follow-up questions were answered. From then on the answers decide, not the flag.
    Tobacco counts as answered only when TAPS-2 found cigarettes, because TAPS-2 does not ask about vapes."""
    answered = set(f["taps2"])
    smokes = f["taps2"].get("tobacco", {}).get("score")
    tests = set(f["tests"])

    def parts_done(parts):
        return all(p in answered for p in parts) and ("tobacco" not in parts or bool(smokes))

    def topic_done(topic):
        if topic in TAPS2_FOR_TOPIC:
            return parts_done(TAPS2_FOR_TOPIC[topic])
        return TEST_FOR_TOPIC.get(topic) in tests

    out = set()
    for flag in flags:
        kind, _, key = flag.partition(":")
        if kind == "taps" and parts_done(TAPS2_FOR_TAPS1[key]):
            out.add(flag)
        elif flag == "ai" and "ai" in tests:
            out.add(flag)
        elif kind == "addiction" and key == "other":
            from_other = [c["topic"] for c in codes if c.get("field") == "other" and c.get("confirmed") is not False]
            if from_other and all(topic_done(t) for t in from_other):
                out.add(flag)
        elif kind == "addiction":
            done = parts_done(TAPS2_FOR_TICK[key]) if key in TAPS2_FOR_TICK else topic_done(TICK_TOPIC[key])
            if done:
                out.add(flag)
    return out


def score(phq9, gad7, context=None, habits=None, followups=None, codes=None):
    """Returns the totals, severity bands, whether item 9 was answered, the follow-up results and the urgency,
    priority and resource need used by the staff queue. codes are the coded free text (see codebook.py)."""
    _check(phq9, 9, "PHQ-9")
    _check(gad7, 7, "GAD-7")
    context = {k: True for k, v in (context or {}).items() if v and k in CONTEXT_LABELS}
    habits = clean_habits(habits)
    flags = habit_flags(habits)
    codes = list(codes or [])
    live = [c for c in codes if c.get("confirmed") is not False]
    f = followup_results(followups)
    covered = _covered(habits, flags, f, codes)
    p, g = sum(phq9), sum(gad7)
    risk = phq9[8] >= 1
    worst = max(SEVERITY_ORDER.index(phq9_severity(p)), SEVERITY_ORDER.index(gad7_severity(g)))
    points = len(context) + len([x for x in flags if x not in covered])
    tiers = {c["tier"] for c in live}
    measured = (any(t["positive"] for t in f["tests"].values())
                or any(s["score"] >= 2 for k, s in f["taps2"].items() if k not in ("tobacco", "other")))
    if risk or "immediate" in tiers:
        urgency = "immediate"
    elif worst >= 4 or "urgent" in tiers:
        urgency = "urgent"
    elif worst >= 2 or measured or points >= 3:
        urgency = "elevated"
    else:
        urgency = "routine"
    priority = 1
    if urgency == "immediate":
        ranks = []
        if risk or any(c["topic"] == "crisis" for c in live):
            ranks.append({"high": 0, None: 1, "moderate": 2, "low": 3, "none": 3}[f["cssrs"]])
        ranks += [0 if c.get("confirmed") else 1 for c in live if c["tier"] == "immediate" and c["topic"] != "crisis"]
        priority = min(ranks) if ranks else 1
    base = {"immediate": 4, "urgent": 3, "elevated": 3}.get(urgency, 2 if worst >= 1 else 1)
    need = max([base] + [c["need"] for c in live])
    return {
        "phq9_total": p, "phq9_severity": phq9_severity(p),
        "gad7_total": g, "gad7_severity": gad7_severity(g),
        "self_harm_risk": risk, "urgency": urgency, "context": context,
        "habits": habits, "habit_flags": flags, "covered": sorted(covered), "points": points,
        "followups": f, "priority": priority, "need": need,
    }


def describe_habits(habits):
    """Short, plain lines for the pages: what the student answered to the new questions."""
    h = clean_habits(habits)
    out = {"asked": bool(h["taps"]) or h["ai"] is not None, "ai": None, "ai_agrees": False, "taps": [],
           "taps_positive": [], "addictions": []}
    if h["ai"] is not None:
        out["ai"] = AGREE_LABELS[h["ai"]]
        out["ai_agrees"] = h["ai"] >= 3
    for key in TAPS1_KEYS:
        if key in h["taps"]:
            value = h["taps"][key]
            out["taps"].append((TAPS1_LABELS[key], FREQUENCY_LABELS[value], value >= 1))
            if value >= 1:
                out["taps_positive"].append(TAPS1_LABELS[key])
    out["addictions"] = [ADDICTION_LABELS[k] for k in h["addictions"]]
    if h["other"]:
        out["addictions"].append(h["other"])
    return out


def describe_followups(followups):
    """The follow-up answers in the shape the pages show them, one dict per section that has answers."""
    raw = clean_followups(followups)
    res = followup_results(raw)
    out = {"offered": res["offered"], "done": res["done"], "pending": bool(res["offered"]) and not res["done"],
           "cssrs": None, "taps2": [], "tests": []}
    if "cssrs" in res["offered"]:
        yes_no = dict(YES_NO)
        out["cssrs"] = {"level": res["cssrs"],
                        "answers": [(text, yes_no.get(raw["cssrs"].get(k), "Not answered")) for k, text in CSSRS_ITEMS]}
    for key, label, first, more in TAPS2:
        if key in res["taps2"]:
            ans = raw["taps2"][key]
            shown = [first] + (more if ans[0] == 1 else [])
            rows = []
            for i, q in enumerate(shown):
                a = ans[i] if i < len(ans) else None
                rows.append((q, "Yes" if a == 1 else "No" if a == 0 else "Not answered"))
            out["taps2"].append({"key": key, "label": label, "score": res["taps2"][key]["score"],
                                 "level": res["taps2"][key]["level"], "answers": rows,
                                 "what": raw["other_drug"] if key == "other" else ""})
    scale = dict(TEST_SCALE)
    for key, t in TESTS.items():
        if key in res["tests"]:
            r = res["tests"][key]
            out["tests"].append({"key": key, "label": t["label"], "name": t["name"], "validated": t["validated"],
                                 "total": r["total"], "met": r["met"], "positive": r["positive"],
                                 "answers": [(q, scale[a]) for q, a in zip(test_items(key), raw["tests"][key])]})
    return out
