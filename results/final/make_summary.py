"""Build results/final-summary.md and results/final-summary.csv from results/final/*/results.jsonl.

Run: .venv/bin/python results/final/make_summary.py
Cost from the per-call ledgers in results/final/ (Vertex INR at 85 INR/USD); latency from
out/final-logs/latency-*.jsonl (live calls only; cache hits carry no latency).
"""
import csv, json, math, statistics, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scenetruth.eval.breakpoints import accuracy_table, first_below  # noqa: E402

USD_INR = 85.0
# (dir, label, partial note or "")
RUNS = [("claude-opus-5-5-s700", "", "weighted 700: all 424 d11-d14 + stratified 276 d1-d10"),
        ("claude-sonnet-5-5", "", ""),
        ("claude-haiku-5-5", "", ""),
        ("gemini-3.8-flash-s700", "", "PARTIAL: Vertex INR cap hit; answered subset of the 700"),
        ("gemini-3.1-pro-preview-s424", "", "PARTIAL: Vertex INR cap hit; answered subset of d11-d14"),
        ("moonshotai.kimi-k2.5", "", ""),
        ("qwen.qwen3-vl-235b-a22b", "", ""),
        ("mistral.mistral-large-3-675b-instruct", "", ""),
        ("google.gemma-3-27b-it", "", ""),
        ("gemma-4-31b-it-4bit-s280", "", "PARTIAL: local 4-bit, stratified 280 of 1400 (14-25 s/task, too slow for all)"),
        ("Qwen2.5-VL-3B", "", ""),
        ("gpt-oss-120b-maas-s700", "", "TEXT-ONLY baseline (no image), same 700 as Opus")]


def wilson(c, n, z=1.96):
    if not n:
        return (0.0, 0.0)
    p = c / n
    d = 1 + z * z / n
    m = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, m - h), min(1.0, m + h))


def ledgers():
    cost = defaultdict(list)
    for f, key, scale in [("claude-ledger.jsonl", "usd", 1.0), ("bedrock-ledger.jsonl", "usd", 1.0),
                          ("vertex-ledger.jsonl", "inr", 1 / USD_INR)]:
        p = ROOT / "results/final" / f
        if p.exists():
            for l in open(p):
                x = json.loads(l)
                cost[x["model"]].append(x.get(key, 0.0) * scale)
    lat = defaultdict(list)
    for p in (ROOT / "out/final-logs").glob("latency-*.jsonl"):
        for l in open(p):
            x = json.loads(l)
            lat[x["version"]].append(x["latency_s"])
    return cost, lat


def pct(c, n):
    return f"{c / n:.1%}" if n else "-"


def main():
    cost, lat = ledgers()
    head = ["# SceneTruth final eval (B28): out/b21-seed42, 1400 tasks, d1-d14", "",
            "Same harness, prompt and parser for every model; temperature 0. Accuracy = correct / (ok + unparsed); "
            "unparsed counts wrong, skipped (spend cap) is excluded. CI = Wilson 95%. "
            "Break-point = first difficulty with accuracy < 50% ('-' = never). "
            "$/1000 reads = mean billed cost per live call x 1000 (local = 0). "
            "Latency = median of live calls.", "",
            "Overall accuracy depends on the mix: Opus and the 700-subset runs hold 424 d11-d14 items (61%), "
            "the full runs 400/1400 (29%); compare the d1-d10 and d11-d14 columns across models. "
            "Flash answered every d1-d10 item of the 700 but only part of d11-d14 (cap), so its d11-d14 cell "
            "misses part of pid_count/shift_diff/trend.", "",
            "| model | n | accuracy | 95% CI | d1-d10 | d11-d14 | $/1000 reads | median latency | note |",
            "|---|---|---|---|---|---|---|---|---|"]
    mod_rows, bp_rows, csv_rows = [], [], []
    mods = None
    for run, _, note in RUNS:
        p = ROOT / "results/final" / run / "results.jsonl"
        if not p.exists():
            head.append(f"| {run} | - | - | - | - | - | - | - | NOT RUN / still running |")
            continue
        rows = [json.loads(l) for l in open(p)]
        model, version = rows[0]["model"], rows[0]["version"]
        t = accuracy_table(rows)
        mods = mods or sorted(t)
        agg = defaultdict(lambda: [0, 0])
        for fam in t:
            for d, (c, n) in t[fam][model].items():
                csv_rows.append([model, fam, d, n, c])
                agg["all"][0] += c; agg["all"][1] += n
                k = "lo" if d <= 10 else "hi"
                agg[k][0] += c; agg[k][1] += n
        C, N = agg["all"]
        lo, hi = wilson(C, N)
        cs = cost.get(version) or cost.get(model) or []
        usd = f"{1000 * statistics.mean(cs):.2f}" if cs else "0 (local)" if run in ("Qwen2.5-VL-3B", "gemma-4-31b-it-4bit-s280") else "-"
        ls = lat.get(version, [])
        med = f"{statistics.median(ls):.1f}s" if ls else "-"
        skipped = sum(r["status"] == "skipped" for r in rows)
        nt = note + (f"; {skipped} skipped" if skipped else "")
        head.append(f"| {model} | {N} | **{pct(C, N)}** | {lo:.1%}-{hi:.1%} | {pct(*agg['lo'])} | "
                    f"{pct(*agg['hi'])} | {usd} | {med} | {nt} |")
        mod_rows.append(f"| {model} | " + " | ".join(
            (f"{pct(*t[f][model].get(14, (0, 0)))} ({t[f][model].get(14, (0, 0))[1]})"
             if f in t and t[f][model].get(14) else "-") for f in mods) + " |")
        bp_rows.append(f"| {model} | " + " | ".join(
            (str(first_below(t[f][model]) or "-") if f in t else "n/a") for f in mods) + " |")
    out = head + ["", "## Per-module accuracy at d14 (n in brackets)", "",
                  "| model | " + " | ".join(m.replace("hmi_", "") for m in mods) + " |",
                  "|---" * (len(mods) + 1) + "|"] + mod_rows
    out += ["", "## Break-point level per module (first level < 50%, single-seed sweep)", "",
            "Read off the seed-42 eval set (200 tasks per module over d1-d14, so about 7-14 per level per model). "
            "The canonical break-points (fresh seeds, k=10/20 per probed level, 4 models) are in reports/breaksearch.md; "
            "the deck and video use those.", "",
            "| model | " + " | ".join(m.replace("hmi_", "") for m in mods) + " |",
            "|---" * (len(mods) + 1) + "|"] + bp_rows
    tot = {k: sum(v) for k, v in cost.items()}
    out += ["", "## Spend (this run, live calls)", ""] + [f"- {k}: ${v:.2f} ({len(cost[k])} calls)"
                                                         for k, v in sorted(tot.items())]
    out += ["", "Vertex rows are billed in INR (85 INR/USD). The Vertex cap was 700 INR; calls already in flight "
            "when it tripped took the total to about 761 INR (61 INR, 8.7% over)."]
    (ROOT / "results/final-summary.md").write_text("\n".join(out) + "\n")
    with open(ROOT / "results/final-summary.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "module", "difficulty", "n", "correct"])
        w.writerows(sorted(csv_rows))


if __name__ == "__main__":
    main()
