import hashlib
import unittest

from portal import scoring, security


class ScoringTests(unittest.TestCase):
    def test_bands(self):
        self.assertEqual(scoring.score([0] * 9, [0] * 7)["phq9_severity"], "minimal")
        self.assertEqual(scoring.score([3, 3, 2, 3, 2, 3, 2, 3, 0], [0] * 7)["phq9_severity"], "severe")
        self.assertEqual(scoring.score([0] * 9, [3, 3, 3, 2, 3, 3, 3])["gad7_severity"], "severe")
        self.assertEqual(scoring.phq9_severity(9), "mild")
        self.assertEqual(scoring.phq9_severity(10), "moderate")
        self.assertEqual(scoring.gad7_severity(14), "moderate")
        self.assertEqual(scoring.gad7_severity(15), "severe")

    def test_item_nine_always_wins(self):
        r = scoring.score([0, 0, 0, 0, 0, 0, 0, 0, 1], [0] * 7)
        self.assertEqual((r["phq9_total"], r["self_harm_risk"], r["urgency"]), (1, True, "immediate"))

    def test_urgency_ladder(self):
        self.assertEqual(scoring.score([0] * 9, [0] * 7)["urgency"], "routine")
        self.assertEqual(scoring.score([2, 2, 1, 2, 1, 1, 1, 0, 0], [0] * 7)["urgency"], "elevated")
        self.assertEqual(scoring.score([3, 3, 3, 3, 2, 3, 3, 0, 0], [0] * 7)["urgency"], "urgent")
        three = {"missed_classes": True, "recent_loss": True, "job_change": True}
        self.assertEqual(scoring.score([0] * 9, [0] * 7, three)["urgency"], "elevated")

    def test_rejects_bad_answers(self):
        with self.assertRaises(ValueError):
            scoring.score([0] * 8, [0] * 7)
        with self.assertRaises(ValueError):
            scoring.score([0] * 8 + [4], [0] * 7)


def habits(ai=0, addictions=(), other="", **taps):
    t = {k: 0 for k in scoring.TAPS1_KEYS}
    t.update(taps)
    return {"ai": ai, "taps": t, "addictions": list(addictions), "other": other}


class HabitTests(unittest.TestCase):
    def test_habits_count_like_life_events(self):
        self.assertEqual(scoring.score([0] * 9, [0] * 7, {}, habits(alcohol=1, drugs=1))["urgency"], "routine")
        r = scoring.score([0] * 9, [0] * 7, {}, habits(alcohol=1, drugs=1, ai=3))
        self.assertEqual((r["points"], r["urgency"]), (3, "elevated"))
        r = scoring.score([0] * 9, [0] * 7, {"missed_classes": True}, habits(addictions=["gaming"], other="energy drinks"))
        self.assertEqual((r["points"], r["urgency"]), (3, "elevated"))

    def test_habits_never_go_above_elevated(self):
        everything = habits(ai=4, addictions=[k for k, _ in scoring.ADDICTIONS], other="more", tobacco=4, alcohol=4, drugs=4, prescription=4)
        r = scoring.score([1] * 8 + [0], [1] * 7, {k: True for k, _ in scoring.CONTEXT}, everything)
        self.assertEqual(r["urgency"], "elevated")
        self.assertGreater(r["points"], 15)
        # and they never lower anything either
        self.assertEqual(scoring.score([0] * 8 + [1], [0] * 7, {}, habits())["urgency"], "immediate")

    def test_prefer_not_to_say_and_disagree_do_not_count(self):
        r = scoring.score([0] * 9, [0] * 7, {}, habits(ai=2, tobacco=-1, alcohol=-1, drugs=-1, prescription=-1))
        self.assertEqual((r["points"], r["habit_flags"]), (0, []))

    def test_old_checkins_without_habits(self):
        self.assertEqual(scoring.describe_habits({})["asked"], False)
        self.assertEqual(scoring.score([2, 2, 1, 2, 1, 1, 1, 0, 0], [0] * 7)["urgency"], "elevated")

    def test_cleaning_and_validation(self):
        h = scoring.clean_habits({"ai": 1, "taps": {"alcohol": 2, "unknown": 3}, "addictions": ["shopping", "bogus", "alcohol"],
                                  "other": "  energy   drinks " + "x" * 300})
        self.assertEqual(h["taps"], {"alcohol": 2})
        self.assertEqual(h["addictions"], ["alcohol", "shopping"])
        self.assertTrue(h["other"].startswith("energy drinks"))
        self.assertEqual(len(h["other"]), scoring.OTHER_MAX)
        for bad in ({"ai": 5}, {"ai": "3"}, {"taps": {"alcohol": 5}}, {"taps": {"alcohol": -2}}):
            with self.assertRaises(ValueError):
                scoring.clean_habits(bad)
        h = scoring.clean_habits({"addictions": ["dating_apps", "prediction_markets", "loot_boxes"]})
        self.assertEqual(h["addictions"], ["prediction_markets", "loot_boxes", "dating_apps"])

    def test_addiction_groups(self):
        keys = [k for k, _ in scoring.ADDICTIONS]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(sum(len(items) for _, items in scoring.ADDICTION_GROUPS), len(keys))
        for key in ("alcohol", "nicotine", "cannabis", "drugs", "prescription", "gambling", "gaming", "social_media",
                    "shopping"):
            self.assertIn(key, keys)       # stored with old check-ins, so these keys must stay
        three = habits(addictions=["prediction_markets", "fantasy_sports", "sweepstakes"])
        self.assertEqual(scoring.score([0] * 9, [0] * 7, {}, three)["urgency"], "elevated")

    def test_describe(self):
        d = scoring.describe_habits(habits(ai=3, addictions=["gaming"], other="energy drinks", tobacco=4, prescription=-1))
        self.assertTrue(d["ai_agrees"])
        self.assertEqual(d["taps_positive"], ["Tobacco"])
        self.assertIn(("Prescription medicines", "Prefer not to say", False), d["taps"])
        self.assertEqual(d["addictions"], ["Video games", "energy drinks"])


