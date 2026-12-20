import unittest
from urllib.parse import urlsplit

from portal import community, matcher, scoring


class Distance(unittest.TestCase):
    def test_classic_examples_and_swaps(self):
        self.assertEqual(matcher.distance("kitten", "sitting"), 3)
        self.assertEqual(matcher.distance("chatgtp", "chatgpt"), 1)        # a swap is one edit
        self.assertEqual(matcher.distance("", "abc"), 3)
        self.assertEqual(matcher.distance("same", "same"), 0)

    def test_short_words_must_be_exact(self):
        self.assertEqual(matcher.similarity("weed", "need"), 0.75)
        self.assertFalse(matcher.word_matches("weed", "need"))
        self.assertFalse(matcher.word_matches("vaping", "vapin"))
        self.assertTrue(matcher.word_matches("gambling", "gamblng"))
        self.assertFalse(matcher.word_matches("drinking", "thinking"))

    def test_exact_marker(self):
        kw = matcher.Keyword("=betting")
        self.assertEqual(kw.find(matcher.words("sports betting")), 1)
        self.assertEqual(kw.find(matcher.words("I keep getting worse")), -1)

    def test_pairs_allow_a_few_words_between(self):
        kw = matcher.compile_keywords([(["pressuring me to", "told me to"], ["sell drugs", "selling drugs", "steal"])])[0]
        self.assertEqual(kw.find(matcher.words("they keep pressuring me to start selling drugs")), 2)
        self.assertEqual(kw.find(matcher.words("he told me to steal")), 1)
        self.assertEqual(kw.find(matcher.words("he told me to go home and later we talked about how people steal")), -1)
        self.assertEqual(kw.find(matcher.words("sell drugs told me to")), -1)          # the order matters

    def test_exceptions_block_every_word_they_cover(self):
        topics = {"t": (matcher.compile_keywords(["=pep"]), matcher.compile_keywords(["doxy pep", "pep talk"]))}
        self.assertEqual(matcher.spot("I asked about doxy pep", topics), [])
        self.assertEqual(matcher.spot("a pep talk before the game", topics), [])
        self.assertEqual([t for t, _, _ in matcher.spot("I need pep after the condom broke", topics)], ["t"])


