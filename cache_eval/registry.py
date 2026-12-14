"""
Policy registry -- THE ONE FILE TO EDIT when teammates' code lands.

The pipeline looks policies up by name here. Three ways to add one:

1. Built-in baselines are registered below (LRU, OPT, FIFO).

2. From the command line, without editing anything:
       --policy ARC=prince_algos.arc:ARCCache
   means "import class ARCCache from module prince_algos.arc and call it ARC".
   Use --sim-path to put the shared folder (e.g. Niranjan's simulator) on the
   import path first.

3. Permanently, by adding a line to EXTERNAL below, e.g.
       "ARC":  "prince_algos.arc:ARCCache",
       "SHiP": "rizwan_algos.ship:SHiP",

If a teammate's class uses different method names (say get()/put() or
request(), or a `size=` constructor argument), the Adapter wraps it so it
still looks like cache_eval.policies.Policy. Adjust Adapter, not the runner.
"""
from __future__ import annotations

import importlib
import inspect
import sys
from pathlib import Path

from .arc import ARC
from .policies import FIFO, LRU, OPT, Policy

BUILTIN = {"LRU": LRU, "OPT": OPT, "FIFO": FIFO, "ARC": ARC}

# name -> "module.path:ClassName". Fill in as the team merges algorithms.
EXTERNAL: dict[str, str] = {
    # "LIRS":      "prince.lirs:LIRS",
    # "CLOCK-Pro": "prince.clockpro:ClockPro",
    # "SRRIP":     "rizwan.rrip:SRRIP",
    # "DRRIP":     "rizwan.rrip:DRRIP",
    # "SHiP":      "rizwan.ship:SHiP",
}


class Adapter(Policy):
    """Wraps a foreign cache class so it speaks the Policy interface."""

    ACCESS_NAMES = ("access", "request", "lookup", "reference", "get")

    def __init__(self, cls, name: str, capacity: int):
        super().__init__(capacity)
        self.name = name
        self._obj = self._construct(cls, capacity)
        self._access = next(
            (getattr(self._obj, m) for m in self.ACCESS_NAMES if hasattr(self._obj, m)),
            None,
        )
        if self._access is None:
            raise TypeError(f"{cls.__name__} has none of {self.ACCESS_NAMES}")

    @staticmethod
    def _construct(cls, capacity):
        try:
            params = inspect.signature(cls).parameters
        except (TypeError, ValueError):
            params = {}
        for kw in ("capacity", "size", "cache_size", "c", "n"):
            if kw in params:
                return cls(**{kw: capacity})
        return cls(capacity)

    def prepare(self, trace):
        for m in ("prepare", "set_trace", "load_trace"):
            if hasattr(self._obj, m):
                getattr(self._obj, m)(trace)
                return

    def access(self, key):
        r = self._access(key)
        # Accept bool, or a (hit, ...) tuple, or a string like "hit"/"miss".
        if isinstance(r, tuple):
            r = r[0]
        if isinstance(r, str):
            return r.lower().startswith("h")
        return bool(r)

    def metadata_bytes(self):
        for m in ("metadata_bytes", "metadata_overhead", "overhead_bytes"):
            if hasattr(self._obj, m):
                return int(getattr(self._obj, m)())
        return -1  # unknown -> plotted as missing, never as zero

    def contents(self):
        for m in ("contents", "keys", "resident"):
            if hasattr(self._obj, m):
                return list(getattr(self._obj, m)())
        return []


def add_sim_paths(paths):
    for p in paths or []:
        p = str(Path(p).expanduser().resolve())
        if p not in sys.path:
            sys.path.insert(0, p)


def _import(spec: str):
    mod, _, cls = spec.partition(":")
    if not cls:
        raise ValueError(f"policy spec {spec!r} must look like module.path:ClassName")
    return getattr(importlib.import_module(mod), cls)


def parse_policy_args(items):
    """['LRU', 'ARC=prince.arc:ARC'] -> {'LRU': None, 'ARC': 'prince.arc:ARC'}"""
    out = {}
    for it in items:
        name, eq, spec = it.partition("=")
        out[name.strip()] = spec.strip() if eq else None
    return out


def make_policy(name: str, capacity: int, spec: str | None = None) -> Policy:
    spec = spec or EXTERNAL.get(name)
    if spec is None:
        if name not in BUILTIN:
            raise KeyError(
                f"Unknown policy {name!r}. Built-ins: {sorted(BUILTIN)}; "
                f"or pass NAME=module:Class, or add it to EXTERNAL in registry.py"
            )
        return BUILTIN[name](capacity)
    cls = _import(spec)
    if inspect.isclass(cls) and issubclass(cls, Policy):
        p = cls(capacity)
        p.name = name
        return p
    return Adapter(cls, name, capacity)
