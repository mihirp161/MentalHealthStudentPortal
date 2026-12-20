import json
import os
import unittest

from eval import matcher_eval

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class MatcherEvaluation(unittest.TestCase):
    def test_stored_numbers_are_current(self):
        # The README and the post quote eval/matcher_eval.json. After any change to the keywords, run
        # python eval/matcher_eval.py on new sentences and update the numbers in both places.
        with open(os.path.join(HERE, "eval", "matcher_eval.json"), encoding="utf-8") as fh:
            stored = json.load(fh)
        self.assertEqual(matcher_eval.evaluate(matcher_eval.load()), stored)

    def test_labels_use_known_topics(self):
        from portal import community
        for text, labels in matcher_eval.load():
            self.assertTrue(labels <= set(community.TOPICS), text)