class Detect(unittest.TestCase):
    TYPOS = [
        ("I've been gamblng on sports apps every night", "gambling"),
        ("too much chatgtp, I talk to it all night", "ai"),
        ("my anxeity is really bad", "anxiety"),
        ("I drink alchohol every weekend", "alcohol"),
        ("vapeing since high school", "nicotine"),
        ("I feel hopless", "depression"),
        ("my dad drinks a lot", "someone_close"),
        ("sports betting on draftkings", "gambling"),
        ("doomscrolling tiktok", "social_media"),
        ("my grandma passed away last month", "grief"),
        ("binge eating at night", "eating"),
        ("taking adderal without a prescription", "drugs"),
        ("league of legends all night", "gaming"),
        ("homesick and lonely", "loneliness"),
        ("credit card debt from shopping", "shopping"),
        ("betting on kalshi every night", "prediction_markets"),
        ("polymarkett bets on the election", "prediction_markets"),
        ("prizepiks every weekend", "fantasy_sports"),
        ("fantasy footbal leagues", "fantasy_sports"),
        ("chumba casino every night", "sweepstakes"),
        ("day tradeing options at 3 am", "trading"),
        ("lost my savings on cryptocurency", "trading"),
        ("spending all my money on lootboxes", "loot_boxes"),
        ("opening cs2 cases every night", "loot_boxes"),
        ("pulling on gacha banners", "loot_boxes"),
        ("swiping on tinder all night", "dating_apps"),
        ("too much time on dateing apps", "dating_apps"),
        ("my dad gambles every weekend", "someone_gambles"),
        ("worried I have herpes", "sti"),
        ("got tested for chlamydia", "sti"),
        ("need an hiv test", "hiv_testing"),
        ("how do I start prep", "hiv_testing"),
        ("the condom broke last night", "hiv_exposure"),
        ("I think I need pep", "hiv_exposure"),
        ("someone spiked my drink at the party", "sexual_assault"),
        ("he did not consent to stop", "sexual_assault"),
        ("my boyfriend checks my phone every night", "relationship_violence"),
        ("my ex is stalking me", "relationship_violence"),
        ("I am being groomed to encourage illegal acts and harm others", "pressure_to_harm"),
        ("they keep pressuring me to start selling drugs for them", "pressure_to_harm"),
        ("older guys made me steal from a store", "pressure_to_harm"),
        ("I have thoughts of hurting people", "harm_others"),
        ("I want to kill my roommate", "harm_others"),
    ]
    NEUTRAL = [
        "I keep thinking about my exams", "I'm getting worse at math", "I need help with my schedule",
        "this period of my life is hard", "the class period is too long", "I lost my phone", "my laptop died",
        "I bet it will be fine", "setting goals for next semester", "I feel powerless", "the heroine of the novel",
        "drinking water helps", "my roommate is nice", "I like to cook pasta", "class starts at 9",
        "rambling thoughts", "I have no idea what to do", "letting go of the past", "my mom called me",
        "time slots for advising", "the weather is nice", "my professor is strict", "I moved to a new dorm",
        "trading cards with my brother", "I have no options left", "in case opening hours change",
        "a bumble bee in my room", "the stock market class", "I made a prediction about the exam",
        "we went on a date", "the case study is due friday", "a box of old books",
        "meal prep on sundays", "test prep for the mcat", "a pep talk from my coach", "the pep rally is friday",
        "I got tested for covid", "my dog needs grooming", "I hurt someones feelings", "she stole the show",
        "this class is killing me", "my mom will kill me", "the army is recruiting me", "a company recruited me",
        "my lab partner is annoying", "the drug store closes at 9", "killing time before class", "my friend Molly",
    ]

    def test_typos_are_found(self):
        for text, topic in self.TYPOS:
            with self.subTest(text=text):
                self.assertIn(topic, community.detect(text))

    def test_everyday_sentences_find_nothing(self):
        for text in self.NEUTRAL:
            with self.subTest(text=text):
                self.assertEqual(community.detect(text), [])

    def test_exceptions_and_specific_topics_win(self):
        self.assertEqual(community.detect("smoking weed every day"), ["cannabis"])
        self.assertEqual(community.detect("I'm addicted to my phone"), ["social_media"])
        self.assertEqual(community.detect("addicted"), ["substances"])
        self.assertEqual(community.detect("they are pressuring me to sell drugs"), ["pressure_to_harm"])   # not "drugs"
        self.assertEqual(community.detect("I want to kill my self"), ["crisis"])

    def test_someone_who_gambles_is_not_the_student(self):
        self.assertEqual(community.detect("my dad gambles every weekend"), ["someone_gambles"])
        self.assertEqual(community.detect("I gamble every weekend"), ["gambling"])
        national = [g["id"] for g in community.groups_for(["someone_gambles"]) if community._kind(g) == "national"]
        self.assertEqual(national[0], "gamanon")
        national = [g["id"] for g in community.groups_for(["gambling"]) if community._kind(g) == "national"]
        self.assertEqual(national[0], "ga")
        self.assertNotIn("gamanon", national)

    def test_crisis_words_come_first(self):
        found = community.detect("I am anxious and I want to kill myself")
        self.assertEqual(found[0], "crisis")
        self.assertIn("anxiety", found)
        self.assertEqual(community.detect("self-harm")[0], "crisis")

    def test_empty_text(self):
        self.assertEqual(community.detect(""), [])
        self.assertEqual(community.detect("   !!! "), [])


