import os
import re
import sqlite3
import tempfile
import unittest

from portal import benchmarks, create_app, seed


def csrf(client, path="/"):
    html = client.get(path).get_data(as_text=True)
    return re.search(r'name="_csrf" value="([^"]+)"', html).group(1)


class AppCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.path = os.path.join(cls.dir, "t.sqlite3")

    def setUp(self):
        seed.build(self.path, n_students=800, iterations=500)
        # the persona IDs sit above 800, so the small test database adds them again
        self.app = create_app(db_path=self.path, secret_key="t", iterations=500)
        self.c = self.app.test_client()

    def login(self, role, ident, client=None):
        client = client or self.c
        r = client.post("/login/", data={"_csrf": csrf(client), "role": role, "id": ident, "password": "demo"})
        self.assertEqual(r.status_code, 302, r.get_data(as_text=True)[:300])
        return client

    def post(self, path, data=None, client=None):
        client = client or self.c
        payload = {"_csrf": csrf(client, "/register/")}
        payload.update(data or {})
        return client.post(path, data=payload)


def answers(phq, gad=None, ai=0, taps=None, add=None, other="", note=""):
    d = {"phq%d" % i: str(v) for i, v in enumerate(phq)}
    d.update({"gad%d" % i: str(v) for i, v in enumerate(gad or [0] * 7)})
    d["ai"] = str(ai)
    d.update({"taps_" + k: str((taps or {}).get(k, 0)) for k in ("tobacco", "alcohol", "drugs", "prescription")})
    if add:
        d["add"] = list(add)
    if other:
        d["add_other"] = other
    if note:
        d["note"] = note
    return d


class StudentFlow(AppCase):
    def answers(self, phq, gad=None, **kw):
        return answers(phq, gad, **kw)

    def test_register_checkin_share_and_staff_view(self):
        r = self.post("/register/", {"name": "Test Person", "email": "tp@example.edu", "password": "longenough1"})
        self.assertEqual(r.headers["Location"], "/me/")
        page = self.c.get("/me/").get_data(as_text=True)
        sid = re.search(r"DD\d+", page).group(0)
        # a check-in that is private by default
        r = self.post("/me/checkin/", self.answers([1, 1, 1, 1, 1, 1, 1, 1, 0]))
        cid = int(re.search(r"/me/checkin/(\d+)/", r.headers["Location"]).group(1))
        result = self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True)
        self.assertIn("Right now only you can see it", result)
        self.assertNotIn("crisis", result)
        staff = self.app.test_client()
        self.login("staff", "E1", staff)
        self.assertNotIn("Test Person", staff.get("/staff/").get_data(as_text=True))
        self.assertIn("has not shared any check-in", staff.get("/staff/students/%s/" % sid).get_data(as_text=True))
        # sharing puts it in the queue, and unsharing takes it out again
        self.post("/me/checkin/%d/share/" % cid, {"share": "1"})
        self.assertIn("Test Person", staff.get("/staff/").get_data(as_text=True))
        self.post("/me/checkin/%d/share/" % cid, {"share": "0"})
        self.assertNotIn("Test Person", staff.get("/staff/").get_data(as_text=True))

    def test_item_nine_shows_the_crisis_panel_even_with_a_tiny_total(self):
        self.login("student", "DD4201")
        r = self.post("/me/checkin/", self.answers([0, 0, 0, 0, 0, 0, 0, 0, 1]))
        self.assertTrue(r.headers["Location"].endswith("/more/"))       # the C-SSRS questions come first
        self.assertIn('class="crisis"', self.c.get(r.headers["Location"]).get_data(as_text=True))
        page = self.c.get(r.headers["Location"].replace("more/", "")).get_data(as_text=True)
        self.assertIn('class="crisis"', page)
        self.assertIn("988", page)
        self.assertRegex(page, r'depression questions</div><div class="big">1<span')
        self.assertIn("Share it with the counseling staff", page)

    def test_missing_answers_are_refused(self):
        self.login("student", "DD4201")
        d = self.answers([0] * 9)
        d.pop("gad3")
        r = self.post("/me/checkin/", d)
        self.assertEqual(r.status_code, 200)
        self.assertIn("Please answer every question", r.get_data(as_text=True))

    def test_students_cannot_open_each_others_results_or_the_staff_pages(self):
        self.login("student", "DD4201")
        r = self.post("/me/checkin/", self.answers([0] * 9))
        cid = int(re.search(r"/me/checkin/(\d+)/", r.headers["Location"]).group(1))
        other = self.app.test_client()
        self.login("student", "DD4203", other)
        self.assertEqual(other.get("/me/checkin/%d/" % cid).status_code, 404)
        self.assertEqual(other.get("/staff/").status_code, 302)
        self.assertEqual(self.app.test_client().get("/me/").status_code, 302)

    def test_profile_password_and_delete(self):
        self.login("student", "DD4201")
        self.post("/me/profile/", {"name": "Renamed Person", "phone": "1", "dob": "", "institution": "X", "academic_level": "Senior", "area_of_interest": "Art"})
        self.assertIn("Hello, Renamed", self.c.get("/me/").get_data(as_text=True))
        self.post("/me/password/", {"current": "demo", "new": "x"})
        self.assertIn("at least 8", self.c.get("/me/profile/").get_data(as_text=True))
        self.post("/me/delete/", {"confirm": "nope"})
        self.assertEqual(self.c.get("/me/").status_code, 200)
        r = self.post("/me/delete/", {"confirm": "DD4201"})
        self.assertEqual(r.headers["Location"], "/goodbye/")
        self.assertEqual(self.c.get("/me/").status_code, 302)
        staff = self.login("staff", "E1", self.app.test_client())
        self.assertIn("no student", staff.get("/staff/lookup/?id=DD4201").get_data(as_text=True))


