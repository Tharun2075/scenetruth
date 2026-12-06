# Ground-truth audit (T5)

Set audited: `python -m scenetruth.cli make --seed 7 --n 400 --run audit` (50 tasks per family).
Rows: `reports/truth-audit.csv` (one per task). Hand rulings: `reports/truth-audit-rulings.json`.
Scripts: `scripts/audit_pixels.py` (independent pixel checker; imports nothing from scenetruth),
`scripts/audit_model.py` (claude-opus-5-5 blind answer + "is this answer exactly right?" judge),
`scripts/audit_report.py` (merge). Test: `tests/test_audit_pixels.py` (agreement on a fresh seed,
and every corrupted answer must be rejected, so the checker is not lenient).

## Method
1. Pixel checker per family from PNG + task JSON only: palette colour masks + connected components
   (counting, binding, spatial), spine/tick/bar-top reading + rendered-label matching (chart), hand and
   needle ray-casting (gauge/clock), panel diff with per-object grouping (spotdiff), cell-grid detection +
   BFS (maze grids). **No pixel method** for text and table grids (bitmap glyphs, so it would mean
   writing an OCR): those families get the model audit only.
2. Model: 200 tasks, 25 per family, round-robin over template x difficulty. Pass 1 blind (no answer),
   pass 2 judge shown our answer. Blind or judge replies that came back empty (64/200 tokens were too
   few) were asked again with room to think (`--reblind`, `--rejudge`).
3. Every disagreement (checker, blind or judge) was opened as a PNG and ruled by hand.

## Counts per family (seed 7, n 400)
| family | pixel-checked | checker disagree | model sampled | blind agree (1st / after re-ask) | judge yes | verdict |
|---|---|---|---|---|---|---|
| binding | 50 | 0 | 25 | 23 / 25 | 25 | 50 agree |
| chart | 50 | 0 | 25 | 19 / 25 | 25 | 50 agree |
| counting | 50 | 0 | 25 | 19 / 25 | 25 | 50 agree |
| gauge | 50 | 0 | 25 | 7 / 25 | 25 | 50 agree |
| grid | 27 (mazes) | 0 | 25 | 18 / 25 | 25 | 50 agree |
| spatial | 50 | 0 | 25 | 23 / 25 | 25 | 50 agree |
| spotdiff | 50 | 0 (2 early checker errors) | 25 | 7 / 25 → 22 / 25 | 23 | 44 agree, 4 ambiguous, 2 checker error |
| text | 0 (no method) | n/a | 25 | 24 / 25 | 25 | 50 agree |

The low first-pass blind numbers were format failures (empty or rambling replies), not wrong answers.
After the re-ask, every blind miss outside the 4 spotdiff rows matched our answer.
Larger sweep, pixel checker only: seed 11, n 2000 → 1615 pixel-checked, **0 disagreements**.

## Generator bugs
**None confirmed.** No task had a wrong answer key in either set.
The two checker disagreements (spotdiff-s7-00174 resize, spotdiff-s7-00310 reshape split into slivers)
were errors in the first checker version; the PNGs show our answers are right, and the checker was fixed.

## Ambiguous questions (1 template)
spotdiff `added` / `removed`, answer "no", when the scene has a recolour/resize/reshape edit:
"Does the right picture contain an object that is missing from the left picture?" Our key treats a
changed object as "not added", but read literally the right picture does hold e.g. a purple circle the
left lacks. 4 of the 13 sampled added/removed "no" tasks: spotdiff-s7-00046, -00094, -00142, -00190
(repro: `make --seed 7 --n 400`, those task ids). The model answered blind "yes" on 3 and judged
"no"/"AMBIGUOUS" on 2.
Suggested generator fix (not applied): either word it "...an object that is not in the left picture at
all (ignore objects that only changed colour, size or shape)?", or emit added/removed questions only
for scenes whose other edits are themselves additions/removals.

## Spend
Model API: upper bound 5.70 USD (priced at 15 / 75 USD per MTok in/out, at or above the real price),
first run 3.80 + reblind 1.46 + rejudge 0.44. Cap 10 USD.

## HMI modules v1 (seed 42, n 1400)
Set: HMI v1 (7 HMI modules x 200 tasks, d1-d10).
- Model audit (claude-opus-5-5, `scripts/audit_hmi.py`): 140 tasks, 20 per module, stratified over
  template x difficulty. Blind agree 136/140, judge yes 139/140; every miss was opened and ruled by hand:
  **140/140 ground truths correct**, no generator fix needed.
- Pixel checker (`scripts/hmi_audit/`, imports nothing from scenetruth): LCD only, 29 agree, 0 disagree,
  171 abstain at that time. Superseded: the checker now reads all 7 modules on the final set, 1248 agree / 0 disagree / 152 abstain
  (`reports/hmi-audit/summary.md`, `verdicts.csv`). At the v1 audit the other six modules had no pixel
  method yet (they need OCR of the drawn labels), so they rest on the model audit alone.
