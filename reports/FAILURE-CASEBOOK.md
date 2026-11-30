# Failure casebook

14 real misses by Opus 5.5, Sonnet 5.5 and Haiku 5.5 from the stored run `results/hmi-seed42/` (seed 42, n = 1400). Each row: status `ok` (the model gave a clean answer) and `correct` false. Truth comes from the generator's scene graph; `make validate` re-derives it independently and agrees 1400/1400 (see `validation/validation.md`). Error type and plant consequence are our reading of the model's own words. Regenerate: `python scripts/casebook.py`.

## 1. claude-opus-5-5 on `hmi_alarm_log-s42-00048` (alarm_log, level 7, template `value_diff`)

![hmi_alarm_log-s42-00048](casebook/claude-opus-5-5__hmi_alarm_log-s42-00048.png)

- Question: Take the tag of the most recent UNACK alarm and the tag of the oldest ACK alarm. What is the difference between their live values (larger minus smaller)?
- Truth: **2914**; model answered: **214**
- Model's words (verbatim, end of reply): "Reading the alarm list: - **Most recent UNACK alarm:** AT-944B at 08:49. - **Oldest ACK alarm:** PT-340 at 07:52. On the live-value panel I read AT-944B as about 465 and PT-340 as about 251. These seven-segment digits are hard to make out, so both readings are uncertain. Difference: 465 − 251 = 214. ANSWER: 214"
- Error type: seven-segment digit misread
- Plant consequence: A difference of 2914 is reported as 214; the operator under-rates how far apart two alarmed loops are.
- Row: `results/hmi-seed42/opus.jsonl.gz` task_id `hmi_alarm_log-s42-00048`

## 2. claude-opus-5-5 on `hmi_alarm_log-s42-00132` (alarm_log, level 9, template `unack_nth_value`)

![hmi_alarm_log-s42-00132](casebook/claude-opus-5-5__hmi_alarm_log-s42-00132.png)

- Question: Among the alarms that are still unacknowledged (UNACK), take the THIRD most recent one. What live value is shown for its tag?
- Truth: **87**; model answered: **81**
- Model's words (verbatim, end of reply): "Unacknowledged alarms, from most recent to oldest: 1. LT-980A at 05:27 2. AT-256B at 04:58 3. AT-824 at 04:51 4. AT-761C at 04:48 5. PT-905 at 04:47 The third most recent is **AT-824**. Its live value display shows "81". The leading digits are dimmed, which I am reading as unlit leading zeros. ANSWER: 81"
- Error type: seven-segment digit misread
- Plant consequence: A live value of 87 is read as 81; near a trip limit this hides 6 units of lost margin.
- Row: `results/hmi-seed42/opus.jsonl.gz` task_id `hmi_alarm_log-s42-00132`

## 3. claude-opus-5-5 on `hmi_alarm_log-s42-00412` (alarm_log, level 9, template `max_value_unack`)

![hmi_alarm_log-s42-00412](casebook/claude-opus-5-5__hmi_alarm_log-s42-00412.png)

- Question: Of the tags in the LIVE VALUES panel whose alarm is still unacknowledged (UNACK), which one shows the highest live value?
- Truth: **TT-701**; model answered: **AT-833C**
- Model's words (verbatim, end of reply): "Among the live-value tags that are UNACK (TT-188, AT-833C, AT-424, TT-701), only AT-833C and TT-701 are options; FT-420 and AT-899B are acknowledged. The digits are hard to read, but AT-833C appears to show about 265 and TT-701 about 193, so AT-833C looks highest. ANSWER: AT-833C"
- Error type: digit misread changes a ranking
- Plant consequence: The wrong unacknowledged tag is named as the highest, so attention goes to the wrong loop first.
- Row: `results/hmi-seed42/opus.jsonl.gz` task_id `hmi_alarm_log-s42-00412`

## 4. claude-opus-5-5 on `hmi_annunciator-s42-00941` (annunciator, level 7, template `aligned_count`)

