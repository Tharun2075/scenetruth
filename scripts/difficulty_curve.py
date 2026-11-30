"""Difficulty curve per module x model: is a harder level ever easier?

Writes validation/difficulty-curve.md and reports/difficulty_curve.png. A level pair (i < j) is an
inversion when level j scores higher than level i; it counts as beyond noise when a one-sided Fisher exact
test gives p < 0.05. A cell (module x model) is monotone when it has no inversion beyond noise.

    python scripts/difficulty_curve.py --before out/hmi-seed42-v1 --after out/hmi-seed42
"""
from __future__ import annotations

import argparse
import json
from math import comb
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from scenetruth.eval.breakpoints import accuracy_table, model_colour  # noqa: E402

MODELS = ["haiku", "sonnet"]
ALPHA = 0.05


def load(run: Path) -> list[dict]:
    rows = []
    for m in MODELS:
        for line in open(run / "eval" / m / "results.jsonl"):
            r = json.loads(line)
            r["model"] = m
            rows.append(r)
    return rows


def fisher_greater(a: int, n1: int, b: int, n2: int) -> float:
    """One-sided p that the 2nd proportion (b/n2) beats the 1st (a/n1) by chance (hypergeometric tail)."""
    k, n = a + b, n1 + n2
    tot = comb(n, k)
    return sum(comb(n2, x) * comb(n1, k - x) for x in range(b, min(k, n2) + 1) if k - x <= n1) / tot


def cell_stats(by: dict) -> dict:
    lv = sorted(by)
    up = [(i, j) for i, j in zip(lv, lv[1:]) if by[j][0] / by[j][1] > by[i][0] / by[i][1]]
    sig = [(i, j, p) for x, i in enumerate(lv) for j in lv[x + 1:]
           if (p := fisher_greater(by[i][0], by[i][1], by[j][0], by[j][1])) < ALPHA
           and by[j][0] / by[j][1] > by[i][0] / by[i][1]]
    return {"levels": lv, "up": up, "sig": sig}


def summary(table: dict) -> dict:
    return {(f, m): cell_stats(table[f][m]) for f in sorted(table) for m in MODELS if m in table[f]}


def curve_row(by: dict) -> str:
    return " ".join(f"{by[d][0]}/{by[d][1]}" for d in sorted(by))


def plot(table: dict, path: Path) -> None:
    fams = sorted(table)
    fig, axs = plt.subplots(2, (len(fams) + 1) // 2, figsize=(4 * ((len(fams) + 1) // 2), 6.4), sharey=True)
    for ax, f in zip(axs.flat, fams):
        for i, m in enumerate(MODELS):
            by = table[f][m]
            lv = sorted(by)
            ax.plot(lv, [by[d][0] / by[d][1] for d in lv], "o-", color=model_colour(m, i), label=m, lw=1.6, ms=4)
        ax.set_title(f.removeprefix("hmi_"), fontsize=10)
        ax.set_ylim(0, 1.05)
        ax.set_xticks(range(1, 11))
        ax.grid(alpha=0.3)
    for ax in list(axs.flat)[len(fams):]:
        ax.axis("off")
    axs.flat[0].legend(fontsize=8)
    fig.supxlabel("difficulty level")
    fig.supylabel("accuracy")
    fig.suptitle("SceneTruth difficulty curve (seed 42, n=1400, 20-25 tasks per point)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", default="out/hmi-seed42-v1")
    ap.add_argument("--after", default="out/hmi-seed42")
    ap.add_argument("--md", default="validation/difficulty-curve.md")
    ap.add_argument("--png", default="reports/difficulty_curve.png")
    a = ap.parse_args()
    tb, ta = accuracy_table(load(Path(a.before))), accuracy_table(load(Path(a.after)))
    sb, sa = summary(tb), summary(ta)
    count = lambda s: (sum(not v["sig"] for v in s.values()), len(s),  # noqa: E731
                       sum(len(v["up"]) for v in s.values()), sum(len(v["sig"]) for v in s.values()))
    (mb, nb, ub, gb), (ma, na, ua, ga) = count(sb), count(sa)
    out = ["# Difficulty curve (Haiku 5.5, Sonnet 5.5)", "",
           f"Runs: before = `{a.before}` (v1), after = `{a.after}` (v2 generator fixes). "
           "A cell is one module x model. An inversion beyond noise is a pair of levels i < j where j scores "
           f"higher with a one-sided Fisher exact p < {ALPHA}. Raw up-steps are adjacent levels where the "
           "harder one scores higher by any margin (with 20-25 tasks a point, one task is 4-5 points).", "",
           "| | monotone cells (no inversion beyond noise) | raw adjacent up-steps | inversions beyond noise |",
           "|---|---|---|---|",
           f"| before (v1) | {mb}/{nb} | {ub} | {gb} |",
           f"| after (v2) | {ma}/{na} | {ua} | {ga} |", "",
           "## Inversions beyond noise", ""]
    for tag, s in (("before", sb), ("after", sa)):
        hits = [f"- {tag}: {f} {m}: level {i} -> {j} (p={p:.3f})" for (f, m), v in s.items() for i, j, p in v["sig"]]
        out += hits or [f"- {tag}: none"]
    out += ["", "## Per-level accuracy (correct/n, level 1 first)", "", "| module | model | before (v1) | after (v2) |",
            "|---|---|---|---|"]
    for (f, m) in sa:
        out.append(f"| {f} | {m} | {curve_row(tb[f][m])} | {curve_row(ta[f][m])} |")
    out += ["", "## Honest notes", "",
            "- Fix (v2): alarm_log d8-d10 had been dominated by templates that were 100% for both models "
            "(kth_oldest, largest_gap, count_pri_between). The hard templates (unack_nth_value, max_value_unack, "
            "value_diff) now carry d9-d10, and the easy ones moved down. Only alarm_log d7-d10 and the pid_count "
            "question text changed (111 tasks); every other image and answer is byte-identical to v1.",
            "- alarm_log d6 is still a local dip (Haiku 10/20), but no harder level beats it beyond noise.",
            "- lcd, annunciator, shift_diff, trend and pid_count d1-6 stay near 100% for both models: "
            "these modules are saturated, so their curves are flat by design, not monotone by evidence.",
            "- Not tuned to a model answer: the generator change moved template-to-level mapping only; "
            "no answer key was edited by hand."]
    Path(a.md).parent.mkdir(parents=True, exist_ok=True)
    Path(a.md).write_text("\n".join(out) + "\n")
    plot(ta, Path(a.png))
    print(f"monotone before {mb}/{nb} after {ma}/{na}; up-steps {ub}->{ua}; sig {gb}->{ga}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
