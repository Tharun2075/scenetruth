"""Render every published number from ONE canonical run snapshot (results/hmi-seed42/).

    python scripts/report.py            # or: make report

Reads only results/hmi-seed42/{tasks.jsonl.gz, <model>.jsonl.gz, MANIFEST.json} and
validation/blind-baseline/*.jsonl, and writes:
  reports/RESULTS.md, reports/leaderboard.md, reports/breakpoints.png,
  reports/SAFE-MODEL-MATRIX.md, reports/safe-model-matrix.png,
  validation/blind-baseline.md, and the README block between the results markers.
Accuracy = correct / scored rows; scored = status ok or unparsed, correct = scorer verdict (same rule as accuracy_table);
skipped / error rows are excluded and reported. Wilson 95% interval (z = 1.96).
"""
from __future__ import annotations

import gzip
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scenetruth.eval.breakpoints import (light_tokens, model_colour,  # noqa: E402
                                         write_reports)

SNAP = ROOT / "results" / "hmi-seed42"
RUN_NAME = "hmi-seed42 (seed 42, n 1400, 7 HMI modules x 200 tasks)"
SHORT = {"claude-opus-5-5": "Opus 5.5", "claude-sonnet-5-5": "Sonnet 5.5", "claude-haiku-5-5": "Haiku 5.5",
         "mlx-community/gemma-4-31b-it-4bit": "Gemma 4 31B (4-bit, local)",
         "mlx-community/Qwen2.5-VL-3B-Instruct-4bit": "Qwen2.5-VL-3B (4-bit, local)", "random": "random baseline"}
ORDER = list(SHORT)
MODULES = ["hmi_alarm_log", "hmi_annunciator", "hmi_gauge", "hmi_lcd", "hmi_pid_count", "hmi_shift_diff",
           "hmi_trend"]


def wilson(c: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = c / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, mid - half), min(1.0, mid + half))


def verdict(lo: float) -> str:
    return "SAFE" if lo >= 0.95 else "HUMAN-IN-THE-LOOP" if lo >= 0.80 else "UNSAFE"


def jl(path: Path) -> list[dict]:
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt") as f:
        return [json.loads(x) for x in f if x.strip()]


def load():
    tasks = {t["task_id"]: t for t in jl(SNAP / "tasks.jsonl.gz")}
    rows = []
    for p in sorted(SNAP.glob("*.jsonl.gz")):
        if p.name != "tasks.jsonl.gz":
            rows += jl(p)
    for r in rows:  # 'version' = exact model id; used as the key in our tables (leaderboard keeps 'model')
        r["mkey"] = r["version"] if r["model"] != "random" else "random"
    return tasks, rows


def tally(rows):
    t = defaultdict(lambda: {"ok": 0, "unparsed": 0, "skipped": 0, "error": 0, "correct": 0})
    for r in rows:
        for key in ((r["mkey"], "ALL"), (r["mkey"], r["family"])):
            t[key][r["status"]] += 1
            t[key]["correct"] += int(r["correct"]) if r["status"] in ("ok", "unparsed") else 0
    return t


def scored(cell):
    return cell["ok"] + cell["unparsed"]


def pct(x: float) -> str:
    return f"{100 * x:.2f}%"


def models_in(t):
    ms = {m for m, _ in t if scored(t[(m, "ALL")])}
    return [m for m in ORDER if m in ms] + sorted(ms - set(ORDER))


