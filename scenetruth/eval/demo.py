"""30-second offline demo: 5 tasks answered by the cached local VLM, including one wrong."""
from __future__ import annotations

import os
import time
from pathlib import Path

from .adapters import LocalVLMAdapter
from .cache import DiskCache
from .runner import evaluate_one, load_tasks


def run_demo(run_dir: str | Path, cache_dir: str | Path | None = None, adapter=None,
             n: int = 5, pool: int = 16, out=print, score_all: bool = False) -> list[dict]:
    """Answers come from the cache first, the local model otherwise (HF offline, no network).
    The shown set is the first n tasks, with the last swapped for the first wrong answer in
    the pool when none of them is wrong: one failure is always on screen, and is labelled.
    score_all answers every pool task and prints the accuracy over all of them."""
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    t0 = time.time()
    run = Path(run_dir)
    tasks = load_tasks(run)[:pool]
    ad = adapter or LocalVLMAdapter()
    cache = DiskCache(cache_dir or run.parent / "cache")
    rows = []
    for t in tasks:
        rows.append((t, evaluate_one(ad, t, cache)))
        if not score_all and len(rows) >= n and any(not r["correct"] and r["status"] in ("ok", "unparsed")
                                  for _, r in rows):
            break
    shown = rows[:n]
    if not any(not r["correct"] for _, r in shown):
        wrong = [x for x in rows[n:] if not x[1]["correct"] and x[1]["status"] != "skipped"]
        if wrong:
            shown = shown[:-1] + [wrong[0]]
    out(f"SceneTruth demo | model={ad.name} ({getattr(ad, 'version', '')}) | offline")
    for t, r in shown:
        mark = "OK   " if r["correct"] else "WRONG"
        out(f"[{mark}] {t.family} d={t.difficulty} {t.question!r} "
            f"truth={t.answer} model={r['pred']} {'(cached)' if r['cached'] else ''}")
    out(f"{sum(not r['correct'] for _, r in shown)} wrong of {len(shown)} | "
        f"{time.time() - t0:.1f}s")
    if score_all:
        ok = sum(r["correct"] for _, r in rows)
        out(f"ACCURACY model={ad.name} {ok}/{len(rows)} = {100 * ok / max(len(rows), 1):.1f}% "
            f"on all {len(rows)} demo tasks")
    return [r for _, r in shown]
