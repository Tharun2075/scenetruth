# Safe-model matrix

Which model can read which control-room screen unattended. Source: `hmi-seed42 (seed 42, n 1400, 7 HMI modules x 200 tasks)`, rendered by `scripts/report.py` from `results/hmi-seed42/`.

Verdict on the LOWER bound of the Wilson 95% interval (z = 1.96), so a small n cannot earn SAFE:

- **SAFE**: CI low >= 95%
- **HUMAN-IN-THE-LOOP**: CI low 80% to < 95%
- **UNSAFE**: CI low < 80%

Scope: synthetic screens, levels 1-10 pooled (harder levels pull the bound down), one prompt, temperature 0 / effort low. A SAFE verdict here is necessary, not sufficient, for plant use (see `docs/INDUSTRY-MAPPING.md`).

No cost-per-1000-reads column: the canonical run logged answers but not per-call token usage, and the brief allows cost only from logged usage. (The text-only baseline in `validation/blind-baseline.md` does log usage per row.)

## Verdict grid

| module | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 | Gemma 4 31B (4-bit, local) | Qwen2.5-VL-3B (4-bit, local) |
|---|---|---|---|---|---|
| hmi_alarm_log | **UNSAFE** 82.00% | **UNSAFE** 78.00% | **UNSAFE** 72.50% | **UNSAFE** 66.67% | **UNSAFE** 41.94% |
| hmi_annunciator | **SAFE** 99.50% | **SAFE** 98.50% | **SAFE** 98.50% | **UNSAFE** 75.00% | **UNSAFE** 23.00% |
| hmi_gauge | **HUMAN-IN-THE-LOOP** 98.00% | **HUMAN-IN-THE-LOOP** 86.00% | **UNSAFE** 74.00% | **UNSAFE** 52.50% | **UNSAFE** 20.50% |
| hmi_lcd | **SAFE** 100.00% | **SAFE** 99.50% | **SAFE** 98.50% | **UNSAFE** 67.39% | **UNSAFE** 35.00% |
| hmi_pid_count | **HUMAN-IN-THE-LOOP** 96.50% | **HUMAN-IN-THE-LOOP** 89.50% | **UNSAFE** 83.00% | **UNSAFE** 36.36% | **UNSAFE** 46.67% |
| hmi_shift_diff | **SAFE** 100.00% | **SAFE** 100.00% | **SAFE** 99.00% | **UNSAFE** 40.62% | **UNSAFE** 40.50% |
| hmi_trend | **SAFE** 99.50% | **SAFE** 99.00% | **HUMAN-IN-THE-LOOP** 97.50% | **UNSAFE** 68.75% | **UNSAFE** 35.00% |

## Full table

