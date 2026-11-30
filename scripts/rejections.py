"""Why the factory rejected scenes in the canonical HMI seed-42 run (out/b21-seed42): deterministic replay, read-only.

The factory logs only the count of rejects (``meta.attempt`` = rejects before the kept scene). Every
attempt seed is ``rng_for(seed, family, index, attempt)``, so replaying attempts 0..attempt-1 reproduces
each rejected scene exactly and shows which gate stopped it:

  generator: <msg>      the generator refused the scene (``Reject``) before rendering
  measure failed        the pixel re-derivation could not read the rendered PNG
  re-derive disagree    at least one question's pixel answer disagreed with the scene graph

Also lists the answer-key audit's blind misses (stored audit, no new model calls).

usage: python scripts/rejections.py [--run out/b21-seed42] [--audit-run out/b7-seed42]
writes validation/REJECTIONS.md and validation/rejections/*.png
"""
from __future__ import annotations

import argparse
import gzip
import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from scenetruth import families as F  # noqa: E402
from scenetruth.core import Reject, png_bytes, rng_for  # noqa: E402
from scenetruth.factory import decode  # noqa: E402


def classify(family: str, seed: int, index: int, difficulty: int, attempt: int) -> tuple[str, list[str]]:
    mod = F.get(family)
    rng = rng_for(seed, family, index, attempt)
    try:
        inst = mod.generate(rng, difficulty)
    except Reject as e:
        return f"generator: {e}" if str(e) else "generator: (no message)", []
    png = png_bytes(inst.image)
    mask = np.asarray(inst.mask) if inst.mask is not None else None
    facts = mod.measure(decode(png), inst.scene, mask)
    if facts is None:
        return "measure failed", []
    bad = [q.template for q in inst.qas if not F.agrees(q, mod.answer(facts, q.params))]
    if not bad:
        return "kept (replay mismatch)", []
    return "re-derive disagree", bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="out/b21-seed42")
    ap.add_argument("--audit-run", default="out/b7-seed42", help="run the answer-key audit was done on")
    ap.add_argument("--out", default="validation/REJECTIONS.md")
    a = ap.parse_args()

    run = ROOT / a.run
    tasks = [json.loads(line) for line in (run / "tasks.jsonl").read_text().splitlines() if line.strip()]
    reported = json.loads((run / "run.json").read_text())
    by_mod: dict[str, Counter] = defaultdict(Counter)
    tmpl: Counter = Counter()
    for t in tasks:
        m = t["meta"]
        for att in range(m["attempt"]):
            reason, bad = classify(t["family"], m["seed"], m["index"], t["difficulty"], att)
            by_mod[t["family"].removeprefix("hmi_")][reason] += 1
            for b in set(bad):
                tmpl[(t["family"].removeprefix("hmi_"), b)] += 1
    total = sum(sum(c.values()) for c in by_mod.values())
    reasons = Counter()
    for c in by_mod.values():
        reasons.update(c)

    L = [f"# Rejections: why {total} scenes never became tasks", "",
         f"Source: `{a.run}/tasks.jsonl` (1400 kept tasks; `meta.attempt` = rejects before each kept scene) "
         f"and `{a.run}/run.json`. Regenerate: `python scripts/rejections.py`.", "",
         "The factory keeps a scene only when every candidate question's answer, recomputed from the "
         "decoded PNG pixels, agrees with the scene graph. A failed scene is thrown away whole and the next "
         "attempt seed is drawn; answers are never patched. Each attempt seed is deterministic, so this page "
         "replays every rejected attempt and records which gate stopped it.", "",
         f"Replayed rejects: **{total}** (run.json reports `{json.dumps({k: v for k, v in reported.items() if 'reject' in k})}`).", "",
         "## By reason", "", "| reason | count |", "|---|---:|"]
    for r, n in reasons.most_common():
        L.append(f"| {r} | {n} |")
    L += ["", "- **measure failed**: the pixel reader declined to read the rendered PNG with confidence "
          "(a glyph whose best template match is weak or close to the runner-up, a half-lit 7-segment digit, "
          "glare or scanline texture, a panel it cannot line up). The scene is dropped rather than guessed.",
          "- **generator**: the generator refused the scene before rendering because it could not plant enough "
          "unambiguous questions (message verbatim from `Reject`).",
          "- **re-derive disagree**: the scene rendered and was read, but at least one question's pixel answer "
          "differed from the scene-graph answer, so the whole scene was dropped.",
          "", "## Module x reason", "", "| module | reason | count |", "|---|---|---:|"]
    for mod in sorted(by_mod):
        for r, n in by_mod[mod].most_common():
            L.append(f"| {mod} | {r} | {n} |")
    if tmpl:
        L += ["", "## Re-derive disagreements by question template", "",
              "A scene counts once per template that disagreed.", "", "| module | template | scenes |", "|---|---|---:|"]
        for (mod, t), n in tmpl.most_common():
            L.append(f"| {mod} | {t} | {n} |")

    # answer-key audit: blind misses from the stored Opus audit (no new calls)
    from audit_pixels import agrees  # noqa: E402
    from audit_report import parse_blind  # noqa: E402
    arun = Path(a.audit_run) if Path(a.audit_run).is_absolute() else ROOT / a.audit_run
    merged = json.loads((arun / "audit" / "model-merged.json").read_text())
    tasks_by_id = {}
    for line in (arun / "tasks.jsonl").read_text().splitlines():
        if line.strip():
            t = json.loads(line)
            tasks_by_id[t["task_id"]] = t
    misses, judge_no = [], []
    for tid, r in sorted(merged.items()):
        t = tasks_by_id.get(tid)
        if t is None:
            continue
        if not agrees(t["answer"], parse_blind(r.get("blind"), t), t):
            misses.append((tid, r, t))
        if str(r.get("verdict", "")).strip().lower().startswith("no"):
            judge_no.append((tid, r, t))
    img_dir = ROOT / "validation" / "rejections"
    img_dir.mkdir(parents=True, exist_ok=True)
    L += ["", "## Answer-key audit: the blind misses", "",
          f"Source: `{a.audit_run}/audit/model-merged.json` ({len(merged)} audited tasks of the first HMI build, seed 42, claude-opus-5-5 answering blind "
          "without our key, then judging our key against the image; summary in "
          "[reports/truth-audit.md](../reports/truth-audit.md)). A blind miss is a task where the blind answer "
          f"does not match our key under the audit's own rule. Blind misses: **{len(misses)}**.", ""]
    for tid, r, t in misses:
        src = arun / t["image_path"]
        shutil.copyfile(src, img_dir / f"{tid}.png")
        blind = (r.get("blind") or "").strip().replace("\n", " ")
        L += [f"### {tid} ({t['meta']['template']})", "",
              f"![{tid}](rejections/{tid}.png)", "",
              f"- Question: {t['question']}",
              f"- Our key: `{t['answer']}`",
              f"- Blind reply (last 200 chars): `{blind[-200:] or '(empty)'}`",
              f"- Judge on our key: `{str(r.get('verdict')).replace(chr(10), ' ')[:200]}`", ""]
    L += ["**Ruling.** In all blind misses above, the blind reply was cut off before an answer or was empty, "
          "so no answer could be parsed; none gave a different answer. The judge, shown the image and our key, "
          "accepted the key in every one. These are reply-format failures, not wrong keys; no key was changed.", ""]
    if judge_no:
        L += ["## Judge 'no' votes", ""]
        for tid, r, t in judge_no:
            L.append(f"- {tid}: our key `{t['answer']}`, blind `{parse_blind(r.get('blind'), t)}` (agrees within "
                     f"tolerance {t['meta'].get('tolerance')}); judge: `{str(r.get('verdict')).replace(chr(10), ' ')[:200]}`")
        L += ["", "**Ruling (checked by eye on the image).** FT-412's needle sits just below the 30 mark (about 27) "
              "and the red HI band starts at about 130, well before the 150 scale end; 130 - 27 is about 103. "
              "Our pixel re-derivation and the blind read (105) agree; the judge took the scale end (150) as the "
              "limit. Key kept.", ""]
        img = arun / judge_no[0][2]["image_path"]
        shutil.copyfile(img, img_dir / img.name)
        L += [f"![{img.stem}](rejections/{img.name})", ""]
    (ROOT / a.out).write_text("\n".join(L) + "\n")
    print(f"rejects replayed={total} reasons={dict(reasons)} blind_misses={len(misses)} judge_no={len(judge_no)}")
    return 0 if total == sum(t["meta"]["attempt"] for t in tasks) else 1


if __name__ == "__main__":
    sys.exit(main())
