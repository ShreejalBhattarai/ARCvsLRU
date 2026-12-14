#!/usr/bin/env python3
"""
Batch-run every (trace x policy x cache capacity) combination and write one
tidy CSV row per run.

Examples
  # baselines over all traces, capacities as fractions of each trace's footprint
  python run_experiments.py --traces traces/ --policies LRU OPT

  # absolute capacities instead
  python run_experiments.py --traces traces/ --policies LRU OPT --capacities 64 128 256 512

  # once teammates' code is in the shared folder (no edits needed)
  python run_experiments.py --traces ../Prince/datasets --sim-path ../shared \\
      --policies LRU OPT ARC=prince.arc:ARC SHiP=rizwan.ship:SHiP

Output columns
  trace, pattern, zipf_alpha, alpha_est, length, unique_keys,
  policy, capacity, capacity_frac, hits, misses, hit_ratio, miss_ratio,
  metadata_bytes_peak, metadata_bytes_per_line, runtime_s, accesses_per_s
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cache_eval import registry  # noqa: E402
from cache_eval.traces import describe, list_traces, load_trace  # noqa: E402

DEFAULT_FRACS = [0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5]
METADATA_SAMPLES = 64  # metadata is sampled this many times per run; the peak is kept


def simulate(policy, trace) -> dict:
    policy.prepare(trace)
    n = len(trace)
    every = max(1, n // METADATA_SAMPLES)
    hits, peak = 0, 0
    access = policy.access
    t0 = time.perf_counter()
    for i, key in enumerate(trace):
        if access(key):
            hits += 1
        if i % every == 0:
            peak = max(peak, policy.metadata_bytes())
    dt = time.perf_counter() - t0
    peak = max(peak, policy.metadata_bytes())
    return dict(hits=hits, misses=n - hits, runtime_s=dt, metadata_bytes_peak=peak)


def run_trace(path, policies, capacities, fracs, sim_paths):
    """One worker job: load a trace once, run all policies x capacities on it."""
    registry.add_sim_paths(sim_paths)
    trace = load_trace(path)
    info = describe(path, trace)
    uniq = info["unique_keys"]
    if capacities:
        caps = [(c, c / uniq) for c in capacities]
    else:
        caps = sorted({(max(1, round(f * uniq)), f) for f in fracs})
    rows = []
    for name, spec in policies.items():
        for cap, frac in caps:
            try:
                pol = registry.make_policy(name, cap, spec)
                r = simulate(pol, trace)
                err = ""
            except Exception as e:  # keep the batch alive; record the failure
                r = dict(hits=float("nan"), misses=float("nan"), runtime_s=float("nan"),
                         metadata_bytes_peak=float("nan"))
                err = f"{type(e).__name__}: {e}"
            n = info["length"]
            md = r["metadata_bytes_peak"]
            rows.append({
                **info,
                "policy": name,
                "capacity": cap,
                "capacity_frac": round(frac, 6),
                **r,
                "hit_ratio": r["hits"] / n if n else float("nan"),
                "miss_ratio": r["misses"] / n if n else float("nan"),
                "metadata_bytes_peak": md if md is None or md >= 0 else float("nan"),
                "metadata_bytes_per_line": (md / cap) if md is not None and md >= 0 else float("nan"),
                "accesses_per_s": n / r["runtime_s"] if r["runtime_s"] else float("nan"),
                "error": err,
            })
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--traces", required=True, help="trace file or directory (searched recursively)")
    ap.add_argument("--policies", nargs="+", default=["LRU", "OPT"],
                    help="names, or NAME=module.path:ClassName for external classes")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--capacities", nargs="+", type=int, help="absolute capacities (lines)")
    g.add_argument("--fractions", nargs="+", type=float, default=DEFAULT_FRACS,
                   help="capacities as a fraction of each trace's unique keys (default)")
    ap.add_argument("--sim-path", nargs="*", default=[], help="folders to add to the import path")
    ap.add_argument("--out", default="results/results.csv")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    a = ap.parse_args()

    traces = list_traces(a.traces)
    traces = [t for t in traces if not t.name.endswith(".json")]
    if not traces:
        sys.exit(f"no traces found under {a.traces}")
    policies = registry.parse_policy_args(a.policies)
    print(f"{len(traces)} traces x {len(policies)} policies x "
          f"{len(a.capacities or a.fractions)} capacities, {a.workers} workers")

    rows, t0 = [], time.time()
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(run_trace, t, policies, a.capacities, a.fractions, a.sim_path): t for t in traces}
        for i, f in enumerate(as_completed(futs), 1):
            rows.extend(f.result())
            print(f"  [{i}/{len(traces)}] {futs[f].name}")

    df = pd.DataFrame(rows).sort_values(["pattern", "zipf_alpha", "trace", "policy", "capacity"])
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    bad = df[df["error"] != ""]
    print(f"wrote {len(df)} rows to {out} in {time.time() - t0:.1f}s")
    if len(bad):
        print(f"WARNING: {len(bad)} runs failed -- see the 'error' column:")
        print(bad[["trace", "policy", "capacity", "error"]].drop_duplicates("error").to_string(index=False))


if __name__ == "__main__":
    main()
