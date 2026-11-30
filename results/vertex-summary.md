# Vertex AI eval: SceneTruth canonical 1400 (b8-seed42)

Same prompt template and parser as the main harness; temperature 0, default thinking.
Accuracy = correct / (ok + unparsed): an unparsed reply counts as WRONG and is also listed separately below. Skipped/error rows are excluded. CI = Wilson 95%. Break-point = first difficulty with accuracy < 50% ('-' = never below 50%).
Cost and latency come from the per-call ledger (token counts x list price, 85 INR/USD); a cost per 1000 reads covers every billed call of that model, retries excluded.

## gemini-3.8-flash (gemini-3.8-flash): vision, all 1400

Cost per 1000 reads: 450 INR; latency median 4.4s, p90 19.2s (1401 billed calls, 630 INR)

| module | accuracy | n | Wilson 95% CI | break-point |
|---|---|---|---|---|
| hmi_alarm_log | 100.0% | 200 | 98.1%-100.0% | - |
| hmi_annunciator | 99.5% | 200 | 97.2%-99.9% | - |
| hmi_gauge | 85.5% | 200 | 80.0%-89.7% | - |
| hmi_lcd | 100.0% | 200 | 98.1%-100.0% | - |
| hmi_pid_count | 95.5% | 200 | 91.7%-97.6% | - |
| hmi_shift_diff | 100.0% | 200 | 98.1%-100.0% | - |
| hmi_trend | 97.0% | 200 | 93.6%-98.6% | - |
| **all** | **96.8%** | 1400 | 95.7%-97.6% | |

## gemini-3.1-pro-preview (gemini-3.1-pro-preview): vision, stratified 490 (spend cap)

Cost per 1000 reads: 2603 INR; latency median 15.2s, p90 53.5s (489 billed calls, 1273 INR)

| module | accuracy | n | Wilson 95% CI | break-point |
|---|---|---|---|---|
| hmi_alarm_log | 97.5% | 80 | 91.3%-99.3% | - |
| hmi_annunciator | 100.0% | 64 | 94.3%-100.0% | - |
| hmi_gauge | 68.8% | 64 | 56.6%-78.8% | 7 |
| hmi_lcd | 100.0% | 80 | 95.4%-100.0% | - |
| hmi_pid_count | 94.9% | 79 | 87.7%-98.0% | - |
| hmi_shift_diff | 100.0% | 64 | 94.3%-100.0% | - |
| hmi_trend | 96.6% | 58 | 88.3%-99.0% | - |
| **all** | **94.3%** | 489 | 91.8%-96.0% | |

## gemma-4-26b-a4b-it-maas (google/gemma-4-26b-a4b-it-maas): vision, all 1400

Cost per 1000 reads: 32 INR; latency median 4.3s, p90 13.0s (1402 billed calls, 45 INR)

| module | accuracy | n | Wilson 95% CI | break-point |
|---|---|---|---|---|
| hmi_alarm_log | 75.0% | 200 | 68.6%-80.5% | - |
| hmi_annunciator | 69.5% | 200 | 62.8%-75.5% | 8 |
| hmi_gauge | 53.5% | 200 | 46.6%-60.3% | 6 |
| hmi_lcd | 97.0% | 200 | 93.6%-98.6% | - |
| hmi_pid_count | 62.0% | 200 | 55.1%-68.4% | 7 |
| hmi_shift_diff | 84.5% | 200 | 78.8%-88.9% | 8 |
| hmi_trend | 76.5% | 200 | 70.2%-81.8% | - |
| **all** | **74.0%** | 1400 | 71.6%-76.2% | |

## gpt-oss-120b-maas (openai/gpt-oss-120b-maas): TEXT-ONLY baseline (no image), all 1400

Cost per 1000 reads: 8 INR; latency median 1.2s, p90 1.8s (1403 billed calls, 11 INR)

| module | accuracy | n | Wilson 95% CI | break-point |
|---|---|---|---|---|
| hmi_alarm_log | 14.5% | 200 | 10.3%-20.0% | 1 |
| hmi_annunciator | 20.0% | 200 | 15.0%-26.1% | 1 |
| hmi_gauge | 14.0% | 200 | 9.9%-19.5% | 1 |
| hmi_lcd | 6.0% | 200 | 3.5%-10.2% | 1 |
| hmi_pid_count | 27.0% | 200 | 21.3%-33.5% | 1 |
| hmi_shift_diff | 25.0% | 200 | 19.5%-31.4% | 1 |
| hmi_trend | 26.5% | 200 | 20.9%-33.0% | 1 |
| **all** | **19.0%** | 1400 | 17.0%-21.1% | |

## Parse failures and excluded rows

unparsed = reply had no parseable ANSWER (counted wrong above); skipped = spend cap reached before the call (excluded).

