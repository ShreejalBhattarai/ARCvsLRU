"""
Replacement-policy interface plus reference baselines (LRU, OPT, FIFO).

Every policy -- the baselines here, Niranjan's simulator classes, and the six
advanced algorithms Prince and Rizwan are writing -- is driven through the same
four calls, so the pipeline never needs to know which algorithm it is running:

    p = SomePolicy(capacity)        # capacity = number of cache lines / pages
    p.prepare(trace)                # optional; offline policies (OPT) need the future
    hit = p.access(key)             # True on hit, False on miss (insert/evict inside)
    p.metadata_bytes()              # replacement-policy bookkeeping right now, in bytes

METADATA OVERHEAD MODEL
-----------------------
We count only the state the *replacement policy* adds on top of a plain cache.
The hash table / tag array that finds a line is needed by every policy, so it is
excluded. Sizes assume a 64-bit software implementation:

    POINTER = 8 bytes, KEY (tag/page id) = 8 bytes, COUNTER = 8 bytes

Hardware policies (SRRIP/DRRIP/SHiP) should report their real bit cost, e.g.
2 bits/line -> capacity * 2 / 8 bytes, plus any predictor table. Ghost entries
(ARC's B1/B2, LIRS's non-resident HIR blocks) count as KEY + 2*POINTER each.
Whoever implements a policy documents its model in its metadata_bytes() docstring.
"""
from __future__ import annotations

import heapq
from collections import OrderedDict, deque
from typing import Hashable, Sequence

POINTER = 8
KEY = 8
COUNTER = 8


class Policy:
    """Base class. Subclasses must implement access() and metadata_bytes()."""

    name = "BASE"

    def __init__(self, capacity: int):
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.capacity = capacity

    def prepare(self, trace: Sequence[Hashable]) -> None:  # noqa: D401
        """Called once with the full trace before replay. Online policies ignore it."""

    def access(self, key: Hashable) -> bool:
        raise NotImplementedError

    def metadata_bytes(self) -> int:
        raise NotImplementedError

    def contents(self) -> list:
        """Resident keys, used only for step-by-step verification logs."""
        raise NotImplementedError


class LRU(Policy):
    """Least Recently Used.

    Metadata: a doubly linked recency list -> 2 pointers per resident line.
    (A hardware true-LRU set would need ceil(log2(N!)) bits per set instead.)
    """

    name = "LRU"

    def __init__(self, capacity: int):
        super().__init__(capacity)
        self._d: OrderedDict = OrderedDict()

    def access(self, key):
        d = self._d
        if key in d:
            d.move_to_end(key)
            return True
        if len(d) >= self.capacity:
            d.popitem(last=False)
        d[key] = None
        return False

    def metadata_bytes(self):
        return len(self._d) * 2 * POINTER

    def contents(self):
        return list(self._d)  # least -> most recent


class FIFO(Policy):
    """First In First Out. Metadata: one queue link per resident line.

    Included because it gives a textbook verification case (Belady's anomaly).
    """

    name = "FIFO"

    def __init__(self, capacity: int):
        super().__init__(capacity)
        self._q: deque = deque()
        self._s: set = set()

    def access(self, key):
        if key in self._s:
            return True
        if len(self._q) >= self.capacity:
            self._s.discard(self._q.popleft())
        self._q.append(key)
        self._s.add(key)
        return False

    def metadata_bytes(self):
        return len(self._q) * POINTER

    def contents(self):
        return list(self._q)  # oldest -> newest


class OPT(Policy):
    """Belady's MIN: evict the resident line whose next use is farthest away.

    Offline -- prepare() precomputes next_use[i] (index of the next access to
    trace[i], or infinity) in one backward pass; eviction uses a max-heap with
    lazy deletion, so each access is O(log C).

    Metadata: one next-use index per resident line (+ heap slot pointer).
    The precomputed future (8 bytes x trace length) is the oracle OPT is
    allowed to cheat with; it is NOT counted, because no real cache could
    have it. This is noted in every plot that includes OPT.
    """

    name = "OPT"
    INF = float("inf")

    def __init__(self, capacity: int):
        super().__init__(capacity)
        self._next_use: list = []
        self._i = 0
        self._resident: dict = {}  # key -> its current next-use index
        self._heap: list = []      # (-next_use, key)

    def prepare(self, trace):
        n = len(trace)
        nxt = [self.INF] * n
        last: dict = {}
        for i in range(n - 1, -1, -1):
            k = trace[i]
            nxt[i] = last.get(k, self.INF)
            last[k] = i
        self._next_use = nxt
        self._i = 0

    def access(self, key):
        if not self._next_use:
            raise RuntimeError("OPT needs prepare(trace) before access()")
        nu = self._next_use[self._i]
        self._i += 1
        res = self._resident
        if key in res:
            res[key] = nu
            heapq.heappush(self._heap, (-nu, key))
            return True
        if len(res) >= self.capacity:
            while True:
                neg, victim = heapq.heappop(self._heap)
                if res.get(victim, None) == -neg:
                    del res[victim]
                    break
        res[key] = nu
        heapq.heappush(self._heap, (-nu, key))
        # keep the heap from growing without bound on long traces
        if len(self._heap) > 8 * self.capacity + 64:
            self._heap = [(-v, k) for k, v in res.items()]
            heapq.heapify(self._heap)
        return False

    def metadata_bytes(self):
        return len(self._resident) * (COUNTER + POINTER)

    def contents(self):
        return sorted(self._resident, key=lambda k: self._resident[k])
