"""Same seed, same bytes: build the set N times from scratch (parallel processes) and compare SHA-256 digests.

For each run it prints three digests over all tasks (sorted by task_id):
  png    = sha256 of every PNG file's bytes
  pixels = sha256 of every decoded RGB array (what a model sees; stable across zlib builds)
  qa     = sha256 of every task's question / answer / choices / difficulty / family
and appends them to the log. Exit 1 if any digest differs between runs.

    python scripts/determinism.py --seed 42 --n 1400 --runs 3 --log validation/determinism.log
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

QA_KEYS = ("task_id", "family", "difficulty", "question", "answer", "choices")


def digests(run: Path) -> dict:
    tasks = sorted((json.loads(line) for line in open(run / "tasks.jsonl")), key=lambda t: t["task_id"])
    png, pix, qa = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    for t in tasks:
        f = run / t["image_path"]
        png.update(f.read_bytes())
        pix.update(np.asarray(Image.open(f).convert("RGB")).tobytes())
        qa.update(json.dumps({k: t.get(k) for k in QA_KEYS}, sort_keys=True).encode())
    return {"tasks": len(tasks), "png": png.hexdigest(), "pixels": pix.hexdigest(), "qa": qa.hexdigest()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--n", type=int, default=1400)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--families", default="hmi")
    ap.add_argument("--upto", type=int, default=None, help="highest difficulty (default: the v1 dial)")
    ap.add_argument("--root", default="out/determinism")
    ap.add_argument("--log", default="validation/determinism.log")
    a = ap.parse_args()
    root = Path(a.root)
    shutil.rmtree(root, ignore_errors=True)
    lines = [f"# determinism {datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} seed={a.seed} n={a.n} "
             f"families={a.families} upto={a.upto or 'v1'} runs={a.runs} python={sys.version.split()[0]} platform={sys.platform}"]
    # the runs are independent processes started together (each from a clean directory), then compared
    t0 = time.time()
    procs = [subprocess.Popen([sys.executable, "-m", "scenetruth.cli", "make", "--seed", str(a.seed), "--n", str(a.n),
                               "--families", a.families, "--out", str(root), "--run", f"run{i}"]
                              + (["--upto", str(a.upto)] if a.upto else []),
                              stdout=subprocess.DEVNULL) for i in range(1, a.runs + 1)]
    if any(p.wait() for p in procs):
        raise SystemExit("a build failed")
    res = []
    for i in range(1, a.runs + 1):
        d = digests(root / f"run{i}")
        res.append(d)
        lines.append(f"run{i} tasks={d['tasks']} png_sha256={d['png']} pixels_sha256={d['pixels']} qa_sha256={d['qa']}")
    lines.append(f"build_secs={time.time() - t0:.0f} (runs in parallel)")
    same = {k: len({r[k] for r in res}) == 1 for k in ("tasks", "png", "pixels", "qa")}
    lines.append("verdict " + " ".join(f"{k}={'IDENTICAL' if v else 'DIFFERENT'}" for k, v in same.items()))
    lines += ["note Mac vs Docker (python:3.11.11-slim, HMI v1, seed 42 n 1400; see reports/repeatability.md):",
              "note   decoded pixels 1400/1400 and question/answer/choices 1400/1400 identical;",
              "note   PNG bytes differ only because the system zlib (zlib-ng on Mac, zlib 1.2.13 on Debian)",
              "note   compresses the same pixels differently, so cross-machine checks use pixels_sha256."]
    Path(a.log).parent.mkdir(parents=True, exist_ok=True)
    with open(a.log, "a") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines[1:-4]))
    shutil.rmtree(root, ignore_errors=True)
    return 0 if all(same.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