class StaffFlow(AppCase):
    def test_queue_is_sorted_and_claim_resolve_work(self):
        staff = self.login("staff", "E1")
        page = staff.get("/staff/").get_data(as_text=True)
        self.assertLess(page.index("Immediate"), page.index("Routine") if "Routine</span>" in page else len(page))
        first = re.search(r'action="/staff/case/(\d+)/"', page)
        cid = first.group(1)
        before = page.count('class="case')
        self.post("/staff/case/%s/" % cid, {"action": "claim"}, staff)
        self.assertIn("Taken by Antonio Saiz", staff.get("/staff/").get_data(as_text=True))
        self.post("/staff/case/%s/" % cid, {"action": "resolve"}, staff)
        self.assertEqual(staff.get("/staff/").get_data(as_text=True).count('class="case'), before - 1)

    def test_filter_and_lookup_and_record_page(self):
        staff = self.login("staff", "E2")
        self.assertIn("Immediate", staff.get("/staff/?urgency=immediate").get_data(as_text=True))
        self.assertEqual(staff.get("/staff/lookup/?id=dd25").status_code, 302)
        page = staff.get("/staff/students/DD25/").get_data(as_text=True)
        self.assertIn("Shared check-ins", page)
        self.assertNotIn("How the ID was found", page)
        self.assertEqual(staff.get("/staff/students/DD9999/").status_code, 404)
        self.assertIn("no student", staff.get("/staff/lookup/?id=DD9999").get_data(as_text=True))

    def test_register_on_behalf_edit_and_delete(self):
        staff = self.login("staff", "E1")
        r = self.post("/staff/students/new/", {"name": "On Behalf", "email": "ob@example.edu"}, staff)
        sid = re.search(r"/staff/students/(DD\d+)/", r.headers["Location"]).group(1)
        page = staff.get(r.headers["Location"]).get_data(as_text=True)
        temp = re.search(r"temporary password is (\S+) and", page).group(1)
        fresh = self.app.test_client()
        r = fresh.post("/login/", data={"_csrf": csrf(fresh), "role": "student", "id": sid, "password": temp})
        self.assertEqual(r.headers["Location"], "/me/")
        self.post("/staff/students/%s/" % sid, {"name": "Changed Name"}, staff)
        self.assertIn("Changed Name", staff.get("/staff/students/%s/" % sid).get_data(as_text=True))
        self.post("/staff/students/%s/delete/" % sid, {"confirm": sid}, staff)
        self.assertEqual(staff.get("/staff/students/%s/" % sid).status_code, 404)


class Security(AppCase):
    def test_post_without_token_is_rejected(self):
        self.assertEqual(self.c.post("/login/", data={"role": "student", "id": "DD4202", "password": "demo"}).status_code, 400)

    def test_wrong_password_and_throttle(self):
        for _ in range(5):
            r = self.c.post("/login/", data={"_csrf": csrf(self.c), "role": "student", "id": "DD4202", "password": "bad"})
            self.assertEqual(r.headers["Location"], "/")
        r = self.c.post("/login/", data={"_csrf": csrf(self.c), "role": "student", "id": "DD4202", "password": "demo"}, follow_redirects=True)
        self.assertIn("Too many wrong attempts", r.get_data(as_text=True))

    def test_other_users_hash_is_not_leaked_and_html_is_escaped(self):
        self.login("student", "DD4201")
        self.post("/me/profile/", {"name": "<script>alert(1)</script>", "phone": "", "dob": "", "institution": "", "academic_level": "", "area_of_interest": ""})
        page = self.c.get("/me/").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertNotIn("pbkdf2", page)


