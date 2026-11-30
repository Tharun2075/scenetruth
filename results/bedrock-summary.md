# Amazon Bedrock eval: SceneTruth canonical 1400 (b8-seed42)

Same prompt template and parser as the main harness; temperature 0, default thinking.
Accuracy = correct / (ok + unparsed): an unparsed reply counts as WRONG and is also listed separately below. Skipped/error rows are excluded. CI = Wilson 95%. Break-point = first difficulty with accuracy < 50% ('-' = never below 50%).
Cost and latency come from the per-call ledger (token counts x AWS list price, USD, us-east-1 on-demand); a cost per 1000 reads covers every billed call of that model, retries excluded.
maxTokens 2048 for every model: long reasoning replies cut off before ANSWER count as unparsed (most of Kimi K2.5's and Qwen3-VL's unparsed rows, mainly hmi_pid_count).

## moonshotai.kimi-k2.5 (moonshotai.kimi-k2.5): vision, all 1400

Cost per 1000 reads: $1.45; latency median 2.7s, p90 8.3s (1400 billed calls, $2.03)

| module | accuracy | n | Wilson 95% CI | break-point |
|---|---|---|---|---|
| hmi_alarm_log | 59.5% | 200 | 52.6%-66.1% | 7 |
| hmi_annunciator | 83.0% | 200 | 77.2%-87.6% | 8 |
| hmi_gauge | 58.5% | 200 | 51.6%-65.1% | 6 |
| hmi_lcd | 99.5% | 200 | 97.2%-99.9% | - |
| hmi_pid_count | 59.0% | 200 | 52.1%-65.6% | 7 |
| hmi_shift_diff | 86.5% | 200 | 81.1%-90.6% | 8 |
| hmi_trend | 81.5% | 200 | 75.5%-86.3% | - |
| **all** | **75.4%** | 1400 | 73.0%-77.5% | |

## mistral.mistral-large-3-675b-instruct (mistral.mistral-large-3-675b-instruct): vision, all 1400

Cost per 1000 reads: $0.54; latency median 1.5s, p90 2.7s (1400 billed calls, $0.76)

| module | accuracy | n | Wilson 95% CI | break-point |
|---|---|---|---|---|
| hmi_alarm_log | 45.5% | 200 | 38.7%-52.4% | 6 |
| hmi_annunciator | 41.0% | 200 | 34.4%-47.9% | 3 |
| hmi_gauge | 41.0% | 200 | 34.4%-47.9% | 2 |
| hmi_lcd | 68.5% | 200 | 61.8%-74.5% | 7 |
| hmi_pid_count | 48.0% | 200 | 41.2%-54.9% | 6 |
| hmi_shift_diff | 62.5% | 200 | 55.6%-68.9% | 5 |
| hmi_trend | 44.0% | 200 | 37.3%-50.9% | 3 |
| **all** | **50.1%** | 1400 | 47.5%-52.7% | |

## google.gemma-3-27b-it (google.gemma-3-27b-it): vision, all 1400

Cost per 1000 reads: $0.14; latency median 1.7s, p90 6.1s (1400 billed calls, $0.19)

| module | accuracy | n | Wilson 95% CI | break-point |
|---|---|---|---|---|
| hmi_alarm_log | 41.5% | 200 | 34.9%-48.4% | 6 |
| hmi_annunciator | 34.0% | 200 | 27.8%-40.8% | 3 |
| hmi_gauge | 37.5% | 200 | 31.1%-44.4% | 3 |
| hmi_lcd | 68.5% | 200 | 61.8%-74.5% | 8 |
| hmi_pid_count | 38.5% | 200 | 32.0%-45.4% | 1 |
| hmi_shift_diff | 44.0% | 200 | 37.3%-50.9% | 4 |
| hmi_trend | 41.0% | 200 | 34.4%-47.9% | 3 |
| **all** | **43.6%** | 1400 | 41.0%-46.2% | |

## qwen.qwen3-vl-235b-a22b (qwen.qwen3-vl-235b-a22b): vision, all 1400

