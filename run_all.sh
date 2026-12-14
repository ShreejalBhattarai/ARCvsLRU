#!/usr/bin/env bash
# Full pipeline: verify -> generate stand-in traces -> batch run -> plot.
set -euo pipefail
cd "$(dirname "$0")"
python3 verify.py
python3 generate_traces.py --out traces --patterns zipf loop scan
python3 run_experiments.py --traces traces --sim-path examples \
    --policies LRU ARC OPT FIFO RANDOM=random_cache:RandomCache
python3 plot_results.py --pdf --compare ARC LRU