def results_md(t, manifest) -> str:
    L = ["# Results", "", f"Canonical run: `{RUN_NAME}`. Every number below is computed by `scripts/report.py` "
         "from the snapshot in `results/hmi-seed42/` (sha256 of each file in `MANIFEST.json`).", "",
         "Accuracy = correct / scored; scored = status ok + unparsed (the reply has no clean ANSWER line); "
         "`correct` is the repo scorer's verdict (`scenetruth/scoring.py`), which still credits an unparsed reply "
         "whose text contains the right answer (Gemma: 6 such rows). Same rule as `accuracy_table`. "
         "Skipped rows (model offline / not run) are excluded and counted here. "
         "A model with fewer than 1400 scored rows is a PARTIAL run and is labelled so.", "",
         "| model | scored n | correct | accuracy | Wilson 95% CI | unparsed | skipped | coverage |",
         "|---|---|---|---|---|---|---|---|"]
    for m in models_in(t):
        c = t[(m, "ALL")]
        n = scored(c)
        lo, hi = wilson(c["correct"], n)
        cov = "complete" if n == 1400 else f"PARTIAL ({n}/1400)"
        L.append(f"| {SHORT.get(m, m)} (`{m}`) | {n} | {c['correct']} | {pct(c['correct'] / n)} | "
                 f"{pct(lo)} - {pct(hi)} | {c['unparsed']} | {c['skipped'] + c['error']} | {cov} |")
    L += ["", "Excluded: " + "; ".join(f"`{m}` ({k})" for m, k in manifest.get("excluded", {}).items()), "",
          "## Per module (accuracy, scored n)", "",
          "| module | " + " | ".join(SHORT.get(m, m) for m in models_in(t)) + " |",
          "|---|" + "---|" * len(models_in(t))]
    for f in MODULES:
        cells = []
        for m in models_in(t):
            c = t.get((m, f))
            n = scored(c) if c else 0
            cells.append(f"{pct(c['correct'] / n)} (n={n})" if n else "-")
        L.append(f"| {f} | " + " | ".join(cells) + " |")
    L += ["", "Partial runs (Gemma, Qwen) cover different task subsets, so their per-module numbers are not "
          "comparable with each other or with the complete runs.", ""]
    return "\n".join(L)


def matrix(t):
    out = []
    for m in models_in(t):
        if m == "random":
            continue
        for f in MODULES:
            c = t.get((m, f))
            n = scored(c) if c else 0
            if not n:
                continue
            lo, hi = wilson(c["correct"], n)
            out.append({"model": m, "module": f, "c": c["correct"], "n": n, "acc": c["correct"] / n,
                        "lo": lo, "hi": hi, "verdict": verdict(lo)})
    return out


def matrix_md(mx) -> str:
    L = ["# Safe-model matrix", "",
         f"Which model can read which control-room screen unattended. Source: `{RUN_NAME}`, rendered by "
         "`scripts/report.py` from `results/hmi-seed42/`.", "",
         "Verdict on the LOWER bound of the Wilson 95% interval (z = 1.96), so a small n cannot earn SAFE:",
         "", "- **SAFE**: CI low >= 95%", "- **HUMAN-IN-THE-LOOP**: CI low 80% to < 95%",
         "- **UNSAFE**: CI low < 80%", "",
         "Scope: synthetic screens, levels 1-10 pooled (harder levels pull the bound down), one prompt, "
         "temperature 0 / effort low. A SAFE verdict here is necessary, not sufficient, for plant use "
         "(see `docs/INDUSTRY-MAPPING.md`).", "",
         "No cost-per-1000-reads column: the canonical run logged answers but not per-call token usage, "
         "and the brief allows cost only from logged usage. (The text-only baseline in "
         "`validation/blind-baseline.md` does log usage per row.)", ""]
    ms = list(dict.fromkeys(r["model"] for r in mx))
    L += ["## Verdict grid", "", "| module | " + " | ".join(SHORT.get(m, m) for m in ms) + " |",
          "|---|" + "---|" * len(ms)]
    idx = {(r["model"], r["module"]): r for r in mx}
    for f in MODULES:
        L.append(f"| {f} | " + " | ".join(
            f"**{idx[(m, f)]['verdict']}** {pct(idx[(m, f)]['acc'])}" if (m, f) in idx else "-" for m in ms) + " |")
    L += ["", "## Full table", "", "| module | model | correct / n | accuracy | Wilson 95% CI | verdict |",
          "|---|---|---|---|---|---|"]
    for r in mx:
        part = "" if r["n"] >= 200 else " (partial run)"
        L.append(f"| {r['module']} | {SHORT.get(r['model'], r['model'])}{part} | {r['c']} / {r['n']} | "
                 f"{pct(r['acc'])} | {pct(r['lo'])} - {pct(r['hi'])} | {r['verdict']} |")
    safe = defaultdict(list)
    for r in mx:
        safe[r["verdict"]].append(f"{r['module']} x {SHORT.get(r['model'], r['model'])}")
    L += ["", "## Headline", "",
          f"- SAFE cells ({len(safe['SAFE'])}): " + (", ".join(safe["SAFE"]) or "none"),
          f"- HUMAN-IN-THE-LOOP cells ({len(safe['HUMAN-IN-THE-LOOP'])}): "
          + (", ".join(safe["HUMAN-IN-THE-LOOP"]) or "none"),
          f"- UNSAFE cells: {len(safe['UNSAFE'])}", "",
          "![safe-model matrix](safe-model-matrix.png)", ""]
    return "\n".join(L)


