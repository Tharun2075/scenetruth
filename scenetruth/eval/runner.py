"""Cached, concurrent, rate-limited evaluation runner."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from .adapters import ModelSkipped
from .cache import DiskCache, cache_key, file_sha256
from ..scoring import score
from .prompt import build_prompt, parse_answer, prompt_hash
from .types import Task

# per-model (workers, min seconds between requests)
LIMITS = {"claude": (4, 0.2), "gemini": (1, 6.0), "vertex": (16, 0.0), "bedrock": (8, 0.0), "local": (1, 0.0)}
_DEFAULT = (4, 0.0)

MANIFEST_NAMES = ("tasks.jsonl", "manifest.jsonl")


def load_tasks(run_dir: str | Path) -> list[Task]:
    run = Path(run_dir)
    for n in MANIFEST_NAMES:
        p = run / n
        if p.exists():
            out = []
            for line in p.read_text().splitlines():
                if not line.strip():
                    continue
                d = json.loads(line)
                d = {k: d[k] for k in Task.__dataclass_fields__ if k in d}
                d.setdefault("choices", None)
                d.setdefault("meta", {})
                ip = Path(d["image_path"])
                if not ip.is_absolute():
                    d["image_path"] = str(run / ip)
                d["answer"] = str(d["answer"])
                out.append(Task(**d))
            return out
    raise FileNotFoundError(f"no {' or '.join(MANIFEST_NAMES)} in {run}")


class _Limiter:
    def __init__(self, gap: float):
        self.gap, self._t, self._l = gap, 0.0, threading.Lock()

    def wait(self):
        if not self.gap:
            return
        with self._l:
            now = time.monotonic()
            delay = self._t + self.gap - now
            self._t = max(now, self._t + self.gap)
        if delay > 0:
            time.sleep(delay)


_LAT_LOCK = threading.Lock()


def _log_latency(adapter, task: Task, seconds: float) -> None:
    """Optional per-call latency log (env SCENETRUTH_LATENCY_LOG), one JSON line per live call."""
    import os
    path = os.environ.get("SCENETRUTH_LATENCY_LOG")
    if not path:
        return
    with _LAT_LOCK, open(path, "a") as f:
        f.write(json.dumps({"model": adapter.name, "version": getattr(adapter, "version", ""),
                            "task_id": task.task_id, "latency_s": round(seconds, 3)}) + "\n")


def evaluate_one(adapter, task: Task, cache: DiskCache | None, limiter=None,
                 offline: bool = False) -> dict:
    prompt = build_prompt(task)
    row = {"task_id": task.task_id, "family": task.family, "difficulty": task.difficulty,
           "model": adapter.name, "version": getattr(adapter, "version", ""),
           "answer": task.answer, "pred": None, "correct": False,
           "status": "ok", "cached": False, "response": ""}
    use_cache = cache is not None and getattr(adapter, "cacheable", True)
    key = None
    if use_cache:
        key = cache_key(getattr(adapter, "kind", adapter.name), row["version"], prompt_hash(prompt),
                        file_sha256(task.image_path))
        hit = cache.get(key)
        if hit is not None and not (getattr(adapter, "reask_unparsed", False) and not offline
                                    and parse_answer(hit, task) is None):
            resp, row["cached"] = hit, True
    if not row["cached"]:
        if offline:
            row["status"] = "skipped"
            row["response"] = "offline: not cached"
            return row
        try:
            if limiter:
                limiter.wait()
            t0 = time.time()
            resp = adapter.ask(task)
            _log_latency(adapter, task, time.time() - t0)
        except ModelSkipped as e:
            row["status"], row["response"] = "skipped", str(e)
            return row
        except Exception as e:
            row["status"], row["response"] = "error", f"{type(e).__name__}: {e}"[:300]
            return row
        if use_cache:
            cache.put(key, resp, model=adapter.name, version=row["version"])
    row["response"] = resp
    row["pred"] = parse_answer(resp, task)
    row["correct"] = bool(score(task, resp))  # one scorer for all: honours meta.tolerance
    if row["pred"] is None:
        row["status"] = "unparsed"
    return row


def run_eval(tasks: list[Task], adapters: list, out_dir: str | Path,
             cache_dir: str | Path | None = None, offline: bool = False) -> list[dict]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cache = DiskCache(cache_dir or out.parent / "cache")
    rows: list[dict] = []
    for ad in adapters:
        workers, gap = LIMITS.get(getattr(ad, "kind", ad.name), _DEFAULT)
        lim = _Limiter(gap)
        with ThreadPoolExecutor(workers) as ex:
            rows += list(ex.map(lambda t: evaluate_one(ad, t, cache, lim, offline), tasks))
    with open(out / "results.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    _write_sqlite(out, rows)
    return rows


def _write_sqlite(out: Path, rows: list[dict]) -> None:
    for n in ("manifest.sqlite", "manifest.db"):
        p = out / n
        if p.exists():
            con = sqlite3.connect(p)
            con.execute("""CREATE TABLE IF NOT EXISTS eval_results(
                task_id TEXT, model TEXT, version TEXT, pred TEXT, correct INT,
                status TEXT, cached INT, PRIMARY KEY(task_id, model, version))""")
            con.executemany(
                "INSERT OR REPLACE INTO eval_results VALUES(?,?,?,?,?,?,?)",
                [(r["task_id"], r["model"], r["version"], r["pred"], int(r["correct"]),
                  r["status"], int(r["cached"])) for r in rows])
            con.commit()
            con.close()
            return
