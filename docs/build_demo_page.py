"""Build the static demo page docs/index.html from the stored run.

Every question, answer and model reply on the page is read from
results/hmi-seed42/*.jsonl.gz; task images are the casebook PNGs (sha256-checked
against each task's meta.png_sha256) re-encoded to JPEG. Nothing is typed by hand
except the page prose.

    python docs/build_demo_page.py        # needs macOS `sips` for the JPEG step
"""
from __future__ import annotations

import gzip
import hashlib
import html
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"
RUN = ROOT / "results" / "hmi-seed42"
VIDEO = "https://youtu.be/EPge50dGVic"
REPO = "https://github.com/Tharun2075/scenetruth"

# 12 of the 14 casebook tasks, all 7 modules covered.
TASKS = [
    "hmi_alarm_log-s42-00048",
    "hmi_alarm_log-s42-00412",
    "hmi_annunciator-s42-00941",
    "hmi_gauge-s42-00385",
    "hmi_gauge-s42-01057",
    "hmi_lcd-s42-00739",
    "hmi_lcd-s42-01159",
    "hmi_pid_count-s42-00555",
    "hmi_pid_count-s42-00835",
    "hmi_shift_diff-s42-00271",
    "hmi_trend-s42-01030",
    "hmi_trend-s42-00330",
]
MODELS = [("opus", "Opus 5.5"), ("sonnet", "Sonnet 5.5"), ("haiku", "Haiku 5.5")]
CHARTS = ["breaksearch.png", "breakpoints.png"]


def load(name: str) -> list[dict]:
    with gzip.open(RUN / f"{name}.jsonl.gz", "rt") as fh:
        return [json.loads(line) for line in fh]


def esc(s) -> str:
    return html.escape(str(s))


def casebook_consequences() -> dict[str, str]:
    text = (ROOT / "reports" / "FAILURE-CASEBOOK.md").read_text()
    out = {}
    for block in text.split("\n## ")[1:]:
        m = re.search(r"on `([^`]+)`", block)
        c = re.search(r"- Plant consequence: (.+)", block)
        if m and c:
            out[m.group(1)] = c.group(1).strip()
    return out


def safe_matrix() -> tuple[list[str], list[list[str]]]:
    text = (ROOT / "reports" / "SAFE-MODEL-MATRIX.md").read_text()
    grid = text.split("## Verdict grid", 1)[1].split("## Full table", 1)[0]
    rows = [r for r in grid.strip().splitlines() if r.startswith("|")]
    head = [c.strip() for c in rows[0].strip("|").split("|")]
    body = [[c.strip() for c in r.strip("|").split("|")] for r in rows[2:]]
    return head, body


def breakpoints() -> tuple[list[str], list[list[str]]]:
    text = (ROOT / "reports" / "breaksearch.md").read_text()
    sec = text.split("## Break-point per module", 1)[1].split("## ", 1)[0]
    rows = [r for r in sec.strip().splitlines() if r.startswith("|")]
    head = [c.strip() for c in rows[0].strip("|").split("|")]
    body = [[c.strip() for c in r.strip("|").split("|")] for r in rows[2:]]
    return head, body


def short(resp: str, n: int = 260) -> str:
    resp = " ".join((resp or "").split())
    return resp if len(resp) <= n else "... " + resp[-n:]


