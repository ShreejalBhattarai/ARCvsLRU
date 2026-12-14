"""
Example of plugging in a cache class that was NOT written for this pipeline.

It deliberately uses a different constructor argument (size=) and a different
method name (request() returning "hit"/"miss") to show that registry.Adapter
handles that. Run it with:

    python run_experiments.py --traces traces/ --sim-path examples \
        --policies LRU OPT RANDOM=random_cache:RandomCache

Random replacement is also a useful extra baseline in its own right.
"""
import random


class RandomCache:
    def __init__(self, size, seed=0):
        self.size = size
        self.slots = []
        self.index = {}
        self.rng = random.Random(seed)

    def request(self, key):
        if key in self.index:
            return "hit"
        if len(self.slots) >= self.size:
            i = self.rng.randrange(len(self.slots))
            del self.index[self.slots[i]]
            self.slots[i] = key
        else:
            i = len(self.slots)
            self.slots.append(key)
        self.index[key] = i
        return "miss"

    def metadata_bytes(self):
        return 0  # random replacement keeps no per-line state

    def contents(self):
        return list(self.slots)
