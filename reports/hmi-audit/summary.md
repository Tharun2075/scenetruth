# HMI pixel truth audit

run: out/b8-seed42  tasks: 1400  checker time: 237s
AGREE 583  DISAGREE 0  ABSTAIN 817

## Per module

| group | n | agree | disagree | abstain | abstain % |
|---|---|---|---|---|---|
| hmi_alarm_log | 200 | 98 | 0 | 102 | 51 |
| hmi_annunciator | 200 | 38 | 0 | 162 | 81 |
| hmi_gauge | 200 | 15 | 0 | 185 | 92 |
| hmi_lcd | 200 | 29 | 0 | 171 | 86 |
| hmi_pid_count | 200 | 196 | 0 | 4 | 2 |
| hmi_shift_diff | 200 | 64 | 0 | 136 | 68 |
| hmi_trend | 200 | 143 | 0 | 57 | 28 |

## Per module x template

| group | n | agree | disagree | abstain | abstain % |
|---|---|---|---|---|---|
| hmi_alarm_log:alarm_time | 28 | 26 | 0 | 2 | 7 |
| hmi_alarm_log:count_before_high | 14 | 13 | 0 | 1 | 7 |
| hmi_alarm_log:count_pri_between | 13 | 0 | 0 | 13 | 100 |
| hmi_alarm_log:kth_oldest | 7 | 5 | 0 | 2 | 29 |
| hmi_alarm_log:largest_gap | 3 | 3 | 0 | 0 | 0 |
| hmi_alarm_log:latest_alarm | 23 | 20 | 0 | 3 | 13 |
| hmi_alarm_log:max_value_unack | 18 | 0 | 0 | 18 | 100 |
| hmi_alarm_log:nth_high_after | 7 | 4 | 0 | 3 | 43 |
| hmi_alarm_log:oldest_unack_value | 22 | 0 | 0 | 22 | 100 |
| hmi_alarm_log:unack_nth_value | 17 | 0 | 0 | 17 | 100 |
| hmi_alarm_log:unacked_high | 27 | 27 | 0 | 0 | 0 |
| hmi_alarm_log:value_diff | 21 | 0 | 0 | 21 | 100 |
| hmi_annunciator:aligned_count | 19 | 0 | 0 | 19 | 100 |
| hmi_annunciator:busiest_panel_state | 34 | 0 | 0 | 34 | 100 |
| hmi_annunciator:busiest_row | 40 | 6 | 0 | 34 | 85 |
| hmi_annunciator:count_state | 30 | 17 | 0 | 13 | 43 |
| hmi_annunciator:exactly_one_lit | 2 | 0 | 0 | 2 | 100 |
| hmi_annunciator:right_neighbour | 25 | 8 | 0 | 17 | 68 |
| hmi_annunciator:row_state_tag | 30 | 7 | 0 | 23 | 77 |
| hmi_annunciator:tag_row_cross | 20 | 0 | 0 | 20 | 100 |
| hmi_gauge:alarm_count | 69 | 0 | 0 | 69 | 100 |
| hmi_gauge:headroom | 57 | 11 | 0 | 46 | 81 |
| hmi_gauge:hi_of_highest | 2 | 0 | 0 | 2 | 100 |
| hmi_gauge:highest_of_type | 24 | 0 | 0 | 24 | 100 |
| hmi_gauge:least_headroom | 3 | 0 | 0 | 3 | 100 |
| hmi_gauge:read_value | 34 | 4 | 0 | 30 | 88 |
| hmi_gauge:type_alarm_count | 11 | 0 | 0 | 11 | 100 |
| hmi_lcd:below_dev | 6 | 0 | 0 | 6 | 100 |
| hmi_lcd:cas_below | 4 | 0 | 0 | 4 | 100 |
| hmi_lcd:count_above | 8 | 0 | 0 | 8 | 100 |
| hmi_lcd:count_mode | 7 | 0 | 0 | 7 | 100 |
| hmi_lcd:count_not | 11 | 0 | 0 | 11 | 100 |
| hmi_lcd:furthest_loop | 35 | 10 | 0 | 25 | 71 |
| hmi_lcd:man_dev | 8 | 0 | 0 | 8 | 100 |
| hmi_lcd:manual_output | 30 | 12 | 0 | 18 | 60 |
| hmi_lcd:max_out_pv | 1 | 0 | 0 | 1 | 100 |
| hmi_lcd:mode_maxout_dev | 9 | 0 | 0 | 9 | 100 |
| hmi_lcd:pv_minus_sp | 22 | 4 | 0 | 18 | 82 |
| hmi_lcd:rank2_loop | 5 | 0 | 0 | 5 | 100 |
| hmi_lcd:rank3_loop | 3 | 0 | 0 | 3 | 100 |
| hmi_lcd:read_pv | 18 | 3 | 0 | 15 | 83 |
| hmi_lcd:spread | 14 | 0 | 0 | 14 | 100 |
| hmi_lcd:sum_all | 3 | 0 | 0 | 3 | 100 |
| hmi_lcd:sum_mode | 5 | 0 | 0 | 5 | 100 |
| hmi_lcd:sum_not | 11 | 0 | 0 | 11 | 100 |
| hmi_pid_count:fed_despite_blocked_line | 9 | 9 | 0 | 0 | 0 |
| hmi_pid_count:min_valves_to_open | 15 | 15 | 0 | 0 | 0 |
| hmi_pid_count:not_open_on_line | 24 | 24 | 0 | 0 | 0 |
| hmi_pid_count:open_valves_cut_off | 9 | 7 | 0 | 2 | 22 |
| hmi_pid_count:reachable_count | 40 | 38 | 0 | 2 | 5 |
| hmi_pid_count:restore_flow | 44 | 44 | 0 | 0 | 0 |
| hmi_pid_count:valve_state | 33 | 33 | 0 | 0 | 0 |
| hmi_pid_count:vessels_lost_if_closed | 17 | 17 | 0 | 0 | 0 |
| hmi_pid_count:vessels_lost_if_two_closed | 9 | 9 | 0 | 0 | 0 |
| hmi_shift_diff:added_feeder | 4 | 0 | 0 | 4 | 100 |
| hmi_shift_diff:changed_breaker | 20 | 17 | 0 | 3 | 15 |
| hmi_shift_diff:changed_state_both | 5 | 0 | 0 | 5 | 100 |
| hmi_shift_diff:count_changed | 35 | 14 | 0 | 21 | 60 |
| hmi_shift_diff:largest_load_change | 17 | 0 | 0 | 17 | 100 |
| hmi_shift_diff:largest_load_rise | 4 | 0 | 0 | 4 | 100 |
| hmi_shift_diff:load_change_over_abs | 4 | 0 | 0 | 4 | 100 |
| hmi_shift_diff:load_fell_count | 15 | 0 | 0 | 15 | 100 |
| hmi_shift_diff:load_rose_over | 13 | 0 | 0 | 13 | 100 |
| hmi_shift_diff:net_load_total | 4 | 0 | 0 | 4 | 100 |
| hmi_shift_diff:not_changed_state | 4 | 0 | 0 | 4 | 100 |
| hmi_shift_diff:opened_breaker | 41 | 22 | 0 | 19 | 46 |
| hmi_shift_diff:removed_feeder | 1 | 0 | 0 | 1 | 100 |
| hmi_shift_diff:state_in_b | 29 | 11 | 0 | 18 | 62 |
| hmi_shift_diff:switched_on_load | 4 | 0 | 0 | 4 | 100 |
| hmi_trend:count_above_at | 17 | 9 | 0 | 8 | 47 |
| hmi_trend:count_above_at_peak | 7 | 2 | 0 | 5 | 71 |
| hmi_trend:first_to_cross | 8 | 4 | 0 | 4 | 50 |
| hmi_trend:hi_excursions | 38 | 31 | 0 | 7 | 18 |
| hmi_trend:highest_at | 27 | 22 | 0 | 5 | 19 |
| hmi_trend:minutes_above | 7 | 3 | 0 | 4 | 57 |
| hmi_trend:most_minutes_above | 4 | 0 | 0 | 4 | 100 |
| hmi_trend:peak_time | 12 | 10 | 0 | 2 | 17 |
| hmi_trend:rank_at | 27 | 18 | 0 | 9 | 33 |
| hmi_trend:second_to_cross | 3 | 0 | 0 | 3 | 100 |
| hmi_trend:value_at | 48 | 44 | 0 | 4 | 8 |
| hmi_trend:value_at_peak | 2 | 0 | 0 | 2 | 100 |