class InfoPages(AppCase):
    def test_the_old_lab_pages_are_gone(self):
        for path in ("/lab/", "/lab/tree/", "/lab/benchmark/", "/lab/hash/", "/lab/lookup/"):
            self.assertEqual(self.c.get(path).status_code, 404, path)
        for path in ("/", "/about/", "/community/"):
            self.assertNotIn("/lab/", self.c.get(path).get_data(as_text=True))

    def test_no_demo_banner(self):
        app = create_app(db_path=self.path, demo=True, secret_key="t", iterations=500)
        for path in ("/", "/community/", "/about/"):
            page = app.test_client().get(path).get_data(as_text=True)
            self.assertNotIn("demo-banner", page, path)
            self.assertNotIn("This is an interactive demo", page, path)

    def test_benchmarks_sit_in_the_top_bar_for_everyone(self):
        student = self.login("student", "DD4201", self.app.test_client())
        staff = self.login("staff", "E1", self.app.test_client())
        for client, path in ((self.c, "/"), (student, "/me/"), (staff, "/staff/")):
            page = client.get(path).get_data(as_text=True)
            nav = page[page.index("<nav>"):page.index("</nav>")]
            self.assertLess(nav.index(">Screening math<"), nav.index('<a href="/benchmarks/">Benchmarks</a>'), path)
            self.assertLess(nav.index('<a href="/benchmarks/">Benchmarks</a>'), nav.index(">About<"), path)
            self.assertEqual(client.get("/benchmarks/").status_code, 200, path)

    def test_benchmarks_page(self):
        ids = [e["id"] for e in benchmarks.entries()]
        self.assertEqual(ids, ["hash_clusters", "hash_scaling", "structures", "btree_order", "failures", "deletes", "wasm"])
        page = self.c.get("/benchmarks/").get_data(as_text=True)
        self.assertEqual(page.count("<option "), 7)
        self.assertIn('<option value="hash_clusters" selected>', page)
        self.assertIn('<img src="/static/bench/fig2_hash_clusters.png"', page)
        self.assertIn('onchange="this.form.requestSubmit()"', page)
        page = self.c.get("/benchmarks/?r=deletes").get_data(as_text=True)
        self.assertIn('<option value="deletes" selected>', page)
        self.assertNotIn("<img", page)
        self.assertIn("100 of the 100 runs stopped with an error", page)
        self.assertIn('<th class="num">Runs</th>', page)
        self.assertIn('<td class="num">100</td>', page)
        page = self.c.get("/benchmarks/?r=hash_clusters").get_data(as_text=True)
        self.assertIn('<th>Hash table</th><th class="num">Slots in use</th>', page)
        self.assertIn('<td>FNV-1a</td><td class="num">68,916</td>', page)
        page = self.c.get("/benchmarks/?r=nothing%3Cb%3E").get_data(as_text=True)
        self.assertIn('<option value="hash_clusters" selected>', page)
        self.assertNotIn("nothing<b>", page)

    def test_every_figure_is_in_the_static_folder(self):
        folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "portal", "static", "bench")
        figures = [e["figure"] for e in benchmarks.entries() if e["figure"]]
        self.assertEqual(len(figures), 6)
        for name in figures:
            self.assertTrue(os.path.isfile(os.path.join(folder, name)), name)

    def test_figures_from_another_folder(self):
        app = create_app(db_path=self.path, secret_key="t", iterations=500, figures_base="https://example.org/figures/")
        page = app.test_client().get("/benchmarks/?r=wasm").get_data(as_text=True)
        self.assertIn('<img src="https://example.org/figures/fig7_wasm.png"', page)

    def test_math_page_numbers(self):
        page = self.c.get("/math/?prev=15&sens=88&spec=85").get_data(as_text=True)
        self.assertIn("260 students are flagged", page)
        self.assertIn("132 of them have the condition and 128 do not", page)


