# Cache-replacement evaluation pipeline

**HON CS 3358, performance evaluation part (Shreejal Bhattarai)**

This pipeline runs every replacement policy over a folder of trace files at a range of cache sizes, saves the results in one tidy CSV file, and draws the evaluation figures. It measures:

- **hit ratio** and **miss ratio**, plotted against cache capacity and against Zipfian skew (α)
- **metadata overhead**: the replacement policy's own bookkeeping, in bytes, plotted against capacity and against skew
- for context: how close each policy gets to Belady OPT, throughput in accesses per second, and the best policy for each trace and cache size

It works today with the baselines (LRU, OPT, FIFO, plus an example RANDOM). When Prince's and Rizwan's algorithms or Prince's datasets are ready, you only change the command line. The runner, plotter and verification scripts stay the same.

## Quick start

```bash
pip install -r requirements.txt
python verify.py                     # 1. check correctness on hand-simulated traces
python generate_traces.py --out traces --patterns zipf loop scan   # 2. stand-in datasets
python run_experiments.py --traces traces --policies LRU OPT FIFO  # 3. batch-run
python plot_results.py --pdf         # 4. figures + tables in results/figures/
```
`./run_all.sh` runs all four steps (about 15 s on a laptop for 15 traces × 100k accesses).

## Files

| File | What it does |
|---|---|
| `cache_eval/policies.py` | The `Policy` interface (`prepare`, `access`, `metadata_bytes`, `contents`), LRU, FIFO and OPT, and the metadata cost model |
| `cache_eval/arc.py` | **ARC** (Megiddo & Modha 2003), written to follow the paper's Figure 4 case by case |
| `cache_eval/registry.py` | **The only file to edit when teammates' code lands.** It finds a policy by name and wraps classes that use other method names |
| `cache_eval/traces.py` | Trace loader (txt, csv, "R 0xADDR" style), skew labels, and the α estimator |
| `generate_traces.py` | Synthetic Zipf, loop and scan traces, each with a JSON sidecar that records its parameters |
| `run_experiments.py` | Batch runner: every trace × policy × capacity, run in parallel, written to `results/results.csv` |
| `plot_results.py` | Builds the 8 figures, `summary_hit_ratio.csv` and `winners.csv` |
| `verify.py` | Correctness checks plus step-by-step tables for manual simulation |
| `examples/random_cache.py` | Template for a "foreign" class (uses `size=` and `request()`), which shows how the adapter works |

## ARC vs LRU (first advanced policy)

```bash
python run_experiments.py --traces traces --policies LRU ARC OPT --out results/arc_vs_lru.csv
python plot_results.py --results results/arc_vs_lru.csv --out results/figures_arc_vs_lru --compare ARC LRU
```
`verify.py` checks ARC against an 11-step trace worked out by hand (`4 3 2 2 4 3 1 4 5 3 2`, capacity 2). That trace drives ARC through every case of the paper's pseudocode, and the full table is in `verification/steps.md`. The script also checks ARC's invariants after every access on 300 random traces, and checks that ARC never beats OPT.

Results (360 runs):
- **Zipf:** ARC beats LRU by up to **12.3 percentage points**, most at α = 0.8–1.0 with small caches. At α = 0.9 and a cache of 0.5% of the keys, ARC gets 76% of OPT's hits against LRU's 43%.
- **Scans:** ARC's advantage reaches **+16.2 points** at a cache of 20% of the keys. Keeping once-seen pages in T1 protects the frequently used pages in T2.
- **Never worse:** ARC was never more than 0.1 point behind LRU on any run, and it ties on uniform traces, where no policy can learn anything.
- **Loops:** ARC gets 0%, the same as LRU, because a loop larger than 2c never produces ghost hits. This case needs LIRS or DRRIP.
- **Cost:** about 40 bytes of metadata per line against LRU's 16 (2.5×), because the ghost lists fill to c entries.

## Plugging in the team's code

**Niranjan's simulator, or Prince's and Rizwan's algorithms.** Point `--sim-path` at the shared folder and name each class as `NAME=module:Class`:

```bash
python run_experiments.py --traces ../Prince/datasets --sim-path ../Niranjan ../Prince ../Rizwan \
    --policies LRU OPT ARC=arc:ARC LIRS=lirs:LIRS CLOCK-Pro=clockpro:ClockPro \
               SRRIP=rrip:SRRIP DRRIP=rrip:DRRIP SHiP=ship:SHiP
```
To avoid typing these every time, add them to `EXTERNAL` in `cache_eval/registry.py`.