def card(t: dict, replies: dict, consequence: str | None, img: str) -> str:
    fam = t["family"].replace("hmi_", "")
    tol = t["meta"].get("tolerance") or 0
    tol_txt = f" (tolerance &plusmn;{esc(tol)})" if tol else ""
    choices = ""
    if t.get("choices"):
        choices = '<p class="choices">Choices: ' + ", ".join(esc(c) for c in t["choices"]) + "</p>"
    rows = []
    for key, label in MODELS:
        r = replies[key].get(t["image_path"].split("/")[-1][:-4])
        if r is None:
            continue
        ok = bool(r["correct"])
        pred = r["pred"] if r["pred"] is not None else "(no parsable answer)"
        mark = "right" if ok else "wrong"
        rows.append(
            f'<li class="reply {mark}"><span class="badge">{"RIGHT" if ok else "WRONG"}</span>'
            f'<span class="who">{esc(label)}</span> answered <b class="mono">{esc(pred)}</b>'
            f'<details><summary>reply text</summary><p class="resp">{esc(short(r.get("response") or ""))}</p></details></li>'
        )
    cons = f'<p class="cons"><b>If this were a plant:</b> {esc(consequence)}</p>' if consequence else ""
    tid = t["image_path"].split("/")[-1][:-4]
    return f"""<article class="task">
  <a href="assets/tasks/{img}" class="shot"><img src="assets/tasks/{img}" alt="SceneTruth {esc(fam)} screen, task {esc(tid)}" width="768" height="480" loading="lazy"></a>
  <div class="body">
    <p class="meta"><span class="chip">{esc(fam)}</span> level {esc(t['difficulty'])} <span class="mono id">{esc(tid)}</span></p>
    <p class="q">{esc(t['question'])}</p>{choices}
    <p class="truth">Exact answer: <b class="mono">{esc(t['answer'])}</b>{tol_txt}</p>
    <ul class="replies">{''.join(rows)}</ul>{cons}
  </div>
</article>"""


def table(head, body, cls) -> str:
    th = "".join(f"<th scope=col>{esc(h)}</th>" for h in head)
    trs = []
    for row in body:
        tds = [f'<th scope=row class="mono">{esc(row[0])}</th>']
        for cell in row[1:]:
            v = cell.replace("**", "")
            kind = ""
            for k, c in (("HUMAN-IN-THE-LOOP", "human"), ("UNSAFE", "unsafe"), ("SAFE", "safe")):
                if v.startswith(k):
                    kind = c
                    v = v.replace("HUMAN-IN-THE-LOOP", "HUMAN")
                    break
            if cls == "bp":
                kind = "safe" if v.startswith(">") else ("human" if v.isdigit() and int(v) >= 12 else "unsafe")
            tds.append(f'<td class="{kind}">{esc(v)}</td>')
        trs.append("<tr>" + "".join(tds) + "</tr>")
    return f'<div class="scroll"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'


def main() -> None:
    tasks = {t["image_path"].split("/")[-1][:-4]: t for t in load("tasks")}
    replies = {k: {r["task_id"]: r for r in load(k)} for k, _ in MODELS}
    cons_by_task = casebook_consequences()
    (ASSETS / "tasks").mkdir(parents=True, exist_ok=True)
    cards = []
    for tid in TASKS:
        t = tasks[tid]
        src = next((ROOT / "reports" / "casebook").glob(f"*__{tid}.png"))
        if hashlib.sha256(src.read_bytes()).hexdigest() != t["meta"]["png_sha256"]:
            raise SystemExit(f"image hash mismatch for {tid}")
        out = ASSETS / "tasks" / f"{tid}.jpg"
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "82", str(src), "--out", str(out)],
                       check=True, capture_output=True)
        cards.append(card(t, replies, cons_by_task.get(tid), out.name))
    for c in CHARTS:
        shutil.copyfile(ROOT / "reports" / c, ASSETS / c)
    sm_head, sm_body = safe_matrix()
    bp_head, bp_body = breakpoints()
    bp_head = [h.replace("claude-", "").replace("-5-5", " 5.5") for h in bp_head]
    page = (DOCS / "page.template.html").read_text()
    page = (page.replace("{{VIDEO}}", VIDEO).replace("{{REPO}}", REPO)
            .replace("{{CARDS}}", "\n".join(cards))
            .replace("{{SAFE}}", table(sm_head, sm_body, "sm"))
            .replace("{{BREAK}}", table(bp_head, bp_body, "bp")))
    (DOCS / "index.html").write_text(page)
    print("wrote", DOCS / "index.html")


if __name__ == "__main__":
    main()
