#!/usr/bin/env python3
"""
Verification against small, hand-simulated traces.

  python verify.py                       # run all checks, write verification/steps.md
  python verify.py --policy LRU --capacity 3 --seq "7 0 1 2 0 3 0 4"   # step table for any policy
  python verify.py --policy ARC=prince.arc:ARC --sim-path ../shared --capacity 4 --seq "..."

Checks
  1. Textbook reference string (Silberschatz, Operating System Concepts, ch. 10):
       7 0 1 2 0 3 0 4 2 3 0 3 2 1 2 0 1 7 0 1 with 3 frames
       -> FIFO 15 faults, LRU 12 faults, OPT 9 faults
  2. Belady's anomaly: 1 2 3 4 1 2 5 1 2 3 4 5
       -> FIFO 9 faults with 3 frames but 10 faults with 4 frames
  3. OPT matches a brute-force "scan the future" implementation on 300 random small traces
  4. No policy beats OPT on any trace (OPT is a lower bound on misses)
  5. LRU is a stack algorithm: hits never fall as capacity grows
  6. Pipeline accounting: hits + misses = trace length, ratios sum to 1
The step tables written to verification/steps.md are the "manual simulation"
record to put in the appendix: each row shows the access, hit/miss, the
victim (if any) and the cache contents afterwards.
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cache_eval import registry  # noqa: E402
from cache_eval.arc import ARC  # noqa: E402
from cache_eval.policies import FIFO, LRU, OPT  # noqa: E402

REF = [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1]
ANOMALY = [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]
# Shortest trace found that drives ARC (c = 2) through every case of the
# paper's pseudocode; each step was worked by hand (see verification/steps.md).
ARC_TRACE = [4, 3, 2, 2, 4, 3, 1, 4, 5, 3, 2]
ARC_EXPECTED = [  # (hit, case, state after) -- worked out by hand
    (False, "IV (cache not full)", "T1[4] T2[-] B1[-] B2[-] p=0"),
    (False, "IV (cache not full)", "T1[4 3] T2[-] B1[-] B2[-] p=0"),
    (False, "IV.A(ii)", "T1[3 2] T2[-] B1[-] B2[-] p=0"),
    (True, "I", "T1[3] T2[2] B1[-] B2[-] p=0"),
    (False, "IV.B(ii)", "T1[4] T2[2] B1[3] B2[-] p=0"),
    (False, "II", "T1[4] T2[3] B1[-] B2[2] p=1"),
    (False, "IV.B(ii)", "T1[4 1] T2[-] B1[-] B2[2 3] p=1"),
    (True, "I", "T1[1] T2[4] B1[-] B2[2 3] p=1"),
    (False, "IV.B(i)", "T1[1 5] T2[-] B1[-] B2[3 4] p=1"),
    (False, "III", "T1[5] T2[3] B1[1] B2[4] p=0"),
    (False, "IV.A(i)", "T1[2] T2[3] B1[5] B2[4] p=0"),
]


def misses(policy, trace):
    policy.prepare(trace)
    return sum(not policy.access(k) for k in trace)


def step_table(policy, trace) -> tuple[str, int]:
    policy.prepare(trace)
    has_state = hasattr(policy, "state")
    rows = ["| step | access | result | evicted | cache after |" + (" case | lists after |" if has_state else ""),
            "|---:|---:|:---:|:---:|:---|" + (":---|:---|" if has_state else "")]
    n_miss = 0
    for i, k in enumerate(trace, 1):
        before = set(policy.contents())
        hit = policy.access(k)
        after = policy.contents()
        victim = before - set(after)
        n_miss += not hit
        rows.append(f"| {i} | {k} | {'hit' if hit else '**miss**'} | "
                    f"{', '.join(map(str, victim)) or '-'} | {' '.join(map(str, after))} |"
                    + (f" {policy.last_case} | {policy.state()} |" if has_state else ""))
    return "\n".join(rows), n_miss


def brute_opt(trace, cap):
    cache, m = set(), 0
    for i, k in enumerate(trace):
        if k in cache:
            continue
        m += 1
        if len(cache) >= cap:
            def nxt(x):
                for j in range(i + 1, len(trace)):
                    if trace[j] == x:
                        return j
                return float("inf")
            far = max(nxt(x) for x in cache)
            # tie-break is irrelevant to the miss count
            cache.remove(next(x for x in cache if nxt(x) == far))
        cache.add(k)
    return m


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{'  ' + detail if detail else ''}")
    return ok


def run_all():
    ok = True
    print("verification:")
    exp = {"FIFO": 15, "LRU": 12, "OPT": 9}
    for cls in (FIFO, LRU, OPT):
        got = misses(cls(3), REF)
        ok &= check(f"textbook string, {cls.name}, 3 frames", got == exp[cls.name],
                    f"{got} faults (expected {exp[cls.name]})")
    f3, f4 = misses(FIFO(3), ANOMALY), misses(FIFO(4), ANOMALY)
    ok &= check("Belady's anomaly (FIFO)", (f3, f4) == (9, 10), f"3 frames: {f3}, 4 frames: {f4}")

    arc, bad_steps = ARC(2), []
    for i, (k, (eh, ec, es)) in enumerate(zip(ARC_TRACE, ARC_EXPECTED), 1):
        h = arc.access(k)
        if (h, arc.last_case, arc.state()) != (eh, ec, es):
            bad_steps.append(i)
    ok &= check("ARC matches hand-worked trace step by step (all 8 cases)", not bad_steps,
                f"mismatch at steps {bad_steps}" if bad_steps else "11/11 steps")

    rng = random.Random(7)
    bad_opt = bad_bound = bad_stack = bad_inv = 0
    for _ in range(300):
        n = rng.randint(5, 40)
        t = [rng.randint(0, rng.randint(2, 12)) for _ in range(n)]
        cap = rng.randint(1, 6)
        o = misses(OPT(cap), t)
        bad_opt += o != brute_opt(t, cap)
        bad_bound += any(misses(c(cap), t) < o for c in (LRU, FIFO, ARC))
        a = ARC(cap)
        try:
            for k in t:
                a.access(k)
                a.check_invariants()
        except AssertionError:
            bad_inv += 1
        lru = [misses(LRU(c), t) for c in range(1, 8)]
        bad_stack += any(b > a for a, b in zip(lru, lru[1:]))
    ok &= check("OPT == brute-force OPT on 300 random traces", bad_opt == 0, f"{bad_opt} mismatches")
    ok &= check("no policy (LRU, FIFO, ARC) beats OPT", bad_bound == 0, f"{bad_bound} violations")
    ok &= check("ARC invariants hold on every step (|T1|+|T2|<=c, directory<=2c, 0<=p<=c)",
                bad_inv == 0, f"{bad_inv} traces violated")
    ok &= check("LRU stack property (misses non-increasing in capacity)", bad_stack == 0, f"{bad_stack} violations")

    from run_experiments import simulate
    r = simulate(LRU(3), REF)
    ok &= check("pipeline accounting", r["hits"] + r["misses"] == len(REF) and r["misses"] == 12,
                f"hits={r['hits']} misses={r['misses']}")

    out = Path("verification")
    out.mkdir(exist_ok=True)
    md = ["# Hand-verification step tables", "",
          "Reference string (Silberschatz, *Operating System Concepts*): "
          f"`{' '.join(map(str, REF))}`, 3 frames.", ""]
    for cls in (FIFO, LRU, OPT):
        tbl, m = step_table(cls(3), REF)
        md += [f"## {cls.name}: {m} misses, hit ratio {(len(REF) - m) / len(REF):.2f}", "", tbl, ""]
    md += ["## Belady's anomaly (FIFO)", "", f"String `{' '.join(map(str, ANOMALY))}`", ""]
    for c in (3, 4):
        tbl, m = step_table(FIFO(c), ANOMALY)
        md += [f"### {c} frames: {m} misses", "", tbl, ""]
    tbl, m = step_table(ARC(2), ARC_TRACE)
    md += ["## ARC, capacity 2: every case of the paper's pseudocode", "",
           f"String `{' '.join(map(str, ARC_TRACE))}`: {m} misses. T1 = seen once, T2 = seen twice or more, "
           "B1/B2 = ghosts (names only) evicted from T1/T2, p = target size of T1. Lists are LRU to MRU.", "", tbl, ""]
    (out / "steps.md").write_text("\n".join(md))
    print(f"step tables -> {out / 'steps.md'}")
    print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--policy", help="NAME or NAME=module:Class; prints a step table instead of running checks")
    ap.add_argument("--capacity", type=int, default=3)
    ap.add_argument("--seq", default=" ".join(map(str, REF)), help="space-separated access sequence")
    ap.add_argument("--sim-path", nargs="*", default=[])
    a = ap.parse_args()
    if a.policy:
        registry.add_sim_paths(a.sim_path)
        name, spec = next(iter(registry.parse_policy_args([a.policy]).items()))
        trace = a.seq.split()
        tbl, m = step_table(registry.make_policy(name, a.capacity, spec), trace)
        print(f"{name}, capacity {a.capacity}: {m} misses / {len(trace)} accesses\n\n{tbl}")
        return
    sys.exit(0 if run_all() else 1)


if __name__ == "__main__":
    main()