def code(topic, confirmed=None, field="note"):
    from portal import codebook
    return {"field": field, "topic": topic, "tier": codebook.BOOK[topic]["tier"], "need": codebook.BOOK[topic]["need"],
            "confirmed": confirmed}


class FollowUpTests(unittest.TestCase):
    def test_cssrs_triage(self):
        self.assertIsNone(scoring.cssrs_level({}))
        self.assertEqual(scoring.cssrs_level({"q1": 0, "q2": 0, "q6": 0}), "none")
        self.assertEqual(scoring.cssrs_level({"q1": 1, "q2": 0, "q6": 0}), "low")
        self.assertEqual(scoring.cssrs_level({"q1": 1, "q2": 1, "q3": 1, "q4": 0, "q5": 0, "q6": 0}), "moderate")
        self.assertEqual(scoring.cssrs_level({"q1": 1, "q2": 1, "q3": 0, "q4": 1, "q6": 0}), "high")
        self.assertEqual(scoring.cssrs_level({"q1": 0, "q2": 0, "q6": 1, "q6_recent": 0}), "moderate")
        self.assertEqual(scoring.cssrs_level({"q1": 0, "q2": 0, "q6": 1, "q6_recent": 1}), "high")
        # 3 to 5 only count after a yes to 2, and the three months only after a yes to 6
        self.assertEqual(scoring.cssrs_level({"q1": 0, "q2": 0, "q4": 1, "q6": 0, "q6_recent": 1}), "none")

    def test_taps2_scores(self):
        self.assertEqual(scoring.taps2_score([0, 1, 1]), 0)          # the questions after a no do not count
        self.assertEqual(scoring.taps2_score([1, 0, 0, 0]), 1)
        self.assertEqual(scoring.taps2_score([1, 1, None, 1]), 3)
        r = scoring.followup_results({"taps2": {"alcohol": [1, 1, 0, 0], "tobacco": [0], "other": [1]}, "other_drug": "ketamine"})
        self.assertEqual((r["taps2"]["alcohol"]["level"], r["taps2"]["tobacco"]["level"], r["taps2"]["other"]["level"]),
                         ("higher risk", "no cigarettes in the past 3 months", "used"))
        self.assertEqual(r["other_drug"], "ketamine")

    def test_four_question_tests(self):
        self.assertEqual(scoring.test_result([4, 5, 4, 4]), {"total": 17, "met": 4, "positive": True})
        self.assertEqual(scoring.test_result([5, 5, 5, 3])["positive"], False)
        self.assertEqual(scoring.test_items("social_media")[2],
                         "I have continued social media use despite the occurrence of negative consequences.")
        self.assertEqual(scoring.test_items("gaming")[0], "I have had difficulties controlling my gaming activity.")
        clean = scoring.clean_followups({"tests": {"gaming": [4, 4, 4], "ai": [1, 2, 3, 6], "trading": [2, 2, 2, 2]}})
        self.assertEqual(clean["tests"], {"trading": [2, 2, 2, 2]})      # only complete, valid answers are kept

    def test_offered_sections(self):
        h = habits(ai=3, addictions=["gaming", "prediction_markets", "cannabis"], alcohol=1)
        self.assertEqual(scoring.offered_sections([0] * 8 + [1], h),
                         ["cssrs", "taps2:alcohol", "taps2:marijuana", "test:gambling", "test:gaming", "test:ai"])
        self.assertEqual(scoring.offered_sections([0] * 9, habits()), [])
        self.assertEqual(scoring.offered_sections([0] * 9, habits(), [code("crisis")]), ["cssrs"])
        self.assertEqual(scoring.offered_sections([0] * 9, habits(), [code("crisis", False)]), [])
        self.assertEqual(scoring.offered_sections([0] * 9, habits(), [code("trading", field="other")]), ["test:trading"])

    def test_answered_follow_ups_replace_the_points(self):
        h = habits(ai=3, addictions=["gaming", "social_media"])
        self.assertEqual(scoring.score([0] * 9, [0] * 7, {}, h)["urgency"], "elevated")        # 3 points while unanswered
        f = {"offered": scoring.offered_sections([0] * 9, h), "done": True,
             "tests": {"gaming": [2, 2, 1, 1], "social_media": [3, 2, 2, 1], "ai": [2, 3, 2, 2]}}
        r = scoring.score([0] * 9, [0] * 7, {}, h, f)
        self.assertEqual((r["points"], r["urgency"]), (0, "routine"))
        f["tests"]["gaming"] = [4, 5, 4, 4]
        self.assertEqual(scoring.score([0] * 9, [0] * 7, {}, h, f)["urgency"], "elevated")       # a positive test
        skipped = {"offered": f["offered"], "done": True}
        self.assertEqual(scoring.score([0] * 9, [0] * 7, {}, h, skipped)["points"], 3)

    def test_taps2_and_the_vaping_gap(self):
        h = habits(tobacco=4, alcohol=2)
        f = {"offered": ["taps2:tobacco", "taps2:alcohol"], "done": True, "taps2": {"tobacco": [0], "alcohol": [1, 1, 1, 0]}}
        r = scoring.score([0] * 9, [0] * 7, {}, h, f)
        self.assertEqual(r["urgency"], "elevated")                        # alcohol: three yes answers
        self.assertEqual(r["covered"], ["taps:alcohol"])                  # no cigarettes is not an answer about vapes
        f["taps2"]["alcohol"] = [1, 0, 0, 0]
        self.assertEqual(scoring.score([0] * 9, [0] * 7, {}, h, f)["urgency"], "routine")
        f["taps2"]["tobacco"] = [1, 1, 1]                                 # heavy smoking alone does not move it up
        self.assertEqual(scoring.score([0] * 9, [0] * 7, {}, h, f)["urgency"], "routine")

    def test_codes_set_the_tier_unless_the_student_says_no(self):
        self.assertEqual(scoring.score([0] * 9, [0] * 7, codes=[code("pressure_to_harm")])["urgency"], "immediate")
        self.assertEqual(scoring.score([0] * 9, [0] * 7, codes=[code("pressure_to_harm", False)])["urgency"], "routine")
        self.assertEqual(scoring.score([0] * 9, [0] * 7, codes=[code("hiv_exposure")])["urgency"], "urgent")
        self.assertEqual(scoring.score([0] * 9, [0] * 7, codes=[code("gambling")])["urgency"], "routine")
        r = scoring.score([0] * 9, [0] * 7, codes=[code("hiv_exposure")])
        self.assertEqual(r["need"], 4)

    def test_priority_inside_immediate(self):
        item9 = [0] * 8 + [1]
        f = lambda c: {"offered": ["cssrs"], "done": True, "cssrs": c}
        self.assertEqual(scoring.score(item9, [0] * 7, followups=f({"q1": 1, "q2": 1, "q4": 1, "q6": 0}))["priority"], 0)
        self.assertEqual(scoring.score(item9, [0] * 7, followups={"offered": ["cssrs"], "done": True})["priority"], 1)
        self.assertEqual(scoring.score(item9, [0] * 7, followups=f({"q1": 1, "q2": 1, "q3": 1, "q6": 0}))["priority"], 2)
        self.assertEqual(scoring.score(item9, [0] * 7, followups=f({"q1": 1, "q2": 0, "q6": 0}))["priority"], 3)
        self.assertEqual(scoring.score([0] * 9, [0] * 7, codes=[code("harm_others", True)])["priority"], 0)
        self.assertEqual(scoring.score([0] * 9, [0] * 7, codes=[code("harm_others")])["priority"], 1)

    def test_need(self):
        self.assertEqual(scoring.score([0] * 9, [0] * 7)["need"], 1)
        self.assertEqual(scoring.score([1] * 8 + [0], [0] * 7)["need"], 2)           # mild
        self.assertEqual(scoring.score([2] * 8 + [0], [0] * 7)["need"], 3)           # elevated
        self.assertEqual(scoring.score([0] * 9, [0] * 7, codes=[code("sti")])["need"], 3)
        self.assertEqual(scoring.score([0] * 8 + [1], [0] * 7)["need"], 4)


