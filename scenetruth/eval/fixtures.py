"""Tiny self-rendered bar-chart tasks used until/besides the real generator (and in tests)."""
from __future__ import annotations

import json
import random
from pathlib import Path

LABELS = ["A", "B", "C", "D", "E", "F", "G", "H"]


def make_fixture_tasks(out_dir: str | Path, n: int = 8, seed: int = 7) -> Path:
    """Render n bar charts into out_dir and write tasks.jsonl. Difficulty = number of bars."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from scenetruth.eval.breakpoints import chart_palette
    out = Path(out_dir)
    (out / "images").mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    lines = []
    for i in range(n):
        k = 3 + i % 5  # 3..7 bars
        vals = rng.sample(range(2, 40), k)
        fig, ax = plt.subplots(figsize=(4, 3))
        ax.bar(LABELS[:k], vals, color=chart_palette()[0])
        ax.set_ylim(0, 42)
        fig.tight_layout()
        rel = f"images/bar_{i:03d}.png"
        fig.savefig(out / rel, dpi=80, metadata={"Software": None})
        plt.close(fig)
        if i % 2 == 0:
            q, at, ch = "Which bar is the tallest?", "choice", LABELS[:k]
            ans = LABELS[vals.index(max(vals))]
        else:
            q, at, ch = "What is the height of the tallest bar?", "int", None
            ans = str(max(vals))
        lines.append(json.dumps({
            "task_id": f"fx{i:03d}", "family": "bar_chart", "difficulty": k,
            "image_path": rel, "question": q, "answer_type": at, "choices": ch,
            "answer": ans, "meta": {"values": vals}}))
    (out / "tasks.jsonl").write_text("\n".join(lines) + "\n")
    return out
