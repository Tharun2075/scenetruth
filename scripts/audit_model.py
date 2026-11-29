"""Model audit (T5): claude-opus-5-5 answers 200 stratified tasks blind, then judges our answer.

Pass 1 sees image + question (+ options), never the answer.  Pass 2 sees image + question + our
answer and must say whether it is exactly right.  Results go to one JSONL row per task; the run
stops before the spend cap.  Spend is priced at an upper bound of 15 / 75 USD per million
input / output tokens, so the true bill is at or below the logged figure.

Usage: ANTHROPIC_API_KEY=... python scripts/audit_model.py <run_dir> <out.jsonl> [--per-family 25] [--cap 10]
"""
from __future__ import annotations

import argparse
import base64
import json
import time
from collections import defaultdict
from pathlib import Path

import anthropic

MODEL = "claude-opus-5-5"
PRICE_IN, PRICE_OUT = 15.0, 75.0  # USD per MTok, deliberate upper bound


def tmpl(t: dict) -> str:
    return t["meta"].get("template") or t["meta"]["params"]["t"]


def stratified(tasks: list[dict], per_family: int) -> list[dict]:
    """Round-robin over (template, difficulty) cells inside each family, in file order."""
    out = []
    by_fam = defaultdict(lambda: defaultdict(list))
    for t in tasks:
        by_fam[t["family"]][(tmpl(t), t["difficulty"])].append(t)
    for fam in sorted(by_fam):
        cells = [list(v) for _, v in sorted(by_fam[fam].items())]
        picked = []
        while len(picked) < per_family and any(cells):
            for c in cells:
                if c and len(picked) < per_family:
                    picked.append(c.pop(0))
        out += picked
    return out


def ask_text(t: dict) -> str:
    q = t["question"]
    if t.get("choices"):
        q += "\nOptions: " + ", ".join(map(str, t["choices"]))
    return q + "\nReply with the answer only (a number, a word or one of the options), nothing else."


def judge_text(t: dict) -> str:
    tol = t["meta"].get("tolerance") or 0
    extra = f" (answers within +-{tol} count as right)" if tol else ""
    return (f"Question about this image: {t['question']}\n"
            + (f"Options: {', '.join(map(str, t['choices']))}\n" if t.get("choices") else "")
            + f"Proposed answer: {t['answer']}{extra}\n"
            "Is this answer exactly right for this image? Look carefully. Reply on the first line with "
            "'yes' or 'no', then one short sentence why. If the question itself is ambiguous for this "
            "image, reply 'no' and start the sentence with 'AMBIGUOUS:'.")


def call(client, img_b64: str, text: str, max_tokens: int):
    for attempt in range(5):
        try:
            r = client.messages.create(model=MODEL, max_tokens=max_tokens, messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": img_b64}},
                {"type": "text", "text": text}]}])
            txt = "".join(b.text for b in r.content if b.type == "text").strip()
            return txt, r.usage.input_tokens, r.usage.output_tokens
        except (anthropic.RateLimitError, anthropic.APIConnectionError, anthropic.InternalServerError):
            time.sleep(5 * 2 ** attempt)
    raise RuntimeError("API retries exhausted")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("out")
    ap.add_argument("--per-family", type=int, default=25)
    ap.add_argument("--cap", type=float, default=10.0)
    ap.add_argument("--reblind", help="model.jsonl from a first run: re-ask blind answers that came back empty "
                    "or disagreeing, with room to think and a fixed 'ANSWER:' line; writes to <out>")
    ap.add_argument("--rejudge", help="model.jsonl from a first run: re-ask judge replies that came back empty, "
                    "with room to think; writes to <out>")
    ap.add_argument("--spent", type=float, default=0.0, help="spend already used by earlier runs")
    a = ap.parse_args()
    run = Path(a.run_dir)
    tasks = [json.loads(x) for x in open(run / "tasks.jsonl")]
    sample = stratified(tasks, a.per_family)
    if a.rejudge:
        first = {json.loads(x)["task_id"]: json.loads(x) for x in open(a.rejudge)}
        sample = [t for t in sample if t["task_id"] in first and not first[t["task_id"]]["verdict"].strip()]
    elif a.reblind:
        from audit_report import parse_blind
        from audit_pixels import agrees
        first = {json.loads(x)["task_id"]: json.loads(x) for x in open(a.reblind)}
        sample = [t for t in sample if t["task_id"] in first
                  and not agrees(t["answer"], parse_blind(first[t["task_id"]]["blind"], t), t)]
    done = set()
    if Path(a.out).exists():
        done = {json.loads(x)["task_id"] for x in open(a.out)}
    client = anthropic.Anthropic()
    spent = a.spent
    with open(a.out, "a") as f:
        for i, t in enumerate(sample):
            if t["task_id"] in done:
                continue
            if spent > a.cap * 0.9:
                print(f"stopping at spend {spent:.2f} USD (cap {a.cap})", flush=True)
                break
            img = base64.b64encode((run / t["image_path"]).read_bytes()).decode()
            if a.rejudge:
                blind, i1, o1 = first[t["task_id"]]["blind"], 0, 0
                verdict, i2, o2 = call(client, img, judge_text(t), 1500)
            elif a.reblind:
                txt, i1, o1 = call(client, img, t["question"] + (
                    "\nOptions: " + ", ".join(map(str, t["choices"])) if t.get("choices") else "")
                    + "\nWork it out briefly, then end with one line 'ANSWER: <answer>'.", 1500)
                hits = [ln for ln in txt.splitlines() if ln.strip().upper().startswith("ANSWER:")]
                blind = hits[-1].split(":", 1)[1].strip() if hits else txt[-80:]
                verdict, i2, o2 = first[t["task_id"]]["verdict"], 0, 0
            else:
                blind, i1, o1 = call(client, img, ask_text(t), 64)
                verdict, i2, o2 = call(client, img, judge_text(t), 200)
            cost = ((i1 + i2) * PRICE_IN + (o1 + o2) * PRICE_OUT) / 1e6
            spent += cost
            f.write(json.dumps({"task_id": t["task_id"], "family": t["family"], "template": tmpl(t),
                                "difficulty": t["difficulty"], "ours": t["answer"], "blind": blind,
                                "verdict": verdict, "cost_usd_upper": round(cost, 5)}) + "\n")
            f.flush()
            print(f"{i + 1}/{len(sample)} {t['task_id']} spent<={spent:.3f}", flush=True)
    print(f"done, spend upper bound {spent:.3f} USD", flush=True)


if __name__ == "__main__":
    main()
