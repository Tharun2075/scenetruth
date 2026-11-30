"""Smoke: 10 tasks over all 7 modules (mid difficulties) from b8-seed42, every covered Bedrock vision model."""
import sys
import tempfile

from scenetruth.eval.adapters import make_adapters
from scenetruth.eval.runner import load_tasks, run_eval

MODELS = ["qwen.qwen3-vl-235b-a22b", "google.gemma-3-27b-it", "google.gemma-3-4b-it",
          "mistral.mistral-large-3-675b-instruct", "moonshotai.kimi-k2.5"]
tasks = load_tasks(sys.argv[1])
fams = sorted({t.family for t in tasks})
pick, want = [], [(fams[i % len(fams)], [3, 5, 7, 4, 6, 8, 2, 9, 5, 6][i]) for i in range(10)]
for fam, d in want:
    pick.append(next(t for t in tasks if t.family == fam and t.difficulty == d and t not in pick))
run_eval(pick, make_adapters([f"bedrock:{m}" for m in MODELS]), "results/bedrock/smoke", "out/cache")