| module | model | correct / n | accuracy | Wilson 95% CI | verdict |
|---|---|---|---|---|---|
| hmi_alarm_log | Opus 5.5 | 164 / 200 | 82.00% | 76.09% - 86.71% | UNSAFE |
| hmi_annunciator | Opus 5.5 | 199 / 200 | 99.50% | 97.22% - 99.91% | SAFE |
| hmi_gauge | Opus 5.5 | 196 / 200 | 98.00% | 94.97% - 99.22% | HUMAN-IN-THE-LOOP |
| hmi_lcd | Opus 5.5 | 200 / 200 | 100.00% | 98.12% - 100.00% | SAFE |
| hmi_pid_count | Opus 5.5 | 193 / 200 | 96.50% | 92.95% - 98.29% | HUMAN-IN-THE-LOOP |
| hmi_shift_diff | Opus 5.5 | 200 / 200 | 100.00% | 98.12% - 100.00% | SAFE |
| hmi_trend | Opus 5.5 | 199 / 200 | 99.50% | 97.22% - 99.91% | SAFE |
| hmi_alarm_log | Sonnet 5.5 | 156 / 200 | 78.00% | 71.76% - 83.18% | UNSAFE |
| hmi_annunciator | Sonnet 5.5 | 197 / 200 | 98.50% | 95.68% - 99.49% | SAFE |
| hmi_gauge | Sonnet 5.5 | 172 / 200 | 86.00% | 80.51% - 90.13% | HUMAN-IN-THE-LOOP |
| hmi_lcd | Sonnet 5.5 | 199 / 200 | 99.50% | 97.22% - 99.91% | SAFE |
| hmi_pid_count | Sonnet 5.5 | 179 / 200 | 89.50% | 84.48% - 93.03% | HUMAN-IN-THE-LOOP |
| hmi_shift_diff | Sonnet 5.5 | 200 / 200 | 100.00% | 98.12% - 100.00% | SAFE |
| hmi_trend | Sonnet 5.5 | 198 / 200 | 99.00% | 96.43% - 99.73% | SAFE |
| hmi_alarm_log | Haiku 5.5 | 145 / 200 | 72.50% | 65.93% - 78.22% | UNSAFE |
| hmi_annunciator | Haiku 5.5 | 197 / 200 | 98.50% | 95.68% - 99.49% | SAFE |
| hmi_gauge | Haiku 5.5 | 148 / 200 | 74.00% | 67.51% - 79.59% | UNSAFE |
| hmi_lcd | Haiku 5.5 | 197 / 200 | 98.50% | 95.68% - 99.49% | SAFE |
| hmi_pid_count | Haiku 5.5 | 166 / 200 | 83.00% | 77.18% - 87.57% | UNSAFE |
| hmi_shift_diff | Haiku 5.5 | 198 / 200 | 99.00% | 96.43% - 99.73% | SAFE |
| hmi_trend | Haiku 5.5 | 195 / 200 | 97.50% | 94.28% - 98.93% | HUMAN-IN-THE-LOOP |
| hmi_alarm_log | Gemma 4 31B (4-bit, local) (partial run) | 22 / 33 | 66.67% | 49.61% - 80.25% | UNSAFE |
| hmi_annunciator | Gemma 4 31B (4-bit, local) (partial run) | 30 / 40 | 75.00% | 59.81% - 85.81% | UNSAFE |
| hmi_gauge | Gemma 4 31B (4-bit, local) (partial run) | 21 / 40 | 52.50% | 37.50% - 67.06% | UNSAFE |
| hmi_lcd | Gemma 4 31B (4-bit, local) (partial run) | 31 / 46 | 67.39% | 52.97% - 79.13% | UNSAFE |
| hmi_pid_count | Gemma 4 31B (4-bit, local) (partial run) | 12 / 33 | 36.36% | 22.19% - 53.38% | UNSAFE |
| hmi_shift_diff | Gemma 4 31B (4-bit, local) (partial run) | 13 / 32 | 40.62% | 25.52% - 57.74% | UNSAFE |
| hmi_trend | Gemma 4 31B (4-bit, local) (partial run) | 22 / 32 | 68.75% | 51.43% - 82.05% | UNSAFE |
| hmi_alarm_log | Qwen2.5-VL-3B (4-bit, local) (partial run) | 52 / 124 | 41.94% | 33.62% - 50.74% | UNSAFE |
| hmi_annunciator | Qwen2.5-VL-3B (4-bit, local) | 46 / 200 | 23.00% | 17.71% - 29.31% | UNSAFE |
| hmi_gauge | Qwen2.5-VL-3B (4-bit, local) | 41 / 200 | 20.50% | 15.49% - 26.63% | UNSAFE |
| hmi_lcd | Qwen2.5-VL-3B (4-bit, local) | 70 / 200 | 35.00% | 28.73% - 41.84% | UNSAFE |
| hmi_pid_count | Qwen2.5-VL-3B (4-bit, local) (partial run) | 77 / 165 | 46.67% | 39.22% - 54.27% | UNSAFE |
| hmi_shift_diff | Qwen2.5-VL-3B (4-bit, local) | 81 / 200 | 40.50% | 33.94% - 47.42% | UNSAFE |
| hmi_trend | Qwen2.5-VL-3B (4-bit, local) | 70 / 200 | 35.00% | 28.73% - 41.84% | UNSAFE |

## Headline

- SAFE cells (11): hmi_annunciator x Opus 5.5, hmi_lcd x Opus 5.5, hmi_shift_diff x Opus 5.5, hmi_trend x Opus 5.5, hmi_annunciator x Sonnet 5.5, hmi_lcd x Sonnet 5.5, hmi_shift_diff x Sonnet 5.5, hmi_trend x Sonnet 5.5, hmi_annunciator x Haiku 5.5, hmi_lcd x Haiku 5.5, hmi_shift_diff x Haiku 5.5
- HUMAN-IN-THE-LOOP cells (5): hmi_gauge x Opus 5.5, hmi_pid_count x Opus 5.5, hmi_gauge x Sonnet 5.5, hmi_pid_count x Sonnet 5.5, hmi_trend x Haiku 5.5
- UNSAFE cells: 19

![safe-model matrix](safe-model-matrix.png)