class NewQuestions(AppCase):
    def checkin(self, **kw):
        r = self.post("/me/checkin/", answers(kw.pop("phq", [0] * 9), kw.pop("gad", None), **kw))
        self.assertEqual(r.status_code, 302, r.get_data(as_text=True)[:400])
        return int(re.search(r"/me/checkin/(\d+)/", r.headers["Location"]).group(1))

    def test_answers_are_shown_and_counted(self):
        self.login("student", "DD4201")
        cid = self.checkin(ai=4, taps={"tobacco": 4, "prescription": -1}, add=["gaming", "bogus"], other="energy drinks")
        page = self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True)
        self.assertIn("You answered <em>strongly agree</em>", page)
        self.assertIn("Screen positive", page)
        self.assertIn("Prefer not to say", page)
        self.assertIn("Video games, energy drinks", page)
        self.assertNotIn("bogus", page)
        db = sqlite3.connect(self.path)
        self.assertEqual(db.execute("SELECT urgency FROM checkins WHERE id = ?", (cid,)).fetchone()[0], "elevated")
        db.close()
        # the groups follow the answers
        self.assertIn("Screen Balance group", page)
        self.assertIn("Internet and Technology Addicts Anonymous", page)
        self.assertIn("EX Program", page)

    def test_niche_habits(self):
        self.login("student", "DD4201")
        page = self.c.get("/me/checkin/").get_data(as_text=True)
        for text in ("Betting, trading and spending", "Games and apps", "Prediction markets (Kalshi, Polymarket)",
                     "Loot boxes, gacha or skin betting", "Online dating apps"):
            self.assertIn(text, page)
        cid = self.checkin(add=["prediction_markets", "loot_boxes"], other="crypto charts at 3 am")
        page = self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True)
        self.assertIn("Prediction markets (Kalshi, Polymarket), Loot boxes, gacha or skin betting, crypto charts at 3 am", page)
        self.assertIn("Gamblers Anonymous", page)
        self.assertIn("Internet and Technology Addicts Anonymous", page)
        self.assertIn("1-800-MY-RESET", page)
        db = sqlite3.connect(self.path)
        self.assertEqual(db.execute("SELECT urgency FROM checkins WHERE id = ?", (cid,)).fetchone()[0], "elevated")
        db.close()
        page = self.c.get("/community/?q=opening+cs2+cases").get_data(as_text=True)
        self.assertIn("Loot boxes and gacha", page)

    def test_a_missing_substance_answer_is_refused(self):
        self.login("student", "DD4201")
        d = answers([0] * 9)
        d.pop("taps_drugs")
        r = self.post("/me/checkin/", d)
        self.assertEqual(r.status_code, 200)
        self.assertIn("Please answer every question with choices", r.get_data(as_text=True))
        d = answers([0] * 9)
        d["ai"] = "7"
        self.assertEqual(self.post("/me/checkin/", d).status_code, 200)

    def test_share_shows_the_promise_and_the_scam_notice(self):
        self.login("student", "DD4201")
        cid = self.checkin()
        page = self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True)
        self.assertIn("If you share it, a counselor will reach out within 5 business days", page)
        self.assertNotIn("How to tell that it is really us", page)
        r = self.post("/me/checkin/%d/share/" % cid, {"share": "1"})
        page = self.c.get(r.headers["Location"]).get_data(as_text=True)
        self.assertIn("A counselor will reach out within 5 business days", page)
        self.assertIn("How to tell that it is really us", page)
        self.assertIn("(217) 555-0142", page)
        self.assertIn("never ask for money", page)
        item9 = self.checkin(phq=[0] * 8 + [1])
        self.post("/me/checkin/%d/share/" % item9, {"share": "1"})
        page = self.c.get("/me/checkin/%d/" % item9).get_data(as_text=True)
        self.assertIn("<strong>today</strong>", page)
        self.assertIn("do not wait for the call", page)

    def test_crisis_words_in_the_free_text_show_the_crisis_lines(self):
        self.login("student", "DD4201")
        cid = self.checkin(other="self harm")
        self.assertIn('class="crisis"', self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True))
        # and they open the C-SSRS questions, even with a 0 on the last PHQ-9 question
        self.assertIn("Have you actually had any thoughts of killing yourself?", self.c.get("/me/checkin/%d/more/" % cid).get_data(as_text=True))


