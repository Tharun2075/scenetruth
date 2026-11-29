"""Run reports: variation (coverage, duplicates, perceptual spread) and repeatability (rebuild and compare)."""
from __future__ import annotations

import json
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image

from .core import FAMILIES
from .eval.breakpoints import light_tokens


def _rows(run: Path):
    from .store import Store

    return [r["task"] for r in Store(run / "manifest.sqlite").served_tasks()]


def variation(run_dir: str | Path, sample: int = 400, seed: int = 0) -> dict:
    import imagehash
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    run = Path(run_dir)
    tasks = _rows(run)
    out = run / "reports"
    out.mkdir(exist_ok=True)
    cov = Counter((t.family, t.difficulty) for t in tasks)
    fams = [f for f in FAMILIES if any(t.family == f for t in tasks)]
    cells = len(fams) * 5
    filled = sum(1 for f in fams for d in range(1, 6) if cov[(f, d)])
    # duplicates: the same question text on an identical image is a duplicate task
    q_dup = Counter((t.question, t.meta["pixel_sha256"]) for t in tasks)
    dup_tasks = sum(c - 1 for c in q_dup.values() if c > 1)
    img_dup = Counter(t.meta["pixel_sha256"] for t in tasks)
    dup_imgs = sum(c - 1 for c in img_dup.values() if c > 1)
    text_dup = Counter(t.question for t in tasks)
    # perceptual spread: mean pairwise pHash Hamming distance within each family (sampled)
    rng = np.random.default_rng(seed)
    per_fam = {}
    for f in fams:
        ft = [t for t in tasks if t.family == f]
        if len(ft) > sample // max(1, len(fams)):
            ft = [ft[i] for i in sorted(rng.choice(len(ft), sample // len(fams), replace=False))]
        hashes = [imagehash.phash(Image.open(run / t.image_path)) for t in ft]
        d = [a - b for a, b in combinations(hashes, 2)]
        per_fam[f] = float(np.mean(d)) if d else 0.0
    overall = float(np.mean(list(per_fam.values()))) if per_fam else 0.0

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4), dpi=110)
    grid = np.array([[cov[(f, d)] for d in range(1, 6)] for f in fams])
    from matplotlib.colors import LinearSegmentedColormap
    LIGHT = light_tokens()
    cmap = LinearSegmentedColormap.from_list("brand", [LIGHT["bg"], LIGHT["accent"]])
    im = a1.imshow(grid, cmap=cmap, aspect="auto")
    a1.set_xticks(range(5), [str(d) for d in range(1, 6)])
    a1.set_yticks(range(len(fams)), fams)
    a1.set_xlabel("difficulty")
    a1.set_title("tasks per family x difficulty")
    for i in range(len(fams)):
        for j in range(5):
            a1.text(j, i, str(grid[i, j]), ha="center", va="center",
                    color=LIGHT["bg"] if grid[i, j] > grid.max() / 2 else LIGHT["ink"], fontsize=8)
    fig.colorbar(im, ax=a1, fraction=0.04)
    a2.barh(fams, [per_fam[f] for f in fams], color=LIGHT["muted"])
    a2.invert_yaxis()
    a2.set_xlabel("mean pairwise pHash distance (0-64)")
    a2.set_title("visual spread within family")
    fig.tight_layout()
    fig.savefig(out / "variation.png")
    plt.close(fig)

    res = {"tasks": len(tasks), "coverage_cells": f"{filled}/{cells}",
           "duplicate_task_rate": dup_tasks / max(1, len(tasks)),
           "duplicate_image_rate": dup_imgs / max(1, len(tasks)),
           "distinct_question_texts": len(text_dup),
           "mean_pairwise_phash": overall, "phash_by_family": per_fam,
           "templates": dict(Counter(f"{t.family}:{t.meta['template']}" for t in tasks)),
           "plot": str(out / "variation.png")}
    (out / "variation.json").write_text(json.dumps(res, indent=1, sort_keys=True))
    lines = ["# Variation report", "", f"tasks: {len(tasks)}  coverage: {filled}/{cells} family x difficulty cells",
             f"duplicate tasks (same question, identical pixels): {res['duplicate_task_rate']:.2%}",
             f"duplicate images: {res['duplicate_image_rate']:.2%}  distinct question texts: {len(text_dup)}",
             f"mean pairwise pHash distance: {overall:.1f} / 64", "", "| family | " +
             " | ".join(f"d{d}" for d in range(1, 6)) + " | pHash |", "|---" * 7 + "|"]
    for f in fams:
        lines.append(f"| {f} | " + " | ".join(str(cov[(f, d)]) for d in range(1, 6)) + f" | {per_fam[f]:.1f} |")
    lines += ["", "![variation](variation.png)"]
    (out / "variation.md").write_text("\n".join(lines) + "\n")
    return res


def repeatability(run_dir: str | Path) -> dict:
    """Rebuild every served task from its stored params; PNG bytes and answer must match exactly."""
    from .factory import build

    run = Path(run_dir)
    out = run / "reports"
    out.mkdir(exist_ok=True)
    same, diff = 0, []
    for t in _rows(run):
        b = build(t.family, t.meta["seed"], t.meta["index"], t.difficulty)
        if b.task.meta["png_sha256"] == t.meta["png_sha256"] and b.task.answer == t.answer \
                and b.task.question == t.question:
            same += 1
        else:
            diff.append(t.task_id)
    res = {"tasks": same + len(diff), "identical": same, "different": diff}
    (out / "repeatability.json").write_text(json.dumps(res, indent=1))
    (out / "repeatability.md").write_text(
        f"# Repeatability report\n\nrebuilt {res['tasks']} tasks from stored seed/index/difficulty: "
        f"{same} byte-identical PNG + same question and answer, {len(diff)} different.\n"
        + "".join(f"- {d}\n" for d in diff[:50]))
    return res