A teammate's class does not have to inherit from `Policy`. The adapter accepts:
- a constructor argument named `capacity`, `size`, `cache_size`, or a positional one
- an access method named `access`, `request`, `lookup`, `reference` or `get` that returns a bool, `"hit"`/`"miss"`, or a `(hit, ...)` tuple
- an optional `metadata_bytes()`. **Ask each teammate to add this.** If a class doesn't have it, its metadata shows as *missing* in the plots, never as zero.

If Niranjan's simulator uses LRU and OPT classes of its own, run them next to ours as a cross-check, for example `LRU-N=niranjan_sim:LRU`. The hit counts should be identical.

**Prince's datasets.** Put them in a folder and pass it with `--traces`. Skew is read from a sidecar `<trace>.json` with `{"zipf_alpha": 0.9}`, or from the filename (`_a0.90_`, `alpha0.9`, `zipf0.9`). The runner also *estimates* α from every trace, so unlabelled or real traces can still be placed on the skew axis. On the stand-in traces the estimate lands within 0.05 of the true α for 0.4 ≤ α ≤ 1.2. A uniform trace reads about 0.1 because of sampling noise.

## Metadata cost model

Only the state the replacement policy adds is counted. The hash table or tag array is needed by every policy, so it is left out. Software sizes assume 64-bit words (pointer, key and counter are 8 bytes each). The peak is sampled 64 times per run.

| Policy | Counted | Bytes / line |
|---|---|---|
| FIFO | queue link | 8 |
| LRU | doubly linked recency list (2 pointers) | 16 |
| OPT | next-use index + heap slot; the future oracle is **not** counted | 16 |
| RANDOM | nothing | 0 |
| ARC / LIRS (to add) | resident entries + ghost entries (key + 2 pointers each) | varies with workload |
| SRRIP / DRRIP (to add) | 2-bit RRPV per line (+ PSEL counter for DRRIP) | 0.25 |
| SHiP (to add) | RRPV + signature per line + SHCT table | small, fixed |

Metadata is the one figure where the policies will really differ by workload. ARC's ghost lists and LIRS's non-resident HIR entries grow and shrink with the access pattern.

## Experimental record

| Step | Command | What it shows |
|---|---|---|
| 1. Verify | `python verify.py` | Silberschatz reference string with 3 frames gives FIFO 15, LRU 12, OPT 9 faults ✔. Belady's anomaly (FIFO, 9 faults with 3 frames vs 10 with 4) ✔. OPT matches a brute-force OPT on 300 random traces ✔. No policy beats OPT ✔. LRU stack property holds ✔. Step tables are in `verification/steps.md` |
| 2. Generate | `python generate_traces.py --out traces --patterns zipf loop scan` | 7 Zipf traces (α = 0, 0.4, 0.6, 0.8, 0.9, 1.0, 1.2), 7 scan-polluted traces and 1 loop trace. Each has 5,000 keys, 100k accesses and seed 42 |
| 3. Run | `python run_experiments.py --traces traces --policies LRU OPT FIFO RANDOM=random_cache:RandomCache --sim-path examples` | 480 runs at 8 cache sizes (0.5 % to 50 % of footprint) |
| 4. Plot | `python plot_results.py --pdf` | `results/figures/*.png` and `*.pdf` |

### First observations from the baselines (worth putting in the paper)

- **Skew matters more than anything else.** At a cache holding 2 % of the keys, LRU's hit ratio rises from about 2 % (uniform) to about 66 % (α = 1.2).
- **LRU is far from optimal when skew is low.** At α ≤ 0.6, LRU reaches only 6–25 % of OPT's hit ratio at small cache sizes. This is the room ARC, LIRS and the RRIP family should win back.
- **FIFO and RANDOM come out almost identical on Zipf traces.** That is what theory predicts under the independent reference model, so it doubles as a sanity check on the simulator.
- **The loop trace shows thrashing.** When the loop is larger than the cache, LRU and FIFO get 0 % hits at every size tested, while RANDOM gets about 20 % at a cache of half the loop size. DRRIP's BRRIP mode and LIRS are designed for exactly this case.

## Next steps

1. Get Niranjan's simulator path and cross-check its LRU and OPT against ours with `verify.py --policy`.
2. Ask Prince and Rizwan to add `metadata_bytes()` to each class, following the cost model above.
3. Drop in Prince's datasets, register the six algorithms, and re-run steps 3 and 4.
4. Use `winners.csv` and `pct_of_opt_vs_skew` to write the "which policy to use when" section.