| model | task | status | reply start |
|---|---|---|---|
| gemini-3.8-flash | hmi_pid_count-s42-00478 | unparsed |   |
| gemini-3.1-pro-preview | hmi_alarm_log-s42-00293 | unparsed |  |
| gemini-3.1-pro-preview | hmi_pid_count-s42-00331 | skipped | vertex spend cap 1900 INR reached |
| gemma-4-26b-a4b-it-maas | hmi_alarm_log-s42-00125 | unparsed | To find the 8th alarm starting from the oldest, we must first sort the |
| gemma-4-26b-a4b-it-maas | hmi_alarm_log-s42-00132 | unparsed | To find the answer, we follow these steps based on the provided image: |
| gemma-4-26b-a4b-it-maas | hmi_alarm_log-s42-00335 | unparsed | To find the 10th oldest alarm, we must first sort the alarms by time f |
| gemma-4-26b-a4b-it-maas | hmi_annunciator-s42-00171 | unparsed | To determine which row has the most lit tiles (ALARM or WARN), let's e |
| gemma-4-26b-a4b-it-maas | hmi_annunciator-s42-00199 | unparsed | To find the number of annunciator tiles in WARN (amber), we need to co |
| gemma-4-26b-a4b-it-maas | hmi_annunciator-s42-00255 | unparsed | To find the row number of ANNUNCIATOR B with the most lit tiles (ALARM |
| gemma-4-26b-a4b-it-maas | hmi_annunciator-s42-00311 | unparsed | To determine which row of ANNUNCIATOR A has the most lit tiles (ALARM  |
| gemma-4-26b-a4b-it-maas | hmi_annunciator-s42-00332 | unparsed | To find the answer, we need to compare the tiles on ANNUNCIATOR B with |
| gemma-4-26b-a4b-it-maas | hmi_annunciator-s42-00388 | unparsed | To find the number of positions where exactly one of the three panels  |
| gemma-4-26b-a4b-it-maas | hmi_annunciator-s42-00612 | unparsed | To find the answer, we need to examine the three annunciator panels (A |
| gemma-4-26b-a4b-it-maas | hmi_annunciator-s42-00724 | unparsed | To find the answer, we need to examine the three annunciator panels (A |
| gemma-4-26b-a4b-it-maas | hmi_annunciator-s42-00829 | unparsed | To find the answer, we first examine each annunciator panel to count t |
| gemma-4-26b-a4b-it-maas | hmi_annunciator-s42-01116 | unparsed | To find the answer, we first identify the three annunciator panels: A, |
| gemma-4-26b-a4b-it-maas | hmi_annunciator-s42-01214 | unparsed | To find the answer, we first need to identify which annunciator panel  |
| gemma-4-26b-a4b-it-maas | hmi_gauge-s42-00042 | unparsed | To find how far LT-803 is below its HI alarm limit, we need to identif |
| gemma-4-26b-a4b-it-maas | hmi_gauge-s42-01134 | unparsed | To find the reading for LT-717B in %, we look at the second instrument |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00128 | unparsed | To determine how many destination vessels receive flow from pump P-316 |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00268 | unparsed | To determine how many OPEN valves are cut off from pump P-217, we must |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00401 | unparsed | To find the smallest number of CLOSED valves that must be opened to al |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00457 | unparsed | To determine how many destination vessels can receive flow from pump P |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00541 | unparsed | To find which closed valve, if opened, would allow flow from P-107 to  |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00618 | unparsed | To determine how many destination vessels receive flow from pump P-215 |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00744 | unparsed | To find the smallest number of CLOSED valves that must be opened to al |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00751 | unparsed | To determine which closed valve, if opened, would allow flow from P-18 |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00814 | unparsed | To find the smallest number of CLOSED valves that must be opened to al |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00835 | unparsed | To determine how many OPEN valves are cut off from pump P-262, we must |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00891 | unparsed | To determine how many destination vessels can receive flow from pump P |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-00898 | unparsed | To determine how many OPEN valves are cut off from pump P-176, we must |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-01283 | unparsed | To determine how many destination vessels can receive flow from pump P |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-01311 | unparsed | To find the smallest number of CLOSED valves that must be opened to al |
| gemma-4-26b-a4b-it-maas | hmi_pid_count-s42-01325 | unparsed | To determine how many destination vessels lose flow, we must trace the |
| gemma-4-26b-a4b-it-maas | hmi_shift_diff-s42-00054 | unparsed | To find the breakers that are present in both shifts, are OPEN in SHIF |
| gemma-4-26b-a4b-it-maas | hmi_shift_diff-s42-00271 | unparsed | To find the answer, we first identify the breaker tags that appear in  |
| gemma-4-26b-a4b-it-maas | hmi_shift_diff-s42-00481 | unparsed | To determine which breaker was CLOSED in SHIFT A but is OPEN in SHIFT  |
| gemma-4-26b-a4b-it-maas | hmi_shift_diff-s42-01062 | unparsed | To find the answer, we need to identify the breakers that are CLOSED i |
| gemma-4-26b-a4b-it-maas | hmi_shift_diff-s42-01272 | unparsed | To find the answer, we first identify the breakers that are **CLOSED** |
| gemma-4-26b-a4b-it-maas | hmi_shift_diff-s42-01398 | unparsed | To find the breaker that is CLOSED in both SHIFT A and SHIFT B and has |
| gemma-4-26b-a4b-it-maas | hmi_trend-s42-00939 | unparsed | To find the total number of minutes PI-805 was above the dashed HI ala |
| gpt-oss-120b-maas | hmi_alarm_log-s42-01238 | unparsed | I’m unable to view the image, so I can’t determine the correct count. |
| gpt-oss-120b-maas | hmi_annunciator-s42-00073 | unparsed | I’m sorry, but I can’t determine the answer without seeing the image. |
| gpt-oss-120b-maas | hmi_annunciator-s42-00255 | unparsed | I’m unable to determine the answer from the information provided. |
| gpt-oss-120b-maas | hmi_lcd-s42-00263 | unparsed | I’m unable to determine the answer because I can’t view the image. |
| gpt-oss-120b-maas | hmi_lcd-s42-01257 | unparsed | I’m sorry, but I can’t determine the answer without seeing the image. |
| gpt-oss-120b-maas | hmi_shift_diff-s42-00047 | unparsed | I’m unable to view the image, so I can’t determine the correct count. |
