# SceneTruth

[![CI](https://github.com/Tharun2075/scenetruth/actions/workflows/ci.yml/badge.svg)](https://github.com/Tharun2075/scenetruth/actions/workflows/ci.yml) (CI on every push: `make install`, the keyless 20-task `make demo`, `make test` on ubuntu-latest)

**A visual task factory for control-room screens.** SceneTruth draws synthetic industrial HMI / SCADA screens
(alarm logs, annunciator panels, gauges, 7-segment LCDs, P&ID symbol counts, shift-handover diffs, trend
charts) and asks questions about them. Every answer is true by construction, re-derived from the pixels before
the task is kept, and cross-checked by an independent pixel checker that never imports the generator.
Difficulty levels d1-d14 (12-14 levels per module) find the point where a vision model breaks.

**Demo video:** https://youtu.be/EPge50dGVic (2.5 min: the problem, how SceneTruth builds and checks each task, and where 12 models break)

**Live demo (no install):** https://tharun2075.github.io/scenetruth/ (12 real tasks with model answers, the SAFE/HUMAN/UNSAFE matrix and break-point charts)

## Why it matters

1. Plants are starting to let vision models read operator screens; a misread gauge or alarm list becomes a wrong action on a live process ([docs/INDUSTRY-MAPPING.md](docs/INDUSTRY-MAPPING.md)).
2. Per module and per model, SceneTruth says whether a model is SAFE to read unattended, needs a HUMAN IN THE LOOP, or is UNSAFE, on a 95% confidence bound ([reports/SAFE-MODEL-MATRIX.md](reports/SAFE-MODEL-MATRIX.md)).
3. Real misses with their plant consequence, one image each ([reports/FAILURE-CASEBOOK.md](reports/FAILURE-CASEBOOK.md)).
4. The questions cannot be answered without the image: a blind text-only baseline per module ([validation/blind-baseline.md](validation/blind-baseline.md)); every rejected scene is counted by reason ([validation/REJECTIONS.md](validation/REJECTIONS.md)).
5. Every number is rendered by `make report` from one stored run, and the data comes with a card ([DATASET_CARD.md](DATASET_CARD.md)).

## Quickstart (3 commands, no API key)

    make install      # local venv (uv), pinned deps from uv.lock
    make demo         # 20 fresh tasks, 5 shown, answered by the seeded random baseline (offline)
    make docker-demo  # no keys: random baseline, then a local CPU VLM (SmolVLM-500M, Apache-2.0, weights baked in) on the 20 demo tasks

Ran on a fresh clone on 2026-12-06 (macOS, Apple silicon, OrbStack Docker, 24 CPUs; local uv and Docker caches present): the three commands above, exactly as written, all exit 0; `make install` 1 s, `make demo` 8 s (random 5/20), `make docker-demo` 216 s (random 5/20, SmolVLM-500M 8/20). A machine without caches also downloads the Python wheels and the ~1 GB model weights.

More: `make test` (287 tests, 2026-12-06: 284 passed + 3 skipped on GitHub CI ubuntu-latest; 274 passed + 13 skipped in Docker, where the docs and stored runs that some tests check are not shipped), `make docker-test` (the suite in the container), `make validate` (re-derive all 1400 tasks + independent checker),
`make determinism` (3 builds from scratch, byte-identical), `make report` (re-render every published number
from the stored run `results/hmi-seed42/`, no API key).

## Bring your own model

    .venv/bin/python -m scenetruth.cli make --seed 42 --n 1400 --families hmi --upto 14 --out out --run b21-seed42
    .venv/bin/python -m scenetruth.cli eval --run out/b21-seed42 --models local:mlx-community/Qwen2.5-VL-3B-Instruct-4bit
    .venv/bin/python -m scenetruth.cli eval --run out/b21-seed42 --models claude:claude-sonnet-5-5,gemini:<model id>

`--models` takes a comma list of `adapter:model_id`; adapters are `claude`, `gemini`, `vertex`, `local`
(any MLX vision model id) and `random` (seeded baseline). `--upto 14` adds the hard levels d11-d14;
leave it out for the v1 set (d1-d10). `--sample N` / `--limit N` run a smaller slice. Results land in
`<run>/eval/results.jsonl` with per-module, per-level reports in `<run>/reports/`. `SCENETRUTH_SPEND_CAP`
(USD, per adapter) stops paid calls once reached; API keys are read from the environment only.

## Judging criteria -> evidence

| criterion | evidence in this repo |
|---|---|
| Working implementation & repeatability | `make test` 287 tests (284 passed, 3 skipped on GitHub CI ubuntu-latest; `make docker-test` 274 passed, 13 skipped in Docker); `make docker-demo` with no keys scores random 5/20 = 25% and the baked-in CPU model SmolVLM-500M 8/20 = 40% in 216-280 s across runs (OrbStack, 24 CPUs; image grows 1.07 GB to 3.89 GB: 0.97 GB weights, 0.62 GB CPU torch, rest layers); PNG SHA-256 identical across runs on the same OS/image; decoded pixels and Q/A identical Mac vs Linux Docker 1400/1400 (`validation/determinism.log`, `reports/repeatability.md`) |
| Accuracy & validation | `make validate`: 1400/1400 answers re-derived from pixels, 1400/1400 wrong keys and flat images rejected, independent checker 1248 agree / 0 disagree / 152 abstain (`validation/validation.md`); 505 candidate scenes thrown away at build (1400 kept of 1905, `validation/REJECTIONS.md`); every count from one file, `reports/numbers.json` (`make report`) |
| Meaningful variation | 7 modules, 12-14 levels per module (d1-d14); axes: encoding, routing depth, clutter, degradation, temporal, cross-panel multi-hop; 696 distinct question texts in the final set, 1400 distinct images in the final set (0 duplicates; `reports/numbers.json`; v1 d1-d10 axis report: `reports/variation.md`) |
| Break-point finding | dense sweep (`reports/leaderboard.md`), binary search d1-d14 on fresh probes, 4 models (`reports/breaksearch.md`), difficulty curve 14/14 cells monotone (`validation/difficulty-curve.md`) |
| Originality & engineering | pixel-level answer re-derivation, mutation tests, a second checker with its own OCR and geometry (`scripts/hmi_audit/`); design notes in `TECH.md`; how it compares with ChartQA, PlotQA, CLEVR and a P&ID dataset, including where they are ahead: [TECH.md, Compared with](TECH.md#compared-with) |

Second seed (fresh tasks, built and validated 2026-12-06): seed 7 gives another 1400 tasks, all 1400 re-derived from pixels, every wrong key and flat image rejected; the independent checker agrees on 1232, abstains on 167 and disagrees on 1 (hmi_gauge-s7-00098: opened by hand, the key is right and the checker misread a glare-degraded bar; [validation/seed7/validation.md](validation/seed7/validation.md)). Any seed works: `.venv/bin/python -m scenetruth.cli make --seed 7 --n 1400 --families hmi --upto 14 --out out --run b21-seed7` then `.venv/bin/python -m scenetruth.cli validate --run out/b21-seed7 --out validation/seed7`.

## Final eval (B28): seed 42, 1400 tasks, d1-d14

12 models in the final eval (11 vision models + 1 text-only baseline). Set `out/b21-seed42` (d1-d14, validated 1400/1400 with 0 checker disagreements in [validation/validation.md](validation/validation.md)); one harness, prompt and parser for every model, temperature 0. Full table with Wilson 95% CIs, d14 per-module accuracy, break-points, $/1000 reads and latency: [results/final-summary.md](results/final-summary.md) (raw counts: [results/final-summary.csv](results/final-summary.csv)).

<!-- final:start -->
| model | n | accuracy (95% CI) | d1-d10 | d11-d14 | $/1000 reads | note |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | 700 | **84.4%** (81.6%-86.9%) | 94.9% | 77.6% | 20.83 | weighted 700 |
| claude-sonnet-5-5 | 1400 | **84.5%** (82.5%-86.3%) | 92.2% | 66.7% | 7.19 |  |
| claude-haiku-5-5 | 1400 | **73.6%** (71.3%-75.9%) | 87.3% | 42.2% | 0.59 |  |
| gemini-3.8-flash | 486 | **75.5%** (71.5%-79.1%) | 95.5% | 58.9% | 12.66 | PARTIAL |
| gemini-3.1-pro-preview | 82 | **63.4%** (52.6%-73.0%) | - | 63.4% | 50.39 | PARTIAL |
| moonshotai.kimi-k2.5 | 1400 | **62.6%** (60.0%-65.1%) | 77.8% | 27.6% | 3.09 |  |
| qwen.qwen3-vl-235b-a22b | 1400 | **47.9%** (45.3%-50.5%) | 64.7% | 9.4% | 3.11 |  |
| mistral.mistral-large-3-675b-instruct | 1400 | **38.4%** (35.8%-40.9%) | 48.6% | 14.9% | 0.73 |  |
| google.gemma-3-27b-it | 1400 | **32.6%** (30.2%-35.1%) | 42.7% | 9.4% | 0.19 |  |
| gemma-4-31b-it-4bit | 280 | **55.0%** (49.1%-60.7%) | 67.9% | 25.0% | 0 (local) | PARTIAL |
| Qwen2.5-VL-3B-Instruct-4bit | 1400 | **26.4%** (24.1%-28.7%) | 34.3% | 8.0% | 0 (local) |  |
| gpt-oss-120b-maas | 700 | **11.6%** (9.4%-14.2%) | 17.4% | 7.8% | 0.10 | TEXT-ONLY baseline (no image), same 700 as Opus |
<!-- final:end -->

Compare models by the d1-d10 and d11-d14 columns: the 700-item runs (Opus, Flash, gpt-oss) hold all 424 d11-d14 items, so their overall figure leans hard. PARTIAL runs stopped at a spend cap or are local and slow. Other checks: [validation/blind-baseline.md](validation/blind-baseline.md), [validation/difficulty-curve.md](validation/difficulty-curve.md), [validation/REJECTIONS.md](validation/REJECTIONS.md).

### v1 (d1-d10)

<!-- results:start -->
Canonical run `hmi-seed42`; every number here is rendered by `make report` from `results/hmi-seed42/` (see `reports/RESULTS.md`).

Opus 5.5 96.50% (1351/1400); Sonnet 5.5 92.93% (1301/1400); Haiku 5.5 89.00% (1246/1400); Gemma 4 31B (4-bit, local) 58.98% (151/256, PARTIAL 256/1400 scored); Qwen2.5-VL-3B (4-bit, local) 33.90% (437/1289, PARTIAL 1289/1400 scored); random baseline 13.07% (183/1400).

11 of 35 module x model cells are SAFE for unattended reading (Wilson 95% lower bound >= 95%; `reports/SAFE-MODEL-MATRIX.md`). Gauges and alarm logs are where models break first.
<!-- results:end -->

v1 Amazon Bedrock (`--models bedrock:<modelId>`, all 1400, d1-d10): Kimi K2.5 75.4%, Qwen3-VL 235B 62.3%,
Mistral Large 3 50.1%, Gemma 3 27B 43.6%; per-module tables, cost and latency in [results/bedrock-summary.md](results/bedrock-summary.md).

![break-points per module and model](reports/breakpoints.png)

Break-point search up to the hard tier d14 (Opus 5.5, Sonnet 5.5, Haiku 5.5, Kimi K2.5; table in [reports/breaksearch.md](reports/breaksearch.md)):
Opus 5.5 holds above 50% to d14 on 6 of 7 modules (annunciator breaks at d13); Kimi K2.5 breaks first everywhere (gauge and alarm_log at d6).

![break-point search d1-d14](reports/breaksearch.png)

## See vs think: the same questions without the image

The text-vs-image check: send the exact same question, options and format hint with NO image. If a model
still scores well, the task tests reasoning or priors, not seeing. Rows 1-2: same model, same 1400 tasks.

| set | model | text only, no image | with image | random baseline |
|---|---|---|---|---|
| v1, 1400 tasks, d1-d10 | Haiku 5.5 | 21.3% (298/1400) | 89.0% (1246/1400) | 13.1% |
| v1, 1400 tasks, d1-d10 | Sonnet 5.5 | 19.1% (268/1400) | 92.9% (1301/1400) | 13.1% |
| final, same 700 tasks, d1-d14 | gpt-oss-120b (text) vs Opus 5.5 (image) | 11.6% | 84.4% | - |

Without the image every model lands within 9 points of the random baseline; the image adds 68-74 points. A small leak remains
(blind > random + 10 pts: pid_count for both models, gauge for Haiku, annunciator for Sonnet), listed per template in [validation/blind-baseline.md](validation/blind-baseline.md).

## One sample sheet per module

| | |
|---|---|
| alarm log ![](reports/hmi-samples/contact_hmi_alarm_log.png) | annunciator ![](reports/hmi-samples/contact_hmi_annunciator.png) |
| gauge ![](reports/hmi-samples/contact_hmi_gauge.png) | 7-segment LCD ![](reports/hmi-samples/contact_hmi_lcd.png) |
| P&ID count ![](reports/hmi-samples/contact_hmi_pid_count.png) | shift diff ![](reports/hmi-samples/contact_hmi_shift_diff.png) |
| trend ![](reports/hmi-samples/contact_hmi_trend.png) | |

## Limitations

- Synthetic screens only: the look follows ISA-101 style HMIs but no real plant screenshot is in the set.
- The independent checker answers 1248 of 1400 tasks across all 7 modules and abstains on the other 152
  (most on trend and alarm_log); those 152 rest on the generator's own pixel re-derivation only.
- Several modules (lcd, annunciator, shift_diff, trend) are near 100% for Claude models: they saturate early.
- 20-25 tasks per (module, level) point: one task moves a point by 4-5%.
- Gemini rows are marked PARTIAL: they cover fewer tasks (cached answers older than the regenerated images were dropped), so they are not ranked against the full runs.
- Gemma and Qwen ran on part of the set only (labelled PARTIAL in `reports/RESULTS.md`).

## Credits and licences

SceneTruth is MIT licensed ([LICENSE](LICENSE)). Reused parts keep their own licences:

| part | licence |
|---|---|
| Pillow | MIT-CMU (HPND) |
| NumPy, SciPy | BSD-3-Clause |
| Matplotlib | Matplotlib licence (PSF-style, BSD-compatible) |
| ImageHash | BSD-2-Clause |
| PyWavelets, Typer, pytest | MIT |
| DejaVu Sans / Sans Mono fonts (bundled in `scenetruth/assets/`) | Bitstream Vera / DejaVu font licence, [scenetruth/assets/LICENSE_DEJAVU](scenetruth/assets/LICENSE_DEJAVU) |
| SmolVLM-500M-Instruct weights (downloaded at `make docker-build`, not in the repo) | Apache-2.0 |
| mlx, mlx-vlm (optional, local models only) | MIT |

Model APIs used for evaluation (Claude, Gemini / Vertex AI, Amazon Bedrock) are called through their public
endpoints with our own keys (read from the environment, never stored in the repo); no model weights are redistributed.