class FollowUps(AppCase):
    def checkin(self, **kw):
        r = self.post("/me/checkin/", answers(kw.pop("phq", [0] * 9), kw.pop("gad", None), **kw))
        self.assertEqual(r.status_code, 302, r.get_data(as_text=True)[:400])
        return int(re.search(r"/me/checkin/(\d+)/", r.headers["Location"]).group(1)), r.headers["Location"]

    def urgency(self, cid):
        db = sqlite3.connect(self.path)
        row = db.execute("SELECT urgency, priority, need FROM checkins WHERE id = ?", (cid,)).fetchone()
        db.close()
        return row

    def test_ticked_habits_lead_to_validated_questions(self):
        self.login("student", "DD4201")
        cid, where = self.checkin(ai=3, add=["gaming", "social_media"], taps={"alcohol": 1})
        self.assertTrue(where.endswith("/more/"))
        page = self.c.get(where).get_data(as_text=True)
        for text in ("I have had difficulties controlling my gaming activity.", "Social media", "AI chatbots",
                     "Did you have a drink containing alcohol?", "not validated", "Gaming Disorder Test"):
            self.assertIn(text, page)
        self.assertEqual(self.urgency(cid)[0], "elevated")          # four flags count while the questions wait
        self.assertIn("A few more questions are waiting", self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True))
        low = {"test_gaming_%d" % i: "2" for i in range(4)}
        low.update({"test_social_media_%d" % i: "1" for i in range(4)})
        low.update({"test_ai_%d" % i: "2" for i in range(4)})
        low.update({"taps2_alcohol_0": "1", "taps2_alcohol_1": "0", "taps2_alcohol_2": "0", "taps2_alcohol_3": "0"})
        r = self.post(where, low)
        self.assertEqual(r.headers["Location"], "/me/checkin/%d/" % cid)
        self.assertEqual(self.urgency(cid)[0], "routine")
        page = self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True)
        self.assertIn("0 of the 4 signs", page)
        self.assertIn("Problem use", page)
        low.update({"test_gaming_%d" % i: "5" for i in range(4)})
        self.post(where, low)
        self.assertEqual(self.urgency(cid)[0], "elevated")
        self.assertIn("All four", self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True))

    def test_skipping_keeps_the_points(self):
        self.login("student", "DD4201")
        cid, where = self.checkin(ai=3, add=["gaming", "social_media"])
        self.post(where, {"skip": "1"})
        self.assertEqual(self.urgency(cid)[0], "elevated")
        self.assertNotIn("A few more questions are waiting", self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True))

    def test_cssrs_orders_the_immediate_cases(self):
        self.login("student", "DD4201")
        cid, where = self.checkin(phq=[0] * 8 + [1])
        self.assertIn('class="crisis"', self.c.get(where).get_data(as_text=True))
        self.assertEqual(self.urgency(cid)[:2], ("immediate", 1))
        self.post(where, {"cssrs_q1": "1", "cssrs_q2": "1", "cssrs_q3": "1", "cssrs_q4": "1", "cssrs_q5": "0", "cssrs_q6": "0"})
        self.assertEqual(self.urgency(cid)[:2], ("immediate", 0))
        page = self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True)
        self.assertIn("important to talk to someone today", page)
        self.assertNotIn("high risk", page.lower())                  # the level is for the staff, the advice for the student
        self.post("/me/checkin/%d/share/" % cid, {"share": "1"})
        staff = self.login("staff", "E1", self.app.test_client())
        queue = staff.get("/staff/").get_data(as_text=True)
        self.assertLess(queue.index("Maya Ortiz"), queue.index("Urgent</span>"))
        self.assertIn("C-SSRS: high", queue)

    def test_other_drugs_are_coded(self):
        self.login("student", "DD4201")
        cid, where = self.checkin(taps={"drugs": 1})
        self.assertIn("What were the other drug(s) you used?", self.c.get(where).get_data(as_text=True))
        self.post(where, {"taps2_marijuana_0": "0", "taps2_stimulants_0": "0", "taps2_heroin_0": "0", "taps2_other_0": "1",
                          "taps2_other_what": "ketamine twice"})
        db = sqlite3.connect(self.path)
        self.assertEqual(db.execute("SELECT field, topic FROM codes WHERE checkin_id = ?", (cid,)).fetchall(), [("other_drug", "drugs")])
        db.close()


class WrittenText(AppCase):
    def checkin(self, **kw):
        r = self.post("/me/checkin/", answers(kw.pop("phq", [0] * 9), kw.pop("gad", None), **kw))
        return int(re.search(r"/me/checkin/(\d+)/", r.headers["Location"]).group(1))

    def urgency(self, cid):
        db = sqlite3.connect(self.path)
        row = db.execute("SELECT urgency, shared, contact_today FROM checkins WHERE id = ?", (cid,)).fetchone()
        db.close()
        return row

    def test_pressure_to_harm_asks_first_and_shares_only_on_request(self):
        self.login("student", "DD4201")
        cid = self.checkin(note="I am being groomed to encourage illegal acts and harm others")
        self.assertEqual(self.urgency(cid), ("immediate", 0, 0))      # the most urgent tier, and still private
        page = self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True)
        self.assertIn("pushing you to break the law or hurt someone", page)
        self.assertIn("Yes, and I want a counselor to contact me today", page)
        self.assertIn("never sends anything to the police", page)
        self.assertIn("placeholder", page)
        self.assertIn("1-888-373-7888", page)
        self.post("/me/checkin/%d/codes/" % cid, {"topic": "pressure_to_harm", "answer": "no"})
        self.post("/me/checkin/%d/codes/" % cid, {"topic": "harm_others", "answer": "no"})
        self.assertEqual(self.urgency(cid), ("routine", 0, 0))
        self.post("/me/checkin/%d/codes/" % cid, {"topic": "pressure_to_harm", "answer": "undo"})
        self.assertEqual(self.urgency(cid)[0], "immediate")
        r = self.post("/me/checkin/%d/codes/" % cid, {"topic": "pressure_to_harm", "answer": "today"})
        self.assertEqual(self.urgency(cid), ("immediate", 1, 1))
        self.assertIn("asked to be contacted today", self.c.get(r.headers["Location"]).get_data(as_text=True))
        staff = self.login("staff", "E2", self.app.test_client())
        queue = staff.get("/staff/").get_data(as_text=True)
        self.assertIn("Asked for contact today", queue)
        case = staff.get("/staff/case/%d/" % cid).get_data(as_text=True)
        self.assertIn("I am being groomed", case)
        self.assertIn("Violent thoughts or behaviors towards others", case)
        self.assertIn("not what they meant", case)                     # harm_others is still marked as not meant
        self.assertEqual(self.post("/me/checkin/%d/codes/" % cid, {"topic": "gaming", "answer": "no"}).status_code, 400)

    def test_sexual_wellness_note(self):
        self.login("student", "DD4201")
        cid = self.checkin(note="the condom broke last night and I am scared")
        self.assertEqual(self.urgency(cid)[0], "urgent")
        page = self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True)
        self.assertIn("ask about PEP", page)
        self.assertIn("Student Health sexual health clinic", page)
        self.assertIn("Possible HIV exposure (PEP)", page)
        self.post("/me/checkin/%d/codes/" % cid, {"topic": "hiv_exposure", "answer": "yes"})
        self.assertIn("You confirmed it", self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True))


