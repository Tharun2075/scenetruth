"""`scenetruth eval` / `scenetruth demo` entry points (core's CLI can delegate to main())."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .adapters import make_adapters
from .breakpoints import write_reports
from .demo import run_demo
from .runner import load_tasks, run_eval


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
    d = sub.add_parser("demo")
    d.add_argument("--run", required=True)
    d.add_argument("--cache", default=None)
    a = p.parse_args(argv)
    if a.cmd == "demo":
        run_demo(a.run, a.cache)
        return 0
    tasks = load_tasks(a.run)
    if a.limit:
        tasks = tasks[: a.limit]
    rows = run_eval(tasks, make_adapters(a.models.split(",")), Path(a.run) / "eval",
                    a.cache or Path(a.run).parent / "cache", offline=a.offline)
    write_reports(rows, a.reports or Path(a.run) / "reports")
    by = {}
    for r in rows:
        by.setdefault((r["model"], r["status"]), 0)
        by[(r["model"], r["status"])] += 1
    for (m, s), n in sorted(by.items()):
        print(f"{m:8s} {s:9s} {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
