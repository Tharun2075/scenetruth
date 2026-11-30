# HMI pixel truth audit

run: out/b21-seed42  tasks: 1400  checker time: 236s
AGREE 1248  DISAGREE 0  ABSTAIN 152

## Per module

| group | n | agree | disagree | abstain | abstain % |
|---|---|---|---|---|---|
| hmi_alarm_log | 200 | 165 | 0 | 35 | 18 |
| hmi_annunciator | 200 | 178 | 0 | 22 | 11 |
| hmi_gauge | 200 | 172 | 0 | 28 | 14 |
| hmi_lcd | 200 | 185 | 0 | 15 | 8 |
| hmi_pid_count | 200 | 193 | 0 | 7 | 4 |
| hmi_shift_diff | 200 | 200 | 0 | 0 | 0 |
| hmi_trend | 200 | 155 | 0 | 45 | 22 |

## Per module x template

| group | n | agree | disagree | abstain | abstain % |
|---|---|---|---|---|---|
| hmi_alarm_log:alarm_time | 20 | 18 | 0 | 2 | 10 |
| hmi_alarm_log:bar_above | 5 | 5 | 0 | 0 | 0 |
| hmi_alarm_log:bar_hop | 14 | 13 | 0 | 1 | 7 |
| hmi_alarm_log:count_before_high | 10 | 10 | 0 | 0 | 0 |
| hmi_alarm_log:count_pri_between | 5 | 4 | 0 | 1 | 20 |
| hmi_alarm_log:count_where | 19 | 18 | 0 | 1 | 5 |
| hmi_alarm_log:kth_oldest | 7 | 6 | 0 | 1 | 14 |
| hmi_alarm_log:largest_gap | 1 | 1 | 0 | 0 | 0 |
| hmi_alarm_log:latest_alarm | 26 | 23 | 0 | 3 | 12 |
| hmi_alarm_log:max_value_unack | 8 | 4 | 0 | 4 | 50 |
| hmi_alarm_log:nth_high_after | 6 | 6 | 0 | 0 | 0 |
| hmi_alarm_log:oldest_unack_value | 13 | 8 | 0 | 5 | 38 |
| hmi_alarm_log:unack_nth_value | 21 | 16 | 0 | 5 | 24 |
| hmi_alarm_log:unacked_high | 15 | 15 | 0 | 0 | 0 |
| hmi_alarm_log:value_diff | 16 | 12 | 0 | 4 | 25 |
| hmi_alarm_log:value_sum | 14 | 6 | 0 | 8 | 57 |
| hmi_annunciator:aligned_count | 15 | 13 | 0 | 2 | 13 |
| hmi_annunciator:busiest_panel_state | 21 | 18 | 0 | 3 | 14 |
| hmi_annunciator:busiest_row | 25 | 24 | 0 | 1 | 4 |
| hmi_annunciator:count_state | 21 | 21 | 0 | 0 | 0 |
| hmi_annunciator:exactly_one_lit | 4 | 4 | 0 | 0 | 0 |
| hmi_annunciator:prefix_lit_count | 32 | 28 | 0 | 4 | 12 |
| hmi_annunciator:right_neighbour | 20 | 20 | 0 | 0 | 0 |
| hmi_annunciator:row_state_tag | 19 | 18 | 0 | 1 | 5 |
| hmi_annunciator:tag_row_cross | 11 | 7 | 0 | 4 | 36 |
| hmi_annunciator:unack_lone_count | 16 | 10 | 0 | 6 | 38 |
| hmi_annunciator:unack_prefix_count | 16 | 15 | 0 | 1 | 6 |
| hmi_gauge:alarm_count | 68 | 54 | 0 | 14 | 21 |
| hmi_gauge:headroom | 43 | 43 | 0 | 0 | 0 |
| hmi_gauge:hi_of_highest | 6 | 5 | 0 | 1 | 17 |
| hmi_gauge:highest_of_type | 17 | 17 | 0 | 0 | 0 |
| hmi_gauge:least_headroom | 4 | 4 | 0 | 0 | 0 |
| hmi_gauge:read_value | 25 | 24 | 0 | 1 | 4 |
| hmi_gauge:type_alarm_count | 37 | 25 | 0 | 12 | 32 |
| hmi_lcd:bar_above | 14 | 14 | 0 | 0 | 0 |
| hmi_lcd:bar_outside | 14 | 14 | 0 | 0 | 0 |
| hmi_lcd:below_dev | 5 | 4 | 0 | 1 | 20 |
| hmi_lcd:cas_below | 3 | 3 | 0 | 0 | 0 |
| hmi_lcd:count_mode | 5 | 4 | 0 | 1 | 20 |
| hmi_lcd:count_not | 3 | 2 | 0 | 1 | 33 |
| hmi_lcd:furthest_loop | 20 | 19 | 0 | 1 | 5 |
| hmi_lcd:man_dev | 5 | 5 | 0 | 0 | 0 |
| hmi_lcd:manual_output | 19 | 18 | 0 | 1 | 5 |
| hmi_lcd:max_out_pv | 5 | 4 | 0 | 1 | 20 |
| hmi_lcd:mode_maxout_dev | 9 | 8 | 0 | 1 | 11 |
| hmi_lcd:pv_minus_sp | 19 | 17 | 0 | 2 | 11 |
| hmi_lcd:rank2_loop | 5 | 5 | 0 | 0 | 0 |
| hmi_lcd:rank3_loop | 5 | 5 | 0 | 0 | 0 |
| hmi_lcd:read_pv | 19 | 18 | 0 | 1 | 5 |
| hmi_lcd:spread | 9 | 8 | 0 | 1 | 11 |
| hmi_lcd:sum_all | 2 | 2 | 0 | 0 | 0 |
| hmi_lcd:sum_mode | 5 | 5 | 0 | 0 | 0 |
| hmi_lcd:sum_not | 6 | 5 | 0 | 1 | 17 |
| hmi_lcd:unit_sum | 28 | 25 | 0 | 3 | 11 |
| hmi_pid_count:fed_despite_blocked_line | 27 | 26 | 0 | 1 | 4 |
| hmi_pid_count:min_valves_to_open | 15 | 14 | 0 | 1 | 7 |
| hmi_pid_count:not_open_on_line | 14 | 14 | 0 | 0 | 0 |
| hmi_pid_count:open_valves_cut_off | 24 | 22 | 0 | 2 | 8 |
| hmi_pid_count:reachable_count | 28 | 27 | 0 | 1 | 4 |
| hmi_pid_count:restore_flow | 40 | 40 | 0 | 0 | 0 |
| hmi_pid_count:valve_state | 22 | 22 | 0 | 0 | 0 |
| hmi_pid_count:vessels_lost_if_closed | 11 | 9 | 0 | 2 | 18 |
| hmi_pid_count:vessels_lost_if_two_closed | 19 | 19 | 0 | 0 | 0 |
| hmi_shift_diff:added_feeder | 3 | 3 | 0 | 0 | 0 |
| hmi_shift_diff:bar_crossed | 16 | 16 | 0 | 0 | 0 |
| hmi_shift_diff:bar_rose_past | 16 | 16 | 0 | 0 | 0 |
| hmi_shift_diff:changed_breaker | 9 | 9 | 0 | 0 | 0 |
| hmi_shift_diff:changed_load_net | 32 | 32 | 0 | 0 | 0 |
| hmi_shift_diff:changed_state_both | 2 | 2 | 0 | 0 | 0 |
| hmi_shift_diff:count_changed | 28 | 28 | 0 | 0 | 0 |
| hmi_shift_diff:largest_load_change | 6 | 6 | 0 | 0 | 0 |
| hmi_shift_diff:largest_load_rise | 6 | 6 | 0 | 0 | 0 |
| hmi_shift_diff:load_change_over_abs | 4 | 4 | 0 | 0 | 0 |
| hmi_shift_diff:load_fell_count | 7 | 7 | 0 | 0 | 0 |
| hmi_shift_diff:load_rose_over | 11 | 11 | 0 | 0 | 0 |
| hmi_shift_diff:net_load_total | 1 | 1 | 0 | 0 | 0 |
| hmi_shift_diff:not_changed_state | 6 | 6 | 0 | 0 | 0 |
| hmi_shift_diff:opened_breaker | 30 | 30 | 0 | 0 | 0 |
| hmi_shift_diff:removed_feeder | 2 | 2 | 0 | 0 | 0 |
| hmi_shift_diff:state_in_b | 18 | 18 | 0 | 0 | 0 |
| hmi_shift_diff:switched_on_load | 3 | 3 | 0 | 0 | 0 |
| hmi_trend:count_above_at | 10 | 7 | 0 | 3 | 30 |
| hmi_trend:count_above_at_peak | 3 | 1 | 0 | 2 | 67 |
| hmi_trend:crowded_crossings | 32 | 14 | 0 | 18 | 56 |
| hmi_trend:first_to_cross | 5 | 1 | 0 | 4 | 80 |
| hmi_trend:hi_excursions | 27 | 24 | 0 | 3 | 11 |
| hmi_trend:highest_at | 19 | 19 | 0 | 0 | 0 |
| hmi_trend:minutes_above | 5 | 4 | 0 | 1 | 20 |
| hmi_trend:most_minutes_above | 2 | 2 | 0 | 0 | 0 |
| hmi_trend:peak_time | 10 | 10 | 0 | 0 | 0 |
| hmi_trend:rank_at | 23 | 20 | 0 | 3 | 13 |
| hmi_trend:second_to_cross | 3 | 0 | 0 | 3 | 100 |
| hmi_trend:total_crossings | 32 | 25 | 0 | 7 | 22 |
| hmi_trend:value_at | 29 | 28 | 0 | 1 | 3 |