class Preferences(AppCase):
    def test_preferences_reach_the_case_page(self):
        self.login("student", "DD4201")
        self.post("/me/preferences/", {"pref_gender": "woman", "pref_language": "es", "interpreter_ok": "1"})
        page = self.c.get("/me/profile/").get_data(as_text=True)
        self.assertIn('<option value="es" selected>', page)
        self.assertEqual(self.post("/me/preferences/", {"pref_gender": "robot", "pref_language": ""}).status_code, 400)
        r = self.post("/me/checkin/", answers([2, 2, 1, 2, 1, 1, 1, 0, 0]))
        cid = int(re.search(r"/me/checkin/(\d+)/", r.headers["Location"]).group(1))
        self.assertIn("a counselor who is a woman and speaks Spanish", self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True))
        self.post("/me/checkin/%d/share/" % cid, {"share": "1"})
        staff = self.login("staff", "E1", self.app.test_client())
        self.assertIn("Prefers a counselor who is a woman and speaks Spanish", staff.get("/staff/").get_data(as_text=True))
        case = staff.get("/staff/case/%d/" % cid).get_data(as_text=True)
        self.assertIn("Fits the request: Yolotzi Rivera.", case)
        self.assertIn("Nobody is assigned automatically", case)


class Trends(AppCase):
    def test_counts_without_names(self):
        staff = self.login("staff", "E1")
        page = staff.get("/staff/trends/").get_data(as_text=True)
        self.assertIn("shared check-ins", page)
        self.assertIn("fewer than 10", page)
        self.assertIn("CLICC", page)
        self.assertNotIn("DD4203", page)
        student = self.login("student", "DD4203", self.app.test_client())
        self.assertEqual(student.get("/staff/trends/").status_code, 302)

    def test_suppression(self):
        from portal import trends
        rows = trends.suppress([("a", 50), ("b", 3), ("c", 20), ("d", 0)], total=73)
        self.assertEqual(rows, [("a", 50), ("b", None), ("c", None), ("d", 0)])
        self.assertEqual(trends.suppress([("a", 50), ("b", 3)]), [("a", 50), ("b", None)])


