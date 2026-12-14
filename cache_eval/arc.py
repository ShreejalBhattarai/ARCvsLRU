"""
ARC -- Adaptive Replacement Cache.

N. Megiddo and D. S. Modha, "ARC: A Self-Tuning, Low Overhead Replacement
Cache," USENIX FAST 2003. This file follows the pseudocode in Figure 4 of the
paper case by case, so each branch below is labelled with the paper's case.

THE IDEA
  ARC splits the cache between two kinds of pages:
    T1  pages seen exactly once recently        (recency)
    T2  pages seen at least twice recently      (frequency)
  It also remembers the *names* (not the data) of pages it recently evicted:
    B1  ghosts evicted from T1
    B2  ghosts evicted from T2
  p is the target size of T1. A request that hits a ghost means ARC evicted
  the wrong kind of page:
    hit in B1 -> "T1 was too small" -> grow p
    hit in B2 -> "T2 was too small" -> shrink p
  so ARC tunes itself to the workload with no parameters to set by hand.

INVARIANTS (checked in verify.py)
  |T1| + |T2| <= c                (resident pages fit in the cache)
  |T1| + |B1| <= c
  |T1| + |T2| + |B1| + |B2| <= 2c (at most c ghosts)
  0 <= p <= c

COST
  Every case is O(1): four LRU lists (OrderedDict = hash map + doubly linked
  list) and constant work per request.
"""
from __future__ import annotations

from collections import OrderedDict

from .policies import KEY, POINTER, Policy


class ARC(Policy):
    """Adaptive Replacement Cache.

    Metadata model (see policies.py): every resident page sits in T1 or T2,
    which costs 2 list pointers (16 bytes). Every ghost in B1 or B2 costs its
    key plus 2 list pointers (24 bytes), since ghosts store no data, only the
    name. Plus 8 bytes for p. So ARC's overhead varies with the workload:
    16 bytes/line with no ghosts, up to 16 + 24 = 40 bytes/line when the
    ghost lists are full (c ghosts for c resident pages).
    """

    name = "ARC"

    def __init__(self, capacity: int):
        super().__init__(capacity)
        self.c = capacity
        self.p = 0.0
        # OrderedDicts are LRU lists: first item = LRU end, last = MRU end.
        self.T1: OrderedDict = OrderedDict()
        self.T2: OrderedDict = OrderedDict()
        self.B1: OrderedDict = OrderedDict()
        self.B2: OrderedDict = OrderedDict()
        self.last_case = ""  # which case of the paper's pseudocode the last request took

    # --- REPLACE(x, p) subroutine from the paper -------------------------
    def _replace(self, in_b2: bool) -> None:
        t1 = len(self.T1)
        if t1 >= 1 and ((in_b2 and t1 == self.p) or t1 > self.p):
            victim, _ = self.T1.popitem(last=False)   # LRU page of T1
            self.B1[victim] = None                    # -> MRU of B1
        else:
            victim, _ = self.T2.popitem(last=False)   # LRU page of T2
            self.B2[victim] = None                    # -> MRU of B2

    def access(self, x) -> bool:
        c = self.c
        T1, T2, B1, B2 = self.T1, self.T2, self.B1, self.B2

        # Case I: x is resident (in T1 or T2) -> cache hit; move to MRU of T2.
        if x in T1:
            del T1[x]
            T2[x] = None
            self.last_case = "I"
            return True
        if x in T2:
            T2.move_to_end(x)
            self.last_case = "I"
            return True

        # Case II: x is a ghost in B1 -> T1 was too small; grow p.
        if x in B1:
            delta = 1.0 if len(B1) >= len(B2) else len(B2) / len(B1)
            self.p = min(float(c), self.p + delta)
            self._replace(in_b2=False)
            del B1[x]
            T2[x] = None
            self.last_case = "II"
            return False

        # Case III: x is a ghost in B2 -> T2 was too small; shrink p.
        if x in B2:
            delta = 1.0 if len(B2) >= len(B1) else len(B1) / len(B2)
            self.p = max(0.0, self.p - delta)
            self._replace(in_b2=True)
            del B2[x]
            T2[x] = None
            self.last_case = "III"
            return False

        # Case IV: x is in none of the four lists -> a completely new page.
        l1 = len(T1) + len(B1)
        total = l1 + len(T2) + len(B2)
        if l1 == c:
            # Case IV.A: L1 = T1 u B1 is full.
            if len(T1) < c:
                B1.popitem(last=False)                # drop LRU ghost of B1
                self._replace(in_b2=False)
                self.last_case = "IV.A(i)"
            else:
                T1.popitem(last=False)                # B1 empty: drop LRU of T1 outright
                self.last_case = "IV.A(ii)"
        elif total >= c:
            # Case IV.B: L1 has room, but the directory holds >= c entries.
            if total == 2 * c:
                B2.popitem(last=False)                # drop LRU ghost of B2
                self.last_case = "IV.B(i)"
            else:
                self.last_case = "IV.B(ii)"
            self._replace(in_b2=False)
        else:
            self.last_case = "IV (cache not full)"
        T1[x] = None                                  # new page -> MRU of T1
        return False

    def metadata_bytes(self) -> int:
        resident = len(self.T1) + len(self.T2)
        ghosts = len(self.B1) + len(self.B2)
        return resident * 2 * POINTER + ghosts * (KEY + 2 * POINTER) + 8

    def contents(self) -> list:
        return list(self.T1) + list(self.T2)

    def state(self) -> str:
        """Readable snapshot for step-by-step verification tables."""
        f = lambda d: " ".join(map(str, d)) or "-"  # noqa: E731
        return f"T1[{f(self.T1)}] T2[{f(self.T2)}] B1[{f(self.B1)}] B2[{f(self.B2)}] p={self.p:g}"

    def check_invariants(self) -> None:
        c = self.c
        assert len(self.T1) + len(self.T2) <= c, "resident pages exceed c"
        assert len(self.T1) + len(self.B1) <= c, "|T1|+|B1| exceeds c"
        assert len(self.T1) + len(self.T2) + len(self.B1) + len(self.B2) <= 2 * c, "directory exceeds 2c"
        assert 0 <= self.p <= c, "p out of range"
        lists = [set(self.T1), set(self.T2), set(self.B1), set(self.B2)]
        assert sum(map(len, lists)) == len(set().union(*lists)), "a key is in two lists"
