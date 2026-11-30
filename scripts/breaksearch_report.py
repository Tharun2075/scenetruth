"""Merge per-model break-point searches (d1-d14) into reports/breaksearch.md, .jsonl and .png.

usage: python scripts/breaksearch_report.py out/b33/bs-haiku out/b33/bs-sonnet ...
Each dir holds breaksearch.jsonl from `python -m scenetruth.eval.cli breaksearch --upto 14`.
Colours come from brand-tokens/chart-palette.json (BRAND.lock) via breakpoints.model_colour.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scenetruth.eval.breakpoints import _GREY, model_colour  # noqa: E402

ORDER = ["opus", "sonnet", "haiku", "kimi"]


def load(dirs: list[str]) -> list[dict]:
    res = []
    for d in dirs:
        for line in (Path(d) / "breaksearch.jsonl").read_text().splitlines():
            r = json.loads(line)
            r["probes"] = {int(k): tuple(v) for k, v in r["probes"].items()}
            res.append(r)
    return res


def _rank(model: str) -> int:
    return next((i for i, k in enumerate(ORDER) if k in model.lower()), len(ORDER))


def _bp(r: dict) -> str:
    return str(r["breakpoint"]) if r["breakpoint"] is not None else f">{max(r['probes'])}"


def table_md(res: list[dict]) -> str:
    models = sorted({r["model"] for r in res}, key=_rank)
    fams = sorted({r["family"] for r in res})
    by = {(r["model"], r["family"]): r for r in res}
    head = "| module | " + " | ".join(m.replace("moonshotai.", "") for m in models) + " |"
    rows = [head, "|---|" + "---|" * len(models)]
    for f in fams:
        rows.append(f"| {f} | " + " | ".join(_bp(by[(m, f)]) if (m, f) in by else "-" for m in models) + " |")
    return "\n".join(rows)


def detail_md(res: list[dict]) -> str:
    rows = ["| model | module | break-point | probed bins (correct/n) |", "|---|---|---|---|"]
    for r in sorted(res, key=lambda r: (_rank(r["model"]), r["family"])):
        bins = ", ".join(f"d{d}: {c}/{n}" for d, (c, n) in sorted(r["probes"].items()))
        rows.append(f"| {r['model']} | {r['family']} | {_bp(r)} | {bins} |")
    return "\n".join(rows)


def plot(res: list[dict], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fams = sorted({r["family"] for r in res})
    models = sorted({r["model"] for r in res}, key=_rank)
    color = {m: model_colour(m, i) for i, m in enumerate(models)}
    fig, axes = plt.subplots(2, 4, figsize=(16.8, 6.4), squeeze=False)
    for ax, fam in zip(axes.flat, fams):
        for r in sorted((r for r in res if r["family"] == fam), key=lambda r: _rank(r["model"])):
            ds = sorted(r["probes"])
            ax.plot(ds, [r["probes"][d][0] / r["probes"][d][1] for d in ds], marker="o", color=color[r["model"]],
                    label=r["model"].replace("moonshotai.", ""))
            if r["breakpoint"] is not None:
                ax.axvline(r["breakpoint"], ls=":", lw=0.9, alpha=0.7, color=color[r["model"]])
        ax.axhline(0.5, color=_GREY, lw=0.8, ls="--")
        ax.set(title=fam, xlabel="difficulty", ylabel="probe accuracy", ylim=(-0.02, 1.02), xlim=(0.5, 14.5))
    spare = axes.flat[len(fams)]
    handles, labels = axes.flat[0].get_legend_handles_labels()
    spare.axis("off")
    spare.legend(handles, labels, loc="center", fontsize=10, frameon=False,
                 title="dotted line = break-point\n(first bin < 50%)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main(argv: list[str]) -> int:
    res = load(argv)
    rep = ROOT / "reports"
    (rep / "breaksearch.jsonl").write_text("".join(
        json.dumps({**r, "probes": {str(k): list(v) for k, v in sorted(r["probes"].items())}}) + "\n"
        for r in sorted(res, key=lambda r: (_rank(r["model"]), r["family"]))))
    md = ["# Break-point search, HMI modules, difficulty d1-d14", "",
          "Break-point = first difficulty where probe accuracy drops below 50%. `>14` = never below 50% up to d14.",
          "Binary search over each module's real levels (d1-d10 plus the hard tier d11-d14; gauge, trend, annunciator "
          "and shift_diff have no d9-d10). Probe tasks use fresh seeds, separate from the seed-42 n=1400 eval "
          "(dense sweep: leaderboard.md, breakpoints.png).",
          "k = 20 tasks per probed bin for Haiku 5.5 and Kimi K2.5 (Bedrock), k = 10 for Sonnet 5.5 and Opus 5.5 "
          "(spend cap). Small k: one bin can sit below a harder one (e.g. Sonnet annunciator d13 0/10, d14 2/10).",
          "", "![break-point search d1-d14](breaksearch.png)", "", "## Break-point per module", "", table_md(res), "",
          "## Every probed bin", "", detail_md(res), ""]
    (rep / "breaksearch.md").write_text("\n".join(md))
    plot(res, rep / "breaksearch.png")
    print("wrote reports/breaksearch.md, breaksearch.jsonl, breaksearch.png")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
