#!/usr/bin/env python3
"""
Generate synthetic traces so the pipeline can run before Prince's datasets land.

Each trace gets a sidecar JSON with its exact parameters (pattern, alpha, seed,
...), which the runner reads, so every result row can be traced back to how
its input was made.

Patterns
  zipf   key k (rank 1..N) drawn with P(k) ~ 1 / k^alpha; alpha=0 is uniform.
         Ranks are shuffled onto key ids so "popular" != "small number".
  loop   cyclic sweep over N keys (the LRU thrashing case when N > capacity)
  scan   Zipf background with a one-time sequential scan of fresh keys
         inserted every `scan_every` accesses (the LRU scan-pollution case)

Examples
  python generate_traces.py --out traces/                       # default Zipf sweep
  python generate_traces.py --out traces/ --alphas 0 0.5 1.0 1.5 --length 200000
  python generate_traces.py --out traces/ --patterns zipf loop scan
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


def zipf_trace(n_keys, length, alpha, rng):
    ranks = np.arange(1, n_keys + 1, dtype=float)
    p = ranks ** (-alpha)
    p /= p.sum()
    draws = rng.choice(n_keys, size=length, p=p)
    perm = rng.permutation(n_keys)          # rank -> key id
    return perm[draws]


def loop_trace(n_keys, length):
    return np.arange(length) % n_keys


def scan_trace(n_keys, length, alpha, rng, scan_len, scan_every):
    base = zipf_trace(n_keys, length, alpha, rng)
    out, fresh, i = [], n_keys, 0
    while i < length:
        chunk = base[i:i + scan_every]
        out.extend(chunk.tolist())
        out.extend(range(fresh, fresh + scan_len))   # never-reused keys
        fresh += scan_len
        i += scan_every
    return np.array(out[:length])


def write(path: Path, keys, meta):
    path.write_text("\n".join(map(str, keys.tolist())) + "\n")
    path.with_suffix(path.suffix + ".json").write_text(json.dumps(meta, indent=2))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="traces")
    ap.add_argument("--patterns", nargs="+", default=["zipf"], choices=["zipf", "loop", "scan"])
    ap.add_argument("--alphas", nargs="+", type=float, default=[0.0, 0.4, 0.6, 0.8, 0.9, 1.0, 1.2])
    ap.add_argument("--n-keys", type=int, default=5000, help="distinct keys (footprint)")
    ap.add_argument("--length", type=int, default=100_000, help="accesses per trace")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--scan-len", type=int, default=2000)
    ap.add_argument("--scan-every", type=int, default=10_000)
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    made = 0
    for pat in a.patterns:
        if pat == "loop":
            keys = loop_trace(a.n_keys, a.length)
            name = f"loop_n{a.n_keys}_len{a.length}.txt"
            write(out / name, keys, dict(pattern="loop", n_keys=a.n_keys, length=a.length))
            made += 1
            continue
        for alpha in a.alphas:
            rng = np.random.default_rng(a.seed)
            if pat == "zipf":
                keys = zipf_trace(a.n_keys, a.length, alpha, rng)
                name = f"zipf_a{alpha:.2f}_n{a.n_keys}_len{a.length}_seed{a.seed}.txt"
                meta = dict(pattern="zipf", zipf_alpha=alpha, n_keys=a.n_keys, length=a.length, seed=a.seed)
            else:
                keys = scan_trace(a.n_keys, a.length, alpha, rng, a.scan_len, a.scan_every)
                name = f"scan_a{alpha:.2f}_n{a.n_keys}_len{a.length}_seed{a.seed}.txt"
                meta = dict(pattern="scan", zipf_alpha=alpha, n_keys=a.n_keys, length=a.length,
                            seed=a.seed, scan_len=a.scan_len, scan_every=a.scan_every)
            write(out / name, keys, meta)
            made += 1
    print(f"wrote {made} traces to {out}/")


if __name__ == "__main__":
    main()
