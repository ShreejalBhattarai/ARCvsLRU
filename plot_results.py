#!/usr/bin/env python3
"""
Turn results.csv into the evaluation figures and summary tables.

  python plot_results.py --results results/results.csv --out results/figures

Figures (PNG, plus PDF for the paper with --pdf)
  hit_ratio_vs_capacity    one panel per Zipf alpha, x = cache size / footprint
  miss_ratio_vs_capacity   same layout
  metadata_vs_capacity     peak replacement metadata (bytes) vs cache lines
  hit_ratio_vs_skew        one panel per cache size, x = Zipf alpha
  miss_ratio_vs_skew       same layout
  metadata_vs_skew         metadata per cache line vs alpha
  pct_of_opt_vs_skew       hit ratio as % of Belady OPT (only if OPT was run)
  other_patterns_hit_ratio non-Zipf traces (loop, scan, real traces), one panel each
Tables
  summary_hit_ratio.csv    alpha x capacity rows, one column per policy
  winners.csv              best non-OPT policy for every (trace, capacity)
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter, PercentFormatter  # noqa: E402

# Colour follows the policy, never its position in a given plot, so the same
# algorithm keeps the same colour in every figure of the paper. OPT and FIFO are
# reference lines in neutral greys; the six advanced algorithms get the
# validated categorical slots in a fixed order.
STYLE = {
    "OPT":       dict(color="#4a4a4a", ls="--", marker="",  lw=1.6),
    "FIFO":      dict(color="#9c9c9c", ls=":",  marker="x", lw=1.6),
    "LRU":       dict(color="#257de0", ls="-",  marker="o", lw=2.0),
    "ARC":       dict(color="#f47230", ls="-",  marker="s", lw=2.0),
    "LIRS":      dict(color="#00b894", ls="-",  marker="^", lw=2.0),
    "CLOCK-Pro": dict(color="#f2a600", ls="-",  marker="D", lw=2.0),
    "SRRIP":     dict(color="#ee7fac", ls="-",  marker="v", lw=2.0),
    "DRRIP":     dict(color="#008a17", ls="-",  marker="P", lw=2.0),
    "SHiP":      dict(color="#6a4ce2", ls="-",  marker="*", lw=2.0),
}
EXTRA = dict(color="#ec4647", ls="-", marker="h", lw=2.0)
ORDER = list(STYLE)
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9,
    "axes.edgecolor": "#bdbdbd", "axes.labelcolor": TEXT, "text.color": TEXT,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "savefig.dpi": 160, "lines.markersize": 5,
})

LABEL = {
    "hit_ratio": "Hit ratio", "miss_ratio": "Miss ratio",
    "metadata_bytes_peak": "Peak metadata (bytes)",
    "metadata_bytes_per_line": "Metadata / line (bytes)",
    "pct_of_opt": "Hit ratio as % of OPT",
}


def style(p):
    return STYLE.get(p, EXTRA)


def policies_in(df):
    ps = list(df["policy"].unique())
    return sorted(ps, key=lambda p: (ORDER.index(p) if p in ORDER else 99, p))


def grid_for(n):
    cols = min(4, n)
    return math.ceil(n / cols), cols


def finish(fig, axes_used, path, note=None, pdf=False):
    handles, labels = {}, []
    for ax in axes_used:
        for h, l in zip(*ax.get_legend_handles_labels()):
            if l not in handles:
                handles[l] = h
                labels.append(l)
    if len(labels) > 1:
        h = fig.get_figheight()
        fig.legend([handles[l] for l in labels], labels, loc="upper left",
                   ncol=min(len(labels), 9), bbox_to_anchor=(0.0, 1 - 0.24 / h), handlelength=2.6,
                   borderaxespad=0.2)
    if note:
        fig.text(0.01, 0.005, note, fontsize=7.5, color=MUTED, ha="left", va="bottom")
    h = fig.get_figheight()
    fig.tight_layout(rect=(0, (0.25 / h) if note else 0, 1, 1 - 0.42 / h))
    fig.savefig(path.with_suffix(".png"))
    if pdf:
        fig.savefig(path.with_suffix(".pdf"))
    plt.close(fig)
    print("  ", path.with_suffix(".png").name)


def small_multiples(df, panel_col, panel_fmt, x, y, xlabel, title, path, *,
                    logx=False, logy=False, ylim=None, yfmt=None, note=None, pdf=False):
    panels = sorted(df[panel_col].dropna().unique())
    if not panels:
        return
    r, c = grid_for(len(panels))
    fig, axes = plt.subplots(r, c, figsize=(3.1 * c, 2.6 * r + 0.5), sharex=True, sharey=True, squeeze=False)
    used = []
    for ax, pv in zip(axes.flat, panels):
        sub = df[df[panel_col] == pv]
        for p in policies_in(sub):
            s = sub[sub["policy"] == p].groupby(x, as_index=False)[y].mean().dropna()
            if s.empty:
                continue
            ref = p in ("OPT", "FIFO")  # reference lines drawn on top so they stay visible
            ax.plot(s[x], s[y], label=p, zorder=4 if ref else 3, **style(p))
        ax.set_title(panel_fmt(pv), loc="left", color=TEXT)
        if logx:
            ax.set_xscale("log")
        if x == "capacity_frac":
            ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:g}%"))
            ax.xaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
        if logy:
            ax.set_yscale("log")
        if ylim:
            ax.set_ylim(*ylim)
        if yfmt:
            ax.yaxis.set_major_formatter(yfmt)
        used.append(ax)
    for ax in axes.flat[len(panels):]:
        ax.set_visible(False)
    for ax in axes[-1]:
        ax.set_xlabel(xlabel)
    for ax in axes[:, 0]:
        ax.set_ylabel(LABEL.get(y, y))
    fig.suptitle(title, x=0.01, y=1 - 0.06 / fig.get_figheight(), ha="left", va="top",
                 fontsize=11, fontweight="bold")
    finish(fig, used, path, note, pdf)


def compare_heatmaps(df, new, base, out, pdf=False):
    """Hit-ratio difference NEW - BASE in percentage points, one heatmap per workload family.

    Diverging colours: blue = NEW better, orange = BASE better, white = tie.
    """
    import numpy as np
    from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

    sub = df[df["policy"].isin([new, base]) & df["zipf_alpha"].notna()]
    if sub.empty or not {new, base} <= set(sub["policy"]):
        print(f"   (skip compare: need both {new} and {base} with labelled skew)")
        return
    piv = sub.pivot_table(index=["pattern", "zipf_alpha", "capacity_frac"], columns="policy", values="hit_ratio")
    piv["diff"] = (piv[new] - piv[base]) * 100
    fams = list(piv.index.get_level_values("pattern").unique())
    lim = max(1.0, float(np.nanmax(np.abs(piv["diff"]))))
    cmap = LinearSegmentedColormap.from_list("div", ["#f47230", "#ffffff", "#257de0"])
    norm = TwoSlopeNorm(vmin=-lim, vcenter=0, vmax=lim)
    fig, axes = plt.subplots(1, len(fams), figsize=(5.2 * len(fams), 3.9), squeeze=False)
    for ax, fam in zip(axes[0], fams):
        g = piv.loc[fam]["diff"].unstack("capacity_frac").sort_index(ascending=False)
        ax.imshow(g.values, cmap=cmap, norm=norm, aspect="auto")
        ax.set_xticks(range(g.shape[1]), [f"{c * 100:g}%" for c in g.columns])
        ax.set_yticks(range(g.shape[0]), [f"α = {v:g}" for v in g.index])
        ax.grid(False)
        for (i, j), v in np.ndenumerate(g.values):
            if not np.isnan(v):
                ax.text(j, i, f"{v:+.1f}", ha="center", va="center", fontsize=7.5, color=TEXT)
        ax.set_title(f"{fam} traces", loc="left")
        ax.set_xlabel("Cache size (% of unique keys)")
        for s in ax.spines.values():
            s.set_visible(False)
    fig.suptitle(f"{new} minus {base}: hit-ratio difference in percentage points (blue = {new} better)",
                 x=0.01, y=0.99, ha="left", va="top", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    path = out / f"compare_{new}_vs_{base}"
    fig.savefig(path.with_suffix(".png"))
    if pdf:
        fig.savefig(path.with_suffix(".pdf"))
    plt.close(fig)
    print("  ", path.with_suffix(".png").name)


def pct(v, _):
    return f"{v * 100:g}%"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", default="results/results.csv")
    ap.add_argument("--out", default="results/figures")
    ap.add_argument("--skew-capacities", nargs="*", type=float,
                    help="capacity fractions to show as panels in the vs-skew plots (default: up to 4 spread out)")
    ap.add_argument("--pdf", action="store_true", help="also save vector PDFs for the paper")
    ap.add_argument("--compare", nargs=2, metavar=("NEW", "BASE"),
                    help="also draw NEW minus BASE hit ratio (percentage points), e.g. --compare ARC LRU")
    a = ap.parse_args()

    df = pd.read_csv(a.results)
    if "error" in df:
        df = df[df["error"].fillna("") == ""]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pdf = a.pdf
    opt_note = ("OPT is offline (knows the future); its metadata excludes that oracle. "
                "Policies with zero metadata (e.g. RANDOM) cannot appear on a log axis.")

    zipf = df[(df["pattern"] == "zipf") & df["zipf_alpha"].notna()].copy()
    other = df[~df.index.isin(zipf.index)].copy()
    alpha_fmt = lambda v: f"Zipf α = {v:g}" + ("  (uniform)" if v == 0 else "")  # noqa: E731
    frac_fmt = lambda v: f"Cache = {v * 100:g}% of footprint"  # noqa: E731

    print("figures:")
    if not zipf.empty:
        common = dict(logx=True, pdf=pdf)
        small_multiples(zipf, "zipf_alpha", alpha_fmt, "capacity_frac", "hit_ratio",
                        "Cache size (% of unique keys, log scale)", "Hit ratio vs cache capacity",
                        out / "hit_ratio_vs_capacity", ylim=(0, 1), yfmt=FuncFormatter(pct), **common)
        small_multiples(zipf, "zipf_alpha", alpha_fmt, "capacity_frac", "miss_ratio",
                        "Cache size (% of unique keys, log scale)", "Miss ratio vs cache capacity",
                        out / "miss_ratio_vs_capacity", ylim=(0, 1), yfmt=FuncFormatter(pct), **common)
        small_multiples(zipf, "zipf_alpha", alpha_fmt, "capacity", "metadata_bytes_peak",
                        "Cache size (lines, log scale)", "Replacement-policy metadata vs cache capacity",
                        out / "metadata_vs_capacity", logy=True, note=opt_note, **common)

        fracs = sorted(zipf["capacity_frac"].unique())
        if a.skew_capacities:
            keep = [min(fracs, key=lambda f: abs(f - want)) for want in a.skew_capacities]
        else:
            idx = sorted({round(i * (len(fracs) - 1) / 3) for i in range(4)}) if len(fracs) > 4 else range(len(fracs))
            keep = [fracs[i] for i in idx]
        zs = zipf[zipf["capacity_frac"].isin(keep)]
        small_multiples(zs, "capacity_frac", frac_fmt, "zipf_alpha", "hit_ratio",
                        "Zipf skew α (0 = uniform)", "Hit ratio vs workload skew",
                        out / "hit_ratio_vs_skew", ylim=(0, 1), yfmt=FuncFormatter(pct), pdf=pdf)
        small_multiples(zs, "capacity_frac", frac_fmt, "zipf_alpha", "miss_ratio",
                        "Zipf skew α (0 = uniform)", "Miss ratio vs workload skew",
                        out / "miss_ratio_vs_skew", ylim=(0, 1), yfmt=FuncFormatter(pct), pdf=pdf)
        small_multiples(zs, "capacity_frac", frac_fmt, "zipf_alpha", "metadata_bytes_per_line",
                        "Zipf skew α (0 = uniform)", "Metadata per cache line vs workload skew",
                        out / "metadata_vs_skew", note=opt_note, pdf=pdf)

        if "OPT" in set(zipf["policy"]):
            opt = zipf[zipf["policy"] == "OPT"][["trace", "capacity", "hit_ratio"]].rename(
                columns={"hit_ratio": "opt_hit"})
            rel = zs.merge(opt, on=["trace", "capacity"])
            rel = rel[(rel["policy"] != "OPT") & (rel["opt_hit"] > 0)]
            rel["pct_of_opt"] = rel["hit_ratio"] / rel["opt_hit"]
            if not rel.empty:
                small_multiples(rel, "capacity_frac", frac_fmt, "zipf_alpha", "pct_of_opt",
                                "Zipf skew α (0 = uniform)", "How close each policy gets to optimal (Belady OPT = 100%)",
                                out / "pct_of_opt_vs_skew", ylim=(0, 1.02), yfmt=FuncFormatter(pct), pdf=pdf)

        tbl = zipf.pivot_table(index=["zipf_alpha", "capacity_frac", "capacity"], columns="policy",
                               values="hit_ratio", aggfunc="mean").round(4)
        tbl = tbl[[p for p in policies_in(zipf) if p in tbl.columns]]
        tbl.to_csv(out / "summary_hit_ratio.csv")

    if not other.empty:
        other["panel"] = other["pattern"].astype(str) + ": " + other["trace"].str.replace(r"\.\w+$", "", regex=True)
        small_multiples(other, "panel", lambda v: v[:42], "capacity_frac", "hit_ratio",
                        "Cache size (% of unique keys, log scale)", "Hit ratio on non-Zipf traces (loops, scans, real traces)",
                        out / "other_patterns_hit_ratio", logx=True, ylim=(0, 1), yfmt=FuncFormatter(pct), pdf=pdf)

    if a.compare:
        compare_heatmaps(df, a.compare[0], a.compare[1], out, pdf)

    cand = df[df["policy"] != "OPT"]
    if not cand.empty:
        best = cand.loc[cand.groupby(["trace", "capacity"])["hit_ratio"].idxmax(),
                        ["trace", "pattern", "zipf_alpha", "capacity", "capacity_frac", "policy", "hit_ratio"]]
        best.rename(columns={"policy": "best_policy"}).to_csv(out / "winners.csv", index=False)
    print(f"tables: {out / 'summary_hit_ratio.csv'}, {out / 'winners.csv'}")


if __name__ == "__main__":
    main()
