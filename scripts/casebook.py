"""Render reports/FAILURE-CASEBOOK.md from real misses in the stored hmi-seed42 run.

Each case is a row of results/hmi-seed42/<model>.jsonl.gz with status ok and correct false.
The error type and plant consequence are written by hand below; everything else (question,
truth, the model's own words, image) is copied from the stored run.

usage: python scripts/casebook.py
"""
from __future__ import annotations

import gzip
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results" / "hmi-seed42"
IMG = ROOT / "out" / "hmi-seed42"
OUT = ROOT / "reports"

# (model file, task_id, error type, plant consequence)
CASES = [
    ("opus", "hmi_alarm_log-s42-00048", "seven-segment digit misread",
     "A difference of 2914 is reported as 214; the operator under-rates how far apart two alarmed loops are."),
    ("opus", "hmi_alarm_log-s42-00132", "seven-segment digit misread",
     "A live value of 87 is read as 81; near a trip limit this hides 6 units of lost margin."),
    ("opus", "hmi_alarm_log-s42-00412", "digit misread changes a ranking",
     "The wrong unacknowledged tag is named as the highest, so attention goes to the wrong loop first."),
    ("opus", "hmi_annunciator-s42-00941", "cross-panel alignment / counting",
     "One extra coincident alarm is counted, which can suggest a common cause that is not there."),
    ("opus", "hmi_gauge-s42-00385", "needle position vs red zone",
     "A temperature transmitter above its HI limit is reported as normal: a missed alarm."),
    ("opus", "hmi_gauge-s42-01057", "needle/bar position vs red zone",
     "One of five instruments above HI is missed: an alarm summary that is one short."),
    ("opus", "hmi_pid_count-s42-00555", "flow-path tracing (over-count)",
     "Closing one valve is said to starve 3 vessels instead of 2; the isolation plan is judged worse than it is."),
    ("opus", "hmi_pid_count-s42-00835", "flow-path tracing (over-count)",
     "Three open valves are called dead-ended instead of one; a line-up check flags the wrong valves."),
    ("opus", "hmi_trend-s42-01030", "time-axis position on a trend",
     "The value at 21:04 is given as 90 instead of 77 DEGC; an incident timeline gets a wrong reading."),
    ("sonnet", "hmi_lcd-s42-01159", "invented hidden decimal point",
     "A loop 100 units above setpoint is rescaled to 10 and dropped; one real deviation goes unreported."),
    ("sonnet", "hmi_trend-s42-00330", "order of events on a trend",
     "The second pen to cross HI is named wrongly; a sequence-of-events review gets the order wrong."),
    ("sonnet", "hmi_pid_count-s42-00058", "flow-path tracing (under-count)",
     "Closing two valves is said to cut off 0 vessels instead of 2: an unsafe action looks harmless."),
    ("haiku", "hmi_shift_diff-s42-00271", "missed change between two screens",
     "One breaker that changed state between shifts is not reported at handover."),
    ("haiku", "hmi_lcd-s42-00739", "seven-segment digit misread",
     "PC-482 PV 488 is read as 388, so the loop furthest from setpoint (PC-482, 90 bar) is missed."),
]


def load(path: Path) -> dict:
    return {r["task_id"]: r for r in map(json.loads, gzip.open(path))}


def tail(text: str, n: int = 320) -> str:
    t = " ".join(text.split())
    return t if len(t) <= n else "..." + t[-n:]


def main() -> None:
    tasks = load(RES / "tasks.jsonl.gz")
    runs = {m: load(RES / f"{m}.jsonl.gz") for m in {c[0] for c in CASES}}
    (OUT / "casebook").mkdir(parents=True, exist_ok=True)
    md = ["# Failure casebook", "",
          f"{len(CASES)} real misses by Opus 5.5, Sonnet 5.5 and Haiku 5.5 from the stored run `results/hmi-seed42/` "
          "(seed 42, n = 1400). Each row: status `ok` (the model gave a clean answer) and `correct` false. "
          "Truth comes from the generator's scene graph; `make validate` re-derives it independently and agrees "
          "1400/1400 (see `validation/validation.md`). Error type and plant consequence are our reading of the "
          "model's own words. Regenerate: `python scripts/casebook.py`.", ""]
    for i, (m, tid, etype, cons) in enumerate(CASES, 1):
        r, t = runs[m][tid], tasks[tid]
        assert r["status"] == "ok" and not r["correct"], tid
        name = f"{r['model']}__{tid}.png"
        shutil.copyfile(IMG / t["image_path"], OUT / "casebook" / name)
        md += [f"## {i}. {r['model']} on `{tid}` ({t['family'].removeprefix('hmi_')}, level {t['difficulty']}, "
               f"template `{t['meta'].get('template')}`)", "",
               f"![{tid}](casebook/{name})", "",
               f"- Question: {t['question']}",
               f"- Truth: **{t['answer']}**; model answered: **{r['pred']}**",
               f"- Model's words (verbatim, end of reply): \"{tail(r['response'])}\"",
               f"- Error type: {etype}",
               f"- Plant consequence: {cons}",
               f"- Row: `results/hmi-seed42/{m}.jsonl.gz` task_id `{tid}`", ""]
    (OUT / "FAILURE-CASEBOOK.md").write_text("\n".join(md))
    print(f"wrote reports/FAILURE-CASEBOOK.md with {len(CASES)} cases")


if __name__ == "__main__":
    main()