## Per module x level

| group | n | agree | disagree | abstain | abstain % |
|---|---|---|---|---|---|
| hmi_alarm_log:d1 | 20 | 16 | 0 | 4 | 20 |
| hmi_alarm_log:d10 | 20 | 5 | 0 | 15 | 75 |
| hmi_alarm_log:d2 | 20 | 16 | 0 | 4 | 20 |
| hmi_alarm_log:d3 | 20 | 15 | 0 | 5 | 25 |
| hmi_alarm_log:d4 | 20 | 16 | 0 | 4 | 20 |
| hmi_alarm_log:d5 | 20 | 10 | 0 | 10 | 50 |
| hmi_alarm_log:d6 | 20 | 0 | 0 | 20 | 100 |
| hmi_alarm_log:d7 | 20 | 4 | 0 | 16 | 80 |
| hmi_alarm_log:d8 | 20 | 9 | 0 | 11 | 55 |
| hmi_alarm_log:d9 | 20 | 7 | 0 | 13 | 65 |
| hmi_annunciator:d1 | 25 | 18 | 0 | 7 | 28 |
| hmi_annunciator:d2 | 25 | 15 | 0 | 10 | 40 |
| hmi_annunciator:d3 | 25 | 3 | 0 | 22 | 88 |
| hmi_annunciator:d4 | 25 | 2 | 0 | 23 | 92 |
| hmi_annunciator:d5 | 25 | 0 | 0 | 25 | 100 |
| hmi_annunciator:d6 | 25 | 0 | 0 | 25 | 100 |
| hmi_annunciator:d7 | 25 | 0 | 0 | 25 | 100 |
| hmi_annunciator:d8 | 25 | 0 | 0 | 25 | 100 |
| hmi_gauge:d1 | 25 | 0 | 0 | 25 | 100 |
| hmi_gauge:d2 | 25 | 1 | 0 | 24 | 96 |
| hmi_gauge:d3 | 25 | 4 | 0 | 21 | 84 |
| hmi_gauge:d4 | 25 | 2 | 0 | 23 | 92 |
| hmi_gauge:d5 | 25 | 4 | 0 | 21 | 84 |
| hmi_gauge:d6 | 25 | 2 | 0 | 23 | 92 |
| hmi_gauge:d7 | 25 | 2 | 0 | 23 | 92 |
| hmi_gauge:d8 | 25 | 0 | 0 | 25 | 100 |
| hmi_lcd:d1 | 20 | 3 | 0 | 17 | 85 |
| hmi_lcd:d10 | 20 | 0 | 0 | 20 | 100 |
| hmi_lcd:d2 | 20 | 19 | 0 | 1 | 5 |
| hmi_lcd:d3 | 20 | 7 | 0 | 13 | 65 |
| hmi_lcd:d4 | 20 | 0 | 0 | 20 | 100 |
| hmi_lcd:d5 | 20 | 0 | 0 | 20 | 100 |
| hmi_lcd:d6 | 20 | 0 | 0 | 20 | 100 |
| hmi_lcd:d7 | 20 | 0 | 0 | 20 | 100 |
| hmi_lcd:d8 | 20 | 0 | 0 | 20 | 100 |
| hmi_lcd:d9 | 20 | 0 | 0 | 20 | 100 |
| hmi_pid_count:d1 | 20 | 20 | 0 | 0 | 0 |
| hmi_pid_count:d10 | 20 | 19 | 0 | 1 | 5 |
| hmi_pid_count:d2 | 20 | 20 | 0 | 0 | 0 |
| hmi_pid_count:d3 | 20 | 20 | 0 | 0 | 0 |
| hmi_pid_count:d4 | 20 | 20 | 0 | 0 | 0 |
| hmi_pid_count:d5 | 20 | 20 | 0 | 0 | 0 |
| hmi_pid_count:d6 | 20 | 20 | 0 | 0 | 0 |
| hmi_pid_count:d7 | 20 | 20 | 0 | 0 | 0 |
| hmi_pid_count:d8 | 20 | 19 | 0 | 1 | 5 |
| hmi_pid_count:d9 | 20 | 18 | 0 | 2 | 10 |
| hmi_shift_diff:d1 | 25 | 25 | 0 | 0 | 0 |
| hmi_shift_diff:d2 | 25 | 18 | 0 | 7 | 28 |
| hmi_shift_diff:d3 | 25 | 11 | 0 | 14 | 56 |
| hmi_shift_diff:d4 | 25 | 6 | 0 | 19 | 76 |
| hmi_shift_diff:d5 | 25 | 4 | 0 | 21 | 84 |
| hmi_shift_diff:d6 | 25 | 0 | 0 | 25 | 100 |
| hmi_shift_diff:d7 | 25 | 0 | 0 | 25 | 100 |
| hmi_shift_diff:d8 | 25 | 0 | 0 | 25 | 100 |
| hmi_trend:d1 | 25 | 25 | 0 | 0 | 0 |
| hmi_trend:d2 | 25 | 24 | 0 | 1 | 4 |
| hmi_trend:d3 | 25 | 25 | 0 | 0 | 0 |
| hmi_trend:d4 | 25 | 19 | 0 | 6 | 24 |
| hmi_trend:d5 | 25 | 14 | 0 | 11 | 44 |
| hmi_trend:d6 | 25 | 14 | 0 | 11 | 44 |
| hmi_trend:d7 | 25 | 12 | 0 | 13 | 52 |
| hmi_trend:d8 | 25 | 10 | 0 | 15 | 60 |

## Disagreements (0)

