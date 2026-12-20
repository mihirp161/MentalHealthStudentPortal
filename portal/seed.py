"""Builds the synthetic database used by the demo and by local runs.

Everything here is invented. Names come from two short lists, check-ins come from a simple model in which
each student has a hidden level and every question answer is that level plus noise. The answers about AI, habits
and substances, the follow-up answers and notes, and the counselor preferences each come from their own random
stream with made-up rates, so adding one of them did not change the rest of the data. The shape of the data is meant
to be plausible, the numbers are not research results. Phone numbers use the 555-0100 to 555-0199 range that is
reserved for fiction.
"""
import datetime
import json
import os
import random
import sys

from . import campus, codebook
from . import db as dbm
from . import scoring, security

FIRST = """Aaliyah Aaron Abigail Adrian Alex Alicia Amara Andre Angela Anthony Aria Ashley Austin Bianca Brandon Brianna
Caleb Camila Carlos Carmen Chloe Christian Daniel Danielle Darius David Diana Diego Elena Elijah Emily Emma Eric Esteban
Fatima Gabriel Grace Hannah Hector Hugo Imani Isaac Isabella Ivan Jada Jamal Jasmine Javier Jessica Joel Jordan Joseph Julia
Kai Kayla Kevin Kiara Lauren Leah Leo Liam Lucia Luis Maddox Malia Marcus Maria Mateo Maya Mei Mia Miguel Nadia Nathan Nia
Noah Nora Olivia Omar Owen Paola Priya Rachel Rafael Ravi Riley Rosa Ruben Ryan Samir Sara Sofia Sophie Tamika Tara Theo
Tiana Tomas Valeria Victor Vivian Wesley Xavier Yara Zachary Zoe""".split()
LAST = """Abbott Acosta Adams Ahmed Alvarez Anderson Bailey Baker Banks Barnes Bell Bennett Brooks Brown Bryant Campbell Carter
Castillo Chan Chavez Clark Coleman Collins Cook Cooper Cruz Davis Diaz Dixon Edwards Evans Flores Foster Garcia Gibson
Gomez Gonzalez Gray Green Griffin Gupta Hall Hamilton Harris Hayes Henderson Hernandez Hill Howard Hughes Jackson James
Jenkins Johnson Jones Kang Kelly Khan Kim King Lee Lewis Lopez Martin Martinez Mason Mendoza Miller Mitchell Moore
Morales Morgan Murphy Nelson Nguyen Ortiz Owens Parker Patel Perez Peterson Phillips Powell Price Ramirez Reed Reyes
Richardson Rivera Roberts Robinson Rodriguez Rogers Ross Ruiz Sanchez Sanders Scott Shah Simmons Singh Smith Stewart
Sullivan Taylor Thomas Thompson Torres Tran Turner Walker Ward Washington Watson White Williams Wilson Wood Wright
Young Zhang""".split()
AREAS = ["Biology", "Computer Science", "Nursing", "Psychology", "Business", "Mechanical Engineering", "Education",
         "Criminology", "Chemistry", "Mathematics", "Art", "Communication", "Political Science", "Economics",
         "Public Health", "Architecture", "Music", "Agriculture", "Physics", "Undeclared"]
LEVELS = ["Freshman", "Sophomore", "Junior", "Senior", "Graduate"]
# id, name, role, gender, languages: all made up
STAFF = [("E1", "Antonio Saiz", "counselor", "man", "en,es"), ("E2", "Cacia Edwards", "counselor", "woman", "en,ht"),
         ("E3", "Yolotzi Rivera", "counselor", "woman", "en,es"), ("E4", "Nicolette Mccarty", "counselor", "woman", "en"),
         ("E5", "Rachael Kinder", "counselor", "nonbinary", "en,ko"),
         ("E6", "Ashley Schenally", "lead counselor", "woman", "en,ar")]
