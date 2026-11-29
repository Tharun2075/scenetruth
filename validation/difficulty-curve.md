# Difficulty curve (Haiku 5.5, Sonnet 5.5)

Runs: before = `out/hmi-seed42-v1` (v1), after = `out/hmi-seed42` (v2, generator fixes). A cell is one module x model. An inversion beyond noise is a pair of levels i < j where j scores higher with a one-sided Fisher exact p < 0.05. Raw up-steps are adjacent levels where the harder one scores higher by any margin (with 20-25 tasks a point, one task is 4-5 points).

| | monotone cells (no inversion beyond noise) | raw adjacent up-steps | inversions beyond noise |
|---|---|---|---|
| before (v1) | 12/14 | 22 | 5 |
| after (v2) | 14/14 | 20 | 0 |

## Inversions beyond noise

- before: hmi_alarm_log haiku: level 5 -> 9 (p=0.024)
- before: hmi_alarm_log haiku: level 6 -> 8 (p=0.007)
- before: hmi_alarm_log haiku: level 6 -> 9 (p=0.000)
- before: hmi_alarm_log haiku: level 7 -> 9 (p=0.004)
- before: hmi_alarm_log sonnet: level 6 -> 9 (p=0.010)
- after: none

## Per-level accuracy (correct/n, level 1 first)

| module | model | before (v1) | after (v2) |
|---|---|---|---|
| hmi_alarm_log | haiku | 17/20 19/20 19/20 17/20 15/20 10/20 13/20 18/20 20/20 13/20 | 17/20 19/20 19/20 17/20 15/20 10/20 12/20 13/20 13/20 10/20 |
| hmi_alarm_log | sonnet | 16/20 20/20 18/20 17/20 16/20 14/20 17/20 18/20 20/20 15/20 | 16/20 20/20 18/20 17/20 16/20 14/20 14/20 16/20 12/20 13/20 |
| hmi_annunciator | haiku | 25/25 25/25 25/25 25/25 25/25 24/25 25/25 23/25 | 25/25 25/25 25/25 25/25 25/25 24/25 25/25 23/25 |
| hmi_annunciator | sonnet | 25/25 25/25 25/25 25/25 25/25 23/25 25/25 24/25 | 25/25 25/25 25/25 25/25 25/25 23/25 25/25 24/25 |
| hmi_gauge | haiku | 25/25 22/25 24/25 20/25 20/25 16/25 14/25 7/25 | 25/25 22/25 24/25 20/25 20/25 16/25 14/25 7/25 |
| hmi_gauge | sonnet | 25/25 25/25 23/25 22/25 24/25 22/25 17/25 14/25 | 25/25 25/25 23/25 22/25 24/25 22/25 17/25 14/25 |
| hmi_lcd | haiku | 20/20 20/20 20/20 20/20 20/20 19/20 20/20 19/20 19/20 20/20 | 20/20 20/20 20/20 20/20 20/20 19/20 20/20 19/20 19/20 20/20 |
| hmi_lcd | sonnet | 20/20 20/20 20/20 20/20 20/20 19/20 20/20 20/20 20/20 20/20 | 20/20 20/20 20/20 20/20 20/20 19/20 20/20 20/20 20/20 20/20 |
| hmi_pid_count | haiku | 20/20 20/20 20/20 20/20 20/20 20/20 16/20 11/20 13/20 6/20 | 20/20 20/20 20/20 20/20 20/20 20/20 16/20 11/20 13/20 6/20 |
| hmi_pid_count | sonnet | 20/20 20/20 20/20 20/20 20/20 20/20 17/20 14/20 15/20 13/20 | 20/20 20/20 20/20 20/20 20/20 20/20 17/20 14/20 15/20 13/20 |
| hmi_shift_diff | haiku | 25/25 25/25 25/25 25/25 24/25 25/25 24/25 25/25 | 25/25 25/25 25/25 25/25 24/25 25/25 24/25 25/25 |
| hmi_shift_diff | sonnet | 25/25 25/25 25/25 25/25 25/25 25/25 25/25 25/25 | 25/25 25/25 25/25 25/25 25/25 25/25 25/25 25/25 |
| hmi_trend | haiku | 25/25 24/25 24/25 24/25 25/25 23/25 25/25 25/25 | 25/25 24/25 24/25 24/25 25/25 23/25 25/25 25/25 |
| hmi_trend | sonnet | 25/25 25/25 25/25 25/25 25/25 24/25 25/25 24/25 | 25/25 25/25 25/25 25/25 25/25 24/25 25/25 24/25 |

## Honest notes

- Fix (v2): alarm_log d8-d10 had been dominated by templates that were 100% for both models (kth_oldest, largest_gap, count_pri_between). The hard templates (unack_nth_value, max_value_unack, value_diff) now carry d9-d10, and the easy ones moved down. Only alarm_log d7-d10 and the pid_count question text changed (111 tasks); every other image and answer is byte-identical to v1.
- alarm_log d6 is still a local dip (Haiku 10/20), but no harder level beats it beyond noise.
- lcd, annunciator, shift_diff, trend and pid_count d1-6 stay near 100% for both models: these modules are saturated, so their curves are flat by design, not monotone by evidence.
- Not tuned to a model answer: the generator change moved template-to-level mapping only; no answer key was edited by hand.
