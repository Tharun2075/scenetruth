#!/usr/bin/env python3
"""Independent pixel truth audit of the 7 SceneTruth HMI modules.

Each checker reads only the PNG, the question text and the task's public answer field (for the
verdict), and re-derives the answer with its own pixel code (scripts/hmi_audit/).  No generator code is
imported; scenetruth.families.max_difficulty is used only to list the levels when generating.

    python scripts/audit_hmi.py --n 2000 --seed 7 --out reports/hmi-audit
    python scripts/audit_hmi.py --run path/to/run_dir --out reports/hmi-audit

Outputs verdicts.csv (one row per task) and summary.md (per module / template / level counts).
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from hmi_audit import core  # noqa: E402
from hmi_audit import CHECKERS  # noqa: E402

MODULES = sorted(CHECKERS)


def check_task(run_dir: Path, task: dict):
    fam = task["family"]
    fn = CHECKERS.get(fam)
    if fn is None:
        return None, "ABSTAIN", "no checker for family"
    try:
        rgb = core.load(run_dir / task["image_path"])
        mine, info = fn(rgb, task)
    except core.Abstain as e:
        return None, "ABSTAIN", str(e)[:160]
    except Exception as e:  # a crash is an abstain, never a silent agree
        return None, "ABSTAIN", f"crash {type(e).__name__}: {e}"[:160]
    if mine is None:
        return None, "ABSTAIN", info
    return mine, ("AGREE" if core.agrees(task, mine) else "DISAGREE"), info


def generate(n: int, seed: int, dest: Path, upto: int = 10) -> Path:
    root = HERE.parent
    cmd = [sys.executable, "-m", "scenetruth.cli", "make", "--seed", str(seed), "--n", str(n),
           "--families", "hmi", "--upto", str(upto), "--out", str(dest), "--run", "audit"]
    subprocess.run(cmd, check=True, cwd=root, stdout=subprocess.DEVNULL,
                   env={**__import__("os").environ, "PYTHONPATH": str(root)})
    return dest / "audit"


def audit(run_dir: Path, out: Path, limit: int | None = None, quiet: bool = False):
    tasks = [json.loads(l) for l in (run_dir / "tasks.jsonl").read_text().splitlines() if l.strip()]
    tasks = [t for t in tasks if t["family"].startswith("hmi_")]
    if limit:
        tasks = tasks[:limit]
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    t0 = time.time()
    for i, t in enumerate(tasks):
        mine, verdict, info = check_task(run_dir, t)
        rows.append(dict(task_id=t["task_id"], family=t["family"], template=(t.get("meta") or {}).get("template", ""),
                         difficulty=t["difficulty"], answer=t["answer"], checker="" if mine is None else mine,
                         verdict=verdict, info=info, question=t["question"]))
        if not quiet and (i + 1) % 200 == 0:
            print(f"  {i + 1}/{len(tasks)} {time.time() - t0:.0f}s", file=sys.stderr)
    secs = time.time() - t0
    with open(out / "verdicts.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["task_id"])
        w.writeheader()
        w.writerows(rows)
    (out / "summary.md").write_text(summary(rows, secs, run_dir))
    return rows, secs


def _tab(counter_rows, key):
    by = collections.defaultdict(collections.Counter)
    for r in counter_rows:
        by[key(r)][r["verdict"]] += 1
    lines = ["| group | n | agree | disagree | abstain | abstain % |", "|---|---|---|---|---|---|"]
    for k in sorted(by, key=str):
        c = by[k]
        n = sum(c.values())
        lines.append(f"| {k} | {n} | {c['AGREE']} | {c['DISAGREE']} | {c['ABSTAIN']} | {100 * c['ABSTAIN'] / n:.0f} |")
    return lines


def summary(rows, secs, run_dir) -> str:
    c = collections.Counter(r["verdict"] for r in rows)
    out = ["# HMI pixel truth audit", "",
           f"run: {run_dir}  tasks: {len(rows)}  checker time: {secs:.0f}s",
           f"AGREE {c['AGREE']}  DISAGREE {c['DISAGREE']}  ABSTAIN {c['ABSTAIN']}", "",
           "## Per module", ""] + _tab(rows, lambda r: r["family"])
    out += ["", "## Per module x template", ""] + _tab(rows, lambda r: f"{r['family']}:{r['template']}")
    out += ["", "## Per module x level", ""] + _tab(rows, lambda r: f"{r['family']}:d{r['difficulty']}")
    dis = [r for r in rows if r["verdict"] == "DISAGREE"]
    out += ["", f"## Disagreements ({len(dis)})", ""]
    for r in dis[:200]:
        out.append(f"- {r['task_id']} {r['template']} d{r['difficulty']}: answer={r['answer']!r} "
                   f"checker={r['checker']!r} ({r['info']})")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", type=Path, help="existing task folder (has tasks.jsonl)")
    ap.add_argument("--n", type=int, default=700)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--upto", type=int, default=10, help="highest level to cycle (14 adds the hard d11-d14)")
    ap.add_argument("--out", type=Path, default=Path("reports/hmi-audit"))
    a = ap.parse_args(argv)
    tmp = None
    t0 = time.time()
    try:
        if a.run:
            run_dir = a.run
        else:
            tmp = Path(tempfile.mkdtemp(prefix="hmi-audit-"))
            run_dir = generate(a.n, a.seed, tmp, a.upto)
        gen = time.time() - t0
        rows, secs = audit(run_dir, a.out, a.limit)
    finally:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)
    c = collections.Counter(r["verdict"] for r in rows)
    print(f"tasks={len(rows)} agree={c['AGREE']} disagree={c['DISAGREE']} abstain={c['ABSTAIN']} "
          f"gen={gen:.0f}s check={secs:.0f}s total={time.time() - t0:.0f}s -> {a.out}/summary.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
