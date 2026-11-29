"""Blind text-only baseline: ask a Claude model every question WITHOUT the image.

Measures how much of each module can be answered from the question text alone
(answer-prior leakage). Resumable: rows already in the output file are skipped,
so a long run can be split into several invocations of at most --max-seconds.

usage:
  ANTHROPIC_API_KEY=... python scripts/blind_baseline.py --run out/hmi-seed42 \
      --model claude-haiku-5-5 --out validation/blind-baseline/haiku.jsonl [--sample 700]

Each row logs its own token usage, so cost is computed from logged usage only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scenetruth.eval.adapters import PRICES  # noqa: E402
from scenetruth.eval.cli import stratified  # noqa: E402
from scenetruth.eval.prompt import build_prompt, parse_answer  # noqa: E402
from scenetruth.eval.runner import load_tasks  # noqa: E402
from scenetruth.scoring import score  # noqa: E402

BLIND_NOTE = ("No image is attached. Answer from the question text alone; "
              "if you cannot know, give your single best guess.\n")


def blind_prompt(task) -> str:
    return BLIND_NOTE + build_prompt(task).replace("You are shown an image and a question about it.\n", "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sample", type=int, default=None, help="stratified N (equal per module x level)")
    ap.add_argument("--cap", type=float, default=float(os.environ.get("SCENETRUTH_SPEND_CAP", "4")))
    ap.add_argument("--spent-before", type=float, default=0.0, help="USD already spent by other blind runs")
    ap.add_argument("--max-seconds", type=float, default=540)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()

    import anthropic
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"], max_retries=5)
    tasks = load_tasks(a.run)
    if a.sample:
        tasks = stratified(tasks, a.sample)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done, tin, tout = set(), 0, 0
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add(r["task_id"])
            tin += r["tokens_in"]
            tout += r["tokens_out"]
    pi, po = PRICES[a.model]
    usd = lambda: (tin * pi + tout * po) / 1e6  # noqa: E731
    todo = [t for t in tasks if t.task_id not in done]
    lock, t0, stop = threading.Lock(), time.monotonic(), threading.Event()

    def one(t):
        nonlocal tin, tout
        if stop.is_set():
            return None
        if time.monotonic() - t0 > a.max_seconds or a.spent_before + usd() >= a.cap:
            stop.set()
            return None
        r = client.messages.create(model=a.model, max_tokens=2048,
                                   output_config={"effort": "low"},
                                   messages=[{"role": "user", "content": blind_prompt(t)}])
        text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        pred = parse_answer(text, t)
        row = {"task_id": t.task_id, "family": t.family, "difficulty": t.difficulty,
               "template": t.meta.get("template"), "model": a.model, "answer": t.answer,
               "pred": pred, "correct": bool(score(t, text)),
               "status": "ok" if pred is not None else "unparsed",
               "tokens_in": r.usage.input_tokens, "tokens_out": r.usage.output_tokens,
               "response": text[-400:]}
        with lock:
            tin += row["tokens_in"]
            tout += row["tokens_out"]
            with open(out, "a") as f:
                f.write(json.dumps(row) + "\n")
        return row

    errs = 0
    with ThreadPoolExecutor(a.workers) as ex:
        for fut in as_completed([ex.submit(one, t) for t in todo]):
            try:
                fut.result()
            except Exception as e:  # keep going; the row stays missing and is retried next call
                errs += 1
                if errs <= 3:
                    print("error", type(e).__name__, str(e)[:120])
    n = sum(1 for _ in open(out)) if out.exists() else 0
    print(f"{a.model} rows={n}/{len(tasks)} errors={errs} in={tin} out={tout} usd={usd():.4f} "
          f"{'STOPPED(time/cap)' if stop.is_set() else 'complete' if n == len(tasks) else 'incomplete'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