def matrix_png(mx, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    tok = light_tokens()
    col = {"SAFE": tok["success"], "HUMAN-IN-THE-LOOP": tok["warn"], "UNSAFE": tok["error"]}
    ms = list(dict.fromkeys(r["model"] for r in mx))
    idx = {(r["model"], r["module"]): r for r in mx}
    fig, ax = plt.subplots(figsize=(1.9 * len(ms) + 2.2, 5.2), facecolor=tok["bg"])
    ax.set_facecolor(tok["bg"])
    for j, f in enumerate(MODULES):
        for i, m in enumerate(ms):
            r = idx.get((m, f))
            if r is None:
                continue
            ax.add_patch(plt.Rectangle((i, j), 0.96, 0.92, color=col[r["verdict"]]))
            label = {"HUMAN-IN-THE-LOOP": "HITL"}.get(r["verdict"], r["verdict"])
            ax.text(i + 0.48, j + 0.46, f"{label}\n{100 * r['acc']:.1f}%  n={r['n']}\nCI low {100 * r['lo']:.1f}%",
                    ha="center", va="center", fontsize=7.5, color=tok["bg"])
    ax.set_xlim(0, len(ms))
    ax.set_ylim(len(MODULES), 0)
    ax.set_xticks([i + 0.48 for i in range(len(ms))],
                  [SHORT.get(m, m).replace(" (", "\n(") for m in ms], fontsize=8, color=tok["ink"])
    ax.set_yticks([j + 0.46 for j in range(len(MODULES))], [f.replace("hmi_", "") for f in MODULES],
                  fontsize=9, color=tok["ink"])
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("Safe-model matrix: verdict on Wilson 95% CI lower bound (SAFE >= 95%, HITL 80-95%, UNSAFE < 80%)",
                 fontsize=9, color=tok["ink"], loc="left")
    fig.tight_layout()
    fig.savefig(path, dpi=130, facecolor=tok["bg"])
    plt.close(fig)


def blind_md(tasks, rows) -> str | None:
    bdir = ROOT / "validation" / "blind-baseline"
    files = sorted(bdir.glob("*.jsonl"))
    if not files:
        return None
    from scenetruth.eval.adapters import PRICES
    rnd = defaultdict(lambda: [0, 0])  # random baseline, same 1400 tasks
    rnd_t = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["mkey"] == "random":
            tpl = tasks[r["task_id"]]["meta"].get("template")
            for k, d in ((r["family"], rnd), ((r["family"], tpl), rnd_t)):
                d[k][0] += int(r["correct"])
                d[k][1] += 1
    L = ["# Blind text-only baseline", "",
         "Question: how much of each module can a model answer from the question text alone, with NO image? "
         "If a module scores well above random without the image, its questions leak the answer.", "",
         "Method: `scripts/blind_baseline.py` sends the same prompt as the real eval (same options and format "
         "hint) but no image, plus one line saying no image is attached and asking for a best guess. "
         "Effort low, all 1400 tasks of the canonical run, one call per task. Random = the seeded random "
         "baseline of the canonical run on the same tasks. Raw rows (with per-call token usage): "
         "`validation/blind-baseline/<model>.jsonl`.", ""]
    leaks = []
    for p in files:
        br = jl(p)
        m = br[0]["model"]
        pi, po = PRICES[m]
        tin, tout = sum(r["tokens_in"] for r in br), sum(r["tokens_out"] for r in br)
        usd = (tin * pi + tout * po) / 1e6
        c = sum(r["correct"] for r in br)
        L += [f"## {SHORT.get(m, m)} (`{m}`), n = {len(br)}", "",
              f"Overall {c}/{len(br)} = {pct(c / len(br))} vs random {pct(sum(v[0] for v in rnd.values()) / 1400)}. "
              f"Logged usage: {tin} input + {tout} output tokens = ${usd:.4f} at the repo price table "
              f"(`scenetruth/eval/adapters.py` PRICES), ${1000 * usd / len(br):.4f} per 1000 reads.", "",
              "| module | blind correct / n | blind acc | random acc | blind - random | flag (> random + 10 pts) |",
              "|---|---|---|---|---|---|"]
        bym, byt = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
        for r in br:
            bym[r["family"]][0] += int(r["correct"])
            bym[r["family"]][1] += 1
            byt[(r["family"], r["template"])][0] += int(r["correct"])
            byt[(r["family"], r["template"])][1] += 1
        for f in MODULES:
            bc, bn = bym[f]
            ra = rnd[f][0] / rnd[f][1]
            d = bc / bn - ra
            L.append(f"| {f} | {bc} / {bn} | {pct(bc / bn)} | {pct(ra)} | {100 * d:+.1f} pts | "
                     f"{'LEAK' if d > 0.10 else '-'} |")
            if d > 0.10:
                for (ff, tpl), (tc, tn) in sorted(byt.items()):
                    rc, rn = rnd_t[(ff, tpl)]
                    if ff == f and tn >= 5 and tc / tn - (rc / rn if rn else 0) > 0.10:
                        leaks.append((m, f, tpl, tc, tn, rc, rn))
        L.append("")
    L += ["## Leaking templates", "",
          "For each flagged module: templates with n >= 5 whose blind accuracy beats the random baseline on "
          "the same template by more than 10 points. Generators are NOT changed here; this is the list to fix.",
          ""]
    if leaks:
        L += ["| model | module | template | blind correct / n | random correct / n |", "|---|---|---|---|---|"]
        L += [f"| {SHORT.get(m, m)} | {f} | `{tpl}` | {tc} / {tn} ({pct(tc / tn)}) | {rc} / {rn} "
              f"({pct(rc / rn) if rn else '-'}) |" for m, f, tpl, tc, tn, rc, rn in leaks]
    else:
        L.append("None: no module is more than 10 points above random without the image.")
    return "\n".join(L) + "\n"


def readme_block(t, mx) -> str:
    def acc(m):
        c = t[(m, "ALL")]
        return c["correct"], scored(c)
    parts = []
    for m in models_in(t):
        c, n = acc(m)
        tag = "" if n == 1400 else f", PARTIAL {n}/1400 scored"
        parts.append(f"{SHORT.get(m, m)} {pct(c / n)} ({c}/{n}{tag})")
    nsafe = sum(r["verdict"] == "SAFE" for r in mx)
    return ("Canonical run `hmi-seed42`; every number here is rendered by `make report` from `results/hmi-seed42/` "
            "(see `reports/RESULTS.md`).\n\n" + "; ".join(parts) + ".\n\n"
            f"{nsafe} of {len(mx)} module x model cells are SAFE for unattended reading "
            "(Wilson 95% lower bound >= 95%; `reports/SAFE-MODEL-MATRIX.md`). "
            "Gauges and alarm logs are where models break first.\n")


def main() -> int:
    tasks, rows = load()
    manifest = json.loads((SNAP / "MANIFEST.json").read_text())
    t = tally(rows)
    (ROOT / "reports" / "RESULTS.md").write_text(results_md(t, manifest))
    write_reports(rows, ROOT / "reports")
    lb = ROOT / "reports" / "leaderboard.md"
    lb.write_text(lb.read_text().replace(
        "# Leaderboard\n", f"# Leaderboard\n\nRun: `{RUN_NAME}`, rendered by `scripts/report.py` from "
        "`results/hmi-seed42/`. Exact decimals and Wilson intervals: `RESULTS.md`. Partial runs (fewer "
        "than 200 scored per module) are not comparable with complete ones.\n", 1))
    mx = matrix(t)
    (ROOT / "reports" / "SAFE-MODEL-MATRIX.md").write_text(matrix_md(mx))
    matrix_png(mx, ROOT / "reports" / "safe-model-matrix.png")
    b = blind_md(tasks, rows)
    if b:
        (ROOT / "validation" / "blind-baseline.md").write_text(b)
    rd = ROOT / "README.md"
    txt = rd.read_text()
    new = re.sub(r"(<!-- results:start -->\n).*?(<!-- results:end -->)", lambda m: m.group(1) + readme_block(t, mx)
                 + m.group(2), txt, flags=re.S)
    rd.write_text(new)
    print("wrote reports/RESULTS.md, leaderboard.md, breakpoints.png, SAFE-MODEL-MATRIX.md, safe-model-matrix.png"
          + (", validation/blind-baseline.md" if b else "") + ("" if new != txt else " (README block unchanged)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
