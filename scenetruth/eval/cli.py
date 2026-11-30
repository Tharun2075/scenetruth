"""`scenetruth eval` / `scenetruth demo` entry points (core's CLI can delegate to main())."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .adapters import make_adapters
from .breakpoints import write_reports
from .demo import run_demo
from .runner import load_tasks, run_eval
from .search import run_search
from ..core import resolve_families


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="scenetruth")
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("eval")
    e.add_argument("--run", required=True, help="run dir containing tasks.jsonl")
    e.add_argument("--models", default="claude,gemini,local,random")
    e.add_argument("--limit", type=int, default=None)
    e.add_argument("--cache", default=None)
    e.add_argument("--reports", default=None, help="default <run>/reports")
    e.add_argument("--offline", action="store_true", help="only answer from cache")
    e.add_argument("--sample", type=int, default=None,
                   help="stratified sample of N tasks (equal per family x difficulty cell)")
    e.add_argument("--out", default=None, help="results dir (default <run>/eval)")
    e.add_argument("--levels", default=None, help="comma list of difficulty levels to keep, e.g. 12,14")
    e.add_argument("--families", default=None, help="comma list of family names to keep")
    e.add_argument("--task-ids", default=None, help="file with one task_id per line; keep only those")
    d = sub.add_parser("demo")
    d.add_argument("--run", required=True)
    d.add_argument("--cache", default=None)
    d.add_argument("--model", default="local", choices=["local", "cpu", "random"],
                   help="local = cached/local VLM; cpu = SmolVLM on CPU (Docker); random = keyless baseline")
    d.add_argument("--all", action="store_true", help="answer every task (--pool) and print accuracy")
    d.add_argument("--pool", type=int, default=16)
    b = sub.add_parser("breaksearch", help="binary-search the difficulty break-point")
    b.add_argument("--models", default="random")
    b.add_argument("--sweep", default="", help="comma list of levels to probe in full besides the binary search")
    b.add_argument("--families", default="hmi", help="legacy | hmi | all | comma list")
    b.add_argument("--k", type=int, default=20, help="fresh tasks per probe")
    b.add_argument("--out", default="out/breaksearch")
    b.add_argument("--cache", default="out/cache")
    b.add_argument("--offline", action="store_true")
    b.add_argument("--upto", type=int, default=10, help="top level searched (14 = include the hard d11..d14)")
    a = p.parse_args(argv)
    if a.cmd == "breaksearch":
        ads = make_adapters(a.models.split(","))
        res = run_search(ads, resolve_families(a.families), a.out, a.cache, k=a.k, offline=a.offline,
                         sweep=[int(x) for x in a.sweep.split(",") if x], upto=a.upto)
        for r in res:
            print(f"{r['model']:24s} {r['family']:9s} bp={r['breakpoint']} {r['probes']}")
        for ad in ads:
            if hasattr(ad, "spend"):
                print(f"spend {ad.name} {ad.version} in={ad.tokens_in} out={ad.tokens_out} "
                      f"usd={ad.spend:.4f}")
        return 0
    if a.cmd == "demo":
        ad = make_adapters([a.model])[0] if a.model != "local" else None
        run_demo(a.run, a.cache, adapter=ad, pool=a.pool, score_all=a.all)
        return 0
    tasks = load_tasks(a.run)
    if getattr(a, "levels", None):
        keep = {int(x) for x in a.levels.split(",")}
        tasks = [t for t in tasks if t.difficulty in keep]
    if getattr(a, "families", None) and a.cmd == "eval":
        keepf = set(a.families.split(","))
        tasks = [t for t in tasks if t.family in keepf]
    if getattr(a, "task_ids", None):
        keepi = {x.strip() for x in open(a.task_ids) if x.strip()}
        tasks = [t for t in tasks if t.task_id in keepi]
    if a.sample:
        tasks = stratified(tasks, a.sample)
    if a.limit:
        tasks = tasks[: a.limit]
    ads = make_adapters(a.models.split(","))
    rows = run_eval(tasks, ads, a.out or Path(a.run) / "eval",
                    a.cache or Path(a.run).parent / "cache", offline=a.offline)
    write_reports(rows, a.reports or Path(a.run) / "reports")
    by = {}
    for r in rows:
        by.setdefault((r["model"], r["status"]), 0)
        by[(r["model"], r["status"])] += 1
    for (m, s), n in sorted(by.items()):
        print(f"{m:8s} {s:9s} {n}")
    for ad in ads:
        if hasattr(ad, "spend"):
            print(f"spend {ad.name} {ad.version} in={ad.tokens_in} out={ad.tokens_out} "
                  f"usd={ad.spend:.4f}")
    return 0


def stratified(tasks, n: int):
    """Deterministic: round-robin over (family, difficulty) cells in task order."""
    cells: dict = {}
    for t in tasks:
        cells.setdefault((t.family, t.difficulty), []).append(t)
    keys, out, i = sorted(cells), [], 0
    while len(out) < n and any(i < len(cells[k]) for k in keys):
        out += [cells[k][i] for k in keys if i < len(cells[k])][: n - len(out)]
        i += 1
    return out


if __name__ == "__main__":
    sys.exit(main())
