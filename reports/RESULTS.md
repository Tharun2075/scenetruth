# Results

Canonical run: `hmi-seed42 (seed 42, n 1400, 7 HMI modules x 200 tasks)`. Every number below is computed by `scripts/report.py` from the snapshot in `results/hmi-seed42/` (sha256 of each file in `MANIFEST.json`).

Accuracy = correct / scored; scored = status ok + unparsed (the reply has no clean ANSWER line); `correct` is the repo scorer's verdict (`scenetruth/scoring.py`), which still credits an unparsed reply whose text contains the right answer (Gemma: 6 such rows). Same rule as `accuracy_table`. Skipped rows (model offline / not run) are excluded and counted here. A model with fewer than 1400 scored rows is a PARTIAL run and is labelled so.

| model | scored n | correct | accuracy | Wilson 95% CI | unparsed | skipped | coverage |
|---|---|---|---|---|---|---|---|
| Opus 5.5 (`claude-opus-5-5`) | 1400 | 1351 | 96.50% | 95.40% - 97.34% | 0 | 0 | complete |
| Sonnet 5.5 (`claude-sonnet-5-5`) | 1400 | 1301 | 92.93% | 91.46% - 94.16% | 0 | 0 | complete |
| Haiku 5.5 (`claude-haiku-5-5`) | 1400 | 1246 | 89.00% | 87.25% - 90.53% | 13 | 0 | complete |
| Gemma 4 31B (4-bit, local) (`mlx-community/gemma-4-31b-it-4bit`) | 256 | 151 | 58.98% | 52.87% - 64.83% | 89 | 1144 | PARTIAL (256/1400) |
| Qwen2.5-VL-3B (4-bit, local) (`mlx-community/Qwen2.5-VL-3B-Instruct-4bit`) | 1289 | 437 | 33.90% | 31.37% - 36.53% | 2 | 111 | PARTIAL (1289/1400) |
| random baseline (`random`) | 1400 | 183 | 13.07% | 11.41% - 14.94% | 0 | 0 | complete |

Excluded: `gemini-3.8-flash` (all 1400 rows skipped (no cached answers), not scored)

## Per module (accuracy, scored n)

| module | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 | Gemma 4 31B (4-bit, local) | Qwen2.5-VL-3B (4-bit, local) | random baseline |
|---|---|---|---|---|---|---|
| hmi_alarm_log | 82.00% (n=200) | 78.00% (n=200) | 72.50% (n=200) | 66.67% (n=33) | 41.94% (n=124) | 13.00% (n=200) |
| hmi_annunciator | 99.50% (n=200) | 98.50% (n=200) | 98.50% (n=200) | 75.00% (n=40) | 23.00% (n=200) | 12.50% (n=200) |
| hmi_gauge | 98.00% (n=200) | 86.00% (n=200) | 74.00% (n=200) | 52.50% (n=40) | 20.50% (n=200) | 6.50% (n=200) |
| hmi_lcd | 100.00% (n=200) | 99.50% (n=200) | 98.50% (n=200) | 67.39% (n=46) | 35.00% (n=200) | 10.00% (n=200) |
| hmi_pid_count | 96.50% (n=200) | 89.50% (n=200) | 83.00% (n=200) | 36.36% (n=33) | 46.67% (n=165) | 14.00% (n=200) |
| hmi_shift_diff | 100.00% (n=200) | 100.00% (n=200) | 99.00% (n=200) | 40.62% (n=32) | 40.50% (n=200) | 19.50% (n=200) |
| hmi_trend | 99.50% (n=200) | 99.00% (n=200) | 97.50% (n=200) | 68.75% (n=32) | 35.00% (n=200) | 16.00% (n=200) |

Partial runs (Gemma, Qwen) cover different task subsets, so their per-module numbers are not comparable with each other or with the complete runs.
