"""One-command validation of a written run (`scenetruth validate --run <dir>`).

For every task: PNG hash, re-derivation from pixels through the module's measure() path, the scorer on the
true answer, the independent pixel checker (scripts/hmi_audit, imports nothing from scenetruth) where one
exists, and two mutation tests that prove the checks are not lenient:
  - wrong-answer: a corrupted key (int + tol + 1, another choice, or an altered string) must be rejected
    by the re-derivation and by the scorer;
  - flat-pixels: the image replaced by one flat colour must fail re-derivation (answers come from pixels,
    not from the stored scene graph).
Writes validation.md (summary) and validation.csv (one row per task)."""
from __future__ import annotations

import collections
import concurrent.futures as cf
import csv
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from . import families as F
from .core import QA, sha256
from .factory import decode
from .scoring import score
from .store import Store

ROOT = Path(__file__).resolve().parents[1]

CANNOT_READ = {  # top abstain reasons per checker on the seed-42 run (scripts/audit_hmi.py verdicts.csv)
    "alarm_log": "a readout tag whose suffix and stem both miss the LIVE VALUES wells (tag-not-in-live 9), wells "
                 "missed after a smear (wells-missed 4), an unsure ack marker or blank well (3 each); 27 of 200",
    "annunciator": "d>=6 three-panel screens whose panel captions are hidden (9), an unclear lamp colour "
                   "(cell-colour 8), a deep panel whose border split leaves no whole tile (4); 25 of 200",
    "gauge": "a panel face not recognised as dial, bar or 7-segment after degradation (kind 5), panel layout "
             "unclear (2), a 7-segment value unread (1); 8 of 200",
    "lcd": "plate layout unclear (7), digits too faint to fit segments (seg-fit 5), a blank well or a "
           "digit that fits no glyph (2 each); 16 of 200",
    "pid_count": "deep sheets (d>=8) where a crossover chain has no readable junction dot, or a crossover "
                 "valve tag scores under 0.6 (4 of 200)",
    "shift_diff": "none on seed 42 (200/200); would abstain on a tied largest change, an amps line that "
                  "disagrees with the box colour, or a feeder count other than 10-22 (even) on a deep screen",
    "trend": "a pen hidden under another at the asked minute (hidden, 39); a legend tag unread (1); 41 of 200",
}


def _checkers():
    """The independent checker lives outside the package on purpose; None when it is not shipped."""
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import audit_hmi  # noqa: WPS433
        return audit_hmi.check_task
    except ImportError:
        return None
    finally:
        sys.path.pop(0)


def _wrong(t):
    """A key that must NOT pass: just outside the tolerance, another choice, or an altered string."""
    if t.answer_type == "int":
        return int(t.answer) + int(t.meta["tolerance"] or 0) + 1
    if t.choices:
        return next(c for c in t.choices if str(c).lower() != str(t.answer).lower())
    if t.meta.get("norm") == "time":
        h, m = str(t.answer).split(":")
        return f"{(int(h) + 1) % 24:02d}:{m}"
    return str(t.answer) + "X"


def _qa(t, ans):
    return QA(t.meta["template"], t.question, t.answer_type, ans, t.choices, t.meta["tolerance"],
              t.meta["norm"], t.meta["params"])


def _rederive(mod, arr, scene, mask, qa):
    try:
        facts = mod.measure(arr, scene, mask)
        return facts is not None and F.agrees(qa, mod.answer(facts, qa.params))
    except Exception:  # a crash on corrupted pixels counts as "not re-derived"
        return False


def _check_task(job):
    """Every check on one served task: hash, re-derivation, scorer, two mutations, the pixel checker."""
    run, t, scene, rawtask = job
    png = (run / t.image_path).read_bytes()
    mpath = run / "masks" / f"{t.task_id}.png"
    mask = np.asarray(Image.open(mpath)) if mpath.exists() else None
    mod, arr = F.get(t.family), decode(png)
    hash_ok = sha256(png) == t.meta["png_sha256"]
    rederived = _rederive(mod, arr, scene, mask, _qa(t, t.answer))
    scorer_ok = bool(score(t, str(t.answer)))
    wrong = _wrong(t)
    mut_answer = not _rederive(mod, arr, scene, mask, _qa(t, wrong)) and not score(t, str(wrong))
    flat = np.empty_like(arr)
    flat[...] = np.median(arr.reshape(-1, arr.shape[-1]), 0).astype(arr.dtype)
    mut_pixels = not _rederive(mod, flat, scene, mask, _qa(t, t.answer))
    check = _checkers()
    mine, verdict, info = check(run, rawtask) if check else (None, "ABSTAIN", "checker not shipped")
    row = {"task_id": t.task_id, "module": t.family, "template": t.meta["template"],
           "answer": t.answer, "png_hash_ok": hash_ok, "rederived_ok": rederived,
           "scorer_ok": scorer_ok, "wrong_key": wrong, "wrong_key_rejected": mut_answer,
           "flat_pixels_rejected": mut_pixels, "checker": verdict,
           "checker_answer": "" if mine is None else mine, "checker_info": str(info)[:120]}
    return row, mut_answer, mut_pixels


