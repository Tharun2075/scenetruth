"""Break-point search: per family x model, binary search the difficulty dial (1..MAX_DIFFICULTY) with
fresh tasks generated for each probe (distinct probe seed, so no overlap with the eval run).
Every probe answer goes through evaluate_one + the disk cache, so a re-run is free."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from ..core import MAX_DIFFICULTY
from ..factory import build, write_files
from .breakpoints import binary_search_breakpoint
from .cache import DiskCache
from .runner import LIMITS, _DEFAULT, evaluate_one

PROBE_SEED = 9042


def probe_tasks(family: str, difficulty: int, k: int, probe_dir: Path, seed: int = PROBE_SEED):
    """k fresh tasks at one dial setting; images written under probe_dir, paths absolute."""
    probe_dir.mkdir(parents=True, exist_ok=True)
    (probe_dir / "images").mkdir(exist_ok=True)
    (probe_dir / "masks").mkdir(exist_ok=True)
    out = []
    for i in range(k):
        b = build(family, seed, difficulty * 100_000 + i, difficulty)
        if not (probe_dir / b.task.image_path).exists():
            write_files(probe_dir, b)
        out.append(replace(b.task, image_path=str((probe_dir / b.task.image_path).resolve())))
    return out


def search_one(adapter, family: str, cache: DiskCache, probe_dir: Path, k: int = 20,
               lo: int = 1, hi: int | None = None, thr: float = 0.5, offline: bool = False,
               seed: int = PROBE_SEED, sweep: list[int] | None = None, upto: int = 10) -> dict:
    """Returns {family, model, breakpoint, probes: {d: [correct, n]}}. Error/skip rows are
    left out of n; a probe with n == 0 counts as accuracy 1.0 (no evidence of a break).
    The search runs over the family's real levels up to `upto` (gauge has no d9/d10), probes in parallel."""
    probes: dict[int, list[int]] = {}
    rows_all: list[dict] = []

    def accuracy_at(d: int) -> float:
        if d not in probes:
            tasks = probe_tasks(family, d, k, probe_dir, seed)
            workers = LIMITS.get(getattr(adapter, "kind", adapter.name), _DEFAULT)[0]
            with ThreadPoolExecutor(workers) as ex:
                rows = list(ex.map(lambda t: evaluate_one(adapter, t, cache, None, offline), tasks))
            rows_all.extend(rows)
            ok = [r for r in rows if r["status"] in ("ok", "unparsed")]
            probes[d] = [sum(int(r["correct"]) for r in ok), len(ok)]
        c, n = probes[d]
        return c / n if n else 1.0

    from ..families import levels
    lv = [d for d in levels(family, upto) if lo <= d <= (hi or upto)]
    for d in sweep or []:  # optional full sweep: probe these levels too (binary search reuses them)
        if d in lv:
            accuracy_at(d)
    i = binary_search_breakpoint(lambda j: accuracy_at(lv[j]), 0, len(lv) - 1, thr)
    bp = None if i is None else lv[i]
    return {"family": family, "model": adapter.name, "version": getattr(adapter, "version", ""),
            "breakpoint": bp, "probes": {d: probes[d] for d in sorted(probes)},
            "rows": rows_all}


def run_search(adapters: list, families: list[str], out_dir: str | Path,
               cache_dir: str | Path, k: int = 20, offline: bool = False,
               sweep: list[int] | None = None, upto: int = 10) -> list[dict]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cache = DiskCache(cache_dir)
    jobs = [(ad, fam) for ad in adapters for fam in families]
    with ThreadPoolExecutor(len(families)) as ex:  # families in parallel; each probe is parallel too
        res = list(ex.map(lambda j: search_one(j[0], j[1], cache, out / "probe", k=k, offline=offline,
                                               sweep=sweep, upto=upto), jobs))
    with open(out / "breaksearch.jsonl", "w") as f:
        for r in res:
            f.write(json.dumps({k_: v for k_, v in r.items() if k_ != "rows"}) + "\n")
    (out / "breaksearch.md").write_text(search_md(res))
    return res


def search_md(res: list[dict]) -> str:
    """Break-point (first dial with accuracy < 50%) plus every probed bin as c/n."""
    lines = [f"# Break-point search (binary search over each family's difficulty dial, top = max(LEVELS) per family; fresh probe tasks)", "",
             "| model | family | break-point | probed bins (correct/n) |", "|---|---|---|---|"]
    for r in res:
        bins = ", ".join(f"d{d}: {c}/{n}" for d, (c, n) in sorted(r["probes"].items()))
        top = max(r["probes"]) if r["probes"] else "?"
        bp = r["breakpoint"] if r["breakpoint"] is not None else f">{top}"
        lines.append(f"| {r['model']} | {r['family']} | {bp} | {bins} |")
    return "\n".join(lines) + "\n"