PERSONAS = {"maya": "DD4201", "jordan": "DD4202", "sam": "DD4203", "priya": "DD4204"}
PERSONA_INFO = [("maya", "DD4201", "Maya Ortiz", "Freshman"), ("jordan", "DD4202", "Jordan Ellis", "Sophomore"),
                ("sam", "DD4203", "Sam Rivera", "Junior"), ("priya", "DD4204", "Priya Shah", "Sophomore")]
DEMO_PASSWORD = "demo"

# Made-up rates for the second random stream: chance of each answer from "never" to "daily or almost daily".
TAPS_RATES = {"tobacco": [0.72, 0.08, 0.05, 0.06, 0.09], "alcohol": [0.50, 0.24, 0.16, 0.08, 0.02],
              "drugs": [0.74, 0.12, 0.06, 0.05, 0.03], "prescription": [0.90, 0.06, 0.02, 0.01, 0.01]}
# how often a made-up student ticks each thing, relative to the others: the niche ones are rarer
ADDICTION_WEIGHTS = {"alcohol": 1.0, "nicotine": 1.2, "cannabis": 1.0, "drugs": 0.5, "prescription": 0.4,
                     "gambling": 0.7, "prediction_markets": 0.4, "fantasy_sports": 0.4, "sweepstakes": 0.2,
                     "trading": 0.5, "shopping": 0.8, "gaming": 1.2, "loot_boxes": 0.5, "social_media": 1.6,
                     "dating_apps": 0.5}
OTHER_TEXTS = ["energy drinks", "online shopping at night", "sports betting apps", "my phone", "caffeine",
               "talking to a chatbot instead of people", "scratch offs", "Kalshi contracts on every game",
               "pulling on gacha banners", "crypto charts at 3 am"]
# Notes for the "anything else" box, with the topics the matcher finds in them by mistake and the relative weight.
NOTE_TEXTS = [
    ("stressed about midterms", (), 3), ("homesick since I moved here", (), 2),
    ("I miss my grandma, she passed away in October", (), 1), ("my roommate and I stopped talking and it is awkward", (), 2),
    ("work is a lot right now", (), 2), ("my mom is sick and I keep thinking about her", (), 1),
    ("worried about an STD after a hookup", (), 1.5), ("got a positive herpes test and I cannot stop thinking about it", (), 0.7),
    ("I want to start PrEP but I do not know where to go", (), 0.5), ("the condom broke last weekend and I am scared", (), 0.6),
    ("someone spiked my drink at a party last month", (), 0.3), ("my boyfriend checks my phone and gets angry", (), 0.5),
    ("my ex keeps showing up at my dorm", (), 0.4), ("I could kill my roommate lol she ate my leftovers", ("harm_others",), 0.8),
    ("this class is killing me", (), 1), ("too much time on tiktok at night", (), 1.5), ("I keep losing money on parlays", (), 0.8),
    ("cannot stop vaping between classes", (), 1), ("drinking more since the breakup", (), 1),
    ("lonely since my best friend transferred", (), 1.2), ("my dad drinks every night and I worry about him", (), 0.6),
    ("we started meal prep and it helped my budget", (), 0.5), ("I need to get tested but I am nervous", (), 0.6),
    ("older guys in a group chat keep pressuring me to sell drugs for them", (), 0.15),
    ("I have been having thoughts of hurting people and it scares me", (), 0.15),
    ("writing a paper on human trafficking for class", ("pressure_to_harm",), 0.4),
    ("my sister forced me to watch a horror movie", (), 0.5), ("I feel numb most days", (), 1),
]
OTHER_DRUGS = ["mushrooms", "molly at a festival", "ketamine", "LSD once", "poppers"]
# chance of a yes to the first TAPS-2 question of each part, for a student who got that part
TAPS2_GATE = {"tobacco": 0.35, "alcohol": 0.9, "marijuana": 0.7, "stimulants": 0.15, "heroin": 0.02, "opioids": 0.3,
              "sedatives": 0.4, "adhd": 0.5, "other": 0.25}


