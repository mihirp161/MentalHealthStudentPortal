"""Structured coding of what students write, so free text can be counted like the questionnaires.

Every topic of the community directory is a code. The keyword matcher is the first coder: it reads a text field and
proposes codes, and the student can then confirm a code or mark it as "not what I meant". Each code carries:

- tier: the urgency the code points to on its own. "immediate" means the same day and "urgent" one business day,
  as for the questionnaires; "routine" means that the code does not move the check-in at all.
- need: the least intensive help that fits, a stepped care idea: 1 information or self-help, 2 peer or community
  support, 3 an appointment with a professional (a counselor, a clinic, an advocate), 4 the same day.
- clicc: the matching concerns of the Clinician Index of Client Concerns (CLICC), part of the Standardized Data Set
  of the Center for Collegiate Mental Health (manual version 7.2025). Counseling centers can use it for free, and
  using the same names lets the portal's numbers sit next to what centers already report. A topic can match two
  concerns ("Alcohol or drug use in general" counts under both) or none (nicotine has no clear CLICC item).

The tiers and needs below are this portal's first proposal. Nobody has validated them, and a clinical team should
review them before real use. VERSION is stored with every code, so a later change of the book does not rewrite what
an older check-in meant.
"""
from . import community

VERSION = "2026-12"

TIERS = ["immediate", "urgent", "routine"]
NEEDS = {1: "Information or self-help", 2: "Peer or community support", 3: "Appointment with a professional",
         4: "Same day"}

# The CLICC concerns used by the crosswalk, in the order of the form.
CLICC = ["Anxiety", "Depression", "Relationship problem (specific)", "Social isolation", "Family",
         "Grief/loss", "Health/medical", "Eating/body image", "Sexual concern", "Academic performance", "Alcohol",
         "Drugs", "Addiction (not drugs, alcohol or gambling)", "Self-injurious behaviors", "Suicidality",
         "Violent thoughts or behaviors towards others", "Physical abuse/assault (victim)",
         "Sexual abuse/assault (victim)", "Harassment/emotional abuse (victim)", "Stalking (victim)", "Financial",
         "Legal/judicial/conduct", "Other"]

_ADDICTION = "Addiction (not drugs, alcohol or gambling)"
BOOK = {
    "crisis": {"tier": "immediate", "need": 4, "clicc": ["Suicidality", "Self-injurious behaviors"]},
    "harm_others": {"tier": "immediate", "need": 4, "clicc": ["Violent thoughts or behaviors towards others"]},
    "pressure_to_harm": {"tier": "immediate", "need": 4,
                         "clicc": ["Violent thoughts or behaviors towards others", "Legal/judicial/conduct"]},
    "hiv_exposure": {"tier": "urgent", "need": 4, "clicc": ["Health/medical"]},
    "sexual_assault": {"tier": "urgent", "need": 3, "clicc": ["Sexual abuse/assault (victim)"]},
    "relationship_violence": {"tier": "urgent", "need": 3,
                              "clicc": ["Physical abuse/assault (victim)", "Harassment/emotional abuse (victim)",
                                        "Stalking (victim)"]},
    "sti": {"tier": "routine", "need": 3, "clicc": ["Sexual concern", "Health/medical"]},
    "hiv_testing": {"tier": "routine", "need": 3, "clicc": ["Sexual concern", "Health/medical"]},
    "depression": {"tier": "routine", "need": 2, "clicc": ["Depression"]},
    "anxiety": {"tier": "routine", "need": 2, "clicc": ["Anxiety"]},
    "loneliness": {"tier": "routine", "need": 2, "clicc": ["Social isolation"]},
    "grief": {"tier": "routine", "need": 2, "clicc": ["Grief/loss"]},
    "eating": {"tier": "routine", "need": 3, "clicc": ["Eating/body image"]},
    "substances": {"tier": "routine", "need": 2, "clicc": ["Alcohol", "Drugs"]},
    "alcohol": {"tier": "routine", "need": 2, "clicc": ["Alcohol"]},
    "cannabis": {"tier": "routine", "need": 2, "clicc": ["Drugs"]},
    "drugs": {"tier": "routine", "need": 2, "clicc": ["Drugs"]},
    "nicotine": {"tier": "routine", "need": 1, "clicc": []},
    "gambling": {"tier": "routine", "need": 2, "clicc": ["Other"]},
    "prediction_markets": {"tier": "routine", "need": 2, "clicc": ["Other"]},
    "fantasy_sports": {"tier": "routine", "need": 2, "clicc": ["Other"]},
    "sweepstakes": {"tier": "routine", "need": 2, "clicc": ["Other"]},
    "trading": {"tier": "routine", "need": 2, "clicc": [_ADDICTION]},
    "shopping": {"tier": "routine", "need": 1, "clicc": [_ADDICTION, "Financial"]},
    "gaming": {"tier": "routine", "need": 2, "clicc": [_ADDICTION]},
    "loot_boxes": {"tier": "routine", "need": 2, "clicc": [_ADDICTION]},
    "social_media": {"tier": "routine", "need": 1, "clicc": [_ADDICTION]},
    "dating_apps": {"tier": "routine", "need": 1, "clicc": [_ADDICTION]},
    "ai": {"tier": "routine", "need": 1, "clicc": [_ADDICTION]},
    "someone_close": {"tier": "routine", "need": 2, "clicc": ["Family"]},
    "someone_gambles": {"tier": "routine", "need": 2, "clicc": ["Family"]},
}

# The life event boxes of the check-in that are not topics of their own.
CONTEXT_CLICC = {"missed_classes": ["Academic performance"], "substance_change": ["Alcohol", "Drugs"],
                 "recent_loss": ["Grief/loss"], "relationship_stress": ["Relationship problem (specific)", "Family"],
                 "conduct_stress": ["Legal/judicial/conduct"], "job_change": ["Financial"],
                 "prior_diagnosis": [], "in_treatment": []}

# The text fields that are coded. The note and the name of another drug are new; "other" is the "something else"
# box of the habits question.
FIELDS = {"other": "Something else (habits)", "note": "Anything else on your mind", "other_drug": "Other drugs (TAPS-2)"}


def code_text(field, text):
    """Codes for one text field, in the order the topics appear, none of them confirmed yet."""
    return [{"field": field, "topic": t, "tier": BOOK[t]["tier"], "need": BOOK[t]["need"], "confirmed": None}
            for t in community.detect(text)]


def code_fields(texts):
    """Codes for several fields at once: texts is a dict of field name to text. A topic found in two fields is
    kept for each of them, because the field says where the student wrote it."""
    out = []
    for field in FIELDS:
        if texts.get(field):
            out += code_text(field, texts[field])
    return out


def merge(old, new):
    """Keeps what the student already said about a code when the same text is coded again."""
    said = {(c["field"], c["topic"]): c.get("confirmed") for c in old}
    for c in new:
        c["confirmed"] = said.get((c["field"], c["topic"]))
    return new


def live(codes):
    """The codes that still count: everything the student did not mark as not meant."""
    return [c for c in codes if c.get("confirmed") is not False]


def clicc_for(topics, context=()):
    """The CLICC concerns for a set of topics and life event boxes, in the order of the form."""
    got = set()
    for t in topics:
        got.update(BOOK.get(t, {}).get("clicc", []))
    for k in context:
        got.update(CONTEXT_CLICC.get(k, []))
    return [c for c in CLICC if c in got]