## Per module x level

| group | n | agree | disagree | abstain | abstain % |
|---|---|---|---|---|---|
| hmi_alarm_log:d1 | 15 | 15 | 0 | 0 | 0 |
| hmi_alarm_log:d10 | 14 | 12 | 0 | 2 | 14 |
| hmi_alarm_log:d11 | 14 | 10 | 0 | 4 | 29 |
| hmi_alarm_log:d12 | 14 | 9 | 0 | 5 | 36 |
| hmi_alarm_log:d13 | 14 | 13 | 0 | 1 | 7 |
| hmi_alarm_log:d14 | 14 | 13 | 0 | 1 | 7 |
| hmi_alarm_log:d2 | 15 | 14 | 0 | 1 | 7 |
| hmi_alarm_log:d3 | 15 | 13 | 0 | 2 | 13 |
| hmi_alarm_log:d4 | 15 | 11 | 0 | 4 | 27 |
| hmi_alarm_log:d5 | 14 | 11 | 0 | 3 | 21 |
| hmi_alarm_log:d6 | 14 | 10 | 0 | 4 | 29 |
| hmi_alarm_log:d7 | 14 | 10 | 0 | 4 | 29 |
| hmi_alarm_log:d8 | 14 | 12 | 0 | 2 | 14 |
| hmi_alarm_log:d9 | 14 | 12 | 0 | 2 | 14 |
| hmi_annunciator:d1 | 17 | 17 | 0 | 0 | 0 |
| hmi_annunciator:d11 | 16 | 13 | 0 | 3 | 19 |
| hmi_annunciator:d12 | 16 | 15 | 0 | 1 | 6 |
| hmi_annunciator:d13 | 16 | 15 | 0 | 1 | 6 |
| hmi_annunciator:d14 | 16 | 10 | 0 | 6 | 38 |
| hmi_annunciator:d2 | 17 | 17 | 0 | 0 | 0 |
| hmi_annunciator:d3 | 17 | 17 | 0 | 0 | 0 |
| hmi_annunciator:d4 | 17 | 17 | 0 | 0 | 0 |
| hmi_annunciator:d5 | 17 | 15 | 0 | 2 | 12 |
| hmi_annunciator:d6 | 17 | 14 | 0 | 3 | 18 |
| hmi_annunciator:d7 | 17 | 13 | 0 | 4 | 24 |
| hmi_annunciator:d8 | 17 | 15 | 0 | 2 | 12 |
| hmi_gauge:d1 | 17 | 17 | 0 | 0 | 0 |
| hmi_gauge:d11 | 16 | 15 | 0 | 1 | 6 |
| hmi_gauge:d12 | 16 | 14 | 0 | 2 | 12 |
| hmi_gauge:d13 | 16 | 8 | 0 | 8 | 50 |
| hmi_gauge:d14 | 16 | 7 | 0 | 9 | 56 |
| hmi_gauge:d2 | 17 | 17 | 0 | 0 | 0 |
| hmi_gauge:d3 | 17 | 16 | 0 | 1 | 6 |
| hmi_gauge:d4 | 17 | 15 | 0 | 2 | 12 |
| hmi_gauge:d5 | 17 | 17 | 0 | 0 | 0 |
| hmi_gauge:d6 | 17 | 17 | 0 | 0 | 0 |
| hmi_gauge:d7 | 17 | 16 | 0 | 1 | 6 |
| hmi_gauge:d8 | 17 | 13 | 0 | 4 | 24 |
| hmi_lcd:d1 | 15 | 15 | 0 | 0 | 0 |
| hmi_lcd:d10 | 14 | 14 | 0 | 0 | 0 |
| hmi_lcd:d11 | 14 | 12 | 0 | 2 | 14 |
| hmi_lcd:d12 | 14 | 13 | 0 | 1 | 7 |
| hmi_lcd:d13 | 14 | 14 | 0 | 0 | 0 |
| hmi_lcd:d14 | 14 | 14 | 0 | 0 | 0 |
| hmi_lcd:d2 | 15 | 15 | 0 | 0 | 0 |
| hmi_lcd:d3 | 15 | 15 | 0 | 0 | 0 |
| hmi_lcd:d4 | 15 | 12 | 0 | 3 | 20 |
| hmi_lcd:d5 | 14 | 12 | 0 | 2 | 14 |
| hmi_lcd:d6 | 14 | 13 | 0 | 1 | 7 |
| hmi_lcd:d7 | 14 | 13 | 0 | 1 | 7 |
| hmi_lcd:d8 | 14 | 12 | 0 | 2 | 14 |
| hmi_lcd:d9 | 14 | 11 | 0 | 3 | 21 |
| hmi_pid_count:d1 | 15 | 15 | 0 | 0 | 0 |
| hmi_pid_count:d10 | 14 | 12 | 0 | 2 | 14 |
| hmi_pid_count:d11 | 14 | 14 | 0 | 0 | 0 |
| hmi_pid_count:d12 | 14 | 14 | 0 | 0 | 0 |
| hmi_pid_count:d13 | 14 | 14 | 0 | 0 | 0 |
| hmi_pid_count:d14 | 14 | 13 | 0 | 1 | 7 |
| hmi_pid_count:d2 | 15 | 15 | 0 | 0 | 0 |
| hmi_pid_count:d3 | 15 | 15 | 0 | 0 | 0 |
| hmi_pid_count:d4 | 15 | 15 | 0 | 0 | 0 |
| hmi_pid_count:d5 | 14 | 14 | 0 | 0 | 0 |
| hmi_pid_count:d6 | 14 | 14 | 0 | 0 | 0 |
| hmi_pid_count:d7 | 14 | 13 | 0 | 1 | 7 |
| hmi_pid_count:d8 | 14 | 13 | 0 | 1 | 7 |
| hmi_pid_count:d9 | 14 | 12 | 0 | 2 | 14 |
| hmi_shift_diff:d1 | 17 | 17 | 0 | 0 | 0 |
| hmi_shift_diff:d11 | 16 | 16 | 0 | 0 | 0 |
| hmi_shift_diff:d12 | 16 | 16 | 0 | 0 | 0 |
| hmi_shift_diff:d13 | 16 | 16 | 0 | 0 | 0 |
| hmi_shift_diff:d14 | 16 | 16 | 0 | 0 | 0 |
| hmi_shift_diff:d2 | 17 | 17 | 0 | 0 | 0 |
| hmi_shift_diff:d3 | 17 | 17 | 0 | 0 | 0 |
| hmi_shift_diff:d4 | 17 | 17 | 0 | 0 | 0 |
| hmi_shift_diff:d5 | 17 | 17 | 0 | 0 | 0 |
| hmi_shift_diff:d6 | 17 | 17 | 0 | 0 | 0 |
| hmi_shift_diff:d7 | 17 | 17 | 0 | 0 | 0 |
| hmi_shift_diff:d8 | 17 | 17 | 0 | 0 | 0 |
| hmi_trend:d1 | 17 | 17 | 0 | 0 | 0 |
| hmi_trend:d11 | 16 | 12 | 0 | 4 | 25 |
| hmi_trend:d12 | 16 | 13 | 0 | 3 | 19 |
| hmi_trend:d13 | 16 | 9 | 0 | 7 | 44 |
| hmi_trend:d14 | 16 | 5 | 0 | 11 | 69 |
| hmi_trend:d2 | 17 | 17 | 0 | 0 | 0 |
| hmi_trend:d3 | 17 | 17 | 0 | 0 | 0 |
| hmi_trend:d4 | 17 | 16 | 0 | 1 | 6 |
| hmi_trend:d5 | 17 | 14 | 0 | 3 | 18 |
| hmi_trend:d6 | 17 | 12 | 0 | 5 | 29 |
| hmi_trend:d7 | 17 | 13 | 0 | 4 | 24 |
| hmi_trend:d8 | 17 | 10 | 0 | 7 | 41 |

## Disagreements (0)

