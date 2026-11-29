"""Merge pixel-checker rows, model-audit rows and hand rulings into reports/truth-audit.csv.

Usage: python scripts/audit_report.py <run_dir> <pix.jsonl> <model.jsonl[,model-re.jsonl]> <rulings.json> <out.csv> [--list]
--list prints every disagreement still lacking a ruling (task, ours, checker, blind, judge) and exits.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from audit_pixels import agrees  # noqa: E402


def parse_blind(s: str, t: dict):
    s = (s.strip().splitlines() or [""])[0].strip().strip(".").strip("*").strip()
    if t["answer_type"] == "int":
        m = re.search(r"-?\d+", s)
        return int(m.group()) if m else s
    return s


def main() -> None:
    run, pix, rul, out = (Path(sys.argv[i]) for i in (1, 2, 4, 5))
    tasks = {json.loads(x)["task_id"]: json.loads(x) for x in open(run / "tasks.jsonl")}
    P = {json.loads(x)["task_id"]: json.loads(x) for x in open(pix)}
    # comma-separated model files: the first run, then --reblind / --rejudge passes; a later pass
    # overrides only the field it re-asked (the one that differs from the first run)
    M, mods = {}, sys.argv[3].split(",")
    for x in open(mods[0]):
        M[json.loads(x)["task_id"]] = json.loads(x)
    base = {k: dict(v) for k, v in M.items()}
    for mod in mods[1:]:
        for x in open(mod):
            r = json.loads(x)
            M[r["task_id"]].update({k: r[k] for k in ("blind", "verdict") if r[k] != base[r["task_id"]][k]})
    R = json.loads(rul.read_text()) if rul.exists() else {}
    rows, todo = [], []
    for tid, t in tasks.items():
        p, m = P.get(tid, {}), M.get(tid)
        flags = []
        if p.get("method") == "pixel" and not p.get("agree"):
            flags.append("checker")
        blind = judge = ""
        if m:
            blind = parse_blind(m["blind"], t)
            judge = m["verdict"].strip().split()[0].strip(".,:").lower() if m["verdict"].strip() else ""
            if not agrees(t["answer"], blind, t):
                flags.append("blind")
            if judge != "yes":
                flags.append("judge")
        if tid in R:
            verdict, note = R[tid]["verdict"], R[tid]["note"]
        elif flags:
            verdict, note = "UNRULED", ""
            todo.append((tid, t["answer"], p.get("checker"), blind, m["verdict"][:160] if m else ""))
        else:
            verdict, note = "agree", ""
        chk = p.get("checker") if p.get("method") == "pixel" else "n/a (no pixel method)"
        model = f"blind={blind}; judge={judge}" if m else "not sampled"
        rows.append({"task_id": tid, "family": t["family"], "our answer": t["answer"], "checker answer": chk,
                     "model answer": model, "verdict": verdict,
                     "note": (f"[{'+'.join(flags)}] " if flags else "") + note})
    if "--list" in sys.argv:
        for r in todo:
            print(" | ".join(map(str, r)))
        print(f"{len(todo)} unruled")
        return
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(Counter(r["verdict"] for r in rows))


if __name__ == "__main__":
    main()