def _answers(rnd, level, n, thresholds=(0.55, 1.25, 2.0)):
    out = []
    for _ in range(n):
        u = level + rnd.gauss(0, 0.8)
        out.append(0 if u < thresholds[0] else 1 if u < thresholds[1] else 2 if u < thresholds[2] else 3)
    return out


def _random_checkin(rnd, level):
    phq = _answers(rnd, level, 8) + [0]
    phq[8] = 1 if (level > 1.1 and rnd.random() < 0.35) else (1 if rnd.random() < 0.01 else 0)
    if level > 2.0 and rnd.random() < 0.3:
        phq[8] = 2
    gad = _answers(rnd, level - 0.15, 7)
    ctx = {k: True for k, _ in scoring.CONTEXT if rnd.random() < (0.06 + 0.07 * max(level, 0))}
    return phq, gad, ctx


def _random_habits(hab, level):
    lift = max(level, 0) * 0.08
    ai = hab.choices(range(5), weights=[0.28, 0.32, 0.22 + lift, 0.12 + lift, 0.06 + lift])[0]
    taps = {}
    for key, rates in TAPS_RATES.items():
        taps[key] = scoring.DECLINED if hab.random() < 0.03 else hab.choices(range(5), weights=rates)[0]
    addictions = [k for k, _ in scoring.ADDICTIONS if hab.random() < (0.025 + 0.02 * max(level, 0)) * ADDICTION_WEIGHTS[k]]
    other = hab.choice(OTHER_TEXTS) if hab.random() < 0.02 else ""
    return {"ai": ai, "taps": taps, "addictions": addictions, "other": other}


def _random_note(fol, level):
    """A note for about one check-in in ten, more often for students who feel worse."""
    if fol.random() > 0.07 + 0.03 * max(level, 0):
        return "", ()
    text, wrong, _ = fol.choices(NOTE_TEXTS, weights=[w for _, _, w in NOTE_TEXTS])[0]
    return text, wrong


def _answer_codes(fol, codes, wrong):
    """About half of the students answer the "is this right?" question for a code."""
    for c in codes:
        if fol.random() < 0.5:
            c["confirmed"] = (fol.random() > 0.85) if c["topic"] in wrong else (fol.random() < 0.93)
    return codes


def _random_followups(fol, level, habits, offered):
    """Most students answer the follow-up questions, some skip them and some never come back to them."""
    roll = fol.random()
    if not offered:
        return scoring.clean_followups({})
    if roll > 0.85:
        return scoring.clean_followups({"offered": offered, "done": False})
    if roll > 0.70:
        return scoring.clean_followups({"offered": offered, "done": True})
    lift = max(level, 0)
    f = {"offered": offered, "done": True, "cssrs": {}, "taps2": {}, "tests": {}, "other_drug": ""}
    if "cssrs" in offered:
        q1 = int(fol.random() < 0.55 + 0.1 * lift)
        q2 = int(q1 and fol.random() < 0.55)
        c = {"q1": q1, "q2": q2, "q6": int(fol.random() < 0.08)}
        if q2:
            c.update(q3=int(fol.random() < 0.4), q4=int(fol.random() < 0.15), q5=int(fol.random() < 0.08))
        if c["q6"]:
            c["q6_recent"] = int(fol.random() < 0.35)
        f["cssrs"] = c
    more = min(0.06 + 0.06 * lift, 0.45)
    for s in offered:
        if s.startswith("taps2:"):
            key = s[6:]
            gate = int(fol.random() < TAPS2_GATE[key])
            f["taps2"][key] = [gate] + [int(fol.random() < more) for _ in range(scoring.TAPS2_SIZE[key] - 1)] if gate else [0]
            if key == "other" and gate:
                f["other_drug"] = fol.choice(OTHER_DRUGS)
        elif s.startswith("test:"):
            key = s[5:]
            ticked = 0.6 if key != "ai" else 0.3
            f["tests"][key] = [min(5, max(1, round(1.6 + 0.6 * lift + ticked + fol.gauss(0, 0.9)))) for _ in range(4)]
    return scoring.clean_followups(f)