![hmi_annunciator-s42-00941](casebook/claude-opus-5-5__hmi_annunciator-s42-00941.png)

- Question: How many tiles on ANNUNCIATOR B are in WARN and sit at the same row and column position as a lit tile (ALARM or WARN) on ANNUNCIATOR C?
- Truth: **4**; model answered: **5**
- Model's words (verbatim, end of reply): "...T-618 in WARN → counts. - Row 3, col 3 (PT-288A): C has AT-268C in WARN → counts. - Row 5, col 1 (PT-927): C has PT-597A in ALARM → counts. - Row 5, col 2 (LT-823): C has ST-595, which is NORMAL → does not count. That gives 5 matching tiles. If the hidden tile on C were actually NORMAL, the answer would be 4. ANSWER: 5"
- Error type: cross-panel alignment / counting
- Plant consequence: One extra coincident alarm is counted, which can suggest a common cause that is not there.
- Row: `results/hmi-seed42/opus.jsonl.gz` task_id `hmi_annunciator-s42-00941`

## 5. claude-opus-5-5 on `hmi_gauge-s42-00385` (gauge, level 8, template `type_alarm_count`)

![hmi_gauge-s42-00385](casebook/claude-opus-5-5__hmi_gauge-s42-00385.png)

- Question: How many TT instruments on this screen are above their HI alarm limit?
- Truth: **1**; model answered: **0**
- Model's words (verbatim, end of reply): "...dle sits at about 180. The red zone appears to start near 185–200, so the reading is just below it. This is the closest call and is read from the image only approximately. - **TT-988:** The needle is at about 90, below the red zone that starts around 130. - **TT-409C:** It reads 96, below its HI limit of 120. ANSWER: 0"
- Error type: needle position vs red zone
- Plant consequence: A temperature transmitter above its HI limit is reported as normal: a missed alarm.
- Row: `results/hmi-seed42/opus.jsonl.gz` task_id `hmi_gauge-s42-00385`

## 6. claude-opus-5-5 on `hmi_gauge-s42-01057` (gauge, level 8, template `alarm_count`)

![hmi_gauge-s42-01057](casebook/claude-opus-5-5__hmi_gauge-s42-01057.png)

- Question: How many instruments on this screen are above their HI alarm limit (the red zone of a dial or bar, or the HI value under a digital readout)?
- Truth: **5**; model answered: **4**
- Model's words (verbatim, end of reply): "...–100, so it is **over**. This one is close to the zone's lower edge. - **PT-629:** 155 is above HI 140, so it is **over**. - **TT-253C (bar):** about 72, below the red zone near 80, so it is not over. That gives 4 instruments above their HI alarm limit. The dial and bar positions are estimated from the image. ANSWER: 4"
- Error type: needle/bar position vs red zone
- Plant consequence: One of five instruments above HI is missed: an alarm summary that is one short.
- Row: `results/hmi-seed42/opus.jsonl.gz` task_id `hmi_gauge-s42-01057`

## 7. claude-opus-5-5 on `hmi_pid_count-s42-00555` (pid_count, level 10, template `vessels_lost_if_closed`)

![hmi_pid_count-s42-00555](casebook/claude-opus-5-5__hmi_pid_count-s42-00555.png)

- Question: If valve XV-440B were closed (every other valve as shown), how many destination vessels that receive flow now would lose it? Flow passes only OPEN valves; crossover lines count. A crossover that hops over a line (semicircle bump) does NOT connect to it; a dot marks a real junction.
- Truth: **2**; model answered: **3**
- Model's words (verbatim, end of reply): "...feed up through this crossover because XV-957 is closed. **Effect of closing XV-440B** - Row 3 loses its only source, so DR-451A loses flow. - Through the x≈382 crossover, row 2 loses flow, so HX-538 (via XV-810A) loses flow. - Through the same crossover, row 4 loses flow, so TK-643A (via XV-303B) loses flow. ANSWER: 3"
- Error type: flow-path tracing (over-count)
- Plant consequence: Closing one valve is said to starve 3 vessels instead of 2; the isolation plan is judged worse than it is.
- Row: `results/hmi-seed42/opus.jsonl.gz` task_id `hmi_pid_count-s42-00555`

