# Break-point search, HMI modules (binary search over difficulty, fresh probe tasks, k=20 per bin)

Break-point = first difficulty where accuracy drops below 50%. `>N` = never below 50% up to the top level N.
Probe tasks use fresh seeds, separate from the seed-42 n=1400 eval (see leaderboard.md for the dense sweep).

| model | module | break-point | probed bins (correct/n) |
|---|---|---|---|
| claude-haiku-5-5 | hmi_alarm_log | >10 | d8: 13/20, d10: 15/20 |
| claude-haiku-5-5 | hmi_annunciator | >8 | d8: 17/20 |
| claude-haiku-5-5 | hmi_gauge | 8 | d4: 14/20, d6: 14/20, d7: 12/20, d8: 5/20 |
| claude-haiku-5-5 | hmi_lcd | >10 | d8: 20/20, d10: 19/20 |
| claude-haiku-5-5 | hmi_pid_count | 10 | d5: 20/20, d8: 14/20, d9: 15/20, d10: 6/20 |
| claude-haiku-5-5 | hmi_shift_diff | >8 | d8: 20/20 |
| claude-haiku-5-5 | hmi_trend | >8 | d8: 18/20 |
| claude-sonnet-5-5 | hmi_alarm_log | >10 | d10: 17/20 |
| claude-sonnet-5-5 | hmi_annunciator | >8 | d8: 20/20 |
| claude-sonnet-5-5 | hmi_gauge | >8 | d8: 13/20 |
| claude-sonnet-5-5 | hmi_lcd | >10 | d10: 20/20 |
| claude-sonnet-5-5 | hmi_pid_count | >10 | d8: 16/20, d10: 14/20 |
| claude-sonnet-5-5 | hmi_shift_diff | >8 | d8: 20/20 |
| claude-sonnet-5-5 | hmi_trend | >8 | d8: 17/20 |

Only claude-haiku-5-5 breaks inside the range: hmi_gauge at d8 (5/20) and hmi_pid_count at d10 (6/20).
claude-sonnet-5-5 stays at or above 50% on every module at the top level.