Cost per 1000 reads: $1.26; latency median 3.3s, p90 22.5s (1400 billed calls, $1.77)

| module | accuracy | n | Wilson 95% CI | break-point |
|---|---|---|---|---|
| hmi_alarm_log | 50.0% | 200 | 43.1%-56.9% | 6 |
| hmi_annunciator | 51.0% | 200 | 44.1%-57.8% | 6 |
| hmi_gauge | 46.5% | 200 | 39.7%-53.4% | 4 |
| hmi_lcd | 94.5% | 200 | 90.4%-96.9% | - |
| hmi_pid_count | 58.0% | 200 | 51.1%-64.6% | 7 |
| hmi_shift_diff | 73.5% | 200 | 67.0%-79.1% | 8 |
| hmi_trend | 62.5% | 200 | 55.6%-68.9% | 3 |
| **all** | **62.3%** | 1400 | 59.7%-64.8% | |

## Parse failures and excluded rows

unparsed = reply had no parseable ANSWER (counted wrong above); skipped = spend cap reached before the call (excluded).

| model | task | status | reply start |
|---|---|---|---|
| moonshotai.kimi-k2.5 | hmi_alarm_log-s42-00048 | unparsed |  I need to find the most recent UNACK alarm and the oldest ACK alarm.  |
| moonshotai.kimi-k2.5 | hmi_alarm_log-s42-00188 | unparsed |  I need to find: 1. The most recent UNACK alarm 2. The oldest ACK alar |
| moonshotai.kimi-k2.5 | hmi_alarm_log-s42-00335 | unparsed |  I need to find the 10th oldest alarm by counting from the bottom (old |
| moonshotai.kimi-k2.5 | hmi_alarm_log-s42-00888 | unparsed |  I need to find the most recent UNACK alarm and the oldest ACK alarm,  |
| moonshotai.kimi-k2.5 | hmi_alarm_log-s42-00972 | unparsed |  I need to find the most recent UNACK alarm and the oldest ACK alarm.  |
| moonshotai.kimi-k2.5 | hmi_alarm_log-s42-01175 | unparsed |  I need to find the most recent UNACK alarm and the oldest ACK alarm.  |
| moonshotai.kimi-k2.5 | hmi_alarm_log-s42-01245 | unparsed |  I need to find the 10th oldest alarm by counting from the bottom (old |
| moonshotai.kimi-k2.5 | hmi_alarm_log-s42-01259 | unparsed |  I need to find the unacknowledged (UNACK) alarms, sort them by time ( |
| moonshotai.kimi-k2.5 | hmi_gauge-s42-00483 | unparsed |  I need to find how far TI-525 is below its HI alarm limit.  First, le |
| moonshotai.kimi-k2.5 | hmi_gauge-s42-01260 | unparsed |  I need to check each instrument to see if it's above its HI alarm lim |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00044 | unparsed |  I need to find the path from P-389 to DR-863B with the fewest CLOSED  |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00051 | unparsed |  I need to trace the flow from pump P-158 through open valves to desti |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00058 | unparsed |  I need to trace the flow paths from P-239 to the destination vessels  |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00065 | unparsed |  I need to trace the flow from P-345 through the steam header system a |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00093 | unparsed |  I need to trace the flow paths from pump P-152 through open valves to |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00135 | unparsed |  I need to find destination vessels that receive flow from P-134 despi |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00191 | unparsed |  I need to trace the flow paths from pump P-182 through open valves to |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00198 | unparsed |  I need to trace the flow from pump P-196 through open valves to see w |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00205 | unparsed |  I need to trace the flow from P-235 (the source vessel on the left) t |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00240 | unparsed |  I need to identify the horizontal line that feeds TK-366 and count th |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00247 | unparsed |  I need to trace the path from P-279 to DR-769 and find which closed v |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00254 | unparsed |  I need to find the path from P-105 to RX-781 with the fewest CLOSED v |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00261 | unparsed |  I need to trace all possible paths from pump P-111 to destination ves |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00268 | unparsed |  I need to trace the flow from pump P-217 and find which OPEN valves a |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00317 | unparsed |  I need to find the path from P-313 to HX-451 with the fewest CLOSED v |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00331 | unparsed |  I need to trace the flow from P-237 to see which destination vessels  |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00338 | unparsed |  I need to trace all possible paths from P-255 through open valves to  |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00345 | unparsed |  I need to trace the flow from pump P-196 and find which OPEN valves a |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00373 | unparsed |  I need to trace the flow paths from pump P-399 through open valves to |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00394 | unparsed |  I need to trace the flow paths from pump P-172 through open valves to |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00401 | unparsed |  I need to find the path from P-323 to TK-842 with the fewest CLOSED v |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00415 | unparsed |  I need to trace the flow from P-208 through the system and see which  |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00457 | unparsed |  I need to trace the flow paths from pump P-262 through open valves to |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00478 | unparsed |  I need to trace the flow from pump P-176 and find which OPEN valves a |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00485 | unparsed |  I need to trace the flow from P-161 through the system and see which  |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00548 | unparsed |  I need to trace flow from P-263 through the system, identifying which |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00555 | unparsed |  I need to trace the flow from P-134 (the source vessel on the left) t |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00597 | unparsed |  I need to trace the path from P-217 to TK-539C and find which closed  |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00611 | unparsed |  I need to trace the flow paths from P-300 to each destination vessel, |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00625 | unparsed |  I need to trace the flow paths from P-302 to see which destination ve |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00667 | unparsed |  I need to trace the flow paths from pump P-220 through open valves to |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00681 | unparsed |  I need to trace the flow paths from P-337 to determine which destinat |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00688 | unparsed |  I need to trace the flow from pump P-241 and find which OPEN valves a |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00744 | unparsed |  I need to find the path from P-265 to RX-472C with the fewest CLOSED  |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00758 | unparsed |  I need to trace the flow paths from P-184 to each destination vessel, |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00814 | unparsed |  I need to find the path from P-234 to DR-726C with the fewest CLOSED  |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00821 | unparsed |  I need to trace all possible paths from pump P-256 to destination ves |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00863 | unparsed |  I need to identify the horizontal line that feeds TK-206 and count va |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00877 | unparsed |  I need to find the path from P-164 to HX-586 with the fewest CLOSED v |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00891 | unparsed |  I need to trace all possible paths from P-120 through open valves to  |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00905 | unparsed |  I need to trace the flow paths from the pump P-126 to see which desti |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00954 | unparsed |  I need to trace the path from P-336 to DR-750, finding which closed v |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00968 | unparsed |  I need to trace all possible paths from pump P-239 through open valve |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-00975 | unparsed |  I need to trace flow from P-121 through the system, identifying which |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01024 | unparsed |  I need to find the path from P-183 to DR-595 with the fewest CLOSED v |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01031 | unparsed |  I need to find the path from P-212 to DR-492 with the fewest CLOSED v |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01038 | unparsed |  I need to trace flow from P-314 through the system, identifying which |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01045 | unparsed |  I need to trace the flow paths from P-246 to each destination vessel, |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01087 | unparsed |  I need to trace the flow paths from pump P-253 through open valves to |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01094 | unparsed |  I need to trace all possible paths from pump P-169 through open valve |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01101 | unparsed |  I need to find the path from P-159 to TK-342 with the fewest CLOSED v |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01108 | unparsed |  I need to trace flow from P-247 through the system, identifying which |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01115 | unparsed |  I need to trace the flow from pump P-115 and find which OPEN valves a |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01150 | unparsed |  I need to trace the flow paths from pump P-176 through open valves to |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01171 | unparsed |  I need to trace the flow paths from pump P-162 through open valves to |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01178 | unparsed |  I need to trace the flow from pump P-228 and find which OPEN valves a |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01185 | unparsed |  I need to trace flow from P-316 through the system, identifying which |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01234 | unparsed |  I need to find the path from P-361 to TK-734 with the fewest CLOSED v |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01241 | unparsed |  I need to trace all possible paths from pump P-340 through open valve |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01248 | unparsed |  I need to trace all possible paths from pump P-179 through open valve |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01255 | unparsed |  I need to trace the flow from pump P-106 and find which OPEN valves a |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01304 | unparsed |  I need to find the path from P-241 to HX-438C with the fewest CLOSED  |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01325 | unparsed |  I need to trace the flow paths from P-156 to each destination vessel, |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01374 | unparsed |  I need to trace all possible paths from pump P-378 through open valve |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01381 | unparsed |  I need to trace the path from P-134 to TK-791, finding which closed v |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01388 | unparsed |  I need to trace flow from P-185 through the system, identifying which |
| moonshotai.kimi-k2.5 | hmi_pid_count-s42-01395 | unparsed |  I need to trace the flow paths from the pump P-137 to each destinatio |
| mistral.mistral-large-3-675b-instruct | hmi_lcd-s42-00536 | unparsed | To find the loop with the second largest /PV - SP/ (absolute differenc |
| mistral.mistral-large-3-675b-instruct | hmi_shift_diff-s42-01391 | unparsed | ANSWER: CB-331B |
| mistral.mistral-large-3-675b-instruct | hmi_trend-s42-00498 | unparsed | - The dashed HI alarm line is at the value of 120 on the vertical axis |
| google.gemma-3-27b-it | hmi_alarm_log-s42-00209 | unparsed | Let's analyze the time sequence of alarms to find the longest quiet pe |
| google.gemma-3-27b-it | hmi_alarm_log-s42-00419 | unparsed | Let's analyze the alarm timestamps to find the longest quiet period.   |
| google.gemma-3-27b-it | hmi_pid_count-s42-01017 | unparsed | Here's how we can trace the flow path to determine the correct valve:  |
| google.gemma-3-27b-it | hmi_trend-s42-00036 | unparsed | ANSWER: PT-328A |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00132 | unparsed | First, identify the unacknowledged (UNACK) alarms from the list, sorte |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00139 | unparsed | The most recent HIGH priority alarm is at 14:52 (TT-965B, TEMP HIHI, L |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00195 | unparsed | Looking at the "ACTIVE ALARMS" list, sorted by time (oldest at the top |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00251 | unparsed | Looking at the alarm list between 11:28 and 12:10:  - 11:28: TT-687 (T |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00349 | unparsed | To find the alarm that came after the longest quiet period, we need to |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00545 | unparsed | The most recent UNACK alarm is at 07:56, tag AT-257 (CO HI, HIGH prior |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00594 | unparsed | The oldest unacknowledged alarm is at 19:17 (AT-869, O2 LO, LOW priori |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00608 | unparsed | Looking at the alarm list sorted by time, after 22:57, the first HIGH  |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00615 | unparsed | The most recent HIGH priority alarm is at 21:51 (TT-745A, TEMP HIHI).  |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00685 | unparsed | Looking at the "ACTIVE ALARMS" table, alarms are sorted by time (oldes |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00699 | unparsed | The most recent UNACK alarm is at 06:55, tag AT-197 (O2 LO, MED priori |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00755 | unparsed | Looking at the "ACTIVE ALARMS" list, the alarms are sorted by time (ol |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00818 | unparsed | Looking at the "ACTIVE ALARMS" table, I need to count alarms with prio |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-00909 | unparsed | The most recent UNACK alarm is at 21:13, tag PT-880 (TEMP HI), with a  |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-01049 | unparsed | First, identify the unacknowledged (UNACK) alarms from the list, sorte |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-01105 | unparsed | The most recent HIGH priority alarm is at 17:15 (TT-942, TEMP HI). We  |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-01112 | unparsed | First, I need to identify the unacknowledged (UNACK) alarms from the " |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-01245 | unparsed | Looking at the "ACTIVE ALARMS" table, alarms are sorted by time, with  |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-01315 | unparsed | The most recent UNACK alarm is FT-291 (18:20), and the oldest ACK alar |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-01322 | unparsed | Looking at the alarm list sorted by time, after 04:24, we find:  - 04: |
| qwen.qwen3-vl-235b-a22b | hmi_alarm_log-s42-01371 | unparsed | First, identify all alarms with state "UNACK" and sort them by time (m |
| qwen.qwen3-vl-235b-a22b | hmi_annunciator-s42-00052 | unparsed | First, I need to count the number of lit tiles (ALARM or WARN) in each |
| qwen.qwen3-vl-235b-a22b | hmi_annunciator-s42-00108 | unparsed | We are to count how many tiles on ANNUNCIATOR C are in ALARM (red) AND |
| qwen.qwen3-vl-235b-a22b | hmi_annunciator-s42-00213 | unparsed | We are to count the number of tiles on ANNUNCIATOR B that are in WARN  |
| qwen.qwen3-vl-235b-a22b | hmi_annunciator-s42-00388 | unparsed | We are to compare the three annunciator panels (A, B, C) by their grid |
| qwen.qwen3-vl-235b-a22b | hmi_annunciator-s42-00829 | unparsed | First, I need to count the number of lit tiles (ALARM or WARN) in each |
| qwen.qwen3-vl-235b-a22b | hmi_annunciator-s42-00885 | unparsed | First, I need to count the number of lit tiles (ALARM or WARN) in each |
| qwen.qwen3-vl-235b-a22b | hmi_annunciator-s42-00990 | unparsed | First, I need to count the number of lit tiles (ALARM or WARN) in each |
| qwen.qwen3-vl-235b-a22b | hmi_annunciator-s42-01004 | unparsed | We are to compare the three annunciator panels (A, B, C) tile-by-tile  |
| qwen.qwen3-vl-235b-a22b | hmi_annunciator-s42-01228 | unparsed | First, I need to count the number of lit tiles (ALARM or WARN) in each |
| qwen.qwen3-vl-235b-a22b | hmi_annunciator-s42-01277 | unparsed | First, I need to count the number of lit tiles (ALARM or WARN) in each |
| qwen.qwen3-vl-235b-a22b | hmi_annunciator-s42-01396 | unparsed | First, I need to count the number of lit tiles (ALARM or WARN) in each |
| qwen.qwen3-vl-235b-a22b | hmi_gauge-s42-00049 | unparsed | Looking at each instrument:  Top row: - LT-836B: Bar is at ~145, HI is |
| qwen.qwen3-vl-235b-a22b | hmi_gauge-s42-00315 | unparsed | Looking at each instrument:  - TT-915: Bar graph shows value around 15 |
| qwen.qwen3-vl-235b-a22b | hmi_gauge-s42-01358 | unparsed | Looking at the PT-268 gauge in the top right, it is a bar graph with a |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00065 | unparsed | Looking at the diagram, valve XV-557 is shown as OPEN (green). If it w |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00128 | unparsed | We are to count how many destination vessels receive flow from pump P- |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00135 | unparsed | We are to count how many destination vessels receive flow from pump P- |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00198 | unparsed | To determine how many destination vessels can receive flow from pump P |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00205 | unparsed | Looking at the diagram, valve XV-853 is currently OPEN (green). If it  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00247 | unparsed | To determine which closed valve, if opened, would allow flow from P-27 |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00254 | unparsed | To determine the smallest number of CLOSED valves that must be opened  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00261 | unparsed | To determine how many destination vessels can receive flow from pump P |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00324 | unparsed | Looking at the diagram, P-247 is the source. TK-234C is on the bottom  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00338 | unparsed | To determine how many destination vessels can receive flow from pump P |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00345 | unparsed | To solve this, we need to trace flow from pump P-196 through only OPEN |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00387 | unparsed | Looking at the diagram, RX-380 is on the third horizontal line from th |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00401 | unparsed | To determine the smallest number of CLOSED valves that must be opened  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00408 | unparsed | To determine how many destination vessels can receive flow from pump P |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00415 | unparsed | To solve this, we need to trace the flow paths from the source (P-288) |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00527 | unparsed | To determine the smallest number of CLOSED valves that must be opened  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00548 | unparsed | We are to count how many destination vessels receive flow from pump P- |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00618 | unparsed | We are to count how many destination vessels (TK-623, DR-785A, VS-184, |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00625 | unparsed | To solve this, we need to trace the flow paths from the source (P-382) |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00681 | unparsed | Looking at the diagram:  - Valve XV-438A is currently OPEN (green) and |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00688 | unparsed | To solve this, we need to:  1. Identify all valves that are OPEN (gree |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00751 | unparsed | To determine which closed valve, if opened, would allow flow from P-18 |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00814 | unparsed | To determine the smallest number of CLOSED valves that must be opened  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00821 | unparsed | To determine how many destination vessels can receive flow from pump P |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00835 | unparsed | To solve this, we need to:  1. Identify all valves that are OPEN (gree |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00884 | unparsed | To determine how many destination vessels can receive flow from pump P |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00891 | unparsed | To determine how many destination vessels can receive flow from pump P |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00898 | unparsed | To solve this, we need to:  1. Identify all valves that are OPEN (gree |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00961 | unparsed | To determine how many destination vessels can receive flow from pump P |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-00975 | unparsed | We are to count how many destination vessels receive flow from pump P- |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01017 | unparsed | To determine which closed valve, if opened, would allow flow from P-12 |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01031 | unparsed | To determine the smallest number of CLOSED valves that must be opened  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01038 | unparsed | We are to count how many destination vessels (DR-232, DR-997, RX-437,  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01045 | unparsed | To solve this, we need to trace the flow paths from the source (P-246) |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01087 | unparsed | Looking at the diagram, pump P-253 is at the left, and flow can only p |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01101 | unparsed | To determine the smallest number of CLOSED valves that must be opened  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01108 | unparsed | We are to count how many destination vessels (DR-707, DR-375, RX-278,  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01115 | unparsed | To solve this, we need to:  1. Identify all valves that are shown as O |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01171 | unparsed | To determine how many destination vessels can receive flow from pump P |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01178 | unparsed | To solve this, we need to trace the flow from pump P-228 through only  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01185 | unparsed | We are to count how many destination vessels receive flow from pump P- |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01213 | unparsed | To determine which closed valve, if opened, would allow flow from P-18 |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01248 | unparsed | To determine how many destination vessels can receive flow from pump P |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01255 | unparsed | To solve this, we need to:  1. Identify all valves shown as OPEN (gree |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01311 | unparsed | To determine the smallest number of CLOSED valves that must be opened  |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01325 | unparsed | To solve this, we need to trace the flow paths from the source (P-156) |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01388 | unparsed | We are to count how many destination vessels (DR-609, RX-432, RX-194A, |
| qwen.qwen3-vl-235b-a22b | hmi_pid_count-s42-01395 | unparsed | We are told that valves XV-181 and XV-776A are BOTH closed, and all ot |
| qwen.qwen3-vl-235b-a22b | hmi_shift_diff-s42-00222 | unparsed | We are to consider only breakers that are CLOSED in both SHIFT A and S |
| qwen.qwen3-vl-235b-a22b | hmi_shift_diff-s42-00495 | unparsed | Looking at the image:  In SHIFT A: - CB-455A: OPEN (green) - CB-409: C |
| qwen.qwen3-vl-235b-a22b | hmi_trend-s42-00526 | unparsed | Looking at the yellow line (TT-648C) and the red dashed HI alarm line  |
| qwen.qwen3-vl-235b-a22b | hmi_trend-s42-00834 | unparsed | At 06:11, visually inspecting the graph:  - PI-993 (green) is highest  |
| qwen.qwen3-vl-235b-a22b | hmi_trend-s42-00939 | unparsed | Looking at the graph, the dashed red line is labeled "HI 70", meaning  |