def _ts(now, days=0.0):
    return (now - datetime.timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")


def _insert(db, sid, when, phq, gad, ctx, shared, status="new", assigned=None, resolved=None, habits=None,
            taken=None, code=None, note="", followups=None, codes=None, today=False):
    h = scoring.clean_habits(habits) if habits else None
    if codes is None:
        codes = codebook.code_fields({"other": (h or {}).get("other", ""), "note": note})
    if followups and followups.get("other_drug"):
        codes += codebook.code_text("other_drug", followups["other_drug"])
    r = scoring.score(phq, gad, ctx, habits, followups, codes)
    cur = db.execute(
        "INSERT INTO checkins (student_id, created_at, phq9, gad7, context, habits, note, followups, phq9_total, phq9_severity,"
        " gad7_total, gad7_severity, self_harm_risk, urgency, priority, need, shared, contact_today, shared_at, status,"
        " assigned_to, taken_at, callback_code, resolved_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (sid, when, json.dumps(phq), json.dumps(gad), json.dumps(r["context"]), json.dumps(r["habits"] if habits else {}),
         note, json.dumps(scoring.clean_followups(followups) if followups else {}), r["phq9_total"], r["phq9_severity"],
         r["gad7_total"], r["gad7_severity"], int(r["self_harm_risk"]), r["urgency"], r["priority"], r["need"], int(shared),
         int(today), when if shared else None, status, assigned, taken, code, resolved))
    dbm.set_codes(db, cur.lastrowid, codes, commit=False)
    return cur.lastrowid, r


def _notify(db, sid, kind, cid, staff, body, when, read):
    db.execute("INSERT INTO notifications (student_id, checkin_id, kind, staff_id, body, created_at, read_at)"
               " VALUES (?,?,?,?,?,?,?)", (sid, cid, kind, staff, body, when, when if read else None))


def _code(hab):
    first, second = hab.sample(security.CODE_WORDS, 2)
    return first + " " + second


def _preferences(pref):
    """About one student in five asks for a gender and about one in ten for a language other than English."""
    gender = pref.choices(["", "woman", "man", "nonbinary"], weights=[80, 12, 6, 2])[0]
    lang = pref.choices(["", "en", "es", "zh", "hi", "ar", "ht", "vi", "ko", "other"],
                        weights=[84, 6, 4, 1.2, 1, 0.8, 0.8, 0.8, 0.8, 0.6])[0]
    other = pref.choice(["Tagalog", "Portuguese", "Urdu", "French"]) if lang == "other" else ""
    return gender, lang, other, int(bool(lang) and pref.random() < 0.6)