class CampusTests(unittest.TestCase):
    def test_preferences(self):
        from portal import campus
        s = {"pref_gender": "woman", "pref_language": "es", "pref_language_other": "", "interpreter_ok": 1}
        self.assertEqual(campus.preference_text(s), "a counselor who is a woman and speaks Spanish (an interpreter is fine)")
        self.assertEqual(campus.preference_text({"pref_gender": "", "pref_language": "", "pref_language_other": "",
                                                 "interpreter_ok": 0}), "")
        staff = [{"name": "A", "gender": "man", "languages": "en,es"}, {"name": "B", "gender": "woman", "languages": "en"},
                 {"name": "C", "gender": "woman", "languages": "en,es"}]
        m = campus.matches(s, staff)
        self.assertEqual(([x["name"] for x in m["both"]], [x["name"] for x in m["gender"]], [x["name"] for x in m["language"]]),
                         (["C"], ["B"], ["A"]))
        other = dict(s, pref_language="other", pref_language_other="Tagalog", pref_gender="")
        self.assertEqual(campus.preference_text(other), "a counselor who speaks Tagalog (an interpreter is fine)")
        self.assertEqual(campus.matches(other, staff)["both"], [])

    def test_business_days(self):
        import datetime
        from portal import campus
        self.assertEqual(campus.due_date("2026-12-11 10:00:00", "urgent"), datetime.date(2026, 12, 14))      # Friday + 1
        self.assertEqual(campus.due_date("2026-12-12 10:00:00", "urgent"), datetime.date(2026, 12, 14))      # Saturday + 1
        self.assertEqual(campus.due_date("2026-12-09 10:00:00", "routine"), datetime.date(2026, 12, 16))     # Wednesday + 5
        self.assertEqual(campus.due_date("2026-12-12 10:00:00", "immediate"), datetime.date(2026, 12, 12))   # same day
        self.assertEqual(campus.reach_out_text("immediate"), "today")
        self.assertEqual(campus.reach_out_text("urgent"), "within 1 business day")
        self.assertEqual(campus.reach_out_text("elevated"), "within 3 business days")


class SecurityTests(unittest.TestCase):
    def test_callback_codes(self):
        codes = {security.callback_code() for _ in range(200)}
        self.assertGreater(len(codes), 150)
        for c in codes:
            a, b = c.split(" ")
            self.assertNotEqual(a, b)
            self.assertIn(a, security.CODE_WORDS)
            self.assertIn(b, security.CODE_WORDS)
        self.assertEqual(len(security.CODE_WORDS), len(set(security.CODE_WORDS)))

    def test_round_trip(self):
        stored = security.hash_password("a long enough password", iterations=2000)
        self.assertTrue(security.verify_password("a long enough password", stored))
        self.assertFalse(security.verify_password("another one", stored))
        self.assertFalse(security.verify_password("x", "garbage"))

    def test_pure_python_matches_the_standard_library(self):
        salt = bytes(range(16))
        expected = hashlib.pbkdf2_hmac("sha256", b"pw", salt, 3000, 32)
        original = hashlib.pbkdf2_hmac
        try:
            del hashlib.pbkdf2_hmac
            self.assertEqual(security._pbkdf2(b"pw", salt, 3000), expected)
        finally:
            hashlib.pbkdf2_hmac = original


if __name__ == "__main__":
    unittest.main()