class Directory(unittest.TestCase):
    def test_every_topic_has_an_area_a_note_and_a_code(self):
        from portal import codebook
        areas = [t for _, ts in community.AREAS for t in ts]
        self.assertEqual(sorted(areas), sorted(community.TOPICS))
        self.assertEqual(set(codebook.BOOK), set(community.TOPICS))
        for topic in community.TOPICS:
            with self.subTest(topic=topic):
                text, sources = community.NOTES[topic]
                self.assertTrue(text and sources)
                for name, url in sources:
                    self.assertEqual(urlsplit(url).scheme, "https", url)
                book = codebook.BOOK[topic]
                self.assertIn(book["tier"], codebook.TIERS)
                self.assertIn(book["need"], codebook.NEEDS)
                self.assertTrue(set(book["clicc"]) <= set(codebook.CLICC))
        for key, concerns in codebook.CONTEXT_CLICC.items():
            self.assertIn(key, scoring.CONTEXT_LABELS)
            self.assertTrue(set(concerns) <= set(codebook.CLICC))

    def test_nothing_left_of_the_period_topics(self):
        self.assertNotIn("menstrual", community.TOPICS)
        self.assertFalse(hasattr(community, "DOTMATE"))
        self.assertEqual(community.detect("PMDD and cramps before my period"), [])

    def test_notes_put_safety_first(self):
        topics = [t for t, _, _ in community.notes_for(["gambling", "hiv_exposure", "pressure_to_harm", "anxiety"], limit=3)]
        self.assertEqual(topics, ["pressure_to_harm", "hiv_exposure", "gambling"])

    def test_every_topic_has_a_real_group_and_a_campus_group(self):
        for topic in community.TOPICS:
            if topic == "crisis":
                continue
            groups = community.groups_for([topic])
            with self.subTest(topic=topic):
                self.assertTrue(any(not g.get("campus") for g in groups))
                self.assertTrue(any(g.get("campus") for g in groups))

    def test_links_are_https_and_ids_unique(self):
        ids = [g["id"] for g in community.GROUPS]
        self.assertEqual(len(ids), len(set(ids)))
        for g in community.GROUPS:
            for label, url in g.get("links", []):
                self.assertEqual(urlsplit(url).scheme, "https", url)
            self.assertFalse(g.get("campus") and g.get("links"), "campus groups are invented and have no links")
            self.assertTrue(set(g["topics"]) <= set(community.TOPICS))

    def test_order_campus_then_national_then_lines(self):
        kinds = [0 if g.get("campus") else 2 if g.get("line") else 1 for g in community.groups_for(["gambling", "alcohol"])]
        self.assertEqual(kinds, sorted(kinds))
        self.assertEqual(len(community.groups_for(["gambling", "gambling"])), len(community.groups_for(["gambling"])))

    def test_short_list_has_something_for_each_topic(self):
        names = [g["name"] for g in community.groups_for(["nicotine", "gaming", "ai"], short=True)]
        self.assertEqual(names, ["Recovery Circle", "Screen Balance group", "SMART Recovery",
                                 "Internet and Technology Addicts Anonymous (ITAA)", "EX Program by Truth Initiative",
                                 "1-800-QUIT-NOW"])
        self.assertLessEqual(len(community.groups_for(list(community.TOPICS), short=True)), sum(community.SHORT_LIST.values()))

    def test_every_addiction_has_a_topic(self):
        for key, _ in scoring.ADDICTIONS:
            with self.subTest(key=key):
                self.assertIn(community.ADDICTION_TOPIC[key], community.TOPICS)

    def test_betting_topics_reach_gambling_help(self):
        for topic in community.BETTING_TOPICS:
            ids = [g["id"] for g in community.groups_for([topic], short=True)]
            with self.subTest(topic=topic):
                self.assertIn("ga", ids)
                self.assertIn("myreset", ids)
        ids = [g["id"] for g in community.groups_for(["loot_boxes"], short=True)]
        self.assertEqual(ids[:1] + [i for i in ids if i in ("itaa", "myreset")], ["screen_balance", "itaa", "myreset"])
        self.assertIn("itaa", [g["id"] for g in community.groups_for(["dating_apps"], short=True)])

    def test_campus_listening_is_done_by_therapists(self):
        talk = community.GROUPS_BY_ID["evening_talk"]
        self.assertIn("student therapist", talk["what"])
        self.assertIn("professional therapist", talk["what"])
        self.assertIn("evening_talk", [g["id"] for g in community.groups_for(["loneliness"], short=True)])
        for g in community.GROUPS:
            self.assertNotIn("volunteer", (g["name"] + g["what"]).lower(), g["id"])

    def test_gambling_helpline_has_the_2026_number(self):
        line = community.GROUPS_BY_ID["myreset"]
        self.assertIn("1-800-MY-RESET", line["what"])
        self.assertNotIn("GAMBLER", line["what"])

    def test_topics_for_a_checkin(self):
        view = {"self_harm_risk": False, "phq9_total": 12, "gad7_total": 4, "context": ["recent_loss"],
                "habits": {"ai": 4, "taps": {"tobacco": 3, "alcohol": 0, "drugs": scoring.DECLINED, "prescription": 0},
                           "addictions": ["gambling"], "other": "crypto"}}
        self.assertEqual(community.topics_for_checkin(view), ["gambling", "ai", "trading", "nicotine", "depression", "grief"])
        # coded text: sexual wellness and risk come first, and what the student marked as not meant is left out
        view["codes"] = [{"topic": "sti", "field": "note", "confirmed": None},
                         {"topic": "harm_others", "field": "note", "confirmed": False}]
        self.assertEqual(community.topics_for_checkin(view)[:2], ["sti", "gambling"])
        self.assertNotIn("harm_others", community.topics_for_checkin(view))
        view["codes"] = []
        view["habits"]["taps"]["tobacco"] = 1          # less than weekly goes last
        self.assertEqual(community.topics_for_checkin(view)[-1], "nicotine")
        old = {"self_harm_risk": True, "phq9_total": 3, "gad7_total": 3, "context": [], "habits": {}}
        self.assertEqual(community.topics_for_checkin(old), ["crisis"])


if __name__ == "__main__":
    unittest.main()
