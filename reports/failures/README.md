# Wrong answers, picked deterministically (2 families per model)

| model | family | d | question | truth | model answer | image |
|---|---|---|---|---|---|---|
| claude-haiku-5-5 | hmi_gauge | 5 | How many instruments on this screen are above their HI alarm limit (the red zone of a dial or bar, or the HI value under a digital readout)? | 2 | 1 | [claude-haiku-5-5__hmi_gauge-s42-00084.png](claude-haiku-5-5__hmi_gauge-s42-00084.png) |
| claude-haiku-5-5 | hmi_alarm_log | 6 | Among the alarms that are still unacknowledged (UNACK), take the SECOND most recent one. What live value is shown for its tag? | 6400 | 54 | [claude-haiku-5-5__hmi_alarm_log-s42-00041.png](claude-haiku-5-5__hmi_alarm_log-s42-00041.png) |
| claude-sonnet-5-5 | hmi_alarm_log | 6 | Among the alarms that are still unacknowledged (UNACK), take the SECOND most recent one. What live value is shown for its tag? | 6400 | 6900 | [claude-sonnet-5-5__hmi_alarm_log-s42-00041.png](claude-sonnet-5-5__hmi_alarm_log-s42-00041.png) |
| claude-sonnet-5-5 | hmi_gauge | 8 | How many instruments on this screen are above their HI alarm limit (the red zone of a dial or bar, or the HI value under a digital readout)? | 4 | 3 | [claude-sonnet-5-5__hmi_gauge-s42-00049.png](claude-sonnet-5-5__hmi_gauge-s42-00049.png) |
| claude-opus-5-5 | hmi_alarm_log | 7 | Take the tag of the most recent UNACK alarm and the tag of the oldest ACK alarm. What is the difference between their live values (larger minus smaller)? | 2914 | 214 | [claude-opus-5-5__hmi_alarm_log-s42-00048.png](claude-opus-5-5__hmi_alarm_log-s42-00048.png) |
| claude-opus-5-5 | hmi_alarm_log | 7 | Take the tag of the most recent UNACK alarm and the tag of the oldest ACK alarm. What is the difference between their live values (larger minus smaller)? | 4286 | 436 | [claude-opus-5-5__hmi_alarm_log-s42-00188.png](claude-opus-5-5__hmi_alarm_log-s42-00188.png) |
| local | hmi_gauge | 2 | How far is FT-771 below its HI alarm limit, in M3/H? (HI limit minus reading; negative if it is above) | 27 | -2 | [local__hmi_gauge-s42-00007.png](local__hmi_gauge-s42-00007.png) |
| local | hmi_annunciator | 3 | What state is the tile directly to the right of AT-151A? | NORMAL | WARN | [local__hmi_annunciator-s42-00017.png](local__hmi_annunciator-s42-00017.png) |
| gemma-4-31b-it-4bit | hmi_gauge | 7 | How far is LT-803 below its HI alarm limit, in %? (HI limit minus reading; negative if it is above) | -20 | 20 | [gemma-4-31b-it-4bit__hmi_gauge-s42-00042.png](gemma-4-31b-it-4bit__hmi_gauge-s42-00042.png) |
| gemma-4-31b-it-4bit | hmi_trend | 6 | At 03:52, which pen had the second highest value? | PT-116 | PT-685C | [gemma-4-31b-it-4bit__hmi_trend-s42-00036.png](gemma-4-31b-it-4bit__hmi_trend-s42-00036.png) |
