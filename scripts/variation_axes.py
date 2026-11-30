"""HMI variation report: coverage, duplicates, pHash spread, and accuracy grouped by variation axis.

usage: python scripts/variation_axes.py out/hmi-seed42 reports out/hmi-seed42/eval/*/results.jsonl
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import imagehash
from PIL import Image


def axis_values(t: dict) -> dict:
    ax = t["meta"]["params"]["axes"]
    c, r = ax["clutter"], ax["routing_depth"]
    return {"encoding": ax["encoding"], "routing_depth": str(r) if r <= 3 else "4-6" if r <= 6 else "7-12" if r <= 12 else "13+",
            "clutter": "0-3" if c <= 3 else "4-7" if c <= 7 else "8+",
            "degradation": ax["degradation"], "temporal": ax["temporal"],
            "cross_panel_multihop": ax["cross_panel_multihop"]}


def main() -> None:
    run, out, res_files = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    tasks = [json.loads(x) for x in open(run / "tasks.jsonl")]
    by_id = {t["task_id"]: t for t in tasks}
    fams = sorted({t["family"] for t in tasks})
    levels = sorted({t["difficulty"] for t in tasks})
    cov = Counter((t["family"], t["difficulty"]) for t in tasks)
    dup_t = sum(n - 1 for n in Counter((t["question"], t["meta"]["pixel_sha256"]) for t in tasks).values())
    dup_i = sum(n - 1 for n in Counter(t["meta"]["pixel_sha256"] for t in tasks).values())
    rng = random.Random(0)
    ph = {}
    for f in fams:
        s = rng.sample([t for t in tasks if t["family"] == f], min(40, sum(1 for t in tasks if t["family"] == f)))
        hs = [imagehash.phash(Image.open(run / t["image_path"])) for t in s]
        d = [a - b for i, a in enumerate(hs) for b in hs[i + 1:]]
        ph[f] = sum(d) / max(1, len(d))
    L = ["# Variation report (HMI, seed 42)", "",
         f"tasks: {len(tasks)}  modules: {len(fams)}  distinct question texts: {len({t['question'] for t in tasks})}",
         f"duplicate tasks (same question, identical pixels): {dup_t / len(tasks):.2%}  duplicate images: {dup_i / len(tasks):.2%}",
         "", "## Coverage (tasks per module x difficulty) and mean pairwise pHash distance (/64, 40-image sample)", "",
         "| module | " + " | ".join(f"d{d}" for d in levels) + " | pHash |", "|---" * (len(levels) + 2) + "|"]
    for f in fams:
        L.append(f"| {f} | " + " | ".join(str(cov[(f, d)] or "-") for d in levels) + f" | {ph[f]:.1f} |")
    # accuracy by axis value, per model with a full run
    acc = defaultdict(lambda: [0, 0])
    models = []
    for rf in res_files:
        rows = [json.loads(x) for x in open(rf)]
        rows = [r for r in rows if r["status"] != "skipped" and r["task_id"] in by_id]
        if len(rows) < len(tasks):
            continue
        m = rows[0]["model"]
        models.append(m)
        for r in rows:
            for k, v in axis_values(by_id[r["task_id"]]).items():
                acc[(k, v, m)][0] += bool(r["correct"])
                acc[(k, v, m)][1] += 1
    L += ["", "## Accuracy grouped by variation axis (models with all tasks answered)", "",
          "| axis | value | tasks | " + " | ".join(models) + " |", "|---" * (len(models) + 3) + "|"]
    for k in ["encoding", "routing_depth", "clutter", "degradation", "temporal", "cross_panel_multihop"]:
        vals = sorted({key[1] for key in acc if key[0] == k}, key=str)
        for v in vals:
            n = acc[(k, v, models[0])][1]
            L.append(f"| {k} | {v} | {n} | " + " | ".join(
                f"{acc[(k, v, m)][0] / acc[(k, v, m)][1]:.0%}" for m in models) + " |")
    out.mkdir(parents=True, exist_ok=True)
    (out / "variation.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