## 8. claude-opus-5-5 on `hmi_pid_count-s42-00835` (pid_count, level 10, template `open_valves_cut_off`)

![hmi_pid_count-s42-00835](casebook/claude-opus-5-5__hmi_pid_count-s42-00835.png)

- Question: How many valves shown OPEN (line and crossover valves) are cut off from pump P-262, i.e. flow cannot reach either side of them? Flow passes only OPEN valves; crossover lines count. A crossover that hops over a line (semicircle bump) does NOT connect to it; a dot marks a real junction.
- Truth: **1**; model answered: **3**
- Model's words (verbatim, end of reply): "...e fed. On that reading, open **XV-940B** and **XV-754** get no flow on either side. - **DR-542B, right of XV-232:** XV-232 is in fault, and the right crossover hops over this line. So open **XV-907A** gets no flow on either side. That gives three open valves cut off from the pump: XV-940B, XV-754 and XV-907A. ANSWER: 3"
- Error type: flow-path tracing (over-count)
- Plant consequence: Three open valves are called dead-ended instead of one; a line-up check flags the wrong valves.
- Row: `results/hmi-seed42/opus.jsonl.gz` task_id `hmi_pid_count-s42-00835`

## 9. claude-opus-5-5 on `hmi_trend-s42-01030` (trend, level 4, template `value_at`)

![hmi_trend-s42-01030](casebook/claude-opus-5-5__hmi_trend-s42-01030.png)

- Question: On this trend, what did TI-549A read at 21:04, in DEGC?
- Truth: **77**; model answered: **90**
- Model's words (verbatim, end of reply): "Reading TI-549A (green trace) at 21:04: just after its local peak of about 94 near 21:03, it reads about 90 DEGC. This is an estimate from the plotted line, so it may be off by a degree or two. ANSWER: 90"
- Error type: time-axis position on a trend
- Plant consequence: The value at 21:04 is given as 90 instead of 77 DEGC; an incident timeline gets a wrong reading.
- Row: `results/hmi-seed42/opus.jsonl.gz` task_id `hmi_trend-s42-01030`

## 10. claude-sonnet-5-5 on `hmi_lcd-s42-01159` (lcd, level 6, template `count_above`)

![hmi_lcd-s42-01159](casebook/claude-sonnet-5-5__hmi_lcd-s42-01159.png)

- Question: How many loops have PV above SP by more than 16?
- Truth: **2**; model answered: **1**
- Model's words (verbatim, end of reply): "...oint that isn't visible. Since the digits shown are 1155 and 1055, the decimal appears to be missing in several fields, such as 410 and 592 for PC-630 in BAR. With a scale of one decimal place, TC-419 gives a difference of 10, which is not above 16. Only TC-489 qualifies under that reading, so the count is 1. ANSWER: 1"
- Error type: invented hidden decimal point
- Plant consequence: A loop 100 units above setpoint is rescaled to 10 and dropped; one real deviation goes unreported.
- Row: `results/hmi-seed42/sonnet.jsonl.gz` task_id `hmi_lcd-s42-01159`

## 11. claude-sonnet-5-5 on `hmi_trend-s42-00330` (trend, level 8, template `second_to_cross`)

![hmi_trend-s42-00330](casebook/claude-sonnet-5-5__hmi_trend-s42-00330.png)

- Question: Which pen was the SECOND one to cross the dashed HI alarm line going upward in this window (count each pen only at its first upward crossing)?
- Truth: **TI-875**; model answered: **TI-594C**
- Model's words (verbatim, end of reply): "... end, so it doesn't cross. TI-725 (cyan) starts at about 61 and rises to about 69 at 13:52, which is a crossing. TI-580B (green) starts at about 55 and crosses later. Neither is among the options. Among the options, TI-875 crosses first (about 13:55) and TI-594C second (about 14:02), with TI-819A third. ANSWER: TI-594C"
- Error type: order of events on a trend
- Plant consequence: The second pen to cross HI is named wrongly; a sequence-of-events review gets the order wrong.
- Row: `results/hmi-seed42/sonnet.jsonl.gz` task_id `hmi_trend-s42-00330`

