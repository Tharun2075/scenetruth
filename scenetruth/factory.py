"""Task factory: generate -> render -> re-derive from PNG pixels -> keep or reject -> write the run.

A scene is kept only when EVERY candidate question agrees between the scene-graph answer and the
answer recomputed from the decoded PNG (``families.agrees``). A disagreement rejects the whole scene and
the next attempt seed is drawn; answers are never patched.
"""
from __future__ import annotations

import io
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from . import families as F
from .core import FAMILIES, Reject, png_bytes, rng_for, sha256
from .eval.types import Task

MAX_ATTEMPTS = 60


@dataclass
class Built:
    task: Task
    scene: dict
    png: bytes
    mask_png: bytes | None
    attempt: int
    rejects: int


def decode(png: bytes) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(png)).convert("RGB"))


def task_id(family: str, seed: int, index: int) -> str:
    return f"{family}-s{seed}-{index:05d}"


def verify_instance(mod, inst, png: bytes, mask) -> list:
    """QAs whose pixel re-derivation agrees with the scene graph (empty list when measuring fails)."""
    facts = mod.measure(decode(png), inst.scene, mask)
    if facts is None:
        return []
    return [q for q in inst.qas if F.agrees(q, mod.answer(facts, q.params))]


def build(family: str, seed: int, index: int, difficulty: int) -> Built:
    mod = F.get(family)
    rejects = 0
    for attempt in range(MAX_ATTEMPTS):
        rng = rng_for(seed, family, index, attempt)
        try:
            inst = mod.generate(rng, difficulty)
        except Reject:
            rejects += 1
            continue
        png = png_bytes(inst.image)
        mask = np.asarray(inst.mask) if inst.mask is not None else None
        good = verify_instance(mod, inst, png, mask)
        if not good or len(good) < len(inst.qas):
            rejects += 1
            continue
        qa = good[int(rng.integers(len(good)))]
        tid = task_id(family, seed, index)
        mask_png = png_bytes(inst.mask) if inst.mask is not None else None
        task = Task(
            task_id=tid, family=family, difficulty=difficulty, image_path=f"images/{tid}.png",
            question=qa.question, answer_type=qa.answer_type, choices=qa.choices, answer=qa.answer,
            meta={"tolerance": qa.tolerance, "norm": qa.norm, "template": qa.template, "params": qa.params,
                  "png_sha256": sha256(png), "pixel_sha256": sha256(decode(png).tobytes()),
                  "seed": seed, "index": index, "attempt": attempt},
        )
        return Built(task, inst.scene, png, mask_png, attempt, rejects)
    raise RuntimeError(f"{family} seed={seed} index={index} d={difficulty}: no verifiable scene "
                       f"in {MAX_ATTEMPTS} attempts")


def plan(n: int, families: list[str] | None = None, difficulty: int | None = None, upto: int = 10):
    """(family, index, difficulty) for n tasks: families round-robin, difficulties cycle over each family's
    levels up to `upto` (legacy 1..5; HMI the LEVELS keys, 1..8 or 1..10, plus the hard 11..14 when
    upto >= 11); a fixed difficulty maps to the family's largest level at or below it. upto=10 is the v1
    plan, byte for byte."""
    from .families import levels
    fams = families or FAMILIES
    lv = {f: levels(f, upto if not difficulty else max(upto, difficulty)) for f in fams}
    out = []
    for i in range(n):
        f = fams[i % len(fams)]
        d = max(k for k in lv[f] if k <= difficulty) if difficulty else lv[f][(i // len(fams)) % len(lv[f])]
        out.append((f, i, d))
    return out


def make_run(out_dir: str | Path, seed: int, n: int, families: list[str] | None = None,
             difficulty: int | None = None, log=print, upto: int = 10) -> dict:
    from .store import Store

    run = Path(out_dir)
    (run / "images").mkdir(parents=True, exist_ok=True)
    (run / "masks").mkdir(exist_ok=True)
    store = Store(run / "manifest.sqlite")
    rejects = 0
    for k, (fam, idx, d) in enumerate(plan(n, families, difficulty, upto)):
        b = build(fam, seed, idx, d)
        rejects += b.rejects
        write_files(run, b)
        store.upsert_built(b, {"family": fam, "seed": seed, "index": idx, "difficulty": d})
        if log and (k + 1) % 50 == 0:
            log(f"  {k + 1}/{n} tasks")
    store.export_jsonl(run / "tasks.jsonl")
    summary = {"tasks": n, "rejected_candidates": rejects, "seed": seed, "families": families or FAMILIES}
    (run / "run.json").write_text(json.dumps(summary, indent=1, sort_keys=True))
    return summary


def write_files(run: Path, b: Built) -> None:
    (run / b.task.image_path).write_bytes(b.png)
    if b.mask_png is not None:
        (run / "masks" / f"{b.task.task_id}.png").write_bytes(b.mask_png)


def verify_run(run_dir: str | Path) -> dict:
    """Re-check a written run from disk: file hashes, pixel re-derivation, and the scorer on the true answer."""
    from .scoring import score
    from .store import Store

    run = Path(run_dir)
    store = Store(run / "manifest.sqlite")
    ok, bad = 0, []
    for row in store.served_tasks():
        t, scene = row["task"], row["scene"]
        png = (run / t.image_path).read_bytes()
        problems = []
        if sha256(png) != t.meta["png_sha256"]:
            problems.append("png hash")
        mpath = run / "masks" / f"{t.task_id}.png"
        mask = np.asarray(Image.open(mpath)) if mpath.exists() else None
        mod = F.get(t.family)
        facts = mod.measure(decode(png), scene, mask)
        from .core import QA
        qa = QA(t.meta["template"], t.question, t.answer_type, t.answer, t.choices, t.meta["tolerance"],
                t.meta["norm"], t.meta["params"])
        if facts is None or not F.agrees(qa, mod.answer(facts, qa.params)):
            problems.append("re-derivation")
        if not score(t, str(t.answer)):
            problems.append("scorer rejects true answer")
        if problems:
            bad.append((t.task_id, problems))
        else:
            ok += 1
    jsonl = store.check_export(run / "tasks.jsonl")
    return {"ok": ok, "bad": bad, "tasks_jsonl": jsonl}