class CaseFlow(AppCase):
    def shared_checkin(self, student="DD4201"):
        self.login("student", student)
        r = self.post("/me/checkin/", answers([2, 2, 1, 2, 1, 1, 1, 0, 0]))
        cid = int(re.search(r"/me/checkin/(\d+)/", r.headers["Location"]).group(1))
        self.post("/me/checkin/%d/share/" % cid, {"share": "1"})
        return cid

    def test_take_note_close_and_what_the_student_sees(self):
        cid = self.shared_checkin()
        staff = self.login("staff", "E1", self.app.test_client())
        page = staff.get("/staff/case/%d/" % cid).get_data(as_text=True)
        self.assertIn("Take the case", page)
        self.assertIn("within 3 business days", page)
        # a note before taking the case is refused
        self.post("/staff/case/%d/" % cid, {"action": "message", "body": "hello"}, staff)
        self.assertEqual(self.c.get("/me/notifications/").get_data(as_text=True).count('class="notification'), 0)
        r = self.post("/staff/case/%d/" % cid, {"action": "claim"}, staff)
        page = staff.get(r.headers["Location"]).get_data(as_text=True)
        code = re.search(r"call-back code “([a-z]+ [a-z]+)”", page).group(1)
        self.assertIn(code, page)
        # the student gets a notification with the counselor's name, the number and the code
        home = self.c.get("/me/").get_data(as_text=True)
        self.assertIn('<span class="count" aria-label="1 new">1</span>', home)
        self.assertIn("Antonio Saiz took your check-in", home)
        self.assertIn(code, home)
        self.assertIn("(217) 555-0142", home)
        self.assertIn(code, self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True))
        self.post("/staff/case/%d/" % cid, {"action": "message", "body": "I will call you   tomorrow at 2 pm."}, staff)
        self.post("/staff/case/%d/" % cid, {"action": "claim"}, staff)             # taking it twice does nothing
        self.post("/staff/case/%d/" % cid, {"action": "resolve"}, staff)
        self.post("/staff/case/%d/" % cid, {"action": "resolve"}, staff)           # neither does closing it twice
        page = self.c.get("/me/notifications/").get_data(as_text=True)
        self.assertEqual(page.count('class="notification'), 3)
        self.assertIn("A note from Antonio Saiz", page)
        self.assertIn("I will call you tomorrow at 2 pm.", page)
        self.assertIn("Your check-in was closed", page)
        self.assertNotIn('class="count"', self.c.get("/me/").get_data(as_text=True))   # viewing marks them read
        self.assertIn("I will call you tomorrow at 2 pm.", self.c.get("/me/checkin/%d/" % cid).get_data(as_text=True))

    def test_privacy_of_cases_and_notifications(self):
        cid = self.shared_checkin()
        other = self.login("student", "DD4203", self.app.test_client())
        self.assertEqual(other.get("/staff/case/%d/" % cid).status_code, 302)
        staff = self.login("staff", "E2", self.app.test_client())
        self.post("/staff/case/%d/" % cid, {"action": "claim"}, staff)
        self.assertNotIn("took your check-in", other.get("/me/notifications/").get_data(as_text=True))
        # a private check-in is not a case
        self.post("/me/checkin/%d/share/" % cid, {"share": "0"})
        self.assertEqual(staff.get("/staff/case/%d/" % cid).status_code, 404)
        self.assertEqual(self.post("/staff/case/%d/" % cid, {"action": "claim"}, staff).status_code, 404)

    def test_queue_shows_habit_tags_and_promise(self):
        staff = self.login("staff", "E1")
        page = staff.get("/staff/").get_data(as_text=True)
        self.assertIn("TAPS-1 positive: Alcohol", page)
        self.assertIn("Feels addicted to: Gambling or sports betting", page)
        self.assertIn("Promised within", page)
        self.assertIn('href="/staff/case/', page)

    def test_two_week_reminder_once(self):
        self.login("student", "DD4202")                     # Jordan's newest check-in is 16 days old
        self.assertIn("Time for another check-in?", self.c.get("/me/").get_data(as_text=True))
        self.c.get("/me/")
        page = self.c.get("/me/notifications/").get_data(as_text=True)
        self.assertEqual(page.count("Time for another check-in?"), 1)
        self.assertIn("16 days ago", page)
        self.assertIn("A note from Rachael Kinder", page)          # the older notifications are there too
        sam = self.login("student", "DD4203", self.app.test_client())     # Sam checked in yesterday
        self.assertNotIn("Time for another check-in?", sam.get("/me/notifications/").get_data(as_text=True))


class Community(AppCase):
    def test_support_groups_heading(self):
        self.assertIn("<h1>Support groups</h1>", self.c.get("/community/").get_data(as_text=True))
        self.assertIn("<h3>Support groups</h3>", self.c.get("/").get_data(as_text=True))
        for path in ("/", "/community/", "/community/?q=lonely"):
            self.assertNotIn("who get it", self.c.get(path).get_data(as_text=True), path)
        page = self.c.get("/community/?q=lonely+and+homesick").get_data(as_text=True)
        self.assertIn("Evening Talk", page)
        self.assertIn("student therapist", page)

    def test_search_with_typos(self):
        page = self.c.get("/community/?q=gamblng+on+sports+apps").get_data(as_text=True)
        self.assertIn("Gamblers Anonymous", page)
        self.assertIn("1-800-MY-RESET", page)
        self.assertIn("https://gamblersanonymous.org/find-a-meeting/", page)
        self.assertIn('target="_blank" rel="noopener"', page)

    def test_sexual_wellness_words(self):
        page = self.c.get("/community/?q=worried+I+have+herpes").get_data(as_text=True)
        self.assertIn("STIs and herpes", page)
        self.assertIn("https://gettested.cdc.gov/", page)
        self.assertIn("American Sexual Health Association", page)
        self.assertIn("Checked December 2026", page)
        page = self.c.get("/community/?q=condom+broke").get_data(as_text=True)
        self.assertIn("in the last 72 hours", page)
        self.assertIn("Sexual wellness", page)
        self.assertIn("Nothing matched <strong>PMDD</strong>", self.c.get("/community/?q=PMDD").get_data(as_text=True))
        for path in ("/community/", "/about/", "/"):
            page = self.c.get(path).get_data(as_text=True)
            for word in ("PMDD", "PMS", "period", "menstrua", "Open dotMate"):
                self.assertNotIn(word, page, (path, word))

    def test_risk_words_show_the_draft_confidentiality_text(self):
        page = self.c.get("/community/?q=they+keep+pressuring+me+to+sell+drugs").get_data(as_text=True)
        self.assertIn("What stays confidential", page)
        self.assertIn("Draft", page)
        self.assertIn("ExitUSA", page)

    def test_crisis_and_nothing_found(self):
        page = self.c.get("/community/?q=i+want+to+kill+myself").get_data(as_text=True)
        self.assertIn('class="crisis"', page)
        self.assertIn("988", page)
        self.assertIn("Nothing matched", self.c.get("/community/?q=qwerty").get_data(as_text=True))
        self.assertIn("Grief and Loss group", self.c.get("/community/?t=grief,nonsense").get_data(as_text=True))

    def test_signed_in_student_sees_groups_for_the_last_checkin(self):
        self.login("student", "DD4204")                     # Priya
        page = self.c.get("/community/").get_data(as_text=True)
        self.assertIn("Based on your check-in from", page)
        self.assertIn("Screen Balance group", page)