## 12. claude-sonnet-5-5 on `hmi_pid_count-s42-00058` (pid_count, level 9, template `vessels_lost_if_two_closed`)

![hmi_pid_count-s42-00058](casebook/claude-sonnet-5-5__hmi_pid_count-s42-00058.png)

- Question: If valves XV-499 and XV-525A were BOTH closed (every other valve as shown), how many destination vessels that receive flow now would lose it? Flow passes only OPEN valves; crossover lines count. A crossover that hops over a line (semicircle bump) does NOT connect to it; a dot marks a real junction.
- Truth: **2**; model answered: **0**
- Model's words (verbatim, end of reply): "... goes on is along row 2 past XV-920, which is a fault. So how does flow reach any destination currently? Row 4 is fed by XV-866 and blocked at XV-337. Row 5 is blocked at XV-703. Row 3 is blocked at XV-363. Row 2 is blocked at XV-920 or XV-489C. Then no destination receives flow now, so the answer would be 0. ANSWER: 0"
- Error type: flow-path tracing (under-count)
- Plant consequence: Closing two valves is said to cut off 0 vessels instead of 2: an unsafe action looks harmless.
- Row: `results/hmi-seed42/sonnet.jsonl.gz` task_id `hmi_pid_count-s42-00058`

## 13. claude-haiku-5-5 on `hmi_shift_diff-s42-00271` (shift_diff, level 7, template `changed_state_both`)

![hmi_shift_diff-s42-00271](casebook/claude-haiku-5-5__hmi_shift_diff-s42-00271.png)

- Question: Counting only breaker tags that are shown in BOTH shifts, how many are in a different OPEN/CLOSED state in SHIFT B than in SHIFT A?
- Truth: **4**; model answered: **3**
- Model's words (verbatim, end of reply): "...ags that appear in both shifts and comparing their states: - CB-593A: closed in A, open in B (changed) - CB-593: open in A, closed in B (changed) - CB-555B: open in A, closed in B (changed) - The other eight shared tags (CB-698, CB-555A, CB-689, CB-398A, CB-524, CB-524B, CB-398C, CB-689C) keep the same state. ANSWER: 3"
- Error type: missed change between two screens
- Plant consequence: One breaker that changed state between shifts is not reported at handover.
- Row: `results/hmi-seed42/haiku.jsonl.gz` task_id `hmi_shift_diff-s42-00271`

## 14. claude-haiku-5-5 on `hmi_lcd-s42-00739` (lcd, level 6, template `furthest_loop`)

![hmi_lcd-s42-00739](casebook/claude-haiku-5-5__hmi_lcd-s42-00739.png)

- Question: Which loop's PV is furthest from its setpoint (largest |PV - SP|)?
- Truth: **PC-482**; model answered: **PC-467C**
- Model's words (verbatim, end of reply): "Compute |PV - SP| for each loop: - PC-149B: PV 361, SP 363 → 2 - PC-482: PV 388, SP 398 → 10 - TC-556A: PV 638, SP 633 → 5 - PC-467C: PV 548, SP 473 → 75 - TC-952: PV 112, SP 107 → 5 - LC-618: PV 57, SP 58 → 1 - PC-604: PV 460, SP 431 → 29 Largest is PC-467C. ANSWER: PC-467C"
- Error type: seven-segment digit misread
- Plant consequence: PC-482 PV 488 is read as 388, so the loop furthest from setpoint (PC-482, 90 bar) is missed.
- Row: `results/hmi-seed42/haiku.jsonl.gz` task_id `hmi_lcd-s42-00739`
