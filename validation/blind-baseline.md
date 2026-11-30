# Blind text-only baseline

Question: how much of each module can a model answer from the question text alone, with NO image? If a module scores well above random without the image, its questions leak the answer.

Method: `scripts/blind_baseline.py` sends the same prompt as the real eval (same options and format hint) but no image, plus one line saying no image is attached and asking for a best guess. Effort low, all 1400 tasks of the canonical run, one call per task. Random = the seeded random baseline of the canonical run on the same tasks. Raw rows (with per-call token usage): `validation/blind-baseline/<model>.jsonl`.

## Haiku 5.5 (`claude-haiku-5-5`), n = 1400

Overall 298/1400 = 21.29% vs random 13.07%. Logged usage: 182747 input + 115378 output tokens = $0.0760 at the repo price table (`scenetruth/eval/adapters.py` PRICES), $0.0543 per 1000 reads.

| module | blind correct / n | blind acc | random acc | blind - random | flag (> random + 10 pts) |
|---|---|---|---|---|---|
| hmi_alarm_log | 31 / 200 | 15.50% | 13.00% | +2.5 pts | - |
| hmi_annunciator | 44 / 200 | 22.00% | 12.50% | +9.5 pts | - |
| hmi_gauge | 37 / 200 | 18.50% | 6.50% | +12.0 pts | LEAK |
| hmi_lcd | 20 / 200 | 10.00% | 10.00% | +0.0 pts | - |
| hmi_pid_count | 81 / 200 | 40.50% | 14.00% | +26.5 pts | LEAK |
| hmi_shift_diff | 44 / 200 | 22.00% | 19.50% | +2.5 pts | - |
| hmi_trend | 41 / 200 | 20.50% | 16.00% | +4.5 pts | - |

## Sonnet 5.5 (`claude-sonnet-5-5`), n = 1400

Overall 268/1400 = 19.14% vs random 13.07%. Logged usage: 182747 input + 132123 output tokens = $1.6867 at the repo price table (`scenetruth/eval/adapters.py` PRICES), $1.2048 per 1000 reads.

| module | blind correct / n | blind acc | random acc | blind - random | flag (> random + 10 pts) |
|---|---|---|---|---|---|
| hmi_alarm_log | 21 / 200 | 10.50% | 13.00% | -2.5 pts | - |
| hmi_annunciator | 51 / 200 | 25.50% | 12.50% | +13.0 pts | LEAK |
| hmi_gauge | 27 / 200 | 13.50% | 6.50% | +7.0 pts | - |
| hmi_lcd | 14 / 200 | 7.00% | 10.00% | -3.0 pts | - |
| hmi_pid_count | 68 / 200 | 34.00% | 14.00% | +20.0 pts | LEAK |
| hmi_shift_diff | 47 / 200 | 23.50% | 19.50% | +4.0 pts | - |
| hmi_trend | 40 / 200 | 20.00% | 16.00% | +4.0 pts | - |

## Leaking templates

For each flagged module: templates with n >= 5 whose blind accuracy beats the random baseline on the same template by more than 10 points. Generators are NOT changed here; this is the list to fix.

| model | module | template | blind correct / n | random correct / n |
|---|---|---|---|---|
| Haiku 5.5 | hmi_gauge | `alarm_count` | 16 / 69 (23.19%) | 6 / 69 (8.70%) |
| Haiku 5.5 | hmi_gauge | `headroom` | 8 / 57 (14.04%) | 1 / 57 (1.75%) |
| Haiku 5.5 | hmi_gauge | `type_alarm_count` | 3 / 11 (27.27%) | 0 / 11 (0.00%) |
| Haiku 5.5 | hmi_pid_count | `fed_despite_blocked_line` | 4 / 9 (44.44%) | 1 / 9 (11.11%) |
| Haiku 5.5 | hmi_pid_count | `min_valves_to_open` | 11 / 15 (73.33%) | 0 / 15 (0.00%) |
| Haiku 5.5 | hmi_pid_count | `not_open_on_line` | 6 / 24 (25.00%) | 1 / 24 (4.17%) |
| Haiku 5.5 | hmi_pid_count | `reachable_count` | 10 / 40 (25.00%) | 1 / 40 (2.50%) |
| Haiku 5.5 | hmi_pid_count | `restore_flow` | 14 / 44 (31.82%) | 8 / 44 (18.18%) |
| Haiku 5.5 | hmi_pid_count | `valve_state` | 23 / 33 (69.70%) | 14 / 33 (42.42%) |
| Haiku 5.5 | hmi_pid_count | `vessels_lost_if_closed` | 8 / 17 (47.06%) | 1 / 17 (5.88%) |
| Haiku 5.5 | hmi_pid_count | `vessels_lost_if_two_closed` | 3 / 9 (33.33%) | 0 / 9 (0.00%) |
| Sonnet 5.5 | hmi_annunciator | `aligned_count` | 5 / 19 (26.32%) | 2 / 19 (10.53%) |
| Sonnet 5.5 | hmi_annunciator | `busiest_row` | 9 / 40 (22.50%) | 2 / 40 (5.00%) |
| Sonnet 5.5 | hmi_annunciator | `count_state` | 6 / 30 (20.00%) | 1 / 30 (3.33%) |
| Sonnet 5.5 | hmi_annunciator | `right_neighbour` | 16 / 25 (64.00%) | 10 / 25 (40.00%) |
| Sonnet 5.5 | hmi_annunciator | `tag_row_cross` | 6 / 20 (30.00%) | 1 / 20 (5.00%) |
| Sonnet 5.5 | hmi_pid_count | `fed_despite_blocked_line` | 4 / 9 (44.44%) | 1 / 9 (11.11%) |
| Sonnet 5.5 | hmi_pid_count | `min_valves_to_open` | 11 / 15 (73.33%) | 0 / 15 (0.00%) |
| Sonnet 5.5 | hmi_pid_count | `not_open_on_line` | 6 / 24 (25.00%) | 1 / 24 (4.17%) |
| Sonnet 5.5 | hmi_pid_count | `open_valves_cut_off` | 3 / 9 (33.33%) | 2 / 9 (22.22%) |
| Sonnet 5.5 | hmi_pid_count | `restore_flow` | 13 / 44 (29.55%) | 8 / 44 (18.18%) |
| Sonnet 5.5 | hmi_pid_count | `vessels_lost_if_closed` | 9 / 17 (52.94%) | 1 / 17 (5.88%) |
| Sonnet 5.5 | hmi_pid_count | `vessels_lost_if_two_closed` | 2 / 9 (22.22%) | 0 / 9 (0.00%) |
