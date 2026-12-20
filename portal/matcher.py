"""Typo tolerant keyword spotting, built on the word similarity of dotMate.

dotMate compared two words with the Levenshtein distance divided by the length of the longer word,

    s(a, b) = 1 - d(a, b) / max(|a|, |b|)

and counted a word as matched at 0.7 or more. That worked for comparing a question with a list of questions. Here
the job is different, because a keyword has to be found inside a sentence a student typed, and a loose match
turns ordinary words into topics. Three changes follow from that:

- d counts swapping two neighbouring letters as one edit (the optimal string alignment distance), because
  "chatgtp" and "anxeity" are the typos people really make.
- A word matches at 0.85 or more, so words of up to six letters must be typed exactly and longer words may have
  one mistake. At 0.7, "thinking" would match "drinking" and "need" would match "weed".
- A keyword that has close neighbours in everyday English is marked with "=" and only matches exactly, for
  example "=betting", because one letter away is "getting".

A keyword of several words must appear in the same order, next to each other. A pair, written as a tuple of
first parts and second parts, matches when one of the first parts is followed by one of the second parts with at
most four words between them, so (["pressuring me to"], ["sell drugs"]) finds "they keep pressuring me to start
selling drugs". A topic can also list exceptions, phrases that cancel every keyword that touches one of their
words ("drinking water" for alcohol, "pep talk" for PEP). The matcher does not understand negation, so "I don't
drink alcohol" still finds the alcohol topic.
"""
import functools
import re

THRESHOLD = 0.85
GAP = 4


def words(text):
    text = (text or "").lower().replace("'", "").replace("’", "")
    return re.findall(r"[a-z0-9]+", text)


def distance(a, b):
    """Optimal string alignment distance: insertions, deletions, substitutions and neighbour swaps."""
    if a == b:
        return 0
    prev2, prev = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        prev2, prev = prev, cur
    return prev[len(b)]


@functools.lru_cache(maxsize=65536)
def similarity(a, b):
    if a == b:
        return 1.0
    longest = max(len(a), len(b))
    if abs(len(a) - len(b)) > longest * (1 - THRESHOLD):
        return 0.0
    return 1 - distance(a, b) / longest


def word_matches(keyword_word, text_word, exact=False):
    if exact:
        return keyword_word == text_word
    return similarity(keyword_word, text_word) >= THRESHOLD


def _matches_at(parts, tokens, i, exact):
    n = len(parts)
    return i + n <= len(tokens) and all(word_matches(parts[k], tokens[i + k], exact) for k in range(n))


class Keyword:
    __slots__ = ("text", "parts", "exact")

    def __init__(self, text):
        self.exact = text.startswith("=")
        self.text = text.lstrip("=")
        self.parts = words(self.text)

    def cover(self, tokens, i):
        """The token positions the keyword covers when it starts at i, or None when it does not start there."""
        if _matches_at(self.parts, tokens, i, self.exact):
            return range(i, i + len(self.parts))
        return None

    def starts_at(self, tokens, i):
        return self.cover(tokens, i) is not None

    def find(self, tokens, blocked=()):
        """Index of the first place in tokens where the keyword starts, or -1. A place is skipped when the keyword
        would touch a blocked token there."""
        for i in range(len(tokens) - len(self.parts) + 1):
            got = self.cover(tokens, i)
            if got is not None and not any(p in blocked for p in got):
                return i
        return -1


class Pair(Keyword):
    """One of several first parts, then one of several second parts, at most GAP words later."""
    __slots__ = ("heads", "tails")

    def __init__(self, heads, tails):
        self.exact = False
        self.heads = [words(h) for h in heads]
        self.tails = [words(t) for t in tails]
        self.text = "%s ... %s" % (heads[0], tails[0])
        self.parts = min(self.heads, key=len)

    def cover(self, tokens, i):
        for head in self.heads:
            if not _matches_at(head, tokens, i, False):
                continue
            start = i + len(head)
            for j in range(start, start + GAP + 1):
                for tail in self.tails:
                    if _matches_at(tail, tokens, j, False):
                        return list(range(i, start)) + list(range(j, j + len(tail)))
        return None


def compile_keywords(raw):
    return [Pair(*k) if isinstance(k, tuple) else Keyword(k) for k in raw]


def spot(text, topics):
    """Finds the topics whose keywords appear in text.

    topics is a dict of topic name to (keywords, exceptions), both lists of Keyword. Returns a list of
    (topic, keyword text, position) sorted by where in the text each topic was first found.
    """
    tokens = words(text)
    found = []
    if not tokens:
        return found
    for name, (keywords, exceptions) in topics.items():
        blocked = set()
        for ex in exceptions:
            for i in range(len(tokens)):
                blocked.update(ex.cover(tokens, i) or ())
        best = None
        for kw in keywords:
            at = kw.find(tokens, blocked)
            if at >= 0 and (best is None or at < best[2]):
                best = (name, kw.text, at)
        if best:
            found.append(best)
    found.sort(key=lambda f: f[2])
    return found
