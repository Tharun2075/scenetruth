"""Pick wrong-answer examples per model (round-robin over families, deterministic) and
copy image + question/truth/answer into reports/failures/.

usage: python scripts/failures.py out/seed42 reports/failures out/eval/haiku/results.jsonl ...
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path


def main(run: str, dst: str, results: list[str], per_model: int = 2) -> int:
    run_p, out = Path(run), Path(dst)
    out.mkdir(parents=True, exist_ok=True)
    tasks = {}
    for line in open(run_p / "tasks.jsonl"):
        t = json.loads(line)
        tasks[t["task_id"]] = t
    index = ["| model | family | d | question | truth | model answer | image |", "|---|---|---|---|---|---|---|"]
    for res in results:
        wrong: dict[str, list[dict]] = {}
        for line in open(res):
            r = json.loads(line)
            if r["status"] == "ok" and not r["correct"]:
                wrong.setdefault(r["family"], []).append(r)
        picks, fams = [], sorted(wrong, key=lambda f: -len(wrong[f]))
        i = 0
        while len(picks) < per_model and any(i < len(wrong[f]) for f in fams):
            picks += [wrong[f][i] for f in fams if i < len(wrong[f])][: per_model - len(picks)]
            i += 1
        for r in picks:
            t = tasks[r["task_id"]]
            stem = f"{r['model']}__{r['task_id']}"
            shutil.copy(run_p / t["image_path"], out / f"{stem}.png")
            (out / f"{stem}.txt").write_text(
                f"model: {r['version']}\ntask: {r['task_id']} family={t['family']} "
                f"difficulty={t['difficulty']}\nquestion: {t['question']}\n"
                f"choices: {t['choices']}\ntruth: {t['answer']}\nparsed answer: {r['pred']}\n"
                f"raw response:\n{r.get('response', '')}\n")
            q = t["question"].replace("|", "/")
            index.append(f"| {r['model']} | {t['family']} | {t['difficulty']} | {q} | {t['answer']} "
                         f"| {r['pred']} | [{stem}.png]({stem}.png) |")
    (out / "README.md").write_text("# Wrong answers, picked deterministically (2 families per model)\n\n"
                                   + "\n".join(index) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3:]))