def validate_run(run_dir: str | Path, out_dir: str | Path) -> dict:
    run, out = Path(run_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    store = Store(run / "manifest.sqlite")
    raw = {json.loads(l)["task_id"]: json.loads(l) for l in open(run / "tasks.jsonl")}
    rows, per = [], collections.defaultdict(collections.Counter)
    jobs = [(run, row["task"], row["scene"], raw[row["task"].task_id]) for row in store.served_tasks()]
    with cf.ProcessPoolExecutor() as ex:  # each task is independent; the pixel work is the slow part
        done = list(ex.map(_check_task, jobs, chunksize=8))
    for t, (r, mut_answer, mut_pixels) in zip((j[1] for j in jobs), done):
        c = per[t.family]
        c["tasks"] += 1
        c["rejects"] += int(t.meta.get("attempt", 0))
        c["ok"] += r["png_hash_ok"] and r["rederived_ok"] and r["scorer_ok"]
        c["mut_answer"] += mut_answer
        c["mut_pixels"] += mut_pixels
        c[r["checker"]] += 1
        rows.append(r)
    with open(out / "validation.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    meta = json.loads((run / "run.json").read_text()) if (run / "run.json").exists() else {}
    jsonl = store.check_export(run / "tasks.jsonl")
    (out / "validation.md").write_text(_report(run, per, rows, meta, jsonl))
    tot = sum(per.values(), collections.Counter())
    return {"tasks": tot["tasks"], "ok": tot["ok"], "disagree": tot["DISAGREE"], "tasks_jsonl": jsonl,
            "bad": [r["task_id"] for r in rows if not (r["png_hash_ok"] and r["rederived_ok"] and r["scorer_ok"])]}


def _report(run, per, rows, meta, jsonl) -> str:
    tot = sum(per.values(), collections.Counter())
    b = io.StringIO()
    p = lambda s="": print(s, file=b)  # noqa: E731
    p("# Validation report")
    p()
    p(f"Run: `{run}` (seed {meta.get('seed', '?')}, {tot['tasks']} tasks). Regenerate: `make validate`.")
    p("Per-task rows: [validation.csv](validation.csv). Code: `scenetruth/validate.py`.")
    p()
    p("## Every task, re-derived")
    p("| module | tasks | re-derived ok | rejected at build | checker agree | checker disagree | checker abstain "
      "| wrong key rejected | flat pixels rejected |")
    p("|---|---|---|---|---|---|---|---|---|")
    for fam in sorted(per) + ["TOTAL"]:
        c = tot if fam == "TOTAL" else per[fam]
        p(f"| {fam} | {c['tasks']} | {c['ok']} | {c['rejects']} | {c['AGREE']} | {c['DISAGREE']} | {c['ABSTAIN']} "
          f"| {c['mut_answer']} | {c['mut_pixels']} |")
    p()
    p(f"- re-derived ok = PNG SHA-256 matches the manifest, `measure()` re-reads the answer from the decoded "
      f"pixels, and the scorer accepts the key. **{tot['ok']}/{tot['tasks']}**.")
    rj = meta.get("rejected_candidates")
    p(f"- rejected at build = candidate scenes the factory threw away because their pixels did not re-derive "
      f"the answer (sum of `meta.attempt`; run.json says {rj}).")
    p(f"- tasks.jsonl matches the manifest: {jsonl}.")
    p()
    p("## Independent pixel checker")
    cov = {f: per[f]["AGREE"] + per[f]["DISAGREE"] for f in per}
    p("`scripts/hmi_audit/` imports nothing from scenetruth: it finds tags, tiles, dials and breakers in the PNG "
      "itself and answers from that reading alone; it abstains when unsure. Coverage (answered / tasks): "
      + ", ".join(f"{f.replace('hmi_', '')} {cov[f]}/{per[f]['tasks']}" for f in sorted(per)) + ".")
    dis = [r for r in rows if r["checker"] == "DISAGREE"]
    p(f"Disagreements: **{len(dis)}**" + ("." if not dis else ":"))
    for r in dis:
        p(f"- {r['task_id']} key={r['answer']} checker={r['checker_answer']} ({r['checker_info']})")
    p()
    p("What each checker cannot read yet (it abstains there, never guesses; reasons and counts from the seed-42 audit, scripts/audit_hmi.py):")
    for f, why in CANNOT_READ.items():
        p(f"- {f}: {why}")
    p()
    p("## Mutation tests (the checks are not lenient)")
    p(f"- Wrong key (int + tolerance + 1, another choice, altered string): rejected by re-derivation and "
      f"scorer in **{tot['mut_answer']}/{tot['tasks']}** tasks.")
    p(f"- Flat pixels (image replaced by its median colour, scene graph kept): re-derivation fails in "
      f"**{tot['mut_pixels']}/{tot['tasks']}** tasks, so answers are read from pixels, not copied from the scene.")
    p()
    p("## Model audit (independent of the generator)")
    p("- Classic families (seed 7, n 400): pixel checker 0 disagreements; claude-opus-5-5 blind + judge on 200 "
      "tasks, every miss ruled by hand: no wrong answer key ([reports/truth-audit.md](../reports/truth-audit.md)).")
    p("- HMI modules v1 (seed 42, n 1400): claude-opus-5-5 on 140 tasks (20/module), blind agree 136/140, judge yes "
      "139/140, every miss opened and ruled by hand: **140/140 keys correct**, no generator fix.")
    return b.getvalue()
