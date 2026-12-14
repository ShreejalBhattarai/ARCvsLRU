"""
Trace loading, skew metadata and an alpha estimator.

Accepted trace formats (one access per line):
    *.txt / *.trace / no extension  -> one key per line; '#' starts a comment;
                                       if a line has several fields the LAST one
                                       is the key (handles "R 0x7ffd..." style)
    *.csv                            -> column 'key', 'address', 'addr', 'page'
                                       or 'block' if present, else the first column

Skew (Zipf alpha) for a trace is found, in order, from:
    1. a sidecar JSON next to it: <trace>.json with {"zipf_alpha": 0.9, ...}
    2. the filename: '..._a0.90_...', '...alpha0.9...', '...zipf0.9...'
    3. otherwise NaN (the trace still appears in capacity plots).
An estimated alpha (least-squares slope of log frequency vs log rank) is
always recorded as well, so traces with no label can still be placed on a
skew axis and labelled ones can be sanity-checked.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

TRACE_EXTS = {".txt", ".trace", ".csv", ".log", ""}
_ALPHA_RE = re.compile(r"(?:^|[_\-.])(?:a|alpha|zipf)(\d+(?:\.\d+)?)(?=[_\-.]|$)", re.I)
_KEY_COLS = ("key", "address", "addr", "page", "block", "lba")


def list_traces(directory: str | Path) -> list[Path]:
    d = Path(directory)
    if d.is_file():
        return [d]
    return sorted(
        p for p in d.rglob("*")
        if p.is_file() and p.suffix.lower() in TRACE_EXTS and not p.name.startswith(".")
    )


def load_trace(path: str | Path) -> list:
    path = Path(path)
    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path, comment="#")
        cols = {c.lower(): c for c in df.columns}
        col = next((cols[c] for c in _KEY_COLS if c in cols), df.columns[0])
        return df[col].astype(str).str.strip().tolist()
    keys = []
    with open(path) as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if line:
                keys.append(line.replace(",", " ").split()[-1])
    return keys


def labelled_alpha(path: str | Path) -> float:
    path = Path(path)
    side = path.with_suffix(path.suffix + ".json")
    if not side.exists():
        side = path.with_suffix(".json")
    if side.exists() and side != path:
        try:
            meta = json.loads(side.read_text())
            for k in ("zipf_alpha", "alpha", "skew", "zipf_s"):
                if k in meta:
                    return float(meta[k])
        except (json.JSONDecodeError, ValueError):
            pass
    m = _ALPHA_RE.search(path.stem)
    return float(m.group(1)) if m else math.nan


def sidecar(path: str | Path) -> dict:
    path = Path(path)
    for side in (path.with_suffix(path.suffix + ".json"), path.with_suffix(".json")):
        if side.exists() and side != path:
            try:
                return json.loads(side.read_text())
            except json.JSONDecodeError:
                return {}
    return {}


def estimate_alpha(trace: list, top_fraction: float = 0.5) -> float:
    """Fit log(freq) = c - alpha*log(rank) over the most popular keys.

    Only the head of the distribution is fitted because the tail of a finite
    sample is flattened by keys seen once or twice. Returns 0 for a uniform
    trace and NaN if there are too few distinct keys to fit.
    """
    freq = np.array(sorted(Counter(trace).values(), reverse=True), dtype=float)
    k = max(10, int(len(freq) * top_fraction))
    freq = freq[:k]
    if len(freq) < 10:
        return math.nan
    ranks = np.arange(1, len(freq) + 1)
    slope, _ = np.polyfit(np.log(ranks), np.log(freq), 1)
    return float(max(0.0, -slope))


def describe(path: str | Path, trace: list) -> dict:
    meta = sidecar(path)
    return {
        "trace": Path(path).name,
        "pattern": meta.get("pattern", "zipf" if not math.isnan(labelled_alpha(path)) else "unknown"),
        "zipf_alpha": labelled_alpha(path),
        "alpha_est": round(estimate_alpha(trace), 3),
        "length": len(trace),
        "unique_keys": len(set(trace)),
    }
