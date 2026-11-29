"""Accuracy by difficulty, break-points, plots and leaderboard."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path


# Fixed colour per model family, from the brand lock (brand-tokens/chart-palette.json), so every
# chart and every run uses the same legend colours.
_TOKENS = Path(__file__).resolve().parents[2] / "brand-tokens"


def chart_palette() -> list[str]:
    return json.loads((_TOKENS / "chart-palette.json").read_text())["chart"]


def light_tokens() -> dict[str, str]:
    return json.loads((_TOKENS / "tokens.json").read_text())["light"]


_TEAL, _GREY, _AMBER, _PINK, _VIOLET, _RED = chart_palette()
MODEL_COLOURS = [("random", _GREY), ("oracle", _GREY), ("haiku", _VIOLET), ("sonnet", _AMBER), ("opus", _TEAL),
                 ("qwen", _RED), ("local", _RED), ("gemma", _PINK), ("gemini", _RED)]


def model_colour(model: str, i: int = 0) -> str:
    low = model.lower()
    for key, c in MODEL_COLOURS:
        if key in low:
            return c
    pal = chart_palette()
    return pal[i % len(pal)]


def accuracy_table(rows: list[dict]) -> dict:
    """{family: {model: {difficulty: (n_correct, n)}}}; skipped/error rows are excluded."""
    t: dict = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0])))
    for r in rows:
        if r["status"] not in ("ok", "unparsed"):
            continue
        c = t[r["family"]][r["model"]][r["difficulty"]]
        c[0] += int(r["correct"])
        c[1] += 1
    return t


def first_below(by_diff: dict, thr: float = 0.5):
    """First difficulty (ascending) whose accuracy < thr, else None."""
    for d in sorted(by_diff):
        c, n = by_diff[d]
        if n and c / n < thr:
            return d
    return None


def binary_search_breakpoint(accuracy_at, lo: int, hi: int, thr: float = 0.5):
    """Smallest integer dial in [lo, hi] with accuracy < thr, assuming accuracy falls with
    difficulty. accuracy_at(d) -> float (generates tasks at dial d and evaluates). None if
    even hi stays at or above thr; lo if lo is already below."""
    if accuracy_at(hi) >= thr:
        return None
    while lo < hi:
        mid = (lo + hi) // 2
        if accuracy_at(mid) < thr:
            hi = mid
        else:
            lo = mid + 1
    return lo


def plot_breakpoints(rows: list[dict], path: str | Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t = accuracy_table(rows)
    fams = sorted(t)
    if not fams:
        return
    cols = min(3, len(fams))
    nr = (len(fams) + cols - 1) // cols
    fig, axes = plt.subplots(nr, cols, figsize=(4.2 * cols, 3.2 * nr), squeeze=False)
    for ax in axes.flat[len(fams):]:
        ax.axis("off")
    all_models = sorted({m for f in t.values() for m in f})
    color = {m: model_colour(m, i) for i, m in enumerate(all_models)}  # fixed colour per model, every chart
    for ax, fam in zip(axes.flat, fams):
        for model, bd in sorted(t[fam].items()):
            ds = sorted(bd)
            ax.plot(ds, [bd[d][0] / bd[d][1] for d in ds], marker="o", label=model,
                    color=color[model])
            bp = first_below(bd)
            if bp is not None:
                ax.axvline(bp, ls=":", lw=0.8, alpha=0.6, color=color[model])
        ax.axhline(0.5, color=_GREY, lw=0.8, ls="--")
        ax.set(title=fam, xlabel="difficulty", ylabel="accuracy", ylim=(-0.02, 1.02))
    handles, labels = axes.flat[0].get_legend_handles_labels()
    spare = axes.flat[len(fams)] if len(fams) < axes.size else None
    if spare is not None:  # one shared legend in the empty panel keeps the curves readable
        spare.legend(handles, labels, loc="center", fontsize=10, frameon=False)
        fig.tight_layout()
    else:
        fig.legend(handles, labels, loc="lower center", ncol=len(labels), fontsize=8, frameon=False)
        fig.tight_layout(rect=(0, 0.05, 1, 1))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def leaderboard_md(rows: list[dict]) -> str:
    t = accuracy_table(rows)
    skipped = defaultdict(int)
    for r in rows:
        if r["status"] in ("skipped", "error"):
            skipped[r["model"]] += 1
    models = sorted({m for f in t.values() for m in f})
    lines = ["# Leaderboard", "", "Accuracy per family (n in brackets); break-point = first "
             "difficulty with accuracy < 50%.", ""]
    lines += ["| family | " + " | ".join(models) + " | max spread |",
              "|---|" + "---|" * (len(models) + 1)]
    for fam in sorted(t):
        cells, accs = [], []
        for m in models:
            bd = t[fam].get(m)
            if not bd:
                cells.append("n/a")
                continue
            c = sum(v[0] for v in bd.values())
            n = sum(v[1] for v in bd.values())
            accs.append(c / n)
            bp = first_below(bd)
            cells.append(f"{c / n:.0%} ({n}); bp={bp if bp is not None else '-'}")
        spread = f"{(max(accs) - min(accs)) * 100:.0f} pts" if len(accs) > 1 else "-"
        lines.append(f"| {fam} | " + " | ".join(cells) + f" | {spread} |")
    lines += ["", "## Accuracy by difficulty", ""]
    for fam in sorted(t):
        ds = sorted({d for m in t[fam].values() for d in m})
        lines += [f"### {fam}", "", "| model | " + " | ".join(str(d) for d in ds) + " |",
                  "|---|" + "---|" * len(ds)]
        for m in models:
            bd = t[fam].get(m)
            if bd:
                lines.append(f"| {m} | " + " | ".join(
                    f"{bd[d][0] / bd[d][1]:.0%}" if d in bd else "-" for d in ds) + " |")
        lines.append("")
    if skipped:
        lines += ["## Skipped / errored (excluded from accuracy)", ""]
        lines += [f"- {m}: {n} tasks" for m, n in sorted(skipped.items())]
    return "\n".join(lines) + "\n"


def write_reports(rows: list[dict], reports_dir: str | Path) -> None:
    d = Path(reports_dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / "leaderboard.md").write_text(leaderboard_md(rows))
    plot_breakpoints(rows, d / "breakpoints.png")