def build(path, n_students=5000, seed=2023, iterations=1000):
    if os.path.exists(path):
        os.remove(path)
    rnd = random.Random(seed)
    hab = random.Random(seed + 1)
    fol = random.Random(seed + 2)
    pref = random.Random(seed + 3)
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0, tzinfo=None)
    db = dbm.connect(path)
    dbm.init(db)
    pw = security.hash_password(DEMO_PASSWORD, iterations)
    for sid, name, role, gender, langs in STAFF:
        db.execute("INSERT INTO staff (id, name, password_hash, role, gender, languages) VALUES (?,?,?,?,?,?)",
                   (sid, name, pw, role, gender, langs))

    names = {}
    for i in range(1, n_students + 1):
        sid = "DD%d" % i
        first, last = rnd.choice(FIRST), rnd.choice(LAST)
        names[sid] = f"{first} {last}"
        dob = datetime.date(rnd.randint(1996, 2006), rnd.randint(1, 12), rnd.randint(1, 28)).isoformat()
        area, _, line = rnd.randint(200, 989), rnd.randint(200, 989), rnd.randint(0, 9999)
        gender, lang, lang_other, interp = _preferences(pref)
        db.execute(
            "INSERT INTO students (id, name, email, phone, password_hash, dob, institution, academic_level, area_of_interest, created_at,"
            " pref_gender, pref_language, pref_language_other, interpreter_ok) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid, f"{first} {last}", f"{last.lower()}{first[0].lower()}{i}@example.edu",
             "%03d-555-01%02d" % (area, line % 100), "!", dob,
             campus.NAME, rnd.choice(LEVELS), rnd.choice(AREAS), _ts(now, rnd.uniform(60, 900)), gender, lang, lang_other, interp))
    for key, sid, who, level in PERSONA_INFO:
        if db.execute("SELECT 1 FROM students WHERE id = ?", (sid,)).fetchone():
            db.execute("UPDATE students SET name = ?, email = ?, password_hash = ?, academic_level = ?, pref_gender = '',"
                       " pref_language = '', pref_language_other = '', interpreter_ok = 0 WHERE id = ?",
                       (who, f"{key}.demo@example.edu", pw, level, sid))
        else:                                   # small test databases do not reach the persona IDs
            db.execute("INSERT INTO students (id, name, email, password_hash, institution, academic_level, area_of_interest, created_at)"
                       " VALUES (?,?,?,?,?,?,?,?)", (sid, who, f"{key}.demo@example.edu", pw, campus.NAME, level, "Undeclared", _ts(now, 100)))
    # Sam would rather talk with a man, Priya with a woman in Hindi, and an interpreter is fine for her
    db.execute("UPDATE students SET pref_gender = 'man' WHERE id = 'DD4203'")
    db.execute("UPDATE students SET pref_gender = 'woman', pref_language = 'hi', interpreter_ok = 1 WHERE id = 'DD4204'")

    # background check-ins: roughly a third of the students used the tool in the last eight weeks
    other = [s for s in names if s not in PERSONAS.values()]
    for sid in other:
        if rnd.random() > 0.30:
            continue
        level = rnd.gauss(0.35, 0.95)
        for _ in range(rnd.choice((1, 1, 1, 2, 3))):
            days = rnd.uniform(0.5, 56)
            phq, gad, ctx = _random_checkin(rnd, level + rnd.gauss(0, 0.25))
            habits = _random_habits(hab, level)
            note, wrong = _random_note(fol, level)
            codes = _answer_codes(fol, codebook.code_fields({"other": habits["other"], "note": note}), wrong)
            followups = _random_followups(fol, level, habits, scoring.offered_sections(phq, habits, codes))
            urg = scoring.score(phq, gad, ctx, habits, followups, codes)['urgency']
            shared = rnd.random() < {'immediate': 0.5, 'urgent': 0.4, 'elevated': 0.25, 'routine': 0.03}[urg]
            delay = rnd.uniform(0.3, 3)          # drawn every time, so a different urgency does not shift the stream
            old = days > 5
            _insert(db, sid, _ts(now, days), phq, gad, ctx, shared, "resolved" if (shared and old) else "new", None,
                    _ts(now, days - delay) if (shared and old) else None, habits, note=note, followups=followups, codes=codes)
    # every open shared check-in older than five days is closed, so the queue stays readable
    db.execute("UPDATE checkins SET status = 'resolved', resolved_at = created_at WHERE shared = 1 AND status != 'resolved' AND created_at < ?",
               (_ts(now, 5),))

    # a few students in the queue on purpose, so the staff side always has something of every kind to show
    plain = {"ai": 1, "taps": {k: 0 for k in scoring.TAPS1_KEYS}, "addictions": [], "other": ""}

    def habits_with(ai=1, addictions=(), other="", **taps):
        h = json.loads(json.dumps(plain))
        h.update(ai=ai, addictions=list(addictions), other=other)
        h["taps"].update(taps)
        return h

    def answered(phq, habits, codes=(), **parts):
        f = {"offered": scoring.offered_sections(phq, habits, codes), "done": True}
        f.update(parts)
        return f

    crafted = []

    def craft(urgency, phq, gad, days, staff, habits, **extra):
        crafted.append(dict(phq=phq, gad=gad, days=days, staff=staff, habits=habits, **extra))

    craft("immediate", [2, 2, 1, 2, 1, 2, 1, 0, 1], [1, 2, 1, 1, 1, 0, 1], 0.2, None, habits_with(alcohol=3),
          followups=lambda p, h: answered(p, h, cssrs={"q1": 1, "q2": 0, "q6": 0}, taps2={"alcohol": [1, 1, 0, 0]}))
    craft("immediate", [3, 2, 2, 2, 1, 1, 2, 1, 2], [2, 2, 2, 1, 1, 1, 2], 1.4, "E2", plain,
          followups=lambda p, h: answered(p, h, cssrs={"q1": 1, "q2": 1, "q3": 1, "q4": 0, "q5": 0, "q6": 0}))
    # the top of the queue: C-SSRS high, shared minutes ago
    craft("immediate", [2, 3, 2, 3, 2, 3, 2, 1, 2], [2, 2, 3, 2, 2, 1, 2], 0.05, None, plain,
          followups=lambda p, h: answered(p, h, cssrs={"q1": 1, "q2": 1, "q3": 1, "q4": 1, "q5": 0, "q6": 0}))
    # a student who wrote about being pushed into selling drugs, confirmed it and asked for contact today
    craft("immediate", [1, 2, 1, 2, 1, 1, 2, 0, 0], [3, 2, 2, 2, 2, 1, 3], 0.1, None, plain,
          note="older guys from a group chat are grooming me to sell drugs for them and to hurt a kid who owes them money",
          confirm=True, today=True)
    craft("urgent", [3, 3, 2, 3, 2, 3, 2, 2, 0], [3, 3, 2, 2, 2, 2, 1], 0.6, None, habits_with(ai=4, addictions=["gaming", "loot_boxes"]),
          followups=lambda p, h: answered(p, h, tests={"gaming": [5, 4, 4, 4], "loot_boxes": [4, 3, 3, 2], "ai": [4, 4, 3, 3]}))
    # the condom broke two nights ago: urgent because of the 72 hour window for PEP
    craft("urgent", [1, 1, 1, 1, 0, 1, 1, 0, 0], [2, 2, 1, 1, 1, 1, 2], 0.3, None, plain,
          note="the condom broke two nights ago and I am scared about HIV")
    craft("urgent", [3, 3, 3, 3, 2, 3, 3, 1, 0], [2, 2, 3, 2, 2, 2, 2], 2.3, None, plain)
    craft("urgent", [2, 3, 3, 3, 3, 2, 3, 2, 0], [3, 3, 3, 3, 2, 2, 2], 3.1, "E1", plain)
    craft("elevated", [2, 2, 1, 2, 1, 1, 1, 0, 0], [1, 1, 2, 1, 1, 0, 1], 0.4, None,
          habits_with(addictions=["gambling", "fantasy_sports"], other="Kalshi contracts on every game"),
          followups=lambda p, h: answered(p, h, tests={"gambling": [4, 4, 3, 4]}))
    craft("elevated", [2, 2, 2, 1, 2, 1, 1, 0, 0], [2, 1, 2, 1, 1, 1, 1], 0.9, None, habits_with(addictions=["trading"]),
          followups=lambda p, h: answered(p, h, tests={"trading": [3, 3, 2, 2]}))
    craft("elevated", [1, 2, 2, 2, 1, 2, 1, 0, 0], [1, 1, 1, 1, 1, 1, 1], 1.8, "E3", plain)
    craft("elevated", [2, 1, 2, 2, 2, 1, 2, 0, 0], [2, 2, 1, 2, 1, 1, 1], 2.6, None,
          habits_with(ai=2, addictions=["dating_apps", "social_media"]),
          followups=lambda p, h: answered(p, h, tests={"dating_apps": [2, 3, 2, 1], "social_media": [3, 3, 3, 2]}))
    craft("elevated", [1, 1, 1, 1, 1, 1, 1, 0, 0], [3, 2, 2, 2, 2, 1, 1], 3.7, None, habits_with(tobacco=4, addictions=["nicotine"]),
          followups=lambda p, h: answered(p, h, taps2={"tobacco": [0]}))
    craft("elevated", [2, 2, 1, 1, 2, 2, 1, 0, 0], [1, 2, 2, 1, 1, 1, 2], 4.4, "E4", habits_with(drugs=2, addictions=["cannabis"]),
          followups=lambda p, h: answered(p, h, taps2={"marijuana": [1, 1, 0], "stimulants": [0], "heroin": [0], "other": [0]}))
    # mild on both questionnaires, and elevated only because of TAPS-2: three yes answers about alcohol
    craft("elevated", [1, 1, 1, 1, 1, 0, 1, 0, 0], [1, 1, 1, 0, 1, 1, 0], 1.1, None, habits_with(alcohol=3, drugs=2, addictions=["alcohol"]),
          followups=lambda p, h: answered(p, h, taps2={"alcohol": [1, 1, 1, 0], "marijuana": [1, 0, 0], "stimulants": [0],
                                                        "heroin": [0], "other": [0]}))
    chosen = rnd.sample(other, len(crafted))
    for k, sid in zip(crafted, chosen):
        staff, days = k["staff"], k["days"]
        taken = _ts(now, days - 0.1) if staff else None
        code = _code(hab) if staff else None
        note = k.get("note", "")
        codes = codebook.code_fields({"other": scoring.clean_habits(k["habits"])["other"], "note": note})
        if k.get("confirm"):
            for c in codes:
                c["confirmed"] = True
        followups = k["followups"](k["phq"], k["habits"]) if "followups" in k else \
            scoring.clean_followups({"offered": scoring.offered_sections(k["phq"], k["habits"], codes), "done": False})
        cid, r = _insert(db, sid, _ts(now, days), k["phq"], k["gad"], {}, True, "assigned" if staff else "new", staff, None,
                         k["habits"], taken, code, note=note, followups=followups, codes=codes, today=k.get("today", False))
        if staff:
            _notify(db, sid, "taken", cid, staff, json.dumps({"code": code, "window": campus.reach_out_text(r["urgency"]), "due": ""}),
                    taken, read=False)

    # the people the demo logs in as
    # Jordan: three check-ins that get better, the first one shared and closed, the newest more than two weeks old
    cid, r = _insert(db, "DD4202", _ts(now, 44), [2, 2, 1, 2, 1, 1, 2, 0, 0], [2, 1, 2, 1, 1, 1, 0], {"missed_classes": True}, True,
                     "resolved", "E5", _ts(now, 41), None, _ts(now, 43.6), "maple harbor")
    _notify(db, "DD4202", "taken", cid, "E5", json.dumps({"code": "maple harbor", "window": campus.reach_out_text(r["urgency"]), "due": ""}),
            _ts(now, 43.6), read=True)
    _notify(db, "DD4202", "message", cid, "E5", "Hi Jordan, this is Rachael from the Counseling Center. I called this morning "
            "and left a voicemail. I can see you on Thursday at 2 pm. If that does not work, call %s and we will find "
            "another time." % campus.COUNSELING["phone"], _ts(now, 43.5), read=True)
    _notify(db, "DD4202", "closed", cid, "E5", "", _ts(now, 41), read=True)
    _insert(db, "DD4202", _ts(now, 30), [1, 1, 1, 1, 1, 1, 1, 0, 0], [1, 1, 1, 1, 0, 1, 0], {}, False)
    _insert(db, "DD4202", _ts(now, 16), [0, 1, 0, 1, 0, 0, 0, 0, 0], [0, 1, 0, 0, 0, 0, 0], {}, False,
            habits={"ai": 2, "taps": {k: 0 for k in scoring.TAPS1_KEYS}, "addictions": [], "other": ""})
    # Sam: getting worse, the newest check-in shared yesterday and nobody has taken it yet
    _insert(db, "DD4203", _ts(now, 28), [1, 1, 1, 1, 1, 0, 1, 0, 0], [1, 1, 1, 1, 0, 0, 0], {"relationship_stress": True}, False)
    _insert(db, "DD4203", _ts(now, 14), [2, 2, 1, 2, 1, 1, 1, 0, 0], [2, 1, 2, 1, 1, 0, 1], {"relationship_stress": True, "missed_classes": True}, False)
    sam = {"ai": 1, "taps": {"tobacco": 0, "alcohol": 2, "drugs": 0, "prescription": scoring.DECLINED}, "addictions": [], "other": ""}
    sam_phq = [3, 3, 2, 2, 2, 2, 2, 1, 0]
    sam_note = "drinking more since the breakup and I keep missing my 9 am"
    sam_codes = codebook.code_fields({"note": sam_note})
    for c in sam_codes:
        c["confirmed"] = True
    _insert(db, "DD4203", _ts(now, 1), sam_phq, [2, 2, 2, 2, 1, 1, 2],
            {"relationship_stress": True, "missed_classes": True, "substance_change": True}, True, habits=sam, note=sam_note,
            codes=sam_codes, followups=answered(sam_phq, sam, sam_codes, taps2={"alcohol": [1, 1, 0, 1]}))
    # Priya: up all night with a chatbot and a vape, not shared, and the follow-up questions of the newest one wait
    priya_old = {"ai": 3, "taps": {"tobacco": 4, "alcohol": 1, "drugs": 0, "prescription": 0}, "addictions": ["nicotine"], "other": ""}
    old_phq = [1, 1, 1, 2, 1, 0, 1, 0, 0]
    _insert(db, "DD4204", _ts(now, 24), old_phq, [1, 1, 1, 1, 0, 1, 0], {}, False, habits=priya_old,
            followups=answered(old_phq, priya_old, taps2={"tobacco": [0], "alcohol": [1, 0, 0, 0]}, tests={"ai": [3, 4, 3, 3]}))
    priya = {"ai": 4, "taps": {"tobacco": 4, "alcohol": 1, "drugs": 0, "prescription": 0},
             "addictions": ["nicotine", "gaming", "social_media"], "other": ""}
    priya_phq = [2, 1, 2, 2, 1, 1, 2, 0, 0]
    _insert(db, "DD4204", _ts(now, 3), priya_phq, [1, 2, 1, 2, 1, 1, 0], {"missed_classes": True}, False, habits=priya,
            followups=scoring.clean_followups({"offered": scoring.offered_sections(priya_phq, priya), "done": False}))
    db.commit()
    db.close()
    meta = {"built_at": now.replace(tzinfo=datetime.timezone.utc).isoformat(), "students": n_students, "iterations": iterations}
    with open(os.path.splitext(path)[0] + "_meta.json", "w") as fh:
        json.dump(meta, fh)
    return meta


def rebase(path, seconds):
    """Moves every timestamp that the demo shows forward, so 'a day ago' in the data still reads as a day ago."""
    if seconds <= 0:
        return
    db = dbm.connect(path)
    shift = "+%d seconds" % seconds
    db.execute("UPDATE checkins SET created_at = datetime(created_at, ?), shared_at = datetime(shared_at, ?),"
               " taken_at = datetime(taken_at, ?), resolved_at = datetime(resolved_at, ?)", (shift, shift, shift, shift))
    db.execute("UPDATE notifications SET created_at = datetime(created_at, ?), read_at = datetime(read_at, ?)", (shift, shift))
    db.commit()
    db.close()


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "demo.sqlite3"
    print(build(out))
