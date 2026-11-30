# Leaderboard

Accuracy per family (n in brackets); break-point = first difficulty with accuracy < 50%.

| family | gemini-3.1-pro-preview | max spread |
|---|---|---|
| hmi_alarm_log | 68% (56); bp=14 | - |
| hmi_annunciator | 54% (26); bp=13 | - |

## Accuracy by difficulty

### hmi_alarm_log

| model | 11 | 12 | 13 | 14 |
|---|---|---|---|---|
| gemini-3.1-pro-preview | 100% | 100% | 64% | 7% |

### hmi_annunciator

| model | 11 | 12 | 13 | 14 |
|---|---|---|---|---|
| gemini-3.1-pro-preview | 100% | 100% | 14% | 14% |

## Skipped / errored (excluded from accuracy)

- gemini-3.1-pro-preview: 342 tasks
