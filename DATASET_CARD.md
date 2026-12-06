# Dataset card: SceneTruth HMI (seed 42)

## Summary

SceneTruth HMI is a synthetic benchmark of industrial operator screens (alarm lists, annunciator panels,
gauges, loop faceplates, P&ID line-ups, switchgear one-lines, trends), each with one question that
has exactly one correct answer. Every answer is computed from the generator's scene graph and then
re-derived from the rendered PNG pixels; a scene is kept only when the two agree. The canonical run
(seed 42, `out/b21-seed42`) holds **1400 tasks**, 200 for each of 7 modules, at difficulty levels 1-14
(12-14 levels per module; levels 1-8 and 11-14: 106-113 tasks each, levels 9-10: 42 each, because four
modules have no d9-d10). Source: `out/b21-seed42/tasks.jsonl` and `out/b21-seed42/run.json`, rebuilt by
`make validate`; every count is in `reports/numbers.json` (`make report`). The earlier v1 set (d1-d10) is
stored as `results/hmi-seed42/tasks.jsonl.gz` with hashes in `results/hmi-seed42/MANIFEST.json`.

## Schema

One JSON object per line in `tasks.jsonl`; one 768 x 480 RGB PNG per task in `images/`.

| field | type | meaning |
|---|---|---|
| task_id | str | `<family>-s<seed>-<index>`, e.g. `hmi_gauge-s42-00252` |
| family | str | module: hmi_alarm_log, hmi_annunciator, hmi_gauge, hmi_lcd, hmi_pid_count, hmi_shift_diff, hmi_trend |
| difficulty | int | level 1-14 |
| image_path | str | PNG path relative to the run folder |
| question | str | the question shown to the model |
| answer_type | str | `int` (1038 tasks), `choice` (332) or `str` (30) |
| choices | list or null | options for `choice` questions |
| answer | int or str | the correct answer |
| meta | object | `seed`, `index`, `attempt` (rejected scenes before this one), `template`, `params` (difficulty axes), `tolerance`, `norm`, `png_sha256`, `pixel_sha256` |

Scoring rules (exact match, numeric tolerance where `meta.tolerance` is set) are in `scenetruth/scoring.py`.

## Generation

- Each module is a Python generator in `scenetruth/families/` that draws a random scene from a
  seeded RNG, renders it and plants questions from fixed templates.
- Seeds are deterministic: `(seed, family, index, attempt)` fixes the scene, so the same command gives
  byte-identical PNGs (`make determinism`, `make hashes`).
- Gates: the generator refuses scenes where it cannot plant unambiguous questions; the pixel reader
  must read the PNG with confidence; every question's pixel answer must match the scene graph. 505
  rejected at build: candidate scenes that failed a gate and were dropped, never patched; each is replayed and explained in
  [validation/REJECTIONS.md](validation/REJECTIONS.md).
- Validation: `make validate` re-derives every kept answer from pixels (1400/1400 answers re-derived; independent checker 1248 agree / 0 disagree / 152 abstain,
  [validation/validation.md](validation/validation.md)); a blind text-only baseline checks how much each
  module can be guessed without the image ([validation/blind-baseline.md](validation/blind-baseline.md)).
- No real plant data, no personal data and no human annotation is used. Tag names and values are random.

## Intended uses

- Measuring how reliably a vision-language model reads operator screens, per module and per difficulty
  level, and finding the level where it breaks.
- Choosing which screen types a model may read unattended, with a human in the loop, or not at all
  ([reports/SAFE-MODEL-MATRIX.md](reports/SAFE-MODEL-MATRIX.md)).
- Regression testing a model or prompt version against a fixed, reproducible set.
- Generating fresh, unseen tasks (new seeds) to avoid test-set contamination.

## Out-of-scope uses

- **Never certify a safety instrumented function or SIL loop (IEC 61511) on synthetic data alone.** A
  SceneTruth verdict is not evidence for a safety case.
- Do not treat a SAFE verdict as approval to deploy on a real plant; real screens differ (see the
  synthetic-to-real gap in [docs/INDUSTRY-MAPPING.md](docs/INDUSTRY-MAPPING.md)).
- Not for training a model and then reporting scores on the same seed; use a held-out seed.
- Not a benchmark of general chart, document or natural-image understanding.

## Limits

- Synthetic rendering in a generic ISA-101 style; no vendor DCS/SCADA look, no camera photos.
- One image, one question; no process context or alarm history.
- Question templates are finite (696 distinct question texts in the final set, seed 42); answer priors exist
  in some modules (pid_count, gauge, annunciator show a text-only leak above random + 10 points).
- English only; Latin digits and tag letters only.
- SAFE/HUMAN/UNSAFE verdicts come from the v1 set, pool levels 1-10 and hold for one model version, one prompt and one setting.

## Licence

MIT License (see [LICENSE](LICENSE)), covering the code, the generators and any data they produce.

## Citation

```bibtex
@misc{scenetruth2026,
  title  = {SceneTruth: pixel-verified synthetic benchmark of industrial operator screens},
  author = {Kandukuri, Tharun Reddy},
  year   = {2026},
  note   = {Innodata AI Hackathon, Track 2. Version 0.1.0, seed 42.}
}
```
