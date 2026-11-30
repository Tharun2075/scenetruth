"""Build results/bedrock-summary.md from results/bedrock/*/results.jsonl and the spend ledger.

Run: python results/bedrock/make_summary.py [ledger=out/bedrock-ledger.jsonl]
"""
import json, math, statistics, sys
from collections import defaultdict
from pathlib import Path

from scenetruth.eval.breakpoints import accuracy_table, first_below

ROOT = Path(__file__).resolve().parents[2]
RUNS = [("moonshotai.kimi-k2.5", "vision, all 1400"),
        ("mistral.mistral-large-3-675b-instruct", "vision, all 1400"),
        ("google.gemma-3-27b-it", "vision, all 1400"),
        ("qwen.qwen3-vl-235b-a22b", "vision, all 1400")]


def wilson(c, n, z=1.96):
    if not n:
        return (0.0, 0.0)
    p = c / n
    d = 1 + z * z / n
    m = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, m - h), min(1.0, m + h))


def main():
    ledger = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/bedrock-ledger.jsonl"
    led = defaultdict(list)
    for l in open(ledger):
        x = json.loads(l)
        led[x["model"].split("/")[-1]].append(x)
    out = ["# Amazon Bedrock eval: SceneTruth canonical 1400 (b8-seed42)", "",
           "Same prompt template and parser as the main harness; temperature 0, default thinking.",
           "Accuracy = correct / (ok + unparsed): an unparsed reply counts as WRONG and is also listed "
           "separately below. Skipped/error rows are excluded. CI = Wilson 95%. "
           "Break-point = first difficulty with accuracy < 50% ('-' = never below 50%).",
           "Cost and latency come from the per-call ledger (token counts x AWS list price, USD, us-east-1 on-demand); "
           "a cost per 1000 reads covers every billed call of that model, retries excluded.",
           "maxTokens 2048 for every model: long reasoning replies cut off before ANSWER count as unparsed "
           "(most of Kimi K2.5's and Qwen3-VL's unparsed rows, mainly hmi_pid_count).", ""]
    notes = []
    for run, desc in RUNS:
        rows = [json.loads(l) for l in open(ROOT / f"results/bedrock/{run}/results.jsonl")]
        model = rows[0]["model"]
        L = [x for x in led[model] if x.get("task_id") in {r["task_id"] for r in rows}]
        usd = [x["usd"] for x in L]
        lat = [x["latency_s"] for x in L]
        t = accuracy_table(rows)
        C = N = 0
        out += [f"## {model} ({rows[0]['version']}): {desc}", "",
                f"Cost per 1000 reads: ${1000 * statistics.mean(usd):.2f}; "
                f"latency median {statistics.median(lat):.1f}s, p90 "
                f"{sorted(lat)[int(0.9 * len(lat))]:.1f}s ({len(L)} billed calls, ${sum(usd):.2f})", "",
                "| module | accuracy | n | Wilson 95% CI | break-point |", "|---|---|---|---|---|"]
        for fam in sorted(t):
            bd = t[fam][model]
            c = sum(v[0] for v in bd.values()); n = sum(v[1] for v in bd.values())
            C += c; N += n
            lo, hi = wilson(c, n)
            bp = first_below(bd)
            out.append(f"| {fam} | {c / n:.1%} | {n} | {lo:.1%}-{hi:.1%} | {bp if bp is not None else '-'} |")
        lo, hi = wilson(C, N)
        out += [f"| **all** | **{C / N:.1%}** | {N} | {lo:.1%}-{hi:.1%} | |", ""]
        bad = [r for r in rows if r["status"] != "ok"]
        for r in bad:
            notes.append(f"| {model} | {r['task_id']} | {r['status']} | "
                         f"{r['response'][:70].replace('|', '/').replace(chr(10), ' ')} |")
    out += ["## Parse failures and excluded rows", "",
            "unparsed = reply had no parseable ANSWER (counted wrong above); "
            "skipped = spend cap reached before the call (excluded).", "",
            "| model | task | status | reply start |", "|---|---|---|---|"] + notes
    (ROOT / "results/bedrock-summary.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