class Upgrade(unittest.TestCase):
    def test_a_database_from_the_first_version_is_upgraded(self):
        path = os.path.join(tempfile.mkdtemp(), "old.sqlite3")
        db = sqlite3.connect(path)
        db.executescript("""
        CREATE TABLE students (id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, phone TEXT,
          password_hash TEXT NOT NULL, dob TEXT, institution TEXT, academic_level TEXT, area_of_interest TEXT, created_at TEXT NOT NULL);
        CREATE TABLE staff (id TEXT PRIMARY KEY, name TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'counselor');
        CREATE TABLE checkins (id INTEGER PRIMARY KEY AUTOINCREMENT, student_id TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
          created_at TEXT NOT NULL, phq9 TEXT NOT NULL, gad7 TEXT NOT NULL, context TEXT NOT NULL, phq9_total INTEGER NOT NULL,
          phq9_severity TEXT NOT NULL, gad7_total INTEGER NOT NULL, gad7_severity TEXT NOT NULL, self_harm_risk INTEGER NOT NULL DEFAULT 0,
          urgency TEXT NOT NULL, shared INTEGER NOT NULL DEFAULT 0, shared_at TEXT, status TEXT NOT NULL DEFAULT 'new',
          assigned_to TEXT REFERENCES staff(id), resolved_at TEXT);
        INSERT INTO students VALUES ('DD1', 'Old Student', 'old@example.edu', NULL, '!', NULL, NULL, NULL, NULL, '2023-03-01 10:00:00');
        INSERT INTO checkins (student_id, created_at, phq9, gad7, context, phq9_total, phq9_severity, gad7_total, gad7_severity, urgency, shared, shared_at)
          VALUES ('DD1', '2023-03-02 10:00:00', '[1,1,1,1,1,1,1,1,0]', '[0,0,0,0,0,0,0]', '{}', 8, 'mild', 0, 'minimal', 'routine', 1, '2023-03-02 10:00:00');
        """)
        db.close()
        app = create_app(db_path=path, secret_key="t", iterations=500)
        db = sqlite3.connect(path)
        cols = [r[1] for r in db.execute("PRAGMA table_info(checkins)")]
        self.assertTrue({"habits", "taken_at", "callback_code", "note", "followups", "priority", "need", "contact_today"} <= set(cols))
        self.assertTrue({"pref_gender", "pref_language", "interpreter_ok"} <= {r[1] for r in db.execute("PRAGMA table_info(students)")})
        self.assertTrue({"gender", "languages"} <= {r[1] for r in db.execute("PRAGMA table_info(staff)")})
        self.assertEqual(db.execute("SELECT COUNT(*) FROM codebook").fetchone()[0], 31)
        self.assertEqual(db.execute("SELECT habits FROM checkins").fetchone()[0], "{}")
        self.assertTrue(db.execute("SELECT name FROM sqlite_master WHERE name = 'notifications'").fetchone())
        db.close()
        with app.test_client() as c:
            with c.session_transaction() as s:
                s["uid"], s["role"] = "DD1", "student"
            self.assertEqual(c.get("/me/checkin/1/").status_code, 200)
            self.assertIn("Time for another check-in?", c.get("/me/").get_data(as_text=True))


class SeedData(AppCase):
    def test_phone_numbers_are_fictional(self):
        db = sqlite3.connect(self.path)
        phones = [r[0] for r in db.execute("SELECT phone FROM students WHERE phone IS NOT NULL")]
        db.close()
        self.assertTrue(phones)
        for p in phones:
            self.assertRegex(p, r"^\d{3}-555-01\d\d$")


if __name__ == "__main__":
    unittest.main()
