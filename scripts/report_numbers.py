"""One source for every validation count: derive them from the canonical run and write reports/numbers.json.

    python scripts/report_numbers.py            # part of: make report

Reads only out/b21-seed42/{run.json,tasks.jsonl} (the canonical set), validation/validation.csv (written by
`make validate`), results/final-summary.csv (the final eval) and reports/hmi-audit/verdicts.csv (written by scripts/audit_hmi.py). Every count is
re-derived from per-task rows, never copied from a doc. tests/test_numbers.py fails when README.md, TECH.md,
DATASET_CARD.md, validation/*.md or reports/hmi-audit/summary.md state a different number.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = "out/b21-seed42"
OUT = ROOT / "reports" / "numbers.json"


def derive(root: Path = ROOT) -> dict:
    run = json.loads((root / RUN / "run.json").read_text())
    tasks = [json.loads(x) for x in (root / RUN / "tasks.jsonl").read_text().splitlines() if x.strip()]
    rejected_by_mod = Counter()
    for t in tasks:
        rejected_by_mod[t["family"]] += int(t["meta"].get("attempt", 0))
    rejected = sum(rejected_by_mod.values())
    if rejected != run["rejected_candidates"]:
        raise SystemExit(f"sum(meta.attempt)={rejected} but run.json says {run['rejected_candidates']}")

    rows = list(csv.DictReader((root / "validation" / "validation.csv").open()))
    if sorted(r["task_id"] for r in rows) != sorted(t["task_id"] for t in tasks):
        raise SystemExit("validation/validation.csv does not cover exactly the canonical tasks; run make validate")
    yes = lambda r, k: r[k] == "True"  # noqa: E731
    per_mod: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        c = per_mod[r["module"]]
        c["tasks"] += 1
        c["rederived_ok"] += yes(r, "png_hash_ok") and yes(r, "rederived_ok") and yes(r, "scorer_ok")
        c["wrong_key_rejected"] += yes(r, "wrong_key_rejected")
        c["flat_pixels_rejected"] += yes(r, "flat_pixels_rejected")
        c["checker_" + r["checker"].lower()] += 1

    audit = Counter(r["verdict"].lower() for r in csv.DictReader((root / "reports/hmi-audit/verdicts.csv").open()))
    tot = Counter()
    for c in per_mod.values():
        tot.update(c)
    n = len(tasks)
    levels = defaultdict(set)
    for t in tasks:
        levels[t["family"]].add(int(t["difficulty"]))
    final_models = sorted({r["model"] for r in csv.DictReader((root / "results" / "final-summary.csv").open())})
    modules = {m: {"tasks": c["tasks"], "rejected_at_build": rejected_by_mod[m],
                   "checker_agree": c["checker_agree"], "checker_disagree": c["checker_disagree"],
                   "checker_abstain": c["checker_abstain"]} for m, c in sorted(per_mod.items())}
    return {
        "run": RUN, "seed": run["seed"],
        "tasks_kept": n, "rejected_at_build": rejected, "candidates": n + rejected,
        "rederived_ok": tot["rederived_ok"], "wrong_key_rejected": tot["wrong_key_rejected"],
        "flat_pixels_rejected": tot["flat_pixels_rejected"],
        "checker_agree": tot["checker_agree"], "checker_disagree": tot["checker_disagree"],
        "checker_abstain": tot["checker_abstain"],
        "checker_modules_answered": sum(1 for c in per_mod.values() if c["checker_agree"] > 0),
        "hmi_audit_agree": audit["agree"], "hmi_audit_disagree": audit["disagree"],
        "hmi_audit_abstain": audit["abstain"],
        "distinct_questions": len({t["question"] for t in tasks}),
        "distinct_images": len({t["meta"]["png_sha256"] for t in tasks}),
        "levels_min": min(len(v) for v in levels.values()), "levels_max": max(len(v) for v in levels.values()),
        **{"answer_type_" + k: v for k, v in sorted(Counter(t["answer_type"] for t in tasks).items())},
        "models_final_eval": len(final_models),
        "modules": modules,
    }


def main() -> int:
    nums = derive()
    if (nums["hmi_audit_agree"], nums["hmi_audit_abstain"]) != (nums["checker_agree"], nums["checker_abstain"]):
        print("WARN: reports/hmi-audit/verdicts.csv differs from validation.csv; re-run scripts/audit_hmi.py "
              "--run out/b21-seed42 --upto 14", file=sys.stderr)
    OUT.write_text(json.dumps(nums, indent=1, sort_keys=False) + "\n")
    print(f"kept={nums['tasks_kept']} rejected={nums['rejected_at_build']} candidates={nums['candidates']} "
          f"checker={nums['checker_agree']}/{nums['checker_disagree']}/{nums['checker_abstain']} -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
