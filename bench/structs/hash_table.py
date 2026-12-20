"""Separate chaining hash table.

This is the course project's table with the same layout and the same resize rule (start with 8 slots, double
when the number of entries goes above the number of slots, halve when it falls to a quarter), but with the
hash function passed in. The original hard coded the sum of the character codes, which is what
`sum_of_chars` below does, so the old behaviour is still available for comparison.
"""


def sum_of_chars(key):
    """The original hash. Strings that are anagrams collide, and IDs such as DD1 to DD99999 only produce 136 values."""
    return sum(map(ord, key))


def fnv1a(key):
    """32 bit FNV-1a over the UTF-8 bytes of the key."""
    h = 0x811C9DC5
    for b in key.encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


class HashTable:
    MIN_SIZE = 8

    def __init__(self, hash_fn=fnv1a):
        self._hash_fn = hash_fn
        self._size = self.MIN_SIZE
        self._slots = [[] for _ in range(self._size)]
        self._len = 0

    def __len__(self):
        return self._len

    @property
    def slot_count(self):
        return self._size

    def _index(self, key):
        return self._hash_fn(key) % self._size

    def get(self, key, default=None):
        for k, v in self._slots[self._index(key)]:
            if k == key:
                return v
        return default

    def exists(self, key):
        for k, _ in self._slots[self._index(key)]:
            if k == key:
                return True
        return False

    def put(self, key, value):
        """Adds a new key. Like the original, an existing key is left alone (use update for that). Returns True if added."""
        slot = self._slots[self._index(key)]
        for k, _ in slot:
            if k == key:
                return False
        slot.append((key, value))
        self._len += 1
        if self._len > self._size:
            self._rehash(self._size * 2)
        return True

    def update(self, key, value):
        slot = self._slots[self._index(key)]
        for i, (k, _) in enumerate(slot):
            if k == key:
                slot[i] = (key, value)
                return True
        return False

    def remove(self, key, default=None):
        slot = self._slots[self._index(key)]
        for i, (k, v) in enumerate(slot):
            if k == key:
                slot.pop(i)
                self._len -= 1
                if self._size > self.MIN_SIZE and self._len <= self._size // 4:
                    self._rehash(self._size // 2)
                return (k, v)
        return default

    def _rehash(self, new_size):
        pairs = [pair for slot in self._slots for pair in slot]
        self._size = max(new_size, self.MIN_SIZE)
        self._slots = [[] for _ in range(self._size)]
        for pair in pairs:                       # keys are already unique, so no existence check is needed here
            self._slots[self._index(pair[0])].append(pair)

    def trace(self, key):
        """What a lookup does: which slot, how long its chain is and how many keys were compared before it stopped."""
        idx = self._index(key)
        slot = self._slots[idx]
        compared = 0
        found = False
        for k, _ in slot:
            compared += 1
            if k == key:
                found = True
                break
        return {"slot": idx, "slots": self._size, "chain": len(slot), "compared": compared, "found": found}

    def chain_lengths(self):
        return [len(s) for s in self._slots]
