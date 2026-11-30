# Break-point search, HMI modules, difficulty d1-d14

Break-point = first difficulty where probe accuracy drops below 50%. `>14` = never below 50% up to d14.
Binary search over each module's real levels (d1-d10 plus the hard tier d11-d14; gauge, trend, annunciator and shift_diff have no d9-d10). Probe tasks use fresh seeds, separate from the seed-42 n=1400 eval (dense sweep: leaderboard.md, breakpoints.png).
k = 20 tasks per probed bin for Haiku 5.5 and Kimi K2.5 (Bedrock), k = 10 for Sonnet 5.5 and Opus 5.5 (spend cap). Small k: one bin can sit below a harder one (e.g. Sonnet annunciator d13 0/10, d14 2/10).

![break-point search d1-d14](breaksearch.png)

## Break-point per module

| module | claude-opus-5-5 | claude-sonnet-5-5 | claude-haiku-5-5 | kimi-k2.5 |
|---|---|---|---|---|
| hmi_alarm_log | >14 | >14 | 10 | 6 |
| hmi_annunciator | 13 | 13 | 13 | 8 |
| hmi_gauge | >14 | 11 | 8 | 6 |
| hmi_lcd | >14 | >14 | 13 | 13 |
| hmi_pid_count | >14 | 14 | 10 | 7 |
| hmi_shift_diff | >14 | >14 | 13 | 12 |
| hmi_trend | >14 | 14 | 14 | 11 |

## Every probed bin

| model | module | break-point | probed bins (correct/n) |
|---|---|---|---|
| claude-opus-5-5 | hmi_alarm_log | >14 | d14: 10/10 |
| claude-opus-5-5 | hmi_annunciator | 13 | d6: 10/10, d11: 10/10, d12: 10/10, d13: 2/10, d14: 2/10 |
| claude-opus-5-5 | hmi_gauge | >14 | d14: 10/10 |
| claude-opus-5-5 | hmi_lcd | >14 | d14: 7/10 |
| claude-opus-5-5 | hmi_pid_count | >14 | d14: 6/10 |
| claude-opus-5-5 | hmi_shift_diff | >14 | d14: 9/10 |
| claude-opus-5-5 | hmi_trend | >14 | d14: 7/10 |
| claude-sonnet-5-5 | hmi_alarm_log | >14 | d14: 10/10 |
| claude-sonnet-5-5 | hmi_annunciator | 13 | d6: 10/10, d11: 7/10, d12: 10/10, d13: 0/10, d14: 2/10 |
| claude-sonnet-5-5 | hmi_gauge | 11 | d6: 9/10, d8: 6/10, d11: 4/10, d14: 2/10 |
| claude-sonnet-5-5 | hmi_lcd | >14 | d14: 7/10 |
| claude-sonnet-5-5 | hmi_pid_count | 14 | d7: 7/10, d11: 9/10, d13: 7/10, d14: 3/10 |
| claude-sonnet-5-5 | hmi_shift_diff | >14 | d14: 5/10 |
| claude-sonnet-5-5 | hmi_trend | 14 | d6: 9/10, d11: 10/10, d13: 6/10, d14: 3/10 |
| claude-haiku-5-5 | hmi_alarm_log | 10 | d7: 11/20, d9: 10/20, d10: 4/20, d11: 8/20, d14: 7/20 |
| claude-haiku-5-5 | hmi_annunciator | 13 | d6: 19/20, d11: 13/20, d12: 11/20, d13: 5/20, d14: 5/20 |
| claude-haiku-5-5 | hmi_gauge | 8 | d6: 14/20, d7: 12/20, d8: 5/20, d11: 5/20, d14: 2/20 |
| claude-haiku-5-5 | hmi_lcd | 13 | d7: 20/20, d11: 20/20, d12: 19/20, d13: 8/20, d14: 2/20 |
| claude-haiku-5-5 | hmi_pid_count | 10 | d7: 13/20, d9: 15/20, d10: 6/20, d11: 9/20, d14: 1/20 |
| claude-haiku-5-5 | hmi_shift_diff | 13 | d6: 19/20, d11: 20/20, d12: 18/20, d13: 7/20, d14: 1/20 |
| claude-haiku-5-5 | hmi_trend | 14 | d6: 19/20, d11: 15/20, d13: 11/20, d14: 6/20 |
| moonshotai.kimi-k2.5 | hmi_alarm_log | 6 | d4: 15/20, d5: 17/20, d6: 8/20, d7: 5/20, d14: 2/20 |
| moonshotai.kimi-k2.5 | hmi_annunciator | 8 | d6: 18/20, d7: 16/20, d8: 9/20, d11: 5/20, d14: 0/20 |
| moonshotai.kimi-k2.5 | hmi_gauge | 6 | d3: 12/20, d5: 10/20, d6: 7/20, d14: 0/20 |
| moonshotai.kimi-k2.5 | hmi_lcd | 13 | d7: 19/20, d11: 19/20, d12: 18/20, d13: 0/20, d14: 1/20 |
| moonshotai.kimi-k2.5 | hmi_pid_count | 7 | d4: 17/20, d6: 12/20, d7: 7/20, d14: 1/20 |
| moonshotai.kimi-k2.5 | hmi_shift_diff | 12 | d6: 20/20, d11: 11/20, d12: 2/20, d13: 1/20, d14: 4/20 |
| moonshotai.kimi-k2.5 | hmi_trend | 11 | d6: 15/20, d8: 17/20, d11: 5/20, d14: 6/20 |
